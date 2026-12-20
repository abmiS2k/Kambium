"""Shared Kambium dialogs. Keep paths and imported strings as plain text."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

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


def confirm_removal(parent, detail, folder=None):
    dlg, layout = panel(parent, "Ordner entfernen" if folder else "PDFs entfernen", 570)
    if folder:
        layout.addWidget(
            label(
                f"Ordner «{folder}» einschliesslich Unterordnern. Direkt zugeordnete Quellen werden pausiert."
            )
        )
    layout.addWidget(label(detail))
    layout.addWidget(
        label(
            "Aus der gesamten Bibliothek entfernen? Das löscht Suchindex, Prüfungen, manuelle Ergänzungen und KI-Entwürfe unwiderruflich. Bei identischen PDFs betrifft das alle verknüpften Quellen."
        )
    )
    layout.addWidget(
        label(
            "Originale und interne PDF-Kopien bleiben auf der Festplatte. Die automatische Prüfung überspringt die bisherigen Dateipfade bis zum manuellen Import."
        )
    )
    actions(dlg, layout, "Entfernen", True)
    result = dlg.exec()
    dlg.deleteLater()
    return result


def files(parent, mode):
    from PySide6.QtWidgets import QFileDialog

    # Let Qt use the system open panel (NSOpenPanel on macOS).
    if mode == "folder":
        folder = QFileDialog.getExistingDirectory(
            parent, "Hauptordner auswählen", "", QFileDialog.ShowDirsOnly
        )
        return [folder] if folder else []
    if mode == "open":
        paths, _ = QFileDialog.getOpenFileNames(
            parent, "PDFs auswählen", "", "PDF (*.pdf *.PDF)"
        )
        return paths
    if mode != "save":
        raise ValueError("Unbekannter Dateidialog")

    dlg = QFileDialog(parent, "Bibliothek exportieren")
    dlg.setAcceptMode(QFileDialog.AcceptSave)
    dlg.setNameFilter("Kambium (*.kambium)")
    dlg.setDefaultSuffix("kambium")
    dlg.selectFile("Bibliothek.kambium")
    result = dlg.selectedFiles() if dlg.exec() else []
    dlg.deleteLater()
    return result


def local_models(parent):
    from models import APPLE, LLAMA, LM, OLLAMA, local_name

    dlg, layout = panel(parent, "Lokale Modelle", 545)
    layout.addWidget(
        label(
            "Die Suche prüft Apple Intelligence und lokale Server auf diesem Mac. Es werden keine Dokumente gesendet oder Modelle heruntergeladen."
        )
    )
    provider = Picker()
    provider.addItems([APPLE, LM, LLAMA, OLLAMA])
    model = Picker()
    model.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
    model.setMinimumContentsLength(18)
    status = label("")
    details = label("")
    for widget in (provider, model, status, details):
        layout.addWidget(widget)
    layout.addWidget(
        label(
            "Verwende nur vertrauenswürdige lokale Server ohne externe Weiterleitung. Die Bildanalyse übergibt auch Seitenbilder an das gewählte Bildmodell."
        )
    )
    select = actions(dlg, layout, "Modell verwenden")

    def state():
        name = model.currentText()
        host = provider.currentText()
        known = parent.available_models.get(host, {})
        select.setEnabled(local_name(name) and (name in known or host == OLLAMA))
        if name in known:
            mode = {
                True: "Text und Bild · für Handschrift geeignet",
                False: "Textanalyse",
                None: "Bildfähigkeit wird beim Start geprüft",
            }[known[name]]
            status.setText(mode)
        else:
            status.setText(
                "Kein Modell erkannt. "
                + (
                    "Name manuell eingeben oder Ollama starten."
                    if host == OLLAMA
                    else ""
                )
            )

    def change(host):
        model.clear()
        model.setEditable(host == OLLAMA)
        model.addItems(sorted(parent.available_models.get(host, {})))
        if host == parent.local_provider and (
            host == OLLAMA or model.findText(parent.local_model) >= 0
        ):
            model.setCurrentText(parent.local_model)
        details.setText(
            {
                APPLE: "Ab macOS 26 mit aktivierter Apple Intelligence und verfügbarem Systemmodell.",
                LM: "In LM Studio unter Developer den lokalen Server auf Port 1234 starten. Bereits installierte Modelle können bei Auswahl geladen werden.",
                LLAMA: "llama-server mit einem lokalen Modell auf Port 8080 starten.",
                OLLAMA: "Ollama auf Port 11434 starten. Installierte Modelle erscheinen in der Liste.",
            }[host]
        )
        state()

    model.currentTextChanged.connect(state)
    provider.currentTextChanged.connect(change)
    initial = (
        parent.local_provider
        if parent.available_models.get(parent.local_provider)
        else next((p for p, m in parent.available_models.items() if m), APPLE)
    )
    provider.setCurrentText(initial)
    change(initial)
    if dlg.exec() and select.isEnabled():
        return provider.currentText(), model.currentText().strip()


def codex_setup(parent):
    from PySide6.QtWidgets import QFileDialog, QPushButton

    from account import find_cli

    dlg, layout = panel(parent, "Codex einrichten", 540)
    layout.addWidget(
        label(
            "Wenn Codex in ChatGPT integriert ist, wähle im Finder ChatGPT.app. Kambium sucht darin nach der Codex CLI. Verwende nur eine vertrauenswürdige Originalinstallation."
        )
    )
    location = label("")
    location.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(location)
    choose = QPushButton("Im Finder auswählen …")
    reset = QPushButton("Automatisch suchen")
    layout.addWidget(choose)
    layout.addWidget(reset)
    layout.addWidget(
        label(
            "Kambium benötigt die Codex CLI. Falls die App sie nicht enthält, kannst du sie mit Homebrew im Terminal installieren."
        )
    )
    command = label("brew install --cask codex")
    command.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(command)
    use = actions(dlg, layout, "Übernehmen")
    selected = parent.settings.value("cloud/codex", "")

    def show(path):
        nonlocal selected
        selected = path
        cli = find_cli(path)
        use.setEnabled(cli is not None)
        location.setText(
            f"Gefunden · {cli}"
            if cli
            else (
                "Keine ausführbare Codex CLI in dieser Auswahl."
                if path
                else "Codex CLI nicht gefunden. Prüfe auch den Ordner Programme in deinem Benutzerordner."
            )
        )

    def pick():
        path, _ = QFileDialog.getOpenFileName(
            dlg, "ChatGPT.app, Codex.app oder codex auswählen", "/Applications"
        )
        if path:
            show(path)

    choose.clicked.connect(pick)
    reset.clicked.connect(lambda: show(""))
    show(selected)
    if dlg.exec() and use.isEnabled():
        parent.settings.setValue("cloud/codex", selected)
        return True
    return False
