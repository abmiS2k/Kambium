"""Shared single-window controls for local analysis."""

from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QTimer

import fast_job as job
from hermes_library import access
from kambium_ui import (
    Field,
    Fields,
    Picker,
    actions,
    btn,
    label,
    named,
    option,
    panel,
    port_input,
)


def screen(w):
    dlg, box = panel(w, "Schnellanalyse", 590)
    config = job.read(w.root, job.CONFIG)
    box.addWidget(
        label(
            "Hermes Desktop verwaltet die lokalen Modelle und lädt das ausgewählte Modell bei Bedarf. Für einen eigenen Server wähle die manuelle Verbindung."
        )
    )
    provider = Picker()
    provider.addItems(["Hermes Runtime", "llama.cpp · manuell"])
    provider.setCurrentIndex(1 if config and "port" in config else 0)
    box.addLayout(Fields(Field("Verbindung", provider)))
    model = Picker()
    if config:
        model.addItem(config["model"])
    port = port_input(config.get("port", 8080))
    port_field = Field("Port", port)
    box.addLayout(Fields(Field("Lokales Modell", model), port_field))

    light = Picker()
    light.addItem("Immer Hauptmodell verwenden")
    if config.get("light"):
        light.addItem(config["light"])
        light.setCurrentIndex(1)
    box.addLayout(
        Fields(
            Field(
                "Kurze Textseiten · optional",
                light,
                "Für einfache Seiten kannst du ein schnelleres Modell wählen. Normen, Bilder und komplexe Seiten bleiben beim Hauptmodell.",
            )
        )
    )

    def automatic():
        return provider.currentIndex() == 0

    def selection():
        route = dict(runtime="hermes") if automatic() else dict(port=port.value())
        if light.currentIndex() > 0 and light.currentText() != model.currentText():
            route["light"] = light.currentText()
        return dict(**route, model=model.currentText(), vision=vision.isChecked())

    port_field.setVisible(not automatic())
    pool = ThreadPoolExecutor(max_workers=1)
    pending = None

    def scan():
        nonlocal pending
        pending = pool.submit(
            job.engine.discover, None if automatic() else port.value()
        )
        message.setText("Modelle werden gesucht …")
        scan_btn.setEnabled(False)
        refresh()

    scan_btn = btn("Modelle suchen", scan, style="action")
    box.addWidget(scan_btn)
    vision = option("Seitenbilder bei Grafiken, Scans und Markierungen mitsenden")
    vision.setChecked(bool(config.get("vision")))
    box.addWidget(vision)
    box.addWidget(
        named(
            label(
                "Nur mit Bildmodell und geladenem Bildprojektor aktivieren. Sonst wird der vorhandene PDF- und OCR-Text verwendet."
            ),
            "muted",
        )
    )
    message = label("")

    def save():
        if not access(w.root):
            message.setText(
                "Zuerst unter Einstellungen → Hermes-Zugriff die Bibliothek freigeben."
            )
            return
        if not model.currentText():
            message.setText("Erst Modelle suchen und ein Modell auswählen.")
            return
        job.write(
            w.root,
            job.CONFIG,
            selection(),
        )
        message.setText("Gespeichert. Unter Analyse kannst du den Lauf starten.")
        refresh()

    def disable():
        job.command(w.root, "pause")
        (w.root / job.CONFIG).unlink(missing_ok=True)
        message.setText("Schnellanalyse ausgeschaltet.")
        refresh()

    apply = btn("Für Hermes freigeben und speichern", save, style="action")
    off = btn("Freigabe aufheben", disable, style="action")
    box.addWidget(apply)
    box.addWidget(off)
    box.addWidget(message)
    box.addWidget(
        named(
            label("Start, Fortschritt und Ergebnisse findest du unter Analyse."),
            "muted",
        )
    )

    def refresh():
        nonlocal pending
        if pending and pending.done():
            selected = model.currentText()
            previous = light.currentText()
            light.setCurrentIndex(0)
            while light.count() > 1:
                light.removeItem(1)
            model.clear()
            try:
                model.addItems(pending.result())
                light.addItems(pending.result())
                light.setCurrentText(previous)
                if selected and model.findText(selected) >= 0:
                    model.setCurrentText(selected)
                elif selected or model.count() > 1:
                    model.setCurrentIndex(-1)
                    model.setPlaceholderText("Modell auswählen …")
                message.setText(
                    "Modell auswählen und speichern."
                    if model.count()
                    else "Keine lokalen Modelle gefunden."
                )
            except job.engine.Problem as exc:
                message.setText(str(exc))
            except Exception:
                message.setText("llama.cpp nicht erreichbar. Server und Port prüfen.")
            pending = None
        s = job.status(w.root)
        phase = s["phase"]
        busy = phase in job.ACTIVE
        for control in (provider, scan_btn, port, model, light, vision, apply):
            control.setEnabled(not busy and pending is None)
        apply.setEnabled(not busy and pending is None and bool(model.currentText()))
        off.setVisible(s["configured"])
        if busy:
            message.setText("Auftrag läuft. Zum Pausieren den Reiter Analyse öffnen.")

    def switched():
        port_field.setVisible(not automatic())
        model.clear()
        light.setCurrentIndex(0)
        while light.count() > 1:
            light.removeItem(1)
        vision.setChecked(False)
        message.clear()
        if automatic():
            scan()
        else:
            refresh()

    provider.currentIndexChanged.connect(switched)
    port.valueChanged.connect(lambda: switched())
    timer = QTimer(dlg)
    timer.timeout.connect(refresh)
    timer.start(800)
    refresh()
    actions(dlg, box, "Schliessen", cancel=False)
    if automatic() and scan_btn.isEnabled():
        scan()
    dlg.exec()
    timer.stop()
    pool.shutdown(wait=False)
