import os
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QListWidgetItem,
)

import categories
from dialogs import Notice, confirm_removal, edit_value
from imports import synchronize
from kambium_ui import (
    Field,
    Fields,
    Picker,
    Stepper,
    actions,
    btn,
    label,
    option,
    panel,
    records,
)
from library import connect
from manager import fmt
from parallel import worker_count
from structure import assign, change_folder, folders, remove_entries, under


def options(parent, selection):
    dialog, layout = panel(parent, "Import einrichten")

    targets = Picker()
    targets.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
    targets.setMinimumContentsLength(15)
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
    layout.addLayout(
        Fields(Field("Ziel in Kambium", targets, "Unterordner werden übernommen."))
    )
    category = Picker()
    category.addItem("Automatisch nach Dateiname", None)
    for key, title in categories.choices(parent.db).items():
        category.addItem(title, key)
    layout.addLayout(Fields(Field("Kategorie für neue Dateien", category)))
    mode = Picker()
    mode.addItems(["Lokale Kopie in Kambium", "Am Originalort belassen und verknüpfen"])
    layout.addLayout(
        Fields(
            Field(
                "Ablage",
                mode,
                "Bei Verknüpfungen muss die Quelle für Vorschau, KI und Export erreichbar sein. Bereits angelegte Kopien bleiben erhalten.",
            )
        )
    )
    from pdf_backend import IMAGE_SUFFIXES

    if not isinstance(selection, Path) and any(
        Path(p).suffix.lower() in IMAGE_SUFFIXES for p in selection
    ):
        layout.addWidget(label("Bilder werden als lokale PDF-Seiten gespeichert."))
        if all(Path(p).suffix.lower() in IMAGE_SUFFIXES for p in selection):
            mode.setDisabled(True)

    speed = Picker()
    speed.addItem(f"Automatisch · bis zu {worker_count()}", worker_count())
    speed.addItem(
        f"Maximal · bis zu {min(12, os.cpu_count() or 2)}", min(12, os.cpu_count() or 2)
    )
    speed.addItem("Reduziert · 2", 2)
    speed.addItem("Einzeln · 1", 1)
    layout.addLayout(Fields(Field("Prozesse für Text und OCR", speed)))
    watch = option("Regelmässig auf neue und geänderte Dateien prüfen")
    watch.setChecked(True)
    layout.addWidget(watch)
    if isinstance(selection, Path):
        saved = parent.db.execute(
            "select * from sources where path=?", (str(selection.resolve()),)
        ).fetchone()
        if saved:
            assigned = parent.db.execute(
                "select category from source_category where path=?",
                (str(selection.resolve()),),
            ).fetchone()
            if assigned:
                category.setCurrentIndex(max(0, category.findData(assigned[0])))
            targets.setCurrentIndex(max(0, targets.findData(saved["folder"])))
            mode.setCurrentIndex(int(not saved["keep"]))
            watch.setChecked(bool(saved["enabled"]))

    layout.addWidget(
        label(
            "Beschriftungen in Bildern und Grafiken werden automatisch lokal per OCR erfasst."
        )
    )
    visual = option("Abbildungen zusätzlich mit lokalem Bildmodell beschreiben")
    layout.addWidget(visual)
    if parent.local_provider == "Apple Intelligence":
        visual.setEnabled(False)
        layout.addWidget(
            label(
                "Für Bildbeschreibungen unter Einstellungen ein lokales Bildmodell wählen. Apple Intelligence unterstützt hier nur Text."
            )
        )
    detail = label(
        f"{parent.local_provider} · {parent.local_model} · Verarbeitet Seitenbilder für diesen Import. Nur vertrauenswürdige lokale Server ohne Weiterleitung verwenden."
    )
    detail.hide()
    visual.toggled.connect(detail.setVisible)
    layout.addWidget(detail)
    actions(dialog, layout, "Importieren")
    if dialog.exec():
        return dict(
            category=category.currentData(),
            folder=targets.currentData(),
            keep=mode.currentIndex() == 0,
            watch=watch.isChecked(),
            workers=speed.currentData(),
            vision=(parent.local_provider, parent.local_model)
            if visual.isChecked()
            else None,
        )


class Organizer:
    def setup_structure(self):
        self.directory = Picker()
        self.directory.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.directory.currentIndexChanged.connect(self.reload)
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
            or self.forms
            or self.choice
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
        dialog, layout = panel(self, "Importquellen")
        dialog.resize(670, 500)
        layout.addWidget(
            label("Markierte Quellen werden geprüft, solange Kambium geöffnet ist.")
        )
        items = records()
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
        interval = Stepper("Prüfintervall")
        minutes = interval.input
        minutes.setRange(0, 1440)
        minutes.setSuffix(" Minuten")
        minutes.setSpecialValueText("Nur manuell")
        minutes.setValue(self.db.execute("select minutes from settings").fetchone()[0])
        layout.addLayout(
            Fields(Field("Prüfintervall für alle aktiven Quellen", interval))
        )
        remove = btn(
            "Ausgewählte Quelle vergessen · Dokumente behalten", style="action"
        )
        remove.clicked.connect(
            lambda: (
                items.takeItem(items.currentRow()) if items.currentRow() >= 0 else None
            )
        )
        layout.addWidget(remove)
        actions(dialog, layout, "Speichern")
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

    def discard(self, whole=False, choice=None):
        folder = self.directory.currentData() if whole else None
        if whole and not folder:
            Notice.information(
                self, "Ordner entfernen", "Wähle zuerst einen Bibliotheksordner aus."
            )
            return
        target = None
        if whole:
            rows = [
                (key, total)
                for key, total, path in self.db.execute(
                    "select id,total,folder from documents join placement on doc=id"
                )
                if under(path, folder)
            ]
            keys = {r[0] for r in rows}
            if not confirm_removal(
                self,
                f"{fmt(len(keys))} PDFs · {fmt(sum(r[1] for r in rows))} Seiten",
                folder,
            ):
                return
        else:
            if choice is None:
                self.navigate(1)
                return
            if not choice:
                return
            keys, target = choice

        root = self.root

        def apply_changes(notify):
            notify("Bibliothek wird aktualisiert …")
            with closing(connect(root)) as db:
                if target is not None:
                    with db:
                        db.executemany(
                            "insert or replace into placement values(?,?,1)",
                            ((key, target) for key in keys),
                        )
                    return f"Verschoben · {fmt(len(keys))} PDFs"
                count = remove_entries(db, keys, folder)
                return f"Aus der Bibliothek entfernt · {fmt(count)} PDFs"

        self.bar.setRange(0, 0)
        self.bar.show()
        self.start(apply_changes)

    def edit_folder(self, rename):
        old = self.directory.currentData() or ""
        if rename and not old:
            Notice.information(self, "Ordner", "Bitte zuerst einen Ordner auswählen.")
            return
        name, ok = edit_value(
            self,
            "Ordner",
            "Neuer Pfad in Kambium"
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
            Notice.warning(self, "Ordner", str(exc))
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
        target, ok = edit_value(
            self,
            "PDF in Kambium verschieben",
            Path(name).name,
            choices=["/"] + choices,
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
