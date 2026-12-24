"""Setup and inspect local Hermes work without opening another app window."""

import shlex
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
    dlg, box = panel(w, "Hermes · Verknüpfungen", 600)
    selected = None
    progress = named(label(""), "muted")
    box.addWidget(progress)
    query = search_input("PDF oder Hermes-Entwurf suchen …", compact=True)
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
        linked.hide()
        links.clear()
        targets.clear()
        follow.setEnabled(False)
        summary.clear()
        if i < 0:
            return
        r = rows[i]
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
            rows.extend(
                w.db.execute(
                    """select h.doc,h.number,d.name,h.summary from hermes_drafts h join documents d on d.id=h.doc
              where ?1='' or instr(lower(h.summary),lower(?1)) or instr(lower(d.name),lower(?1))
              order by h.rowid desc limit 100""",
                    (q,),
                )
            )
        progress.setText(
            f"{counts['done']} von {counts['pages']} Seiten analysiert · {counts['remaining']} offen · {counts['links']} Querverweise"
        )
        for r in rows:
            entries.addItem(f"{Path(r['name']).name} · S. {r['number']}")
        if rows:
            entries.setCurrentRow(0)
        else:
            summary.setText(
                "Keine Treffer."
                if q
                else "Noch keine Hermes-Entwürfe. Unter Einstellungen → Hermes einrichten."
            )
            links.hide()
            follow.hide()

    timer = QTimer(dlg)
    timer.setSingleShot(True)
    timer.timeout.connect(reload)
    query.textChanged.connect(lambda: timer.start(180))
    query.setVisible(not current)
    entries.setVisible(not current)
    if not current:
        box.addWidget(
            named(
                label("Die 100 neuesten Treffer · PDF-Angaben haben Vorrang."), "muted"
            )
        )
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
