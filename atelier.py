"""Kambium workspace navigation, task pages and first-run guide."""

from collections import Counter
from math import cos, sin

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from brand import draw, symbol
from dialogs import label
from interface import menu_button, named
from manager import Manager
from updates import VERSION

STYLE = """
QWidget#rail{background:qlineargradient(x1:0,y1:0,x2:0.8,y2:1,stop:0 #153f32,stop:1 #0a3329)}
#rail QLabel{color:#fff9e9;background:transparent}
#rail QLabel#brand{font: bold 27px "Georgia","Liberation Serif";color:#fff8e6}
#rail QLabel#caption{font-size:11px;letter-spacing:1.5px;color:#a2beaf;font-weight:600;padding:12px 9px 3px}
#rail QPushButton{color:#e3eee7;text-align:left;background:transparent;border:0;padding:10px 13px;font-size:14px}
#rail QPushButton:checked{background:#ffffff; background:rgba(255,255,255,30);font-weight:600;color:white}
#rail QPushButton:hover{background:rgba(255,255,255,20)}
#rail QListWidget{background:transparent;border:0;outline:0;color:#ddebde;font-size:14px}
#rail QListWidget::item{border-radius:7px;padding:8px 12px}
#rail QListWidget::item:hover,#rail QListWidget::item:selected{background:rgba(255,255,255,26);color:white}
#rail QScrollBar:vertical{background:transparent;width:5px}
#rail QScrollBar::handle:vertical{background:#719785}
QLabel#pageTitle{font:bold 32px "Georgia","Liberation Serif";color:#24352c}
QLabel#subTitle{font:bold 22px "Georgia","Liberation Serif";color:#24352c}
QLabel#subtitle{font-size:14px;font-weight:600;color:#23382d}
QLabel#muted{color:#63736a;font-size:13px}
QWidget#desk{background:#fcfcf9}
QWidget#left,QWidget#reader{background:white}
QFrame#card{background:white;border:1px solid #dde4dc;border-radius:12px}
QLabel#tile{background:#edf4ed;border-radius:11px}
QPushButton#tab{background:transparent;border:none;border-radius:0;color:#67776e;padding:10px 6px;border-bottom:2px solid #e4e9e4}
QPushButton#tab:checked{color:#114831;border-bottom:2px solid #104d39;font-weight:650}
QPushButton#tab:hover{background:#f1f6f1}
QPushButton#tab:disabled{color:#909991}
QLineEdit#query{font-size:16px;border:1px solid #afc1b5;background:#fafbf9;padding:8px 11px;border-radius:10px}
QLineEdit#query:focus{border-color:#367155}
QFrame#filters{background:#fbfcfa;border:1px solid #d7e2d9;border-radius:12px}
#filters QPushButton{text-align:left;padding:7px 10px;background:transparent;border:none}
#filters QPushButton:checked,#filters QPushButton:hover{color:#164e34;background:#e3efe5}
QPushButton#plain{background:transparent;color:#40544a;border:0;padding:6px;border-radius:6px}
QPushButton#plain:hover{background:#edf3ec}
QPushButton#plain:disabled{color:#939b95}
QPushButton#plain:checked{background:#e1ece3;color:#154732}
QWidget#toolbar{background:#f8faf8;border-top:1px solid #e6eae5;border-bottom:1px solid #dde2db}
QScrollArea#canvas{background:#e9ebe8}
QScrollArea#desk{border:0}
QComboBox{background:#fff;border-radius:8px;padding:7px 26px 7px 10px}
QComboBox QAbstractItemView{background:white;border:1px solid #d5dfd7;outline:0;padding:5px;selection-background-color:#e0eee4;selection-color:#104832}
QComboBox QAbstractItemView::item{min-height:31px;padding:2px 9px;border-radius:5px}
QMenu{border-radius:9px;padding:6px}
QMenu::item{padding:9px 22px;border-radius:5px}
QDialog#guide{background:#fffefa;border:1px solid #d7ddd3}
#guide QLabel#kicker{color:#48735c;font-size:11px;letter-spacing:1.7px;font-weight:600}
#guide QLabel#body{color:#536258;font-size:15px}
#guide QLabel#guideTitle{font:bold 28px "Georgia","Liberation Serif"}
QStatusBar{background:#f8faf7}
"""


