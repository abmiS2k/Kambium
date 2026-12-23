import unittest
import test_core
from sample_pdf import Sample
from library import ingest
import knowledge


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
