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
            "Bei Rapid-MLX zuerst das Modell im Hermes-Plugin mit «Use» aktivieren. Kambium prüft den lokalen Server und verwendet den zugehörigen Hermes-Schlüssel aus dem Profil."
        )
    )
    runtime = Picker()
    runtime.addItem("Hermes · llama.cpp", "hermes")
    runtime.addItem("Hermes · Rapid-MLX", "rapid-mlx")
    if config.get("runtime") == "rapid-mlx":
        runtime.setCurrentIndex(1)
    box.addLayout(Fields(Field("Laufzeit", runtime)))
    model = Picker()
    if config.get("runtime") not in ("hermes", "rapid-mlx"):
        config = {}
    if config.get("model"):
        model.addItem(config["model"])
    box.addLayout(Fields(Field("Lokales Modell", model)))
    light = Picker()
    light.addItem("Immer Hauptmodell verwenden")
    if config.get("light"):
        light.addItem(config["light"])
        light.setCurrentIndex(1)
    light_field = Field(
        "Kurze Textseiten · optional",
        light,
        "Normen, Bilder und komplexe Seiten bleiben beim Hauptmodell.",
    )
    box.addLayout(Fields(light_field))
    again = option("Zweitmodell auch bei «Alle» und «Unvollständig» einsetzen")
    again.setChecked(bool(config.get("light_reanalysis")))
    box.addWidget(again)

    links = option("Zusätzlich Querverweise mit KI und zwei Zitaten ermitteln")
    links.setChecked(bool(config.get("ai_links")))
    box.addWidget(links)
    box.addWidget(
        named(
            label(
                "Kambium vernetzt die Bibliothek nach der Analyse lokal. Die zusätzliche KI-Prüfung sendet Vergleichstexte ans Modell und benötigt mehr Zeit."
            ),
            "muted",
        )
    )

    def selection():
        route = dict(runtime=runtime.currentData())
        if links.isChecked():
            route["ai_links"] = True
        if (
            runtime.currentIndex() == 0
            and light.currentIndex() > 0
            and light.currentText() != model.currentText()
        ):
            route["light"] = light.currentText()
            if again.isChecked():
                route["light_reanalysis"] = True
        return dict(**route, model=model.currentText(), vision=vision.isChecked())

    pool = ThreadPoolExecutor(max_workers=1)
    pending = None

    def scan():
        nonlocal pending
        pending = pool.submit(
            job.engine.discover, "rapid-mlx" if runtime.currentIndex() else None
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

    from local_benchmark import results

    def compare():
        try:
            if selection() != job.read(w.root, job.CONFIG):
                raise ValueError("Bitte zuerst die Modellwahl speichern.")
            job.command(w.root, "benchmark")
            refresh()
        except (ValueError, OSError) as exc:
            message.setText(str(exc))

    trial = btn("Hauptmodell vergleichen · bis zu 3 Seiten", compare, style="action")
    box.addWidget(trial)
    box.addWidget(
        named(
            label(
                "Mit aktivierten Seitenbildern testet Kambium dieselben Seiten einmal mit und einmal ohne Bild. Ohne Bildfreigabe läuft nur der Texttest. Entwürfe bleiben unverändert."
            ),
            "muted",
        )
    )
    scores = label("")
    box.addWidget(scores)

    def switch():
        model.clear()
        light.setCurrentIndex(0)
        vision.setChecked(False)
        scan()

    runtime.currentIndexChanged.connect(switch)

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
        light_field.setVisible(runtime.currentIndex() == 0)
        again.setVisible(not runtime.currentIndex() and light.currentIndex() > 0)
        scores.setText(results(w.root))
        scores.setVisible(bool(scores.text()))
        trial.setEnabled(
            not busy and pending is None and selection() == job.read(w.root, job.CONFIG)
        )
        for control in (runtime, scan_btn, model, light, vision, apply, again, links):
            control.setEnabled(not busy and pending is None)
        apply.setEnabled(not busy and pending is None and bool(model.currentText()))
        off.setVisible(s["configured"])
        if s.get("benchmark") and not busy and s.get("error"):
            message.setText(s["error"])
        elif s.get("benchmark") and busy:
            message.setText(f"Vergleich läuft · {s.get('attempted', 0)} Seiten geprüft")
        elif busy:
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
