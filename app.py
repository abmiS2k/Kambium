# PyInstaller must dispatch spawned workers before importing the GUI.
if __name__ == "__main__":
    import multiprocessing
    import os

    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    multiprocessing.freeze_support()

import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from analysis_local import analyze
from imports import import_batch
from library import HOME, connect, export, ingest, pdf, search, tokens
from updates import RELEASES, VERSION, download, latest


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


from organizer import Organizer, options
from structure import resolve_pdf


class Window(Organizer, QMainWindow):
    def __init__(self, root=HOME):
        super().__init__()
        self.root = root
        self.db = connect(root)
        self.job = None
        self.row = None
        self.zoom = 1
        self.setWindowTitle(f"Werkblatt {VERSION} · Verwaltung")
        self.resize(1350, 870)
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
        line(
            layout,
            QLabel("WERKBLATT   /   MAC"),
            self.query,
            button("Suchen", self.refresh),
            button("Ordner importieren", self.folder),
            button("PDFs importieren", self.load),
            button("Bibliothek exportieren", self.save),
            button("Updates …", self.check_updates),
        )
        self.stop = button("Import abbrechen", self.stop_import)
        self.statusBar().addPermanentWidget(self.stop)
        self.stop.hide()
        split = QSplitter()
        layout.addWidget(split)
        self.left = QWidget()
        split.addWidget(self.left)
        side = QVBoxLayout(self.left)
        self.setup_structure(side, line, button)
        self.docs = QComboBox()
        self.docs.setMinimumWidth(325)
        self.docs.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.docs.setMinimumContentsLength(22)
        self.docs.view().setTextElideMode(Qt.ElideMiddle)
        self.docs.currentIndexChanged.connect(self.refresh)
        side.addWidget(self.docs)
        self.kind = button("Quellentyp ändern", self.toggle)
        side.addWidget(self.kind)
        self.groups = [
            button("Unterlagen", lambda: self.select(0)),
            button("Normen", lambda: self.select(1)),
        ]
        line(side, *self.groups)
        self.list = QListWidget()
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.currentRowChanged.connect(self.show_page)
        side.addWidget(self.list, 2)
        side.addWidget(QLabel("Lokale KI  ·  Ollama"))
        self.model = QLineEdit("gemma3:4b")
        side.addWidget(self.model)
        line(
            side,
            button("Seite analysieren", lambda: self.ai(True)),
            button("Dokument analysieren", lambda: self.ai(False)),
        )
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        side.addWidget(self.notes, 1)
        right = QWidget()
        split.addWidget(right)
        main = QVBoxLayout(right)
        self.source = QLabel()
        self.source.setMinimumWidth(120)
        self.source.setTextFormat(Qt.PlainText)
        self.highlight = QCheckBox("Treffer")
        self.highlight.setChecked(True)
        self.highlight.clicked.connect(self.render)
        self.full = button("Vollansicht", self.expand)
        line(
            main,
            self.source,
            self.highlight,
            button("−", lambda: self.resize_page(0.8)),
            button("Breite", lambda: self.resize_page(0)),
            button("+", lambda: self.resize_page(1.25)),
            self.full,
        )
        self.view = QScrollArea()
        self.image = QLabel()
        self.view.setWidget(self.image)
        self.view.setAlignment(Qt.AlignHCenter)
        main.addWidget(self.view)
        split.setSizes([425, 870])
        self.setStyleSheet(
            "QWidget{font-size:14px} QPushButton{padding:7px;border:1px solid #75968c;border-radius:5px} QPushButton:hover{background:#296958;color:white} QLineEdit,QComboBox{padding:7px} QListWidget::item{padding:9px} QListWidget::item:selected{background:#185848;color:white}"
        )
        self.reload()

    def reload(self):
        self.fill_directories()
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

    def refresh(self):
        pref, self.words, rows = search(
            self.db, self.query.text(), self.docs.currentData()
        )
        rows = [r for r in rows if r["doc"] in self.visible_docs]
        self.buckets = [[r for r in rows if r["standard"] == n] for n in range(2)]
        self.kind.setEnabled(bool(self.docs.currentData()))
        self.select(int(pref if self.buckets[pref] else not pref))

    def select(self, n):
        self.rows = self.buckets[n]
        self.list.clear()
        for i, b in enumerate(self.groups):
            b.setText(["Unterlagen", "Normen"][i] + f"  ({len(self.buckets[i])})")
            b.setEnabled(bool(self.buckets[i]))
            b.setStyleSheet(
                "background:#185848;color:white" if i == n and self.rows else ""
            )
        self.list.addItems([f"S. {r['number']}   ·   {r['name']}" for r in self.rows])
        if self.rows:
            self.list.setCurrentRow(0)
        else:
            self.show_page(-1)

    def show_page(self, i):
        self.row = self.rows[i] if i >= 0 else None
        if not self.row:
            self.image.clear()
            self.notes.clear()
            self.source.setText(
                "Keine Treffer"
                if self.docs.count() > 1
                else "Zum Start PDFs importieren"
            )
            return
        r = self.row
        page = self.db.execute(
            "select notes,boxes from pages where rowid=?", (r["pid"],)
        ).fetchone()
        self.notes.setPlainText(
            ("KI-Entwurf · " + r["model"] + "\n" + page["notes"])
            if page["notes"]
            else "Noch keine KI-Analyse. Die Originalseite bleibt massgebend."
        )
        self.source.setText(f"Seite {r['number']} · {r['method']}")
        self.source.setToolTip(r["name"])
        self.boxes = json.loads(page["boxes"])
        self.render()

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
                5500 / max(p.rect.width, p.rect.height),
                max(400, self.view.viewport().width() - 20) * self.zoom / p.rect.width,
            )
            pix = p.get_pixmap(matrix=pdf.Matrix(z, z))
            img = QPixmap.fromImage(
                QImage(
                    pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
                ).copy()
            )
        painter = QPainter(img)
        first = None
        if self.highlight.isChecked() and self.words:
            for word, x, y, u, v in self.boxes:
                if any(t.startswith(w) for t in tokens(word) for w in self.words):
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
        self.full.setText("Zurück" if self.left.isHidden() else "Vollansicht")
        self.render()

    def toggle(self):
        with self.db:
            self.db.execute(
                "update documents set standard=1-standard where id=?",
                (self.docs.currentData(),),
            )
        self.reload()

    def start(self, fn):
        self.centralWidget().setEnabled(False)
        self.job = Job(fn)
        self.job.progress.connect(self.statusBar().showMessage)
        self.job.finished.connect(self.done)
        self.job.start()

    def done(self):
        self.centralWidget().setEnabled(True)
        self.stop.hide()
        if self.job.error:
            self.statusBar().showMessage(self.job.error.splitlines()[0])
        else:
            self.statusBar().showMessage(self.job.result or "Bereit")
        if self.job.error and not self.background:
            QMessageBox.warning(self, "Werkblatt", self.job.error)
        previous = self.row if self.background else None
        unchanged = (
            self.background
            and self.db.execute("pragma data_version").fetchone()[0] == self.before_sync
        )
        self.background = False
        if unchanged:
            return
        self.reload()
        if previous:
            bucket = previous["standard"]
            for i, r in enumerate(self.buckets[bucket]):
                if r["doc"] == previous["doc"] and r["number"] == previous["number"]:
                    self.select(bucket)
                    self.list.setCurrentRow(i)
                    break

    def closeEvent(self, e):
        if self.job and self.job.isRunning():
            e.ignore()
            self.statusBar().showMessage("Verarbeitung läuft. Bitte warten.")
            return
        self.db.close()
        e.accept()

    def load(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "PDFs auswählen", "", "PDF (*.pdf *.PDF)"
        )
        if not files:
            return

        self.configure_import(files)

    def folder(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Hauptordner mit allen Unterordnern auswählen"
        )
        if directory:
            self.configure_import(Path(directory))

    def configure_import(self, selection):
        choice = options(self, selection)
        if choice:
            self.begin_import(selection, **choice)

    def begin_import(self, selection, **choice):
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
                **choice,
            )
        )

    def stop_import(self):
        self.job.requestInterruption()
        self.stop.setEnabled(False)
        self.statusBar().showMessage("Import endet nach der laufenden Seite …")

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
            QMessageBox.warning(self, "Updates", self.job.error)
            return
        tag = self.job.result
        if tag == "":
            QMessageBox.information(
                self, "Updates", f"Werkblatt {VERSION} ist aktuell."
            )
            return
        if tag:
            if (
                QMessageBox.question(
                    self,
                    "Update verfügbar",
                    f"Werkblatt {tag} herunterladen und das geprüfte Installationsabbild öffnen? Die Installation erfolgt im Finder.",
                )
                == QMessageBox.Yes
            ):
                self.centralWidget().setEnabled(False)
                self.statusBar().showMessage("Update wird geladen und geprüft …")
                self.job = Job(lambda notify: download(tag))
                self.job.finished.connect(self.download_finished)
                self.job.start()
            return
        self.browser_update(
            "Kein Zugriff über die GitHub-CLI. Vergleiche die Version im Browser mit der installierten Version."
        )

    def download_finished(self):
        self.centralWidget().setEnabled(True)
        self.statusBar().clearMessage()
        if self.job.error:
            self.browser_update("Download nicht möglich. " + self.job.error)
            return
        path = self.job.result
        QMessageBox.information(
            self,
            "Update bereit",
            f"Gespeichert in {path}. Beende Werkblatt vor dem Ersetzen im Ordner Programme. Die Bibliothek bleibt erhalten.",
        )
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(self, "Bitte im Finder öffnen", str(path))

    def browser_update(self, message):
        if (
            QMessageBox.question(
                self,
                "Werkblatt " + VERSION,
                message
                + f"\n\nInstalliert · {VERSION}\n\nNeueste Version im Browser öffnen? Melde dich bei GitHub an, lade Werkblatt.dmg und beende Werkblatt vor dem Ersetzen der App. Die Bibliothek bleibt erhalten.",
            )
            == QMessageBox.Yes
        ):
            if not QDesktopServices.openUrl(QUrl(RELEASES)):
                QMessageBox.warning(
                    self, "Browser konnte nicht geöffnet werden", RELEASES
                )

    def ai(self, single):
        if not self.row:
            return
        r = self.row
        model = self.model.text().strip()
        self.start(
            lambda notify: (
                analyze(
                    self.root, r["doc"], model, r["number"] if single else None, notify
                )
                or "Analyse abgeschlossen"
            )
        )

    def save(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Alle PDFs und Index exportieren",
            "Bibliothek.werkblatt",
            "Werkblatt (*.werkblatt)",
        )
        if path:
            self.start(
                lambda notify: export(self.root, Path(path)) or "Bibliothek exportiert"
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    if "--self-test" in sys.argv:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "Test.pdf"
            with pdf.open() as d:
                d.new_page().insert_text((55, 95), "Werkvertrag", fontsize=36)
                d.save(example)
            ingest(root, example, force=True)
            # The frozen app must spawn real OCR workers, not extra GUI instances.
            with tempfile.TemporaryDirectory() as sample:
                sample_pdf = Path(sample) / "Scans.pdf"
                with pdf.open(example) as source, pdf.open() as dst:
                    scan = source[0].get_pixmap(matrix=pdf.Matrix(2, 2)).tobytes("png")
                    for _ in range(3):
                        page = dst.new_page()
                        page.insert_image(page.rect, stream=scan)
                    dst.save(sample_pdf)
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
    sys.exit(app.exec())
