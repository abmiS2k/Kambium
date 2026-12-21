"""In-window settings and confirmations. Keep paths and imported strings as plain text."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLineEdit,
)

from kambium_ui import Picker, actions, btn, label, named, panel
from kambium_ui.files import files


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


def local_models(parent):
    from concurrent.futures import ThreadPoolExecutor

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QSpinBox, QVBoxLayout, QWidget

    from models import (
        APPLE,
        HERMES,
        LLAMA,
        LM,
        OLLAMA,
        PROVIDERS,
        hermes_models,
        local_name,
        use_hermes,
    )

    dlg, layout = panel(parent, "Lokale Modelle", 545)
    layout.addWidget(
        label(
            "Wähle ein Modell auf diesem Mac. Die Erkennung lädt keine Modelle herunter und sendet keine Dokumente."
        )
    )
    provider = Picker()
    provider.addItems(PROVIDERS)
    model = Picker()
    model.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
    model.setMinimumContentsLength(18)
    status = label("")
    details = label("")
    layout.addWidget(named(label("Anbieter"), "subtitle"))
    layout.addWidget(provider)
    gateway = QWidget()
    options = QVBoxLayout(gateway)
    options.setContentsMargins(0, 0, 0, 0)
    options.addWidget(
        label("Hermes Agent · 127.0.0.1 · Schlüssel nur für diese Sitzung")
    )
    line = QHBoxLayout()
    port = QSpinBox()
    port.setRange(1, 65535)
    port.setValue(int(parent.settings.value("hermes/port", 8642)))
    port.setAccessibleName("Hermes Port")
    key = QLineEdit()
    key.setPlaceholderText("API_SERVER_KEY")
    key.setEchoMode(QLineEdit.Password)
    key.setAccessibleName("Hermes API_SERVER_KEY")
    check = btn("Verbinden", lambda: connect_hermes(), style="action")
    line.addWidget(port)
    line.addWidget(key, 1)
    line.addWidget(check)
    options.addLayout(line)
    layout.addWidget(gateway)
    trust = QCheckBox("Lokales Modell ohne Cloud-Weiterleitung und Werkzeuge")
    vision = QCheckBox("Bildmodell · auch Seitenbilder übergeben")
    names = []
    active = None
    timer = QTimer(dlg)
    timer.setInterval(80)
    pool = ThreadPoolExecutor(max_workers=1)
    layout.addWidget(named(label("Modell"), "subtitle"))
    layout.addWidget(model)
    layout.addWidget(trust)
    layout.addWidget(vision)
    layout.addWidget(named(status, "muted"))
    layout.addWidget(named(details, "muted"))
    layout.addWidget(
        label(
            "Verwende nur vertrauenswürdige lokale Server ohne externe Weiterleitung. Die Bildanalyse übergibt auch Seitenbilder an das gewählte Bildmodell."
        )
    )
    select = actions(dlg, layout, "Modell verwenden")

    def invalidate():
        names.clear()
        trust.setChecked(False)
        vision.setChecked(False)
        if provider.currentText() == HERMES:
            model.clear()
            state()

    def connect_hermes():
        nonlocal active
        invalidate()
        gateway.setEnabled(False)
        provider.setEnabled(False)
        status.setText("Hermes wird geprüft …")
        active = pool.submit(hermes_models, port.value(), key.text().strip())
        timer.start()

    def ready():
        nonlocal active
        if not active.done():
            return
        timer.stop()
        gateway.setEnabled(True)
        provider.setEnabled(True)
        try:
            names.extend(active.result())
        except ValueError as exc:
            status.setText(str(exc))
        else:
            model.addItems(names)
            if parent.local_provider == HERMES and parent.local_model in names:
                model.setCurrentText(parent.local_model)
            state()
        finally:
            active = None

    def state():
        name = model.currentText()
        host = provider.currentText()
        if host == HERMES:
            select.setEnabled(name in names and trust.isChecked())
            status.setText(
                "Verbunden · Hermes kann Sitzungen speichern."
                if name in names
                else "Gib den lokalen Schlüssel ein und klicke auf «Verbinden»."
            )
            return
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
        for widget in (gateway, trust, vision):
            widget.setVisible(host == HERMES)
        invalidate()
        model.clear()
        model.setEditable(host == OLLAMA)
        model.addItems(sorted(parent.available_models.get(host, {})))
        if host == parent.local_provider and (
            host == OLLAMA or model.findText(parent.local_model) >= 0
        ):
            model.setCurrentText(parent.local_model)
        details.setText(
            {
                HERMES: "Nur den Schlüssel des eigenen Hermes-Gateways eingeben. Kambium kann das Ziel hinter dem Gateway nicht selbst prüfen.",
                APPLE: "Ab macOS 26 mit aktivierter Apple Intelligence und verfügbarem Systemmodell.",
                LM: "In LM Studio unter Developer den lokalen Server auf Port 1234 starten. Bereits installierte Modelle können bei Auswahl geladen werden.",
                LLAMA: "llama-server mit einem lokalen Modell auf Port 8080 starten.",
                OLLAMA: "Ollama auf Port 11434 starten. Installierte Modelle erscheinen in der Liste.",
            }[host]
        )
        state()

    timer.timeout.connect(ready)
    key.textChanged.connect(invalidate)
    port.valueChanged.connect(invalidate)
    trust.toggled.connect(state)

    def model_changed():
        trust.setChecked(False)
        vision.setChecked(False)
        state()

    model.currentTextChanged.connect(model_changed)
    provider.currentTextChanged.connect(change)
    initial = (
        parent.local_provider
        if parent.local_provider == HERMES
        or parent.available_models.get(parent.local_provider)
        else next((p for p, m in parent.available_models.items() if m), APPLE)
    )
    provider.setCurrentText(initial)
    change(initial)
    accepted = dlg.exec()
    timer.stop()
    pool.shutdown(wait=False, cancel_futures=True)
    if accepted and select.isEnabled():
        if provider.currentText() == HERMES:
            use_hermes(
                port.value(),
                key.text().strip(),
                model.currentText(),
                vision.isChecked(),
            )
            parent.settings.setValue("hermes/port", port.value())
        return provider.currentText(), model.currentText().strip()


def codex_setup(parent):
    from PySide6.QtWidgets import QPushButton

    from account import find_cli

    dlg, layout = panel(parent, "Codex einrichten", 540)
    layout.addWidget(
        label(
            "Wenn Codex in ChatGPT integriert ist, wähle ChatGPT.app unter Programme. Kambium sucht darin nach der Codex CLI. Verwende nur eine vertrauenswürdige Originalinstallation."
        )
    )
    location = label("")
    location.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(location)
    choose = QPushButton("Installation auswählen …")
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
        paths = files(dlg, "codex")
        if paths:
            show(paths[0])

    choose.clicked.connect(pick)
    reset.clicked.connect(lambda: show(""))
    show(selected)
    if dlg.exec() and use.isEnabled():
        parent.settings.setValue("cloud/codex", selected)
        return True
    return False
