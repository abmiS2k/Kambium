"""Deterministic tests without an account, network or user PDFs."""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from threading import Barrier, Event, Lock
from unittest.mock import Mock, patch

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
            client.account.return_value = "other" if wrong and self.clients else "demo"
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
