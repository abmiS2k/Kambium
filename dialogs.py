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
    QVBoxLayout,
    QWidget,
)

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


def cloud_options(parent, r, account):
    from PySide6.QtWidgets import QPushButton

    name, models = account
    dlg, layout = panel(parent, "Cloud-Analyse", 545)
    layout.addWidget(label(f"ChatGPT · {name}"))
    logout = QPushButton("Konto trennen")
    logout.clicked.connect(lambda: dlg.done(2))
    layout.addWidget(logout)
    model = Picker()
    for code, (display, _) in models.items():
        model.addItem(display, code)
    layout.addWidget(label("Modell"))
    layout.addWidget(model)
    extent = Picker()
    if r is not None:
        extent.addItem(f"Aktuelle Seite · {r['number']}", r["number"])
        extent.addItem(f"Gesamte PDF · {r['total']} Seiten", None)
    else:
        total, pending = parent.db.execute(
            "select count(*),count(*) filter(where coalesce(notes,'')='') from pages"
        ).fetchone()
        extent.addItem(f"Gesamte Bibliothek · {total} Seiten inkl. Normen", None)
    layout.addWidget(extent)
    missing = QCheckBox("Nur Seiten ohne gespeicherte Analyse")
    missing.setChecked(r is None)
    layout.addWidget(missing)
    images = QCheckBox("Seitenbilder mit sichtbaren Notizen mitsenden")
    layout.addWidget(images)
    hint = label("")
    layout.addWidget(hint)
    consent = QCheckBox("Ich darf diese Inhalte übertragen und stimme zu.")
    layout.addWidget(consent)
    ok = actions(dlg, layout, "Senden und analysieren")

    def update():
        ok.setEnabled(consent.isChecked())

    def reset():
        consent.setChecked(False)
        update()
        missing.setVisible(extent.currentData() is None)
        vision = models[model.currentData()][1]
        images.setEnabled(vision)
        if not vision:
            images.setChecked(False)
        content = (
            "Text mit Ergänzungen und Seitenbilder"
            if images.isChecked()
            else "Text einschliesslich bestätigter Ergänzungen"
        )
        n = (r["total"] if extent.currentIndex() else 1) if r is not None else total
        if r is None and missing.isChecked():
            n = pending
        replace = (
            "Bestehende Entwürfe bleiben erhalten."
            if missing.isChecked() and extent.currentData() is None
            else "Neue Ergebnisse ersetzen bisherige Entwürfe."
        )
        hint.setText(
            f"OpenAI erhält {content}. Bis zu {n} Seiten. Es gelten die Datenschutzbedingungen und Nutzungslimits deines Codex-Tarifs. {replace}"
        )

    model.currentIndexChanged.connect(reset)
    extent.currentIndexChanged.connect(reset)
    images.toggled.connect(reset)
    missing.toggled.connect(reset)
    consent.toggled.connect(update)
    reset()
    choice = dlg.exec()
    if choice == 2:
        return "logout"
    if choice == 1 and ok.isEnabled():
        return (
            extent.currentData(),
            name,
            model.currentData(),
            images.isChecked(),
            missing.isChecked() and extent.currentData() is None,
        )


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

    # Only the export dialog uses Kambium's custom layout.
    title = "Bibliothek exportieren"
    dlg = QFileDialog(parent, title)
    dlg.setOption(QFileDialog.DontUseNativeDialog)
    dlg.setFileMode(QFileDialog.AnyFile)
    dlg.setAcceptMode(QFileDialog.AcceptSave)
    dlg.setNameFilter("Kambium (*.kambium)")
    dlg.setDefaultSuffix("kambium")
    dlg.selectFile("Bibliothek.kambium")
    for role, name in [
        (QFileDialog.LookIn, "Ort"),
        (QFileDialog.FileName, "Name"),
        (QFileDialog.FileType, "Format"),
        (QFileDialog.Reject, "Abbrechen"),
        (QFileDialog.Accept, "Speichern"),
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


def glossary(parent):
    from PySide6.QtWidgets import QHeaderView, QTreeWidget, QTreeWidgetItem

    from retrieval import directory

    dlg, layout = panel(parent, "Fachbegriffe und Synonyme", 740)
    dlg.resize(870, 600)
    query = QLineEdit()
    query.setPlaceholderText("Begriff oder Abkürzung filtern …")
    query.setClearButtonEnabled(True)
    layout.addWidget(query)
    table = QTreeWidget()
    table.setRootIsDecorated(False)
    table.setHeaderLabels(
        ["Fachbegriff", "Weitere Bezeichnungen", "Seiten", "Herkunft"]
    )
    table.setUniformRowHeights(True)
    table.setColumnWidth(0, 210)
    table.setColumnWidth(2, 75)
    table.header().setStretchLastSection(False)
    table.header().setSectionResizeMode(1, QHeaderView.Stretch)
    table.header().setSectionResizeMode(3, QHeaderView.ResizeToContents)
    layout.addWidget(table, 1)
    layout.addWidget(
        label(
            "Seiten in der gesamten Bibliothek inklusive gespeicherter Analysen. Beim Suchen bleiben deine Filter aktiv. Automatisch erkannte PDF-Paare können ungenau sein."
        )
    )
    button = actions(dlg, layout, "Begriff suchen")
    rows = []
    for group, n, source in sorted(
        directory(parent.db), key=lambda r: (not r[1], r[0][0].casefold())
    ):
        other = " · ".join(group[1:])
        item = QTreeWidgetItem(table, [group[0], other, str(n), source])
        item.setToolTip(0, group[0])
        item.setToolTip(1, other)
        if source == "Aus PDF":
            citations = parent.db.execute(
                """select name,number from term_pairs join documents on id=doc
                where term=? and alias=? order by name,number limit 5""",
                group,
            )
            item.setToolTip(
                3,
                "\n".join(
                    f"{Path(name).name} · S. {number}" for name, number in citations
                ),
            )
        rows.append((item, " ".join(group).casefold()))

    def filter_rows(text):
        first = None
        for item, terms in rows:
            hide = text.casefold().strip() not in terms
            item.setHidden(hide)
            if not hide and first is None:
                first = item
        table.setCurrentItem(first)
        button.setEnabled(first is not None)

    query.textChanged.connect(filter_rows)
    table.itemDoubleClicked.connect(lambda *_: dlg.accept())
    filter_rows("")
    try:
        if dlg.exec() and table.currentItem():
            return table.currentItem().text(0)
    finally:
        dlg.deleteLater()


def bulk_options(parent):
    count, pages = parent.db.execute(
        "select count(*),coalesce(sum(total),0) from documents"
    ).fetchone()
    if not count:
        Notice.information(parent, "Stapelverarbeitung", "Importiere zuerst PDFs.")
        return
    dlg, layout = panel(parent, "Stapelverarbeitung", 545)
    layout.addWidget(
        label(
            f"Gesamte Bibliothek · {count} PDFs · {pages} Seiten\nAlle Ordner und Normen, unabhängig von Suchfiltern."
        )
    )
    task = Picker()
    for key, name in [
        ("local", "Lokal analysieren"),
        ("cloud", "In der Cloud analysieren …"),
        ("courses", "Unterlagen nach Kursmodulen ordnen …"),
        ("index", "Suchindex neu aufbauen"),
        ("review", "Bestand prüfen"),
    ]:
        task.addItem(name, key)
    layout.addWidget(task)
    missing = QCheckBox("Nur Seiten ohne gespeicherte Analyse")
    missing.setChecked(True)
    layout.addWidget(missing)
    hint = label("")
    layout.addWidget(hint)
    ok = actions(dlg, layout, "Starten")

    def change():
        job = task.currentData()
        missing.setVisible(job == "local")
        ok.setText("Weiter" if job in ("cloud", "courses") else "Starten")
        hint.setText(
            {
                "local": f"{parent.local_provider} · {parent.local_model}\nModellwechsel unter Werkzeuge → Lokale Modelle. "
                + (
                    "Vorhandene Entwürfe bleiben erhalten."
                    if missing.isChecked()
                    else "Neue Ergebnisse ersetzen vorhandene Entwürfe."
                ),
                "cloud": "Konto und Modell im nächsten Schritt wählen. Die Übertragung erfordert eine separate Zustimmung.",
                "courses": "Nur Unterlagen. Vorschläge aus gespeicherten KI-Analysen und Modulkennungen prüfen. Ohne neue KI-Anfrage.",
                "index": "Volltext und Fachbegriffe aus gespeicherten Texten neu indexieren. Ohne erneute OCR oder KI. Notizen und Analysen bleiben erhalten.",
                "review": "Fehlende Seitenprüfungen ergänzen und auffällige Seiten anzeigen. Ohne KI.",
            }[job]
        )

    task.currentIndexChanged.connect(change)
    missing.toggled.connect(change)
    change()
    if dlg.exec():
        return task.currentData(), missing.isChecked()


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
