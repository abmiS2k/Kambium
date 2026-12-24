"""Explicit scope and access checks for Hermes jobs started in the assistant."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import fast_analysis
import fast_job
from hermes_library import access
from library import connect, page_index
from semantic_index import Index


@dataclass(frozen=True)
class Profile:
    root: Path
    config: dict

    def __str__(self):
        return "Hermes"

    def check(self):
        if not access(self.root) or self.config != fast_job.read(
            self.root, fast_job.CONFIG
        ):
            raise ValueError(
                "Hermes-Freigabe oder Modell geändert. Bitte erneut prüfen."
            )
        if not self.config.get("model") or self.config.get("runtime") not in (
            "hermes",
            "rapid-mlx",
        ):
            raise ValueError("Unter Einstellungen → Hermes ein lokales Modell wählen.")

    def image(self, payload):
        import hermes_runtime

        self.check()
        if not self.config.get("vision"):
            raise ValueError("Seitenbilder für Hermes sind deaktiviert.")
        result = hermes_runtime.run(
            payload, self.check, rapid=self.config.get("runtime") == "rapid-mlx"
        )
        self.check()
        return result

    def analyze(self, key, number, missing, notify, cancelled, emit):
        def check():
            if cancelled():
                raise InterruptedError
            self.check()

        with closing(connect(self.root)) as db:
            check()
            page_index(db)
            keys = [
                tuple(r)
                for r in db.execute(
                    """select doc,number from pages
            where (?1 is null or doc=?1) and (?2 is null or number=?2)
            and (?3=0 or coalesce(notes,'')='' or model='Grafikanalyse') order by doc,number""",
                    (key, number, missing),
                )
            ]
            if not keys:
                return "Keine offenen Seiten."
            notify("Bibliothek für den Vergleich vorbereiten …")
            index = Index(db, lambda _: check())
            import time
            import uuid

            audit = (uuid.uuid4().hex, time.time(), "Eigener Hermes-Auftrag")
            lean = fast_analysis.compact_mode(self.config)
            saved = done = 0
            for group in fast_analysis.groups(
                self.root, db, index, keys, self.config["vision"], check, lean=lean
            ):
                check()
                notify(f"Hermes · {done} von {len(keys)} Seiten")
                saved += fast_analysis.analyze(
                    db,
                    self.config | dict(replace=not missing, lean=lean, _audit=audit),
                    group,
                    check,
                    lambda _: None,
                )
                done += max(len(group), 1)
                emit(done * 100 // len(keys), None)
            if saved and lean:
                import knowledge

                notify("Wissensnetz lokal aktualisieren …")
                knowledge.rebuild(db, check)
            return f"Hermes · {saved} von {len(keys)} gespeichert · {len(keys) - saved} ohne neue Antwort"


def profile(root):
    return Profile(root, fast_job.read(root, fast_job.CONFIG))
