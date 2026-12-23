import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from analysis_cloud import analyze_cloud
from analysis_local import analyze
from app import QApplication, Window
from library import connect, digest, export, ingest
from retrieval import search, stored_analyses
from sample_pdf import Sample
from structure import remove_entries


class Offline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        path = self.root / "Lernblatt.pdf"
        with Sample() as doc:
            for line in (
                "Grundlagen der Holzverarbeitung",
                "Furnier und Holzwerkstoffe",
                "Kalkulation und Planung",
            ):
                doc.new_page().insert_text((45, 90), line)
            doc.save(path)
        ingest(self.root, path)
        self.key = digest(path)
        with patch(
            "analysis_local.request",
            side_effect=[{}, {"response": "Furnier Furnier Furnier"}],
        ):
            analyze(self.root, self.key, "lokal", 1)
        with patch("analysis_cloud.session") as session:
            client = session.return_value.__enter__.return_value
            client.account.return_value = "demo-user"
            client.models.return_value = {"demo": ("Demo", True)}
            client.generate.return_value = "Querschnitt und Faserrichtung"
            analyze_cloud(
                self.root,
                self.key,
                2,
                "demo-user",
                "demo",
                False,
                False,
                lambda _: None,
                lambda: False,
                lambda *_: None,
            )
        self.db = connect(self.root)
        self.addCleanup(self.db.close)

    def test_priority_and_scope(self):
        def numbers(q, scope):
            return [r["number"] for r in search(self.db, q, scope=scope)[2]]

        self.assertEqual(numbers("Furnier", "all"), [2, 1])
        self.assertEqual(numbers("Furnier", "body"), [2])
        self.assertEqual(numbers("Furnier", "notes"), [1])
        self.assertEqual(numbers("Faser", "notes"), [2])
        self.assertEqual(numbers("", "notes"), [1, 2])
        self.assertEqual(numbers("Furnier Faser", "all"), [2])
        self.assertEqual(numbers("Furnier Faser", "notes"), [])
        self.assertEqual(numbers("Furnier Faser", "body"), [])
        remove_entries(self.db, [self.key])
        self.assertFalse(stored_analyses(self.root / "library.sqlite"))

    def test_offline_export(self):
        archive = self.root / "snapshot.kambium"
        export(self.root, archive)
        with zipfile.ZipFile(archive) as z:
            path = z.extract("library.sqlite", self.root / "standalone")
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                str(Path(__file__).resolve().parents[1] / "retrieval.py"),
                path,
                "Faser",
            ],
            check=True,
            text=True,
            capture_output=True,
        )
        (row,) = json.loads(result.stdout)
        self.assertEqual(row["model"], "ChatGPT · demo")
        self.assertIn("Furnier", row["body"])
        self.assertEqual(row["notes"], "Querschnitt und Faserrichtung")
        self.assertEqual(row["number"], 2)
        self.assertEqual(len(stored_analyses(path, limit=1)), 1)

    def test_read_without_model(self):
        app = QApplication.instance() or QApplication([])
        with (
            patch("socket.socket.connect", side_effect=AssertionError),
            patch("analysis_session.Profile.analyze", side_effect=AssertionError),
            patch("analysis_flow.analyze_cloud", side_effect=AssertionError),
        ):
            win = Window(self.root)
            self.addCleanup(win.close)
            win.show()
            win.query.setText("Furnier")
            win.refresh()
            self.assertEqual(win.row["number"], 2)
            win.scope.setCurrentIndex(2)
            self.assertEqual(win.row["number"], 1)
            self.assertTrue(win.analysis_text.isVisible())
            self.assertIn("lokal", win.analysis_text.toPlainText())
            win.query.clear()
            self.assertEqual(win.hit_pages.count(), 2)
            win.query.setText("Faser")
            win.scope.setCurrentIndex(0)
            self.assertIn("ChatGPT", win.analysis_text.toPlainText())
            win.scope.setCurrentIndex(1)
            self.assertIsNone(win.row)
            self.assertFalse(win.analysis_text.isVisible())
            app.processEvents()
