"""Setup and inspect local Hermes work without opening another app window."""

import shlex
import sqlite3
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from hermes_library import access, references, stats
from hermes_mcp import PROMPT
from kambium_ui import actions, btn, label, named, panel, records, search_input


def setup(w):
    dlg, box = panel(w, "Hermes-Zugriff", 580)
    binary = (
        sys.executable
        if getattr(sys, "frozen", False)
        else "/Applications/Kambium.app/Contents/MacOS/Kambium"
    )
    command = (
        f"hermes mcp add kambium --command {shlex.quote(binary)} --args kambium-mcp"
    )

    def update():
        active = access(w.root)
        toggle.setText("Zugriff ausschalten" if active else "Zugriff erlauben")
        state.setText("Aktiv · alle importierten PDFs" if active else "Ausgeschaltet")
        for b in buttons:
            b.setEnabled(active)

    def change():
        path = w.root / "hermes-mcp.enabled"
        try:
            if access(w.root):
                path.unlink()
            else:
                path.touch(mode=0o600, exist_ok=False)
        except OSError:
            feedback.setText("Einstellung konnte nicht geändert werden.")
            return
        feedback.clear()
        update()

    def copy(value):
        QApplication.clipboard().setText(value)
        feedback.setText(
            "Kopiert · im Terminal einfügen"
            if value == command
            else "Kopiert · im Hermes-Chat einfügen"
        )

    box.addWidget(named(label("01   Bibliothek freigeben"), "subtitle"))
    box.addWidget(
        label(
            "Hermes kann alle PDF-Texte, bestätigten Ergänzungen und Seitenbilder lesen sowie Entwürfe und Verweise speichern. Je nach Hermes-Modell gelangen Inhalte an einen Cloud-Anbieter. Verwende ein vertrauenswürdiges Profil."
        )
    )
    state = named(label(""), "muted")
    box.addWidget(state)
    toggle = btn("", change, style="action")
    box.addWidget(toggle)
    from fast_workspace import screen

    box.addWidget(named(label("02   Lokales Modell"), "subtitle"))
    configure = btn("Modell wählen", lambda: screen(w), style="action")
    box.addWidget(configure)
    buttons = [configure]
    box.addWidget(
        named(label("Optional · Aufträge aus dem Hermes-Chat starten"), "muted")
    )
    for title, detail, action, value in [
        (
            "03   Hermes verbinden",
            "Kambium zuerst in Programme installieren. Befehl im Terminal ausführen und alle acht Werkzeuge auswählen. Bei bestehender Verbindung im Terminal «hermes mcp configure kambium» ausführen und batch aktivieren.",
            "Terminalbefehl kopieren",
            command,
        ),
        (
            "04   Skill erstellen oder aktualisieren",
            "Hermes neu starten, Auftrag im Chat einfügen und das Anlegen des Skills bestätigen. Danach in einem neuen Chat testen.\n/kambium-bibliothek Analysiere die nächsten 3 offenen Seiten",
            "Auftrag für Hermes kopieren",
            PROMPT,
        ),
    ]:
        box.addWidget(named(label(title), "subtitle"))
        box.addWidget(label(detail))
        b = btn(action, lambda v=value: copy(v), style="action")
        buttons.append(b)
        box.addWidget(b)
    feedback = named(label(""), "muted")
    box.addWidget(feedback)
    update()
    actions(dlg, box, "Schliessen", cancel=False)
    dlg.exec()


