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
    progress,
)


def screen(w):
    dlg, box = panel(w, "Schnellanalyse", 590)
    config = job.read(w.root, job.CONFIG)
    box.addWidget(
        label(
            "Hermes steuert den Auftrag. Kambium sendet kurze Seitenpakete direkt an llama.cpp auf 127.0.0.1. Verwende einen lokalen Server ohne Weiterleitung."
        )
    )
    model = Picker()
    if config:
        model.addItem(config["model"])
    port = port_input(config.get("port", 8080))
    box.addLayout(Fields(Field("llama.cpp · Modell", model), Field("Port", port)))
    pool = ThreadPoolExecutor(max_workers=1)
    pending = None

    def scan():
        nonlocal pending
        pending = pool.submit(job.engine.discover, port.value())
        message.setText("Modelle werden gesucht …")
        scan_btn.setEnabled(False)
        port.setEnabled(False)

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
            dict(
                port=port.value(), model=model.currentText(), vision=vision.isChecked()
            ),
        )
        message.setText("Gespeichert. Hermes kann jetzt mit batch starten.")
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
    box.addWidget(named(label("Auftrag"), "subtitle"))
    summary = label("")
    box.addWidget(summary)
    bar = progress()
    box.addWidget(bar)

    def execute(action):
        try:
            job.command(w.root, action, 3 if action == "start" else None)
            message.setText(
                "Pause nach aktueller Anfrage." if action == "pause" else ""
            )
        except (ValueError, OSError) as e:
            message.setText(str(e))
        refresh()

    start = btn("3 offene Seiten testen", lambda: execute("start"), style="primary")
    pause = btn("Pausieren", lambda: execute("pause"), style="action")
    resume = btn("Fortsetzen", lambda: execute("resume"), style="action")
    for b in (start, pause, resume):
        box.addWidget(b)
    box.addWidget(
        named(
            label(
                "Läuft auch bei geschlossenem Fenster weiter. Ergebnisse unter Analyse → Hermes-Ergebnisse. Vor einem Update pausieren."
            ),
            "muted",
        )
    )

    def refresh():
        nonlocal pending
        if pending and pending.done():
            selected = model.currentText()
            model.clear()
            try:
                model.addItems(pending.result())
                model.setCurrentText(selected)
                message.setText(
                    "Modell auswählen und speichern."
                    if model.count()
                    else "Keine lokalen Modelle gefunden."
                )
            except Exception:
                message.setText("llama.cpp nicht erreichbar. Server und Port prüfen.")
            pending = None
        s = job.status(w.root)
        phase = s["phase"]
        busy = phase in job.ACTIVE
        for control in (scan_btn, port, model, vision, apply):
            control.setEnabled(not busy and pending is None)
        enabled = s["configured"] and access(w.root)
        off.setVisible(s["configured"])
        start.setVisible(enabled and not busy)
        start.setEnabled(
            job.read(w.root, job.CONFIG)
            == dict(
                port=port.value(), model=model.currentText(), vision=vision.isChecked()
            )
            and pending is None
        )
        pause.setVisible(busy)
        resume.setVisible(enabled and phase in ("Pausiert", "Fehler", "Unterbrochen"))
        text = phase
        if "total" in s:
            indexing = phase == "Indexierung"
            done, total = (
                (s["indexed"], s["library"])
                if indexing
                else (s["attempted"], s["total"])
            )
            bar.setRange(0, max(total, 1))
            bar.setValue(done)
            text += f" · {done} von {total} Seiten · {s['saved']} gespeichert · {s['attempted'] - s['saved']} offen im Lauf"
            text += f"\n{s['calls']} Modellaufrufe · {s['elapsed']:.0f} s"
            if s["saved"]:
                text += f" · Ø {s['elapsed'] / s['saved']:.1f} s/Seite"
            text += (
                f"\nTokens laut Server · {s['input_tokens']} ein / {s['output_tokens']} aus"
                if s["input_tokens"]
                else "\nKeine Tokenangaben vom Server"
            )
            if s.get("embedded") is not None:
                text += f"\n{s['embedded']} Seiten mit Sprachvektor · Fachbegriffe als Ergänzung"
            if s.get("error"):
                text += "\n" + s["error"]
        bar.setVisible("total" in s)
        summary.setText(text)

    port.valueChanged.connect(lambda: model.clear())
    timer = QTimer(dlg)
    timer.timeout.connect(refresh)
    timer.start(800)
    refresh()
    actions(dlg, box, "Schliessen", cancel=False)
    dlg.exec()
    timer.stop()
    pool.shutdown(wait=False)
