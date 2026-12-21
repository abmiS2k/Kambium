"""In-window settings and confirmations. Keep paths and imported strings as plain text."""

from PySide6.QtCore import Qt

from kambium_ui import (
    Field,
    Fields,
    Picker,
    Steps,
    actions,
    btn,
    label,
    named,
    option,
    panel,
    port_input,
    secret_input,
    text_input,
)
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
    if choices:
        box = Picker()
        box.addItems(choices)
    else:
        box = text_input(text)
        box.selectAll()
    layout.addLayout(Fields(Field(hint, box)))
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
    from PySide6.QtWidgets import QHBoxLayout

    import hermes_keychain as vault
    from models import (
        APPLE,
        HERMES,
        LLAMA,
        LM,
        OLLAMA,
        PROVIDERS,
        ActiveTools,
        hermes_models,
        local_name,
        use_hermes,
    )

    dlg, layout = panel(parent, "Lokale Modelle", 545)
    steps = Steps(["Verbinden", "Modell wählen"])
    layout.addLayout(steps)
    intro = named(
        label(
            "Die Modellsuche sendet keine Dokumente und lädt keine Modelle herunter."
        ),
        "muted",
    )
    layout.addWidget(intro)
    provider = Picker()
    provider.addItems(PROVIDERS)
    port = port_input(int(parent.settings.value("hermes/port", 8642)))
    port_field = Field("Port", port)
    layout.addLayout(Fields(Field("Anbieter", provider), port_field))
    key = secret_input("API_SERVER_KEY")
    credentials = Field(
        "Lokaler Schlüssel",
        key,
        "Kambium verbindet sich mit 127.0.0.1 auf diesem Mac.",
    )
    layout.addLayout(Fields(credentials))
    connected = named(label(""), "flowTitle")
    edit = btn("Ändern", lambda: edit_connection(), style="action")
    summary = QHBoxLayout()
    summary.addWidget(connected, 1)
    summary.addWidget(edit)
    layout.addLayout(summary)
    model = Picker()
    model.setAccessibleName("Modell")
    model.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
    model.setMinimumContentsLength(18)
    model_field = Field("Modell", model)
    layout.addLayout(Fields(model_field))
    trust = option("Das Modell arbeitet lokal ohne Weiterleitung oder Werkzeuge.")
    vision = option("Seitenbilder an das Bildmodell senden")
    remember = option("Schlüssel im macOS-Schlüsselbund speichern")
    forget = btn(
        "Gespeicherten Schlüssel entfernen", lambda: forget_key(), style="action"
    )
    layout.addWidget(forget)
    token = None

    def marker():
        return f"hermes/keychain/{port.value()}"

    def saved():
        return vault.available() and parent.settings.value(marker(), "") == "yes"

    def forget_key():
        try:
            vault.delete(port.value())
        except ValueError as exc:
            error.setText(str(exc))
            error.show()
            return
        parent.settings.remove(marker())
        key.clear()
        remember.setChecked(False)
        invalidate()

    names = []
    active = None
    timer = QTimer(dlg)
    timer.setInterval(80)
    pool = ThreadPoolExecutor(max_workers=1)
    status = named(label(""), "muted")
    details = named(label(""), "muted")
    error = named(label(""), "formError")
    for widget in (trust, vision, remember, status, details, error):
        layout.addWidget(widget)
    repair_button = btn(
        "Mobile-Plugin für die API deaktivieren …",
        lambda: fix_profile(),
        style="action",
    )
    layout.addWidget(repair_button)
    groups = ()

    def fix_profile():
        from hermes_profile import repair

        if groups != ("mobile_device",) or not Notice.question(
            parent,
            "Hermes-Profil anpassen?",
            "Nur für das Standardprofil in ~/.hermes/config.yaml. Kambium sichert die Datei und markiert folgende Gruppen für die API als bereits bekannt, damit Hermes sie bei leerer Werkzeugliste nicht automatisch aktiviert. Andere Plattformen bleiben unverändert.\n\n"
            + ", ".join(groups)
            + "\n\nVerwendest du ein anderes Profil, wähle Abbrechen.",
        ):
            return
        try:
            backup = repair()
        except (OSError, UnicodeError):
            error.setText(
                "Zugriff auf ~/.hermes/config.yaml fehlgeschlagen. Dateirechte und Profil prüfen."
            )
        except ValueError as exc:
            error.setText(str(exc))
        else:
            repair_button.hide()
            error.hide()
            status.setText(
                f"Profil angepasst. Sicherung in ~/.hermes/{backup}. Hermes-Gateway neu starten und erneut verbinden."
            )
            status.show()

    select = actions(dlg, layout, "Modell verwenden", submit=lambda: submit())

    def submit():
        if active is not None or not select.isEnabled():
            return
        if provider.currentText() == HERMES and not names:
            connect_hermes()
        else:
            if (
                provider.currentText() == HERMES
                and remember.isChecked()
                and key.text().strip()
            ):
                try:
                    vault.save(port.value(), token)
                except ValueError as exc:
                    error.setText(
                        str(exc)
                        + " Zum Fortfahren ohne Speichern das Häkchen entfernen."
                    )
                    error.show()
                    return
                parent.settings.setValue(marker(), "yes")
            dlg.accept()

    def edit_connection():
        invalidate()
        key.setFocus()
        key.selectAll()

    def stage():
        hermes = provider.currentText() == HERMES
        first = hermes and not names
        steps.show_step((0 if first else 1) if hermes else None)
        intro.setVisible(not hermes)
        port_field.setVisible(first)
        credentials.setVisible(first)
        stored = first and saved()
        forget.setVisible(stored)
        key.setPlaceholderText(
            "Aus Schlüsselbund · zum Ersetzen neu eingeben"
            if stored
            else "API_SERVER_KEY"
        )
        remember.setVisible(
            hermes and not first and vault.available() and bool(key.text().strip())
        )
        remember.setText(
            "Gespeicherten Schlüssel ersetzen"
            if hermes and saved()
            else "Schlüssel im macOS-Schlüsselbund speichern"
        )
        for widget in (connected, edit, trust, vision):
            widget.setVisible(hermes and not first)
        model_field.setVisible(not first)
        details.setVisible(not first)
        error.hide()
        repair_button.hide()
        connected.setText(f"Verbunden  ·  127.0.0.1:{port.value()}")
        select.setText("Verbinden" if first else "Modell verwenden")

    def invalidate():
        nonlocal token
        token = None
        remember.setChecked(False)
        names.clear()
        trust.setChecked(False)
        vision.setChecked(False)
        if provider.currentText() == HERMES:
            model.clear()
            state()

    def connect_hermes():
        nonlocal active, token
        invalidate()
        try:
            token = key.text().strip() or vault.read(port.value())
        except ValueError as exc:
            error.setText(str(exc))
            error.show()
            key.setFocus()
            return
        forget.setEnabled(False)
        select.setEnabled(False)
        select.setText("Verbindung wird geprüft …")
        port.setEnabled(False)
        key.setEnabled(False)
        provider.setEnabled(False)
        status.hide()
        active = pool.submit(hermes_models, port.value(), token)
        timer.start()

    def ready():
        nonlocal active, groups
        if not active.done():
            return
        timer.stop()
        forget.setEnabled(True)
        port.setEnabled(True)
        key.setEnabled(True)
        provider.setEnabled(True)
        future = active
        active = None
        try:
            names.extend(future.result())
        except ValueError as exc:
            state()
            groups = exc.groups if isinstance(exc, ActiveTools) else ()
            repair_button.setVisible(groups == ("mobile_device",))
            error.setText(str(exc))
            error.show()
            key.setFocus()
        else:
            model.addItems(names)
            if parent.local_provider == HERMES and parent.local_model in names:
                model.setCurrentText(parent.local_model)
            state()

    def state():
        name = model.currentText()
        host = provider.currentText()
        stage()
        status.setVisible(host != HERMES)
        if host == HERMES:
            select.setEnabled(
                (name in names and trust.isChecked())
                if names
                else (bool(key.text().strip()) or saved())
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
        if host != HERMES:
            key.clear()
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
                HERMES: "Hermes kann Sitzungen speichern. Prüfe in Hermes, ob das gewählte Modell lokal läuft.",
                APPLE: "Ab macOS 26 mit aktivierter Apple Intelligence und verfügbarem Systemmodell.",
                LM: "In LM Studio unter Developer den lokalen Server auf Port 1234 starten. Bereits installierte Modelle können bei Auswahl geladen werden.",
                LLAMA: "llama-server mit einem lokalen Modell auf Port 8080 starten.",
                OLLAMA: "Ollama auf Port 11434 starten. Installierte Modelle erscheinen in der Liste.",
            }[host]
        )
        state()

    key.returnPressed.connect(submit)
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
    if (
        accepted
        and select.isEnabled()
        and (
            provider.currentText() != HERMES
            or (model.currentText() in names and trust.isChecked())
        )
    ):
        if provider.currentText() == HERMES:
            use_hermes(
                port.value(),
                token,
                model.currentText(),
                vision.isChecked(),
            )
            parent.settings.setValue("hermes/port", port.value())
        return provider.currentText(), model.currentText().strip()


def codex_setup(parent):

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
    choose = btn("Installation auswählen …", style="action")
    reset = btn("Automatisch suchen", style="action")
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
