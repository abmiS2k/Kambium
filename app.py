# PyInstaller must dispatch spawned workers before importing the GUI.
if __name__ == "__main__":
    import multiprocessing
    import os

    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    multiprocessing.freeze_support()
    import sys

    if len(sys.argv) == 3 and sys.argv[1] == "kambium-worker":
        from fast_job import worker
        from library import HOME, prepare

        prepare()

        worker(HOME, sys.argv[2])
        raise SystemExit(0)

    if sys.argv[1:] == ["kambium-mcp"]:
        from hermes_mcp import serve
        from library import HOME, prepare

        prepare()

        serve(HOME)
        raise SystemExit(0)

import json
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QListWidgetItem,
    QMainWindow,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from atelier import Workspace, guide
from brand import symbol
from dialogs import Notice, local_models
from imports import import_batch
from kambium_ui import (
    DocumentRow,
    ImagePane,
    PageImage,
    Picker,
    ScrollPage,
    actions,
    btn,
    caption,
    editor,
    install,
    label,
    named,
    number_input,
    option,
    panel,
    progress,
    records,
    search_input,
    split_view,
    stylesheet,
)
from kambium_ui.files import files as choose_files
from library import HOME, connect, export, ingest, page_index, pdf, search, tokens
from models import HERMES, OLLAMA, PROVIDERS, disconnect_hermes, discover
from performance import Metrics, duration
from quality import confirm, vision
from retrieval import matching_aliases, needs_analysis, saved_page
from topics import plain_notes
from updates import VERSION, download, latest


