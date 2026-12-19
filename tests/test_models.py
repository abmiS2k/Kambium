import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QTimer

import models
from analysis_local import analyze
from app import QApplication, Window
from dialogs import local_models
from interface import Picker
from library import connect, digest, ingest
from quality import transcribe
from sample_pdf import Sample


class Local(unittest.TestCase):
    def test_discovery(self):
        def fake(provider, path):
            if provider == models.OLLAMA:
                return {
                    "models": [
                        {"name": "good"},
                        {"name": "remote", "remote_host": "host"},
                        {"name": "test:cloud"},
                    ]
                }
            if provider == models.LM:
                return {
                    "models": [
                        {"type": "embedding", "key": "ignore"},
                        {
                            "type": "llm",
                            "key": "vision",
                            "capabilities": {"vision": True},
                        },
                    ]
                }
            if path == "/props":
                return {"modalities": {"vision": False}}
            return {"data": [{"id": "local"}]}

        with (
            patch("models.call", side_effect=fake),
            patch("models.apple", side_effect=ValueError),
        ):
            choices = models.discover()
        self.assertEqual(
            choices,
            {
                models.LM: {"vision": True},
                models.LLAMA: {"local": False},
                models.OLLAMA: {"good": None},
                models.APPLE: {},
            },
        )

    def test_dialog(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            w = Window(Path(tmp))
            w.available_models = {
                models.APPLE: {"Systemmodell": False},
                models.LM: {"local": True},
            }

            def select():
                dlg = app.activeModalWidget()
                try:
                    dlg.findChildren(Picker)[0].setCurrentText(models.LM)
                finally:
                    dlg.accept()

            QTimer.singleShot(50, select)
            self.assertEqual(local_models(w), (models.LM, "local"))
            w.close()

    def test_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / "sample.pdf"
            with Sample() as d:
                d.new_page().insert_text((50, 60), "Werkvertrag")
                d.save(f)
            ingest(root, f)
            key = digest(f)
            reply = {"choices": [{"message": {"content": "Leimholz"}}]}
            with (
                patch("models.available", return_value={"test": True}),
                patch("models.call", return_value=reply) as api,
            ):
                analyze(root, key, "test", provider=models.LM)
                self.assertIn(
                    "image_url",
                    str(api.call_args.args[-1]["messages"][-1]["content"][-1].keys()),
                )
                transcribe(root, key, 1, "test", lambda m: None, provider=models.LLAMA)
            with (
                patch("models.apple", return_value="Holz"),
                patch("models.call", side_effect=AssertionError),
            ):
                analyze(root, key, "Systemmodell", provider=models.APPLE)
                with self.assertRaises(ValueError):
                    transcribe(
                        root, key, 1, "Systemmodell", print, provider=models.APPLE
                    )
            db = connect(root)
            self.addCleanup(db.close)
            self.assertEqual(
                db.execute("select notes from pages").fetchone()[0], "Holz"
            )
            self.assertIn(
                "llama.cpp", db.execute("select kind from review").fetchone()[0]
            )
