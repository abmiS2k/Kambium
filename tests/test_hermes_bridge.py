import io
import json
import unittest
from unittest.mock import patch

import test_core
from PySide6.QtWidgets import QPushButton

from app import QApplication, Window
from hermes_library import references
from hermes_mcp import Bridge, serve
from hermes_workspace import results, setup
from kambium_ui import Form
from library import ingest, search
from sample_pdf import Sample


class LibrarySkill(unittest.TestCase):
    def setUp(self):
        test_core.Core.setUp(self)
        path = self.root / "second.pdf"
        with Sample() as pdf:
            pdf.new_page().insert_text((45, 90), "Holz und Leim")
            pdf.save(path)
        ingest(self.root, path, standard=True)
        self.marker = self.root / "hermes-mcp.enabled"
        self.marker.touch()
        self.client = Bridge(self.root)
        self.addCleanup(self.client.close)
        self.run_tool = self.client.run
        self.first = self.run_tool("search", dict(query="Klebstoffe"))[0]["ref"]
        self.other = self.run_tool(
            "search", dict(query="Holz", exclude=self.first.split(":")[0])
        )[0]["ref"]
        self.request = dict(
            ref=self.first,
            summary="Verleimung an Holzoberflächen",
            links=[
                dict(
                    target=self.other,
                    source_quote="Klebstoffe und Holz",
                    target_quote="Holz und Leim",
                    reason="Leim ist ein Klebstoff.",
                )
            ],
        )

    def test_resume(self):
        self.assertEqual(len(self.run_tool("next_pages", {})), 3)
        self.assertIn(
            "Klebstoffe", self.run_tool("read_page", dict(ref=self.first))["text"]
        )
        self.assertTrue(
            self.run_tool("page_image", dict(ref=self.first)).startswith(b"\x89PNG")
        )
        self.run_tool("save_draft", self.request)
        self.run_tool("save_draft", self.request)
        self.client.close()
        self.assertEqual(len(self.run_tool("next_pages", {})), 2)
        self.assertEqual(self.run_tool("status", {})["links"], 1)
        self.assertTrue(search(self.db, "Verleimung")[2])
        self.assertEqual(len(references(self.db, self.other.split(":")[0], 1)), 1)
        with self.db:
            self.db.execute(
                "delete from documents where id=?", (self.other.split(":")[0],)
            )
        self.assertFalse(references(self.db, self.first.split(":")[0], 1))

    def test_guards(self):
        for update in (
            dict(target=self.first),
            dict(target_quote="erfunden"),
            dict(target="0" * 64 + ":1"),
        ):
            with self.assertRaises(ValueError):
                self.run_tool(
                    "save_draft",
                    dict(self.request, links=[self.request["links"][0] | update]),
                )
        self.assertEqual(self.run_tool("status", {})["done"], 0)
        self.assertFalse(search(self.db, "Verleimung")[2])
        with self.db:
            self.db.execute("update pages set notes='vorhanden'")
        self.run_tool("save_draft", self.request)
        self.assertEqual(
            self.db.execute("select distinct notes from pages").fetchall()[0][0],
            "vorhanden",
        )
        self.marker.unlink()
        self.assertFalse(self.run_tool("status", {})["enabled"])
        for name, args in [
            ("read_page", dict(ref=self.first)),
            ("next_pages", {}),
            ("save_draft", self.request),
            ("page_image", dict(ref=self.other)),
        ]:
            with self.assertRaises(ValueError):
                self.run_tool(name, args)

    def test_mcp(self):
        stdin = io.BytesIO()
        for i, (method, params) in enumerate(
            [
                ("initialize", {}),
                ("tools/list", {}),
                ("tools/call", dict(name="status")),
                (
                    "tools/call",
                    dict(name="read_page", arguments=dict(ref="../../file")),
                ),
            ]
        ):
            stdin.write(
                (
                    json.dumps(dict(jsonrpc="2.0", id=i, method=method, params=params))
                    + "\n"
                ).encode()
            )
        stdin.seek(0)
        out = io.BytesIO()
        serve(self.root, stdin, out)
        data = [json.loads(line)["result"] for line in out.getvalue().splitlines()]
        self.assertEqual(len(data[1]["tools"]), 8)
        self.assertTrue(data[-1]["isError"])

    def test_ui(self):
        self.run_tool("save_draft", self.request)
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        w.open_source(self.first.split(":")[0], 1)
        self.assertTrue(w.hermes_refs.isVisible())

        def inspect(form):
            form.push()
            app.processEvents()
            if form.accessibleName() == "Hermes-Zugriff":
                next(
                    b
                    for b in form.findChildren(QPushButton)
                    if b.text() == "Zugriff ausschalten"
                ).click()
                form.reject()
            else:
                next(
                    b
                    for b in form.findChildren(QPushButton)
                    if b.text() == "Verknüpfte Seite öffnen"
                ).click()

        with patch.object(Form, "exec", inspect):
            setup(w)
            self.assertFalse(self.marker.exists())
            results(w, True)
            self.assertEqual(w.row["doc"], self.other.split(":")[0])
