import base64
import json
import os
import sys
import tempfile
import time
import unittest
from array import array
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QPushButton

import fast_analysis as engine
import fast_job as job
from fast_workspace import screen
from hermes_mcp import Bridge
from kambium_ui import Form
from library import connect, ingest, page_index
from sample_pdf import Sample
from semantic_index import Index


class Local(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, obj):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def do_GET(self):
        self.send(dict(data=[dict(id="local")]))

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(data)
        content = data["messages"][1]["content"]
        prompts = json.loads(
            content if isinstance(content, str) else content[0]["text"]
        )
        if any(p["id"] == getattr(self.server, "reject", None) for p in prompts):
            self.send_error(422)
            return
        pages = []
        for p in prompts:
            links = []
            if p.get("comparison"):
                links = [
                    dict(
                        target=1,
                        source_quote="Holz und Leim",
                        target_quote="Holz und Leim",
                        reason="Verarbeitung vergleichen",
                    )
                ]
            pages.append(
                dict(
                    id=p["id"],
                    summary="Fachlicher Entwurf für Holz und Leim",
                    links=links,
                )
            )
        if self.server.pause:
            (self.server.root / job.STOP).touch()
        self.send(
            dict(
                usage=dict(prompt_tokens=300, completion_tokens=90),
                timings=dict(predicted_n=90, predicted_ms=3000, prompt_ms=500),
                choices=[dict(message=dict(content=json.dumps(dict(pages=pages))))],
            )
        )


