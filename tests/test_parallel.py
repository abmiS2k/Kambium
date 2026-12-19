import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from imports import import_batch
from library import connect, pdf
from parallel import worker_count


class Parallel(unittest.TestCase):
    def test_core_limits(self):
        for cores, expected in [(1, 1), (4, 2), (12, 8), (14, 8)]:
            with patch("parallel.os.cpu_count", return_value=cores):
                self.assertEqual(worker_count(), expected)

    def test_order_short_files_and_reimport(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            for i, n in enumerate([1, 1, 9, 1, 2, 1]):
                with pdf.open() as d:
                    for j in range(n):
                        d.new_page().insert_text((50, 60), f"Werkblatt {i} Seite {j}")
                    d.save(source / f"{i}.pdf")

            def run(workers):
                store = root / str(workers)
                import_batch(store, source, lambda s: None, workers=workers)
                db = connect(store)
                rows = list(
                    map(tuple, db.execute("select * from pages order by rowid"))
                )
                db.close()
                return rows

            self.assertEqual(run(1), run(2))
            with (
                patch("parallel.digest", side_effect=AssertionError),
                patch(
                    "parallel.ProcessPoolExecutor.submit", side_effect=AssertionError
                ),
            ):
                self.assertEqual(len(run(2)), 15)

    def test_cancel_in_flight(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "multi.pdf"
            with pdf.open() as doc:
                for i in range(12):
                    doc.new_page().insert_text((40, 60), str(i))
                doc.save(src)
            messages = []
            result = import_batch(
                root / "db",
                [src],
                messages.append,
                lambda: any("Seite 2 /" in m for m in messages),
                workers=2,
            )
            self.assertIn("abgebrochen", result)
            db = connect(root / "db")
            self.assertEqual(db.execute("select count(*) from pages").fetchone()[0], 0)
            db.close()
