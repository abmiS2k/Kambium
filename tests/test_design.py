"""Keep visual controls in Kambium UI and exercise all main routes."""

import ast
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QFrame, QPushButton
from test_core import Core

from app import Window
from kambium_ui import Form, Picker, stylesheet
from organizer import options


class Design(unittest.TestCase):
    setUp = Core.setUp

    def test_component_boundary(self):
        forbidden = set(
            """QCheckBox QComboBox QDialog QFileDialog QFrame QLabel QLineEdit QListWidget QMenu QMessageBox QPlainTextEdit QProgressBar QPushButton QScrollArea QSpinBox QSplitter QTableView QTreeWidget QFormLayout""".split()
        )
        root = Path(__file__).resolve().parents[1]
        errors = []
        for path in root.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if not isinstance(node, ast.Call):
                    continue
                key = getattr(node.func, "id", getattr(node.func, "attr", ""))
                if key in forbidden or (
                    key == "setStyleSheet"
                    and not (node.args and ast.unparse(node.args[0]) == "stylesheet()")
                ):
                    errors.append(f"{path.name}:{node.lineno} {key}")
        self.assertEqual(errors, [])
        self.assertNotIn("@{", stylesheet())

    def test_workspace_and_import(self):
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        for width, height in [(1100, 710), (1440, 900)]:
            w.resize(width, height)
            for route in range(7):
                w.navigate(route)
                for _ in range(4):
                    app.processEvents()
                view = w.stack.currentWidget()
                self.assertTrue(view.isVisible())
                self.assertEqual(w.stack.currentIndex(), route)
                for button in view.findChildren(QPushButton):
                    if button.isVisible() and button.text():
                        self.assertGreaterEqual(
                            button.width(),
                            button.minimumSizeHint().width(),
                            button.text(),
                        )

        def inspect(form):
            form.push()
            try:
                for _ in range(6):
                    app.processEvents()
                card = form.findChild(QFrame, "form")
                self.assertEqual(form.horizontalScrollBar().maximum(), 0)
                for control in card.findChildren(Picker):
                    for child in card.children():
                        if (
                            child.isWidgetType()
                            and child.isVisible()
                            and child is not control
                        ):
                            self.assertFalse(
                                control.geometry().intersects(child.geometry()),
                                control.accessibleName(),
                            )
                self.assertGreaterEqual(
                    card.height(), card.layout().totalHeightForWidth(card.width())
                )
            finally:
                form.reject()
            return 0

        with patch.object(Form, "exec", inspect):
            options(w, self.root / ("L01 Holzverarbeitung " * 10))


del Core
