import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import QApplication, Window
from library import connect, digest, ingest, search
from quality import backfill, confirm, transcribe
from sample_pdf import Sample


class Quality(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "db"
        self.file = Path(tmp.name) / "sample.pdf"
        with Sample() as d:
            p = d.new_page()
            p.insert_text(
                (45, 100), "Ein Werkvertrag ist ein Vertrag zwischen zwei Parteien."
            )
            p.add_ink_annot([[(30, 150), (40, 160), (45, 135), (50, 150)]])
            d.new_page()
            d.save(self.file)
        self.key = digest(self.file)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        with patch("quality.vision", return_value="Leimfuge") as vision:
            ingest(self.root, self.file)
            self.assertTrue(vision.call_args.args[0].startswith(b"\x89PNG"))

    def test_review_and_search(self):
        r = self.db.execute("select * from review order by number").fetchall()
        self.assertEqual(r[0]["kind"], "Stift")
        self.assertIn("Kein Text", r[1]["warning"])
        self.assertFalse(search(self.db, "Leimfuge")[2])
        confirm(self.db, self.key, 1, "Leimfuge")
        self.assertTrue(search(self.db, "Leimfuge")[2])
        confirm(self.db, self.key, 1, "Buchenholz")
        self.assertFalse(search(self.db, "Leimfuge")[2])
        self.assertTrue(search(self.db, "Werkvertrag Buchenholz")[2])
        self.assertEqual(digest(self.file), self.key)

    def test_existing(self):
        confirm(self.db, self.key, 1, "Bestätigt")
        with self.db:
            self.db.execute("delete from review where number=2")
        self.assertIn("pausiert", backfill(self.root, print, lambda: True))
        self.assertIn(
            "Neu geprüft · 1", backfill(self.root, lambda m: None, lambda: False)
        )
        self.assertTrue(search(self.db, "Bestätigt")[2])
        with self.db:
            self.db.execute("delete from documents")
        self.assertFalse(self.db.execute("select 1 from review").fetchone())

    def test_ollama(self):
        with patch(
            "analysis_local.request",
            side_effect=[{"capabilities": ["vision"]}, {"response": "Schublade"}],
        ) as request:
            transcribe(self.root, self.key, 2, "demo", lambda m: None)
            self.assertTrue(request.call_args.args[1]["images"])
        self.assertFalse(search(self.db, "Schublade")[2])
        with (
            patch("analysis_local.request", return_value={"remote_host": "remote"}),
            self.assertRaises(ValueError),
        ):
            transcribe(self.root, self.key, 1, "demo", print)

    def test_filter(self):
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.review_filter.setCurrentIndex(1)
        self.assertEqual(w.matches[self.key], [1, 2])
        w.review_filter.setCurrentIndex(2)
        self.assertEqual(w.matches[self.key], [1])
        self.assertIn("Leimfuge", w.notes.toPlainText())
        app.processEvents()

    def test_clear_and_reindex(self):
        from structure import remove_entries

        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.query.setText("Werkvertrag")
        w.refresh()
        self.assertEqual(w.matches[self.key], [1])
        w.query.clear()
        self.assertFalse(w.words)
        self.assertTrue(w.hit_pages.isHidden())
        remove_entries(self.db, [self.key])
        w.reload()
        self.assertFalse(w.page_rows)
        with patch("quality.vision", return_value=""):
            ingest(self.root, self.file)
        w.reload()
        self.assertEqual(set(w.page_rows), {1, 2})
        app.processEvents()
