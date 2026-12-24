import unittest
from types import SimpleNamespace
from unittest.mock import patch

import test_core

import hermes_library as lib
import page_pipeline as pipe
from retrieval import page_index


class Pipeline(unittest.TestCase):
    setUp = test_core.Core.setUp

    def test_duplicate(self):
        page_index(self.db)
        doc = self.db.execute("select id from documents").fetchone()[0]
        group = [
            (
                f"{doc}:{n}",
                dict(text="Klebstoffe und Holz " * 10, standard=False),
                [],
                None,
            )
            for n in (1, 2)
        ]
        cfg = dict(model="gross", light="klein")
        self.assertEqual(pipe.route(cfg, group)["model"], "klein")
        image = (*group[0][:3], b"png")
        self.assertIs(pipe.route(cfg, [image]), cfg)
        self.assertNotEqual(
            pipe.fingerprint(cfg, image), pipe.fingerprint(cfg, group[0])
        )

        def analyze(db, config, items, *args):
            self.assertEqual(len(items), 1)
            lib.save(db, items[0][0], "Klebstoffe und Holz", [])
            return 1

        with patch("fast_analysis.analyze", analyze):
            state = dict(duplicates=0, light_pages=0)
            self.assertEqual(
                pipe.process(self.db, cfg, group, lambda: None, None, state), 2
            )
            self.assertEqual(state, dict(duplicates=1, light_pages=1))

    def test_reanalysis_cache(self):
        page_index(self.db)
        doc = self.db.execute("select id from documents").fetchone()[0]
        group = [
            (
                f"{doc}:{n}",
                dict(id=n, text="Holz und Leim", standard=False, comparison=[]),
                [],
                None,
            )
            for n in (1, 2)
        ]
        state = dict(duplicates=0, light_pages=0)
        cfg = dict(
            model="Hauptmodell",
            light="Klein",
            replace=True,
            allow_light=True,
            _fresh={},
        )
        with patch(
            "fast_analysis.infer",
            return_value={1: dict(summary="Eine neue Analyse", links=[])},
        ) as infer:
            self.assertEqual(
                pipe.process(self.db, cfg, group, lambda: None, None, state), 2
            )
            self.assertEqual(len(infer.call_args.args[1]), 1)
            self.assertEqual(infer.call_args.args[0]["model"], "Klein")
            self.assertEqual(state["duplicates"], 1)
        self.assertEqual(
            self.db.execute(
                "select count(*) from pages where notes='Eine neue Analyse'"
            ).fetchone()[0],
            2,
        )

    def test_margin(self):
        page = SimpleNamespace(
            visual=True, marks=lambda: [], graphics=([1], False), margin_only=True
        )
        self.assertEqual(pipe.edge(page, "PDF", "Holz " * 50), 0)
        page.margin_only = False
        page.graphics = ([(0.3, 72)], False)
        self.assertEqual(pipe.edge(page, "PDF", "Holz " * 50), 960)
        self.assertEqual(pipe.edge(page, "OCR", "Holz " * 50), 1900)
        self.assertEqual(pipe.edge(page, "PDF", "Zeichnung " * 50), 1900)

    def test_visual_focus(self):
        import io

        from PIL import Image

        page = SimpleNamespace(
            visual=True,
            marks=lambda: [],
            graphics=([(0.05, 160)], True),
            nested_art=False,
            art_bounds=[(0.2, 0.2, 0.5, 0.5)],
            width=800,
            height=1000,
            render=lambda scale: Image.new("RGB", (800, 1000)),
            png=lambda size: size,
        )
        text = "Fachwissen " * 30
        img = pipe.illustration(page, "PDF", text, True)
        with Image.open(io.BytesIO(img)) as crop:
            self.assertLess(crop.height, 500)
            self.assertGreater(crop.height, 300)
        page.margin_only = False
        page.graphics = ([(0.3, 60), (0.2, 60)], False)
        page.art_bounds = [(0, 0, 1, 1)]
        self.assertEqual(pipe.illustration(page, "PDF", text, True), 960)
        self.assertEqual(pipe.illustration(page, "PDF", text + " Schnitt", True), 1900)
        page.art_bounds = [(0.05, 0.02, 0.15, 0.08)]
        self.assertIsNone(pipe.illustration(page, "PDF", text, True))
        self.assertEqual(pipe.illustration(page, "OCR", text, True), 1900)
        page.marks = lambda: ["Ink"]
        self.assertEqual(pipe.illustration(page, "PDF", text, True), 1900)

    def test_shared_margins(self):
        import fast_analysis

        header = "Weiterbildung Produktion und Planung"
        footer = "Lehrmittel nur für den Unterricht"
        prompts = [
            dict(id=n, text=f"{header}\nHolz\nLänge {n} mm\n{footer}") for n in range(3)
        ]
        wire = fast_analysis.compact_pages(prompts)
        self.assertEqual(str(wire).count(header), 1)
        self.assertEqual(str(wire).count(footer), 1)
        self.assertTrue(all(f"Länge {n} mm" in p["text"] for n, p in enumerate(wire)))
