"""Recursive discovery and interruptible per-file transactions."""

import os
from pathlib import Path

from library import ingest


class Cancelled(Exception):
    pass


def import_batch(root, selection, notify, cancelled=lambda: False):
    paths = []
    errors = []
    added = duplicates = 0

    def progress(message):
        if cancelled():
            raise Cancelled
        notify(message)

    def blocked(error):
        errors.append(str(error))

    try:
        if isinstance(selection, Path):
            base = selection.resolve()
            library = root.resolve()
            if base.is_relative_to(library):
                raise ValueError(
                    "Bitte einen Quellordner ausserhalb der Werkblatt-Bibliothek wählen."
                )
            for current, dirs, files in os.walk(
                base, onerror=blocked, followlinks=False
            ):
                location = Path(current)
                dirs[:] = sorted(
                    d
                    for d in dirs
                    if not d.startswith(".")
                    and not (location / d).is_symlink()
                    and location / d != library
                )
                progress(f"Ordner durchsuchen · {len(paths)} PDFs gefunden")
                for name in sorted(files):
                    p = location / name
                    if (
                        name.startswith(".")
                        or p.suffix.lower() != ".pdf"
                        or p.is_symlink()
                    ):
                        continue
                    if p.is_file():
                        paths.append((p, str(p.relative_to(base.parent))))
        else:
            paths = [(Path(f), Path(f).name) for f in selection]
        for idx, (path, label) in enumerate(paths, 1):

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
                ):
                    added += 1
                else:
                    duplicates += 1
            except Cancelled:
                raise
            except Exception as exc:
                errors.append(f"{label} · {exc}")
        status = "Import beendet" if paths else "Keine PDFs gefunden"
    except Cancelled:
        status = "Import abgebrochen"
    summary = f"{status} · {added} neu · {duplicates} Duplikate · {len(errors)} Fehler"
    if errors:
        raise ValueError(
            summary
            + "\n\n"
            + "\n".join(errors[:15])
            + ("\nWeitere Fehler …" if len(errors) > 15 else "")
        )
    return summary
