import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from analysis_cloud import analyze_cloud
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

    @patch("analysis_cloud.session")
    def test_cloud(self, session):
        client = session.return_value.__enter__.return_value
        client.account.return_value = "user"
        client.models.return_value = {"demo": ("Demo", True)}
        client.generate.return_value = "Lamellen"

        def run(key, n, images, stop, missing=False):
            return analyze_cloud(
                self.root,
                key,
                n,
                "user",
                "demo",
                images,
                missing,
                lambda x: None,
                stop,
                lambda p, t: None,
                parallel=False,
            )

        run(self.key, 2, False, lambda: False)
        self.assertEqual(client.generate.call_count, 1)
        self.assertNotIn("Holz.pdf", str(client.generate.call_args))
        self.assertIsNone(client.generate.call_args.args[2])
        self.assertEqual(search(self.db, "Lamellen")[2][0]["number"], 2)
        client.generate.return_value = "Buche"
        run(self.key, None, True, lambda: client.generate.call_count > 1)
        self.assertTrue(client.generate.call_args.args[2])
        self.assertEqual(search(self.db, "Buche")[2][0]["number"], 1)
        client.generate.return_value = "Harz"
        run(None, None, False, lambda: False, True)
        self.assertEqual(client.generate.call_count, 65)
        self.assertEqual(search(self.db, "Lamellen")[2][0]["number"], 2)

    @patch("analysis_cloud.session")
    def test_no_leak(self, session):
        client = session.return_value.__enter__.return_value
        client.account.return_value = "other"
        client.models.return_value = {"demo": ("Demo", True)}

        def run():
            analyze_cloud(
                self.root,
                self.key,
                2,
                "user",
                "demo",
                True,
                False,
                print,
                lambda: False,
                lambda p, t: None,
            )

        with self.assertRaises(ValueError):
            run()
        client.account.return_value = "user"
        (self.root / "pdf" / (self.key + ".pdf")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            run()
        client.generate.assert_not_called()

    def test_bulk(self):
        from batch import rebuild, run_pages

        with Sample() as d:
            d.new_page().insert_text((40, 80), "Furnier")
            d.save(self.source / "Extra.pdf")
        self.batch()
        progress = []

        def run(stop):
            return run_pages(
                self.root,
                None,
                None,
                "Test",
                False,
                lambda text, img: "Ergebnis",
                lambda _: None,
                stop,
                lambda p, t: progress.append(p),
                True,
            )

        run(lambda: len(progress) >= 2)
        self.assertEqual(len(progress), 2)
        run(lambda: False)
        self.assertEqual(len(progress), 66)
        self.assertEqual(progress[-1], 100)
        self.assertEqual(
            self.db.execute(
                "select count(distinct doc) from pages where notes='Ergebnis'"
            ).fetchone()[0],
            2,
        )
        run(lambda: False)
        self.assertEqual(len(progress), 66)
        with self.db:
            self.db.execute("insert into term_pairs values('test',1,'test','test')")
        for stop in (True, False):
            rebuild(self.root, print, lambda: stop, lambda p, t: None)
            self.assertEqual(
                self.db.execute(
                    "select count(*) from term_pairs where doc='test'"
                ).fetchone()[0],
                int(stop),
            )
            self.assertEqual(
                self.db.execute(
                    "select count(*) from pages where pages match 'Ergebnis'"
                ).fetchone()[0],
                66,
            )
            self.assertTrue(search(self.db, "Furnier")[2])
