import unittest

import test_core

import knowledge
from library import ingest
from sample_pdf import Sample


class Network(unittest.TestCase):
    setUp = test_core.Core.setUp

    def extra(self, text="Beispiel Klebstoffe"):
        path = self.root / "SIA_241_2025.pdf"
        with Sample() as doc:
            doc.new_page().insert_text((40, 80), text)
            doc.save(path)
        ingest(self.root, path, True)

    def test_network(self):
        self.extra()
        self.assertEqual(knowledge.refresh(self.root), 3)
        self.assertEqual(knowledge.rebuild(self.db), 0)
        rows = knowledge.browse(self.db, "Klebstoffe")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["kind"], "Beispiel")
        links = knowledge.related(self.db, rows[0]["doc"], 1)
        self.assertEqual(links[0]["standard"], 1)
        self.db.execute("delete from documents where standard=1")
        self.assertEqual(knowledge.related(self.db, rows[0]["doc"], 1), [])

    def test_hybrid(self):
        from hybrid import lookup

        self.extra("Beispiel Holz")
        knowledge.rebuild(self.db)
        pref, _, rows = lookup(self.db, "Beispiel für Holz")
        self.assertFalse(pref)
        self.assertEqual(rows[0]["standard"], 1)
        self.assertTrue(lookup(self.db, "SIA 241 Holz")[0])
        self.db.execute(
            "insert into hermes_links values(?,1,?,1,'Test','Holz','Holz')",
            (rows[1]["doc"], rows[0]["doc"]),
        )
        self.assertEqual(lookup(self.db, "Klebstoffe")[2][-1]["related"], "Querverweis")
        self.assertEqual(len(lookup(self.db, "Klebstoffe", scope="body")[2]), 1)

    def test_review(self):
        import evidence

        self.extra("Dicke = 12 mm")
        self.db.execute(
            "update pages set body='Dicke: 1,2 cm' where doc in (select id from documents where standard=0) and number=1"
        )
        self.db.commit()
        knowledge.rebuild(self.db)
        self.assertEqual(evidence.cases(self.db), [])
        self.db.execute(
            "update pages set body='Dicke: 1,3 cm' where body='Dicke: 1,2 cm'"
        )
        self.db.commit()
        self.assertEqual(knowledge.rebuild(self.db), 1)
        (case,) = evidence.cases(self.db)
        for v in ("Widerspruch", "Anderer Kontext", "Offen"):
            evidence.decide(self.db, case, v)
            self.assertEqual(evidence.cases(self.db)[0][-1], v)
        self.assertFalse(list(evidence.extract("Dicke = 12 mm bis 15 mm")))
        self.assertIn("prüfen", evidence.confidence("OCR", "12 mm", "16 mm"))

    def test_vectors(self):
        from array import array
        from hybrid import lookup

        self.extra("Holz für den Innenausbau")
        knowledge.refresh(self.root)
        with self.db:
            self.db.execute(
                "update page_vectors set space='test', vector=?",
                (array("f", [1, 2, 3]).tobytes(),),
            )
        rows = lookup(self.db, "Klebstoffe")[2]
        self.assertEqual(rows[-1]["related"], "Ähnlicher Inhalt")
        self.assertEqual(len(list(lookup(self.db, "Klebstoffe", synonyms=False)[2])), 1)

    def test_comparison(self):
        from unittest.mock import patch
        from app import Window, QApplication
        from kambium_ui import Form, ImagePane
        import knowledge_ui

        self.extra("Holz und Klebstoffe")
        knowledge.rebuild(self.db)
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.resize(1050, 650)
        w.show()
        w.navigate(7)
        app.processEvents()
        self.assertTrue(w.network.compare.isEnabled())

        def inspect(form):
            form.push()
            app.processEvents()
            try:
                self.assertEqual(form.horizontalScrollBar().maximum(), 0)
                self.assertEqual(len(form.findChildren(ImagePane)), 2)
            finally:
                form.reject()

        with patch.object(Form, "exec", inspect):
            knowledge_ui.compare(w, w.network.source, w.network.target)
        self.assertEqual(w.stack.currentIndex(), 7)
        w.network.query.setText("unbekannterbegriff")
        w.network.load()
        self.assertFalse(w.network.compare.isEnabled())
