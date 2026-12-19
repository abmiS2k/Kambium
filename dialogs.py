"""Shared Kambium dialogs. Keep paths and imported strings as plain text."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analysis_cloud import MODELS
from brand import draw
from interface import Picker, named


def label(text):
    box = QLabel()
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    box.setWordWrap(True)
    return box


def panel(parent, title, width=510):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(width)
    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    header = named(QWidget(), "top")
    row = QHBoxLayout(header)
    row.setContentsMargins(18, 14, 18, 14)
    mark = QLabel()
    tree = draw(size=96)
    tree.setDevicePixelRatio(3)
    mark.setPixmap(tree)
    row.addWidget(mark)
    row.addWidget(named(QLabel(title), "heading"), 1)
    outer.addWidget(header)
    layout = QVBoxLayout()
    layout.setContentsMargins(22, 18, 22, 20)
    layout.setSpacing(11)
    outer.addLayout(layout, 1)
    return dialog, layout


def actions(dialog, layout, text, destructive=False, cancel=True):
    buttons = QDialogButtonBox()
    if cancel:
        back = buttons.addButton("Abbrechen", QDialogButtonBox.RejectRole)
        back.setDefault(True)
    ok = buttons.addButton(text, QDialogButtonBox.AcceptRole)
    named(ok, "danger" if destructive else "primary")
    ok.setAutoDefault(False)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return ok


class Notice:
    Yes = 1

    @staticmethod
    def information(parent, title, message):
        dlg, layout = panel(parent, title)
        layout.addWidget(label(message))
        actions(dlg, layout, "Schliessen", cancel=False)
        return dlg.exec()

    warning = information

    @staticmethod
    def question(parent, title, message):
        dlg, layout = panel(parent, title)
        layout.addWidget(label(message))
        actions(dlg, layout, "Fortfahren")
        return dlg.exec()


def edit_value(parent, title, hint, text="", choices=None):
    dialog, layout = panel(parent, title)
    layout.addWidget(label(hint))
    if choices:
        box = Picker()
        box.addItems(choices)
    else:
        box = QLineEdit(text)
        box.selectAll()
    layout.addWidget(box)
    ok = actions(dialog, layout, "Speichern")
    ok.setDefault(True)
    accepted = dialog.exec()
    return (box.currentText() if choices else box.text()), accepted


def cloud_options(parent, r):
    dialog, layout = panel(parent, "Cloud-Analyse", 530)
    layout.addWidget(label(Path(r["name"]).name))
    provider = Picker()
    provider.addItems(list(MODELS))
    model = QLineEdit(MODELS[provider.currentText()])
    model.setPlaceholderText("Modell-ID")
    layout.addWidget(label("Anbieter und Modell"))
    layout.addWidget(provider)
    layout.addWidget(model)
    secret = QLineEdit()
    secret.setPlaceholderText("API-Schlüssel für diesen Auftrag")
    secret.setEchoMode(QLineEdit.Password)
    layout.addWidget(secret)
    extent = Picker()
    extent.addItems(
        [f"Aktuelle Seite · {r['number']}", f"Gesamte PDF · {r['total']} Seiten"]
    )
    layout.addWidget(extent)
    images = QCheckBox("Zusätzlich Seitenbilder mit sichtbaren Notizen senden")
    layout.addWidget(images)
    hint = label("")
    layout.addWidget(hint)
    consent = QCheckBox("Ich darf diese Inhalte übertragen und stimme zu.")
    layout.addWidget(consent)
    ok = actions(dialog, layout, "Senden und analysieren")

    def update():
        ok.setEnabled(
            bool(consent.isChecked() and secret.text().strip() and model.text().strip())
        )

    def reset():
        consent.setChecked(False)
        data = (
            "Text und Seitenbilder"
            if images.isChecked()
            else "Text einschliesslich bestätigter Ergänzungen"
        )
        n = r["total"] if extent.currentIndex() else 1
        hint.setText(
            f"{provider.currentText()} erhält {data}. Bis zu {n} kostenpflichtige Anfragen. Es gelten die Datenschutzbedingungen des Anbieters. Neue Ergebnisse ersetzen bisherige KI-Entwürfe pro Seite. Der Schlüssel wird nicht gespeichert."
        )
        update()

    def provider_changed(name):
        secret.clear()
        model.setText(MODELS[name])
        reset()

    provider.currentTextChanged.connect(provider_changed)
    extent.currentIndexChanged.connect(reset)
    images.toggled.connect(reset)
    model.textChanged.connect(reset)
    secret.textChanged.connect(update)
    consent.toggled.connect(update)
    reset()
    try:
        if dialog.exec() and ok.isEnabled():
            return (
                None if extent.currentIndex() else r["number"],
                provider.currentText(),
                model.text().strip(),
                secret.text().strip(),
                images.isChecked(),
            )
    finally:
        secret.clear()
        dialog.deleteLater()


def removal(parent, folder=None):
    from structure import under

    dlg, layout = panel(parent, "Ordner entfernen" if folder else "PDFs entfernen", 570)
    if folder:
        layout.addWidget(
            label(
                f"Ordner «{folder}» einschliesslich Unterordnern. Direkt zugeordnete Quellen werden pausiert."
            )
        )
    else:
        layout.addWidget(
            label("PDFs für die Entfernung aus der gesamten Bibliothek auswählen.")
        )
        search = QLineEdit()
        search.setPlaceholderText("Nach Datei oder Ordner filtern …")
        layout.addWidget(search)
    items = QListWidget()
    items.setMinimumHeight(205)
    layout.addWidget(items)
    selected = parent.row["doc"] if parent.row else None
    for key, name, target in parent.db.execute(
        "select id,name,folder from documents join placement on doc=id order by folder,name"
    ):
        if folder and not under(target, folder):
            continue
        entry = QListWidgetItem(" / ".join(filter(None, [target, Path(name).name])))
        entry.setData(Qt.UserRole, key)
        entry.setToolTip(name)
        items.addItem(entry)
        if not folder:
            entry.setCheckState(Qt.Unchecked)
            if selected == key:
                items.setCurrentItem(entry)
                items.scrollToItem(entry)
    layout.addWidget(
        label(
            "Suchindex, Prüfungen und KI-Entwürfe dieser PDFs werden entfernt. Originale und interne PDF-Kopien bleiben auf der Festplatte. Die automatische Prüfung überspringt die bisherigen Dateipfade bis zum manuellen Import."
        )
    )
    ok = actions(dlg, layout, "Entfernen", True)

    def keys():
        return [
            items.item(i).data(Qt.UserRole)
            for i in range(items.count())
            if folder or items.item(i).checkState() == Qt.Checked
        ]

    def refresh():
        count = len(keys())
        ok.setEnabled(bool(count or folder))
        ok.setText(
            f"Ordner mit {count} PDFs entfernen"
            if folder
            else f"{count} PDFs entfernen"
        )

    if not folder:

        def filter_rows(value):
            for i in range(items.count()):
                item = items.item(i)
                item.setHidden(
                    item.checkState() != Qt.Checked
                    and value.casefold() not in item.text().casefold()
                )

        search.textChanged.connect(filter_rows)
        items.itemChanged.connect(refresh)
    refresh()
    if dlg.exec():
        return keys()


def files(parent, mode):
    from PySide6.QtWidgets import QFileDialog

    title = {
        "open": "PDFs auswählen",
        "folder": "Hauptordner auswählen",
        "save": "Bibliothek exportieren",
    }[mode]
    dlg = QFileDialog(parent, title)
    dlg.setOption(QFileDialog.DontUseNativeDialog)
    dlg.setFileMode(
        {
            "open": QFileDialog.ExistingFiles,
            "folder": QFileDialog.Directory,
            "save": QFileDialog.AnyFile,
        }[mode]
    )
    if mode == "save":
        dlg.setAcceptMode(QFileDialog.AcceptSave)
        dlg.setNameFilter("Kambium (*.kambium)")
        dlg.setDefaultSuffix("kambium")
        dlg.selectFile("Bibliothek.kambium")
    elif mode == "folder":
        dlg.setOption(QFileDialog.ShowDirsOnly)
    else:
        dlg.setNameFilter("PDF (*.pdf *.PDF)")
    for role, name in [
        (QFileDialog.LookIn, "Ort"),
        (QFileDialog.FileName, "Name"),
        (QFileDialog.FileType, "Format"),
        (QFileDialog.Reject, "Abbrechen"),
        (QFileDialog.Accept, "Speichern" if mode == "save" else "Auswählen"),
    ]:
        dlg.setLabelText(role, name)
    dlg.resize(810, 535)
    # Preserve QFileDialog's grid and navigation, including the platform's volumes.
    grid = dlg.layout()
    top = named(QWidget(), "top")
    row = QHBoxLayout(top)
    mark = QLabel()
    tree = draw(size=90)
    tree.setDevicePixelRatio(3)
    mark.setPixmap(tree)
    row.addWidget(mark)
    row.addWidget(named(QLabel(title), "heading"), 1)
    grid.setMenuBar(top)
    result = dlg.selectedFiles() if dlg.exec() else []
    dlg.deleteLater()
    return result
