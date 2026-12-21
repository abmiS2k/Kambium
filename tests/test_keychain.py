import unittest
from unittest.mock import Mock, patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import models
from dialogs import local_models
from kambium_ui import Form


class Secrets(unittest.TestCase):
    def test_saved_connection(self):
        app = QApplication.instance() or QApplication([])
        host = QWidget()
        self.addCleanup(host.close)
        self.addCleanup(models.disconnect_hermes)
        layout = QVBoxLayout(host)
        host.local_provider = models.HERMES
        host.local_model = "demo"
        host.available_models = {}
        prefs = {}
        host.settings = Mock()
        host.settings.value.side_effect = prefs.get
        host.settings.setValue.side_effect = prefs.__setitem__
        host.settings.remove.side_effect = prefs.pop
        host.show()

        def inspect(form):
            layout.addWidget(form)
            form.show()
            app.processEvents()
            key = next(
                c
                for c in form.findChildren(QLineEdit)
                if c.echoMode() == QLineEdit.Password
            )
            trust, vision, remember = form.findChildren(QCheckBox)
            primary = form.findChild(QPushButton, "primary")
            port = form.findChild(QSpinBox)
            if mode == "delete":
                next(
                    b
                    for b in form.findChildren(QPushButton)
                    if b.text() == "Gespeicherten Schlüssel entfernen"
                ).click()
                self.assertFalse(primary.isEnabled())
                return 0
            if mode in ("save", "replace"):
                key.setText(mode + "-secret")
            else:
                port.setValue(9123)
                self.assertFalse(primary.isEnabled())
                port.setValue(8642)
                self.assertTrue(primary.isEnabled())
            primary.click()
            if mode == "denied":
                self.assertTrue(form.findChild(QWidget, "formError").isVisible())
                return 0
            for _ in range(100):
                if trust.isVisible():
                    break
                QTest.qWait(10)
            self.assertTrue(trust.isVisible())
            self.assertFalse(primary.isEnabled())
            trust.setChecked(True)
            self.assertEqual(remember.isVisible(), mode != "read")
            if remember.isVisible():
                remember.setChecked(True)
            primary.click()
            return 1

        with (
            patch("hermes_keychain.available", return_value=True),
            patch("hermes_keychain.save") as save,
            patch(
                "hermes_keychain.read",
                side_effect=["save-secret", ValueError("Kein Zugriff")],
            ) as read,
            patch("hermes_keychain.delete") as delete,
            patch("models.hermes_models", return_value=["demo"]) as probe,
            patch.object(Form, "exec", inspect),
        ):
            for mode in ("save", "read", "denied", "replace", "delete"):
                models.disconnect_hermes()
                local_models(host)
                layout.itemAt(0).widget().hide()
                layout.takeAt(0)
                self.assertNotIn("secret", str(prefs))
                if mode in ("save", "replace"):
                    save.assert_called_with(8642, mode + "-secret")
                if mode == "read":
                    read.assert_called_once_with(8642)
                    probe.assert_called_with(8642, "save-secret")
                if mode == "denied":
                    self.assertEqual(probe.call_count, 2)
            delete.assert_called_once_with(8642)
            self.assertNotIn("hermes/keychain/8642", prefs)
