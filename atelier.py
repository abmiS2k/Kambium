"""Kambium workspace navigation, task pages and first-run guide."""

from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QListWidgetItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from brand import logo, symbol
from course_plan import choose_guide
from kambium_ui import (
    DEFAULT,
    Banner,
    ScrollPage,
    btn,
    caption,
    card_body,
    label,
    menu_button,
    named,
    page,
    records,
    search_input,
    surface,
    task,
)
from manager import Manager
from updates import VERSION


def guide(w, first=False):
    if (
        w.forms
        or w.choice
        or (first and w.settings.value("tour/seen", False, type=bool))
    ):
        return
    from shiboken6 import isValid

    from kambium_ui import Spotlight

    initial = w.stack.currentIndex()
    focus = w.focusWidget()
    expanded = w.left.isHidden()
    if expanded:
        w.expand()
    steps = [
        (
            1,
            lambda: w.import_menu,
            "PDFs aus dem Finder importieren",
            "Wähle einen Hauptordner mit Unterordnern. Verknüpfe die Originale oder speichere lokale Kopien, wenn die Quelle nicht immer verfügbar ist.",
        ),
        (
            1,
            lambda: w.structure_menu,
            "Bibliothek gliedern",
            "Lege Kategorien und Ordner an. Mit einer Modulübersicht als Vorlage kannst du dir Kursmodule vorschlagen lassen. Deine Quelldateien bleiben am bisherigen Ort.",
        ),
        (
            1,
            lambda: w.sources_menu,
            "Änderungen übernehmen",
            "Unter «Quellen verwalten» stellst du das Prüfintervall ein. Mit «Jetzt prüfen» suchst du sofort nach neuen oder geänderten PDFs.",
        ),
        (
            0,
            lambda: w.query,
            "Offline suchen",
            "Drücke ⌘ F und tippe etwa «Holzfeuchte». Die Treffer erscheinen beim Schreiben. Du kannst direkt nach dem Import suchen, auch ohne KI.",
        ),
        (
            0,
            lambda: w.groups[1],
            "Normen finden",
            "Der Reiter zeigt die Anzahl passender Normen. Wechsle hierher, wenn du eine Vorschrift nachschlagen möchtest.",
        ),
        (
            0,
            lambda: w.filter_button,
            "Treffer eingrenzen",
            "Öffne die Filter, um die Suche auf ein PDF oder auf Seiten mit Prüfhinweisen zu beschränken.",
        ),
        (
            0,
            lambda: w.full,
            "Original gross lesen",
            "Öffne einen Treffer und vergrössere die PDF-Ansicht. Mit Esc kehrst du zur Trefferliste zurück.",
        ),
        (
            4,
            lambda: w.glossary.term_query,
            "Fachbegriffe nachschlagen",
            "Suche etwa nach «Brettschichtholz». Wähle den Eintrag und dann «In Unterlagen suchen», um die Fundstellen im Original zu lesen.",
        ),
        (
            6,
            lambda: w.abbreviations.term_query,
            "Abkürzungen auflösen",
            "Gib ein Kürzel wie «MDF» ein. Vergleiche die ausgeschriebene Bezeichnung mit den Fundstellen in deinen Unterlagen.",
        ),
        (
            5,
            lambda: w.calculator.query,
            "Formeln finden",
            "Suche nach «Plattenfläche» oder dem Namen einer Quelle. Bei PDF-Formeln führt «Originalseite öffnen» zur Quelle und direkt zurück zur Rechnung.",
        ),
    ]
    if not w.calculator.catalog or w.calculator.shown:
        steps.append(
            (
                5,
                lambda: getattr(w.calculator, "precision", None) or w.calculator.query,
                "Einheiten und Rundung",
                "Wähle für jeden Wert die passende Einheit und stelle die Nachkommastellen ein. Ein ≈ kennzeichnet ein gerundetes Ergebnis.",
            )
        )
    steps.extend(
        [
            (
                3,
                lambda: w.hermes_card.action,
                "Lokal mit Hermes arbeiten",
                "Wähle dein lokales Modell und erlaube bei Bedarf Seitenbilder. Mit «Hauptmodell vergleichen» kannst du die Geschwindigkeit prüfen, ohne Entwürfe zu ersetzen.",
            ),
            (
                3,
                lambda: w.chat_card.action,
                "ChatGPT einrichten",
                "Verknüpfe hier dein Konto, wenn du die Cloud nutzen möchtest. Modell und freigegebene Seiten wählst du später im Analyseauftrag.",
            ),
        ]
    )
    if (
        w.flow.running
        or (initial == 2 and w.flow.step != 6)
        or not w.db.execute("select 1 from documents limit 1").fetchone()
    ):
        steps.append(
            (
                1,
                lambda: w.links[2],
                "Unterlagen analysieren",
                "Nach dem Import wählst du hier Hermes oder ChatGPT. Im Auftragsverlauf kannst du gespeicherte Hermes-Entwürfe mit der Originalseite vergleichen.",
            )
        )
    else:
        if w.flow.step != 6 or not w.flow.widget():
            w.flow.enter()
        home = w.flow.home

        def add(control, title, detail):
            if not control.isHidden():
                steps.append((2, lambda: control, title, detail))

        add(
            home.scope,
            "Seiten auswählen",
            "Wähle offene Seiten oder eine Gruppe für eine Neuanalyse. Eine gültige neue Antwort ersetzt den bisherigen Entwurf.",
        )
        add(
            home.limit,
            "Mit wenigen Seiten beginnen",
            "Ziehe den Regler auf 3 für einen Testlauf. Die Pfeiltasten ändern die Menge um eine Seite. Ganz rechts wählst du alle passenden Seiten.",
        )
        add(
            home.more,
            "Laufdetails lesen",
            "Hier siehst du Laufzeit, Seiten pro Stunde, Modellaufrufe und den Anteil der Bildseiten. So kannst du Testläufe vergleichen.",
        )
        add(
            home.results,
            "Entwürfe nach Modell filtern",
            "Wähle ein Modell und grenze die Ergebnisse mit der Suche ein. Du kannst Entwürfe einzeln oder für alle gefilterten Treffer entfernen.",
        )
        add(
            w.flow.history_button,
            "Qualität prüfen",
            "Wähle einen Hermes-Lauf und öffne «Ergebnisse prüfen». Vergleiche Entwurf und PDF nebeneinander und markiere unpassende Seiten.",
        )
        add(
            home.network_card.action
            if not home.network_card.isHidden()
            else home.primary,
            "Quellen vernetzen",
            "Im Wissensnetz findest du Seiten aus anderen PDFs mit gemeinsamen Begriffen. Vergleiche die Originale, wenn sich Angaben widersprechen.",
        )
    steps.extend(
        [
            (
                3,
                lambda: w.export_card.action,
                "Bibliothek sichern",
                "Exportiere PDFs und Suchindex als lokales Archiv. Archivierte Entwürfe und Bewertungen bleiben auf diesem Mac.",
            ),
            (
                3,
                lambda: w.update_card.action,
                "Kambium aktuell halten",
                "Pausiere laufende Analysen vor einem Update. Den Schnellstart kannst du jederzeit links unten erneut öffnen.",
            ),
        ]
    )
    loaded = set()
    scroll = {s: s.verticalScrollBar().value() for s in (w.flow, w.stack.widget(3))}

    def activate(n):
        w.stack.setCurrentIndex(n)
        for i, b in enumerate(w.links):
            b.setChecked(i == (2 if n == 7 else n))
        if n in loaded:
            return
        loaded.add(n)
        if n == 1 and w.manager is None:
            w.refresh_library()
        elif n == 3:
            w.provider_status()
        elif n == 5 and not w.calculator.catalog:
            w.calculator.load()
        elif n in (4, 6):
            directory = w.glossary if n == 4 else w.abbreviations
            if not getattr(directory, "entries", None):
                directory.load_terms()

    done = Spotlight(w, steps, activate).start()
    w.settings.setValue("tour/seen", True)
    for area, value in scroll.items():
        area.verticalScrollBar().setValue(value)
    if done:
        w.navigate(1)
    else:
        w.stack.setCurrentIndex(initial)
        for i, b in enumerate(w.links):
            b.setChecked(i == (2 if initial == 7 else initial))
        if expanded:
            w.expand()
        if focus and isValid(focus) and focus.isVisible():
            focus.setFocus()


