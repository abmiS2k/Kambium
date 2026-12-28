import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from app import Window
from course_plan import propose, set_guide
from formulas import STARTERS, calculate, candidates, parse, scan
from library import connect, digest, ingest
from sample_pdf import Sample
from topics import plain_notes


class Math(unittest.TestCase):
    def test_starters(self):
        for _, formula, _, fields in STARTERS:
            lhs, node, names = parse(formula)
            self.assertEqual(len(fields), len(names))
            self.assertGreaterEqual(calculate(node, dict.fromkeys(names, 2)), 0)
        self.assertAlmostEqual(
            calculate(parse(STARTERS[3][1])[1], dict(m_feucht=112, m_darr=100)), 12
        )
        self.assertAlmostEqual(
            calculate(parse("v = π · D · n / 60000")[1], dict(D=300, n=4000)),
            62.83185307,
        )
        self.assertEqual(calculate(parse("d = √(a²+b²)")[1], dict(a=3, b=4)), 5)
        self.assertEqual(list(candidates("Volumen: V = l x b x h")), ["V = l * b * h"])

    def test_technical_notation(self):
        from formula_notation import pretty
        from formula_preview import bounds

        for sign in "×·⋅∙•∗✕✖⨯⋆＊":
            self.assertEqual(list(candidates(f"A = b{sign}h")), ["A = b * h"])
        for source, expected in [
            ("V = lxbxh", "V = l * b * h"),
            ("ΔT = T₂ − T₁", "ΔT = T_2 - T_1"),
            ("𝜎₁₂ ＝ F₁₂ ∕ A", "σ_12 = F_12 / A"),
            ("m = ρ\u202f⋅\u2009V", "m = ρ * V"),
            ("d = 2r", "d = 2 * r"),
            ("U = 2(a + b)", "U = 2 * (a + b)"),
            ("A = axb", "A = a * b"),
            ("U = 2πr", "U = 2 * pi * r"),
            ("A = πr²", "A = pi * r ** 2"),
            (r"v_{c} = \pi \cdot D \times n / 60000", "v_c = pi * D * n / 60000"),
            (r"d = \sqrt{a^{2}+b^{2}}", "d = sqrt(a ** 2 + b ** 2)"),
            ("F = x + x₁", "F = x + x_1"),
            ("F = m ₐ × a", "F = m_a * a"),
        ]:
            self.assertEqual(list(candidates(source)), [expected], source)
            self.assertEqual(list(candidates(pretty(expected))), [expected])
        lhs, node, names = parse("σ₁ = (F₁ − F1) / A")
        self.assertEqual((lhs, names), ("σ_1", ["F_1", "F1", "A"]))
        self.assertEqual(calculate(node, dict(F_1=60, F1=20, A=4)), 10)
        boxes = [(word, 0.1, 0.2, 0.4, 0.22) for word in "𝜎₁ = F₁ ⋅ α".split()]
        self.assertIsNotNone(bounds("σ_1 = F_1 * α", boxes))

    def test_untrusted(self):
        for bad in [
            "A = __import__('os')",
            "D = a.b",
            "V = a[1]",
            "A = a**999",
            "A = b + A",
            "F₁ = F_1 + a",
            "A = 2₁ × b",
            "A = b^{999}",
            "m = l; print(1)",
            "a=1e999*b",
            "v = lambda: x",
            "r = sqrt(a,b)",
        ]:
            with self.assertRaises(ValueError, msg=bad):
                parse(bad)
        with self.assertRaises(ZeroDivisionError):
            calculate(parse("d = l/b")[1], dict(l=1, b=0))

    def test_mathematical_candidates(self):
        for line in (
            "A = Attraktiv / Akzeptabel / Aktiv",
            "A = Akzeptiert / Attraktiv / Aktiv",
            "y = llx + Ay",
            "Um = W / m2K",
            "v = m / s",
            "A = Aktiv",
            "Name = Vorname + Nachname",
            "A = -abc",
        ):
            self.assertEqual(list(candidates(line)), [], line)
        for line in [row[1] for row in STARTERS] + [
            "GP = SAZ - FAZ",
            "Vorgabezeit = Rüstzeit + Ausführungszeit",
            "F = m * a",
            "A = π * r²",
            "F = x1 + x2",
        ]:
            self.assertTrue(list(candidates(line)), line)

    def test_notes(self):
        self.assertEqual(
            plain_notes("## **Holz**\n* *Text*\nA = l * b * h\n**Thema:** Holz"),
            "Holz\n• Text\nA = l * b * h\nThema: Holz",
        )


