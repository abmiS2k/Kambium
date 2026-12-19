import os
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from imports import synchronize
from parallel import worker_count
from structure import assign, change_folder, folders, under


def options(parent, selection):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Import einrichten")
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Ziel in Werkblatt · Unterordner werden übernommen"))
    targets = QComboBox()
    choices = [""] + folders(parent.db)
    for name in choices:
        targets.addItem(name or "Oberste Ebene", name)
    selected = parent.directory.currentData()
    if isinstance(selection, Path):
        suggested = "/".join(filter(None, [selected, selection.name]))
        if suggested not in choices:
            targets.addItem(suggested, suggested)
        selected = suggested
    targets.setCurrentIndex(max(0, targets.findData(selected)))
    layout.addWidget(targets)
    mode = QComboBox()
    mode.addItems(
        ["Lokale Kopie in Werkblatt", "Am Originalort belassen und verknüpfen"]
    )
    layout.addWidget(mode)
    layout.addWidget(QLabel("Prozesse für Text und OCR"))
    speed = QComboBox()
    speed.addItem(f"Automatisch · bis zu {worker_count()}", worker_count())
    speed.addItem(
        f"Maximal · bis zu {min(12, os.cpu_count() or 2)}", min(12, os.cpu_count() or 2)
    )
    speed.addItem("Reduziert · 2", 2)
    speed.addItem("Einzeln · 1", 1)
    layout.addWidget(speed)
    hint = QLabel(
        "Bei Verknüpfungen muss die Quelle für Vorschau, KI und Export erreichbar sein. Bereits angelegte Kopien bleiben erhalten."
    )
    hint.setWordWrap(True)
    layout.addWidget(hint)
    watch = QCheckBox("Regelmässig auf neue und geänderte PDFs prüfen")
    watch.setChecked(True)
    layout.addWidget(watch)
    if isinstance(selection, Path):
        saved = parent.db.execute(
            "select * from sources where path=?", (str(selection.resolve()),)
        ).fetchone()
        if saved:
            targets.setCurrentIndex(max(0, targets.findData(saved["folder"])))
            mode.setCurrentIndex(int(not saved["keep"]))
            watch.setChecked(bool(saved["enabled"]))
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("Importieren")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec():
        return dict(
            folder=targets.currentData(),
            keep=mode.currentIndex() == 0,
            watch=watch.isChecked(),
            workers=speed.currentData(),
        )


