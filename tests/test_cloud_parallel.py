"""Deterministic tests without an account, network or user PDFs."""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from threading import Barrier, Event, Lock
from unittest.mock import Mock, patch

from account import QuotaReached
from analysis_cloud import analyze_cloud
from library import connect, ingest
from sample_pdf import Sample


class ConcurrentAnalysis(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "store"
        file = Path(tmp.name) / "private.pdf"
        with Sample() as doc:
            for n in range(1, 8):
                doc.new_page().insert_text(
                    (50, 60), f"Holzwerkstoffe in der Schreinerei Abschnitt Nummer {n}"
                )
            doc.save(file)
        ingest(self.root, file)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.clients = []
        self.closed = []
        self.stop = Event()
        self.progress = []

    def analyze(self, generate, wrong=False):
        @contextmanager
        def fake(stop, preferred):
            lock = Lock()

            def limited(*args):
                self.assertTrue(lock.acquire(False))
                try:
                    return generate(stop, *args)
                finally:
                    lock.release()

            client = Mock()
            client.quota_reset.return_value = 1900000000
            client.account.return_value = (
                "other"
                if (wrong is True and self.clients)
                or (wrong == "resume" and len(self.clients) >= 3)
                else "demo"
            )
            client.models.return_value = {"fast": ("Fast", True)}
            client.generate.side_effect = limited
            self.clients.append(client)
            try:
                yield client
            finally:
                self.closed.append(client)

        with patch("analysis_cloud.session", fake):
            return analyze_cloud(
                self.root,
                None,
                None,
                "demo",
                "fast",
                False,
                True,
                lambda s: None,
                self.stop.is_set,
                lambda p, t: self.progress.append(p),
            )

    def test_out_of_order(self):
        started = Barrier(3, timeout=4)
        later = Event()

        def generate(stop, model, text, image):
            self.assertIsNone(image)
            n = int(text.split()[-1])
            if n <= 3:
                started.wait()
            if n == 1:
                self.assertTrue(later.wait(4))
            if n == 4:
                later.set()
            return f"Abschnitt {n}\nThema: Montage"

        self.analyze(generate)
        self.assertEqual(len(self.clients), 3)
        self.assertCountEqual(self.clients, self.closed)
        self.assertEqual(self.progress, [n * 100 // 7 for n in range(1, 8)])
        self.assertEqual(
            [
                row[0]
                for row in self.db.execute("select notes from pages order by number")
            ],
            [f"Abschnitt {n}" for n in range(1, 8)],
        )
        self.assertEqual(
            self.db.execute(
                "select count(*) from page_topics where topic='Montage'"
            ).fetchone()[0],
            7,
        )
        self.analyze(generate)
        self.assertEqual(len(self.clients), 3)

    def test_all_accounts_checked_before_upload(self):
        with self.assertRaisesRegex(ValueError, "Konto"):
            self.analyze(None, wrong=True)
        for client in self.clients:
            client.generate.assert_not_called()
        self.assertCountEqual(self.clients, self.closed)

    def test_cancel(self):
        started = Barrier(3, timeout=4)

        def generate(stop, *args):
            started.wait()
            self.stop.set()
            return "Fertig"

        self.assertIn("gestoppt", self.analyze(generate))
        self.assertEqual(sum(c.generate.call_count for c in self.clients), 3)
        self.assertCountEqual(self.clients, self.closed)
        self.assertEqual(
            self.db.execute(
                "select count(*) from pages where notes='Fertig'"
            ).fetchone()[0],
            3,
        )

    def test_error_stops_other_requests(self):
        started = Barrier(3, timeout=4)

        def generate(stop, model, text, image):
            started.wait()
            if text.strip().endswith("1"):
                raise ValueError("Kontingent")
            for _ in range(200):
                if stop():
                    raise InterruptedError
                Event().wait(0.01)
            self.fail("Workers did not stop")

        with self.assertRaisesRegex(ValueError, "Kontingent"):
            self.analyze(generate)
        self.assertCountEqual(self.clients, self.closed)
        self.assertEqual(len(self.progress), 0)

    @patch("analysis_cloud._pause")
    def test_repeat_only_incomplete_after_two_limits(self, pause):
        seen = []
        barrier = Barrier(3, timeout=4)

        def generate(stop, model, text, image):
            n = int(text.split()[-1])
            seen.append(n)
            if n <= 3 and seen.count(n) == 1:
                barrier.wait()
            if n == 1 and seen.count(n) < 3:
                raise QuotaReached
            return f"Ergebnis {n}"

        self.analyze(generate)
        self.assertCountEqual(seen, [1, 1, 1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(
            [call.args[:2] for call in pause.call_args_list],
            [(1900000000, 300), (1900000000, 600)],
        )
        self.assertEqual(len(self.clients), 9)
        self.assertCountEqual(self.clients, self.closed)
        self.assertEqual(
            [r[0] for r in self.db.execute("select notes from pages order by number")],
            [f"Ergebnis {n}" for n in range(1, 8)],
        )
        self.assertEqual(len(self.progress), 7)

    @patch("analysis_cloud._pause")
    def test_account_change_during_pause(self, pause):
        def generate(*args):
            raise QuotaReached

        # Returning an unapproved account after the first three connections must stop the job.
        with self.assertRaisesRegex(ValueError, "Konto"):
            self.analyze(generate, wrong="resume")
        pause.assert_called_once()
        self.clients[-1].generate.assert_not_called()

    def test_wait_interruptible_and_unknown_reset(self):
        from analysis_cloud import _pause

        halt = Mock()
        with patch("analysis_cloud.time", side_effect=[100, 100, 400]):
            _pause(None, 300, lambda: False, halt, Mock())
        halt.wait.assert_called_once_with(0.5)
        with self.assertRaises(InterruptedError):
            _pause(None, 300, lambda: True, halt, Mock())

    def test_missing_summaries_do_not_abort(self):
        def generate(stop, model, text, image):
            n = int(text.split()[-1])
            return {1: "Thema: Montage", 3: "  ", 5: "Thema:"}.get(n, "Holz")

        report = self.analyze(generate)
        self.assertIn("4 gespeichert", report)
        self.assertIn("Ohne Zusammenfassung (3)", report)
        self.assertIn("private.pdf · S. 1", report)
        self.assertEqual(len(self.progress), 7)
        visited = []

        def fill(stop, model, text, image):
            visited.append(int(text.split()[-1]))
            return "Montage"

        self.analyze(fill)
        self.assertCountEqual(visited, [1, 3, 5])
