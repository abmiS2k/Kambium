import unittest

from test_core import Core as Base

from app import QApplication, Window


class UI(unittest.TestCase):
    setUp = Base.setUp

    def test_preview(self):
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        w.show()
        app.processEvents()
        w.query.setText("Klebstoffe")
        w.refresh()
        self.assertEqual(w.row["number"], 1)
        self.assertTrue(w.image.pixmap().width() > 100)
        w.expand()
        w.resize_page(1.25)
        w.expand()
        w.query.setText("xxxx")
        w.refresh()
        self.assertIsNone(w.row)
        w.close()


del Base
