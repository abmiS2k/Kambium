import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import QApplication, Window
from imports import import_batch
from performance import Metrics, duration
from sample_pdf import Sample


class Reader(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "store"
        self.path = Path(tmp.name) / "privat.pdf"
        with Sample() as doc:
            for word in ["Klebstoffe", "Holz", "Klebstoffe"]:
                doc.new_page().insert_text((50, 60), word)
            doc.save(self.path)

    def test_navigation(self):
        app = QApplication.instance() or QApplication([])
        import_batch(self.root, [self.path], lambda s: None, keep=False, workers=1)
        w = Window(self.root)
        w.show()
        app.processEvents()
        self.assertEqual(w.list.count(), 1)
        w.query.setText("Klebstoffe")
        w.refresh()
        self.assertEqual(w.hit_pages.count(), 2)
        w.next.click()
        self.assertEqual(w.row["number"], 2)
        self.assertEqual(w.hit_pages.currentIndex(), -1)
        w.hit_pages.activated.emit(1)
        self.assertEqual(w.row["number"], 3)
        self.assertFalse(w.next.isEnabled())
        with patch("app.QDesktopServices.openUrl", return_value=True) as opened:
            w.open_pdf()
            self.assertEqual(
                Path(opened.call_args.args[0].toLocalFile()), self.path.resolve()
            )
        w.close()

    def test_totals(self):
        values = []
        metrics = Metrics(lambda p, e: values.append(p))
        import_batch(
            self.root,
            [self.path, self.path],
            lambda s: None,
            workers=2,
            metrics=metrics,
        )
        self.assertEqual(values, sorted(values))
        self.assertEqual(values[-1], 100)
        self.assertTrue(any(0 < p < 100 for p in values))
        self.assertIn("1 identisch", metrics.report)
        self.assertIn("Digital   3 Seiten", metrics.report)
        self.assertNotIn("privat.pdf", metrics.report)
        self.assertIn("CPU-Zeit", metrics.report)

    def test_eta(self):
        states = []
        now = 0
        m = Metrics(lambda *args: states.append(args), clock=lambda: now)
        m.begin([80, 10], 2, True)
        m.start_file(80)
        now = 1
        m.finish_file(80, True)
        m.start_file(10)
        now += 3
        m.page("OCR", 3, 1)
        self.assertEqual(states[-1], (90, 27))
        m.finish("Abbruch", 1, 0, 0, True)
        self.assertNotIn((100, 0), states)
        self.assertEqual(duration(3690), "1:01:30")
