import tempfile
import unittest
from pathlib import Path

import test_core

import draft_management as drafts
import hermes_library as lib
from batch_metrics import remaining
from retrieval import page_index
from storage_upgrade import LEGACY, prepare


class Management(unittest.TestCase):
    def test_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Kambium" / "Bibliothek"
            old = Path(tmp) / LEGACY
            old.mkdir()
            (old / "library.sqlite").write_bytes(b"db")
            (root.parent / "ChatGPT").mkdir(parents=True)
            prepare(root)
            prepare(root)
            self.assertTrue((root.parent / "ChatGPT").exists())
            self.assertEqual((root / "library.sqlite").read_bytes(), b"db")
            self.assertFalse(old.exists())
            old.mkdir()
            (old / "library.sqlite").write_bytes(b"other")
            with self.assertRaises(ValueError):
                prepare(root)
            self.assertEqual((root / "library.sqlite").read_bytes(), b"db")

    def test_eta(self):
        self.assertEqual(remaining(3661), "1 h 2 min")
        self.assertEqual(remaining(5400), "1 h 30 min")

    def test_filter(self):
        test_core.Core.setUp(self)
        page_index(self.db)
        doc = self.db.execute("select id from documents").fetchone()[0]
        for i, m in enumerate(["Q", "B"], 1):
            lib.save(
                self.db,
                f"{doc}:{i}",
                "Klebstoffe im Entwurf",
                [],
                model="Rapid-MLX · " + m,
                audit=("A", 1, "open"),
            )
        chosen = drafts.select(self.db, "Q", "Kleb")
        self.assertEqual(len(chosen), 1)
        drafts.remove(self.db, chosen)
        self.assertEqual([r["model"] for r in drafts.select(self.db)], ["B"])
        self.assertEqual(lib.stats(self.db)["remaining"], 1)
        self.assertEqual(
            self.db.execute("select count(*) from run_results").fetchone()[0], 2
        )
        self.assertTrue(lib.page(self.db, doc + ":1")["body"])
        with self.assertRaises(ValueError):
            drafts.remove(self.db, chosen)

    def test_model_screen(self):
        from unittest.mock import patch

        from PySide6.QtWidgets import QPushButton

        from app import QApplication, Window
        from hermes_workspace import results
        from kambium_ui import Form, Picker

        test_core.Core.setUp(self)
        page_index(self.db)
        doc = self.db.execute("select id from documents").fetchone()[0]
        for n, model in enumerate(("Q", "X"), 1):
            lib.save(self.db, f"{doc}:{n}", "Beispiel eines Entwurfs", [], model=model)
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.resize(1024, 640)
        w.show()

        def inspect(form):
            form.push()
            app.processEvents()
            self.assertEqual(form.horizontalScrollBar().maximum(), 0)
            if form.accessibleName() == "Analysen entfernen?":
                form.accept()
                return form.result_code
            picker = form.findChild(Picker)
            button = next(
                b
                for b in form.findChildren(QPushButton)
                if b.text() == "Gefilterte entfernen"
            )
            self.assertFalse(button.isEnabled())
            picker.setCurrentIndex(picker.findData("Q"))
            self.assertTrue(button.isEnabled())
            button.click()
            form.reject()

        with patch.object(Form, "exec", inspect):
            results(w)
        self.assertEqual([r["model"] for r in drafts.select(self.db)], ["X"])
