import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from analysis_local import analyze
from course_plan import apply_plan, normalize, propose
from library import connect, digest, ingest
from sample_pdf import Sample
from structure import assign, folders, remove_entries
from topics import split_topic


class Courses(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)

    def add(self, name, body="Inhalt", count=1, standard=False):
        path = self.root / name
        with Sample() as d:
            for n in range(count):
                d.new_page().insert_text((40, 60), f"{body} {n} {name[:3]}")
            d.save(path)
        ingest(self.root, path, standard=standard)
        return digest(path)

    def test_empty_keeps_previous_analysis(self):
        key = self.add("L01.pdf", count=2)
        with patch(
            "analysis_local.request",
            side_effect=[{}, {"response": "Holz\nThema: Montage"}, {"response": " "}],
        ):
            analyze(self.root, key, "demo")
        with patch(
            "analysis_local.request",
            side_effect=[{}, {"response": "Thema: -"}, {"response": "Brett"}],
        ):
            report = analyze(self.root, key, "neu", missing=False)
        self.assertIn("L01.pdf · S. 1", report)
        self.assertEqual(
            [
                tuple(r)
                for r in self.db.execute(
                    "select notes,model from pages order by number"
                )
            ],
            [("Holz", "demo"), ("Brett", "neu")],
        )
        self.assertEqual(
            self.db.execute("select topic from page_topics").fetchone()[0], "Montage"
        )

    def test_course_lifecycle(self):
        key = self.add("L01_010_Skript.pdf", count=3)
        plan = propose(self.db)
        self.assertEqual(plan[0].target, "L01")
        self.assertEqual(apply_plan(self.db, plan), 1)
        with patch(
            "analysis_local.request",
            side_effect=[
                {},
                {"response": "Holz\nThema: Klebstoffe"},
                {"response": "Brett\nThema: Klebstoffe"},
                {"response": "Baum\nThema: Holzkunde"},
            ],
        ) as model:
            analyze(self.root, key, "demo")
            self.assertIn("Thema:", model.call_args.args[1]["system"])
        self.assertEqual(
            self.db.execute(
                "select count(*) from pages where pages match 'Klebstoffe'"
            ).fetchone()[0],
            0,
        )
        plan = propose(self.db)
        self.assertEqual(plan[0].target, "L01/Klebstoffe")
        self.assertEqual(apply_plan(self.db, plan), 1)
        self.assertEqual(folders(self.db), ["L01", "L01/Klebstoffe"])
        self.assertEqual(propose(self.db), [])
        self.assertEqual(digest(self.root / "L01_010_Skript.pdf"), key)
        remove_entries(self.db, [key])
        self.assertFalse(self.db.execute("select * from page_topics").fetchall())

    def test_legacy_and_protection(self):
        key = self.add("C01_010.pdf")
        with self.db:
            self.db.execute(
                "update pages set notes='Persönliche Kompetenzentwicklung' where doc=?",
                (key,),
            )
        self.add("Q08_Qualitätsüberwachung.pdf")
        self.add("SIA_241_2025.pdf", standard=True)
        assign(self.db, self.add("X01.pdf"), "Persönlich")
        plan = propose(self.db)
        self.assertEqual(
            [p.target for p in plan],
            ["C01/Kompetenzentwicklung", "Q08/Qualitätssicherung"],
        )
        self.assertEqual(folders(self.db), ["Persönlich"])
        self.assertIsNone(propose(self.db, lambda: True))
        assign(self.db, plan[-1].key, "Eigen")
        with self.assertRaises(ValueError):
            apply_plan(self.db, plan)
        self.assertNotIn("C01", folders(self.db))

    def test_uncertain(self):
        self.add("L01_Q08.pdf")
        self.add("Skript.pdf", body="Modul C01")
        self.add("Demo.pdf")
        plan = propose(self.db)
        self.assertFalse(any(p.checked for p in plan))
        self.assertEqual(sorted(p.target for p in plan), ["", "", "C01"])
        for path in ("A01/..", "/B01", "X01//A", "A01/../A", "Z01/./B", "123/abc"):
            with self.assertRaises(ValueError):
                normalize(path)
        self.assertEqual(split_topic("Holz\nThema: ../../Test"), ("Holz", None))

    def test_preview(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLineEdit, QPushButton, QTableView

        from app import QApplication
        from course_dialog import review

        self.app = QApplication.instance() or QApplication([])
        self.add("Demo.pdf")
        plan = propose(self.db)

        from app import Window

        win = Window(self.root)
        self.addCleanup(win.close)
        win.show()

        def edit():
            dialog = win.forms[-1]
            try:
                dialog.findChild(QTableView).selectRow(0)
                next(
                    b
                    for b in dialog.findChildren(QLineEdit)
                    if b.placeholderText().startswith("Modul/")
                ).setText("c01/Team")
                next(
                    b
                    for b in dialog.findChildren(QPushButton)
                    if b.text() == "Ziel setzen"
                ).click()
                dialog.findChild(QPushButton, "primary").click()
            finally:
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(50, edit)
        self.assertTrue(review(win, plan))
        self.assertEqual(plan[0].target, "C01/Team")
        self.assertEqual(apply_plan(self.db, plan), 1)

    def test_mixed_topics_and_multiple_targets(self):
        from course_dialog import Review

        key = self.add("L01_Mix.pdf", count=2)
        self.add("Z02_Q08.pdf")
        with self.db:
            self.db.execute(
                "update pages set notes=case number when 1 then 'Klebstoffe' else 'Montage' end where doc=?",
                (key,),
            )
        plan = propose(self.db)
        self.assertEqual(plan[0].target, "L01")
        self.assertFalse(any(item.checked for item in plan))
        model = Review(plan)
        model.edit([0, 1], "L01/Grundlagen")
        self.assertEqual(model.selected, 2)
        self.assertEqual(apply_plan(self.db, plan), 2)
        self.assertEqual(propose(self.db), [])
