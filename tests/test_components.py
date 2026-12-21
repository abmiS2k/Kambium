"""Run with python -m unittest or export actual form states with --output."""

import argparse
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dialogs import local_models
from kambium_ui import DEFAULT, Form, Picker, stylesheet
from models import HERMES


class Components(unittest.TestCase):
    output = None

    def test_local_setup(self):
        app = QApplication.instance() or QApplication([])
        for width, height, font in [(710, 320, 16), (980, 680, 13)]:
            with self.subTest(width=width):
                host = QWidget()
                host.setStyleSheet(stylesheet(replace(DEFAULT, body_size=font)))
                host.resize(width, height)
                layout = QVBoxLayout(host)
                layout.setContentsMargins(0, 0, 0, 0)
                host.local_provider = HERMES
                host.local_model = ""
                host.available_models = {}
                host.settings = Mock()
                host.settings.value.return_value = 8642
                host.show()

                def inspect(form):
                    layout.addWidget(form)
                    form.show()
                    provider, model = form.findChildren(Picker)[:2]
                    key = next(
                        c
                        for c in form.findChildren(QLineEdit)
                        if c.echoMode() == QLineEdit.Password
                    )
                    port = form.findChild(QSpinBox)
                    trust = form.findChild(QCheckBox)
                    action = form.findChild(QPushButton, "primary")
                    card = form.findChild(QFrame, "form")

                    def check(name, *controls):
                        for _ in range(4):
                            app.processEvents()
                        self.assertEqual(form.horizontalScrollBar().maximum(), 0)
                        for i, control in enumerate(controls):
                            self.assertTrue(control.isVisible())
                            self.assertGreaterEqual(
                                control.height(), control.minimumSizeHint().height()
                            )
                            self.assertTrue(card.rect().contains(control.geometry()))
                            for other in controls[:i]:
                                self.assertFalse(
                                    control.geometry().intersects(other.geometry())
                                )
                        if self.output:
                            self.assertTrue(
                                card.grab().save(
                                    str(self.output / f"{width}-{name}.png")
                                )
                            )

                    check("leer", provider, port, key, action)
                    self.assertFalse(model.isVisible())
                    self.assertFalse(trust.isVisible())
                    self.assertFalse(action.isEnabled())
                    key.setText("Beispiel")
                    for name in ["fehler", "verbunden"]:
                        action.click()
                        self.assertFalse(action.isEnabled())
                        self.assertFalse(provider.isEnabled())
                        for _ in range(100):
                            QTest.qWait(10)
                            if provider.isEnabled():
                                break
                        self.assertTrue(provider.isEnabled())
                        error = card.findChild(QWidget, "formError")
                        if name == "fehler":
                            check(name, provider, port, key, error, action)
                            key.setText("Testschlüssel")
                        else:
                            self.assertFalse(error.isVisible())
                            self.assertFalse(key.isVisible())
                            self.assertFalse(port.isVisible())
                            self.assertFalse(action.isEnabled())
                            trust.setChecked(True)
                            self.assertTrue(action.isEnabled())
                            check(name, provider, model, trust, action)
                    next(
                        b
                        for b in card.findChildren(QPushButton)
                        if b.text() == "Ändern"
                    ).click()
                    self.assertFalse(trust.isChecked())
                    self.assertTrue(key.isVisible())
                    return 0

                with (
                    patch.object(Form, "exec", inspect),
                    patch(
                        "models.hermes_models",
                        side_effect=[
                            ValueError(
                                "Schlüssel ungültig. Prüfe den Eintrag und versuche es erneut."
                            ),
                            ["Beispielmodell"],
                        ],
                    ),
                ):
                    try:
                        local_models(host)
                    finally:
                        host.close()
                        host.deleteLater()
                        app.processEvents()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    Components.output = parser.parse_args().output
    Components.output.mkdir(exist_ok=True, parents=True)
    unittest.main(argv=["gallery"])
