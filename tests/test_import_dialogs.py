import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QFileDialog

from app import Window


class ImportDialogs(unittest.TestCase):
    @patch.object(QFileDialog, "getExistingDirectory")
    def test_folder(self, choose):
        window = Mock()
        choose.return_value = "/Volumes/Schule/Pläne 2026"
        Window.folder(window)
        self.assertEqual(choose.call_args.args[3], QFileDialog.ShowDirsOnly)
        window.configure_import.assert_called_once_with(Path(choose.return_value))

    @patch.object(QFileDialog, "getOpenFileNames")
    def test_multiple_pdfs(self, choose):
        window = Mock()
        paths = ["/Kurs/A.pdf", "/Kurs/Übung 2.PDF"]
        choose.return_value = paths, "PDF"
        Window.load(window)
        self.assertEqual(choose.call_args.args[3], "PDF (*.pdf *.PDF)")
        window.configure_import.assert_called_once_with(paths)

    @patch.object(QFileDialog, "getExistingDirectory", return_value="")
    @patch.object(QFileDialog, "getOpenFileNames", return_value=([], ""))
    def test_cancel(self, files, folder):
        window = Mock()
        Window.load(window)
        Window.folder(window)
        window.configure_import.assert_not_called()
