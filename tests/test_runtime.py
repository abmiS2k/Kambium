import json
import os
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

import psutil
import test_core
from PySide6.QtWidgets import QApplication, QPushButton

import fast_analysis as engine
import fast_job
import hermes_runtime as hr
from fast_workspace import screen
from kambium_ui import Form, Picker


class Router(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.received.append(self.path)
        if self.headers.get("Authorization") != "Bearer " + self.server.token:
            self.send_error(401)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            json.dumps(
                {
                    "data": [
                        {"id": "Gemma", "status": {"value": "unloaded"}},
                        {"id": "Mistral"},
                        {"id": "Gemma"},
                        {"id": "https://external"},
                    ]
                }
            ).encode()
        )

    def do_POST(self):
        self.server.requested = json.loads(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.do_GET()


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ, HERMES_HOME=tmp.name))
        self.enterContext(
            patch.object(psutil.Process, "exe", return_value="/runtime/llama-server")
        )
        self.path = hr.state_path()
        self.path.parent.mkdir(parents=True)
        self.proc = psutil.Process()
        self.router("first-key")

    def router(self, key):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Router)
        self.server.token = key
        self.server.received = []
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.state = dict(
            pid=os.getpid(),
            create_time=self.proc.create_time(),
            executable=self.proc.exe(),
            base_url=f"http://127.0.0.1:{self.server.server_port}/v1",
            api_key=key,
        )
        self.path.write_text(json.dumps(self.state))
        self.path.chmod(0o600)

    def test_rejection_category(self):
        import io

        body = io.BytesIO(b"context_length_exceeded PRIVATE" + b"x" * 5000)
        error = hr.Rejected.from_response(body)
        self.assertEqual(body.tell(), 4096)
        self.assertEqual(error.category, "Kontextlänge")
        self.assertNotIn("PRIVATE", str(error))

    def test_rejected_image(self):
        import base64
        import io

        from PIL import Image

        cfg = dict(runtime="rapid-mlx", model="Gemma", lean=True)
        prompts = [dict(id=1, text="Holz", comparison=[])]
        image = engine.pdf_backend.png(Image.new("RGB", (950, 1900)))
        samples = []
        with patch.object(hr, "run", side_effect=hr.Rejected("422")) as run:
            with self.assertRaisesRegex(engine.Problem, "422"):
                engine.infer(cfg, prompts, image, samples.append)
            self.assertEqual(run.call_count, 2)
            self.assertEqual([s["rejection"]["pixels"] for s in samples], [(950, 1900), (640, 1280)])
            self.assertNotIn("Holz", repr(samples))
            content = run.call_args.args[0]["messages"][1]["content"]
            data = content[1]["image_url"]["url"].split(",")[1]
            with Image.open(io.BytesIO(base64.b64decode(data))) as result:
                self.assertEqual(result.size, (640, 1280))
            self.assertEqual(sum(s["failed"] for s in samples), 2)
            self.assertEqual(engine.infer(cfg, prompts * 2, None, samples.append), {})
            with self.assertRaisesRegex(engine.Problem, "422"):
                engine.infer(cfg, prompts, None, samples.append)
            self.assertEqual(run.call_count, 4)

    def test_rapid(self):
        cli = hr.rapid_path() / "runtime" / "1.0.2" / "bin" / "rapid-mlx"
        cli.parent.mkdir(parents=True)
        (cli.parents[1] / "hermes-install.json").write_text(
            json.dumps({"interpreter_executable": self.proc.exe()})
        )
        server = hr.rapid_path() / "server.json"
        state = self.state.copy()
        del state["api_key"]
        server.write_text(json.dumps(state | dict(model="Gemma")))
        self.server.token = "test-rapid-key-123456"
        (hr.profile_path() / ".env").write_text(
            'HERMES_RAPID_MLX_LOCAL_API_KEY="' + self.server.token + '"\n'
        )
        args = [
            "python",
            str(cli),
            "serve",
            "Gemma",
            "--host",
            "127.0.0.1",
            "--port",
            str(self.server.server_port),
        ]
        with patch.object(psutil.Process, "cmdline", return_value=args):
            self.assertEqual(engine.discover("rapid-mlx"), ["Gemma"])
            hr.run(dict(model="Gemma", cache_prompt=True), rapid=True)
            self.assertEqual(
                self.server.received,
                ["/v1/models", "/v1/models", "/v1/chat/completions"],
            )
            self.assertFalse(self.server.requested["enable_thinking"])
            self.assertNotIn("cache_prompt", self.server.requested)
            args[5] = "0.0.0.0"
            self.assertFalse(hr.verified(*hr.read_state(True)))
        server.write_text(json.dumps(state | dict(base_url="https://example.org")))
        with self.assertRaises(hr.RuntimeIssue):
            hr.read_state(True)

    def test_dynamic(self):
        self.assertEqual(engine.discover(None), ["Gemma", "Mistral"])
        old = self.server
        old.token = "expired"
        with patch.object(
            hr.time, "sleep", side_effect=lambda _: self.router("new-key")
        ):
            hr.run(dict(model="Gemma"))
        self.assertEqual(old.received, ["/models", "/models"])
        self.assertEqual(self.server.requested["model"], "Gemma")
        self.assertEqual(self.server.received, ["/models", "/v1/chat/completions"])
        with self.assertRaises(hr.RuntimeIssue):
            hr.run(dict(model="missing"))
        self.assertEqual(self.server.received[-1], "/models")

    def test_reject(self):
        self.path.write_text(
            json.dumps(self.state | dict(base_url="https://example.org/v1"))
        )
        with self.assertRaises(hr.RuntimeIssue):
            hr.read_state()
        self.path.write_text(json.dumps(self.state | dict(create_time=1)))
        with self.assertRaises(hr.Unavailable):
            hr.models(hr.read_state())
        self.assertEqual(self.server.received, [])


class RuntimeForm(unittest.TestCase):
    setUp = test_core.Core.setUp

    def test_select(self):
        from app import Window

        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        (self.root / "hermes-mcp.enabled").touch()

        def inspect(form):
            form.push()
            from PySide6.QtTest import QTest

            for _ in range(30):
                app.processEvents()
                fields = form.findChildren(Picker)
                choices = [b for b in fields if b.findText("Gemma") >= 0]
                if choices:
                    break
                QTest.qWait(50)
            self.assertTrue(choices)
            choices[0].setCurrentText("Gemma")
            QTest.qWait(900)
            next(
                b
                for b in form.findChildren(QPushButton)
                if b.text() == "Für Hermes freigeben und speichern"
            ).click()
            self.assertEqual(
                fast_job.read(self.root, fast_job.CONFIG),
                dict(runtime="hermes", vision=False, model="Gemma"),
            )
            form.reject()

        with (
            patch.object(Form, "exec", inspect),
            patch.object(engine, "discover", return_value=["Mistral", "Gemma"]) as mock,
        ):
            screen(w)
            mock.assert_called_once_with(None)
