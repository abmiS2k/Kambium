"""Single-window knowledge browser."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

import knowledge
from kambium_ui import Picker, btn, label, named, page, records, search_input


def title(row):
    return f"{'Norm' if row['standard'] else 'Unterlage'} · S. {row['number']} · {Path(row['name']).name}"


def fill(view, items):
    view.blockSignals(True)
    view.clear()
    for text in items:
        view.addItem(text)
        view.item(view.count() - 1).setToolTip(text)
    view.blockSignals(False)
    view.setCurrentRow(0 if view.count() else -1)


class Network:
    def __init__(self, w):
        self.w = w
        self.db = w.db
        self.view, box, head = page("Wissensnetz")
        head.addWidget(btn("Analyse", lambda: w.navigate(2), "chevron-left"))
        self.refresh = btn("Netz aktualisieren", self.start)
        head.addWidget(btn("Werte prüfen", lambda: review(w)))
        head.addWidget(self.refresh)
        self.status = label("")
        box.addWidget(self.status)
        self.timer = QTimer(self.view)
        self.timer.timeout.connect(self.finish)
        filters = QHBoxLayout()
        self.query = search_input("Begriff suchen …")
        filters.addWidget(self.query, 1)
        self.kind = Picker()
        self.kind.addItems(
            ["Alle Inhalte", "Formel", "Definition", "Zeichnung", "Beispiel"]
        )
        filters.addWidget(self.kind)
        box.addLayout(filters)
        line = QHBoxLayout()
        box.addLayout(line, 1)
        left = QVBoxLayout()
        right = QVBoxLayout()
        line.addLayout(left, 1)
        line.addLayout(right, 1)
        self.pages = records()
        self.targets = records()
        self.detail = label("")
        self.reason = label("")
        left.addWidget(named(label("Fundstellen"), "subtitle"))
        left.addWidget(self.pages, 1)
        nav = QHBoxLayout()
        self.prev = btn("Zurück", lambda: self.load(self.offset - 100))
        self.next = btn("Weiter", lambda: self.load(self.offset + 100))
        nav.addWidget(self.prev)
        nav.addWidget(self.next)
        left.addLayout(nav)
        self.open = btn("Originalseite öffnen", lambda: self.show(self.source))
        left.addWidget(self.open)
        right.addWidget(self.detail)
        right.addWidget(named(label("Andere PDFs"), "subtitle"))
        right.addWidget(self.targets, 1)
        right.addWidget(self.reason)
        self.jump = btn("Verknüpfung öffnen", lambda: self.show(self.target))
        right.addWidget(self.jump)
        self.compare = btn(
            "Originale vergleichen", lambda: compare(w, self.source, self.target)
        )
        right.addWidget(self.compare)
        self.pages.currentRowChanged.connect(self.select)
        self.targets.currentRowChanged.connect(self.choose)
        self.delay = QTimer(self.view)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.load)
        self.query.textChanged.connect(lambda: self.delay.start(200))
        self.kind.currentIndexChanged.connect(lambda: self.load())

    def start(self):
        self.refresh.setEnabled(False)
        self.status.setText("Seiten und Begriffe werden lokal verknüpft …")
        pool = ThreadPoolExecutor(max_workers=1)
        self.pending = pool.submit(knowledge.refresh, self.w.root)
        pool.shutdown(wait=False)
        self.timer.start(200)

    def finish(self):
        if not self.pending.done():
            return
        self.timer.stop()
        self.refresh.setEnabled(True)
        try:
            self.pending.result()
        except Exception:
            self.status.setText(
                "Aufbau fehlgeschlagen. Bibliothek prüfen und erneut versuchen."
            )
            return
        self.load()

    def load(self, offset=0):
        self.offset = max(offset, 0)
        rows = knowledge.browse(
            self.db,
            self.query.text(),
            self.kind.currentText() if self.kind.currentIndex() else "",
            self.offset,
        )
        self.rows = rows[:100]
        self.prev.setEnabled(self.offset > 0)
        self.next.setEnabled(len(rows) > 100)
        if self.refresh.isEnabled():
            count = self.db.execute("select count(*) from graph_pages").fetchone()[0]
            self.status.setText(
                (
                    f"{count} Seiten vernetzt · "
                    + (
                        f"{self.offset + 1}–{self.offset + len(self.rows)} angezeigt"
                        if rows
                        else "Keine passenden Seiten"
                    )
                )
                if count
                else "Mit «Netz aktualisieren» vorhandene Unterlagen lokal verknüpfen. Kein Sprachmodell erforderlich."
            )
        fill(self.pages, [title(r) + "\n" + r["kind"] for r in self.rows])
        if not rows:
            self.select(-1)

    def select(self, i):
        self.source = self.rows[i] if i >= 0 else None
        self.open.setEnabled(i >= 0)
        self.detail.setText(self.source["excerpt"] if self.source else "")
        self.others = (
            knowledge.related(self.db, self.source["doc"], self.source["number"])
            if self.source
            else []
        )
        fill(
            self.targets,
            [title(r) + "\n" + r["reason"].split(" · ")[0] for r in self.others],
        )
        if not self.others:
            self.choose(-1)

    def choose(self, i):
        self.target = self.others[i] if i >= 0 else None
        self.jump.setEnabled(i >= 0)
        self.compare.setEnabled(i >= 0)
        self.reason.setText(
            self.target["reason"][:240]
            if self.target
            else "Keine Verknüpfung gefunden."
        )

    def show(self, row):
        if row:
            self.w.open_source(row["doc"], row["number"])


def compare(w, a, b):
    from PySide6.QtGui import QPixmap

    from fast_analysis import Problem, original
    from kambium_ui import ImagePane, actions, panel

    dlg, box = panel(w, "Originale vergleichen", 1250)
    line = QHBoxLayout()
    box.addLayout(line, 1)
    for row in (a, b):
        column = QVBoxLayout()
        line.addLayout(column, 1)
        column.addWidget(label(title(row)))
        if "quote" in row.keys():
            column.addWidget(label(row["quote"]))
        try:
            with original(w.root, w.db, row["doc"], True) as pdf:
                image = QPixmap()
                if not image.loadFromData(pdf[row["number"] - 1].png(3000)):
                    raise ValueError
            pane = ImagePane(image)
            pane.setMinimumHeight(340)
            column.addWidget(pane, 1)
        except (OSError, Problem, ValueError, IndexError, RuntimeError):
            column.addWidget(
                label("Original nicht verfügbar oder geändert. Bestand prüfen.")
            )
    actions(dlg, box, "Schliessen", cancel=False)
    dlg.exec()


def review(w):
    import evidence
    from kambium_ui import actions, panel

    dlg, box = panel(w, "Abweichende Werte", 850)
    box.addWidget(
        label(
            "Mögliche Widersprüche zwischen PDFs. Prüfe Geltungsbereich, Ausgabe und OCR am Original. Entscheidungen verändern keine Quelle."
        )
    )
    listing = records()
    listing.setMinimumHeight(165)
    box.addWidget(listing, 1)
    pager = QHBoxLayout()
    prev = btn("Zurück", lambda: load(offset - 50))
    next_page = btn("Weiter", lambda: load(offset + 50))
    pager.addWidget(prev)
    pager.addWidget(next_page)
    box.addLayout(pager)
    detail = label("")
    box.addWidget(detail)
    compare_btn = btn("Originale vergleichen", lambda: compare(w, *current[1:3]))
    box.addWidget(compare_btn)
    controls = QHBoxLayout()
    verdicts = ["Widerspruch", "Anderer Kontext", "Offen"]
    buttons = [
        btn(v if v != "Offen" else "Wieder öffnen", lambda v=v: save(v))
        for v in verdicts
    ]
    for button in buttons:
        controls.addWidget(button)
    box.addLayout(controls)
    offset = 0
    current = None
    rows = []

    def select(i):
        nonlocal current
        current = rows[i] if i >= 0 else None
        compare_btn.setEnabled(bool(current))
        for b, v in zip(buttons, verdicts):
            b.setEnabled(bool(current) and current[3] != v)
        if current:
            detail.setText(
                "\n\n".join(title(r) + "\n«" + r["quote"] + "»" for r in current[1:3])
            )
        else:
            detail.setText(
                "Keine vergleichbaren Abweichungen gefunden. Bei neuen Quellen das Netz aktualisieren."
            )

    def load(start=0):
        nonlocal rows, offset
        offset = max(0, start)
        rows = evidence.cases(w.db, offset)
        prev.setEnabled(offset > 0)
        next_page.setEnabled(len(rows) > 50)
        fill(
            listing, [f"{v} · {a['quote']} · {b['quote']}" for _, a, b, v in rows[:50]]
        )
        if not rows:
            select(-1)

    def save(v):
        i = listing.currentRow()
        evidence.decide(w.db, current, v)
        load(offset)
        listing.setCurrentRow(i)

    listing.currentRowChanged.connect(select)
    load()
    actions(dlg, box, "Schliessen", cancel=False)
    dlg.exec()
