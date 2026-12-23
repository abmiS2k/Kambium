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
)


def screen(w):
    dlg, box = panel(w, "Hermes · Modell", 590)
    config = job.read(w.root, job.CONFIG)
    box.addWidget(
        label(
            "Hermes Desktop verwaltet die lokalen Modelle und lädt das ausgewählte Modell bei Bedarf."
        )
    )
    model = Picker()
    if config.get("runtime") != "hermes":
        config = {}
    if config.get("model"):
        model.addItem(config["model"])
    box.addLayout(Fields(Field("Lokales Modell", model)))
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

    def selection():
        route = dict(runtime="hermes")
        if light.currentIndex() > 0 and light.currentText() != model.currentText():
            route["light"] = light.currentText()
        return dict(**route, model=model.currentText(), vision=vision.isChecked())

    pool = ThreadPoolExecutor(max_workers=1)
    pending = None

    def scan():
        nonlocal pending
        pending = pool.submit(job.engine.discover, None)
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
                "Zuerst unter Einstellungen → Hermes die Bibliothek freigeben."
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
                message.setText("Hermes Desktop starten und erneut suchen.")
            pending = None
        s = job.status(w.root)
        phase = s["phase"]
        busy = phase in job.ACTIVE
        for control in (scan_btn, model, light, vision, apply):
            control.setEnabled(not busy and pending is None)
        apply.setEnabled(not busy and pending is None and bool(model.currentText()))
        off.setVisible(s["configured"])
        if busy:
            message.setText("Auftrag läuft. Zum Pausieren den Reiter Analyse öffnen.")

    timer = QTimer(dlg)
    timer.timeout.connect(refresh)
    timer.start(800)
    refresh()
    actions(dlg, box, "Schliessen", cancel=False)
    if scan_btn.isEnabled():
        scan()
    dlg.exec()
    timer.stop()
    pool.shutdown(wait=False)