def edit_category(w, rename):
    import categories
    from dialogs import Notice, edit_value

    key = None
    name = ""
    if rename:
        names = categories.choices(w.db)
        name, ok = edit_value(
            w, "Kategorie umbenennen", "Kategorie", choices=list(names.values())
        )
        if not ok:
            return
        key = next(k for k, v in names.items() if v == name)
    name, ok = edit_value(
        w,
        "Kategorie umbenennen" if rename else "Neue Kategorie",
        "Die Normenpriorität bleibt erhalten." if key == 2 else "Name",
        name,
    )
    if ok:
        try:
            categories.change(w.db, name, key)
        except ValueError as exc:
            Notice.warning(w, "Kategorie", str(exc))
        else:
            w.refresh_library()


def library_page(w):
    view, layout, head = page("Bibliothek")
    w.structure_menu = menu_button(
        "Gliederung",
        [
            ("Neue Kategorie …", lambda: edit_category(w, False)),
            ("Kategorie umbenennen …", lambda: edit_category(w, True)),
            ("Modulübersicht auswählen …", lambda: choose_guide(w)),
            ("Kursmodule vorschlagen …", w.course_folders),
            ("Neuer Ordner …", lambda: w.folder_action("new")),
            ("Umbenennen …", lambda: w.folder_action("rename")),
            ("Entfernen …", lambda: w.folder_action("remove")),
        ],
        "doc",
    )
    head.addWidget(w.structure_menu)
    w.sources_menu = menu_button(
        "Importquellen",
        [
            ("Quellen verwalten …", w.sources_dialog),
            ("Jetzt prüfen", lambda: w.sync(False)),
        ],
        "settings",
    )
    head.addWidget(w.sources_menu)
    w.import_menu = menu_button(
        "Importieren",
        [
            ("Ordner importieren …", w.folder),
            ("PDFs oder Bilder importieren …", w.load),
        ],
        "in",
        True,
    )
    head.addWidget(w.import_menu)
    w.library_layout = layout
    return view


