"""Virtual folders are slash-separated names, never filesystem destinations."""

from pathlib import Path


def ensure_folder(db, name):
    for i in range(1, len(name.split("/")) + 1):
        part = "/".join(name.split("/")[:i])
        if part:
            db.execute("insert or ignore into folders values(?)", (part,))


def folders(db):
    return [
        r[0]
        for r in db.execute("select name from folders order by name collate nocase")
    ]


def under(folder, parent):
    return not parent or folder == parent or folder.startswith(parent + "/")


def change_folder(db, old, new):
    # All paths here are virtual. Empty old means create.
    if not new or any(not v.strip() or v in (".", "..") for v in new.split("/")):
        raise ValueError("Ungültiger Ordnername")
    if new in folders(db) or (old and under(new, old)):
        raise ValueError("Ziel existiert bereits oder liegt im eigenen Unterordner.")
    with db:
        ensure_folder(db, new)
        if not old:
            return
        for table, col in [
            ("placement", "folder"),
            ("sources", "folder"),
            ("mapping", "folder"),
            ("folders", "name"),
        ]:
            # temporary new root was inserted above
            if table == "folders":
                db.execute("delete from folders where name=?", (new,))
            db.execute(
                f"update {table} set {col}=? || substr({col},?) where {col}=? or substr({col},1,?)=?",
                (new, len(old) + 1, old, len(old) + 1, old + "/"),
            )


def assign(db, key, folder):
    with db:
        ensure_folder(db, folder)
        db.execute("insert or replace into placement values(?,?,1)", (key, folder))


def destination(db, source, path, base):
    if not source or source == str(path):
        return base
    current = base
    relative = Path()
    for part in path.parent.relative_to(source).parts:
        relative /= part
        saved = db.execute(
            "select folder from mapping where source=? and relative=?",
            (source, str(relative)),
        ).fetchone()
        current = saved[0] if saved else "/".join(filter(None, [current, part]))
        db.execute(
            "insert or ignore into mapping values(?,?,?)",
            (source, str(relative), current),
        )
    ensure_folder(db, current)
    return current


def stamp(path):
    info = path.stat()
    return f"{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}:{info.st_ino}"


def resolve_pdf(root, db, key):
    local = root / "pdf" / (key + ".pdf")
    if local.is_file():
        return local
    for path, old in db.execute("select path,stamp from originals where doc=?", (key,)):
        try:
            p = Path(path)
            if not p.is_symlink() and stamp(p) == old:
                return p
        except OSError:
            continue
    raise FileNotFoundError(
        "Original nicht verfügbar oder geändert. Quelle verbinden und prüfen."
    )


def migrate(db):
    db.executescript("""
 BEGIN IMMEDIATE;
 CREATE TABLE IF NOT EXISTS folders(name TEXT PRIMARY KEY);
 CREATE TABLE IF NOT EXISTS placement(doc TEXT PRIMARY KEY, folder TEXT, manual INTEGER);
 CREATE TABLE IF NOT EXISTS sources(path TEXT PRIMARY KEY, folder TEXT, keep INTEGER, enabled INTEGER, directory INTEGER);
 CREATE TABLE IF NOT EXISTS originals(path TEXT PRIMARY KEY, doc TEXT, stamp TEXT);
 CREATE INDEX IF NOT EXISTS original_doc ON originals(doc);
 CREATE TABLE IF NOT EXISTS mapping(source TEXT, relative TEXT,folder TEXT,PRIMARY KEY(source,relative));
 CREATE TABLE IF NOT EXISTS settings(minutes INTEGER);
 INSERT INTO settings SELECT 30 WHERE NOT EXISTS(SELECT 1 FROM settings);
 """)
    try:
        for key, name in db.execute("select id,name from documents").fetchall():
            folder = name.rpartition("/")[0]
            ensure_folder(db, folder)
            db.execute("insert or ignore into placement values(?,?,0)", (key, folder))
        db.execute("pragma user_version=2")
        db.commit()
    except Exception:
        db.rollback()
        raise


def remove_entries(db, keys, folder=None):
    """Discard index entries only. Never unlink a PDF or delete a watched source."""
    keys = set(keys)
    if folder is not None:
        if not folder or folder not in folders(db):
            raise ValueError("Bitte einen Bibliotheksordner wählen.")
        keys.update(
            k
            for k, f in db.execute("select doc,folder from placement")
            if under(f, folder)
        )
    with db:
        db.execute("create temp table if not exists discarded(id text primary key)")
        db.execute("delete from discarded")
        db.executemany("insert into discarded values(?)", [(k,) for k in keys])
        db.execute(
            "insert or ignore into excluded select path from originals where doc in discarded"
        )
        db.execute("delete from originals where doc in discarded")
        db.execute("delete from pages where doc in discarded")
        db.execute("delete from placement where doc in discarded")
        removed = db.execute("delete from documents where id in discarded").rowcount
        db.execute("delete from discarded")
        if folder:
            # Keep source settings but pause direct watchers for this subtree.
            for name in folders(db):
                if under(name, folder):
                    db.execute("update sources set enabled=0 where folder=?", (name,))
                    db.execute("delete from mapping where folder=?", (name,))
                    db.execute("delete from folders where name=?", (name,))
    return removed
