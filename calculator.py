"""Single-window technical calculator. Source expressions are never executed."""

import ast
import re

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from formulas import STARTERS, calculate, candidates, parse
from kambium_ui import ImagePane, Picker, actions, btn, label, named, page, panel
from units import UNITS, convert, display, exact_text, read_number


def pretty(expr):
    return re.sub(
        r"\bpi\b",
        "π",
        re.sub(r"\*\*\s*([23])", lambda m: "²" if m[1] == "2" else "³", expr),
    ).replace("*", "·")


class Calculator(QWidget):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.precision_index = 0
        self.setAcceptDrops(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        desk, box, head = page("Fachrechner")
        outer.addWidget(desk)
        head.addWidget(btn("Screenshot einfügen", self.paste, "plus", "action"))
        row = QHBoxLayout()
        row.setSpacing(18)
        box.addLayout(row, 1)
        left = QVBoxLayout()
        row.addLayout(left, 2)
        self.query = QLineEdit()
        self.query.setClearButtonEnabled(True)
        self.query.setPlaceholderText("Formel oder Quelle suchen …")
        left.addWidget(self.query)
        self.items = named(QListWidget(), "records")
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setWordWrap(True)
        left.addWidget(self.items, 1)
        left.addWidget(
            named(
                label(
                    "PDFs zuerst · Bestehende Unterlagen unter Analyse → Formeln erfassen einlesen. Screenshots hier ablegen oder aus der Zwischenablage einfügen."
                ),
                "muted",
            )
        )
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        row.addWidget(self.area, 3)
        self.items.currentRowChanged.connect(self.select)
        self.query.textChanged.connect(self.filter)
        self.records = []

    def load(self):
        db = self.w.db
        self.records = []
        images = [
            (f"Screenshot {key}", formula, None, key, "", [])
            for key, formula in db.execute(
                "select id,formula from captures order by id desc"
            )
        ]
        for origin in ("PDF", "KI-Vorschlag"):
            self.records.extend(
                (f"{origin} · {name} · S. {num}", formula, key, num, "", [])
                for name, formula, key, num in db.execute(
                    "select name,formula,doc,number from equations join documents on id=doc where origin=? order by name,number",
                    (origin,),
                )
            )
            if origin == "PDF":
                self.records.extend(images)
        self.records.extend(
            (title, expr, None, None, unit, fields)
            for title, expr, unit, fields in STARTERS
        )
        self.filter()

    def filter(self):
        word = self.query.text().casefold().strip()
        self.shown = [r for r in self.records if word in (r[0] + " " + r[1]).casefold()]
        self.items.blockSignals(True)
        self.items.clear()
        self.items.addItems(
            [
                ("Grundformel · " if not n else "") + title + "\n" + pretty(expr)
                for title, expr, _, n, *rest in self.shown
            ]
        )
        self.items.blockSignals(False)
        if self.shown:
            self.items.setCurrentRow(0)
        else:
            self.area.setWidget(
                label("Keine passende Formel. Suche anpassen oder Screenshot einfügen.")
            )

    def select(self, i):
        if i < 0:
            return
        title, expr, key, n, unit, fields = self.shown[i]
        card = named(QFrame(), "card")
        box = QVBoxLayout(card)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(14)
        box.addWidget(named(label(title), "flowTitle"))
        box.addWidget(named(label(pretty(expr)), "subTitle"))
        if n:
            box.addWidget(
                named(
                    label(
                        "Wähle unter «Quelle» die Einheit der Formel, dann daneben deine Einheit. Ohne Auswahl rechnet Kambium mit den eingegebenen Zahlen."
                    ),
                    "muted",
                )
            )
            actions_row = QHBoxLayout()
            if key:
                actions_row.addWidget(
                    btn(
                        "Originalseite öffnen",
                        lambda: self.original(key, n),
                        "book-open",
                        "action",
                    )
                )
            else:
                actions_row.addWidget(
                    btn(
                        "Screenshot ansehen",
                        lambda: self.preview(n),
                        "file-search",
                        "action",
                    )
                )
                actions_row.addWidget(
                    btn("Entfernen", lambda: self.remove(n), style="action")
                )
            box.addLayout(actions_row)
        lhs, node, names = parse(expr)
        box.addWidget(named(label("Gegeben"), "subtitle"))
        form = QFormLayout()
        box.addLayout(form)
        inputs = {}
        native = {}
        pickers = {}
        references = {}

        def unit_row(name, base, row):
            native[name] = base
            picker = Picker()
            picker.setAccessibleName(f"{name} · gewählte Einheit")
            pickers[name] = picker

            def configure(code):
                native[name] = code
                picker.blockSignals(True)
                picker.clear()
                picker.addItems(list(UNITS.get(code, {})))
                picker.setCurrentText(code)
                picker.setVisible(bool(code))
                picker.setEnabled(picker.count() > 1)
                picker.blockSignals(False)

            configure(base)
            if n:
                ref = Picker()
                ref.setAccessibleName(f"{name} · Einheit der Originalformel")
                ref.addItem("Quelle …", "")
                for code in UNITS:
                    ref.addItem(code, code)
                ref.currentIndexChanged.connect(lambda: configure(ref.currentData()))
                references[name] = ref
                row.addWidget(ref)
            row.addWidget(picker)

        for j, name in enumerate(names):
            edit = QLineEdit()
            edit.setPlaceholderText("Wert")
            edit.setAccessibleName(name)
            row = QHBoxLayout()
            row.addWidget(edit, 1)
            caption, base = "", ""
            if fields:
                caption, _, base = fields[j].partition(" (")
                base = base.rstrip(")") or "Stück"
            unit_row(name, base, row)
            form.addRow(name + ("   ·   " + caption if fields else ""), row)
            inputs[name] = edit

        target = QHBoxLayout()
        target.addWidget(named(label("Gesucht    " + lhs), "subtitle"), 1)
        unit_row(lhs, unit, target)
        box.addLayout(target)
        precision = Picker()
        precision.setAccessibleName("Nachkommastellen")
        precision.addItem("Automatisch", None)
        for places in range(11):
            precision.addItem(str(places), places)
        precision.setCurrentIndex(self.precision_index)
        row = QHBoxLayout()
        row.addWidget(label("Nachkommastellen"), 1)
        row.addWidget(precision)
        box.addLayout(row)
        steps = label("")
        box.addWidget(steps)
        answer = named(label(""), "subTitle")
        box.addWidget(answer)
        hint = named(label(""), "muted")
        box.addWidget(hint)
        hint.hide()

        def solve():
            self.precision_index = precision.currentIndex()
            answer.clear()
            hint.hide()
            if not all(e.text().strip() for e in inputs.values()):
                steps.setText("Gib alle Werte ein, um den Lösungsweg zu sehen.")
                return
            try:
                values = {}
                conversions = []
                for name, edit in inputs.items():
                    raw = read_number(edit.text())
                    chosen = pickers[name].currentText()
                    base = native[name]
                    values[name] = convert(raw, chosen, base)
                    if chosen != base:
                        conversions.append(
                            f"{name}   {exact_text(raw)} {chosen} = {exact_text(values[name])} {base}"
                        )
                if fields and min(values.values()) <= 0:
                    steps.setText(
                        "Für diese Grundformel müssen alle Werte positiv sein."
                    )
                    return
                if fields and "z" in values and values["z"].denominator != 1:
                    steps.setText("Die Zähnezahl muss ganzzahlig sein.")
                    return
                if unit == "%" and values["m_feucht"] < values["m_darr"]:
                    steps.setText(
                        "Die Feuchtmasse muss mindestens der Darrmasse entsprechen."
                    )
                    return
                result = calculate(node, values)
                chosen = pickers[lhs].currentText()
                converted = convert(result, native[lhs], chosen)
                rendered, rounded = display(converted, precision.currentData())

                def replace(m):
                    if m[0] not in values:
                        return m[0]
                    v = values[m[0]]
                    return "(" + exact_text(v) + ")" if v < 0 else exact_text(v)

                formula = ast.unparse(node)
                sub = re.sub(r"\b\w+\b", replace, formula)
                lines = [
                    "Lösungsweg",
                    *conversions,
                    pretty(lhs + " = " + formula),
                    pretty(lhs + " = " + sub),
                ]
                if chosen != native[lhs]:
                    factor = convert(1, native[lhs], chosen)
                    lines.append(
                        f"Umrechnung   1 {native[lhs]} = {exact_text(factor)} {chosen}"
                    )
                steps.setText("\n".join(lines))
                answer.setText(
                    f"{lhs} {'≈' if rounded else '='} {rendered} {chosen}".rstrip()
                )
                if rounded:
                    count = precision.currentData()
                    hint.setText(
                        "Gerundet · "
                        + (
                            "maximal 10 Nachkommastellen"
                            if count is None
                            else f"{count} Nachkommastelle"
                            + ("n" if count != 1 else "")
                        )
                    )
                    hint.show()
            except ZeroDivisionError:
                steps.setText("Eine Division durch null ist nicht möglich.")
            except (ArithmeticError, ValueError):
                steps.setText("Eingabe und Wertebereich prüfen.")

        for edit in inputs.values():
            edit.textChanged.connect(solve)
        for combo in [*pickers.values(), *references.values(), precision]:
            combo.currentIndexChanged.connect(solve)
        solve()
        box.addStretch()
        self.area.setWidget(card)
        self.inputs = inputs
        self.answer = answer
        self.units = pickers
        self.references = references
        self.precision = precision
        self.rounding_hint = hint
        self.steps = steps

    def original(self, key, n):
        w = self.w
        w.navigate(0)
        w.query.clear()
        w.clear_filters()
        w.refresh()
        for bucket, rows in enumerate(w.buckets):
            for i, r in enumerate(rows):
                if r["doc"] == key:
                    w.select(bucket)
                    w.list.setCurrentRow(i)
                    w.goto_page(n)
                    return

    def remove(self, n):
        dlg, box = panel(self.w, "Screenshot und Formel entfernen?")
        box.addWidget(
            label("Das gespeicherte Bild und seine Formel werden aus Kambium gelöscht.")
        )
        actions(dlg, box, "Entfernen", True)
        if dlg.exec():
            with self.w.db:
                self.w.db.execute("delete from captures where id=?", (n,))
            self.load()

    def preview(self, n):
        row = self.w.db.execute(
            "select image from captures where id=?", (n,)
        ).fetchone()
        if not row:
            return
        image = QPixmap()
        image.loadFromData(row[0])
        dlg, box = panel(self.w, "Screenshot", 950)
        box.addWidget(ImagePane(image), 1)
        actions(dlg, box, "Zurück", cancel=False)
        dlg.exec()

    def paste(self):
        self.capture(QApplication.clipboard().image())

    def image_path(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = urls[0].toLocalFile()
            if path.lower().endswith((".png", ".jpg", ".jpeg")):
                return path

    def dragEnterEvent(self, e):
        if self.image_path(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        path = self.image_path(e)
        if path:
            e.setDropAction(Qt.CopyAction)
            e.accept()
            self.capture(QImage(path))
        else:
            e.ignore()

    def capture(self, image):
        if image.isNull():
            self.w.statusBar().showMessage(
                "Kopiere zuerst einen Screenshot als Bild oder ziehe eine PNG- oder JPEG-Datei hierher.",
                8000,
            )
            return
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        image.save(buf, "PNG")
        buf.close()
        import subprocess

        from quality import vision

        try:
            text = vision(bytes(data))
        except (OSError, subprocess.SubprocessError):
            text = ""
        dlg, box = panel(self.w, "Formel aus Screenshot", 970)
        box.addWidget(ImagePane(QPixmap.fromImage(image)), 1)
        box.addWidget(
            label(
                "Vergleiche die Erkennung mit dem Bild. Eine Formel pro Screenshot, z. B. A = l * b. Bild und Formel bleiben lokal."
            )
        )
        edit = QLineEdit()
        edit.setPlaceholderText("Formel eingeben · +  −  *  /  ^2  ^3  sqrt()  pi")
        box.addWidget(edit)
        tip = named(label(""), "muted")
        box.addWidget(tip)
        ok = actions(dlg, box, "Im Fachrechner speichern")

        def validate():
            try:
                lhs, node, names = parse(edit.text())
                tip.setText(f"Gesucht   {lhs}     ·     Gegeben   " + ", ".join(names))
                ok.setEnabled(True)
            except ValueError:
                ok.setEnabled(False)
                tip.setText(
                    "Bitte die Gleichung mit einer Zielgrösse links und Variablen rechts ergänzen."
                )

        edit.textChanged.connect(validate)
        edit.setText(next(candidates(text), ""))
        validate()
        if dlg.exec():
            lhs, node, _ = parse(edit.text())
            with self.w.db:
                key = self.w.db.execute(
                    "insert into captures(formula,image) values(?,?)",
                    (lhs + " = " + ast.unparse(node), bytes(data)),
                ).lastrowid
            self.query.clear()
            self.load()
            self.items.setCurrentRow(
                next(
                    i for i, r in enumerate(self.shown) if r[2] is None and r[3] == key
                )
            )
