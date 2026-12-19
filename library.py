import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path
from time import monotonic

import pymupdf as pdf

from quality import inspect_page, install, record
from structure import destination, migrate, resolve_pdf, stamp

DATA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "tessdata"
HOME = Path.home() / "Library" / "Application Support" / "Werkblatt"


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def connect(root):
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "library.sqlite", timeout=15)
    db.row_factory = sqlite3.Row
    version = db.execute("pragma user_version").fetchone()[0]
    if version > 2:
        raise ValueError("Neuere Bibliotheksversion")
    if version == 2:
        install(db)
        return db
    if version == 1:
        # Preserve the complete legacy index before adding virtual folders.
        backup = root / "vor-0.3.sqlite"
        if not backup.exists():
            with tempfile.TemporaryDirectory(dir=root) as temp:
                snapshot = Path(temp) / "legacy.sqlite"
                db.execute("vacuum into ?", (str(snapshot),))
                snapshot.replace(backup)
        migrate(db)
        install(db)
        return db
    db.execute("pragma journal_mode=WAL")
    db.executescript("""
 CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,name TEXT,standard INTEGER,total INTEGER);
 CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(doc UNINDEXED,number UNINDEXED,method UNINDEXED,body,notes,model UNINDEXED,boxes UNINDEXED, tokenize='unicode61 remove_diacritics 2');
 PRAGMA user_version=1;
 """)
    migrate(db)
    install(db)
    return db


def extract(page, force=False):
    tp = page.get_textpage(flags=pdf.TEXTFLAGS_TEXT)
    text = page.get_text(textpage=tp)
    broken = (
        sum(ord(c) < 32 and c not in "\r\t\n" or c == "�" for c in text)
        > len(text) * 0.02
    )
    image = any(
        (pdf.Rect(b["bbox"]) & page.cropbox).get_area() > 0.38 * page.rect.get_area()
        for b in page.get_image_info()
    )
    use = (
        force
        or broken
        or image
        or (len(text.strip()) < 35 and (page.get_images() or page.get_drawings()))
    )
    if use:
        tp = page.get_textpage_ocr(
            language="deu+eng", dpi=190, full=True, tessdata=str(DATA)
        )
        text = page.get_text(textpage=tp)
    boxes = []
    rotation = page.rotation_matrix
    dimensions = [page.rect.width, page.rect.height] * 2
    for x, y, u, v, w, *_ in page.get_text("words", textpage=tp):
        r = pdf.Rect(x, y, u, v) * rotation
        boxes.append(
            [
                w,
                *[round(a / b, 6) for a, b in zip(r, dimensions)],
            ]
        )
    method = "OCR" if use else "PDF"
    return (
        method,
        text,
        json.dumps(boxes, ensure_ascii=False),
        inspect_page(page, method, text),
    )


