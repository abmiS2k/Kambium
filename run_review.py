"""Inspect the exact stored version alongside its content-addressed PDF."""

from collections import Counter
from pathlib import Path

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from fast_analysis import original
from kambium_ui import (
    ImagePane,
    Picker,
    actions,
    btn,
    editor,
    label,
    named,
    panel,
    records,
)
from run_archive import RATINGS, runs


def history(w, box):
    box.addWidget(named(label("Hermes · gespeicherte Ergebnisse"), "subTitle"))
    entries = records()
    entries.setMinimumHeight(152)
    entries.setWordWrap(True)
    box.addWidget(entries)
    ids = []

    def reload():
        old = entries.currentRow()
        entries.clear()
        ids.clear()
        for run, title in runs(w.db):
            entries.addItem(title)
            ids.append(run)
        if ids:
            entries.setCurrentRow(max(0, min(old, len(ids) - 1)))
        entries.setVisible(bool(ids))
        inspect.setEnabled(bool(ids))
        remove.setEnabled(bool(ids))
        info.setText(
            "Bewertungen bleiben lokal und verändern keine Entwürfe."
            if ids
            else "Noch keine gespeicherten Hermes-Läufe. Ältere Entwürfe stehen unter Hermes-Ergebnisse."
        )

    def show():
        i = entries.currentRow()
        if 0 <= i < len(ids):
            compare(w, ids[i])
            reload()

    info = named(label(""), "muted")
    box.addWidget(info)
    row = QHBoxLayout()
    row.addWidget(btn("Aktualisieren", reload))
    inspect = btn("Ergebnisse prüfen", show, style="primary")

    def delete_run():
        import fast_job

        run = ids[entries.currentRow()]

        def count():
            return w.db.execute(
                "select count(*) from run_results where run=?", (run,)
            ).fetchone()[0]

        total = count()
        dlg, layout = panel(w, "Archivierten Lauf entfernen?", 540)
        layout.addWidget(
            label(
                entries.currentItem().text()
                + f"\n{total} archivierte Entwürfe samt Bewertungen löschen? Aktuelle Analysen und PDFs bleiben erhalten."
            )
        )
        actions(dlg, layout, "Lauf entfernen", True)
        if dlg.exec():
            state = fast_job.status(w.root)
            with w.db:
                w.db.execute("begin immediate")
                if count() != total or (
                    state.get("run") == run and state["phase"] in fast_job.ACTIVE
                ):
                    info.setText(
                        "Der Lauf ist aktiv oder wurde geändert. Bitte später aktualisieren."
                    )
                    return
                w.db.execute("delete from run_results where run=?", (run,))
                if run.startswith("legacy-"):
                    w.db.execute(
                        "insert or ignore into dismissed_runs values(?)", (run,)
                    )
            reload()

    remove = btn("Lauf entfernen", delete_run)
    row.addWidget(remove)
    row.addWidget(inspect)
    box.addLayout(row)
    entries.itemDoubleClicked.connect(lambda _: show())
    reload()


