import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from time import monotonic

import categories
import formulas
import pdf_backend as pdf
from quality import inspect_page, install, record
from retrieval import install_terms, update_pairs
from retrieval import page_index as page_index
from retrieval import search as search
from retrieval import tokens as tokens
from storage_upgrade import HOME as HOME
from storage_upgrade import prepare
from structure import destination, migrate, resolve_pdf, stamp


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def connect(root):
    if root == HOME:
        prepare(root)
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "library.sqlite", timeout=15)
    db.row_factory = sqlite3.Row
    version = db.execute("pragma user_version").fetchone()[0]
    if version > 2:
        raise ValueError("Neuere Bibliotheksversion")
    if version == 2:
        install(db)
        install_terms(db)
        categories.install(db)
        formulas.install(db)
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
        install_terms(db)
        categories.install(db)
        formulas.install(db)
        return db
    db.execute("pragma journal_mode=WAL")
    db.executescript("""
 CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,name TEXT,standard INTEGER,total INTEGER);
 CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(doc UNINDEXED,number UNINDEXED,method UNINDEXED,body,notes,model UNINDEXED,boxes UNINDEXED, tokenize='unicode61 remove_diacritics 2');
 PRAGMA user_version=1;
 """)
    migrate(db)
    categories.install(db)
    install(db)
    install_terms(db)
    formulas.install(db)
    return db


def extract(page, force=False):
    method, text, boxes = page.extract(force)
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
    check=lambda: None,
):
    path = Path(path).absolute()
    if source is not None:
        source = str(source)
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
        image_data = (
            pdf.image_page(path) if path.suffix.lower() in pdf.IMAGE_SUFFIXES else None
        )
        key = (
            hashlib.sha256(image_data).hexdigest()
            if image_data
            else (
                plan.key
                if plan
                else (old["doc"] if old and old["stamp"] == before else digest(path))
            )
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
                with (
                    pdf.open(stream=image_data) if image_data else pdf.open(path)
                ) as doc:
                    if not len(doc):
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
                    previous_type = db.execute(
                        "select category from classification where doc=?", (previous,)
                    ).fetchone()
                    source_type = db.execute(
                        "select category from source_category where path=?", (source,)
                    ).fetchone()
                    if selected_type := previous_type or source_type:
                        categories.assign(db, [key], selected_type[0])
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
                        update_pairs(db, key, i, body)
                        record(db, key, i, review)
                        formulas.index_page(db, key, i, body)
                        if metrics:
                            metrics.page(method, elapsed, pid, review)
            elif not automatic and source:
                db.execute(
                    "update placement set folder=? where doc=? and manual=0",
                    (target, key),
                )
            check()
            if (keep or image_data) and not local.exists():
                tmp = Path(temp) / "source.pdf"
                if image_data:
                    tmp.write_bytes(image_data)
                else:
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
            check()
        return not bool(exists)
    finally:
        db.close()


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
                    "run_results",
                    "dismissed_runs",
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
