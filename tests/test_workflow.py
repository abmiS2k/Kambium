import unittest
from unittest.mock import patch

import test_core
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

import categories
import fast_job
import hermes_library as lib
from analysis_flow import Plan
from analysis_session import profile
from batch import Page, _save
from kambium_ui import Stepper
from kambium_ui.files import files
from retrieval import groups, page_index


class Workflow(unittest.TestCase):
    def setUp(self):
        test_core.Core.setUp(self)
        page_index(self.db)
        self.doc = self.db.execute("select id from documents").fetchone()[0]

    def test_categories(self):
        db = self.db
        self.assertEqual(tuple(categories.choices(db).values()), categories.DEFAULTS)
        categories.change(db, "Regelwerke", 2)
        with db:
            categories.assign(db, [self.doc], 2)
        self.assertEqual(db.execute("select standard from documents").fetchone()[0], 1)
        key = categories.change(db, "Eigene Skripts")
        with db:
            categories.assign(db, [self.doc], key)
        self.assertEqual(
            tuple(
                db.execute(
                    "select standard,category from documents join classification on doc=id"
                ).fetchone()
            ),
            (0, key),
        )
        with self.assertRaises(ValueError):
            categories.change(db, "eigene skripts")

    def test_terms(self):
        words = [
            "Brett",
            "Bretter",
            "Brettes",
            "Brettern",
            "Holz",
            "Hölzern",
            "Holzes",
            "Max Muster",
            "Anna Meier",
        ]
        self.db.executemany(
            "insert into term_pairs values(?,1,?,?)", [(self.doc, w, "") for w in words]
        )
        data = list(groups(self.db))
        for forms in [words[:4], words[4:7]]:
            self.assertEqual(len([g for g in data if set(forms) & set(g)]), 1)
            self.assertTrue(any(set(forms) <= set(g) for g in data))
        self.assertFalse(any(set(words[-2:]) & set(g) for g in data))

    def test_replace(self):
        db = self.db
        ref = self.doc + ":1"
        lib.save(
            db,
            ref,
            "Klebstoffe und Holz\nFachbegriffe: Klebstoffe\nFormel: A = l * b",
            [],
        )
        self.assertTrue(db.execute("select * from equations").fetchone())
        self.assertTrue(db.execute("select * from analysis_terms").fetchone())
        page = Page(
            *db.execute(
                "select rowid,doc,number,body,notes from pages where number=1"
            ).fetchone()
        )
        _save(db, "ChatGPT", page, "Werkstoffe vergleichen", None)
        self.assertEqual(lib.stats(db)["done"], 1)
        self.assertEqual(len(lib.queue(db)), 1)
        for table in ("equations", "analysis_terms", "hermes_drafts"):
            self.assertFalse(db.execute("select * from " + table).fetchone())
        fast_job.write(
            self.root,
            fast_job.CONFIG,
            dict(runtime="hermes", model="Test", vision=False),
        )
        (self.root / "hermes-mcp.enabled").touch()

        def run(missing):
            plan = Plan(
                self.doc,
                1,
                ("Inhalte erschliessen",),
                profile(self.root),
                "Test",
                missing,
                None,
            )
            plan.run(self.root, lambda _: None, lambda: False, lambda *a: None)

        with patch("fast_analysis.infer", return_value={}) as infer:
            run(True)
            infer.assert_not_called()
            run(False)
            self.assertEqual(
                db.execute("select notes from pages where number=1").fetchone()[0],
                "Werkstoffe vergleichen",
            )
            infer.return_value = {
                1: dict(summary="Holz und Klebstoffe\nFachbegriffe: Holz", links=[])
            }
            run(False)
        self.assertEqual(lib.stats(db)["done"], 1)
        self.assertEqual(lib.stats(db)["hermes_done"], 1)
        self.assertTrue(
            db.execute("select * from graph_terms where term='holz'").fetchone()
        )

    def test_controls(self):
        app = QApplication.instance() or QApplication([])
        parent = QWidget()
        with (
            patch("sys.platform", "darwin"),
            patch.object(
                QFileDialog, "getExistingDirectory", return_value=str(self.root)
            ),
            patch.object(
                QFileDialog, "getOpenFileNames", return_value=([str(self.file)], "")
            ),
        ):
            self.assertEqual(files(parent, "folder"), [str(self.root)])
            self.assertEqual(files(parent, "open"), [str(self.file)])
        step = Stepper("Minuten")
        step.input.setRange(1, 2)
        step.buttons[1].click()
        self.assertEqual(step.input.value(), 2)
        self.assertFalse(step.buttons[1].isEnabled())
        app.processEvents()
