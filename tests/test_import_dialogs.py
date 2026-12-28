import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from app import Window
from kambium_ui import Form, Theme, stylesheet
from kambium_ui.files import FilePage, dropped_paths


class ImportDialogs(unittest.TestCase):
    @patch("app.choose_files")
    def test_folder(self, choose):
        window = Mock()
        choose.return_value = ["/Volumes/Schule/Pläne 2026"]
        Window.folder(window)
        choose.assert_called_once_with(window, "folder")
        window.configure_import.assert_called_once_with(Path(choose.return_value[0]))

    @patch("app.choose_files")
    def test_multiple_pdfs(self, choose):
        window = Mock()
        paths = ["/Kurs/A.pdf", "/Kurs/Übung 2.PDF"]
        choose.return_value = paths
        Window.load(window)
        choose.assert_called_once_with(window, "open")
        window.configure_import.assert_called_once_with(paths)

    @patch("app.choose_files", return_value=[])
    def test_cancel(self, choose):
        window = Mock()
        Window.load(window)
        Window.folder(window)
        window.configure_import.assert_not_called()

    def test_paths(self):
        mime = QMimeData()
        with tempfile.TemporaryDirectory() as tmp:
            mime.setUrls([QUrl.fromLocalFile(tmp)])
            self.assertEqual(dropped_paths(mime), Path(tmp))
            docs = [Path(tmp) / name for name in ("A.pdf", "B.PDF")]
            for doc in docs:
                doc.touch()
            mime.setUrls([QUrl.fromLocalFile(str(doc)) for doc in docs])
            self.assertEqual(dropped_paths(mime), docs)
            mime.setUrls([QUrl("https://example.org/a.pdf")])
            self.assertIsNone(dropped_paths(mime))


class SingleWindow(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.w = Window(self.root)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.navigate(1)
        self.app.processEvents()

    def check_window(self):
        self.app.processEvents()
        self.assertIsNone(self.app.activeModalWidget())
        self.assertIsNone(self.app.activePopupWidget())
        self.assertEqual(
            [
                w
                for w in self.app.topLevelWidgets()
                if w.isVisible() and w.windowType() != Qt.ToolTip
            ],
            [self.w],
        )

    def test_source_timer_during_analysis(self):
        w = self.w
        with w.db:
            w.db.execute("insert into sources values('sample', '', 1, 1, 1)")
        with patch.object(w, "start") as start, patch("fast_job.active") as active:
            active.return_value = True
            w.timer.timeout.emit()
            active.return_value = False
            w.flow.running = True
            w.timer.timeout.emit()
            start.assert_not_called()
            w.flow.running = False
            w.timer.timeout.emit()
            start.assert_called_once()
            self.assertTrue(w.background)

    def test_routes(self):
        form = Form(self.w, "Test")
        form.push()
        file = FilePage(form, "save")
        file.push()
        self.check_window()
        file.visit(self.root)
        file.filename.setText("Sicherung")
        file.submit()
        self.assertEqual(file.paths, [str(self.root.resolve() / "Sicherung.kambium")])
        self.assertIs(self.w.stack.currentWidget(), form)
        self.w.escape_search()
        self.assertEqual(self.w.stack.currentIndex(), 1)
        self.assertTrue(self.w.rail.isEnabled())
        self.check_window()

    def test_inline_selection(self):
        w = self.w
        button = next(b for b in w.findChildren(QPushButton) if hasattr(b, "entries"))
        button.click()
        self.check_window()
        self.assertTrue(w.choice.isVisible())
        w.escape_search()
        picker = w.manager.source
        picker.addItems([str(i) for i in range(12)])
        QTest.mouseClick(picker, Qt.LeftButton)
        self.check_window()
        box = w.choice
        box.search.setText("11")
        QTest.keyClick(box.search, Qt.Key_Return)
        self.assertEqual(picker.currentText(), "11")
        self.assertIsNone(w.choice)
        self.check_window()

    def test_theme(self):
        sheet = stylesheet(Theme(accent="#812542", radius=17))
        self.assertIn("#812542", sheet)
        self.assertIn("border-radius:17px", sheet)
        self.assertNotIn("@", sheet)

    def test_escape_restores_nested_pages(self):
        w = self.w
        previous = w.stack.currentWidget()
        outer = Form(w, "Einstellungen")
        outer.push()
        inner = FilePage(outer, "codex")
        inner.push()
        self.check_window()
        QTest.keyClick(inner, Qt.Key_Escape)
        self.assertIs(w.stack.currentWidget(), outer)
        QTest.keyClick(outer, Qt.Key_Escape)
        self.assertIs(w.stack.currentWidget(), previous)
        self.check_window()

    def test_archive_name_and_directory(self):
        chooser = FilePage(self.w, "save")
        chooser.push()
        chooser.visit(self.root)
        target = self.root / "Kurs.kambium"
        target.write_bytes(b"original")
        for name in ["../Kurs", "Kurs"]:
            chooser.filename.setText(name)
            chooser.submit()
            self.assertTrue(chooser.isVisible())
            self.assertFalse(chooser.paths)
        self.assertEqual(target.read_bytes(), b"original")
        chooser.reject()
        folder = FilePage(self.w, "folder")
        folder.push()
        folder.visit(self.root)
        folder.submit()
        self.assertEqual(folder.paths, [str(self.root.resolve())])

    @patch("sys.platform", "linux")
    def test_menu_opens_embedded_form(self):
        w = self.w
        button = next(
            b for b in w.findChildren(QPushButton) if b.text().startswith("Importieren")
        )
        from PySide6.QtCore import QTimer

        seen = []

        def cancel():
            seen.append((type(w.forms[-1]), w.forms[-1].window() == w))
            w.escape_search()

        button.click()
        box = w.choice
        QTimer.singleShot(40, cancel)
        box.select(box.proxy.index(0, 0))
        self.assertEqual(seen, [(FilePage, True)])
        self.assertFalse(w.forms)
        self.assertEqual(w.stack.currentIndex(), 1)
        self.check_window()