def btn(text, fn, ic=None, style="plain"):
    b = named(QPushButton(text), style)
    b.setAutoDefault(False)
    if ic:
        b.setIcon(
            symbol(
                ic,
                "#fff"
                if style == "primary"
                else "#c7dccf"
                if style == "railButton"
                else "#3c6452",
            )
        )
        b.setIconSize(QSize(18, 18))
    b.clicked.connect(lambda: fn())
    return b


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
    dlg = named(QDialog(w, Qt.Dialog | Qt.FramelessWindowHint), "guide")
    dlg.setFixedWidth(546)
    dlg.setWindowTitle("Schnellstart")
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(1, 1, 1, 1)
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
            "Wähle in der Bibliothek unter Importieren einen Ordner im Finder. Kambium erfasst auch die Unterordner. Du entscheidest, ob du PDFs verknüpfst oder kopierst.",
        ),
        (
            "Die richtige Stelle finden",
            "Drücke ⌘ F, gib einen Fachbegriff ein und bestätige mit Enter. Öffne einen Treffer, um die markierte Stelle im Original zu lesen. Normen haben einen eigenen Reiter.",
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
    shade = QWidget(w.centralWidget())
    shade.setStyleSheet("background:rgba(6,30,22,90)")
    shade.setGeometry(w.centralWidget().rect())
    shade.show()
    try:
        done = dlg.exec()
        w.settings.setValue("tour/seen", True)
    finally:
        shade.deleteLater()
        dlg.deleteLater()
    if done:
        w.navigate(1)


def page(title):
    widget = named(QWidget(), "desk")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(32, 30, 32, 22)
    layout.setSpacing(16)
    head = QHBoxLayout()
    head.addWidget(named(QLabel(title), "pageTitle"))
    head.addStretch()
    layout.addLayout(head)
    return widget, layout, head


def task(layout, ic, title, description, action, fn):
    frame = named(QFrame(), "card")
    line = QHBoxLayout(frame)
    line.setContentsMargins(21, 16, 21, 16)
    line.setSpacing(18)
    tile = named(QLabel(), "tile")
    tile.setFixedSize(48, 48)
    tile.setAlignment(Qt.AlignCenter)
    tile.setPixmap(symbol(ic, size=26).pixmap(26, 26))
    line.addWidget(tile)
    text = QVBoxLayout()
    text.addWidget(named(QLabel(title), "subtitle"))
    text.addWidget(named(label(description), "muted"))
    line.addLayout(text, 1)
    line.addWidget(btn(action, fn, style="action"))
    layout.addWidget(frame)


def library_page(w):
    view, layout, head = page("Bibliothek")
    head.addWidget(
        menu_button(
            "Ordner",
            [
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
            [("Ordner importieren …", w.folder), ("PDFs importieren …", w.load)],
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
        self.stack.addWidget(self.lexicon())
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
        self.links[3], self.links[4] = self.links[4], self.links[3]
        from PySide6.QtGui import QIcon

        self.setWindowIcon(QIcon(draw(size=128)))
        QShortcut(QKeySequence.StandardKey.Find, self).activated.connect(self.find_text)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.escape_search)

    def escape_search(self):
        if self.stack.currentIndex() != 0:
            self.navigate(0)
        elif self.left.isHidden():
            self.expand()
        elif self.filters.isVisible():
            self.filter_button.setChecked(False)

    def find_text(self):
        self.navigate(0)
        self.query.setFocus()
        self.query.selectAll()

    def navigate(self, n):
        if self.left.isHidden():
            self.expand()
        if n == 2 and self.stack.currentIndex() != 2:
            self.flow.enter()
        if n == 4:
            self.load_terms()
        self.stack.setCurrentIndex(n)
        if n == 4:
            self.term_query.setFocus()
            self.term_query.selectAll()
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

    def lexicon(self):
        view, box, head = page("Fachbegriffe")
        self.term_count = named(QLabel(), "muted")
        head.addWidget(self.term_count)
        self.term_query = named(QLineEdit(), "query")
        self.term_query.setPlaceholderText("Begriff, Synonym oder Abkürzung suchen …")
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
        detail.addStretch()
        detail.addWidget(
            named(label("Die aktuellen Suchfilter bleiben aktiv."), "muted")
        )
        detail.addWidget(self.term_go)
        self.term_query.textChanged.connect(self.filter_terms)
        self.terms.currentItemChanged.connect(self.term_detail)
        self.terms.itemActivated.connect(self.use_term)
        self.term_query.returnPressed.connect(self.use_term)
        return view

    def load_terms(self):
        from retrieval import BASE_TERMS, groups

        self.entries = sorted(
            [
                (g, i < len(BASE_TERMS), " ".join(g).casefold())
                for i, g in enumerate(groups(self.db))
            ],
            key=lambda x: x[0][0].casefold(),
        )
        self.filter_terms()

    def filter_terms(self):
        q = self.term_query.text().strip().casefold()
        self.terms.blockSignals(True)
        self.terms.clear()
        for i, (g, _, text) in enumerate(self.entries):
            if q in text:
                item = QListWidgetItem(g[0])
                item.setData(Qt.UserRole, i)
                item.setToolTip(" · ".join(g))
                self.terms.addItem(item)
        self.terms.blockSignals(False)
        self.term_count.setText(f"{self.terms.count()} Begriffe")
        if self.terms.count():
            self.terms.setCurrentRow(0)
        else:
            self.term_detail(None)

    def term_detail(self, item):
        from pathlib import Path

        from retrieval import phrase, tokens

        self.term_go.setEnabled(bool(item))
        if not item:
            self.term_source.clear()
            self.term_title.setText("Kein passender Begriff")
            self.term_alias.setText("Versuche einen kürzeren Suchbegriff.")
            self.term_info.clear()
            return
        group, base, _ = self.entries[item.data(Qt.UserRole)]
        self.term_source.setText(
            "GRUNDWORTSCHATZ" if base else "AUS PDF   ·   AUTOMATISCH ERKANNT"
        )
        self.term_title.setText(group[0])
        self.term_alias.setText("Weitere Bezeichnungen\n\n" + "\n".join(group[1:]))
        expr = " OR ".join(phrase(tokens(t)) for t in group)
        n = self.db.execute(
            "select count(*) from pages where pages match ?", (expr,)
        ).fetchone()[0]
        text = ("1 Seite" if n == 1 else f"{n} Seiten") + " in der gesamten Bibliothek"
        if not base:
            citations = self.db.execute(
                """select name,number from term_pairs join documents on id=doc
            where term=? and alias=? order by name,number limit 3""",
                group,
            )
            text += "\n\n" + "\n".join(
                f"{Path(name).name} · S. {number}" for name, number in citations
            )
        self.term_info.setText(text)

    def use_term(self):
        if self.terms.currentItem():
            self.search_term(self.terms.currentItem().text())


STYLE += """
QLabel#flowStep,QLabel#activeStep{font-size:14px;padding:9px 0 12px;color:#64786b;border-bottom:2px solid #dce5df}
QLabel#activeStep{color:#114f38;border-color:#145339;font-weight:600}
QFrame#option,QFrame#chosen{background:white;border-radius:13px;border:1px solid #dce4de}
QFrame#option:hover{border-color:#6b9982}
QFrame#chosen{background:#e7f2e9;border-color:#4e896c}
QPushButton#scopeChoice{min-width:205px;font-size:15px;font-weight:600;text-align:left;padding:18px 12px;background:transparent;border:0}
QPushButton#method{background:white;color:#50665a;padding:11px}
QPushButton#method:checked{background:#e7f2e9;border:1px solid #428266;color:#164832;font-weight:600}
QCheckBox#job{font-size:15px;font-weight:600;spacing:10px}
QPushButton#primary:disabled{background:#e3ebe5;color:#68766d;border-color:#e3ebe5}
QLabel#eyebrow{color:#557664;font-weight:600;letter-spacing:1px;font-size:11px}
QListWidget#records{background:white;border:1px solid #dce4de;border-radius:12px;padding:8px;outline:0}
QListWidget#records::item{border-radius:7px;padding:12px 14px;font-size:14px}
QListWidget#records::item:hover{background:#f3f7f3}
QListWidget#records::item:selected{background:#e1efe5;color:#123e2c;font-weight:600}
QPlainTextEdit#review{border:0;background:#f5f7f3;padding:9px}
QDialog{background:#fcfcf9}
QDialog QPushButton{padding:9px 14px;border-radius:9px}
QDialog QLineEdit,QDialog QPlainTextEdit{background:white;padding:10px;border:1px solid #d6e0d8}
QDialog QTableView,QDialog QTreeWidget{background:white;border:1px solid #dae4dc;border-radius:9px}
QDialog QHeaderView::section{background:#eef4ee;padding:9px;border:0}
"""
STYLE += """
QPushButton#scopeChoice:checked,QPushButton#scopeChoice:checked:hover{color:#0e4c35;background:transparent;border:none}
QPushButton#scopeChoice:disabled{color:#829288}
QPushButton#method:checked:hover{background:#d9ebdd;color:#114631}
QLabel#flowStep,QLabel#activeStep{border:0;border-bottom:2px solid #dce5df}
QLabel#activeStep{border-bottom:2px solid #145339}
QLabel#flowTitle{font-size:15px;color:#213d31;font-weight:600}
"""
