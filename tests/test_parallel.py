import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from imports import import_batch
from library import connect
from parallel import worker_count
from sample_pdf import Sample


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
                with Sample() as d:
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
            with Sample() as doc:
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

    def test_refill_while_first_scan_is_pending(self):
        from concurrent.futures import Future
        from unittest.mock import Mock

        from parallel import Plan, Scheduler

        pool = Mock()
        first = Future()
        submitted = []

        def submit(fn, path, signature, number):
            submitted.append(path)
            if path == Path("0"):
                return first
            job = Future()
            job.set_result(str(path))
            return job

        pool.submit.side_effect = submit
        scheduler = Scheduler(None, [], pool, 2, lambda: None)
        for i in range(12):
            scheduler.queue.append(Plan(Path(str(i)), "", str(i), 1, bytes_per_page=i))
        scheduler.refill()
        self.assertEqual(submitted, list(map(Path, ["0", "11", "10", "9"])))

        def complete_first(*args, **kwargs):
            self.assertIn(Path("1"), submitted)
            first.set_result("0")

        with patch("parallel.wait", side_effect=complete_first):
            self.assertEqual(scheduler.next_page(scheduler.queue[0]), "0")

    def test_buffer_is_bounded_and_ordered(self):
        from concurrent.futures import Future
        from unittest.mock import Mock

        from parallel import Plan, Scheduler

        def submit(fn, path, signature, number):
            job = Future()
            job.set_result(number)
            return job

        pool = Mock()
        pool.submit.side_effect = submit
        scheduler = Scheduler(None, [], pool, 2, lambda: None)
        plan = Plan(Path("large"), "", "", 100)
        scheduler.queue.append(plan)
        for _ in range(20):
            scheduler.refill()
        self.assertEqual(len(plan.jobs), 32)
        self.assertEqual(
            [scheduler.next_page(plan) for _ in range(100)], list(range(100))
        )
