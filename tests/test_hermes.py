import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit, QPushButton, QSpinBox

import models
from app import Window
from brand import logo
from dialogs import local_models
from kambium_ui import Picker


class Hermes(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.enabled = False
        test = self

        class Gateway(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def handle_route(self):
                if self.headers.get("Authorization") != "Bearer example":
                    self.send_error(401)
                    return
                if self.path == "/v1/toolsets":
                    reply = {"data": [{"enabled": test.enabled}]}
                elif self.path == "/v1/models":
                    reply = {
                        "data": [
                            {"id": "hermes-agent"},
                            {"id": "cloud-model"},
                            {"id": "remote", "root": "x:cloud"},
                        ]
                    }
                elif self.path == "/v1/chat/completions":
                    test.sent.append(
                        json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    )
                    reply = {"choices": [{"message": {"content": "Holzfeuchte"}}]}
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())

            do_GET = do_POST = handle_route

        server = HTTPServer(("127.0.0.1", 0), Gateway)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(models.disconnect_hermes)

    def test_gateway(self):
        with self.assertRaisesRegex(ValueError, "API_SERVER_KEY"):
            models.hermes_models(self.port, "wrong")
        self.assertEqual(models.hermes_models(self.port, "example"), ["hermes-agent"])
        models.use_hermes(self.port, "example", "hermes-agent", False)
        self.assertFalse(models.capabilities(models.HERMES, "hermes-agent", None))
        self.assertEqual(self.sent, [])
        data = dict(
            model="hermes-agent",
            prompt="Holz",
            system="Zusammenfassung",
            options={"num_predict": 100},
        )
        self.assertEqual(models.generate(models.HERMES, data, None), "Holzfeuchte")
        self.assertEqual(self.sent[0]["messages"][1]["content"], "Holz")
        with self.assertRaises(ValueError):
            models.generate(models.HERMES, dict(data, images=["png"]), None)
        self.enabled = True
        with self.assertRaisesRegex(ValueError, "Werkzeuge"):
            models.generate(models.HERMES, data, None)
        self.assertEqual(len(self.sent), 1)
        models.disconnect_hermes()
        with self.assertRaisesRegex(ValueError, "verbinden"):
            models.capabilities(models.HERMES, "hermes-agent", None)

    def test_form_and_logo(self):
        self.app = QApplication.instance() or QApplication([])
        mark = logo(36)
        self.assertEqual(mark.width(), 144)
        self.assertEqual(round(mark.toImage().dotsPerMeterX() * 0.0254), 256)
        self.assertEqual(mark.deviceIndependentSize().width(), 36)
        with tempfile.TemporaryDirectory() as tmp:
            w = Window(Path(tmp))
            self.addCleanup(w.close)
            w.available_models = {}
            old = w.settings.value("hermes/port")

            def open_form():
                dlg = w.forms[-1]
                provider, model = dlg.findChildren(Picker)[:2]
                provider.setCurrentText(models.HERMES)
                dlg.findChild(QSpinBox).setValue(self.port)
                next(
                    x
                    for x in dlg.findChildren(QLineEdit)
                    if x.echoMode() == QLineEdit.Password
                ).setText("example")
                next(
                    b for b in dlg.findChildren(QPushButton) if b.text() == "Verbinden"
                ).click()

                def finish():
                    if model.currentText() == "hermes-agent":
                        dlg.findChild(QCheckBox).setChecked(True)
                        dlg.findChild(QPushButton, "primary").click()

                self.timer = QTimer(dlg)
                self.timer.timeout.connect(finish)
                self.timer.start(50)
                QTimer.singleShot(4000, dlg.reject)

            QTimer.singleShot(50, open_form)
            try:
                self.assertEqual(local_models(w), (models.HERMES, "hermes-agent"))
                self.assertFalse(
                    models.capabilities(models.HERMES, "hermes-agent", None)
                )
            finally:
                if old is None:
                    w.settings.remove("hermes/port")
                else:
                    w.settings.setValue("hermes/port", old)
