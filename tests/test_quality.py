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

    def flow(self):
        self.app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        w.navigate(2)
        w.flow.custom()
        return w.flow

    def test_graphics_only(self):
        f = self.flow()
        f.next.click()
        f.controls["ai"].click()
        f.controls["graphics"].click()
        self.assertFalse(f.controls["describe"].isHidden())
        f.next.click()
        self.assertEqual(f.jobs, ["Grafik-OCR"])
        f.next.click()
        self.assertTrue(f.w.job.wait(10000))
        self.app.processEvents()
        self.assertIn("Grafikanalyse beendet", f.message)

    def test_single_review(self):
        with self.db:
            self.db.execute("delete from review")
        f = self.flow()
        f.next.click()
        f.controls["ai"].click()
        self.assertFalse(f.next.isEnabled())
        f.controls["check"].click()
        f.next.click()
        self.assertEqual(f.jobs, ["Seiten prüfen"])
        f.next.click()
        self.assertTrue(f.w.job.wait(10000))
        self.app.processEvents()
        self.assertEqual(f.step, 3)
        self.assertEqual(
            [r[0] for r in self.db.execute("select number from review")], [1]
        )
        f.history()
        self.assertTrue(f.w.history.count())

    def test_scope_and_consent(self):
        f = self.flow()
        f.choices.button(1).click()
        f.next.click()
        self.assertNotIn("ink", f.controls)
        f.methods.button(1).click()
        with patch.object(f.w, "cloud") as connect_account:
            f.next.click()
            connect_account.assert_called_once()
        f.w.cloud_path = ""
        f.connected(("Test", {"a": ("A", True), "b": ("B", False)}))
        self.assertFalse(f.next.isEnabled())
        f.consent.click()
        self.assertTrue(f.next.isEnabled())
        f.parallel.click()
        self.assertFalse(f.next.isEnabled())
        f.consent.click()
        f.images.click()
        self.assertFalse(f.next.isEnabled())
        f.consent.click()
        f.picker.setCurrentIndex(1)
        self.assertFalse(
            f.images.isEnabled() or f.images.isChecked() or f.next.isEnabled()
        )
        with patch("analysis_flow.analyze_cloud", return_value="OK") as run:
            f.consent.click()
            f.next.click()
            self.assertTrue(f.w.job.wait(5000))
            self.app.processEvents()
            self.assertFalse(run.call_args.kwargs["parallel"])
            self.assertEqual(
                run.call_args.args[1:7], (self.key, None, "Test", "b", False, True)
            )

    def test_library_options(self):
        f = self.flow()
        f.choices.button(2).click()
        f.next.click()
        f.controls["index"].click()
        f.next.click()
        self.assertIsNone(f.key)
        self.assertIsNone(f.number)
        self.assertEqual(f.jobs, ["Inhalte erschliessen", "Suchindex erneuern"])
        with patch.object(f.w, "begin_batch") as begin:
            with self.db:
                self.db.execute("update pages set notes='Entwurf'")
            f.next.click()
            begin.assert_not_called()
            self.assertEqual(f.step, 0)

    def test_skip_saved(self):
        with self.db:
            self.db.execute("update pages set notes='Entwurf'")
        f = self.flow()
        f.next.click()
        f.next.click()
        self.assertFalse(f.next.isEnabled())
        f.show_step(1)
        f.controls["missing"].click()
        f.next.click()
        self.assertTrue(f.next.isEnabled())
        self.assertEqual((f.key, f.number), (self.key, 1))

    def test_compare_in_reader(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QPlainTextEdit

        from kambium_ui import ImagePane

        self.app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.resize(1050, 675)
        w.show()
        checks = []

        def inspect():
            form = w.forms[-1]
            try:
                pane = form.findChild(ImagePane)
                width = pane.display.width()
                pane.zoom(1.25)
                checks.append(
                    (
                        form.window() == w,
                        not pane.image.isNull(),
                        pane.display.width() > width,
                    )
                )
                edit = next(
                    field
                    for field in form.findChildren(QPlainTextEdit)
                    if not field.isReadOnly()
                )
                edit.setPlainText("Fugenleim")
            finally:
                form.accept()

        QTimer.singleShot(60, inspect)
        w.edit_review()
        self.assertEqual(checks, [(True, True, True)])
        self.assertFalse(w.forms)
        self.assertTrue(search(self.db, "Fugenleim")[2])
