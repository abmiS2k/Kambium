from concurrent.futures.process import BrokenProcessPool
from time import monotonic

from parallel import plans, worker_count

"""Discovery is read-only. Each changed PDF is indexed in one transaction."""

import os
from pathlib import Path

from library import connect, ingest, pdf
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
    workers=None,
    metrics=None,
    vision=None,
    category=None,
):
    start = monotonic()
    workers = worker_count() if workers is None else max(1, min(workers, 12))
    prepared = None
    paths = []
    weights = []
    aborted = False
    errors = []
    added = duplicates = 0
    visual_keys = set()
    visual_report = ""

    def check():
        if cancelled():
            raise Cancelled

    def progress(message):
        check()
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
                    "Bitte eine Quelle ausserhalb der Kambium-Bibliothek wählen."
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
                    db.execute("delete from source_category where path=?", (str(base),))
                    if category is not None:
                        db.execute(
                            "insert into source_category values(?,?)",
                            (str(base), category),
                        )
            files = discover(base, library, progress, blocked) if directory else [base]
            for path in files:
                label = str(path.relative_to(base.parent)) if directory else path.name
                if automatic:
                    if db.execute(
                        "select 1 from excluded where path=?", (str(path),)
                    ).fetchone():
                        continue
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
        if metrics:
            for i, (path, *_) in enumerate(paths, 1):
                progress(f"Seiten zählen · PDF {i} / {len(paths)}")
                weight = 1
                try:
                    # An unchanged file needs only a metadata check.
                    known = db.execute(
                        "select 1 from originals where path=? and stamp=?",
                        (str(path), stamp(path)),
                    ).fetchone()
                    if not known and path.suffix.lower() not in pdf.IMAGE_SUFFIXES:
                        with pdf.open(path) as d:
                            weight = max(1, len(d))
                except Exception:
                    pass  # ingest reports the specific file error
                weights.append(weight)
            metrics.begin(weights, workers, keep)
        parallel_paths = [
            entry
            for entry in paths
            if entry[0].suffix.lower() not in pdf.IMAGE_SUFFIXES
        ]
        if workers > 1 and parallel_paths:
            progress(f"Import vorbereiten · bis zu {workers} Prozesse")
            prepared = plans(db, parallel_paths, workers, check)
        for idx, (path, label, source, target) in enumerate(paths, 1):
            if metrics:
                metrics.start_file(weights[idx - 1])

            def report(message):
                progress(
                    f"PDF {idx} / {len(paths)} · {message} · {monotonic() - start:.0f} s"
                )

            report(label)
            committed = False
            try:
                batch = (
                    next(prepared)
                    if prepared and path.suffix.lower() not in pdf.IMAGE_SUFFIXES
                    else None
                )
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
                    prepared=batch,
                    check=check,
                    metrics=metrics,
                ):
                    committed = True
                    added += 1
                else:
                    duplicates += 1
                if vision and not automatic:
                    row = db.execute(
                        "select doc from originals where path=?", (str(path),)
                    ).fetchone()
                    if row:
                        visual_keys.add(row[0])
            except Cancelled:
                raise
            except BrokenProcessPool:
                if prepared:
                    prepared.close()
                    prepared = None
                errors.append(
                    f"{label} · Importprozess beendet. Restliche PDFs werden einzeln verarbeitet."
                )
            except Exception as exc:
                errors.append(f"{label} · {exc}")
            if metrics:
                metrics.finish_file(weights[idx - 1], committed)
        if prepared:
            prepared.close()
            prepared = None
        if visual_keys and not cancelled():
            from graphics_analysis import scan_graphics

            try:
                visual_report = scan_graphics(
                    root,
                    notify,
                    cancelled,
                    metrics.emit if metrics else lambda *a: None,
                    keys=visual_keys,
                    ocr=False,
                    vision=vision,
                )
            except Exception as exc:
                visual_report = (
                    f"Bildbeschreibung gestoppt · {exc} · Import bleibt erhalten"
                )
            if cancelled():
                aborted = True
        status = (
            ("Quellen geprüft" if automatic else "Import beendet")
            if paths or automatic
            else "Keine PDFs gefunden"
        )
    except Cancelled:
        aborted = True
        if not automatic:
            with db:
                db.executemany(
                    "update sources set enabled=0 where path=?",
                    [(str(b.resolve()),) for b in bases],
                )
        status = "Import abgebrochen · Quellen pausiert"
    finally:
        if prepared:
            prepared.close()
        db.close()
    summary = f"{status} · {added} neu · {duplicates} Duplikate · {len(errors)} Fehler · {monotonic() - start:.1f} s"
    if metrics:
        metrics.finish(status, added, duplicates, len(errors), aborted)
    if visual_report:
        summary += "\n" + visual_report
        if metrics:
            metrics.report += "\n\n" + visual_report
    if errors:
        raise ValueError(
            summary
            + "\n\n"
            + "\n".join(errors[:15])
            + ("\nWeitere Fehler …" if len(errors) > 15 else "")
        )
    return added if automatic else summary


def background_sync(root, notify, cancelled):
    import fast_job

    paused = "Automatische Quellenprüfung pausiert · Analyse läuft"

    # Progress files are replaced atomically. Avoid decoding the same long
    # run report for every folder, page and OCR scheduler checkpoint.
    idle = None

    def stop():
        nonlocal idle
        if cancelled():
            return True
        try:
            info = (root / fast_job.STATE).stat()
        except FileNotFoundError:
            return False
        revision = info.st_ino, info.st_mtime_ns
        if revision != idle:
            if fast_job.active(root):
                return True
            idle = revision
        return False

    try:
        with fast_job.lock(root, fast_job.SOURCE_LOCK):
            if fast_job.active(root):
                return paused
            result = synchronize(root, notify, stop)
            return paused if fast_job.active(root) else result
    except fast_job.engine.Problem:
        return "Automatische Quellenprüfung bereits belegt"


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