def results(w, current=False):
    from PySide6.QtWidgets import QHBoxLayout

    import draft_management as drafts
    import fast_job
    from kambium_ui import Picker

    dlg, box = panel(w, "Hermes · Ergebnisse", 730)
    model = Picker()
    model.setAccessibleName("Modell filtern")
    box.addWidget(model)
    model.setVisible(not current)
    offset = 0

    def populate():
        choice = model.currentData()
        model.blockSignals(True)
        model.clear()
        model.addItem("Alle Modelle", None)
        for name, count in drafts.models(w.db):
            model.addItem(f"{name or 'Modell unbekannt'} · {count}", name)
        model.setCurrentIndex(
            max(0, model.findData(choice)) if choice is not None else 0
        )
        model.blockSignals(False)

    if not current:
        populate()
    selected = None
    progress = named(label(""), "muted")
    box.addWidget(progress)
    query = search_input("PDF oder Entwurf suchen …", compact=True)
    entries = records()
    entries.setMinimumHeight(160)
    box.addWidget(query)
    box.addWidget(entries)
    summary = label("")
    summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
    box.addWidget(summary)
    linked = named(label("Querverweise · andere PDF-Seiten"), "muted")
    box.addWidget(linked)
    links = records()
    links.setMinimumHeight(128)
    box.addWidget(links)
    reason = label("")
    box.addWidget(reason)
    rows = []
    targets = []

    def choose(target):
        nonlocal selected
        selected = target
        dlg.accept()

    def link_changed(i):
        follow.setEnabled(i >= 0)
        reason.setText(
            targets[i]["reason"] + "\n«" + targets[i]["quote"] + "»" if i >= 0 else ""
        )

    def show(i):
        original.setEnabled(i >= 0)
        inspect.setEnabled(i >= 0)
        single.setEnabled(i >= 0)
        linked.hide()
        links.clear()
        targets.clear()
        follow.setEnabled(False)
        summary.clear()
        if i < 0:
            return
        r = rows[i]
        origin.setText((r["model"] or "Modell unbekannt") if not current else "")
        summary.setText(
            f"KI-Entwurf · {Path(r['name']).name} · PDF-Seite {r['number']}\n\n"
            + r["summary"]
            if r["summary"]
            else "Verknüpfte Originalseite"
        )
        targets.extend(references(w.db, r["doc"], r["number"]))
        for t in targets:
            links.addItem(f"{Path(t['name']).name} · S. {t['page']}")
        linked.setVisible(bool(targets))
        links.setVisible(bool(targets))
        follow.setVisible(bool(targets))
        if targets and current:
            links.setCurrentRow(0)
        elif targets:
            reason.setText("Querverweis auswählen, um den Beleg zu lesen.")
        else:
            reason.setText("Keine belegten Querverweise.")

    def reload():
        counts = stats(w.db)
        entries.clear()
        rows.clear()
        show(-1)
        reason.clear()
        q = query.text().strip()
        if current:
            rows.extend(
                w.db.execute(
                    """select d.id doc,?2 number,d.name,h.summary from documents d
              left join hermes_drafts h on h.doc=d.id and h.number=?2 where d.id=?1""",
                    (w.row["doc"], w.row["number"]),
                )
            )
        else:
            matches = drafts.select(w.db, model.currentData(), q, 101, offset)
            rows.extend(matches[:100])
            prev.setEnabled(offset > 0)
            more.setEnabled(len(matches) > 100)
            bulk.setEnabled(bool(rows) and model.currentIndex() > 0)
            origin.clear()
        progress.setText(
            f"{counts['done']} von {counts['pages']} Seiten analysiert · {counts['remaining']} offen · {counts['links']} Querverweise"
        )
        for r in rows:
            entries.addItem(f"{Path(r['name']).name} · S. {r['number']}")
        if rows:
            entries.setCurrentRow(0)
        else:
            summary.setText("Keine Treffer." if q else "Keine Entwürfe vorhanden.")
            links.hide()
            follow.hide()

    timer = QTimer(dlg)
    timer.setSingleShot(True)
    timer.timeout.connect(reload)

    def goto(n):
        nonlocal offset
        offset = max(n, 0)
        timer.stop()
        reload()

    def search():
        nonlocal offset
        offset = 0
        timer.start(180)

    query.textChanged.connect(search)
    model.currentIndexChanged.connect(lambda: goto(0))
    query.setVisible(not current)
    entries.setVisible(not current)
    origin = named(label(""), "muted")
    origin.setVisible(not current)
    box.insertWidget(box.indexOf(summary), origin)
    prev = btn("Vorherige 100", lambda: goto(offset - 100))
    more = btn("Weitere Treffer", lambda: goto(offset + 100))

    def delete(all_matches):
        if timer.isActive():
            goto(0)
            return
        items = (
            drafts.select(w.db, model.currentData(), query.text().strip())
            if all_matches
            else [rows[entries.currentRow()]]
        )
        if not items:
            return
        confirm, layout = panel(w, "Analysen entfernen?", 540)
        description = (
            (items[0]["model"] or "Modell unbekannt")
            if all_matches
            else f"{items[0]['name']} · PDF-Seite {items[0]['number']}"
        )
        layout.addWidget(
            label(
                f"{description} · "
                + (
                    "1 aktueller Entwurf"
                    if len(items) == 1
                    else f"{len(items)} aktuelle Entwürfe"
                )
                + (" aus allen Trefferseiten" if all_matches else "")
                + ". Die Seiten werden wieder für die Analyse geöffnet. Originale, Grafik-OCR und archivierte Läufe bleiben erhalten."
            )
        )
        actions(confirm, layout, "Entfernen", True)
        if confirm.exec():
            try:
                if w.job and w.job.isRunning():
                    raise ValueError("Bitte laufende Aufträge zuerst abschliessen.")
                with fast_job.lock(w.root, "llama-control.lock"):
                    if fast_job.status(w.root)["phase"] in fast_job.ACTIVE:
                        raise ValueError("Bitte die Analyse zuerst pausieren.")
                    drafts.remove(w.db, items)
            except sqlite3.Error:
                progress.setText(
                    "Entfernen fehlgeschlagen. Die Bibliothek wurde nicht geändert."
                )
                return
            except (ValueError, OSError) as e:
                progress.setText(str(e))
                return
            populate()
            goto(0)

    single = btn("Entwurf entfernen", lambda: delete(False))
    bulk = btn("Gefilterte entfernen", lambda: delete(True))
    if not current:
        for pair in ((prev, more), (single, bulk)):
            buttons = QHBoxLayout()
            for button in pair:
                buttons.addWidget(button)
            box.addLayout(buttons)
        bulk.setToolTip(
            "Wähle zuerst ein Modell. Die Suche grenzt die Auswahl weiter ein."
        )
    else:
        for button in (prev, more, single, bulk):
            button.hide()
    original = btn(
        "Originalseite öffnen",
        lambda: choose(
            (rows[entries.currentRow()]["doc"], rows[entries.currentRow()]["number"])
        ),
        style="action",
    )
    follow = btn(
        "Verknüpfte Seite öffnen",
        lambda: choose(
            (targets[links.currentRow()]["id"], targets[links.currentRow()]["page"])
        ),
        style="action",
    )
    from run_review import compare

    inspect = btn(
        "Entwurf mit Original vergleichen",
        lambda: compare(w, current=rows[entries.currentRow()]),
        style="action",
    )
    box.insertWidget(box.indexOf(summary) + 1, inspect)
    original.setVisible(not current)
    for b in (original, follow, btn("Aktualisieren", reload, style="action")):
        box.addWidget(b)
    entries.currentRowChanged.connect(show)
    links.currentRowChanged.connect(link_changed)
    actions(dlg, box, "Schliessen", cancel=False)
    reload()
    dlg.exec()
    if selected:
        w.open_source(*selected)
