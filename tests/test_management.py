import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from analysis_cloud import analyze_cloud, generate
from imports import import_batch, synchronize
from library import connect, digest, export, search
from quality import backfill
from sample_pdf import Sample
from structure import folders, remove_entries


class Management(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "library"
        self.source = Path(tmp.name) / "Schule"
        self.file = self.source / "Skript" / "Holz.pdf"
        self.file.parent.mkdir(parents=True)
        with Sample() as d:
            for n in range(65):
                d.new_page().insert_text((55, 90), f"Leimholz und Werkstoffe Seite {n}")
            d.save(self.file)
        self.key = digest(self.file)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.batch()

    def batch(self):
        import_batch(self.root, self.source, lambda _: None, workers=1)

    def test_exclude_reimport_export(self):
        remove_entries(self.db, [self.key])
        self.assertFalse(search(self.db, "Leimholz")[2])
        self.assertFalse(self.db.execute("select * from review").fetchall())
        self.assertEqual(digest(self.file), self.key)
        self.assertTrue((self.root / "pdf" / (self.key + ".pdf")).exists())
        synchronize(self.root, lambda _: None)
        self.assertFalse(search(self.db)[2])
        snapshot = self.root / "export.kambium"
        export(self.root, snapshot)
        with zipfile.ZipFile(snapshot) as z:
            self.assertNotIn(str(self.file).encode(), z.read("library.sqlite"))
            self.assertFalse(any(f.endswith(".pdf") for f in z.namelist()))
        self.batch()
        self.assertEqual(len(search(self.db)[2]), 65)
        self.assertFalse(self.db.execute("select * from excluded").fetchall())

    def test_subfolder(self):
        with self.assertRaises(ValueError):
            remove_entries(self.db, [], folder="")
        self.assertEqual(remove_entries(self.db, [], folder="Schule/Skript"), 1)
        self.assertEqual(folders(self.db), ["Schule"])
        synchronize(self.root, lambda _: None)
        self.assertFalse(search(self.db)[2])
        self.assertEqual(folders(self.db), ["Schule"])

    def test_parallel_resume(self):
        with self.db:
            self.db.execute("delete from review where number>1")
            self.db.execute("update review set checked=1")
        signals = []

        def emit(p, t):
            signals.append(p)

        backfill(self.root, lambda _: None, lambda: bool(signals), emit, workers=1)
        self.assertEqual(
            self.db.execute("select count(*) from review").fetchone()[0], 33
        )
        backfill(self.root, lambda _: None, lambda: False, emit, workers=2)
        self.assertEqual(signals[-1], 100)
        self.assertEqual(
            tuple(
                self.db.execute("select count(*),sum(checked) from review").fetchone()
            ),
            (65, 1),
        )

    @patch("analysis_cloud.post")
    def test_cloud(self, post):
        post.return_value = {
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": "Lamellen"}]}],
        }
        analyze_cloud(
            self.root,
            self.key,
            2,
            "OpenAI",
            "demo",
            "dummy",
            False,
            print,
            lambda: False,
            lambda p, t: None,
        )
        self.assertEqual(post.call_count, 1)
        payload = post.call_args.args[-1]
        self.assertFalse(payload["store"])
        self.assertNotIn("Holz.pdf", str(payload))
        self.assertNotIn("input_image", str(payload))
        self.assertEqual(search(self.db, "Lamellen")[2][0]["number"], 2)
        self.assertEqual(
            self.db.execute("select count(*) from pages where notes<>''").fetchone()[0],
            1,
        )
        post.return_value = {
            "candidates": [
                {"finishReason": "STOP", "content": {"parts": [{"text": "Buche"}]}}
            ]
        }
        analyze_cloud(
            self.root,
            self.key,
            None,
            "Google Gemini",
            "demo",
            "dummy",
            True,
            print,
            lambda: post.call_count > 1,
            lambda p, t: None,
        )
        self.assertEqual(post.call_count, 2)
        self.assertIn("inlineData", post.call_args.args[-1]["contents"][0]["parts"][1])
        self.assertEqual(search(self.db, "Buche")[2][0]["number"], 1)

    @patch("analysis_cloud.post")
    def test_no_leak(self, post):
        with self.assertRaises(ValueError):
            generate("Other", "demo", "dummy", "text", None)
        (self.root / "pdf" / (self.key + ".pdf")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            analyze_cloud(
                self.root,
                self.key,
                2,
                "OpenAI",
                "demo",
                "dummy",
                True,
                print,
                lambda: False,
                lambda p, t: None,
            )
        post.assert_not_called()