def page_pixmap(pix):
    return QPixmap.fromImage(
        QImage(
            pix.tobytes(),
            pix.width,
            pix.height,
            pix.width * 3,
            QImage.Format_RGB888,
        ).copy()
    )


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
    login_ready = Signal(str)

    def __init__(self, root=HOME):
        super().__init__()
        self.root = root
        self.db = connect(root)
        import fast_job
        import run_archive

        run_archive.recover(self.db, fast_job.read(root, fast_job.STATE))
        self.job = None
        self.row = None
        self.restore_page = False
        self.zoom = 1
        self.setWindowTitle(f"Kambium {VERSION}")
        self.resize(1450, 900)
        self.setAcceptDrops(True)
        shell = QWidget()
        self.setCentralWidget(shell)
        layout = QVBoxLayout(shell)

        def line(parent, *items):
            box = QHBoxLayout()
            parent.addLayout(box)
            for w in items:
                box.addWidget(w)

        self.query = search_input("Bibliothek durchsuchen …")
        self.query.returnPressed.connect(self.refresh)
        self.live = QTimer(self)
        self.live.setSingleShot(True)
        self.live.timeout.connect(self.refresh)
        self.query.textChanged.connect(
            lambda text: self.live.start(220) if text.strip() else self.refresh()
        )
        self.stats = named(caption(), "meta")
        self.statusBar().addPermanentWidget(self.stats)
        self.metrics = None
        self.bar = progress()
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(150)
        self.time_left = caption()
        self.report_button = btn("Importbericht", self.show_summary)
        self.report_button.hide()
        self.login_url = ""
        self.login_button = btn("Anmeldelink kopieren", self.copy_login)
        self.statusBar().addPermanentWidget(self.login_button)
        self.login_button.hide()
        self.login_ready.connect(self.present_login)
        for widget in (self.bar, self.time_left, self.report_button):
            self.statusBar().addPermanentWidget(widget)
            widget.hide()
        self.measured.connect(self.display_metrics)
        self.stop = btn("Import abbrechen", self.stop_import)
        self.statusBar().addPermanentWidget(self.stop)
        self.stop.hide()
        split = split_view()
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
        self.result_title = named(caption("Dokumente"), "subTitle")
        self.filter_button = btn(
            " Filter", lambda: None, "sliders-horizontal", "action"
        )
        self.filter_button.setCheckable(True)
        line(side, self.result_title, self.filter_button)
        self.count = named(caption(), "meta")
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

        self.synonyms = option("Synonyme")
        self.synonyms.setChecked(True)
        self.synonyms.setToolTip(
            "Auch alternative Fachbegriffe, englische Bezeichnungen und verwandte Seiten finden"
        )
        self.synonyms.toggled.connect(self.refresh)
        self.filter_box(side)
        self.groups = [
            btn("Unterlagen", lambda: self.select(0)),
            btn("Normen", lambda: self.select(1)),
        ]
        for group in self.groups:
            group.setCheckable(True)
            named(group, "tab")
        line(side, *self.groups)
        self.list = records("files")
        self.list.setUniformItemSizes(True)
        self.list.setItemDelegate(DocumentRow(self.list, self))
        self.list.setMinimumHeight(75)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.currentRowChanged.connect(self.show_page)
        side.addWidget(self.list, 2)
        self.tools_toggle = btn(
            "Hinweise zur Seite", lambda: None, "notebook-pen", "plain"
        )
        self.tools_toggle.setCheckable(True)
        side.addWidget(self.tools_toggle)
        self.tools = QWidget()
        detail = QVBoxLayout(self.tools)
        detail.setContentsMargins(0, 0, 0, 0)
        self.notes = named(editor(), "review")
        self.notes.setReadOnly(True)
        self.notes.setMaximumHeight(94)
        detail.addWidget(self.notes)
        self.edit_button = btn(
            "Mit Original vergleichen", self.edit_review, "file-search", "action"
        )
        detail.addWidget(self.edit_button)
        self.settings = QSettings("Kambium", "Kambium")
        self.local_provider = self.settings.value("local/provider", OLLAMA)
        if self.local_provider not in PROVIDERS:
            self.local_provider = OLLAMA
        self.local_model = self.settings.value("local/model", "gemma3:4b")
        side.addWidget(self.tools)
        self.tools.hide()
        line(side, named(caption("●  Offline-Suche"), "meta"), self.count)
        self.count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.tools_toggle.toggled.connect(self.tools.setVisible)
        self.tools_toggle.toggled.connect(
            lambda visible: visible and self.filter_button.setChecked(False)
        )
        self.filter_button.toggled.connect(
            lambda visible: visible and self.tools_toggle.setChecked(False)
        )
        right = QWidget()
        split.addWidget(right)
        main = QVBoxLayout(right)
        named(right, "reader")
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        title = QHBoxLayout()
        title.setContentsMargins(18, 11, 18, 11)
        title.setSpacing(12)
        main.addLayout(title)
        self.filename = named(caption(), "filename")
        self.filename.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.filename.setTextFormat(Qt.PlainText)
        title.addWidget(self.filename, 1)
        self.source = named(caption(), "source")
        title.addWidget(self.source)
        self.read_analysis = btn("Analyse lesen", self.toggle_analysis, style="action")
        self.read_analysis.setCheckable(True)
        self.read_analysis.setToolTip(
            "Gespeicherte Analyse anzeigen · offline, ohne Modellaufruf"
        )
        title.addWidget(self.read_analysis)
        self.alias_hint = named(caption(), "source")
        self.alias_hint.setTextFormat(Qt.PlainText)
        self.alias_hint.setWordWrap(True)
        self.alias_hint.setContentsMargins(20, 0, 18, 8)
        main.addWidget(self.alias_hint)
        from hermes_workspace import results

        self.hermes_refs = btn("", lambda: results(self, True), style="action")
        main.addWidget(self.hermes_refs)
        self.analysis_text = editor()
        self.analysis_text.setReadOnly(True)
        self.analysis_text.setAccessibleName("Gespeicherte Analyse")
        self.analysis_text.setMaximumHeight(160)
        main.addWidget(self.analysis_text)
        self.navigation = named(QWidget(), "toolbar")
        main.addWidget(self.navigation)
        nav = QHBoxLayout(self.navigation)
        nav.setContentsMargins(9, 7, 9, 7)
        nav.setSpacing(5)
        self.page_number = number_input("Seite")
        self.page_number.setFixedWidth(56)
        self.page_number.setButtonSymbols(QSpinBox.NoButtons)
        self.page_number.setAlignment(Qt.AlignCenter)
        self.page_number.setKeyboardTracking(False)
        self.page_number.valueChanged.connect(self.goto_page)
        self.page_total = caption()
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
        self.highlight = option("Treffer")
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
        self.view = ScrollPage("canvas")
        self.image = PageImage()
        self.comment_pin = btn("", self.edit_review, "notebook-pen", "primary")
        self.comment_pin.setAccessibleName("Hinweis prüfen")
        self.comment_pin.setToolTip("Vorschlag mit dem Original vergleichen")
        self.comment_pin.setParent(self.image)
        self.comment_pin.hide()
        self.view.setWidget(self.image)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.view.setAlignment(Qt.AlignHCenter)
        main.addWidget(self.view, 1)
        split.setSizes([385, 855])
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        install(self)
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
            f"{pages:,} {'Seite' if pages == 1 else 'Seiten'}    ·    Kambium {VERSION}    ".replace(
                ",", "’"
            )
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
        self.navigate(4)

    def search_term(self, term):
        if term:
            self.navigate(0)
            self.query.setText(term)
            if self.synonyms.isChecked():
                self.refresh()
            else:
                self.synonyms.setChecked(True)

    def refresh(self):
        self.live.stop()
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
            from hybrid import lookup

            pref, self.words, rows = lookup(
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
            src = (
                plain_notes(notes or "")
                if self.analysis_only or r["indirect"]
                else body
            )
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
            if isinstance(r, dict) and r.get("related"):
                desc = r["related"]
            item = QListWidgetItem(f"{Path(r['name']).name}\n{desc}")
            item.setToolTip(r["name"])
            self.list.addItem(item)
        self.list.doItemsLayout()
        self.list.setCurrentRow(0 if self.rows else -1)
        self.list.blockSignals(False)
        self.show_page(self.list.currentRow())

    def show_page(self, i):
        self.comment_pin.hide()
        self.row = self.rows[i] if i >= 0 else None
        self.navigation.setEnabled(self.row is not None)
        self.tools_toggle.setVisible(self.row is not None)
        if not self.row:
            self.tools_toggle.setChecked(False)
        self.tools.setEnabled(self.row is not None)
        self.page_rows = {}
        self.hit_pages.blockSignals(True)
        self.hit_pages.clear()
        if not self.row:
            self.image.clear()
            self.notes.clear()
            self.read_analysis.hide()
            self.hermes_refs.hide()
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
                else "Über «Bibliothek → Importieren» einen Ordner oder PDFs auswählen"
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
        self.comment_pin.hide()
        self.row = self.page_rows[number]
        self.page_number.blockSignals(True)
        self.page_number.setValue(number)
        self.page_number.blockSignals(False)
        self.prev.setEnabled(number > 1)
        self.next.setEnabled(number < self.row["total"])
        self.hit_pages.setCurrentIndex(self.hit_pages.findData(number))
        r = self.row
        from hermes_library import references

        count = len(references(self.db, r["doc"], number))
        self.hermes_refs.setVisible(count > 0)
        self.hermes_refs.setText(
            f"Hermes · {count} Querverweis" + ("e" if count != 1 else "")
        )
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
            f"Gespeicherter KI-Entwurf · {page['model']} · Seite {number} · PDF hat Vorrang\n{plain_notes(page['notes'])}"
            if available
            else ""
        )
        self.toggle_analysis()
        review = self.current_review()
        self.notes.setPlainText(self.review_text(review) or "Keine offenen Hinweise.")
        self.edit_button.setVisible(bool(review))
        self.open_comment = bool(
            review
            and not review["checked"]
            and (review["warning"] or review["draft"] or review["kind"])
        )
        self.edit_button.setText(
            "Vorschlag prüfen" if self.open_comment else "Ergänzung bearbeiten"
        )
        self.tools_toggle.setText(
            "Offener Hinweis zur Seite"
            if review
            and not review["checked"]
            and (review["warning"] or review["kind"])
            else "Hinweise zur Seite"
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
            return "Unter Analyse die Aufgabe «Seiten prüfen» wählen."
        lines = []
        if r["checked"]:
            lines.append("Manuell geprüft")
        else:
            if r["warning"]:
                lines.append("Prüfen · " + r["warning"])
            if r["kind"]:
                lines.append(r["kind"] + " · unbestätigt")
            if r["draft"]:
                lines.append("Erkennungsvorschlag " + chr(10) + r["draft"])
        if r["confirmed"]:
            lines.append("Bestätigte Ergänzung\n" + r["confirmed"])
        return "\n".join(lines)

    def edit_review(self):
        if not self.row:
            return
        r = self.current_review()
        if not r:
            self.statusBar().showMessage("Zuerst Bestand prüfen")
            return
        dlg, layout = panel(self, f"Seite {r['number']} prüfen", 980)
        row = QHBoxLayout()
        row.setSpacing(24)
        layout.addLayout(row, 1)
        try:
            with pdf.open(resolve_pdf(self.root, self.db, r["doc"])) as source:
                page = source[r["number"] - 1]
                original = page_pixmap(page.render(4200 / max(page.height, page.width)))
                anchors = page.marks() if self.open_comment else []
            if anchors:
                pen = QPainter(original)
                pen.setPen(QColor("#ba6200"))
                for mark in anchors:
                    x, y, u, v = mark.box
                    width, height = original.width(), original.height()
                    stroke = pen.pen()
                    stroke.setWidth(7)
                    pen.setPen(stroke)
                    pen.drawRoundedRect(
                        int(x * width) - 9,
                        int(y * height) - 9,
                        int((u - x) * width) + 18,
                        int((v - y) * height) + 18,
                        12,
                        12,
                    )
                pen.end()
            pane = ImagePane(original)
            row.addWidget(pane, 5)
            if anchors:

                def locate():
                    if self.forms and self.forms[-1] is dlg:
                        pane.viewport.ensureVisible(
                            int(anchors[0].box[0] * pane.display.width()),
                            int(anchors[0].box[1] * pane.display.height()),
                            80,
                            120,
                        )

                QTimer.singleShot(30, locate)
        except (OSError, RuntimeError, ValueError, IndexError):
            unavailable = caption(
                "Original nicht verfügbar. Bitte die Importquelle prüfen."
            )
            unavailable.setWordWrap(True)
            row.addWidget(unavailable, 5)
        fields = QVBoxLayout()
        row.addLayout(fields, 4)

        reason = (
            " · ".join(filter(None, [r["kind"], r["warning"]])) or "Ergänzung zur Seite"
        )
        fields.addWidget(named(label(reason), "flowTitle"))
        fields.addWidget(named(caption("Erfasster Text"), "subtitle"))
        body = editor()
        body.setReadOnly(True)
        body.setPlainText(
            self.db.execute(
                "select body from pages where rowid=?", (self.row["pid"],)
            ).fetchone()[0]
        )
        body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        body.setMinimumHeight(78)
        fields.addWidget(body, 1)
        fields.addWidget(
            named(
                caption(
                    "Vorschlag · direkt bearbeitbar"
                    if r["draft"]
                    else "Eigene Ergänzung"
                ),
                "subtitle",
            )
        )
        edit = editor()
        edit.setPlainText(r["draft"] or r["confirmed"])
        edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        edit.setMinimumHeight(78)
        fields.addWidget(edit, 1)
        hint = named(
            caption(
                "Nur bestätigte Ergänzungen werden durchsuchbar. Eine leere Bestätigung entfernt die bisherige Ergänzung."
            ),
            "muted",
        )
        hint.setWordWrap(True)
        fields.addWidget(hint)
        if r["draft"]:
            hint.setText(
                "Vergleiche den Vorschlag mit dem Original. Annehmen macht den Text durchsuchbar. Ablehnen behält bisher bestätigte Ergänzungen."
            )
        else:
            hint.setText(
                "Prüfe die Seite am Original. Ergänze fehlenden Text oder quittiere den Hinweis ohne Änderung."
            )
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        buttons.addWidget(btn("Später", dlg.reject))
        buttons.addStretch()
        if r["draft"]:
            buttons.addWidget(btn("Ablehnen", lambda: dlg.done(2), style="danger"))
        buttons.addWidget(btn("Bearbeiten", lambda: edit.setFocus(), style="action"))
        save = btn(
            "Annehmen" if r["draft"] else "Als geprüft quittieren",
            dlg.accept,
            style="primary",
        )
        buttons.addWidget(save)

        def changed():
            value = edit.toPlainText().strip()
            save.setText(
                "Ergänzung entfernen"
                if not value and r["confirmed"]
                else "Änderung bestätigen"
                if value
                else "Als geprüft quittieren"
            )
            save.setEnabled(bool(value) or not r["draft"])

        edit.textChanged.connect(changed)
        result = dlg.exec()
        if result:
            r_prev = self.row
            confirm(
                self.db,
                r["doc"],
                r["number"],
                r["confirmed"] if result == 2 else edit.toPlainText(),
            )
            self.statusBar().showMessage(
                "Vorschlag abgelehnt" if result == 2 else "Seite geprüft", 4000
            )
            self.refresh()
            self.restore_selection(r_prev)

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
            marks = p.marks() if self.open_comment else []
            z = min(
                5500 / max(p.width, p.height),
                max(400, self.view.viewport().width() - 20) * self.zoom / p.width,
            )
            density = min(2.0, 5500 / (max(p.width, p.height) * z))
            pix = p.render(z * density)
            img = page_pixmap(pix)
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
        img.setDevicePixelRatio(density)
        self.image.setPixmap(img)
        self.image.resize(img.deviceIndependentSize().toSize())
        if self.open_comment:
            left, top = marks[0].box[:2] if marks else (1, 0)
            self.comment_pin.adjustSize()
            self.comment_pin.move(
                max(
                    0,
                    min(
                        self.image.width() - self.comment_pin.width(),
                        int(left * self.image.width())
                        if left > 0
                        else self.image.width(),
                    ),
                ),
                max(0, int(top * self.image.height()) - self.comment_pin.height()),
            )
            self.comment_pin.show()
        x, y = (first or [0, 0])[:2]
        self.view.ensureVisible(round(x / density), round(y / density), 80, 100)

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
                QTimer.singleShot(0, self.show_summary)
        if self.job.error:
            self.statusBar().showMessage(self.job.error.splitlines()[0])
        else:
            self.statusBar().showMessage(self.job.result or "Bereit")
        if self.job.error and not self.background and not self.flow.running:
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
        if self.flow.running:
            self.flow.finish(
                self.job.error or self.job.result or "Auftrag abgeschlossen"
            )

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

    def dragEnterEvent(self, event):
        from kambium_ui.files import dropped_paths

        if (
            self.centralWidget().isEnabled()
            and not self.forms
            and not self.choice
            and dropped_paths(event.mimeData())
        ):
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def dropEvent(self, event):
        from kambium_ui.files import dropped_paths

        selection = dropped_paths(event.mimeData())
        if (
            selection
            and self.centralWidget().isEnabled()
            and not self.forms
            and not self.choice
        ):
            event.setDropAction(Qt.CopyAction)
            event.accept()
            QTimer.singleShot(0, lambda: self.configure_import(selection))

    def closeEvent(self, e):
        if self.choice:
            self.choice.dismiss()
        if self.forms:
            waiting = self.forms[-1].loop.isRunning()
            self.forms[-1].reject()
            if waiting:
                e.ignore()
                return
        if self.job and self.job.isRunning():
            e.ignore()
            self.statusBar().showMessage("Verarbeitung läuft. Bitte warten.")
            return
        self.timer.stop()
        self.fit_timer.stop()
        self.live.stop()
        self.calculator.preview_timer.stop()
        self.network.delay.stop()
        self.network.timer.stop()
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
        from batch_metrics import remaining as eta

        remaining = (
            "Fertig"
            if percent == 100
            else "Restzeit wird geschätzt …"
            if seconds is None
            else "Restzeit ca. "
            + (eta(seconds) if seconds >= 3600 else duration(max(seconds, 1)))
        )
        self.time_left.setText(f"{percent} %   ·   {remaining}")

    def show_summary(self):
        if self.forms or self.job and self.job.isRunning():
            return
        dlg, layout = panel(self, "Importbericht", 850)
        text = editor(self.last_report)
        text.setReadOnly(True)
        layout.addWidget(text)
        layout.addWidget(
            btn(
                "Bericht kopieren",
                lambda: QApplication.clipboard().setText(text.toPlainText()),
                style="action",
            )
        )
        actions(dlg, layout, "Schliessen", cancel=False)
        dlg.push()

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
                f"Kambium {tag} ohne Anmeldung herunterladen und prüfen? Die Installation erfolgt im Finder. Bei lokalen Builds kannst du stattdessen Update.command verwenden.",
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

    def setup_codex(self):
        from dialogs import codex_setup

        if codex_setup(self):
            self.statusBar().showMessage("Codex gespeichert")
            return True
        return False

    def present_login(self, url):
        self.login_url = url
        self.login_button.show()
        self.statusBar().showMessage(
            "Link kopieren und auf diesem Mac im Browser einfügen."
        )

    def copy_login(self):
        if self.login_url:
            QApplication.clipboard().setText(self.login_url)
            self.statusBar().showMessage(
                "Link kopiert. Im Browser auf diesem Mac öffnen und Anmeldung bestätigen."
            )

    def cloud(self, action="read"):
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
                action,
                QThread.currentThread().isInterruptionRequested,
                preferred,
                self.login_ready.emit,
            )
        )
        self.cloud_action = action
        self.job.finished.connect(self.cloud_ready)
        self.job.start()

    def cloud_ready(self):
        self.login_button.hide()
        if self.login_url and QApplication.clipboard().text() == self.login_url:
            QApplication.clipboard().clear()
        self.login_url = ""
        self.centralWidget().setEnabled(True)
        self.stop.hide()
        self.stop.setText("Import abbrechen")
        self.statusBar().clearMessage()
        if self.job.error:
            Notice.warning(self, "ChatGPT", self.job.error)
            return
        self.settings.setValue(
            "cloud/verified", bool(self.job.result) and self.cloud_action != "logout"
        )
        self.provider_status()
        if self.cloud_action == "logout":
            self.statusBar().showMessage("ChatGPT-Konto getrennt")
            return
        if not self.job.result:
            if (
                Notice.question(
                    self,
                    "ChatGPT verknüpfen",
                    "Anmeldelink für ChatGPT anfordern? Kopiere ihn unten im Fenster und öffne ihn auf diesem Mac in deinem Browser. Teile den Link mit niemandem. Es werden keine PDF-Seiten übertragen.",
                )
                == Notice.Yes
            ):
                self.cloud("login")
            return
        if self.stack.currentIndex() == 3:
            name, _ = self.job.result

            dlg, box = panel(self, "ChatGPT")
            box.addWidget(caption("Verbunden · " + name))
            actions(dlg, box, "Konto trennen", destructive=True)
            if dlg.exec():
                self.cloud(action="logout")
            return
        if self.stack.currentWidget() is self.flow and self.flow.step == 1:
            self.flow.connected(self.job.result)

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
            if self.local_provider != HERMES:
                disconnect_hermes()
            self.settings.setValue("local/provider", self.local_provider)
            self.settings.setValue("local/model", self.local_model)
            if self.stack.currentWidget() is self.flow:
                self.flow.update_options()
            self.statusBar().showMessage(f"{self.local_provider} · {self.local_model}")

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
    app.setStyleSheet(stylesheet())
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
    from storage_upgrade import prepare

    try:
        prepare()
    except (ValueError, OSError) as error:
        from PySide6.QtWidgets import QLabel

        win = QLabel(
            str(error)
            if isinstance(error, ValueError)
            else "Bibliothek konnte nicht verschoben werden. Bitte Zugriffsrechte und Speicherort prüfen."
        )
        win.setWindowTitle("Kambium · Bibliothek")
        win.setWordWrap(True)
        win.setMargin(24)
        win.resize(540, 180)
        win.show()
        sys.exit(app.exec())
    win = Window()
    win.show()
    win.render()
    QTimer.singleShot(0, lambda: guide(win, True))
    sys.exit(app.exec())
