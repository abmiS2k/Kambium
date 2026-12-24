import unittest
from datetime import datetime

import batch_metrics as m


class Metrics(unittest.TestCase):
    def setUp(self):
        self.s = dict(
            phase="Analyse",
            started=1000,
            elapsed=814,
            total=100,
            attempted=0,
            calls=2,
            **m.initial(),
        )

    def test_real_example(self):
        for _ in range(8):
            m.completed(self.s, [(1, 2, 3, None)] * 3, 90)
        s = m.snapshot(self.s, 1814)
        self.assertEqual((s["seconds_per_page"], s["pages_per_hour"]), (33.92, 106.1))
        self.assertEqual(s["recent_pages_per_hour"], 120)
        self.assertEqual(s["estimated_remaining_seconds"], 2280)
        self.assertEqual(
            datetime.fromisoformat(s["estimated_finish"]).timestamp(), 4094
        )
        self.assertFalse(any(k.startswith("_") for k in s))
        self.assertIn("33.9 s/Seite", m.details(s))

    def test_phases(self):
        self.assertIsNone(m.snapshot(self.s, 1000)["seconds_per_page"])
        m.completed(self.s, [(1, 2, 3, b"img")], 10)
        self.s.update(_last_elapsed=10)
        self.assertEqual(m.snapshot(self.s, 1020)["estimated_remaining_seconds"], 980)
        self.assertIsNone(m.snapshot(self.s, 2100)["estimated_finish"])
        for phase in ("Fehler", "Pausiert", "Unterbrochen", "Beendet"):
            s = m.snapshot(self.s | dict(phase=phase), 3000)
            self.assertIsNone(s["estimated_finish"])
            self.assertEqual(s["elapsed"], 814)
        self.assertEqual(
            m.snapshot(self.s | dict(phase="Beendet", total=1), 3000)[
                "estimated_remaining_seconds"
            ],
            0,
        )

    def test_weighted_rate(self):
        m.server_sample(self.s, {})
        self.assertIsNone(m.snapshot(self.s, 1000)["generation_tokens_per_second"])
        m.server_sample(
            self.s, dict(timings=dict(predicted_n=10, predicted_ms=1000, prompt_ms=200))
        )
        m.server_sample(
            self.s, dict(timings=dict(predicted_per_second=30), completion_tokens=90)
        )
        m.completed(self.s, [(1, 2, 3, None)] * 2, 8)
        m.completed(self.s, [(1, 2, 3, b"png")], 7)
        m.completed(self.s, [], 0)
        s = m.snapshot(self.s, 1100)
        self.assertEqual(s["generation_tokens_per_second"], 25)
        self.assertEqual(s["inference_seconds"], 1.2)
        self.assertEqual(s["image_percent"], 33.3)
        self.assertEqual(s["text_percent"], 66.7)
        self.assertEqual(s["skipped_pages"], 1)
        self.assertIn("Nur Text 900.0 Seiten/h · Mit Bild 514.3 Seiten/h", m.details(s))