def ingest(
    root,
    path,
    standard=False,
    force=False,
    notify=lambda s: None,
    label=None,
    *,
    keep=True,
    source=None,
    folder="",
    automatic=False,
    prepared=None,
    metrics=None,
):
    path = Path(path).absolute()
    db = connect(root)
    try:
        old = db.execute(
            "select * from originals where path=?", (str(path),)
        ).fetchone()
        before = stamp(path)
        if (
            automatic
            and old
            and old["stamp"] == before
            and (not keep or (root / "pdf" / (old["doc"] + ".pdf")).is_file())
        ):
            return False
        plan = None
        if prepared:
            plan, scheduler = prepared
            if isinstance(plan, Exception):
                raise plan
            if plan.path != path or plan.signature != before:
                raise ValueError("Datei während der Vorbereitung geändert")
        key = (
            plan.key
            if plan
            else (old["doc"] if old and old["stamp"] == before else digest(path))
        )
        local = root / "pdf" / (key + ".pdf")
        previous = old["doc"] if old else None
        prior = db.execute(
            "select standard,folder,manual from documents join placement on id=doc where id=?",
            (previous,),
        ).fetchone()
        exists = db.execute("select 1 from documents where id=?", (key,)).fetchone()
        with tempfile.TemporaryDirectory(dir=root) as temp, db:
            target = destination(db, source, path, folder)
            if prior and prior["manual"]:
                target = prior["folder"]
            if not exists:
                with pdf.open(path) as doc:
                    if doc.needs_pass or not doc.is_pdf or not len(doc):
                        raise ValueError("PDF leer, ungültig oder passwortgeschützt")
                    db.execute(
                        "insert into documents values(?,?,?,?)",
                        (
                            key,
                            label or path.name,
                            prior["standard"] if prior else int(standard),
                            len(doc),
                        ),
                    )
                    db.execute(
                        "insert into placement values(?,?,?)",
                        (key, target, prior["manual"] if prior else 0),
                    )
                    for i in range(1, len(doc) + 1):
                        notify(f"{path.name} · Seite {i} / {len(doc)}")
                        if plan and plan.total:
                            method, body, boxes, review, elapsed, pid = (
                                scheduler.next_page(plan)
                            )
                        else:
                            started = monotonic()
                            method, body, boxes, review = extract(doc[i - 1], force)
                            elapsed, pid = monotonic() - started, os.getpid()
                        db.execute(
                            "insert into pages values(?,?,?,?,'','',?)",
                            (key, i, method, body, boxes),
                        )
                        record(db, key, i, review)
                        if metrics:
                            metrics.page(method, elapsed, pid, review)
            elif not automatic and source:
                db.execute(
                    "update placement set folder=? where doc=? and manual=0",
                    (target, key),
                )
            if keep and not local.exists():
                tmp = Path(temp) / "source.pdf"
                shutil.copyfile(path, tmp)
                if digest(tmp) != key:
                    raise ValueError("Datei während des Imports geändert")
                tmp.replace(local)
            if stamp(path) != before:
                raise ValueError("Datei während des Imports geändert")
            db.execute(
                "insert or replace into originals values(?,?,?)",
                (str(path), key, before),
            )
            if not automatic:
                db.execute("delete from excluded where path=?", (str(path),))
            if (
                previous
                and previous != key
                and not db.execute(
                    "select 1 from originals where doc=?", (previous,)
                ).fetchone()
            ):
                # Keep any prior managed PDF on disk. Never delete external files.
                db.execute("delete from pages where doc=?", (previous,))
                db.execute("delete from placement where doc=?", (previous,))
                db.execute("delete from documents where id=?", (previous,))
        return not bool(exists)
    finally:
        db.close()


def tokens(s):
    return re.findall(r"[^\W_]+", s.casefold())


def page_index(db):
    """Connection-local lookup. FTS5 cannot index its doc metadata column."""
    db.execute("drop table if exists temp.page_lookup")
    db.execute("create temp table page_lookup as select rowid pid,doc from pages")
    db.execute("create index temp.by_document on page_lookup(doc,pid)")