class Fast(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = (
            self.home / "Library" / "Application Support" / "Kambium" / "Bibliothek"
        )
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        for i, n in enumerate((4, 1)):
            path = self.home / f"probe{i}.pdf"
            with Sample() as doc:
                for k in range(n):
                    doc.new_page().insert_text((40, 90), f"Holz und Leim {i} {k}")
                doc.save(path)
            ingest(self.root, path, standard=bool(i))
        page_index(self.db)
        self.bridge = Bridge(self.root)
        self.addCleanup(self.bridge.close)
        self.marker = self.root / "hermes-mcp.enabled"
        self.marker.touch()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Local)
        self.server.calls = []
        self.server.root = self.root
        self.server.pause = False
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.config = dict(port=self.server.server_port, model="local", vision=False)
        job.write(self.root, job.CONFIG, self.config)

    def launch(self, **args):
        with patch.dict(os.environ, HOME=str(self.home)):
            if os.getenv("TEST_BUNDLE"):
                with (
                    patch.object(sys, "frozen", True, create=True),
                    patch.object(sys, "executable", os.environ["TEST_BUNDLE"]),
                ):
                    self.bridge.run("batch", args)
            else:
                self.bridge.run("batch", args)
        for _ in range(350):
            s = job.status(self.root)
            if s["phase"] not in job.ACTIVE:
                return s
            time.sleep(0.1)
        self.fail(s)

    def test_deferred(self):
        self.server.reject = 2
        s = self.launch(action="start", limit=5)
        self.assertEqual(
            (s["phase"], s["attempted"], s["saved"], s["deferred"]),
            ("Pausiert", 5, 4, 1),
            s,
        )
        self.assertEqual(
            [r[0] for r in self.db.execute("select number from analysis_pending")], [2]
        )
        live = self.bridge.run("batch", dict(action="status"))
        self.assertEqual(live["pass_summary"], "Durchgang beendet · 4 gespeichert · 1 erneut versuchen")
        self.assertEqual((live["pending_pages"], live["unattempted_pages"]), (1, 0))
        self.assertTrue(live["rejections"][0]["deferred"])
        self.assertEqual(live["rejections"][0]["category"], "Unbekannt")
        before = len(self.server.calls)
        job.write(self.root, job.STATE, s | dict(graph_only=True, network_updated=False))
        s = self.launch(action="resume")
        self.assertEqual(s["pass_summary"], live["pass_summary"])
        self.assertEqual(len(self.server.calls), before)
        s = self.launch(action="resume")
        self.assertEqual((s["total"], s["deferred"]), (1, 1))
        self.server.reject = None
        s = self.launch(action="resume")
        self.assertEqual(len(self.server.calls), before + 2)
        self.assertEqual((s["phase"], s["total"], s["saved"]), ("Beendet", 1, 1))
        self.server.reject = 2
        def existing():
            return [
                self.db.execute(f"select * from {table} where number=2").fetchall()
                for table in ("hermes_drafts", "hermes_links", "analysis_source")
            ]

        original = existing()
        s = self.launch(action="start", scope="current", limit=4)
        self.assertEqual(existing(), original)
        job.write(self.root, job.CONFIG, self.config | dict(model="changed"))
        with self.assertRaisesRegex(engine.Problem, "Modell geändert"):
            job.command(self.root, "resume")
        self.assertEqual((s["saved"], s["deferred"]), (3, 1))
        self.assertEqual(
            self.db.execute(
                "select partial from analysis_source where number=2"
            ).fetchone()[0],
            0,
        )

    def test_resume_graph(self):
        s = self.launch(action="start", limit=3)
        self.assertTrue(s["network_updated"])
        self.assertFalse(s["graph_only"])
        s["graph_only"] = True
        job.write(self.root, job.STATE, s | dict(phase="Pausiert"))
        before = len(self.server.calls)
        resumed = self.launch(action="resume")
        self.assertEqual(resumed["phase"], "Beendet")
        self.assertEqual(len(self.server.calls), before)
        self.assertEqual(self.bridge.run("status", {})["remaining"], 2)

    def test_detached(self):
        self.server.pause = True
        s = self.launch(action="start", limit=3)
        self.assertEqual(s["phase"], "Pausiert", s)
        self.assertEqual(s["saved"], 0)
        self.server.pause = False
        s = self.launch(action="resume")
        self.assertEqual((s["saved"], s["calls"], s["input_tokens"]), (3, 1, 300), s)
        live = self.bridge.run("batch", dict(action="status"))
        self.assertEqual(live["generation_tokens_per_second"], 30)
        self.assertEqual(live["inference_seconds"], 3.5)
        self.assertEqual(
            self.db.execute(
                "select count(*) from run_results where run=?", (s["run"],)
            ).fetchone()[0],
            3,
        )
        self.assertEqual(live["text_pages"], 3)
        self.assertEqual(live["image_pages"], 0)
        self.assertIn("30.0 Token/s", live["performance"])
        self.assertGreaterEqual(live["request_seconds"], 0)
        self.assertEqual(self.bridge.run("status", {})["links"], 3)
        self.assertEqual(len(self.server.calls[-1]["messages"]), 2)
        self.assertFalse(
            self.server.calls[-1]["chat_template_kwargs"]["enable_thinking"]
        )
        s = self.launch(action="start", limit=0)
        self.assertEqual(s["saved"], 2, s)
        self.assertEqual(self.bridge.run("status", {})["remaining"], 0)
        self.assertEqual(self.launch(action="start", limit=0)["calls"], 0)

    def test_model_selection(self):
        self.launch(action="start", limit=0)

        def status():
            return self.bridge.run("batch", dict(action="status"))

        self.assertEqual(status()["scopes"]["current"], 5)
        self.assertEqual(status()["history"][0]["count"], 5)
        self.assertEqual(
            self.launch(action="start", scope="other", limit=100)["calls"], 0
        )
        with self.db:
            self.db.execute(
                "update analysis_source set model='ChatGPT · Beispiel' where number<=2"
            )
        self.assertEqual(status()["scopes"]["other"], 3)
        self.server.pause = True
        self.assertEqual(
            self.launch(action="start", scope="other", limit=2)["phase"], "Pausiert"
        )
        self.assertEqual(status()["scopes"]["other"], 3)
        self.server.pause = False
        s = self.launch(action="resume")
        self.assertEqual((s["scope"], s["saved"]), ("other", 2))
        self.assertEqual(status()["scopes"]["other"], 1)
        self.assertEqual(
            self.launch(action="start", scope="current", limit=2)["saved"], 2
        )
        with self.db:
            self.db.execute("update analysis_source set partial=1 where number=3")
        self.assertEqual(
            self.launch(action="start", scope="incomplete", limit=100)["saved"], 1
        )
        self.assertEqual(self.launch(action="start", scope="all", limit=0)["saved"], 5)
        self.assertEqual(status()["scopes"]["current"], 5)
        self.assertEqual(self.launch(action="start", limit=100)["calls"], 0)
        with self.assertRaises(ValueError):
            self.bridge.run("batch", dict(action="start", scope="invalid", limit=1))

    def test_boundaries(self):
        first = dict(id=1, text="Holzfeuchte", comparison=[])
        second = dict(
            id=2,
            text="Die Faserrichtung muss beim Zuschnitt beachtet werden.",
            comparison=[],
        )
        self.assertTrue(engine.mixed(second["text"], first, [first, second]))
        self.assertFalse(engine.mixed(second["text"], second, [first, second]))
        schema = engine.output_format([first, second])["json_schema"]["schema"][
            "properties"
        ]["pages"]
        with patch.object(engine, "request", return_value={}) as req:
            cfg = dict(port=8080, model="local")
            engine.infer(cfg, [first, second], None, lambda usage: None)
            self.assertEqual(
                req.call_args.args[-1]["messages"][0]["content"], engine.NO_COMPARISON
            )
            engine.infer(
                cfg, [dict(first, comparison=[{"target": 1}])], None, lambda usage: None
            )
            self.assertEqual(
                req.call_args.args[-1]["messages"][0]["content"], engine.SYSTEM
            )
        self.assertEqual(schema["maxItems"], 2)
        self.assertNotIn("links", schema["items"]["properties"])
        self.assertFalse(
            engine.decode(
                dict(summary="Holzfeuchte gemessen", links=[dict(target=1)]), first, []
            )[1]
        )

    def test_index(self):
        values = base64.b64encode(array("f", [1.0, -1.0, 2.0])).decode()
        with patch(
            "semantic_index.encoder",
            return_value=nullcontext(lambda texts: ["de1:" + values] * len(texts)),
        ):
            idx = Index(self.db, lambda n: None)
        self.assertEqual(len(idx.signs["de1"]), 5)
        a = next(iter(idx.keys))
        self.assertNotEqual(idx.related(a)[0][0], a[0])
        with patch("semantic_index.encoder", return_value=nullcontext(None)):
            self.assertEqual(Index(self.db, lambda n: None).keys, idx.keys)
        with self.db:
            self.db.execute("delete from documents where id=?", (a[0],))
        self.assertFalse(
            self.db.execute(
                "select 1 from page_vectors where doc=?", (a[0],)
            ).fetchone()
        )

    def test_benchmark(self):
        import local_benchmark

        before = self.bridge.run("status", {})
        with patch.object(job.subprocess, "Popen"):
            state = job.command(self.root, "benchmark")
        job.worker(self.root, state["run"])
        result = job.status(self.root)
        self.assertEqual(result["phase"], "Beendet", result)
        self.assertEqual((result["saved"], result["valid"], result["calls"]), (0, 3, 3))
        self.assertEqual(self.bridge.run("status", {}), before)
        self.assertIn("3/3", local_benchmark.results(self.root))
        self.assertEqual(
            self.db.execute("select count(*) from model_activity").fetchone()[0], 0
        )

    def test_compact_batch_and_graph(self):
        import knowledge

        self.assertTrue(engine.compact_mode(dict(runtime="rapid-mlx")))
        self.assertFalse(engine.compact_mode(dict(runtime="rapid-mlx", ai_links=True)))
        job.write(self.root, job.CONFIG, self.config | dict(lean=True))
        with patch.object(job.subprocess, "Popen"):
            state = job.command(self.root, "start", 4)
        with patch.object(engine, "candidates", side_effect=AssertionError):
            job.worker(self.root, state["run"])
        result = job.status(self.root)
        self.assertEqual((result["saved"], result["calls"]), (4, 1), result)
        prompts = json.loads(self.server.calls[0]["messages"][1]["content"])
        self.assertEqual(len(prompts), 4)
        self.assertFalse(any("comparison" in p for p in prompts))
        self.assertEqual(sum("pdf" in p for p in prompts), 1)
        key = self.db.execute("select doc,number from hermes_drafts limit 1").fetchone()
        self.assertTrue(knowledge.related(self.db, *key))

    def test_paired_benchmark(self):
        import local_benchmark

        before = self.bridge.run("status", {})
        job.write(self.root, job.CONFIG, self.config | dict(vision=True, lean=True))
        with patch.object(job.subprocess, "Popen"):
            state = job.command(self.root, "benchmark")
        job.worker(self.root, state["run"])
        result = job.status(self.root)
        self.assertEqual(
            (result["saved"], result["valid"], result["calls"]), (0, 6, 6), result
        )
        self.assertEqual(self.bridge.run("status", {}), before)
        payloads = [c["messages"][1]["content"] for c in self.server.calls]
        self.assertEqual(
            sorted(p for p in payloads if isinstance(p, str)),
            sorted(p[0]["text"] for p in payloads if isinstance(p, list)),
        )
        self.assertIn("Mit Bild", local_benchmark.results(self.root))
        self.assertIn("Nur Text", local_benchmark.results(self.root))

    def test_guards(self):
        for args in (
            dict(action="start"),
            dict(action="start", limit=-1),
            dict(action="start", limit=True),
            dict(action="start", limit=0, port=22),
            dict(action="exec"),
        ):
            with self.assertRaises(ValueError):
                self.bridge.run("batch", args)
        self.marker.unlink()
        with self.assertRaises(ValueError):
            self.bridge.run("batch", dict(action="start", limit=1))
        self.assertFalse(self.server.calls)
        self.assertEqual(
            engine.decode(
                dict(summary="Entwurf ist gültig", links=[dict(target=123)]), {}, []
            )[1],
            [],
        )

    def test_ui(self):
        from app import Window

        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        w.resize(1024, 640)

        def inspect(form):
            form.push()
            app.processEvents()
            self.assertEqual(form.horizontalScrollBar().maximum(), 0)
            next(
                b
                for b in form.findChildren(QPushButton)
                if b.text() == "Freigabe aufheben"
            ).click()
            form.reject()

        with patch.object(Form, "exec", inspect):
            screen(w)
        self.assertFalse(job.status(self.root)["configured"])