def compare(w, run=None, current=None):
    dlg, box = panel(w, "Entwurf und Original", 1240)
    if run and run.startswith("legacy-"):
        box.addWidget(
            label(
                "Geschätzte Zuordnung aus Modell und Zeitfenster des letzten älteren Laufs. Einzelne Ergebnisse können fehlen oder abweichen."
            )
        )
    stats = named(label(""), "muted")
    box.addWidget(stats)
    nav = QHBoxLayout()
    box.addLayout(nav)
    back = btn("Zurück", lambda: show(pos - 1))
    forward = btn("Weiter", lambda: show(pos + 1))
    title = named(label(""), "flowTitle")
    nav.addWidget(back)
    nav.addWidget(title, 1)
    nav.addWidget(forward)
    panes = QHBoxLayout()
    box.addLayout(panes, 1)
    left = QVBoxLayout()
    panes.addLayout(left, 4)
    model = named(label(""), "muted")
    left.addWidget(model)
    text = editor()
    text.setReadOnly(True)
    text.setAccessibleName("KI-Entwurf")
    text.setMinimumHeight(190)
    left.addWidget(text, 1)
    rating = Picker()
    rating.addItems(RATINGS)
    rating.setAccessibleName("Bewertung")
    caption = label("Meine Bewertung · automatisch gespeichert")
    left.addWidget(caption)
    left.addWidget(rating)
    pending = btn("Nächste ungeprüfte Seite", lambda: skip())
    left.addWidget(pending)
    flagged = btn("Nächste Beanstandung", lambda: skip(True))
    left.addWidget(flagged)
    keys = (
        [(current["doc"], current["number"])]
        if current
        else list(
            map(
                tuple,
                w.db.execute(
                    "select doc,number from run_results where run=? order by doc,number",
                    (run,),
                ),
            )
        )
    )
    preview = None
    pos = 0
    marks = {
        (doc, n): rating
        for doc, n, rating in w.db.execute(
            "select doc,number,rating from run_results where run=? and rating>0", (run,)
        )
    }
    tally = Counter(marks.values())

    def counts():
        checked = sum(tally.values())
        stats.setText(
            f"{checked} von {len(keys)} geprüft   ·   "
            + "   ·   ".join(
                f"{name} {tally[i]}" for i, name in enumerate(RATINGS) if i
            )
        )
        pending.setEnabled(checked < len(keys))
        flagged.setEnabled(checked > tally[1])

    def skip(issues=False):
        for step in range(1, len(keys) + 1):
            i = (pos + step) % len(keys)
            if marks.get(keys[i], 0) > 1 if issues else keys[i] not in marks:
                show(i)
                break

    def rate(value):
        if run and 0 <= value < len(RATINGS):
            with w.db:
                w.db.execute(
                    "update run_results set rating=? where run=? and doc=? and number=?",
                    (value, run, *keys[pos]),
                )
            old = marks.pop(keys[pos], 0)
            if old:
                tally[old] -= 1
            if value:
                marks[keys[pos]] = value
                tally[value] += 1
            counts()

    def show(i):
        nonlocal pos, preview
        if not 0 <= i < len(keys):
            return
        pos = i
        doc, n = keys[pos]
        r = (
            current
            if current
            else w.db.execute(
                """select d.name,r.summary,r.model,r.rating from run_results r
            join documents d on d.id=r.doc where run=? and doc=? and number=?""",
                (run, doc, n),
            ).fetchone()
        )
        if preview is not None:
            panes.removeWidget(preview)
            preview.hide()
            preview.deleteLater()
        back.setEnabled(i > 0)
        forward.setEnabled(i + 1 < len(keys))
        rating.setEnabled(bool(r))
        rating.blockSignals(True)
        rating.setCurrentIndex(r["rating"] if run and r else 0)
        rating.blockSignals(False)
        title.setText(
            f"{pos + 1}/{len(keys)} · {Path(r['name']).name} · PDF-Seite {n}"
            if r
            else "Dokument entfernt"
        )
        model.setText(
            "KI-Entwurf · " + r["model"] if run and r else "Aktueller KI-Entwurf"
        )
        text.setPlainText((r["summary"] or "Kein Entwurf") if r else "")
        try:
            with original(w.root, w.db, doc, True) as pdf:
                pix = QPixmap()
                if not pix.loadFromData(pdf[n - 1].png(2600)):
                    raise ValueError
            preview = ImagePane(pix)
        except (OSError, RuntimeError, ValueError, IndexError, KeyError):
            preview = label(
                "Original fehlt oder hat sich geändert. Bitte Bestand prüfen."
            )
        preview.setMinimumHeight(360)
        panes.addWidget(preview, 6)

    if not keys:
        return
    if run:
        counts()
        rating.currentIndexChanged.connect(rate)
    else:
        for widget in (rating, pending, flagged, stats, back, forward, caption):
            widget.hide()
    show(0)
    actions(dlg, box, "Schliessen", cancel=False)
    dlg.exec()
