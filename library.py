import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

import pymupdf as pdf

DATA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "tessdata"
HOME = Path.home() / "Library" / "Application Support" / "Werkblatt"


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def connect(root):
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "library.sqlite", timeout=15)
    db.row_factory = sqlite3.Row
    if db.execute("pragma user_version").fetchone()[0] == 1:
        return db
    db.execute("pragma journal_mode=WAL")
    db.executescript("""
 CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,name TEXT,standard INTEGER,total INTEGER);
 CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(doc UNINDEXED,number UNINDEXED,method UNINDEXED,body,notes,model UNINDEXED,boxes UNINDEXED, tokenize='unicode61 remove_diacritics 2');
 PRAGMA user_version=1;
 """)
    return db


def extract(page, force=False):
    text = page.get_text()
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
    tp = None
    if use:
        tp = page.get_textpage_ocr(
            language="deu+eng", dpi=190, full=True, tessdata=str(DATA)
        )
        text = page.get_text(textpage=tp)
    boxes = []
    for x, y, u, v, w, *_ in page.get_text("words", textpage=tp):
        r = pdf.Rect(x, y, u, v) * page.rotation_matrix
        boxes.append(
            [
                w,
                *[
                    round(a / b, 6)
                    for a, b in zip(r, [page.rect.width, page.rect.height] * 2)
                ],
            ]
        )
    return "OCR" if use else "PDF", text, json.dumps(boxes, ensure_ascii=False)


def ingest(root, path, standard=False, force=False, notify=lambda s: None, label=None):
    db = connect(root)
    try:
        with tempfile.TemporaryDirectory(dir=root) as temp:
            tmp = Path(temp) / "source.pdf"
            shutil.copyfile(path, tmp)
            key = digest(tmp)
            if db.execute("select 1 from documents where id=?", (key,)).fetchone():
                return False
            with pdf.open(tmp) as doc, db:
                if doc.needs_pass or not doc.is_pdf or not len(doc):
                    raise ValueError("PDF leer, ungültig oder passwortgeschützt")
                db.execute(
                    "insert into documents values(?,?,?,?)",
                    (key, label or path.name, int(standard), len(doc)),
                )
                for i, page in enumerate(doc, 1):
                    notify(f"{path.name} · Seite {i} / {len(doc)}")
                    method, body, boxes = extract(page, force)
                    db.execute(
                        "insert into pages values(?,?,?,?,'','',?)",
                        (key, i, method, body, boxes),
                    )
                tmp.replace(root / "pdf" / (key + ".pdf"))
            return True
    finally:
        db.close()


def tokens(s):
    return re.findall(r"[^\W_]+", s.casefold())


def search(db, query="", doc=None):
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
    order = "rank," if words else ""
    sql = "select pages.rowid as pid,doc,number,method,name,standard,model from pages join documents on doc=id"
    if where:
        sql += " where " + " AND ".join(where)
    rows = db.execute(sql + " order by " + order + "name,number", args).fetchall()
    return preferred, words, rows


def export(root, destination):
    db = connect(root)
    try:
        with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
            path = Path(temp) / "library.sqlite"
            db.execute("vacuum into ?", (str(path),))
            archive = Path(temp) / "data.zip"
            with zipfile.ZipFile(archive, "w", allowZip64=True) as z:
                z.write(path, "library.sqlite", zipfile.ZIP_DEFLATED)
                docs = [dict(r) for r in db.execute("select * from documents")]
                for d in docs:
                    name = "pdf/" + d["id"] + ".pdf"
                    if digest(root / name) != d["id"]:
                        raise ValueError("PDF beschädigt: " + d["name"])
                    z.write(root / name, name)
                z.writestr(
                    "manifest.json",
                    json.dumps(
                        dict(version=1, documents=docs, index_sha256=digest(path))
                    ),
                )
            archive.replace(destination)
    finally:
        db.close()
