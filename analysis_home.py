"""One place to run and monitor local jobs, including jobs started from Hermes."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout

import batch_metrics
import fast_job as job
from hermes_library import access, stats
from kambium_ui import Picker, btn, label, named, progress, task


def phase_progress(state):
    if state["phase"] in ("Indexierung", "Vernetzung"):
        return state["indexed"], state["library"]
    return state["attempted"], state["total"]


class Home:
    def __init__(self, flow):
        from analysis_flow import fmt
        from hermes_workspace import results

        self.flow = flow
        self.w = flow.w
        self.root = self.w.root
        self.snapshot = None
        self.fmt = fmt
        box = flow.card()
        row = QHBoxLayout()
        row.addWidget(named(label("Hermes · Schnellanalyse"), "subTitle"), 1)
        self.settings = btn("Modell ändern", self.configure, "settings-2")
        row.addWidget(self.settings)
        box.addLayout(row)
        self.library = label("")
        self.coverage = progress()
        self.model = named(label(""), "muted")
        self.status = named(label(""), "flowTitle")
        self.bar = progress()
        self.hint = named(label(""), "muted")
        for control in [
            self.library,
            self.coverage,
            self.model,
            self.status,
            self.bar,
            self.hint,
        ]:
            box.addWidget(control)
        actions = QHBoxLayout()
        self.limit = Picker()
        self.limit.setAccessibleName("Offene Seiten für die Schnellanalyse")
        for name, n in [
            ("Test · bis zu 3 Seiten", 3),
            ("Bis zu 100 Seiten", 100),
            ("Alle offenen Seiten", 0),
        ]:
            self.limit.addItem(name, n)
        self.more = btn("Laufdetails", self.details, "chevron-down")
        self.more.setCheckable(True)
        self.primary = btn("", self.execute, style="primary")
        self.results = btn("Hermes-Ergebnisse", lambda: results(self.w), style="action")
        actions.addWidget(self.limit)
        row.insertWidget(1, self.more)
        actions.addStretch()
        actions.addWidget(self.results)
        actions.addWidget(self.primary)
        box.addLayout(actions)
        self.metrics = label("")
        self.error = label("")
        self.error.hide()
        box.addWidget(self.metrics)
        box.addWidget(self.error)
        self.chat_card = task(
            flow.box,
            "cloud",
            "ChatGPT",
            "Bibliothek über dein ChatGPT-Konto analysieren. Vor der Übertragung wählst du Modell und Umfang der Freigabe.",
            "Analyse planen",
            lambda: flow.library_analysis(True),
        )
        self.network_card = task(
            flow.box,
            "book-open",
            "Wissensnetz",
            "Vorhandene Inhalte ohne erneute KI-Analyse verknüpfen, Originale vergleichen und Werte prüfen.",
            "Netz öffnen",
            lambda: self.w.navigate(7),
        )
        self.custom_card = task(
            flow.box,
            "file-search",
            "Eigener Auftrag",
            "Seite, PDF oder Bibliothek neu analysieren. Wähle «Vorhandene Analysen ersetzen» oder ergänze OCR und Handschrift.",
            "Auftrag planen",
            flow.custom,
        )
        self.timer = QTimer(flow.widget_parent)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def configure(self):
        from fast_workspace import screen

        screen(self.w)
        self.refresh()

    def details(self):
        self.metrics.setVisible(self.more.isChecked() and not self.more.isHidden())

    def refresh(self):
        if self.snapshot is not None and (
            self.flow.step != 6 or not self.flow.isVisible()
        ):
            return
        s = job.status(self.root)
        phase = s["phase"]
        active = phase in job.ACTIVE
        cfg = job.read(self.root, job.CONFIG)
        allowed = access(self.root)
        revision = self.flow.version()
        if revision != self.snapshot:
            self.snapshot = revision
            self.counts = stats(self.w.db)
        c = self.counts
        n = self.fmt
        remaining = c["remaining"]
        self.library.setText(
            f"{n(c['done'])} von {n(c['pages'])} Seiten analysiert   ·   {n(remaining)} offen   ·   {n(c['links'])} Querverweise"
        )
        self.coverage.setRange(0, max(c["pages"], 1))
        self.coverage.setValue(c["done"])
        self.coverage.setAccessibleName("Analysierte Seiten")
        self.results.setVisible(bool(c["hermes_done"]))
        ready = bool(allowed and cfg.get("model") and cfg.get("runtime") == "hermes")
        self.settings.setVisible(ready and not active and bool(remaining))
        self.model.setVisible(ready)
        self.model.setText(
            "  ·  ".join(
                filter(
                    None,
                    [
                        cfg.get("model"),
                        cfg.get("light"),
                        "Mit Seitenbildern" if cfg.get("vision") else "Nur Text",
                    ],
                )
            )
        )
        self.status.setVisible("total" in s)
        self.bar.setVisible(active)
        self.more.setVisible("total" in s)
        if "total" in s:
            done, total = phase_progress(s)
            self.bar.setRange(0, total)
            self.bar.setValue(done)
            self.bar.setAccessibleName("Fortschritt des Auftrags")
            heading = (
                "Aktueller Lauf · " + phase if active else "Letzter Lauf · " + phase
            )
            detail = (
                f"{n(done)} von {n(total)} Seiten"
                if total
                else "Vorbereitung"
                if active
                else "Keine offenen Seiten"
            )
            rate = f" · {100 * done / total:.0f} %" if total else ""
            self.status.setText(
                f"{heading}   ·   {detail}{rate}   ·   {n(s['saved'])} gespeichert"
            )
            tokens = (
                f"{n(s['input_tokens'])} Tokens ein / {n(s['output_tokens'])} aus"
                if s["input_tokens"]
                else "Keine Tokenangaben vom Server"
            )
            lines = [
                f"{s['calls']} Modellaufrufe · {s['elapsed']:.0f} s · {tokens}",
                batch_metrics.details(s),
            ]
            if s.get("embedded") is not None:
                lines.append(f"{n(s['embedded'])} Seiten mit Sprachvektor")
            if s["attempted"] > s["saved"]:
                lines.append(
                    f"{n(s['attempted'] - s['saved'])} bearbeitete Seiten ohne Entwurf"
                )
            self.metrics.setText("\n".join(lines))
        self.details()
        resume = phase in ("Pausiert", "Unterbrochen", "Fehler") and (
            s.get("graph_only") or not s.get("limit") or s["attempted"] < s["limit"]
        )
        pending = active and (self.root / job.STOP).exists()
        if active:
            action, title = "pause", "Pause angefordert" if pending else "Pausieren"
            hint = "Läuft im Hintergrund weiter. Vor einem Update pausieren."
            if s.get("estimated_remaining_seconds"):
                hint = (
                    f"Noch ca. {max(1, round(s['estimated_remaining_seconds'] / 60))} Min. · "
                    + hint
                )
        elif not remaining and not resume:
            action, title = "network", "Zum Wissensnetz"
            hint = "Alle Seiten sind analysiert. Prüfe die Verknüpfungen und vergleiche die Quellen."
        elif not allowed:
            action, title = "access", "Hermes einrichten"
            hint = "Gib zuerst die Bibliothek für Hermes frei. Anschliessend wählst du das lokale Modell."
        elif not ready:
            action, title = "config", "Modell wählen"
            hint = "Wähle ein lokales Modell für die offenen Seiten der gesamten Bibliothek."
        elif resume:
            action, title = "resume", "Fortsetzen"
            hint = (
                "Vernetzung ohne weitere Modellaufrufe fortsetzen."
                if s.get("graph_only")
                else "Bereits gespeicherte Hermes-Entwürfe bleiben erhalten."
            )
        else:
            action, title = "start", "Starten"
            hint = "Offene Seiten aus allen PDFs inklusive Normen. Am Ende wird das Wissensnetz aktualisiert."
        if self.w.network.timer.isActive() and not active:
            action, title = "network", "Zum Wissensnetz"
            hint = "Das Wissensnetz wird gerade aktualisiert."
        self.network_card.setVisible(action != "network")
        self.custom_card.setVisible(not active)
        self.chat_card.setVisible(not active)
        self.limit.setVisible(action == "start")
        self.primary.setEnabled(not pending)
        self.primary.setText(title)
        self.hint.setText((s.get("error", "") + "\n" if s.get("error") else "") + hint)
        self.selection = action, s.get("run"), cfg

    def execute(self):
        from hermes_workspace import setup

        previous = self.selection
        self.refresh()
        if self.selection != previous:
            return
        action = self.selection[0]
        self.error.hide()
        if action == "network":
            return self.w.navigate(7)
        if action == "config":
            return self.configure()
        if action == "access":
            setup(self.w)
        else:
            try:
                job.command(
                    self.root,
                    action,
                    self.limit.currentData() if action == "start" else None,
                )
            except (OSError, ValueError) as exc:
                self.error.setText(str(exc))
                self.error.show()
        self.refresh()