class Workbench(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.key = self.add("Skript.pdf", ["Tischplatte", "A = l * b"])

    def add(self, name, lines):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        with Sample() as pdf:
            for line in lines:
                pdf.new_page().insert_text((50, 80), line)
            pdf.save(path)
        ingest(self.root, path)
        return digest(path)

    def window(self):
        self.app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        return w

    def test_guide_and_location(self):
        guide = self.add("Uebersicht.pdf", ["L01 Tischplatte", "Q08 Fertigung"])
        key = self.add("Q08/Kurs.pdf", ["Plan"])
        set_guide(self.db, guide)
        results = {p.key: p for p in propose(self.db)}
        self.assertNotIn(guide, results)
        self.assertEqual(results[key].target, "Q08")
        self.assertFalse(results[key].checked)
        self.assertEqual(results[self.key].target, "L01")
        self.assertIn("Modulübersicht", results[self.key].reason)

    def test_analysis(self):
        with self.db:
            self.db.execute("delete from equations")
            self.db.execute(
                "update pages set notes='Formel: V = l * b * h' where number=1"
            )
        scan(self.root, None, None, lambda s: None, lambda: False, lambda *a: None)
        self.assertEqual(
            [
                r[0]
                for r in self.db.execute("select origin from equations order by number")
            ],
            ["KI-Vorschlag", "PDF"],
        )

    def test_calc_ui(self):
        w = self.window()
        w.links[5].click()
        c = w.calculator
        self.assertEqual(c.shown[0][2], self.key)
        c.inputs["l"].setText("2,5")
        c.inputs["b"].setText("3")
        self.assertEqual(c.answer.text(), "A = 7,5 m²")
        from kambium_ui import Form, ImagePane

        def check(dlg):
            dlg.push()
            self.app.processEvents()
            self.assertFalse(dlg.findChild(ImagePane).image.isNull())
            next(
                b
                for b in dlg.findChildren(QPushButton)
                if b.text() == "Zurück zur Formel"
            ).click()

        with patch.object(Form, "exec", check):
            c.original(self.key, 2)
        self.assertTrue(c.isVisible())
        self.assertEqual(c.answer.text(), "A = 7,5 m²")
        w.open_source(self.key, 2)
        self.assertEqual(w.row["number"], 2)
        self.assertGreaterEqual(w.image.pixmap().devicePixelRatio(), 2)
        w.query.setText("unauffindbar")
        QTest.qWait(350)
        self.assertIsNone(w.row)
        w.query.setText("Tischplatte")
        QTest.qWait(350)
        self.assertEqual(w.row["number"], 1)

    @patch("quality.vision", return_value="V = l * b * h")
    def test_screenshot(self, vision):
        w = self.window()
        w.navigate(5)
        image = QImage(160, 80, QImage.Format_RGB32)
        image.fill(Qt.white)
        QTimer.singleShot(
            100, lambda: w.forms[-1].findChild(QPushButton, "primary").click()
        )
        w.calculator.capture(image)
        self.assertEqual(list(w.calculator.inputs), ["l", "b", "h"])
        self.assertEqual(
            self.db.execute("select formula from captures").fetchone()[0],
            "V = l * b * h",
        )

    @patch("quality.vision", return_value="σ₁ = F₁ ∕ A")
    def test_screenshot_symbols(self, vision):
        from kambium_ui import Form, Picker
        from PySide6.QtWidgets import QLineEdit

        w = self.window()
        w.navigate(5)
        image = QImage(160, 80, QImage.Format_RGB32)
        image.fill(Qt.white)

        def confirm(dialog):
            edit = dialog.findChild(QLineEdit)
            self.assertEqual(edit.text(), "σ₁ = F₁ / A")
            picker = dialog.findChild(Picker)
            edit.setCursorPosition(len(edit.text()))
            picker.commit(picker.findData("₂"))
            self.assertEqual(edit.text(), "σ₁ = F₁ / A₂")
            return True

        with patch.object(Form, "exec", confirm):
            w.calculator.capture(image)
        self.assertEqual(list(w.calculator.inputs), ["F_1", "A_2"])

    def test_reject(self):
        with self.db:
            self.db.execute(
                "update review set kind='Stift',draft='Falsch' where number=1"
            )
        w = self.window()
        self.assertTrue(w.comment_pin.isVisible())
        QTimer.singleShot(
            90, lambda: w.forms[-1].findChild(QPushButton, "danger").click()
        )
        w.comment_pin.click()
        self.assertEqual(
            tuple(
                self.db.execute(
                    "select checked,draft,confirmed from review where number=1"
                ).fetchone()
            ),
            (1, "", ""),
        )

    def test_scroll(self):
        w = self.window()
        bar = w.view.verticalScrollBar()
        bar.setRange(0, 600)
        event = QWheelEvent(
            QPointF(10, 10),
            QPointF(10, 10),
            QPoint(),
            QPoint(0, -120),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(w.view.viewport(), event)
        self.assertTrue(hasattr(bar, "_glide"))
        QTest.qWait(200)
        self.assertGreater(bar.value(), 0)

    def test_units_rounding(self):
        w = self.window()
        w.navigate(5)
        c = w.calculator
        c.query.setText("Plattenfläche")
        c.units["l"].setCurrentText("mm")
        c.units["b"].setCurrentText("cm")
        c.inputs["l"].setText("1’250")
        c.inputs["b"].setText("60")
        c.precision.setCurrentText("1")
        self.assertEqual(c.answer.text(), "A ≈ 0,8 m²")
        self.assertFalse(c.rounding_hint.isHidden())
        c.precision.setCurrentText("2")
        self.assertEqual(c.answer.text(), "A = 0,75 m²")
        self.assertTrue(c.rounding_hint.isHidden())
        c.units["A"].setCurrentText("cm²")
        self.assertEqual(c.answer.text(), "A = 7500,00 cm²")

    def test_pdf_units(self):
        w = self.window()
        w.navigate(5)
        c = w.calculator
        for name, unit in [("l", "mm"), ("b", "cm"), ("A", "cm²")]:
            c.units[name].setCurrentText(unit)
        c.inputs["l"].setText("1200")
        c.inputs["b"].setText("50")
        self.assertEqual(c.answer.text(), "A = 6000 cm²")

    def test_precision(self):
        from units import convert, display, read_number

        self.assertEqual(display(read_number("-1,005"), 2), ("-1,01", True))
        self.assertEqual(display(read_number("2,5"), 0), ("3", True))
        self.assertEqual(display(convert(1, "Zoll", "mm"), 2), ("25,40", False))
        self.assertEqual(convert(1, "m³", "l"), 1000)
        with self.assertRaises(ValueError):
            convert(1, "cm", "cm²")

    def test_old_index_and_scope(self):
        with self.db:
            self.db.execute("drop table formula_migrations")
            self.db.execute(
                "insert into equations values(?,1,'A = Attraktiv / Akzeptabel / Aktiv','PDF')",
                (self.key,),
            )
            self.db.execute(
                "insert into equations values(?,1,'A = Akzeptiert / Attraktiv / Aktiv','KI-Vorschlag')",
                (self.key,),
            )
            self.db.execute("update pages set notes='Test',model='test' where number=1")
        w = self.window()
        self.assertEqual(
            [r[0] for r in w.db.execute("select formula from equations")], ["A = l * b"]
        )
        self.assertTrue(w.read_analysis.isVisible())
        self.assertGreaterEqual(w.read_analysis.x() - w.source.geometry().right(), 12)
        w.navigate(2)
        w.flow.custom()
        w.flow.choices.button(0).click()
        self.assertEqual(w.flow.summary[2].text(), "0")
        w.flow.choices.button(1).click()
        self.assertEqual(w.flow.summary[2].text(), "1")
        self.assertIn("1 offen", w.flow.summary[0].text())

    def test_schedule_and_excerpt(self):
        from kambium_ui import Picker

        self.add(
            "L07_Skript.pdf",
            ["GP = SAZ - FAZ", "Vorgabezeit = Rüstzeit + Ausführungszeit"],
        )
        w = self.window()
        w.navigate(5)
        c = w.calculator
        c.query.setText("Gesamtpuffer")
        self.assertEqual(c.items.item(0).text(), "Gesamtpuffer\nGP = SAZ - FAZ")
        c.query.setText("Vorgabezeit")
        self.assertNotIn("pdf", c.items.item(0).text())
        self.assertEqual(len(c.area.widget().findChildren(Picker)), 4)
        c.inputs["Rüstzeit"].setText("60")
        c.units["Rüstzeit"].setCurrentText("s")
        c.inputs["Ausführungszeit"].setText("120")
        self.assertEqual(c.answer.text(), "Vorgabezeit = 121 min")
        self.assertIn("60 s = 1 min", c.steps.text())
        c.units["Vorgabezeit"].setCurrentText("s")
        self.assertEqual(c.answer.text(), "Vorgabezeit = 7260 s")
        c.units["Vorgabezeit"].setCurrentText("h")
        c.precision.setCurrentText("2")
        self.assertEqual(c.answer.text(), "Vorgabezeit ≈ 2,02 h")
        QTest.qWait(250)
        self.assertFalse(c.snippet.pixmap().isNull())
        self.assertGreater(c.snippet.pixmap().width(), c.snippet.pixmap().height())

    def test_unknown_units_required(self):
        self.add("Addition.pdf", ["X = a + b"])
        w = self.window()
        w.navigate(5)
        c = w.calculator
        c.query.setText("Addition.pdf")
        c.inputs["a"].setText("60")
        c.inputs["b"].setText("120")
        self.assertEqual(c.answer.text(), "")
        c.units["a"].setCurrentText("s")
        c.units["b"].setCurrentText("min")
        self.assertEqual(c.answer.text(), "")
        c.units["X"].setCurrentText("min")
        self.assertEqual(c.answer.text(), "X = 121 min")
        c.units["b"].setCurrentText("m")
        self.assertEqual(c.answer.text(), "")
        c.units["b"].setCurrentText("s")
        c.units["X"].setCurrentText("kg")
        self.assertEqual(c.answer.text(), "")
        c.units["X"].setCurrentText("s")
        c.units["a"].setCurrentIndex(0)
        self.assertEqual(c.answer.text(), "")

    def test_derived_units(self):
        from units import UnitError, calculation_units, convert

        with self.assertRaises(ValueError):
            convert(60, "", "")
        for formula, values, result, expected in [
            ("v = l / t", [(1200, "mm"), (2, "s")], "m/min", 36),
            ("F = p * A", [(2, "N/mm²"), (3, "cm²")], "N", 600),
            ("d = sqrt(x**2 + y**2)", [(3, "m"), (400, "cm")], "mm", 5000),
            ("Q = a * b", [(1200, "mm"), (50, "cm")], "cm²", 6000),
        ]:
            lhs, node, names = parse(formula)
            selected = {k: unit for k, (_, unit) in zip(names, values)}
            bases = calculation_units(lhs, node, {**selected, lhs: result})
            inputs = {
                name: convert(v, u, bases[name]) for name, (v, u) in zip(names, values)
            }
            self.assertEqual(
                convert(calculate(node, inputs), bases[lhs], result), expected
            )
            with self.assertRaises(UnitError):
                calculation_units(lhs, node, {**selected, lhs: "kg"})
