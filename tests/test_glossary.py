import tempfile
import unittest
from pathlib import Path

from app import QApplication, Window
from library import connect, digest, ingest
from quality import confirm
from retrieval import directory, matching_aliases, page_index, search, stored_analyses
from sample_pdf import Sample
from structure import remove_entries


class Glossary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        file = self.root / "Technik.pdf"
        with Sample() as d:
            for text in [
                "Schubkasten aus Holz",
                "Schublade aus Holz",
                "Medium density fibreboard",
                "MDF Platte",
                "Holz",
                "Rahmenholz (auch: Friesholz)",
                "Friesholz",
                "Feuchtigkeit",
            ]:
                d.new_page().insert_text((45, 75), text)
            d.save(file)
        ingest(self.root, file)
        self.key = digest(file)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute(
                "update pages set notes='Schublade',model='Demo' where number=5"
            )
            self.db.execute(
                "update pages set notes='Falschwort (auch: Feuchtigkeit)',model='Demo' where number=8"
            )
        page_index(self.db)

    def numbers(self, q, **options):
        return [r["number"] for r in search(self.db, q, **options)[2]]

    def test_rank(self):
        self.assertEqual(self.numbers("Schublade"), [2, 1, 5])
        self.assertEqual(set(self.numbers("Schubladen")), {1, 2, 5})
        self.assertEqual(self.numbers("Schublade", synonyms=False), [2, 5])
        self.assertEqual(self.numbers("Schublade Holz", scope="body"), [2, 1])
        self.assertEqual(self.numbers("Schubkasten", scope="notes"), [5])
        self.assertEqual(self.numbers("Schub"), [1, 2, 5])
        _, words, groups = search(self.db, "Schublade", grouped=True, doc=self.key)
        self.assertEqual(next(groups)["numbers"], "2,1,5")
        pid = self.db.execute("select rowid from pages where number=1").fetchone()[0]
        self.assertEqual(matching_aliases(self.db, pid, words, "all"), ["Schubkasten"])
        self.assertEqual(
            stored_analyses(self.root / "library.sqlite", "drawer")[0]["synonyms"],
            ["Schublade"],
        )

    def test_mixed_source_ranking(self):
        with self.db:
            self.db.execute(
                "update pages set notes='Schublade',model='Demo' where number=1"
            )
        _, _, rows = search(self.db, "Schublade")
        self.assertEqual(
            [(r["number"], r["indirect"], r["expanded"]) for r in rows],
            [(2, 0, 0), (1, 0, 1), (5, 1, 0)],
        )
        self.assertEqual(self.numbers("SIA 241 Schublade"), [2, 1, 5])

    def test_umlaut(self):
        with self.db:
            self.db.execute(
                "update pages set body='Schubkästen aus Holz' where number=1"
            )
        _, words, rows = search(self.db, "Schubladen", scope="body")
        hit = next(r for r in rows if r["number"] == 1)
        self.assertEqual(
            matching_aliases(self.db, hit["pid"], words, "body"), ["Schubkästen"]
        )

    def test_phrases(self):
        self.assertEqual(self.numbers("MDF"), [4, 3])
        self.assertEqual(self.numbers("medium density fibreboard"), [3, 4])
        self.assertEqual(self.numbers("Mitteldichte Faserplatte Platte"), [4])
        self.assertEqual(self.numbers("Falschwort", scope="body"), [])
        self.assertEqual(self.numbers("Falschwort"), [8])
        self.assertEqual(self.numbers("Rahmenholz"), [6, 7])
        self.assertIn(
            (("Rahmenholz", "Friesholz"), 2, "Aus PDF"), list(directory(self.db))
        )

    def test_lifecycle(self):
        confirm(self.db, self.key, 1, "Testwort (engl. Feuchtigkeit)")
        self.assertIn(8, self.numbers("Testwort"))
        confirm(self.db, self.key, 1, "")
        self.assertEqual(self.numbers("Testwort"), [])
        self.db.executescript("drop trigger clear_term_pairs; drop table term_pairs;")
        legacy = connect(self.root)
        legacy.close()
        self.assertEqual(self.numbers("Rahmenholz"), [6, 7])
        remove_entries(self.db, [self.key])
        self.assertEqual(
            self.db.execute("select count(*) from term_pairs").fetchone()[0], 0
        )

    def test_dialog(self):
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()

        w.open_glossary()
        app.processEvents()
        self.assertEqual(w.stack.currentIndex(), 4)
        w.term_query.setText("drawer")
        w.term_go.click()
        self.assertEqual(w.query.text(), "Schublade")
        w.goto_page(1)
        self.assertIn("Schubkasten", w.alias_hint.text())
        self.assertIn("schubkasten", w.mark_words)
        w.synonyms.setChecked(False)
        self.assertEqual(w.matches[self.key], [2, 5])

    def test_abbreviations(self):
        from retrieval import abbreviations, extract_abbreviations

        self.assertEqual(
            extract_abbreviations(
                "FAZ = Frühester Anfangszeitpunkt\nGesamtpuffer (GP)\nDie persönliche Schutzausrüstung (PS)\nBSH (Brettschichtholz)\nGP = SAZ - FAZ\nA = Attraktiv / Aktiv\nOberfläche (PDF)"
            ),
            {
                ("Frühester Anfangszeitpunkt", "FAZ"),
                ("Gesamtpuffer", "GP"),
                ("persönliche Schutzausrüstung", "PS"),
                ("Brettschichtholz", "BSH"),
            },
        )
        with self.db:
            self.db.execute("update pages set body='ZP = Zeitpuffer' where number=6")
            self.db.execute(
                "update pages set body='ZP = Zwischenprüfung' where number=7"
            )
            self.db.execute("drop index term_abbreviations")
        legacy = connect(self.root)
        legacy.close()
        self.assertEqual(len([g for g, _ in abbreviations(self.db) if g[0] == "ZP"]), 2)
        self.assertEqual(self.numbers("ZP"), [6, 7])
        self.assertFalse(self.numbers("SIA"))
        app = QApplication.instance() or QApplication([])
        w = Window(self.root)
        self.addCleanup(w.close)
        w.show()
        w.links[6].click()
        app.processEvents()
        d = w.abbreviations
        d.term_query.setText("zeitpuffer")
        self.assertEqual(d.term_title.text(), "ZP")
        self.assertIn("Technik.pdf · S. 6", d.citations[0].text())
        d.citations[0].click()
        self.assertEqual(w.row["number"], 6)
        w.navigate(6)
        d.term_query.setText("mdf")
        self.assertIn("Mitteldichte Faserplatte", d.term_alias.text())
        d.term_go.click()
        self.assertEqual(w.query.text(), "MDF")
        remove_entries(self.db, [self.key])
        self.assertFalse([g for g, _ in abbreviations(self.db) if g[0] == "ZP"])

    def test_startup_with_hyphenated_definitions(self):
        from retrieval import extract_abbreviations

        for sep in (" - ", "- ", " -", "--", "  -  ", " - - "):
            full = f"Holz{sep}Werkstoff"
            self.assertEqual(
                extract_abbreviations(f"{full} (HW)"), {(" ".join(full.split()), "HW")}
            )
        # Simulate an existing library before its first abbreviation scan.
        with self.db:
            self.db.execute("drop index term_abbreviations")
            self.db.execute(
                "update pages set body='Holz - Werkstoff (HW)' where number=1"
            )
        for _ in range(2):
            db = connect(self.root)
            try:
                self.assertEqual(
                    db.execute(
                        "select count(*) from term_pairs where alias='HW'"
                    ).fetchone()[0],
                    1,
                )
                self.assertEqual(
                    db.execute("select count(*) from pages").fetchone()[0], 8
                )
            finally:
                db.close()
