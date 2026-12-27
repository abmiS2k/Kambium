"""One place to run and monitor local jobs, including jobs started from Hermes."""

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPlainTextEdit

import analysis_inventory as inventory
import batch_metrics
import fast_job as job
from hermes_library import access, stats
from kambium_ui import Picker, SnapSlider, btn, label, named, progress, task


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
        self.scope = Picker()
        self.scope.setAccessibleName("Seiten nach bisheriger Analyse auswählen")
        for value, title in inventory.SCOPES.items():
            self.scope.addItem(title, value)
        box.addWidget(self.scope)
        self.limit = SnapSlider((3, 10, 25, 50, 100, 250, 500, 1000, 5000), "Seiten")
        self.limit.setAccessibleName("Umfang der Schnellanalyse")
        self.limit_scope = None
        box.addWidget(self.limit)
        self.more = btn("Laufdetails", self.details, "chevron-down")
        self.more.setCheckable(True)
        self.primary = btn("", self.execute, style="primary")
        self.results = btn("Hermes-Ergebnisse", lambda: results(self.w), style="action")
        row.insertWidget(1, self.more)
        actions.addStretch()
        self.plan = btn("Neu planen", self.toggle_plan)
        self.planning_run = None
        actions.addWidget(self.plan)
        actions.addWidget(self.results)
        actions.addWidget(self.primary)
        box.addLayout(actions)
        self.metrics = label("")
        self.error = label("")
        self.error.hide()
        box.addWidget(self.metrics)
        self.search = QLineEdit()
        self.search.setPlaceholderText("HTTP 422 nach PDF, Seite, Modell oder Kategorie filtern")
        self.search.textChanged.connect(self.filter_rejections)
        self.failures = QPlainTextEdit()
        self.failures.setReadOnly(True)
        self.failures.setMaximumHeight(180)
        self.rejection_rows = []
        box.addWidget(self.search)
        box.addWidget(self.failures)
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
        self.scope.currentIndexChanged.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def configure(self):
        from fast_workspace import screen

        screen(self.w)
        self.refresh()

    def filter_rejections(self):
        query = self.search.text().casefold()
        rows = [row for row in self.rejection_rows if query in row.casefold()]
        self.failures.setPlainText("\n".join(rows) or "Keine Treffer")

    def details(self):
        self.metrics.setVisible(self.more.isChecked() and not self.more.isHidden())

        show = not self.metrics.isHidden() and bool(self.rejection_rows)
        self.search.setVisible(show)
        self.failures.setVisible(show)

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
        revision = self.flow.version(), cfg.get("model")
        if revision != self.snapshot:
            self.snapshot = revision
            self.counts = stats(self.w.db)
            self.inventory = inventory.summary(self.w.db, cfg.get("model", ""))
            for i, (value, title) in enumerate(inventory.SCOPES.items()):
                self.scope.setItemText(
                    i, f"{title}  ·  {self.fmt(self.inventory['scopes'][value])}"
                )
        c = self.counts
        n = self.fmt
        remaining = self.inventory["scopes"]["open"]
        self.library.setText(
            f"{n(c['done'])} von {n(c['pages'])} Seiten mit Entwurf   ·   {n(remaining)} noch nie analysiert   ·   {n(c['links'])} Querverweise"
        )
        self.coverage.setRange(0, max(c["pages"], 1))
        self.coverage.setValue(c["done"])
        self.coverage.setAccessibleName("Analysierte Seiten")
        self.results.setVisible(bool(c["done"]))
        ready = bool(
            allowed
            and cfg.get("model")
            and cfg.get("runtime") in ("hermes", "rapid-mlx")
        )
        self.settings.setVisible(ready and not active)
        scope = self.scope.currentData()
        eligible = self.inventory["scopes"][scope]
        self.scope.setVisible(not active and bool(c["pages"]))
        self.model.setVisible(ready)
        self.model.setText(
            "  ·  ".join(
                filter(
                    None,
                    [
                        "Rapid-MLX" if cfg.get("runtime") == "rapid-mlx" else "",
                        cfg.get("model"),
                        cfg.get("light"),
                        "Lokale Vernetzung"
                        if job.engine.compact_mode(cfg)
                        else "KI-Querverweise",
                        "Mit Seitenbildern" if cfg.get("vision") else "Nur Text",
                    ],
                )
            )
        )
        self.status.setVisible("total" in s)
        self.bar.setVisible(active)
        self.more.setVisible(bool(c["pages"]) or "total" in s)
        lines = []
        if "total" in s:
            done, total = phase_progress(s)
            self.bar.setRange(0, total)
            self.bar.setValue(done)
            self.bar.setAccessibleName("Fortschritt des Auftrags")
            heading = (
                "Aktueller Lauf · " + phase if active else "Letzter Lauf · " + phase
            )
            heading += (
                " · " + inventory.SCOPES.get(s.get("scope"), "")
                if s.get("scope") and s["scope"] != "open"
                else ""
            )
            detail = (
                f"{n(done)} von {n(total)} Seiten"
                if total
                else "Vorbereitung"
                if active
                else "Keine passenden Seiten"
            )
            rate = f" · {100 * done / total:.0f} %" if total else ""
            self.status.setText(
                f"{heading}   ·   {detail}{rate}   ·   {n(s['pass_saved'])} gespeichert"
            )
            if s.get("pass_summary"):
                self.status.setText(s["pass_summary"])
            elif s.get("deferred"):
                self.status.setText(
                    self.status.text()
                    + f" · {n(s['unattempted_pages'])} noch nicht versucht"
                    + f" · {n(s['deferred'])} zurückgestellt (HTTP 422)"
                )
            if s.get("benchmark"):
                self.status.setText(
                    f"Modellvergleich · {phase} · {n(s.get('valid', 0))} von {n(s['total'])} gültig · keine Speicherung in der Bibliothek"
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
            other = s["attempted"] - s["saved"] - s.get("deferred", 0)
            if not s.get("benchmark") and other > 0:
                lines.append(f"{n(other)} weitere Seiten ohne neue Speicherung")
        rows = []
        if s.get("rejections"):
            names = dict(self.w.db.execute("select id,name from documents"))
            for item in s["rejections"]:
                doc, number = item["ref"].rsplit(":", 1)
                size = item["pixels"]
                image = f"{size[0]}×{size[1]} px" if size else "Text"
                status = "zurückgestellt" if item.get("deferred") else "Anfrage abgelehnt"
                rows.append(
                    f"HTTP 422 · {status} · {Path(names.get(doc, doc)).name} · S. {number} · "
                    f"{item['model']} · {image} · {item['characters']} Zeichen · "
                    f"{item['seconds']} s · Versuch {item['attempt']} · {item['category']}"
                )
        elif s.get("deferred") and s.get("network_updated") and phase == "Pausiert":
            # Older workers recorded only the remaining queue.
            for name, number in self.w.db.execute(
                """select d.name,p.number from analysis_pending p
                join documents d on d.id=p.doc where p.task=? order by d.name,p.number""",
                (s["task"],),
            ):
                rows.append(f"HTTP 422 · {Path(name).name} · S. {number}")
        if rows != self.rejection_rows:
            self.rejection_rows = rows
            self.filter_rejections()
        if self.inventory["models"]:
            lines.append("Gespeicherte Ergebnisse · letzte Speicherung")
            for entry in self.inventory["models"]:
                stamp = entry["last"]
                when = stamp[:16].replace("T", " ") if stamp else "Datum unbekannt"
                lines.append(
                    f"{entry['model']} · {n(entry['pages'])} Seiten · {when} · {inventory.SCOPES[entry['scope']]}"
                )
        if self.inventory["history"]:
            lines.append("Zuletzt gespeichert · einschliesslich Neuanalysen")
            for entry in self.inventory["history"]:
                lines.append(
                    f"{entry['day']} · {entry['model']} · {n(entry['count'])} Seiten"
                )
        self.metrics.setText("\n".join(lines or ["Noch keine Ergebnisse."]))
        self.details()
        resumable = (
            not s.get("benchmark")
            and phase in ("Pausiert", "Unterbrochen", "Fehler")
            and (
                s.get("graph_only")
                or bool(s.get("deferred"))
                or not s.get("limit")
                or s["attempted"] < s["limit"]
            )
        )
        planning = (
            resumable
            and self.planning_run is not None
            and self.planning_run == s.get("run")
        )
        resume = resumable and not planning
        self.plan.setVisible(resumable)
        self.plan.setText("Zum Restauftrag" if planning else "Neu planen")
        if (
            not active
            and not resumable
            and s.get("run") != getattr(self, "finished", None)
        ):
            self.finished = s.get("run")
            if phase == "Beendet" and scope != "open":
                self.scope.setCurrentIndex(0)
                return
        if resume:
            selected = self.scope.findData(s.get("scope", "open"))
            if selected >= 0 and selected != self.scope.currentIndex():
                self.scope.blockSignals(True)
                self.scope.setCurrentIndex(selected)
                self.scope.blockSignals(False)
            scope = self.scope.currentData()
        self.scope.setEnabled(not resume)
        pending = active and (self.root / job.STOP).exists()
        if active:
            action, title = "pause", "Pause angefordert" if pending else "Pausieren"
            hint = "Läuft im Hintergrund weiter. Vor einem Update pausieren."
            if s.get("estimated_remaining_seconds"):
                hint = (
                    f"Noch ca. {batch_metrics.remaining(s['estimated_remaining_seconds'])} · "
                    + hint
                )
        elif not eligible and not resume:
            action, title = "network", "Zum Wissensnetz"
            hint = "Keine passenden Seiten. Wähle eine andere Gruppe, um bestehende Ergebnisse neu zu analysieren."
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
                else "Nur die restlichen Seiten des Auftrags bearbeiten."
            )
        else:
            action, title = "start", "Starten"
            hint = "Offene Seiten aus allen PDFs inklusive Normen. Am Ende wird das Wissensnetz aktualisiert."
        if (
            action in ("start", "resume")
            and scope != "open"
            and not (resume and s.get("graph_only"))
        ):
            title = "Neu analysieren" if action == "start" else "Neuanalyse fortsetzen"
            hint = (
                (
                    "Mit Zweitmodell für einfache Texte. "
                    if cfg.get("light_reanalysis") and scope in ("all", "incomplete")
                    else "Mit Hauptmodell. "
                )
                + "Erst gültige Antworten ersetzen bisherige Ergebnisse und ausgehende Querverweise."
            )
        if self.w.network.timer.isActive() and not active:
            action, title = "network", "Zum Wissensnetz"
            hint = "Das Wissensnetz wird gerade aktualisiert."
        if planning:
            hint = "Erst beim Start eines neuen Auftrags entfällt die bisherige Restliste. Gespeicherte Entwürfe bleiben bis zur erfolgreichen Neuanalyse erhalten."
        self.network_card.setVisible(action != "network")
        self.custom_card.setVisible(not active)
        self.chat_card.setVisible(not active)
        self.limit.setTotal(eligible)
        if self.limit_scope != scope or not eligible:
            self.limit.setValue(3)
            self.limit_scope = scope if eligible else None
        self.limit.setVisible(action == "start")
        self.primary.setEnabled(not pending)
        self.primary.setText(title)
        self.hint.setText(
            (s.get("error", "") + "\n" if s.get("error") and not planning else "")
            + hint
        )
        self.selection = action, s.get("run"), cfg, scope

    def toggle_plan(self):
        current = self.selection[1]
        self.planning_run = None if self.planning_run == current else current
        self.refresh()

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
                    self.limit.limit() if action == "start" else None,
                    **(
                        {"scope": self.scope.currentData()}
                        if action == "start" and self.scope.currentData() != "open"
                        else {}
                    ),
                )
            except (OSError, ValueError) as exc:
                self.error.setText(str(exc))
                self.error.show()
        self.refresh()
