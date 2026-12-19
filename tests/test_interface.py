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
                labels = {
                    a.text() for m in win.findChildren(QMenu) for a in m.actions()
                }
                self.assertIn("Updates …", labels)
                self.assertIn("Stapelverarbeitung …", labels)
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

    def test_cloud_consent(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QCheckBox, QLineEdit, QPushButton

        from dialogs import cloud_options
        from interface import Picker

        app = QApplication.instance() or QApplication([])
        states = []

        def interact():
            dlg = app.activeModalWidget()
            try:
                send = dlg.findChild(QPushButton, "primary")
                missing, images, consent = dlg.findChildren(QCheckBox)
                states.append(send.isEnabled())
                consent.click()
                states.append(send.isEnabled())
                images.click()
                states.append(send.isEnabled())
                consent.click()
                dlg.findChildren(Picker)[0].setCurrentIndex(1)
                states.append(
                    send.isEnabled()
                    or images.isEnabled()
                    or bool(dlg.findChildren(QLineEdit))
                )
            finally:
                dlg.reject()

        QTimer.singleShot(50, interact)
        self.assertIsNone(
            cloud_options(
                None,
                dict(name="Demo", number=1, total=2),
                ("Name", {"a": ("A", True), "b": ("B", False)}),
            )
        )
        self.assertEqual(states, [False, True, False, False])