def search(db, query="", doc=None, *, grouped=False, folder="", mode=0):
    preferred = bool(
        re.search(
            r"\b(?:norm(?:en)?|sia|din|iso)\b|\b\d+\.\d+\.\d+\b", query, re.IGNORECASE
        )
    )
    ref = re.search(
        r"\b(sia|din|iso)[ -]*(?:norm[ -]*)?(\d{2,6})(?::(\d{4}))?\b", query, re.I
    )
    if ref:
        query = query[: ref.start()] + " " + query[ref.end() :]
    query = re.sub(r"\b(?:norm(?:en)?|sia|din|iso)\b", " ", query, flags=re.IGNORECASE)
    if preferred:
        query = re.sub(
            r"\b(?:was|sagt|die|der|den|zu|laut|nach|gemäss|in|steht|zum)\b",
            " ",
            query,
            flags=re.IGNORECASE,
        )
    words = tokens(query)
    where = []
    args = []
    if doc:
        where.append("doc=?")
        args.append(doc)
    if grouped and (doc or folder):
        # Unary + keeps SQLite from restarting the FTS scan once per candidate rowid.
        if doc:
            where.append("+pages.rowid in (select pid from page_lookup where doc=?)")
            args.append(doc)
        else:
            where.append("""+pages.rowid in (select pid from page_lookup where doc in
                (select doc from placement where folder=? or instr(folder,? || '/')=1))""")
            args.extend((folder, folder))
    if mode:
        condition = [
            "",
            "checked=0 and (warning<>'' or kind<>'')",
            "checked=0 and kind<>''",
            "1",
            "checked=1",
        ][mode]
        test = "not exists" if mode == 3 else "exists"
        where.append(
            f"{test} (select 1 from review r where r.doc=pages.doc and r.number=pages.number and {condition})"
        )
    if ref:
        # The identifier selects standards by filename. Keep course material for comparison.
        clause = "lower(name) like ?"
        args.append("%" + ref[1].lower() + "%" + ref[2] + "%" + (ref[3] or "") + "%")
        if words:
            where.append("(standard=0 or (" + clause + "))")
        else:
            where.append(
                "((standard=1 and "
                + clause
                + ") or (standard=0 and pages.rowid in (select rowid from pages where pages match ?)))"
            )
            args.append(ref[1] + " AND " + ref[2])
    if words:
        where.append("pages match ?")
        args.append(" AND ".join('"' + w + '"*' for w in words))
    if grouped:
        # Order within each PDF by relevance and page number. Return one row per PDF.
        score = "bm25(pages)" if words else "0"
        join = " join documents on doc=id" if ref else ""
        filters = " where " + " and ".join(where) if where else ""
        sql = f"""with hits as (
                select doc,number,{score} as score from pages{join}{filters}
                order by score,number
            ), grouped as (
                select doc,min(score) best,group_concat(number) numbers from hits group by doc
            )
            select doc,name,standard,total,numbers from grouped join documents on id=doc
            order by best,name,doc"""
        return preferred, words, db.execute(sql, args)
    order = "rank," if words else ""
    sql = "select pages.rowid as pid,doc,number,method,name,standard,model,total from pages join documents on doc=id"
    if where:
        sql += " where " + " AND ".join(where)
    rows = db.execute(sql + " order by " + order + "name,number", args).fetchall()
    return preferred, words, rows


def export(root, destination):
    db = connect(root)
    try:
        with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
            path = Path(temp) / "library.sqlite"
            # Rebuild without machine-specific source paths, including deleted SQLite pages.
            snapshot = sqlite3.connect(Path(temp) / "snapshot.sqlite")
            try:
                db.backup(snapshot)
                for table in [
                    "sources",
                    "originals",
                    "mapping",
                    "settings",
                    "excluded",
                ]:
                    snapshot.execute("delete from " + table)
                snapshot.execute("insert into settings values(30)")
                snapshot.commit()
                snapshot.execute("vacuum into ?", (str(path),))
            finally:
                snapshot.close()
            archive = Path(temp) / "data.zip"
            with zipfile.ZipFile(archive, "w", allowZip64=True) as z:
                z.write(path, "library.sqlite", zipfile.ZIP_DEFLATED)
                docs = [dict(r) for r in db.execute("select * from documents")]
                for d in docs:
                    name = "pdf/" + d["id"] + ".pdf"
                    file = resolve_pdf(root, db, d["id"])
                    if digest(file) != d["id"]:
                        raise ValueError("PDF beschädigt: " + d["name"])
                    z.write(file, name)
                    if digest(file) != d["id"]:
                        raise ValueError("PDF während des Exports geändert")
                z.writestr(
                    "manifest.json",
                    json.dumps(
                        dict(version=1, documents=docs, index_sha256=digest(path))
                    ),
                )
            archive.replace(destination)
    finally:
        db.close()
