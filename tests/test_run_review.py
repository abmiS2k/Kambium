import time
import unittest
from unittest.mock import patch

import test_core
from PySide6.QtWidgets import QPlainTextEdit, QPushButton

import fast_analysis
import hermes_library as lib
import run_archive
import run_review
from app import QApplication, Window
from kambium_ui import Form, ImagePane, Picker
from retrieval import page_index


class Review(unittest.TestCase):
    def setUp(self):
        test_core.Core.setUp(self)
        page_index(self.db)
        self.doc = self.db.execute("select id from documents").fetchone()[0]

    def save(self, run, number, text):
        lib.save(
            self.db,
            f"{self.doc}:{number}",
            text,
            [],
            replace=True,
            model="Rapid-MLX · Q",
            audit=(run, time.time(), "all"),
        )

    def test_archived_versions(self):
        self.save("before", 1, "Erste Fassung Holz")
        self.save("before", 2, "Zweite Seite Eiche")
        self.save("later", 1, "Neue Fassung Holz")
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.resize(1024, 640)
        w.show()
        w.navigate(2)
        w.flow.history()

        def inspect(form):
            form.push()
            app.processEvents()
            self.assertEqual(form.horizontalScrollBar().maximum(), 0)
            self.assertFalse(form.findChild(ImagePane).image.isNull())
            field = form.findChild(QPlainTextEdit)
            self.assertEqual(field.toPlainText(), "Erste Fassung Holz")
            picker = form.findChild(Picker)
            picker.setCurrentIndex(3)
            next(
                b for b in form.findChildren(QPushButton) if b.text() == "Weiter"
            ).click()
            self.assertEqual(picker.currentIndex(), 0)
            self.assertEqual(field.toPlainText(), "Zweite Seite Eiche")
            form.reject()

        with patch.object(Form, "exec", inspect):
            run_review.compare(w, "before")
        self.assertEqual(
            [
                tuple(row)
                for row in self.db.execute(
                    "select run,rating from run_results where number=1 order by run"
                )
            ],
            [("before", 3), ("later", 0)],
        )
        self.db.execute("delete from documents")
        self.assertFalse(list(run_archive.runs(self.db)))

    def test_legacy(self):
        self.save("old", 1, "Entwurf für die erste Seite")
        state = dict(
            run="a",
            started=time.time() - 2,
            elapsed=3,
            phase="Beendet",
            saved=1,
            model="Q",
        )
        run_archive.recover(self.db, state)
        run_archive.recover(self.db, state)
        self.assertIn("Geschätzt", dict(run_archive.runs(self.db))["legacy-a"])

    def test_swapped(self):
        self.save("old", 1, "Vorhandener Entwurf Holz")
        prompts = [
            dict(id=1, text="Holzfeuchte im Fichtenholz", comparison=[]),
            dict(id=2, text="Brandschutz und Feuerschutztüren", comparison=[]),
        ]
        group = [(f"{self.doc}:{p['id']}", p, [], None) for p in prompts]
        wrong = dict(summary="Feuerschutztüren benötigen Brandschutz.")
        with patch.object(
            fast_analysis, "infer", side_effect=[{1: wrong, 2: wrong}, {1: wrong}]
        ) as model:
            saved = fast_analysis.analyze(
                self.db,
                dict(model="Q", replace=True, _audit=("new", time.time(), "all")),
                group,
                lambda: None,
                None,
            )
        self.assertEqual((saved, model.call_count), (1, 2))
        self.assertEqual(
            self.db.execute(
                "select summary from hermes_drafts where number=1"
            ).fetchone()[0],
            "Vorhandener Entwurf Holz",
        )
