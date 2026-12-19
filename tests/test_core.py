import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import pymupdf as pdf

from analysis_local import analyze
from library import connect, digest, export, ingest, search


class Core(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.file = self.root / "demo.pdf"
        with pdf.open() as doc:
            doc.new_page().insert_text((45, 90), "Klebstoffe und Holz", fontsize=24)
            doc.new_page().insert_text((45, 90), "Eiche")
            doc.save(self.file)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        ingest(self.root, self.file)

    def test_duplicate_and_search(self):
        self.assertFalse(ingest(self.root, self.file))
        pref, _, rows = search(self.db, "SIA Klebstoffe")
        self.assertTrue(pref)
        self.assertEqual(len(rows), 1)
        self.assertFalse(search(self.db, "Holz")[0])
        self.assertEqual(search(self.db, "Eiche")[2][0]["number"], 2)

    def test_standard_number(self):
        f = self.root / "SIA_241_2025.pdf"
        with pdf.open() as d:
            d.new_page().insert_text((50, 80), "Klebstoffe und Werkstoffe")
            d.save(f)
        ingest(self.root, f, True)
        self.assertEqual(len(search(self.db, "SIA 241 Klebstoffe")[2]), 2)
        self.assertEqual(len(search(self.db, "SIA 118 Klebstoffe")[2]), 1)
        self.assertEqual(len(search(self.db, "SIA 241")[2]), 1)

    def test_invalid(self):
        self.file.write_bytes(b"Bad")
        with self.assertRaises(Exception):
            ingest(self.root, self.file)
        self.assertEqual(len(search(self.db)[2]), 2)

    def test_export(self):
        path = self.root / "test.werkblatt"
        export(self.root, path)
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            m = json.loads(z.read("manifest.json"))
            self.assertEqual(m["documents"][0]["id"], digest(self.file))
            db = sqlite3.connect(":memory:")
            db.deserialize(z.read("library.sqlite"))
            self.assertEqual(db.execute("select count(*) from pages").fetchone()[0], 2)
            db.close()

    def test_ocr(self):
        with pdf.open() as doc:
            doc.new_page().insert_text((35, 90), "Werkvertrag", fontsize=36)
            path = self.root / "extra.pdf"
            doc.save(path)
        ingest(self.root, path, True, True)
        self.assertEqual(search(self.db, "Werkvertrag")[2][0]["method"], "OCR")

    @patch("analysis_local.request")
    def test_model(self, mock):
        mock.side_effect = [{"capabilities": ["vision"]}, {"response": "Leimholz"}]
        analyze(self.root, digest(self.file), "demo", 1)
        self.assertTrue(mock.call_args.args[1]["images"])
        self.assertEqual(search(self.db, "Leimholz")[2][0]["number"], 1)
        self.assertNotIn(
            "Leimholz",
            self.db.execute("select body from pages where number=1").fetchone()[0],
        )

    @patch("analysis_local.request")
    def test_remote(self, mock):
        mock.return_value = {"remote_host": "example.org"}
        with self.assertRaises(ValueError):
            analyze(self.root, digest(self.file), "demo")
        self.assertEqual(mock.call_count, 1)