class Organizer:
    def setup_structure(self, side, line, button):
        self.directory = QComboBox()
        self.directory.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.directory.currentIndexChanged.connect(self.reload)
        side.addWidget(self.directory)
        line(
            side,
            button("+ Ordner", lambda: self.edit_folder(False)),
            button("Umbenennen", lambda: self.edit_folder(True)),
            button("PDF verschieben", self.move_pdf),
        )
        line(
            side,
            button("Quellen …", self.sources_dialog),
            button("Jetzt prüfen", lambda: self.sync(False)),
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.sync(True))
        self.background = False
        self.schedule()

    def schedule(self):
        self.timer.stop()
        minutes = self.db.execute("select minutes from settings").fetchone()[0]
        if minutes:
            self.timer.start(minutes * 60000)

    def sync(self, background):
        if (
            not self.centralWidget().isEnabled()
            or QApplication.activeModalWidget()
            or (self.job and self.job.isRunning())
        ):
            return
        if not self.db.execute("select 1 from sources where enabled=1").fetchone():
            if not background:
                self.statusBar().showMessage(
                    "Keine aktiven Quellen. Bitte die gewünschten Ordner einmal importieren."
                )
            return
        self.before_sync = self.db.execute("pragma data_version").fetchone()[0]
        self.background = background
        self.stop.show()
        self.stop.setEnabled(True)
        self.start(
            lambda notify: synchronize(
                self.root, notify, QThread.currentThread().isInterruptionRequested
            )
        )

    def sources_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Importquellen")
        dialog.resize(630, 380)
        layout = QVBoxLayout(dialog)
        layout.addWidget(
            QLabel("Markierte Quellen werden geprüft, solange Werkblatt geöffnet ist.")
        )
        items = QListWidget()
        layout.addWidget(items)
        for row in self.db.execute("select * from sources order by path"):
            item = QListWidgetItem(
                row["path"]
                + "\n→ "
                + (row["folder"] or "Oberste Ebene")
                + "   ·   "
                + ("Kopie" if row["keep"] else "Verknüpfung")
            )
            item.setData(Qt.UserRole, row["path"])
            item.setCheckState(Qt.Checked if row["enabled"] else Qt.Unchecked)
            items.addItem(item)
        layout.addWidget(QLabel("Prüfintervall für alle aktiven Quellen"))
        minutes = QSpinBox()
        minutes.setRange(0, 1440)
        minutes.setSuffix(" Minuten")
        minutes.setSpecialValueText("Nur manuell")
        minutes.setValue(self.db.execute("select minutes from settings").fetchone()[0])
        layout.addWidget(minutes)
        remove = QPushButton("Ausgewählte Quelle vergessen · Dokumente behalten")
        remove.clicked.connect(
            lambda: (
                items.takeItem(items.currentRow()) if items.currentRow() >= 0 else None
            )
        )
        layout.addWidget(remove)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            active = {
                items.item(i).data(Qt.UserRole): int(
                    items.item(i).checkState() == Qt.Checked
                )
                for i in range(items.count())
            }
            with self.db:
                self.db.execute("update settings set minutes=?", (minutes.value(),))
                for (path,) in self.db.execute("select path from sources").fetchall():
                    if path in active:
                        self.db.execute(
                            "update sources set enabled=? where path=?",
                            (active[path], path),
                        )
                    else:
                        self.db.execute("delete from sources where path=?", (path,))
                        self.db.execute("delete from mapping where source=?", (path,))
            self.schedule()

    def edit_folder(self, rename):
        old = self.directory.currentData() or ""
        if rename and not old:
            QMessageBox.information(
                self, "Ordner", "Bitte zuerst einen Ordner auswählen."
            )
            return
        name, ok = QInputDialog.getText(
            self,
            "Ordner",
            "Neuer Pfad in Werkblatt"
            if rename
            else "Neuer Unterordner · / für weitere Ebenen",
            text=old if rename else "",
        )
        if not ok or not name.strip():
            return
        new = name.strip() if rename else "/".join(filter(None, [old, name.strip()]))
        try:
            change_folder(self.db, old if rename else "", new)
        except ValueError as exc:
            QMessageBox.warning(self, "Ordner", str(exc))
            return
        self.reload()
        self.directory.setCurrentIndex(self.directory.findData(new))

    def move_pdf(self):
        key = self.docs.currentData() or (self.row["doc"] if self.row else None)
        if not key:
            return
        name = self.db.execute(
            "select name from documents where id=?", (key,)
        ).fetchone()[0]
        choices = folders(self.db)
        target, ok = QInputDialog.getItem(
            self,
            "PDF in Werkblatt verschieben",
            Path(name).name,
            ["/"] + choices,
            0,
            False,
        )
        if ok:
            assign(self.db, key, "" if target == "/" else target)
            self.reload()
            self.statusBar().showMessage("PDF verschoben · " + target)

    def fill_directories(self):
        previous = self.directory.currentData()
        self.directory.blockSignals(True)
        self.directory.clear()
        self.directory.addItem("Alle Ordner", "")
        for folder in folders(self.db):
            self.directory.addItem(folder, folder)
        self.directory.setCurrentIndex(max(0, self.directory.findData(previous)))
        self.directory.blockSignals(False)
        self.visible_docs = {
            key
            for key, name in self.db.execute("select doc,folder from placement")
            if under(name, self.directory.currentData())
        }
