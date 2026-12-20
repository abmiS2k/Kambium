import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QPushButton

from app import QApplication, Window
from atelier import guide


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
                labels = {
                    text
                    for b in win.findChildren(QPushButton)
                    if hasattr(b, "entries")
                    for text in b.entries.stringList()
                }
                self.assertNotIn("Updates …", labels)
                self.assertIn(
                    "Updates …", [b.text() for b in win.findChildren(QPushButton)]
                )
                win.settings = QSettings(
                    str(Path(tmp) / "prefs.ini"), QSettings.IniFormat
                )

                def finish():
                    go = win.forms[-1].findChild(QPushButton, "primary")
                    for _ in range(3):
                        go.click()

                QTimer.singleShot(50, finish)
                guide(win, True)
                self.assertTrue(win.settings.value("tour/seen", False, type=bool))
                self.assertEqual(win.stack.currentIndex(), 1)
                win.links[2].click()
                self.assertEqual(win.stack.currentIndex(), 2)
                win.find_text()
                self.assertEqual(win.stack.currentIndex(), 0)
                win.filter_button.click()
                self.assertFalse(win.filters.isHidden())
                self.assertIn("Ordner importieren …", labels)
                self.assertTrue(win.tools.isHidden())
                win.review_filter.setCurrentIndex(2)
                self.assertTrue(win.tools.isHidden())
                win.tools_toggle.click()
                self.assertFalse(win.tools.isHidden())
                win.tools_toggle.click()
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
