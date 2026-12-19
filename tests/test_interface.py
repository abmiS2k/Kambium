import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QMenu

from app import QApplication, Window


class Interface(unittest.TestCase):
    def test_controls(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            win = Window(Path(tmp))
            try:
                win.resize(1120, 720)
                win.show()
                app.processEvents()
                self.assertFalse(win.windowIcon().isNull())
                labels = {a.text() for m in win.findChildren(QMenu) for a in m.actions()}
                self.assertIn("Updates …", labels)
                self.assertIn("Ordner importieren …", labels)
                self.assertTrue(win.tools.isHidden())
                win.review_filter.setCurrentIndex(2)
                self.assertFalse(win.tools.isHidden())
                win.review_filter.setCurrentIndex(0)
                self.assertTrue(win.tools.isHidden())
                self.assertGreater(win.view.height(), 400)
                win.expand()
                self.assertTrue(win.left.isHidden())
                win.expand()
                self.assertFalse(win.left.isHidden())
            finally:
                win.close()
            self.assertFalse(win.fit_timer.isActive())
