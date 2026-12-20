# PyInstaller must dispatch spawned workers before importing the GUI.
if __name__ == "__main__":
    import multiprocessing
    import os

    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    multiprocessing.freeze_support()

import json
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from analysis_cloud import analyze_cloud
from analysis_local import analyze
from atelier import STYLE as ATELIER
from atelier import Workspace, btn, guide
from brand import icon, symbol
from dialogs import Notice, cloud_options, glossary, local_models, panel
from dialogs import files as choose_files
from imports import import_batch
from interface import STYLE, DocumentRow, Picker, named
from library import HOME, connect, export, ingest, page_index, pdf, search, tokens
from models import APPLE, LLAMA, LM, OLLAMA, discover
from performance import Metrics, duration
from quality import backfill, confirm, transcribe, vision
from retrieval import matching_aliases, needs_analysis, saved_page
from updates import VERSION, download, latest


class Job(QThread):
    progress = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.result = self.fn(self.progress.emit)
            self.error = ""
        except Exception as e:
            self.error = str(e) or type(e).__name__
            self.result = ""
        finally:
            self.fn = None


import re
from html import escape

from organizer import Organizer, options
from structure import resolve_pdf


class Window(Workspace, Organizer, QMainWindow):
    measured = Signal(int, object)

    def __init__(self, root=HOME):
        super().__init__()
        self.root = root
        self.db = connect(root)
        self.job = None
        self.row = None
        self.restore_page = False
        self.zoom = 1
        self.setWindowTitle(f"Kambium {VERSION}")
        self.resize(1450, 900)
        shell = QWidget()
        self.setCentralWidget(shell)
        layout = QVBoxLayout(shell)

        def button(text, fn):
            b = QPushButton(text)
            b.clicked.connect(lambda: fn())
            return b

        def line(parent, *items):
            box = QHBoxLayout()
            parent.addLayout(box)
            for w in items:
                box.addWidget(w)

        self.query = QLineEdit()
        self.query.setPlaceholderText("Bibliothek durchsuchen …")
        self.query.returnPressed.connect(self.refresh)
        self.query.textChanged.connect(
            lambda text: self.refresh() if not text.strip() else None
        )
        self.query.setClearButtonEnabled(True)
        self.query.addAction(symbol("search"), QLineEdit.LeadingPosition)
        self.query.setPlaceholderText("Suchen und Enter drücken …")
        self.query.setFixedHeight(45)
        self.stats = named(QLabel(), "meta")
        self.statusBar().addPermanentWidget(self.stats)
        self.metrics = None
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(150)
        self.time_left = QLabel()
        self.report_button = button("Importbericht", self.show_summary)
        self.report_button.hide()
        for widget in (self.bar, self.time_left, self.report_button):
            self.statusBar().addPermanentWidget(widget)
            widget.hide()
        self.measured.connect(self.display_metrics)
        self.stop = button("Import abbrechen", self.stop_import)
        self.statusBar().addPermanentWidget(self.stop)
        self.stop.hide()
        split = QSplitter()
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        self.assemble(layout, split)
        self.left = QWidget()
        split.addWidget(self.left)
        side = QVBoxLayout(self.left)
        named(self.left, "left")
        self.left.setMinimumWidth(328)
        side.setContentsMargins(18, 20, 18, 14)
        side.setSpacing(9)
        side.addWidget(named(self.query, "query"))
        side.addSpacing(9)
        self.result_title = named(QLabel("Dokumente"), "subTitle")
        self.filter_button = btn(
            " Filter", lambda: None, "sliders-horizontal", "action"
        )
        self.filter_button.setCheckable(True)
        line(side, self.result_title, self.filter_button)
        self.count = named(QLabel(), "meta")
        self.scope = Picker(self)
        self.scope.hide()
        self.scope.addItem("PDFs + Analysen", "all")
        self.scope.addItem("Nur PDF-Text", "body")
        self.scope.addItem("Nur Analysen", "notes")
        self.scope.setAccessibleName("Offline-Suchbereich")
        self.scope.setToolTip(
            "Suche im lokalen Index. Nur Analysen zeigt ohne Suchwort alle bereits analysierten Seiten. Es wird kein Modell gestartet."
        )
        self.scope.currentIndexChanged.connect(self.refresh)
        self.setup_structure()
        self.directory.setMinimumContentsLength(10)
        self.docs = Picker()
        self.docs.setMinimumWidth(205)
        self.docs.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.docs.setMinimumContentsLength(22)
        self.docs.view().setTextElideMode(Qt.ElideMiddle)
        self.docs.currentIndexChanged.connect(self.refresh)
        self.review_filter = Picker()
        self.review_filter.addItems(
            [
                "Alle Seiten",
                "Prüfen · offen",
                "Handschrift · offen",
                "Noch ungeprüft",
                "Bestätigt",
            ]
        )
        self.review_filter.setToolTip(
            "Prüfen zeigt offene Hinweise und mögliche Handschrift im aktuellen Suchbereich."
        )
        self.review_filter.currentIndexChanged.connect(self.refresh)

        self.synonyms = QCheckBox("Synonyme")
        self.synonyms.setChecked(True)
        self.synonyms.setToolTip(
            "Auch alternative Fachbegriffe und englische Bezeichnungen finden"
        )
        self.synonyms.toggled.connect(self.refresh)
        self.filter_box(side)
        self.groups = [
            button("Unterlagen", lambda: self.select(0)),
            button("Normen", lambda: self.select(1)),
        ]
        for group in self.groups:
            group.setCheckable(True)
            named(group, "tab")
        line(side, *self.groups)
        self.list = named(QListWidget(), "files")
        self.list.setUniformItemSizes(True)
        self.list.setItemDelegate(DocumentRow(self.list, self))
        self.list.setMinimumHeight(75)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.currentRowChanged.connect(self.show_page)
        side.addWidget(self.list, 2)
        self.tools_toggle = QPushButton("Seitenprüfung && KI")
        self.tools_toggle.setIcon(icon("up"))
        self.tools_toggle.setCheckable(True)
        named(self.tools_toggle, "plain")
        side.addWidget(self.tools_toggle)
        self.tools = QWidget()
        detail = QVBoxLayout(self.tools)
        detail.setContentsMargins(0, 0, 0, 0)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setMinimumHeight(65)
        self.notes.setMaximumHeight(122)
        detail.addWidget(self.notes)
        line(
            detail,
            button("Seite prüfen …", self.edit_review),
            button("Handschrift lesen", self.read_ink),
        )
        self.settings = QSettings("Kambium", "Kambium")
        self.local_provider = self.settings.value("local/provider", OLLAMA)
        if self.local_provider not in (OLLAMA, APPLE, LM, LLAMA):
            self.local_provider = OLLAMA
        self.local_model = self.settings.value("local/model", "gemma3:4b")
        self.model = QLabel()
        self.model.setTextFormat(Qt.PlainText)
        self.model.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.model.setMinimumWidth(115)
        self.update_model_label()
        detail.addWidget(self.model)
        line(
            detail,
            button("Lokal · Seite", lambda: self.ai(True)),
            button("Lokal · PDF", lambda: self.ai(False)),
        )
        detail.addWidget(button("Cloud-Analyse …", self.cloud))
        side.addWidget(self.tools)
        self.tools.hide()
        line(side, named(QLabel("●  Offline-Suche"), "meta"), self.count)
        self.count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.tools_toggle.toggled.connect(self.tools.setVisible)
        self.tools_toggle.toggled.connect(
            lambda visible: visible and self.filter_button.setChecked(False)
        )
        self.filter_button.toggled.connect(
            lambda visible: visible and self.tools_toggle.setChecked(False)
        )
        self.tools_toggle.toggled.connect(
            lambda on: self.tools_toggle.setIcon(
                icon("down", "#ffffff") if on else icon("up")
            )
        )

        right = QWidget()
        split.addWidget(right)
        main = QVBoxLayout(right)
        named(right, "reader")
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        title = QHBoxLayout()
        title.setContentsMargins(18, 11, 18, 11)
        main.addLayout(title)
        self.filename = named(QLabel(), "filename")
        self.filename.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.filename.setTextFormat(Qt.PlainText)
        title.addWidget(self.filename, 1)
        self.source = named(QLabel(), "source")
        title.addWidget(self.source)
        self.external = btn("", self.open_pdf, "square-arrow-out-up-right")
        self.external.setToolTip("Original-PDF öffnen")

        title.addWidget(self.external)
        self.read_analysis = button("Analyse lesen", self.toggle_analysis)
        self.read_analysis.setCheckable(True)
        self.read_analysis.setToolTip(
            "Gespeicherte Analyse anzeigen · offline, ohne Modellaufruf"
        )
        title.addWidget(self.read_analysis)
        self.alias_hint = named(QLabel(), "source")
        self.alias_hint.setTextFormat(Qt.PlainText)
        self.alias_hint.setWordWrap(True)
        self.alias_hint.setContentsMargins(20, 0, 18, 8)
        main.addWidget(self.alias_hint)
        self.analysis_text = QPlainTextEdit()
        self.analysis_text.setReadOnly(True)
        self.analysis_text.setAccessibleName("Gespeicherte Analyse")
        self.analysis_text.setMaximumHeight(160)
        main.addWidget(self.analysis_text)
        self.navigation = named(QWidget(), "toolbar")
        main.addWidget(self.navigation)
        nav = QHBoxLayout(self.navigation)
        nav.setContentsMargins(9, 7, 9, 7)
        nav.setSpacing(5)
        self.page_number = QSpinBox()
        self.page_number.setFixedWidth(56)
        self.page_number.setButtonSymbols(QSpinBox.NoButtons)
        self.page_number.setAlignment(Qt.AlignCenter)
        self.page_number.setKeyboardTracking(False)
        self.page_number.valueChanged.connect(self.goto_page)
        self.page_total = QLabel()
        self.prev = btn("", self.page_number.stepDown, "chevron-left")
        self.next = btn("", self.page_number.stepUp, "chevron-right")
        self.prev.setToolTip("Vorherige Seite")
        self.next.setToolTip("Nächste Seite")
        self.hit_pages = Picker()
        self.hit_pages.setPlaceholderText("Trefferseiten")
        self.hit_pages.activated.connect(
            lambda idx: self.goto_page(self.hit_pages.itemData(idx))
        )
        for widget in (
            self.prev,
            self.page_number,
            self.page_total,
            self.next,
            self.hit_pages,
        ):
            nav.addWidget(widget)
        nav.addStretch()
        self.highlight = QCheckBox("Treffer")
        self.highlight.setChecked(True)
        self.highlight.clicked.connect(self.render)
        self.full = btn("", self.expand, "maximize")
        self.full.setToolTip("Vollansicht · Esc zum Verlassen")
        title.addWidget(self.full)
        for ic, factor, tip in [
            ("minus", 0.8, "Verkleinern"),
            ("fold-horizontal", 0, "Auf Seitenbreite einpassen"),
            ("plus", 1.25, "Vergrössern"),
        ]:
            control = btn("", lambda f=factor: self.resize_page(f), ic)
            control.setToolTip(tip)
            nav.addWidget(control)
        nav.addStretch()
        nav.addWidget(self.highlight)
        self.hit_pages.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
        self.hit_pages.setMinimumContentsLength(7)
        self.hit_pages.setMinimumWidth(128)
        self.view = named(QScrollArea(), "canvas")
        self.image = QLabel()
        self.view.setWidget(self.image)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.view.setAlignment(Qt.AlignHCenter)
        main.addWidget(self.view, 1)
        split.setSizes([385, 855])
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        self.setStyleSheet(STYLE + ATELIER)
        self.fit_timer = QTimer(self)
        self.fit_timer.setSingleShot(True)
        self.fit_timer.timeout.connect(self.render)
        self.view.viewport().installEventFilter(self)
        self.reload()

    def eventFilter(self, watched, event):
        if (
            event.type() == QEvent.Resize
            and watched is self.view.viewport()
            and event.size().width() != event.oldSize().width()
        ):
            self.fit_timer.start(120)
        return super().eventFilter(watched, event)

    def reload(self):
        revision = (
            self.db.execute("pragma data_version").fetchone()[0],
            self.db.total_changes,
        )
        if revision != getattr(self, "_indexed", None):
            page_index(self.db)
            self._indexed = revision
        self.fill_directories()
        self.update_modules()
        self.refresh_library()
        docs, pages = self.db.execute(
            "select count(*),coalesce(sum(total),0) from documents"
        ).fetchone()
        self.count.setText(f"{docs:,} PDFs".replace(",", "’"))
        self.stats.setText(
            f"{pages:,} Seiten    ·    Kambium {VERSION}    ".replace(",", "’")
        )
        old = self.docs.currentData()
        self.docs.blockSignals(True)
        self.docs.clear()
        self.docs.addItem("Alle Dokumente")
        for d in self.db.execute(
            "select documents.*,folder from documents join placement on doc=id order by folder,name"
        ):
            if d["id"] not in self.visible_docs:
                continue
            label = "/".join(filter(None, [d["folder"], Path(d["name"]).name]))
            self.docs.addItem(("Norm · " if d["standard"] else "") + label, d["id"])
            self.docs.setItemData(self.docs.count() - 1, d["name"], Qt.ToolTipRole)
        self.docs.setCurrentIndex(max(0, self.docs.findData(old)))
        self.docs.blockSignals(False)
        self.refresh()

    def open_glossary(self):
        term = glossary(self)
        if term:
            self.navigate(0)
            self.query.setText(term)
            if self.synonyms.isChecked():
                self.refresh()
            else:
                self.synonyms.setChecked(True)

    def refresh(self):
        mode = self.review_filter.currentIndex()
        key = self.docs.currentData()
        self.buckets = [[], []]
        self.matches = {}
        self.analysis_only = self.scope.currentData() == "notes"
        self.has_hits = bool(mode or self.analysis_only or self.query.text().strip())
        if not self.has_hits:
            pref, self.words = False, []
            rows = self.db.execute(
                "select id as doc,name,total,standard,1 as number from documents where ? is null or id=? order by name collate nocase",
                (key, key),
            )
            for r in rows:
                if r["doc"] in self.visible_docs:
                    self.buckets[r["standard"]].append(r)
                    self.matches[r["doc"]] = [1]
        else:
            pref, self.words, rows = search(
                self.db,
                self.query.text(),
                key,
                grouped=True,
                folder=self.directory.currentData(),
                mode=mode,
                scope=self.scope.currentData(),
                synonyms=self.synonyms.isChecked(),
            )
            for row in rows:
                pages = list(map(int, row["numbers"].split(",")))
                self.matches[row["doc"]] = pages
                self.buckets[row["standard"]].append(dict(row, number=pages[0]))
        self.filter_state()
        self.select(int(pref if self.buckets[pref] else not pref))

    def excerpt(self, i):
        if i not in self.excerpts:
            r = self.rows[i]
            page = self.db.execute(
                "select body,notes from pages where rowid=(select pid from page_lookup where doc=? and number=?)",
                (r["doc"], r["number"]),
            ).fetchone()
            body, notes = page or ("", "")
            src = notes if self.analysis_only or r["indirect"] else body
            text = " ".join((src or "").split())
            pattern = self.excerpt_pattern
            hit = pattern.search(text) if pattern else None
            start = max(0, hit.start() - 32) if hit else 0
            part = ("… " if start else "") + text[start : start + 175]
            chunks = pattern.split(part) if pattern else [part]
            self.excerpts[i] = "".join(
                escape(c)
                if j % 2 == 0
                else '<span style="background-color:#ffda92">' + escape(c) + "</span>"
                for j, c in enumerate(chunks)
            )
        return self.excerpts[i]

    def select(self, n):
        self.excerpts = {}
        self.excerpt_pattern = (
            re.compile("(" + "|".join(map(re.escape, self.words)) + ")", re.I)
            if self.words
            else None
        )
        self.rows = self.buckets[n]
        self.list.blockSignals(True)
        self.list.clear()
        for i, b in enumerate(self.groups):
            b.setText(["Unterlagen", "Normen"][i] + f"  ({len(self.buckets[i])})")
            b.setEnabled(bool(self.buckets[i]))
            b.setChecked(i == n and bool(self.rows))
        for r in self.rows:
            count = len(self.matches[r["doc"]])
            desc = f"{r['total']} Seiten" if r["total"] != 1 else "1 Seite"
            if self.has_hits:
                desc += f"   ·   {count} Trefferseite" + ("n" if count != 1 else "")
            if self.analysis_only or (isinstance(r, dict) and r["indirect"]):
                desc = f"Analyse · {count} Trefferseite" + ("n" if count != 1 else "")
            item = QListWidgetItem(f"{Path(r['name']).name}\n{desc}")
            item.setToolTip(r["name"])
            self.list.addItem(item)
        self.list.doItemsLayout()
        self.list.setCurrentRow(0 if self.rows else -1)
        self.list.blockSignals(False)
        self.show_page(self.list.currentRow())

    def show_page(self, i):
        self.row = self.rows[i] if i >= 0 else None
        self.navigation.setEnabled(self.row is not None)
        self.external.setEnabled(self.row is not None)
        self.tools.setEnabled(self.row is not None)
        self.page_rows = {}
        self.hit_pages.blockSignals(True)
        self.hit_pages.clear()
        if not self.row:
            self.image.clear()
            self.notes.clear()
            self.read_analysis.hide()
            self.alias_hint.hide()
            self.analysis_text.clear()
            self.analysis_text.hide()
            self.source.setText(
                "Keine Treffer"
                if self.docs.count() > 1
                else "Zum Start PDFs importieren"
            )
            self.filename.setText(
                "Keine passenden Dokumente"
                if self.docs.count() > 1
                else "Willkommen bei Kambium"
            )
            self.hit_pages.hide()
            self.image.setText(
                (
                    "Keine gespeicherten Analysen im Suchbereich"
                    if self.analysis_only
                    else "Suche oder Filter anpassen"
                )
                if self.docs.count() > 1
                else "Über «Importieren» einen Ordner oder PDFs auswählen"
            )
            self.image.adjustSize()
            self.view.setAlignment(Qt.AlignCenter)
            self.page_number.blockSignals(True)
            self.page_number.setRange(0, 0)
            self.page_number.blockSignals(False)
            self.page_total.clear()
            self.hit_pages.blockSignals(False)
            return
        self.view.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        key = self.row["doc"]
        self.page_rows = {
            r["number"]: r
            for r in self.db.execute(
                "select pages.rowid as pid,doc,number,method,name,standard,model,total from pages join documents on doc=id where pages.rowid in (select pid from page_lookup where doc=?1) and doc=?1",
                (key,),
            )
        }
        if self.has_hits:
            for number in sorted(self.matches[key]):
                self.hit_pages.addItem(f"Treffer · S. {number}", number)
        self.hit_pages.setVisible(bool(self.has_hits))
        self.hit_pages.blockSignals(False)
        self.filename.setText(Path(self.row["name"]).name)
        self.filename.setToolTip(self.row["name"])
        self.page_total.setText(f"/ {self.row['total']}")
        self.page_number.blockSignals(True)
        self.page_number.setRange(1, self.row["total"])
        self.page_number.blockSignals(False)
        self.goto_page(self.row["number"])

    def toggle_analysis(self):
        self.analysis_text.setVisible(self.read_analysis.isChecked())

    def goto_page(self, number):
        if number not in self.page_rows:
            return
        self.row = self.page_rows[number]
        self.page_number.blockSignals(True)
        self.page_number.setValue(number)
        self.page_number.blockSignals(False)
        self.prev.setEnabled(number > 1)
        self.next.setEnabled(number < self.row["total"])
        self.hit_pages.setCurrentIndex(self.hit_pages.findData(number))
        r = self.row
        page = saved_page(self.db, r["pid"])
        available = bool(page["notes"])
        indirect = (
            available
            and self.scope.currentData() == "all"
            and number in self.matches[r["doc"]]
            and needs_analysis(self.db, r["pid"], self.words)
        )
        aliases = (
            matching_aliases(
                self.db,
                r["pid"],
                self.words,
                "body"
                if self.scope.currentData() == "all" and not indirect
                else self.scope.currentData(),
            )
            if number in self.matches[r["doc"]]
            else []
        )
        self.alias_hint.setText("Gefunden über Synonym · " + " · ".join(aliases))
        self.alias_hint.setVisible(bool(aliases))
        self.mark_words = list(self.words) + [
            t for alias in aliases for t in tokens(alias)
        ]
        self.read_analysis.setVisible(available)
        self.read_analysis.setChecked(
            bool(available and (self.analysis_only or indirect))
        )
        self.analysis_text.setPlainText(
            f"Gespeicherter KI-Entwurf · {page['model']} · Seite {number} · PDF hat Vorrang\n{page['notes']}"
            if available
            else ""
        )
        self.toggle_analysis()
        self.notes.setPlainText(
            ("KI-Entwurf · " + r["model"] + "\n" + page["notes"])
            if page["notes"]
            else "Noch keine KI-Analyse. Die Originalseite bleibt massgebend."
        )
        review = self.current_review()
        details = self.review_text(review)
        if details:
            self.notes.setPlainText(details + "\n\n" + self.notes.toPlainText())
        self.tools_toggle.setText(
            "Seite prüfen · Hinweis"
            if review
            and not review["checked"]
            and (review["warning"] or review["kind"])
            else "Seitenprüfung && KI"
        )
        self.source.setText(f"Seite {number} · {r['method']}")
        self.source.setToolTip(r["name"])
        self.boxes = json.loads(page["boxes"])
        self.render()

    def current_review(self):
        return self.db.execute(
            "select * from review where doc=? and number=?",
            (self.row["doc"], self.row["number"]),
        ).fetchone()

    def review_text(self, r):
        if not r:
            return "Noch ungeprüft · Bestand prüfen"
        lines = []
        if r["checked"]:
            lines.append("Manuell geprüft")
        else:
            if r["warning"]:
                lines.append("Prüfen · " + r["warning"])
            if r["kind"]:
                lines.append(r["kind"] + " · unbestätigt")
            if r["draft"]:
                lines.append(r["draft"])
        if r["confirmed"]:
            lines.append("Bestätigte Ergänzung\n" + r["confirmed"])
        return "\n".join(lines)

    def check_library(self):
        self.navigate(0)
        self.scope.setCurrentIndex(0)
        self.query.clear()
        self.docs.setCurrentIndex(0)
        self.directory.setCurrentIndex(0)
        self.review_filter.setCurrentIndex(1)
        self.bar.setRange(0, 0)
        self.time_left.setText("Bestand erfassen …")
        self.bar.show()
        self.time_left.show()
        self.stop.setText("Prüfung abbrechen")
        self.stop.setEnabled(True)
        self.stop.show()
        self.restore_page = True
        self.start(
            lambda notify: backfill(
                self.root,
                notify,
                QThread.currentThread().isInterruptionRequested,
                self.measured.emit,
            )
        )

    def read_ink(self):
        if not self.row:
            return
        if not self.current_review():
            self.statusBar().showMessage("Zuerst Bestand prüfen")
            return
        key, n, model = self.row["doc"], self.row["number"], self.local_model
        self.restore_page = True
        self.start(
            lambda notify: transcribe(
                self.root, key, n, model, notify, self.local_provider
            )
        )

    def edit_review(self):
        if not self.row:
            return
        r = self.current_review()
        if not r:
            self.statusBar().showMessage("Zuerst Bestand prüfen")
            return
        dlg, layout = panel(self, f"Seite {r['number']} prüfen")
        dlg.resize(560, 600)
        layout.addWidget(QLabel("Erfasster Text und bisherige Ergänzungen"))
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(
            self.db.execute(
                "select body from pages where rowid=?", (self.row["pid"],)
            ).fetchone()[0]
        )
        layout.addWidget(body)
        label = QLabel(
            "Ergänzung mit dem Original vergleichen und korrigieren. Nur bestätigter Text wird der Suche hinzugefügt. Leer bestätigen entfernt eine frühere Ergänzung."
        )
        label.setWordWrap(True)
        layout.addWidget(label)
        edit = QPlainTextEdit()
        edit.setPlainText(r["draft"] or r["confirmed"])
        layout.addWidget(edit)
        save = QPushButton("Als geprüft bestätigen")
        save.clicked.connect(dlg.accept)
        layout.addWidget(save)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(dlg.reject)
        layout.addWidget(cancel)
        if dlg.exec():
            r_prev = self.row
            confirm(self.db, r["doc"], r["number"], edit.toPlainText())
            self.refresh()
            self.restore_selection(r_prev)

    def open_pdf(self):
        if not self.row:
            return
        try:
            path = resolve_pdf(self.root, self.db, self.row["doc"])
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
                raise OSError("Kein PDF-Programm verfügbar.")
        except OSError as exc:
            Notice.warning(self, "PDF öffnen", str(exc))

    def render(self):
        if not self.row or (self.job and self.job.isRunning()):
            return
        r = self.row
        try:
            path = resolve_pdf(self.root, self.db, r["doc"])
            opened = pdf.open(path)
        except (OSError, RuntimeError, ValueError) as exc:
            self.image.clear()
            self.image.setTextFormat(Qt.PlainText)
            self.image.setText(str(exc))
            self.image.adjustSize()
            return
        with opened as d:
            p = d[r["number"] - 1]
            z = min(
                5500 / max(p.width, p.height),
                max(400, self.view.viewport().width() - 20) * self.zoom / p.width,
            )
            pix = p.render(z)
            img = QPixmap.fromImage(
                QImage(
                    pix.tobytes(),
                    pix.width,
                    pix.height,
                    pix.width * 3,
                    QImage.Format_RGB888,
                ).copy()
            )
        painter = QPainter(img)
        first = None
        if self.highlight.isChecked() and self.words:
            for word, x, y, u, v in self.boxes:
                if any(t.startswith(w) for t in tokens(word) for w in self.mark_words):
                    bounds = (
                        int(x * pix.width),
                        int(y * pix.height),
                        int((u - x) * pix.width),
                        int((v - y) * pix.height),
                    )
                    painter.fillRect(*bounds, QColor(255, 180, 28, 125))
                    painter.setPen(QColor("#d57500"))
                    painter.drawRect(*bounds)
                    if first is None:
                        first = bounds
        painter.end()
        self.image.setPixmap(img)
        self.image.resize(img.size())
        self.view.ensureVisible(*(first or [0, 0])[:2], 80, 100)

    def resize_page(self, f):
        self.zoom = min(4, max(0.5, self.zoom * f)) if f else 1
        self.render()

    def expand(self):
        self.left.setVisible(self.left.isHidden())
        self.rail.setVisible(not self.left.isHidden())
        self.full.setIcon(symbol("minimize" if self.left.isHidden() else "maximize"))
        self.render()

    def start(self, fn):
        self.centralWidget().setEnabled(False)
        self.job = Job(fn)
        self.job.progress.connect(self.statusBar().showMessage)
        self.job.finished.connect(self.done)
        self.job.start()

    def done(self):
        if not self.background:
            from PySide6.QtCore import QTime

            text = self.job.error or self.job.result or "Abgeschlossen"
            self.history.insertItem(
                0, QTime.currentTime().toString("HH:mm") + "    " + str(text)[:240]
            )
            if self.history.count() > 100:
                self.history.takeItem(100)
        self.centralWidget().setEnabled(True)
        self.stop.hide()
        self.bar.hide()
        self.time_left.hide()
        if self.metrics is not None:
            report = self.metrics.report
            self.metrics = None
            if report:
                self.last_report = report
                self.report_button.show()
                self.show_summary()
        if self.job.error:
            self.statusBar().showMessage(self.job.error.splitlines()[0])
        else:
            self.statusBar().showMessage(self.job.result or "Bereit")
        if self.job.error and not self.background:
            Notice.warning(self, "Kambium", self.job.error)
        previous = self.row if self.background or self.restore_page else None
        self.restore_page = False
        self.stop.setText("Import abbrechen")
        unchanged = (
            self.background
            and self.db.execute("pragma data_version").fetchone()[0] == self.before_sync
        )
        self.background = False
        if unchanged:
            return
        self.reload()
        self.restore_selection(previous)

    def restore_selection(self, previous):
        if previous:
            bucket = previous["standard"]
            for i, r in enumerate(self.buckets[bucket]):
                if r["doc"] == previous["doc"]:
                    self.select(bucket)
                    self.list.setCurrentRow(i)
                    if (
                        not self.review_filter.currentIndex()
                        or previous["number"] in self.matches[r["doc"]]
                    ):
                        self.goto_page(previous["number"])
                    break

    def closeEvent(self, e):
        if self.job and self.job.isRunning():
            e.ignore()
            self.statusBar().showMessage("Verarbeitung läuft. Bitte warten.")
            return
        self.timer.stop()
        self.fit_timer.stop()
        self.view.viewport().removeEventFilter(self)
        self.db.close()
        e.accept()

    def load(self):
        chosen = choose_files(self, "open")
        if chosen:
            self.configure_import(chosen)

    def folder(self):
        chosen = choose_files(self, "folder")
        if chosen:
            self.configure_import(Path(chosen[0]))

    def configure_import(self, selection):
        choice = options(self, selection)
        if choice:
            self.begin_import(selection, **choice)

    def display_metrics(self, percent, seconds):
        self.bar.setRange(0, 100)
        self.bar.setValue(percent)
        remaining = (
            "Fertig"
            if percent == 100
            else "Restzeit wird geschätzt …"
            if seconds is None
            else "Restzeit ca. " + duration(max(seconds, 1))
        )
        self.time_left.setText(f"{percent} %   ·   {remaining}")

    def show_summary(self):
        if hasattr(self, "summary_dialog"):
            self.summary_dialog.close()
            self.summary_dialog.deleteLater()
        dlg, layout = panel(self, "Importbericht")
        self.summary_dialog = dlg
        dlg.resize(660, 550)
        text = QPlainTextEdit(self.last_report)
        text.setReadOnly(True)
        layout.addWidget(text)
        copy = QPushButton("Bericht kopieren")
        copy.clicked.connect(
            lambda: QApplication.clipboard().setText(text.toPlainText())
        )
        layout.addWidget(copy)
        close = QPushButton("Schliessen")
        close.clicked.connect(dlg.close)
        layout.addWidget(close)
        dlg.show()

    def begin_import(self, selection, **choice):
        self.metrics = Metrics(self.measured.emit)
        self.bar.setRange(0, 0)
        self.time_left.setText("0 % · Seiten zählen …")
        self.bar.show()
        self.time_left.show()
        self.scope.setCurrentIndex(0)
        self.review_filter.setCurrentIndex(0)
        self.directory.setCurrentIndex(0)
        self.docs.setCurrentIndex(0)
        self.query.clear()
        self.stop.setEnabled(True)
        self.stop.show()
        self.start(
            lambda notify: import_batch(
                self.root,
                selection,
                notify,
                QThread.currentThread().isInterruptionRequested,
                metrics=self.metrics,
                **choice,
            )
        )

    def stop_import(self):
        self.job.requestInterruption()
        self.stop.setEnabled(False)
        self.statusBar().showMessage("Verarbeitung wird beendet …")

    def check_updates(self):
        self.centralWidget().setEnabled(False)
        self.statusBar().showMessage("Prüfe GitHub auf Updates …")
        self.job = Job(lambda notify: latest())
        self.job.finished.connect(self.update_result)
        self.job.start()

    def update_result(self):
        self.centralWidget().setEnabled(True)
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "Updates", self.job.error)
            return
        tag = self.job.result
        if tag == "":
            Notice.information(self, "Updates", f"Kambium {VERSION} ist aktuell.")
            return
        if (
            Notice.question(
                self,
                "Update verfügbar",
                f"Kambium {tag} ohne Anmeldung herunterladen und nach Prüfung öffnen? Die Installation erfolgt im Finder. Bei lokalen Builds kannst du stattdessen Update.command verwenden.",
            )
            == Notice.Yes
        ):
            self.centralWidget().setEnabled(False)
            self.statusBar().showMessage("Update wird geladen und geprüft …")
            self.job = Job(lambda notify: download(tag))
            self.job.finished.connect(self.download_finished)
            self.job.start()

    def download_finished(self):
        self.centralWidget().setEnabled(True)
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "Download nicht möglich", self.job.error)
            return
        path = self.job.result
        Notice.information(
            self,
            "Update bereit",
            f"Gespeichert in {path}. Beende Kambium vor dem Ersetzen im Ordner Programme. Die Bibliothek bleibt erhalten.",
        )
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            Notice.warning(self, "Bitte im Finder öffnen", str(path))

    def begin_batch(self, run):
        self.restore_page = True
        self.stop.setText("Stoppen")
        self.stop.setEnabled(True)
        self.stop.show()
        self.bar.setRange(0, 0)
        self.bar.show()
        self.time_left.setText("Vorbereitung …")
        self.time_left.show()
        self.start(
            lambda notify: run(
                notify,
                QThread.currentThread().isInterruptionRequested,
                self.measured.emit,
            )
        )

    def course_folders(self):
        from contextlib import closing

        from course_plan import propose

        def scan(notify):
            with closing(connect(self.root)) as db:
                return propose(db, QThread.currentThread().isInterruptionRequested)

        self.centralWidget().setEnabled(False)
        self.stop.setText("Stoppen")
        self.stop.setEnabled(True)
        self.stop.show()
        self.statusBar().showMessage(
            "Kursmodule und gespeicherte KI-Analysen auswerten …"
        )
        self.job = Job(scan)
        self.job.finished.connect(self.review_courses)
        self.job.start()

    def review_courses(self):
        import sqlite3

        from course_dialog import review
        from course_plan import apply_plan

        self.centralWidget().setEnabled(True)
        self.stop.hide()
        self.stop.setText("Import abbrechen")
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "Kursmodule", self.job.error)
            return
        plan = self.job.result
        self.job.result = None
        if plan is None:
            return
        if not plan:
            Notice.information(
                self,
                "Kursmodule",
                "Keine neuen Zuordnungen. Normen und bereits manuell eingeordnete PDFs bleiben unverändert.",
            )
            return
        if not review(self, plan):
            return
        try:
            count = apply_plan(self.db, plan)
        except (ValueError, sqlite3.Error) as exc:
            Notice.warning(self, "Kursmodule", str(exc))
            return
        self.directory.blockSignals(True)
        self.directory.setCurrentIndex(0)
        self.directory.blockSignals(False)
        self.reload()
        self.statusBar().showMessage(f"{count} PDFs in Kursmodule eingeordnet")

    def bulk(self):
        from dialogs import bulk_options

        choice = bulk_options(self)
        if not choice:
            return
        task, missing = choice
        if task == "cloud":
            return self.cloud(True)
        model, provider = self.local_model, self.local_provider
        self.begin_batch(
            lambda notify, stop, emit: analyze(
                self.root, None, model, None, notify, provider, stop, emit, missing
            )
        )

    def setup_codex(self):
        from dialogs import codex_setup

        if codex_setup(self):
            self.statusBar().showMessage(
                "Codex gespeichert · Anmeldung über Cloud-Analyse"
            )
            return True
        return False

    def cloud(self, bulk=False, action="read"):
        from account import find_cli, link

        preferred = self.settings.value("cloud/codex", "")
        if not find_cli(preferred):
            if not self.setup_codex():
                return
            preferred = self.settings.value("cloud/codex", "")
        self.cloud_path = preferred

        self.centralWidget().setEnabled(False)
        self.stop.setEnabled(True)
        self.stop.setText("Abbrechen")
        self.stop.show()
        self.statusBar().showMessage(
            "Im Browser bei ChatGPT anmelden …"
            if action == "login"
            else "ChatGPT-Konto prüfen …"
        )
        self.job = Job(
            lambda notify: link(
                action, QThread.currentThread().isInterruptionRequested, preferred
            )
        )
        self.cloud_action = action
        self.cloud_bulk = bulk
        self.job.finished.connect(self.cloud_ready)
        self.job.start()

    def cloud_ready(self):
        self.centralWidget().setEnabled(True)
        self.stop.hide()
        self.stop.setText("Import abbrechen")
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "ChatGPT", self.job.error)
            return
        if self.cloud_action == "logout":
            self.statusBar().showMessage("ChatGPT-Konto getrennt")
            return
        if not self.job.result:
            if (
                Notice.question(
                    self,
                    "ChatGPT verknüpfen",
                    "Mit deinem ChatGPT-Konto über Codex im Browser anmelden? Kambium verwendet eine separate Anmeldung. Dabei werden noch keine Seiten übertragen.",
                )
                == Notice.Yes
            ):
                self.cloud(self.cloud_bulk, "login")
            return
        if self.stack.currentIndex() == 3:
            name, _ = self.job.result
            from dialogs import actions

            dlg, box = panel(self, "ChatGPT")
            box.addWidget(QLabel("Verbunden · " + name))
            actions(dlg, box, "Konto trennen", destructive=True)
            if dlg.exec():
                self.cloud(action="logout")
            return
        if not self.cloud_bulk and self.row is None:
            Notice.information(
                self,
                "Cloud-Analyse",
                "Wähle eine PDF aus oder öffne Analyse → PDFs analysieren.",
            )
            return
        row = None if self.cloud_bulk else self.row
        config = cloud_options(self, row, self.job.result)
        if config == "logout":
            self.cloud(self.cloud_bulk, "logout")
        elif config:
            key = row["doc"] if row is not None else None
            self.begin_batch(
                lambda *args: analyze_cloud(
                    self.root, key, *config, *args, preferred=self.cloud_path
                )
            )

    def update_model_label(self):
        title = f"{self.local_provider} · {self.local_model}"
        self.model.setText(title)
        self.model.setToolTip(title)

    def choose_models(self):
        self.centralWidget().setEnabled(False)
        self.statusBar().showMessage("Suche lokale Modelle …")
        self.job = Job(lambda notify: discover())
        self.job.finished.connect(self.show_models)
        self.job.start()

    def show_models(self):
        self.centralWidget().setEnabled(True)
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "Lokale Modelle", self.job.error)
            return
        self.available_models = self.job.result
        choice = local_models(self)
        if choice:
            self.local_provider, self.local_model = choice
            self.settings.setValue("local/provider", self.local_provider)
            self.settings.setValue("local/model", self.local_model)
            self.update_model_label()
            self.statusBar().showMessage(self.model.text())

    def ai(self, single):
        if not self.row:
            return
        r = self.row
        model = self.local_model
        self.stop.setText("Analyse stoppen")
        self.stop.setEnabled(True)
        self.stop.show()
        self.restore_page = True
        self.start(
            lambda notify: (
                analyze(
                    self.root,
                    r["doc"],
                    model,
                    r["number"] if single else None,
                    notify,
                    self.local_provider,
                    QThread.currentThread().isInterruptionRequested,
                )
                or "Analyse abgeschlossen"
            )
        )

    def save(self):
        chosen = choose_files(self, "save")
        path = chosen[0] if chosen else None
        if path:
            self.start(
                lambda notify: export(self.root, Path(path)) or "Bibliothek exportiert"
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    from PySide6.QtCore import QLibraryInfo, QTranslator

    translator = QTranslator(app)
    if translator.load("qtbase_de", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setApplicationName("Kambium")
    app.setApplicationDisplayName("Kambium")
    if "--self-test" in sys.argv:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "Test.pdf"
            from sample_pdf import Sample

            with Sample() as d:
                d.new_page().insert_text((55, 95), "Werkvertrag", fontsize=36)
                d.save(example)
            if sys.platform == "darwin":
                with pdf.open(example) as test_doc:
                    if "werkvertrag" not in vision(test_doc[0].png(1684)).lower():
                        raise RuntimeError("Vision-Selbsttest fehlgeschlagen")
            ingest(root, example, force=True)
            # The frozen app must spawn real OCR workers, not extra GUI instances.
            with tempfile.TemporaryDirectory() as sample:
                sample_pdf = Path(sample) / "Scans.pdf"
                with pdf.open(example) as source:
                    scan = source[0].render(2)
                    scan.save(
                        sample_pdf,
                        "PDF",
                        resolution=144,
                        save_all=True,
                        append_images=[scan.copy(), scan.copy()],
                    )
                import_batch(root, [sample_pdf], lambda message: None, workers=2)
            with connect(root) as verification:
                if len(search(verification, "Werkvertrag")[2]) != 4:
                    raise RuntimeError("Parallele OCR fehlgeschlagen")
            win = Window(root)
            win.show()
            app.processEvents()
            win.query.setText("Werkvertrag")
            win.refresh()
            if not win.row or win.image.pixmap().isNull():
                raise RuntimeError("OCR oder Vorschau fehlgeschlagen")
            win.close()
        sys.exit(0)
    win = Window()
    win.show()
    win.render()
    QTimer.singleShot(0, lambda: guide(win, True))
    sys.exit(app.exec())
