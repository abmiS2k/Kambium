"""Library-wide jobs. Scan FTS once, never rescan the library per document."""

import base64
import hashlib
import sqlite3
from contextlib import closing
from time import monotonic
from library import connect, pdf
from retrieval import update_pairs
from structure import resolve_pdf
from topics import install_topics, split_topic


def rebuild(root, notify, cancelled, emit):
    with closing(connect(root)) as db:
        total = db.execute("select count(*) from pages").fetchone()[0]
        notify("Volltextindex neu aufbauen …")
        db.set_progress_handler(lambda: int(cancelled()), 5000)
        try:
            with db:
                db.execute("begin immediate")
                db.execute("insert into pages(pages) values('rebuild')")
                notify("Fachbegriffe indexieren …")
                db.execute("delete from term_pairs")
                for i, (key, n, text) in enumerate(
                    db.execute("select doc,number,body from pages"), 1
                ):
                    if cancelled():
                        raise InterruptedError
                    update_pairs(db, key, n, text)
                    if i % 250 == 0:
                        emit(50 + i * 49 // total, None)
                if cancelled():
                    raise InterruptedError
        except (InterruptedError, sqlite3.OperationalError):
            if not cancelled():
                raise
            return "Indexierung gestoppt · bisheriger Index erhalten"
        finally:
            db.set_progress_handler(None, 0)
        emit(100, 0)
        return f"Suchindex und Fachbegriffe aktualisiert · {total} Seiten"


def run_pages(
    root, key, number, title, images, generate, notify, cancelled, emit, missing=False
):
    conditions = []
    args = []
    if key is not None:
        conditions.append("doc=?")
        args.append(key)
    if number is not None:
        if key is None:
            raise ValueError("PDF fehlt")
        conditions.append("number=?")
        args.append(number)
    if missing is True:
        conditions.append("coalesce(notes,'')=''")
    where = " where " + " and ".join(conditions) if conditions else ""
    saved = skipped = unavailable = 0
    start = monotonic()
    doc = current = None
    with closing(connect(root)) as db:
        install_topics(db)
        # Freeze only row references, without retaining text or images.
        rows = db.execute(
            "select rowid,doc,number from pages" + where + " order by rowid", args
        ).fetchall()
        total = len(rows)
        try:
            for i, (pid, ident, n) in enumerate(rows, 1):
                if cancelled():
                    break
                notify(f"Analyse · {i}/{total} · PDF-Seite {n}")
                if images and ident != current:
                    if doc is not None:
                        doc.close()
                    doc = None
                    current = ident
                    try:
                        data = resolve_pdf(root, db, ident).read_bytes()
                        if hashlib.sha256(data).hexdigest() != ident:
                            raise ValueError(
                                "PDF geändert. Bitte zuerst Quellen prüfen."
                            )
                        doc = pdf.open(stream=data)
                        del data
                    except (OSError, ValueError, RuntimeError):
                        if key is not None:
                            raise
                row = db.execute(
                    "select body,notes,model from pages where rowid=? and doc=? and number=?",
                    (pid, ident, n),
                ).fetchone()
                if (
                    row is None
                    or (missing is True and row["notes"])
                    or (missing == "same" and row["model"] == title)
                ):
                    skipped += 1
                elif images and doc is None:
                    unavailable += 1
                elif images or row["body"].strip():
                    image = (
                        base64.b64encode(doc[n - 1].png(1800)).decode()
                        if images
                        else None
                    )
                    if cancelled():
                        break
                    result = generate(row["body"], image).strip()
                    result, topic = split_topic(result)
                    if not result:
                        raise ValueError("Leere Modellantwort")
                    with db:
                        changed = db.execute(
                            "update pages set notes=?,model=? where rowid=? and doc=? and number=? and body=? and notes is ?",
                            (result, title, pid, ident, n, row["body"], row["notes"]),
                        )
                        if not changed.rowcount:
                            raise ValueError(
                                "Bibliothek wurde während der Analyse geändert."
                            )
                        db.execute(
                            "delete from page_topics where doc=? and number=?",
                            (ident, n),
                        )
                        if topic:
                            db.execute(
                                "insert into page_topics values(?,?,?)",
                                (ident, n, topic),
                            )
                    saved += 1
                else:
                    skipped += 1
                emit(i * 100 // total, (monotonic() - start) * (total - i) / i)
        finally:
            if doc is not None:
                doc.close()
    state = "gestoppt" if cancelled() else "beendet"
    return f"Analyse {state} · {saved} gespeichert · {skipped} übersprungen · {unavailable} Seiten nicht verfügbar"