def action_page(w, settings=False):
    view, layout, head = page("Einstellungen" if settings else "Analyse")
    if settings:
        head.addWidget(named(caption("Kambium " + VERSION), "meta"))
        layout.addWidget(named(caption("Modelle und Konto"), "subTitle"))
        w.chat_card = task(
            layout, "cloud", "ChatGPT", "", "Einrichten", w.account_settings
        )
        w.hermes_card = task(
            layout, "server", "Hermes", "", "Einrichten", w.hermes_settings
        )
        layout.addWidget(named(caption("Anwendung"), "subTitle"))
        w.update_card = task(
            layout,
            "download",
            "Updates",
            "Nach einer neuen Mac-Version suchen und den Download prüfen.",
            "Updates …",
            w.check_updates,
        )
        w.export_card = task(
            layout,
            "library",
            "Bibliothek exportieren",
            "PDFs und Suchindex als lokales Archiv sichern.",
            "Exportieren",
            w.save,
        )
        layout.addStretch()
    scroll = ScrollPage()
    scroll.setWidgetResizable(True)
    scroll.setWidget(view)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return scroll


class Workspace:
    def assemble(self, outer, split):
        self.forms = []
        self.choice = None
        line = QHBoxLayout()
        line.setSpacing(0)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(line)
        self.rail = named(QWidget(), "rail")
        self.rail.setFixedWidth(210)
        line.addWidget(self.rail)
        self.stack = QStackedWidget()
        line.addWidget(self.stack, 1)
        self.stack.addWidget(split)
        self.stack.addWidget(library_page(self))
        from analysis_flow import Analysis

        self.flow = Analysis(self)
        self.stack.addWidget(self.flow)
        self.stack.addWidget(action_page(self, True))
        self.glossary = Directory(self)
        self.stack.addWidget(self.glossary.view)
        self.term_query = self.glossary.term_query
        self.term_go = self.glossary.term_go
        from calculator import Calculator

        self.calculator = Calculator(self)
        self.stack.addWidget(self.calculator)
        self.abbreviations = Directory(self, short=True)
        self.stack.addWidget(self.abbreviations.view)
        from knowledge_ui import Network

        self.network = Network(self)
        self.stack.addWidget(self.network.view)
        self.manager = None
        box = QVBoxLayout(self.rail)
        box.setContentsMargins(14, 24, 14, 14)
        box.setSpacing(5)
        brand = QHBoxLayout()
        mark = caption()
        mark.setPixmap(logo(36, DEFAULT.ivory))
        brand.addWidget(mark)
        brand.addWidget(named(caption("Kambium"), "brand"))
        brand.addStretch()
        box.addLayout(brand)
        box.addSpacing(22)
        self.links = []

        def link(title, ic, fn, check=True):
            b = btn("  " + title, fn, ic, "railButton")
            box.addWidget(b)
            if check:
                b.setCheckable(True)
                self.links.append(b)

        link("Suche", "search", self.find_text)
        link("Bibliothek", "library-big", lambda: self.navigate(1))
        link("Analyse", "scan-text", lambda: self.navigate(2))
        link("Fachbegriffe", "book-open", self.open_glossary)
        link("Abkürzungen", "languages", lambda: self.navigate(6))
        link("Fachrechner", "calculator", lambda: self.navigate(5))
        self.links.insert(-1, self.links.pop())
        self.links[0].setChecked(True)
        box.addSpacing(15)
        box.addWidget(named(caption("KURSMODULE"), "caption"))
        self.modules = records("modules")
        self.modules.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.modules.setMinimumHeight(78)
        self.modules.setUniformItemSizes(True)
        self.modules.itemClicked.connect(self.module_selected)
        self.modules.itemActivated.connect(self.module_selected)
        box.addWidget(self.modules, 1)
        self.rings = Banner()
        box.addWidget(self.rings)
        link("Schnellstart", "circle-help", lambda: guide(self), False)
        link("Einstellungen", "settings-2", lambda: self.navigate(3))
        self.links.insert(3, self.links.pop())
        from PySide6.QtGui import QIcon

        self.setWindowIcon(QIcon(logo(128)))
        QShortcut(QKeySequence.StandardKey.Find, self).activated.connect(self.find_text)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.escape_search)

    def escape_search(self):
        if self.choice:
            self.choice.dismiss()
            return
        if self.forms:
            self.forms[-1].reject()
            return
        if self.stack.currentIndex() != 0:
            self.navigate(0)
        elif self.left.isHidden():
            self.expand()
        elif self.filters.isVisible():
            self.filter_button.setChecked(False)

    def find_text(self):
        if self.forms or self.choice:
            return
        self.navigate(0)
        self.query.setFocus()
        self.query.selectAll()

    def navigate(self, n):
        if self.forms:
            return
        if self.left.isHidden():
            self.expand()
        if n == 2 and self.stack.currentIndex() != 2:
            self.flow.enter()
        if n in (4, 6):
            directory = self.glossary if n == 4 else self.abbreviations
            directory.load_terms()
        if n == 5:
            self.calculator.load()
        if n == 3:
            self.provider_status()
        if n == 7:
            self.network.load()
        self.stack.setCurrentIndex(n)
        if n in (4, 6):
            directory.term_query.setFocus()
            directory.term_query.selectAll()
        for i, b in enumerate(self.links):
            b.setChecked(i == (2 if n == 7 else n))
        if n == 1 and self.manager is None:
            self.refresh_library()
        if n == 0:
            self.fit_timer.start(0)

    def refresh_library(self):
        previous = self.manager
        self.manager = None
        if previous:
            self.library_layout.removeWidget(previous.dialog)
            previous.dialog.hide()
            previous.dialog.deleteLater()
        if self.stack.currentIndex() == 1:
            self.manager = Manager(self, embedded=True)
            self.library_layout.addWidget(self.manager.dialog, 1)

    def open_source(self, key, n):
        self.navigate(0)
        self.query.clear()
        self.clear_filters()
        self.refresh()
        for bucket, rows in enumerate(self.buckets):
            for i, r in enumerate(rows):
                if r["doc"] == key:
                    self.select(bucket)
                    self.list.setCurrentRow(i)
                    self.goto_page(n)
                    return

    def open_entry(self, doc):
        self.manager.reset()
        self.navigate(0)
        self.clear_filters()
        self.query.clear()
        self.select(
            self.db.execute(
                "select standard from documents where id=?", (doc.key,)
            ).fetchone()[0]
        )
        for i, row in enumerate(self.rows):
            if row["doc"] == doc.key:
                self.list.setCurrentRow(i)
                break

    def folder_action(self, action):
        item = self.manager.tree.currentItem()
        path = item.data(0, Qt.UserRole) or ""
        self.directory.blockSignals(True)
        self.directory.setCurrentIndex(max(0, self.directory.findData(path)))
        self.directory.blockSignals(False)
        if action == "remove":
            self.discard(True)
        else:
            self.edit_folder(action == "rename")
        if self.centralWidget().isEnabled():
            self.reload()

    def update_modules(self):
        self.modules.clear()
        counts = Counter()
        self.locations = {}
        for key, path in self.db.execute("select doc,folder from placement"):
            self.locations[key] = path
            counts[path.split("/")[0]] += 1
        for path in [""] + [
            self.directory.itemData(i)
            for i in range(1, self.directory.count())
            if "/" not in self.directory.itemData(i)
        ]:
            item = QListWidgetItem(
                symbol("folder", DEFAULT.rail_icon), "  " + (path or "Alle Ordner")
            )
            item.setData(Qt.UserRole, path)
            item.setToolTip(
                (path or "Alle Ordner")
                + " · "
                + str(counts[path] if path else len(self.locations))
                + " PDFs"
            )
            self.modules.addItem(item)
            if path == self.directory.currentData():
                self.modules.setCurrentItem(item)

    def module_selected(self, item):
        path = item.data(Qt.UserRole)
        self.navigate(0)
        self.docs.setCurrentIndex(0)
        self.directory.setCurrentIndex(max(0, self.directory.findData(path)))

    def clear_filters(self):
        self.scope.setCurrentIndex(0)
        self.review_filter.setCurrentIndex(0)
        self.docs.setCurrentIndex(0)
        self.directory.setCurrentIndex(0)
        self.synonyms.setChecked(True)

    def show_reviews(self, n):
        self.navigate(0)
        self.query.clear()
        self.clear_filters()
        self.review_filter.setCurrentIndex(n)
        self.tools_toggle.setChecked(True)

    def provider_status(self):
        from account import find_cli
        from fast_job import CONFIG, read
        from hermes_library import access

        verified = self.settings.value("cloud/verified", False, type=bool)
        cli = find_cli(self.settings.value("cloud/codex", ""))
        self.chat_card.description.setText(
            (
                "Konto zuletzt bestätigt · Anmeldung über Codex"
                if verified
                else "Codex gefunden · Anmeldung prüfen"
            )
            if cli
            else "ChatGPT oder Codex auf diesem Mac auswählen und anmelden."
        )
        self.chat_card.action.setText("Konto prüfen" if cli else "Einrichten")
        cfg = read(self.root, CONFIG)
        enabled = access(self.root)
        saved = (
            cfg.get("model") if cfg.get("runtime") in ("hermes", "rapid-mlx") else None
        )
        self.hermes_card.description.setText(
            (
                "Eingerichtet · "
                + saved
                + (" · Mit Seitenbildern" if cfg.get("vision") else " · Nur Text")
            )
            if enabled and saved
            else (
                "Bibliothek freigegeben · Modell wählen"
                if enabled
                else "Bibliothek noch nicht freigegeben"
            )
        )
        self.hermes_card.action.setText("Verwalten" if enabled else "Einrichten")

    def hermes_settings(self):
        from hermes_workspace import setup

        setup(self)
        self.provider_status()

    def account_settings(self):
        if self.setup_codex():
            self.cloud(action="settings")

    def filter_box(self, side):
        self.filters = surface("filters")
        layout = QVBoxLayout(self.filters)
        layout.setSpacing(4)
        self.scope_group = QButtonGroup(self.filters)
        for i, ic in enumerate(["layers", "file-text", "scan-text"]):
            item = btn(
                "  " + self.scope.itemText(i),
                lambda n=i: self.scope.setCurrentIndex(n),
                ic,
            )
            item.setCheckable(True)
            self.scope_group.addButton(item, i)
            layout.addWidget(item)
        self.scope_group.button(0).setChecked(True)
        self.scope.currentIndexChanged.connect(
            lambda i: self.scope_group.button(i).setChecked(True)
        )
        for w in (self.directory, self.docs, self.review_filter, self.synonyms):
            layout.addWidget(w)
        self.synonyms.toggled.connect(self.filter_state)
        layout.addWidget(btn("Zurücksetzen", self.clear_filters))
        self.filters.hide()
        self.filter_button.toggled.connect(self.filters.setVisible)
        side.addWidget(self.filters)

    def filter_state(self):
        n = sum(
            (
                self.scope.currentIndex() > 0,
                self.review_filter.currentIndex() > 0,
                self.docs.currentIndex() > 0,
                not self.synonyms.isChecked(),
            )
        )
        self.filter_button.setText(" Filter" + (f" · {n}" if n else ""))
        self.result_title.setText("Suchergebnisse" if self.has_hits else "Dokumente")
        self.result_title.setToolTip(self.directory.currentText())


