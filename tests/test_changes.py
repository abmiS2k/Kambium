import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from imports import import_batch
from library import connect, digest, pdf
from updates import download, latest, version_tuple


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "Kurs"
        self.store = Path(tmp.name) / "store"
        self.db = connect(self.store)
        self.addCleanup(self.db.close)
        sub = self.folder / "Holz"
        sub.mkdir(parents=True)
        with pdf.open() as d:
            d.new_page().insert_text((70, 80), "Eiche")
            d.save(sub / "A.PdF")
            d.new_page()
            d.save(self.folder / "A.pdf")
        shutil.copyfile(sub / "A.PdF", sub / "Kopie.pdf")
        (sub / "Test.txt").touch()
        (sub / "Zyklus").symlink_to(self.folder, target_is_directory=True)

    def test_import(self):
        result = import_batch(self.store, self.folder, lambda s: None)
        self.assertIn("2 neu · 1 Duplikate", result)
        self.assertEqual(
            {r[0] for r in self.db.execute("select name from documents")},
            {"Kurs/Holz/A.PdF", "Kurs/A.pdf"},
        )
        self.assertIn(
            "0 neu · 3 Duplikate", import_batch(self.store, self.folder, lambda s: None)
        )

    def test_cancel(self):
        events = []
        result = import_batch(
            self.store,
            self.folder,
            events.append,
            lambda: any("Seite 1" in x for x in events),
        )
        self.assertIn("abgebrochen", result)
        self.assertEqual(self.db.execute("select count(*) from pages").fetchone()[0], 0)

    def test_failure(self):
        (self.folder / "0.pdf").write_bytes(b"error")
        with self.assertRaisesRegex(ValueError, "2 neu · 1 Duplikate · 1 Fehler"):
            import_batch(self.store, self.folder, lambda s: None)

    def test_window(self):
        from PySide6.QtCore import QEventLoop, QTimer

        from app import QApplication, Window

        app = QApplication.instance() or QApplication([])
        win = Window(self.store)
        win.show()
        loop = QEventLoop()
        win.begin_import(self.folder)
        win.job.finished.connect(loop.quit)
        QTimer.singleShot(10000, loop.quit)
        loop.exec()
        app.processEvents()
        self.assertEqual(win.docs.count(), 3)
        self.assertTrue(win.stop.isHidden())
        win.close()


class Updates(unittest.TestCase):
    @patch("updates.cli", return_value="/bin/gh")
    @patch("updates.subprocess.run")
    def test_check(self, run, cli):
        run.return_value = Mock(returncode=0, stdout="v0.10.0")
        self.assertEqual(latest(), "v0.10.0")
        run.return_value.stdout = "v0.2.0"
        self.assertEqual(latest(), "")
        run.return_value.returncode = 1
        self.assertIsNone(latest())
        with self.assertRaises(ValueError):
            version_tuple("v0.3.0/extra")

    @patch("updates.cli", return_value="/bin/gh")
    def test_download(self, cli):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("updates.Path.home", return_value=Path(folder)),
        ):
            sample = Path(folder) / "sample"
            sample.write_bytes(b"dmg")

            def fake(args, **kwargs):
                if args[1] == "api":
                    return Mock(stdout="sha256:" + digest(sample))
                (Path(kwargs["cwd"]) / "Werkblatt.dmg").write_bytes(b"dmg")

            with patch("updates.subprocess.run", side_effect=fake):
                self.assertEqual(download("v0.10.0").read_bytes(), b"dmg")
                sample.write_bytes(b"other")
                with self.assertRaisesRegex(ValueError, "Prüfsumme"):
                    download("v0.10.0")
