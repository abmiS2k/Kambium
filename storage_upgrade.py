"""One-way compatibility with installations through 0.34."""

import fcntl
from pathlib import Path

LEGACY = "Werkblatt"
OLD_ID = "ch." + LEGACY.lower() + ".import"
OLD_SERVICE = (OLD_ID + ".hermes").encode()
HOME = Path.home() / "Library" / "Application Support" / "Kambium" / "Bibliothek"


def prepare(root=HOME):
    old = root.parent.parent / LEGACY
    if not old.exists():
        return
    root.parent.mkdir(parents=True, exist_ok=True)
    with (root.parent / ".migration.lock").open("a") as gate:
        fcntl.flock(gate, fcntl.LOCK_EX)
        if not old.exists():
            return
        if old.is_symlink() or not (old / "library.sqlite").is_file():
            return
        if root.is_symlink() or (root.exists() and any(root.iterdir())):
            raise ValueError(
                "Zwei Bibliotheken gefunden. Vor dem Start beide Ordner sichern und den früheren Ordner aus Application Support verschieben. Es wurde nichts überschrieben."
            )
        with (old / "llama-worker.lock").open("a") as worker:
            try:
                fcntl.flock(worker, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError(
                    "Die frühere Analyse läuft noch. Bitte zuerst pausieren und Kambium neu öffnen."
                ) from None
            # Same filesystem, including SQLite journal and copied PDFs.
            old.rename(root)
