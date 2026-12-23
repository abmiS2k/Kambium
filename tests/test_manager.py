import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QWidget

from library import connect
from manager import Manager
from structure import ensure_folder


class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parent = self.parent = QWidget()
        parent.directory = QComboBox()
        db = parent.db = connect(Path(tmp.name))
        self.addCleanup(db.close)
        with db:
            ensure_folder(db, "Bau/Boden")
            ensure_folder(db, "Bauten")
            db.executemany("insert into sources values(?,'',0,1,1)", [("/A",), ("/B",)])
            db.executemany(
                "insert into documents values(?,?,?,?)",
                [
                    ("a", "A.pdf", 0, 20),
                    ("b", "B.pdf", 1, 5),
                    ("c", "C.pdf", 0, 3),
                    ("d", "D.pdf", 0, 12),
                ],
            )
            db.executemany(
                "insert into placement values(?,?,0)",
                [("a", "Bau/Boden"), ("b", "Bau"), ("c", "Bauten"), ("d", "")],
            )
            db.executemany(
                "insert into originals values(?,?,'')",
                [
                    ("/A/X/a.pdf", "a"),
                    ("/B/Y/a.pdf", "a"),
                    ("/A/b.pdf", "b"),
                    ("/B/c.pdf", "c"),
                ],
            )
        self.m = Manager(parent)
        self.addCleanup(self.m.dialog.close)

    def test_selection_across_sources(self):
        m = self.m
        m.source.setCurrentIndex(1)
        self.assertEqual(m.visible, {"a", "b"})
        m.select_all()
        m.source.setCurrentIndex(2)
        self.assertIn("1 ausgeblendet", m.detail)
        m.select_all()
        self.assertEqual(m.pages, 28)
        self.assertFalse(m.inspect.isHidden())
        m.inspect.click()
        self.assertEqual(m.visible, {"a", "b", "c"})
        m.toggle(m.model.index(0, 0))
        self.assertEqual(m.visible, {"b", "c"})
        with patch("manager.confirm_removal", return_value=False):
            m.discard()
        self.assertIsNone(m.result)
        with patch("manager.confirm_removal", return_value=True):
            m.discard()
        self.assertEqual(m.result, ({"b", "c"}, None))

    def test_scope_and_move(self):
        m = self.m
        m.tree.setCurrentItem(m.nodes["Bau"])
        self.assertEqual(m.visible, {"a", "b"})
        m.kind.setCurrentItem(m.kind.topLevelItem(2))
        self.assertEqual(m.visible, {"b"})
        m.kind.setCurrentItem(m.kind.topLevelItem(0))
        m.query.setText("boden /A/X")
        self.assertEqual(m.visible, {"a"})
        m.select_all()
        m.tree.setCurrentItem(m.nodes[None])
        m.query.clear()
        self.assertEqual(m.visible, {"d"})
        m.select_all()
        with patch("manager.edit_value", return_value=("Bauten", True)):
            m.relocate()
        self.assertEqual(m.result, ({"a", "d"}, "Bauten"))

    def test_click_range_and_reset(self):
        m = self.m
        m.dialog.show()
        self.app.processEvents()
        for i, mod in [(0, Qt.NoModifier), (2, Qt.ShiftModifier)]:
            QTest.mouseClick(
                m.table.viewport(),
                Qt.LeftButton,
                mod,
                m.table.visualRect(m.model.index(i, 0)).center(),
            )
        self.assertEqual(m.model.selected, {"a", "b", "c"})
        m.table.sortByColumn(3, Qt.DescendingOrder)
        self.assertEqual(m.model.rows[0].key, "a")
        m.reset()
        self.assertEqual(m.pages, 0)
        self.assertFalse(m.remove.isEnabled())