class Directory:
    def __init__(self, window, short=False):
        self.window = window
        self.db = window.db
        self.short = short
        self.view, box, head = page("Abkürzungen" if short else "Fachbegriffe")
        self.term_count = named(caption(), "muted")
        head.addWidget(self.term_count)
        self.term_query = search_input(
            "Kürzel oder Langform suchen …"
            if short
            else "Begriff, Synonym oder Abkürzung suchen …"
        )
        box.addWidget(self.term_query)
        row = QHBoxLayout()
        row.setSpacing(20)
        box.addLayout(row, 1)
        self.terms = records("records")
        self.terms.setUniformItemSizes(True)
        self.terms.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.terms.setTextElideMode(Qt.ElideRight)
        row.addWidget(self.terms, 4)
        card, detail = card_body()
        row.addWidget(card, 5)
        self.term_source = named(label(""), "eyebrow")
        self.term_title = named(label(""), "subTitle")
        self.term_alias = label("")
        self.term_alias.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.term_info = named(label(""), "muted")
        self.term_go = btn("In Unterlagen suchen", self.use_term, style="primary")
        for item in [
            self.term_source,
            self.term_title,
            self.term_alias,
            self.term_info,
        ]:
            detail.addWidget(item)
        self.citations = []
        for i in range(3):
            source_button = btn(
                "",
                lambda i=i: self.window.open_source(*self.locations[i]),
                "file-search",
                "action",
            )
            detail.addWidget(source_button)
            source_button.hide()
            self.citations.append(source_button)
        detail.addStretch()
        detail.addWidget(
            named(label("Die aktuellen Suchfilter gelten für die Suche."), "muted")
        )
        detail.addWidget(self.term_go)
        self.term_query.textChanged.connect(self.filter_terms)
        self.terms.currentItemChanged.connect(self.term_detail)
        self.terms.itemActivated.connect(self.use_term)
        self.term_query.returnPressed.connect(self.use_term)

    def load_terms(self):
        from retrieval import BASE_TERMS, abbreviations, groups

        data = (
            abbreviations(self.db)
            if self.short
            else [(g, i < len(BASE_TERMS)) for i, g in enumerate(groups(self.db))]
        )
        self.entries = sorted(
            [(g, base, " ".join(g).casefold()) for g, base in data],
            key=lambda x: x[0][0].casefold(),
        )
        self.filter_terms()

    def filter_terms(self):
        q = self.term_query.text().strip().casefold()
        self.terms.blockSignals(True)
        self.terms.clear()
        for i, (g, _, text) in enumerate(self.entries):
            if q in text:
                item = QListWidgetItem(f"{g[0]}    ·    {g[1]}" if self.short else g[0])
                item.setData(Qt.UserRole, i)
                item.setToolTip(" · ".join(g))
                self.terms.addItem(item)
        self.terms.blockSignals(False)
        n = self.terms.count()
        noun = (
            ("Abkürzung" if n == 1 else "Abkürzungen")
            if self.short
            else ("Begriff" if n == 1 else "Begriffe")
        )
        self.term_count.setText(f"{n} {noun}")
        if self.terms.count():
            self.terms.setCurrentRow(0)
        else:
            self.term_detail(None)

    def term_detail(self, item):
        from pathlib import Path

        from retrieval import phrase, tokens

        self.locations = []
        for b in self.citations:
            b.hide()
        self.term_go.setEnabled(bool(item))
        if not item:
            self.term_source.clear()
            self.term_title.setText(
                "Keine passende Abkürzung" if self.short else "Kein passender Begriff"
            )
            self.term_alias.setText("Versuche einen kürzeren Suchbegriff.")
            self.term_info.clear()
            return
        group, base, _ = self.entries[item.data(Qt.UserRole)]
        self.term_source.setText(
            "GRUNDWORTSCHATZ" if base else "AUS PDF   ·   AUTOMATISCH ERKANNT"
        )
        self.term_title.setText(group[0])
        self.term_alias.setText(
            ("\n".join(group[1:]))
            if self.short
            else (
                "Weitere Bezeichnungen\n\n" + "\n".join(group[1:])
                if len(group) > 1
                else "Im PDF erkannter Fachbegriff"
            )
        )
        expr = " OR ".join(phrase(tokens(t)) for t in group)
        n = self.db.execute(
            "select count(*) from pages where pages match ?", (expr,)
        ).fetchone()[0]
        text = ("1 Seite" if n == 1 else f"{n} Seiten") + " in der gesamten Bibliothek"
        if not base:
            from terminology import sources

            citations = sources(self.db, group, self.short)
            if citations and all(r[3] for r in citations):
                self.term_source.setText("KI-ENTWURF · IM ORIGINAL PRÜFEN")
            for button, (name, number, key, ai) in zip(self.citations, citations):
                self.locations.append((key, number))
                caption = ("KI · " if ai else "") + f"{Path(name).name} · S. {number}"
                button.setText(
                    button.fontMetrics().elidedText(caption, Qt.ElideMiddle, 260)
                )
                button.setToolTip(
                    caption + " · Original öffnen und Suchfilter zurücksetzen"
                )
                button.show()
        self.term_info.setText(text)

    def use_term(self):
        if self.terms.currentItem():
            group, _, _ = self.entries[self.terms.currentItem().data(Qt.UserRole)]
            self.window.search_term(group[0])
