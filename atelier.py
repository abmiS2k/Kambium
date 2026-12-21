"""Kambium workspace navigation, task pages and first-run guide."""

from collections import Counter
from math import cos, sin

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from brand import draw, symbol
from course_plan import choose_guide
from kambium_ui import Form, btn, label, menu_button, named, page, task
from manager import Manager
from updates import VERSION


def ring(p, x, y, color, scale=1):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(color))
    for i in range(1, 40):
        r = i * 6.6 * scale
        curve = QPainterPath()
        for j in range(161):
            a = j * 0.03927
            k = r * (
                1
                + 0.06 * sin(5 * a + r * 0.013)
                + 0.072 * cos(3 * a)
                + 0.025 * sin(9 * a + 0.6)
                + 0.02 * cos(7 * a + r * 0.019)
            )
            pos = QPointF(x + k * cos(a) * 1.08, y + k * sin(a))
            (curve.lineTo if j else curve.moveTo)(pos)
        p.drawPath(curve)
    p.restore()


class Banner(QWidget):
    def __init__(self, hero=False):
        super().__init__()
        self.hero = hero
        self.step = 0
        self.setFixedHeight(184 if hero else 112)

    def paintEvent(self, event):
        p = QPainter(self)
        w = self.width()
        if self.hero:
            p.fillRect(self.rect(), QColor("#f6f0e3"))
            ring(p, -35, 143, "#46a78d57")
            ring(p, w + 50, 38, "#46a78d57")
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QColor("#ded4bd"))
            p.setBrush(QColor("#fffcf4"))
            p.drawRoundedRect(w // 2 - 50, 42, 100, 100, 24, 24)
            if not self.step:
                p.drawPixmap(w // 2 - 31, 58, 62, 68, draw(size=190))
            else:
                symbol(["", "book-search", "folders"][self.step], size=62).paint(
                    p, w // 2 - 30, 62, 60, 60
                )
        else:
            ring(p, -23, 114, "#2589b695", 0.74)
        p.end()


def guide(w, first=False):
    if first and w.settings.value("tour/seen", False, type=bool):
        return
    dlg = Form(w, "Schnellstart", 590, guide=True)
    layout = dlg.body
    hero = Banner(True)
    layout.addWidget(hero)
    content = QVBoxLayout()
    content.setContentsMargins(38, 22, 38, 24)
    content.setSpacing(12)
    layout.addLayout(content)
    labels = []
    for name in ["kicker", "guideTitle", "body", "step"]:
        t = named(label(""), name)
        t.setAlignment(Qt.AlignCenter)
        content.addWidget(t)
        labels.append(t)
    labels[2].setMinimumHeight(84)
    steps = [
        (
            "Deine Unterlagen sammeln",
            "Wähle in der Bibliothek unter Importieren einen Ordner oder ziehe ihn aus dem Finder ins Hauptfenster. Kambium erfasst auch die Unterordner. Du entscheidest, ob du PDFs verknüpfst oder kopierst.",
        ),
        (
            "Die richtige Stelle finden",
            "Drücke ⌘ F und gib einen Fachbegriff ein. Die Treffer erscheinen beim Tippen. Öffne einen Treffer, um die markierte Stelle im Original zu lesen. Normen haben einen eigenen Reiter.",
        ),
        (
            "Bei Bedarf analysieren",
            "Die Suche funktioniert direkt nach dem Import. Wähle unter Analyse den Umfang und die Aufgaben. Prüfe die Freigabe. Kursordner schlägst du in der Bibliothek vor.",
        ),
    ]
    line = QHBoxLayout()
    content.addLayout(line)
    back = btn("Zurück", lambda: show(hero.step - 1))
    skip = btn("Überspringen", dlg.reject)
    go = btn(
        "Weiter",
        lambda: show(hero.step + 1) if hero.step < 2 else dlg.accept(),
        style="primary",
    )
    go.setDefault(True)
    line.addWidget(back)
    line.addWidget(skip)
    line.addStretch()
    line.addWidget(go)

    def show(i):
        hero.step = i
        hero.update()
        title, body = steps[i]
        for t, s in zip(
            labels,
            [
                f"KAMBIUM   /   SCHNELLSTART    {i + 1} VON 3",
                title,
                body,
                "   ".join("━━" if j == i else "·" for j in range(3)),
            ],
        ):
            t.setText(s)
        go.setText("Zur Bibliothek" if i == 2 else "Weiter   →")
        back.setVisible(i > 0)

    show(0)
    done = dlg.exec()
    w.settings.setValue("tour/seen", True)
    if done:
        w.navigate(1)


def library_page(w):
    view, layout, head = page("Bibliothek")
    head.addWidget(
        menu_button(
            "Ordner",
            [
                ("Modulübersicht auswählen …", lambda: choose_guide(w)),
                ("Kursmodule vorschlagen …", w.course_folders),
                ("Neuer Ordner …", lambda: w.folder_action("new")),
                ("Umbenennen …", lambda: w.folder_action("rename")),
                ("Entfernen …", lambda: w.folder_action("remove")),
            ],
            "doc",
        )
    )
    head.addWidget(
        menu_button(
            "Importquellen",
            [
                ("Quellen verwalten …", w.sources_dialog),
                ("Jetzt prüfen", lambda: w.sync(False)),
            ],
            "settings",
        )
    )
    head.addWidget(
        menu_button(
            "Importieren",
            [
                ("Ordner importieren …", w.folder),
                ("PDFs oder Bilder importieren …", w.load),
            ],
            "in",
            True,
        )
    )
    w.library_layout = layout
    return view


def action_page(w, settings=False):
    view, layout, head = page("Einstellungen" if settings else "Analyse")
    if settings:
        head.addWidget(named(QLabel("Kambium " + VERSION), "meta"))
        layout.addWidget(named(QLabel("Modelle und Konto"), "subTitle"))
        task(
            layout,
            "server",
            "Lokales Modell",
            "Apple Intelligence, LM Studio, llama.cpp oder Ollama auf diesem Mac.",
            "Modell wählen",
            w.choose_models,
        )
        task(
            layout,
            "cloud",
            "ChatGPT und Codex",
            "Installation auswählen und dein Konto über den Browser verknüpfen.",
            "Einrichten",
            w.account_settings,
        )
        layout.addWidget(named(QLabel("Anwendung"), "subTitle"))
        task(
            layout,
            "download",
            "Updates",
            "Nach einer neuen Mac-Version suchen und den Download prüfen.",
            "Updates …",
            w.check_updates,
        )
        task(
            layout,
            "library",
            "Bibliothek exportieren",
            "PDFs und Suchindex als lokales Archiv sichern.",
            "Exportieren",
            w.save,
        )
        layout.addStretch()
    scroll = named(QScrollArea(), "desk")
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
        self.manager = None
        box = QVBoxLayout(self.rail)
        box.setContentsMargins(14, 24, 14, 14)
        box.setSpacing(5)
        brand = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(
            draw(size=120, color="#fff8e6").scaled(
                36, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        brand.addWidget(mark)
        brand.addWidget(named(QLabel("Kambium"), "brand"))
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
        box.addWidget(named(QLabel("KURSMODULE"), "caption"))
        self.modules = QListWidget()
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

        self.setWindowIcon(QIcon(draw(size=128)))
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
        self.stack.setCurrentIndex(n)
        if n in (4, 6):
            directory.term_query.setFocus()
            directory.term_query.selectAll()
        for i, b in enumerate(self.links):
            b.setChecked(i == n)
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
        self.select(int(doc.fields[4] == "Norm"))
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
                symbol("folder", "#c6dccd"), "  " + (path or "Alle Ordner")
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

    def account_settings(self):
        if self.setup_codex():
            self.cloud(action="settings")

    def filter_box(self, side):
        self.filters = named(QFrame(), "filters")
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
        self.term_count = named(QLabel(), "muted")
        head.addWidget(self.term_count)
        self.term_query = named(QLineEdit(), "query")
        self.term_query.setPlaceholderText(
            "Kürzel oder Langform suchen …"
            if short
            else "Begriff, Synonym oder Abkürzung suchen …"
        )
        self.term_query.setClearButtonEnabled(True)
        self.term_query.addAction(symbol("search"), QLineEdit.LeadingPosition)
        box.addWidget(self.term_query)
        row = QHBoxLayout()
        row.setSpacing(20)
        box.addLayout(row, 1)
        self.terms = named(QListWidget(), "records")
        self.terms.setUniformItemSizes(True)
        self.terms.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.terms.setTextElideMode(Qt.ElideRight)
        row.addWidget(self.terms, 4)
        card = named(QFrame(), "card")
        row.addWidget(card, 5)
        detail = QVBoxLayout(card)
        detail.setContentsMargins(26, 26, 26, 26)
        detail.setSpacing(14)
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
            else "Weitere Bezeichnungen\n\n" + "\n".join(group[1:])
        )
        expr = " OR ".join(phrase(tokens(t)) for t in group)
        n = self.db.execute(
            "select count(*) from pages where pages match ?", (expr,)
        ).fetchone()[0]
        text = ("1 Seite" if n == 1 else f"{n} Seiten") + " in der gesamten Bibliothek"
        if not base:
            citations = self.db.execute(
                """select name,number,doc from term_pairs join documents on id=doc
            where term=? and alias=? order by name,number limit 3""",
                (group[1], group[0]) if self.short else group,
            )
            for button, (name, number, key) in zip(self.citations, citations):
                self.locations.append((key, number))
                caption = f"{Path(name).name} · S. {number}"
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
