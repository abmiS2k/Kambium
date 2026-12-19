"""Discovery is read-only. Each changed PDF is indexed in one transaction."""

import os
from pathlib import Path

from library import connect, ingest
from structure import ensure_folder, stamp


class Cancelled(Exception):
    pass


def discover(base, root, progress, blocked):
    if not base.is_dir() or base.is_symlink():
        raise OSError(f"Quelle nicht erreichbar · {base}")
    for current, dirs, files in os.walk(base, onerror=blocked, followlinks=False):
        location = Path(current)
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and not (location / d).is_symlink()
            and location / d != root
        )
        progress(f"Ordner durchsuchen · {location.name}")
        for name in sorted(files):
            p = location / name
            if (
                not name.startswith(".")
                and p.suffix.lower() == ".pdf"
                and not p.is_symlink()
                and p.is_file()
            ):
                yield p


def import_batch(
    root,
    selection,
    notify,
    cancelled=lambda: False,
    *,
    keep=True,
    folder=None,
    watch=True,
    automatic=False,
):
    paths = []
    errors = []
    added = duplicates = 0

    def progress(message):
        if cancelled():
            raise Cancelled
        notify(message)

    def blocked(error):
        errors.append(str(error))

    db = connect(root)
    try:
        directory = isinstance(selection, Path)
        bases = [selection] if directory else [Path(f) for f in selection]
        library = root.resolve()
        for item in bases:
            base = item.resolve()
            if base.is_relative_to(library):
                raise ValueError(
                    "Bitte eine Quelle ausserhalb der Werkblatt-Bibliothek wählen."
                )
            target = folder if folder is not None else (base.name if directory else "")
            if not automatic:
                with db:
                    ensure_folder(db, target)
                    previous = db.execute(
                        "select folder from sources where path=?", (str(base),)
                    ).fetchone()
                    if previous and previous[0] != target:
                        db.execute("delete from mapping where source=?", (str(base),))
                    db.execute(
                        "insert or replace into sources values(?,?,?,?,?)",
                        (str(base), target, int(keep), int(watch), int(directory)),
                    )
            files = discover(base, library, progress, blocked) if directory else [base]
            for path in files:
                label = str(path.relative_to(base.parent)) if directory else path.name
                if automatic:
                    old = db.execute(
                        "select doc,stamp from originals where path=?", (str(path),)
                    ).fetchone()
                    if (
                        old
                        and old["stamp"] == stamp(path)
                        and (
                            not keep
                            or (library / "pdf" / (old["doc"] + ".pdf")).exists()
                        )
                    ):
                        continue
                paths.append((path, label, str(base), target))
        for idx, (path, label, source, target) in enumerate(paths, 1):

            def report(message):
                progress(f"PDF {idx} / {len(paths)} · {message}")

            report(label)
            try:
                if ingest(
                    root,
                    path,
                    path.name.upper().startswith(("SIA", "DIN", "SN_", "ISO")),
                    notify=report,
                    label=label,
                    keep=keep,
                    source=source,
                    folder=target,
                    automatic=automatic,
                ):
                    added += 1
                else:
                    duplicates += 1
            except Cancelled:
                raise
            except Exception as exc:
                errors.append(f"{label} · {exc}")
        status = (
            ("Quellen geprüft" if automatic else "Import beendet")
            if paths or automatic
            else "Keine PDFs gefunden"
        )
    except Cancelled:
        if not automatic:
            with db:
                db.executemany(
                    "update sources set enabled=0 where path=?",
                    [(str(b.resolve()),) for b in bases],
                )
        status = "Import abgebrochen · Quellen pausiert"
    finally:
        db.close()
    summary = f"{status} · {added} neu · {duplicates} Duplikate · {len(errors)} Fehler"
    if errors:
        raise ValueError(
            summary
            + "\n\n"
            + "\n".join(errors[:15])
            + ("\nWeitere Fehler …" if len(errors) > 15 else "")
        )
    return added if automatic else summary


def synchronize(root, notify, cancelled=lambda: False):
    db = connect(root)
    try:
        sources = db.execute("select * from sources where enabled=1").fetchall()
    finally:
        db.close()
    errors = []
    reports = []
    for row in sources:
        if cancelled():
            return "Prüfung abgebrochen"
        p = Path(row["path"])
        try:
            if p.is_symlink() or p.resolve() != p or not p.exists():
                raise OSError(f"Quelle nicht verfügbar · {p}")
            reports.append(
                import_batch(
                    root,
                    p if row["directory"] else [p],
                    notify,
                    cancelled,
                    keep=row["keep"],
                    folder=row["folder"],
                    automatic=True,
                )
            )
        except Exception as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError("\n".join(errors))
    if cancelled():
        return "Prüfung abgebrochen"
    count = sum(reports)
    return f"{len(sources)} Quellen geprüft · {count} neue oder geänderte PDFs"
