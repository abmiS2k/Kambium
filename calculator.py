"""Single-window technical calculator. Source expressions are never executed."""

import ast
import re
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QListWidget,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from formula_notation import GREEK, pretty
from formula_preview import excerpt
from formulas import STARTERS, calculate, candidates, parse
from kambium_ui import (
    Field,
    Fields,
    FormulaRow,
    ImagePane,
    Picker,
    ScrollPage,
    actions,
    btn,
    card_body,
    label,
    named,
    page,
    panel,
    records,
    search_input,
    text_input,
)
from units import (
    UNITS,
    UnitError,
    calculation_units,
    convert,
    display,
    exact_text,
    read_number,
)


KNOWN = {expr: (name, unit, fields) for name, expr, unit, fields in STARTERS}
SCHEDULE = {
    "GP": "Gesamtpuffer",
    "FAZ": "Frühester Anfangszeitpunkt",
    "FEZ": "Frühester Endzeitpunkt",
    "SAZ": "Spätester Anfangszeitpunkt",
    "SEZ": "Spätester Endzeitpunkt",
    "D": "Dauer",
}


def title_for(expr):
    if expr in KNOWN:
        return KNOWN[expr][0]
    name = expr.partition("=")[0].strip()
    if name in SCHEDULE and name != "D":
        return SCHEDULE[name]
    if len(name) > 3 and not name.isupper() and "_" not in name:
        return name[0].upper() + name[1:].replace("_", " ")
    try:
        _, node, _ = parse(expr)
    except ValueError:
        return f"{pretty(name)} berechnen"
    if isinstance(node, ast.BinOp):
        operation = {
            ast.Add: "Summe",
            ast.Sub: "Differenz",
            ast.Mult: "Produkt",
            ast.Div: "Quotient",
            ast.Pow: "Potenz",
        }[type(node.op)]
        return f"{operation} für {pretty(name)}"
    return f"{pretty(name)} berechnen"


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
        self.query = search_input("Formel oder Quelle suchen …", compact=True)
        left.addWidget(self.query)
        self.items = records("records")
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setWordWrap(True)
        self.items.setResizeMode(QListWidget.Adjust)
        self.items.setItemDelegate(FormulaRow(self.items))
        left.addWidget(self.items, 1)
        left.addWidget(
            named(
                label(
                    "PDFs zuerst · Bestehende Unterlagen unter Analyse → Formeln erfassen einlesen. Screenshots hier ablegen oder aus der Zwischenablage einfügen."
                ),
                "muted",
            )
        )
        panel_frame, container = card_body(compact=True)
        self.area = ScrollPage("calculation")
        self.area.viewport().setAutoFillBackground(False)
        container.addWidget(self.area)
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.show_excerpt)
        self.area.setWidgetResizable(True)
        row.addWidget(panel_frame, 3)
        self.items.currentRowChanged.connect(self.select)
        self.query.textChanged.connect(self.filter)
        self.records = []
        self.catalog = []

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
        self.catalog = [(title_for(r[1]), pretty(r[1])) for r in self.records]
        self.filter()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, "source_pixmap", None) is not None:
            self.fit_excerpt()

    def eventFilter(self, obj, event):
        if (
            event.type() == QEvent.Resize
            and obj is getattr(self, "snippet", None)
            and self.source_pixmap is not None
        ):
            self.fit_excerpt()
        return super().eventFilter(obj, event)

    def fit_excerpt(self):
        width = max(1, self.snippet.contentsRect().width() - 2)
        pix = self.source_pixmap.scaled(
            width * 2, 420, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        pix.setDevicePixelRatio(2)
        self.snippet.setFixedHeight(int(pix.deviceIndependentSize().height()) + 8)
        self.snippet.setPixmap(pix)

    def show_excerpt(self):
        key, n, expr = self.preview_source
        try:
            image = excerpt(self.w.root, self.w.db, key, n, expr)
            if image is not None and min(image.size) > 0:
                pix = QPixmap.fromImage(
                    QImage(
                        image.tobytes(),
                        image.width,
                        image.height,
                        image.width * 3,
                        QImage.Format_RGB888,
                    ).copy()
                )
                self.source_pixmap = pix
                self.fit_excerpt()
                return
        except (OSError, ValueError, RuntimeError, TypeError, IndexError):
            pass
        self.snippet.setText(
            "Kein eindeutiger Ausschnitt verfügbar. Prüfe die Originalseite."
        )

    def filter(self):
        self.source_pixmap = None
        self.preview_timer.stop()
        word = self.query.text().casefold().strip()
        self.shown = []
        labels = []
        for r, (title, formula) in zip(self.records, self.catalog, strict=True):
            if word in " ".join((r[0], r[1], title, formula)).casefold():
                self.shown.append(r)
                labels.append(title + "\n" + formula)
        self.items.blockSignals(True)
        self.items.clear()
        self.items.addItems(labels)
        for index, record in enumerate(self.shown):
            self.items.item(index).setToolTip(record[0])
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
        self.source_pixmap = None
        self.preview_timer.stop()
        lhs, node, names = parse(expr)
        if expr in KNOWN:
            _, unit, fields = KNOWN[expr]
        timed = all(
            name in SCHEDULE or name.casefold().endswith(("zeit", "dauer"))
            for name in [lhs, *names]
        )
        card = QWidget()
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 10, 16, 10)
        box.setSpacing(10)
        box.addWidget(named(label(title_for(expr)), "flowTitle"))
        box.addWidget(named(label(pretty(expr)), "subTitle"))
        self.snippet = None
        if n:
            actions_row = QHBoxLayout()
            if key:
                source, _, path = title.partition(" · ")
                caption = named(label(source + " · " + Path(path).name), "muted")
                caption.setToolTip(title)
                box.addWidget(caption)
                self.snippet = named(label("Ausschnitt wird geladen …"), "muted")
                self.snippet.setAlignment(Qt.AlignCenter)
                self.snippet.setMinimumHeight(40)
                self.snippet.installEventFilter(self)
                self.snippet.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                box.addWidget(self.snippet)
                self.preview_source = key, n, expr
                self.preview_timer.start(90)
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
        if not fields and not timed:
            box.addWidget(
                named(
                    label(
                        "Einheiten für alle Grössen wählen. Die Rechnung verwendet SI-Basiseinheiten. Prüfe fest eingebaute Faktoren im Original."
                    ),
                    "muted",
                )
            )
        box.addWidget(named(label("Gegeben"), "flowTitle"))
        inputs = {}
        native = {}
        pickers = {}

        def unit_picker(name, base):
            if timed and not fields:
                base = "min"
            native[name] = base
            picker = Picker()
            picker.setAccessibleName(f"{name} · Einheit")
            if base:
                picker.addItems(list(UNITS[base]))
                picker.setCurrentText(base)
            else:
                picker.addItem("Einheit …")
                picker.addItems(list(UNITS))
            picker.setEnabled(picker.count() > 1)
            picker.setMinimumWidth(112)
            pickers[name] = picker
            return picker

        for j, name in enumerate(names):
            edit = text_input(hint="Wert")
            edit.setAccessibleName(name)
            caption, base = SCHEDULE.get(name, "") if timed else "", ""
            if fields:
                caption, _, base = fields[j].partition(" (")
                base = base.rstrip(")") or "Stück"
            value = Field(pretty(name) + ("   ·   " + caption if caption else ""), edit)
            unit_field = Field("Einheit", unit_picker(name, base))
            unit_field.control.setAccessibleName(f"{name} · Einheit")
            box.addLayout(Fields(value, unit_field))
            inputs[name] = edit

        target = QHBoxLayout()
        target.addWidget(named(label("Gesucht    " + pretty(lhs)), "flowTitle"), 1)
        target.addWidget(unit_picker(lhs, unit))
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
            selected = {name: p.currentText() for name, p in pickers.items()}
            try:
                bases = native if fields else calculation_units(lhs, node, selected)
            except UnitError as exc:
                steps.setText(str(exc))
                return
            if not all(e.text().strip() for e in inputs.values()):
                steps.setText("Gib alle Werte ein, um den Lösungsweg zu sehen.")
                return
            try:
                values = {}
                conversions = []
                for name, edit in inputs.items():
                    raw = read_number(edit.text())
                    chosen = pickers[name].currentText()
                    base = bases[name]
                    values[name] = convert(raw, chosen, base)
                    if chosen != base:
                        conversions.append(
                            f"{pretty(name)}   {exact_text(raw)} {chosen} = {exact_text(values[name])} {base}"
                        )
                if fields and min(values.values()) <= 0:
                    steps.setText(
                        "Für diese Grundformel müssen alle Werte positiv sein."
                    )
                    return
                if fields and "z" in values and values["z"].denominator != 1:
                    steps.setText("Die Zähnezahl muss ganzzahlig sein.")
                    return
                if fields and unit == "%" and values["m_feucht"] < values["m_darr"]:
                    steps.setText(
                        "Die Feuchtmasse muss mindestens der Darrmasse entsprechen."
                    )
                    return
                result = calculate(node, values)
                chosen = pickers[lhs].currentText()
                converted = convert(result, bases[lhs], chosen)
                rendered, rounded = display(converted, precision.currentData())

                def replace(m):
                    if m[0] not in values:
                        return m[0]
                    v = values[m[0]]
                    shown = exact_text(v) + " " + bases[m[0]]
                    return "(" + shown + ")" if v < 0 or "**" in formula else shown

                formula = ast.unparse(node)
                sub = re.sub(r"\b\w+\b", replace, formula)
                lines = [
                    "Lösungsweg",
                    *conversions,
                    pretty(lhs + " = " + sub),
                ]
                if chosen != bases[lhs]:
                    factor = convert(1, bases[lhs], chosen)
                    lines.append(
                        f"Umrechnung   1 {bases[lhs]} = {exact_text(factor)} {chosen}"
                    )
                steps.setText("\n".join(lines))
                answer.setText(
                    f"{pretty(lhs)} {'≈' if rounded else '='} {rendered} {chosen}".rstrip()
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
        for combo in [*pickers.values(), precision]:
            combo.currentIndexChanged.connect(solve)
        solve()
        box.addStretch()
        self.area.setWidget(card)
        card.setAutoFillBackground(False)
        self.inputs = inputs
        self.answer = answer
        self.units = pickers
        self.precision = precision
        self.rounding_hint = hint
        self.steps = steps

    def original(self, key, n):
        from fast_analysis import original

        dlg, box = panel(self.w, f"Formelquelle · PDF-Seite {n}", 1150)
        try:
            with original(self.w.root, self.w.db, key, True) as doc:
                pix = QPixmap()
                if not pix.loadFromData(doc[n - 1].png(3200)):
                    raise ValueError
            pane = ImagePane(pix)
            pane.setMinimumHeight(340)
            box.addWidget(pane, 1)
        except (OSError, ValueError, RuntimeError, IndexError):
            box.addWidget(
                label("Original fehlt oder wurde geändert. Bitte Bestand prüfen.")
            )
        actions(dlg, box, "Zurück zur Formel", cancel=False)
        dlg.exec()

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
        row = QHBoxLayout()
        edit = text_input(hint="Formel eingeben, z. B. σ₁ = F₁ / A oder v_c = π · D · n / 60000")
        row.addWidget(edit, 1)
        symbols = Picker()
        symbols.addItem("Zeichen einfügen")
        for char in "·×÷−²³√₀₁₂₃₄₅₆₇₈₉_":
            symbols.addItem(char, "√(" if char == "√" else char)
        for name, char in GREEK.items():
            symbols.addItem(f"{char}  {name}", char)
            symbols.addItem(f"{char.upper()}  {name.title()}", char.upper())

        def insert_symbol(index):
            if index:
                edit.insert(symbols.itemData(index))
                symbols.setCurrentIndex(0)
                edit.setFocus()

        symbols.activated.connect(insert_symbol)
        row.addWidget(symbols)
        box.addLayout(row)
        tip = named(label(""), "muted")
        box.addWidget(tip)
        ok = actions(dlg, box, "Im Fachrechner speichern")

        def validate():
            try:
                lhs, node, names = parse(edit.text())
                tip.setText(pretty(f"Gesucht   {lhs}     ·     Gegeben   " + ", ".join(names)))
                ok.setEnabled(True)
            except ValueError:
                ok.setEnabled(False)
                tip.setText(
                    "Bitte die Gleichung mit einer Zielgrösse links und Variablen rechts ergänzen."
                )

        edit.textChanged.connect(validate)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        # Keep a failed single-line OCR attempt editable alongside the original.
        fallback = lines[0] if len(lines) == 1 and len(lines[0]) <= 180 else ""
        edit.setText(next((pretty(expr) for expr in candidates(text)), fallback))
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
