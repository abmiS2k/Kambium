import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from imports import import_batch, synchronize
from library import connect, digest, export, search
from sample_pdf import Sample
from structure import assign, change_folder, folders, resolve_pdf


def make(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with Sample() as d:
        d.new_page().insert_text((60, 80), text)
        d.save(path)


def quiet(message):
    pass


class Sources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "library"
        self.src = Path(temp.name).resolve() / "Schule"
        self.p = self.src / "Holz" / "SIA_241.pdf"
        make(self.p, "Werkvertrag")
        self.key = digest(self.p)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)

    def batch(self, keep=False):
        return import_batch(self.root, self.src, quiet, folder="Prüfung", keep=keep)

    def folder(self, key):
        return self.db.execute(
            "select folder from placement where doc=?", (key,)
        ).fetchone()[0]

    def test_reference_refresh_and_offline(self):
        self.batch()
        self.assertEqual(resolve_pdf(self.root, self.db, self.key), self.p)
        self.assertFalse(list((self.root / "pdf").glob("*")))
        assign(self.db, self.key, "Manuell/Normen")
        make(self.p, "Schreinerarbeiten")
        with self.assertRaises(FileNotFoundError):
            resolve_pdf(self.root, self.db, self.key)
        synchronize(self.root, quiet)
        self.assertFalse(search(self.db, "Werkvertrag")[2])
        self.assertEqual(search(self.db, "Schreinerarbeiten")[2][0]["standard"], 1)
        self.assertEqual(self.folder(digest(self.p)), "Manuell/Normen")
        self.p.unlink()
        synchronize(self.root, quiet)
        self.assertEqual(len(search(self.db, "Schreinerarbeiten")[2]), 1)
        with self.assertRaises(FileNotFoundError):
            export(self.root, self.root / "test.werkblatt")

    def test_moves_and_additions(self):
        self.batch(True)
        change_folder(self.db, "Prüfung/Holz", "Stoff/Material")
        new = self.p.parent / "Details" / "neu.pdf"
        make(new, "Ahorntisch")
        synchronize(self.root, quiet)
        self.assertEqual(self.folder(digest(new)), "Stoff/Material/Details")
        self.assertEqual(self.folder(self.key), "Stoff/Material")
        self.assertEqual(self.key, digest(self.p))
        with patch("library.digest", side_effect=AssertionError):
            synchronize(self.root, quiet)
        self.src.rename(self.src.with_name("Offline"))
        with self.assertRaises(ValueError):
            synchronize(self.root, quiet)
        self.assertTrue(resolve_pdf(self.root, self.db, self.key).exists())

    def test_bad_update_rollback(self):
        self.batch(True)
        self.p.write_bytes(b"error")
        with self.assertRaises(ValueError):
            synchronize(self.root, quiet)
        self.assertEqual(digest(resolve_pdf(self.root, self.db, self.key)), self.key)
        self.assertEqual(len(search(self.db, "Werkvertrag")[2]), 1)

    def test_export_no_source_paths(self):
        self.batch()
        out = self.root / "export.werkblatt"
        export(self.root, out)
        with zipfile.ZipFile(out) as z:
            self.assertEqual(z.read("pdf/" + self.key + ".pdf"), self.p.read_bytes())
            data = z.read("library.sqlite")
            self.assertNotIn(str(self.src).encode(), data)
            snap = sqlite3.connect(":memory:")
            snap.deserialize(data)
            self.assertEqual(
                snap.execute("select folder from placement").fetchone()[0],
                "Prüfung/Holz",
            )
            snap.close()

    def test_single_and_paused(self):
        import_batch(self.root, [self.p], quiet, keep=False, watch=False)
        make(self.p, "Neu")
        synchronize(self.root, quiet)
        self.assertFalse(search(self.db, "Neu")[2])
        self.db.execute("update sources set enabled=1")
        self.db.commit()
        synchronize(self.root, quiet)
        self.assertTrue(search(self.db, "Neu")[2])

    def test_migration(self):
        self.batch(True)
        with self.db:
            for t in (
                "sources",
                "placement",
                "folders",
                "mapping",
                "originals",
                "settings",
            ):
                self.db.execute("drop table " + t)
            self.db.execute("pragma user_version=1")
        db = connect(self.root)
        self.addCleanup(db.close)
        self.assertTrue((self.root / "vor-0.3.sqlite").is_file())
        self.assertIn("Schule/Holz", folders(db))
        with patch("library.extract", side_effect=AssertionError):
            self.batch(True)
        self.assertEqual(self.folder(self.key), "Prüfung/Holz")
        self.assertEqual(len(search(db, "Werkvertrag")[2]), 1)
