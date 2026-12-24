"""One guided analysis, with a fixed scope and a separate approval step."""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from analysis_cloud import analyze_cloud
from analysis_session import profile
from batch import rebuild
from kambium_ui import (
    Picker,
    ScrollPage,
    Steps,
    btn,
    caption,
    card_body,
    label,
    named,
    option,
    page,
    records,
    surface,
)
from quality import backfill, transcribe


@dataclass(frozen=True)
class Plan:
    key: str | None
    number: int | None
    jobs: tuple
    provider: object
    model: str
    missing: bool
    remote: tuple | None

    def run(self, root, notify, cancelled, emit):
        results = []
        for i, task in enumerate(self.jobs):
            if cancelled():
                break
            notify(task)
            emit(100 * i // len(self.jobs), None)
            if task in ("Grafik-OCR", "Grafik-OCR mit Bildbeschreibung"):
                from graphics_analysis import scan_graphics

                result = scan_graphics(
                    root,
                    notify,
                    cancelled,
                    emit,
                    keys={self.key} if self.key else None,
                    number=self.number,
                    vision=(self.provider, self.model)
                    if task == "Grafik-OCR mit Bildbeschreibung"
                    else None,
                )
            elif task == "Seiten prüfen":
                result = backfill(
                    root,
                    notify,
                    cancelled,
                    emit,
                    document=self.key,
                    page_number=self.number,
                )
            elif task == "Handschrift lesen":
                result = transcribe(
                    root, self.key, self.number, self.model, notify, self.provider
                )
            elif task == "Inhalte erschliessen":
                if self.remote:
                    account, code, images, path, parallel = self.remote
                    result = analyze_cloud(
                        root,
                        self.key,
                        self.number,
                        account,
                        code,
                        images,
                        self.missing,
                        notify,
                        cancelled,
                        emit,
                        preferred=path,
                        parallel=parallel,
                    )
                else:
                    result = self.provider.analyze(
                        self.key, self.number, self.missing, notify, cancelled, emit
                    )
            elif task == "Formeln erfassen":
                from formulas import scan

                result = scan(root, self.key, self.number, notify, cancelled, emit)
            elif task == "Suchindex erneuern":
                result = rebuild(root, notify, cancelled, emit)
            else:
                raise ValueError(task)
            results.append(result or task)
        if not cancelled() and any(
            t in self.jobs
            for t in (
                "Inhalte erschliessen",
                "Grafik-OCR",
                "Grafik-OCR mit Bildbeschreibung",
                "Formeln erfassen",
            )
        ):
            from knowledge import refresh

            notify("Wissensnetz der Bibliothek aktualisieren …")

            def check():
                if cancelled():
                    raise InterruptedError

            try:
                changed = refresh(root, check)
                results.append(f"Wissensnetz · {changed} Seiten aktualisiert")
            except InterruptedError:
                pass
        if cancelled():
            results.append("Auftrag gestoppt")
        return "\n".join(results)


def fmt(n):
    return f"{n:,}".replace(",", "’")


class Analysis(ScrollPage):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.setObjectName("desk")
        self.setWidgetResizable(True)
        self.running = False
        self.step = 0
        self.scope = 0
        self.revision = None
        self.w.history = records()
        self.w.history.setWordWrap(True)
        self.w.history.setObjectName("records")
        self.w.history.setParent(self)
        self.w.history.hide()

    def custom(self):
        self.enter(custom=True)

    def enter(self, *, custom=False):
        if self.running:
            return
        w = self.w
        row = w.row
        self.current = dict(row) if row else None
        count, pages = w.db.execute(
            "select count(*),coalesce(sum(total),0) from documents"
        ).fetchone()
        self.scope = 0 if row else 2
        self.titles = ["Aktuelle Seite", "Ganzes PDF", "Gesamte Bibliothek"]
        name = (
            Path(row["name"]).name if row else "Zuerst ein Dokument in der Suche öffnen"
        )
        self.details = [
            f"Seite {row['number']}   ·   {name}" if row else name,
            f"{row['total']} {'Seite' if row['total'] == 1 else 'Seiten'}   ·   {name}"
            if row
            else name,
            f"{fmt(count)} {'PDF' if count == 1 else 'PDFs'}   ·   {fmt(pages)} {'Seite' if pages == 1 else 'Seiten'} inklusive Normen",
        ]
        self.pages = pages
        self.revision = self.version()
        self.setup()
        self.show_step(0 if custom or not pages else 6)

    def library_analysis(self, cloud, replace=False):
        self.enter(custom=True)
        self.scope = 2
        self.cloud = cloud
        self.missing = not replace
        self.show_step(1)

    def version(self):
        db = self.w.db
        return db.execute("pragma data_version").fetchone()[0], db.total_changes

    def setup(self):
        self.ai = True
        self.graphics = self.describe = self.formulas = self.check = self.ink = (
            self.index
        ) = self.cloud = False
        self.missing = True

    def show_step(self, n):
        self.step = n
        if self.widget():
            self.w.history.hide()
            self.w.history.setParent(self)
            old = self.takeWidget()
            old.hide()
            old.deleteLater()
        view, box, head = page("Analyse" if n != 4 else "Verlauf")
        self.box = box
        if n == 4:
            head.addWidget(
                btn("Zurück", lambda: self.show_step(self.previous), "chevron-left")
            )
            from run_review import history

            history(self.w, box)
            if self.w.history.count():
                box.addWidget(
                    named(label("Weitere Aufträge seit dem letzten Start"), "muted")
                )
            box.addWidget(self.w.history, 1)
            self.w.history.setVisible(bool(self.w.history.count()))
        elif n == 6:
            from analysis_home import Home

            self.history_button = btn("Auftragsverlauf", self.history, "history")
            head.addWidget(self.history_button)
            self.home = Home(self)
            box.addStretch()
        else:
            if n == 0 and self.pages:
                head.addWidget(btn("Übersicht", self.enter, "chevron-left"))
            if n != 5:
                head.addWidget(btn(" Verlauf", self.history, "history"))
            if n < 3:
                box.addLayout(Steps(["Umfang", "Aufgaben", "Freigabe"], n))
            [self.extent, self.options, self.review, self.result, None, self.busy][n]()
            box.addStretch()
        self.setWidget(view)
        self.verticalScrollBar().setValue(0)

    def history(self):
        self.previous = self.step
        self.show_step(4)

    def heading(self, title, detail):
        self.box.addWidget(named(label(title), "subTitle"))
        self.box.addWidget(named(label(detail), "muted"))

    def footer(self, title, fn, back=None):
        row = QHBoxLayout()
        if back is not None:
            row.addWidget(btn("Zurück", lambda: self.show_step(back), "chevron-left"))
        row.addStretch()
        self.next = btn(title, fn, style="primary")
        self.next.setDefault(False)
        row.addWidget(self.next)
        self.box.addLayout(row)

    def card(self):
        frame, layout = card_body()
        self.box.addWidget(frame)
        return layout

    def overview(self, key=None, number=None):
        where = ""
        args = []
        if key:
            where = " where rowid in (select pid from page_lookup where doc=?)"
            args.append(key)
            if number:
                where += " and number=?"
                args.append(number)
        total, ready = self.w.db.execute(
            "select count(*),count(nullif(notes,'')) filter(where coalesce(model,'')<>'Grafikanalyse') from pages"
            + where,
            args,
        ).fetchone()
        inspected, checked, open_count = self.w.db.execute(
            """select count(*), count(*) filter(where checked=1), count(*) filter(where checked=0 and (warning<>'' or kind<>'' or draft<>'')) from review where (?1 is null or doc=?1) and (?2 is null or number=?2)""",
            (key, number),
        ).fetchone()
        formulas = self.w.db.execute(
            "select count(*) from equations where (?1 is null or doc=?1) and (?2 is null or number=?2)",
            (key, number),
        ).fetchone()[0]
        return (
            f"{fmt(ready)} vorhanden  ·  {fmt(total - ready)} offen",
            f"{fmt(checked)} quittiert  ·  {fmt(open_count)} mit Hinweis  ·  {fmt(inspected - checked - open_count)} unauffällig  ·  {fmt(total - inspected)} ausstehend",
            fmt(formulas),
        )

    def status_grid(self, box):
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        self.summary = []
        for row, title in enumerate(
            ("KI-Entwürfe", "Seitenprüfung", "Formelfundstellen")
        ):
            grid.addWidget(named(caption(title), "flowTitle"), row, 0, Qt.AlignTop)
            value = label("")
            grid.addWidget(value, row, 1, Qt.AlignTop)
            self.summary.append(value)
        box.addLayout(grid)

    def update_summary(self, key, number):
        for field, value in zip(self.summary, self.overview(key, number), strict=True):
            field.setText(value)

    def extent(self):
        if not self.pages:
            self.heading(
                "Noch keine Unterlagen",
                "Importiere in der Bibliothek einen Ordner oder einzelne PDFs.",
            )
            self.footer("Zur Bibliothek", lambda: self.w.navigate(1))
            return
        self.heading(
            "Was möchtest du bearbeiten?",
            "Die Suche funktioniert bereits ohne Analyse. Hier kannst du Inhalte ergänzen oder prüfen.",
        )
        self.choices = QButtonGroup(self.widget_parent)
        for i, ic in enumerate(["file-search", "file-text", "library-big"]):
            frame = surface("option")
            line = QHBoxLayout(frame)
            line.setContentsMargins(8, 9, 18, 9)
            b = btn(
                "  " + self.titles[i], lambda i=i: self.choose(i), ic, "scopeChoice"
            )
            b.setCheckable(True)
            b.setChecked(i == self.scope)
            b.setEnabled(i == 2 or bool(self.current))
            self.choices.addButton(b, i)
            line.addWidget(b)
            info = QVBoxLayout()
            info.setSpacing(4)
            info.addWidget(
                named(
                    label(
                        [
                            "Einen einzelnen Abschnitt genauer prüfen",
                            "Ein Skript vollständig erschliessen",
                            "Alle Unterlagen gemeinsam verarbeiten",
                        ][i]
                    ),
                    "flowTitle",
                )
            )
            text = named(label(self.details[i]), "muted")
            text.setAttribute(Qt.WA_TransparentForMouseEvents)
            info.addWidget(text)
            line.addLayout(info, 1)
            mark = caption()
            line.addWidget(mark)
            frame.setCursor(Qt.PointingHandCursor)
            frame.mouseReleaseEvent = lambda e, b=b: (
                b.click() if e.button() == Qt.LeftButton else None
            )
            self.box.addWidget(frame)
        self.status_grid(self.card())
        self.choose(self.scope)
        self.footer("Aufgaben wählen   →", lambda: self.show_step(1))

    @property
    def widget_parent(self):
        return self.box.parentWidget()

    def choose(self, i):
        if i != self.scope:
            self.setup()
        self.scope = i
        self.update_summary(
            self.current["doc"] if i != 2 else None,
            self.current["number"] if i == 0 else None,
        )
        for b in self.choices.buttons():
            f = b.parentWidget()
            selected = b.isChecked()
            f.setObjectName("chosen" if selected else "option")
            f.style().unpolish(f)
            f.style().polish(f)
            f.layout().itemAt(2).widget().setText("✓" if selected else "")

    def option(self, box, key, text, tip, *, inverted=False):
        item = option(text)
        item.setChecked(getattr(self, key) != inverted)
        item.setObjectName("job")
        box.addWidget(item)
        if tip:
            hint = named(label(tip), "muted")
            hint.setContentsMargins(24, 0, 0, 3)
            box.addWidget(hint)

        def changed(on):
            setattr(self, key, on != inverted)
            self.update_options()

        item.toggled.connect(changed)
        self.controls[key] = item

    def options(self):
        self.heading(self.titles[self.scope], self.details[self.scope])
        self.controls = {}
        box = self.card()
        self.option(
            box,
            "ai",
            "Inhalte erschliessen",
            "Die KI erstellt durchsuchbare Entwürfe mit Fachbegriffen und Zusammenfassungen.",
        )
        self.ai_box = QWidget()
        ai = QVBoxLayout(self.ai_box)
        ai.setContentsMargins(24, 0, 0, 0)
        line = QHBoxLayout()
        self.methods = QButtonGroup(self.ai_box)
        for i, (text, ic) in enumerate([("Hermes", "server"), ("ChatGPT", "cloud")]):
            b = btn("  " + text, lambda i=i: self.method(i), ic, "method")
            b.setCheckable(True)
            b.setChecked(i == int(self.cloud))
            self.methods.addButton(b, i)
            line.addWidget(b)
        ai.addLayout(line)
        self.option(
            ai,
            "missing",
            "Vorhandene Analysen ersetzen",
            "Ohne Auswahl werden nur offene Seiten analysiert.",
            inverted=True,
        )
        self.method_hint = named(label(""), "muted")
        ai.addWidget(self.method_hint)
        box.addWidget(self.ai_box)
        extra = self.card()
        self.option(
            extra,
            "graphics",
            "Bilder und Grafiken lesen",
            "Beschriftungen und Masse in vorhandenen PDFs lokal per OCR ergänzen. Bei neuen Importen automatisch aktiv.",
        )
        self.option(
            extra,
            "describe",
            "Abbildungen zusätzlich mit lokalem Bildmodell beschreiben",
            "",
        )
        self.controls["describe"].setContentsMargins(24, 0, 0, 0)
        self.option(
            extra,
            "formulas",
            "Formeln erfassen",
            "Bestehende PDFs und Entwürfe lokal für den Fachrechner auswerten. Neue KI-Entwürfe werden automatisch berücksichtigt.",
        )
        self.option(
            extra,
            "check",
            "Seiten prüfen",
            "Fehlende Prüfungen ergänzen und mögliche Handschrift markieren. Ohne KI.",
        )
        if self.scope == 0:
            self.option(
                extra,
                "ink",
                "Handschrift lesen",
                "Erstellt einen Vorschlag mit einem lokalen Bildmodell. Schliesst die Seitenprüfung ein.",
            )
        if self.scope == 2:
            self.option(
                extra,
                "index",
                "Suchindex erneuern",
                "Nur bei Suchproblemen nötig. Neue Analysen sind automatisch durchsuchbar.",
            )
        self.model_line = QHBoxLayout()
        self.local_name = label("")
        self.model_line.addWidget(self.local_name, 1)
        self.change = btn("Modell ändern", self.configure_hermes, style="action")
        self.model_line.addWidget(self.change)
        self.box.addLayout(self.model_line)
        self.footer("Zur Freigabe   →", self.prepare, 0)
        self.update_options()

    def configure_hermes(self):
        self.w.hermes_settings()
        self.update_options()

    def method(self, i):
        self.cloud = bool(i)
        self.update_options()

    def update_options(self):
        if self.step != 1:
            return
        if not self.graphics and self.describe:
            self.controls["describe"].setChecked(False)
        self.controls["describe"].setVisible(self.graphics)
        if self.ink:
            self.controls["check"].setChecked(True)
        self.controls["check"].setEnabled(not self.ink)
        self.ai_box.setVisible(self.ai)
        self.method_hint.setText(
            "Konto im nächsten Schritt prüfen. Es werden noch keine Seiten gesendet."
            if self.cloud
            else "Die Inhalte bleiben auf diesem Mac."
        )
        local = self.describe or self.ink or (self.ai and not self.cloud)
        self.profile = profile(self.w.root)
        from hermes_library import access

        available = access(self.w.root) and self.profile.config.get("runtime") in (
            "hermes",
            "rapid-mlx",
        )
        self.local_description = "Hermes · " + (
            self.profile.config.get("model", "Modell wählen")
            if available
            else "Einrichtung erforderlich"
        )
        self.local_name.setText(self.local_description)
        self.change.setText("Hermes einrichten" if not available else "Modell ändern")
        for item in (self.local_name, self.change):
            item.setVisible(local)
        self.next.setEnabled(
            self.ai or self.check or self.index or self.formulas or self.graphics
        )

    def prepare(self):
        if self.version() != self.revision:
            self.custom()
            self.w.statusBar().showMessage(
                "Bibliothek geändert. Bitte den Umfang erneut wählen."
            )
            return
        self.account = None
        if self.ai and self.cloud:
            self.w.cloud()
        else:
            self.show_step(2)

    def connected(self, account):
        self.account = account
        self.show_step(2)

    def review(self):
        self.heading(self.titles[self.scope], self.details[self.scope])
        self.key = self.current["doc"] if self.scope != 2 else None
        self.number = self.current["number"] if self.scope == 0 else None
        self.jobs = []
        box = self.card()
        if self.check:
            self.jobs.append("Seiten prüfen")
        if self.ink:
            self.jobs.append("Handschrift lesen")
        if self.graphics:
            self.jobs.append(
                "Grafik-OCR mit Bildbeschreibung" if self.describe else "Grafik-OCR"
            )
        if self.ai:
            where = ""
            args = []
            if self.key is not None:
                where = " where rowid in (select pid from page_lookup where doc=?)"
                args.append(self.key)
            if self.number is not None:
                where += " and number=?"
                args.append(self.number)
            total, pending = self.w.db.execute(
                "select count(*), count(*) filter(where coalesce(notes,'')='' or model='Grafikanalyse') from pages"
                + where,
                args,
            ).fetchone()
            amount = pending if self.missing else total
            if amount:
                self.jobs.append("Inhalte erschliessen")
        if self.formulas:
            self.jobs.append("Formeln erfassen")
        if self.index:
            self.jobs.append("Suchindex erneuern")
        box.addWidget(
            named(
                label("   →   ".join(self.jobs) or "Keine offenen Aufgaben"), "subtitle"
            )
        )
        if self.ai:
            box.addWidget(
                label(
                    (
                        f"KI-Analyse für {fmt(amount)} von {fmt(total)} Seiten. "
                        if amount
                        else "Bereits vollständig analysiert. Für eine erneute Analyse gehe zurück und aktiviere «Vorhandene Analysen ersetzen». "
                    )
                    + (
                        "Gespeicherte Entwürfe bleiben erhalten."
                        if self.missing
                        else "Neue Entwürfe ersetzen vorhandene Analysen."
                    )
                )
            )
        if self.describe or self.ink or (self.ai and not self.cloud):
            box.addWidget(label(self.local_description))
        if self.describe:
            box.addWidget(
                label(
                    "Das lokale Bildmodell erhält gerenderte Seiten mit Grafiken. Nur vertrauenswürdige lokale Server ohne Weiterleitung verwenden. Vorhandene Bildbeschreibungen bleiben erhalten."
                )
            )
        self.remote = bool(self.account and "Inhalte erschliessen" in self.jobs)
        if self.remote:
            name, models = self.account
            box.addWidget(named(label("OpenAI   ·   " + name), "subtitle"))
            self.picker = Picker()
            for code, (text, _) in models.items():
                self.picker.addItem(
                    text + " · empfohlen für Text" if code == "gpt-5.4-mini" else text,
                    code,
                )
            suggested = self.picker.findData("gpt-5.4-mini")
            if suggested >= 0:
                self.picker.setCurrentIndex(suggested)
            box.addWidget(self.picker)
            self.images = option("Seitenbilder inklusive sichtbarer Notizen mitsenden")
            box.addWidget(self.images)
            self.parallel = option("Bis zu drei Seiten gleichzeitig analysieren")
            self.parallel.setChecked(amount > 1)
            self.parallel.setVisible(amount > 1)
            self.parallel.toggled.connect(self.reset_consent)
            box.addWidget(self.parallel)
            self.disclosure = label("")
            box.addWidget(self.disclosure)
            self.consent = option("Ich darf diese Inhalte übermitteln und stimme zu.")
            box.addWidget(self.consent)
            self.picker.currentIndexChanged.connect(self.reset_consent)
            self.images.toggled.connect(self.reset_consent)
            self.consent.toggled.connect(
                lambda on: self.next.setEnabled(on and self.picker.currentIndex() >= 0)
            )
        else:
            box.addWidget(
                named(label("Keine Übertragung an einen Cloud-Dienst."), "muted")
            )
        self.footer(
            "An OpenAI senden und starten" if self.remote else "Auftrag starten",
            self.launch,
            1,
        )
        self.next.setEnabled(bool(self.jobs))
        if self.remote:
            self.reset_consent()

    def reset_consent(self):
        self.consent.setChecked(False)
        self.next.setEnabled(False)
        vision = self.account[1].get(self.picker.currentData(), ("", False))[1]
        self.images.setEnabled(vision)
        if not vision:
            self.images.setChecked(False)
        self.disclosure.setText(
            "OpenAI erhält den Text mit bestätigten Ergänzungen"
            + (" und die Seitenbilder" if self.images.isChecked() else "")
            + (
                ". Bilder benötigen mehr Zeit."
                if self.images.isChecked()
                else ". Textlose Seiten werden übersprungen."
            )
            + " Bei erschöpftem Kontingent pausiert Kambium und setzt die Analyse automatisch fort."
            + " Es gelten die Datenschutzbedingungen und Limits deines Codex-Tarifs."
        )

    def launch(self):
        if self.step != 2 or not self.next.isEnabled():
            return
        import fast_job

        if fast_job.status(self.w.root)["phase"] in fast_job.ACTIVE:
            self.enter()
            self.w.statusBar().showMessage("Bitte zuerst die Schnellanalyse pausieren.")
            return
        if self.version() != self.revision:
            self.custom()
            self.w.statusBar().showMessage(
                "Bibliothek geändert. Bitte den Umfang erneut wählen."
            )
            return
        if self.ink or self.describe or (self.ai and not self.cloud):
            try:
                self.profile.check()
                if (self.ink or self.describe) and not self.profile.config.get(
                    "vision"
                ):
                    raise ValueError(
                        "Für diese Aufgabe in Hermes Seitenbilder aktivieren."
                    )
            except ValueError as error:
                self.show_step(1)
                self.local_name.setText(str(error))
                return
        remote = None
        if self.remote:
            if not self.consent.isChecked():
                return
            remote = (
                self.account[0],
                self.picker.currentData(),
                self.images.isChecked(),
                self.w.cloud_path,
                self.parallel.isChecked(),
            )
        plan = Plan(
            self.key,
            self.number,
            tuple(self.jobs),
            self.profile,
            self.profile.config.get("model", ""),
            self.missing,
            remote,
        )
        self.running = True
        self.show_step(5)
        root = self.w.root
        self.w.begin_batch(lambda *args: plan.run(root, *args))
        self.w.job.progress.connect(self.progress.setText)

    def busy(self):
        self.heading("Auftrag läuft", self.details[self.scope])
        self.progress = label("Vorbereitung …")
        self.progress.setTextFormat(Qt.PlainText)
        self.card().addWidget(self.progress)

    def finish(self, message):
        self.running = False
        self.message = message
        self.show_step(3)

    def result(self):
        self.heading("Ergebnis", self.details[self.scope])
        box = self.card()
        self.status_grid(box)
        self.update_summary(self.key, self.number)
        box.addWidget(label(self.message))
        if self.scope == 2:
            box.addWidget(
                btn(
                    "Kursordner vorschlagen und prüfen",
                    self.w.course_folders,
                    "folders",
                    "action",
                )
            )
        if self.scope != 2 and self.w.row and self.w.row["doc"] == self.key:
            box.addWidget(
                btn(
                    "Zum Original und den Ergebnissen",
                    self.read_result,
                    "book-open",
                    "action",
                )
            )
        if self.check and self.scope == 2:
            box.addWidget(
                btn(
                    "Offene Hinweise anzeigen",
                    lambda: self.w.show_reviews(1),
                    "list-checks",
                    "action",
                )
            )
        row = QHBoxLayout()
        row.addWidget(btn("Übersicht", self.enter, "chevron-left"))
        row.addStretch()
        row.addWidget(btn("Zur Suche", self.w.find_text, style="primary"))
        self.box.addLayout(row)

    def read_result(self):
        self.w.navigate(0)
        if self.ink or self.check:
            self.w.tools_toggle.setChecked(True)
        if self.ai and self.w.read_analysis.isVisible():
            self.w.read_analysis.setChecked(True)
            self.w.toggle_analysis()
