"""Library-wide jobs. Scan FTS once, never rescan the library per document."""

import base64
import hashlib
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from time import monotonic

from formulas import index_page
from library import connect, pdf
from retrieval import update_pairs
from structure import resolve_pdf
from topics import install_topics, plain_notes, split_topic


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


@dataclass(frozen=True)
class Page:
    pid: int
    doc: str
    number: int
    body: str
    notes: str | None


def _pages(db, root, key, rows, title, images, missing, cancelled):
    # PDFium and the SQLite connection stay on the coordinator thread.
    doc = current = None
    try:
        for pid, ident, n in rows:
            if cancelled():
                break
            if images and ident != current:
                if doc is not None:
                    doc.close()
                doc = None
                current = ident
                try:
                    data = resolve_pdf(root, db, ident).read_bytes()
                    if hashlib.sha256(data).hexdigest() != ident:
                        raise ValueError("PDF geändert. Bitte zuerst Quellen prüfen.")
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
                or (
                    missing is True and row["notes"] and row["model"] != "Grafikanalyse"
                )
                or (missing == "same" and row["model"] == title)
            ):
                yield None, False
            elif images and doc is None:
                yield None, True
            elif images or row["body"].strip():
                image = (
                    base64.b64encode(doc[n - 1].png(1800)).decode() if images else None
                )
                if cancelled():
                    break
                yield Page(pid, ident, n, row["body"], row["notes"]), image
            else:
                yield None, False
    finally:
        if doc is not None:
            doc.close()


def _save(db, title, page, result, topic):
    pid, ident, n = page.pid, page.doc, page.number
    with db:
        visual = db.execute(
            "select description from graphic_notes where doc=? and number=?", (ident, n)
        ).fetchone()
        if visual:
            result += "\n\n" + visual[0]
        changed = db.execute(
            "update pages set notes=?,model=? where rowid=? and doc=? and number=? and body=? and notes is ?",
            (result, title, pid, ident, n, page.body, page.notes),
        )
        if not changed.rowcount:
            raise ValueError("Bibliothek wurde während der Analyse geändert.")
        db.execute(
            "delete from page_topics where doc=? and number=?",
            (ident, n),
        )
        import analysis_inventory
        import terminology
        from hermes_library import retire

        retire(db, ident, n)
        analysis_inventory.record(db, ident, n, title)
        db.execute("insert into other_drafts values(?,?)", (ident, n))
        terminology.index(db, ident, n, page.body, result)
        index_page(db, ident, n, page.body, result)
        if topic:
            db.execute(
                "insert into page_topics values(?,?,?)",
                (ident, n, topic),
            )


def _serial(pages, generate):
    for page, image in pages:
        yield page, generate(page.body, image) if page else image


def run_pages(
    root,
    key,
    number,
    title,
    images,
    generate,
    notify,
    cancelled,
    emit,
    missing=False,
    *,
    dispatch=None,
    clock=monotonic,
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
        conditions.append("(coalesce(notes,'')='' or model='Grafikanalyse')")
    where = " where " + " and ".join(conditions) if conditions else ""
    saved = skipped = unavailable = empty = 0
    examples = []
    start = clock()
    with closing(connect(root)) as db:
        install_topics(db)
        # Freeze only row references, without retaining text or images.
        rows = db.execute(
            "select rowid,doc,number from pages" + where + " order by rowid", args
        ).fetchall()
        total = len(rows)
        pages = _pages(db, root, key, rows, title, images, missing, cancelled)
        results = dispatch(pages, total) if dispatch else _serial(pages, generate)
        if total:
            notify(f"Analyse · {total} Seiten" if total > 1 else "Analyse · 1 Seite")
        with closing(pages), closing(results):
            for i, (page, answer) in enumerate(results, 1):
                if page is None:
                    if answer:
                        unavailable += 1
                    else:
                        skipped += 1
                else:
                    result, topic = split_topic(plain_notes(answer))
                    if result:
                        _save(db, title, page, result, topic)
                        saved += 1
                    else:
                        # Leave prior drafts and topics intact, including on reanalysis.
                        empty += 1
                        if len(examples) < 5:
                            doc = db.execute(
                                "select name from documents where id=?", (page.doc,)
                            ).fetchone()
                            name = doc[0] if doc else "PDF"
                            examples.append(f"{name} · S. {page.number}")
                elapsed = clock() - start
                rate = (
                    f" · {60 * saved / elapsed:.1f} Seiten/min"
                    if saved and elapsed
                    else ""
                )
                notify(
                    f"Analyse · {saved} gespeichert · {total - i} ausstehend · {skipped + unavailable} übersprungen"
                    + rate
                    + (f" · {empty} ohne Antwort" if empty else "")
                )
                eta = (
                    elapsed * (total - i) / i
                    if not dispatch or i >= min(3, total)
                    else None
                )
                emit(i * 100 // total, eta)
    state = "gestoppt" if cancelled() else "beendet"
    elapsed = clock() - start
    rate = f" · {60 * saved / elapsed:.1f} Seiten/min" if saved and elapsed else ""
    details = ""
    if empty:
        more = f" und {empty - len(examples)} weitere" if empty > len(examples) else ""
        details = f"\nOhne Zusammenfassung ({empty}) · " + ", ".join(examples) + more
    return (
        f"Analyse {state} · {saved} gespeichert · {skipped} übersprungen · {unavailable} Seiten nicht verfügbar"
        + rate
        + details
    )
