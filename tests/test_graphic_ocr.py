import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pypdfium2 as engine
import tesserocr
from PIL import Image, ImageDraw, ImageFont

import pdf_backend as pdf
from analysis_local import analyze
from graphics_analysis import scan_graphics
from imports import import_batch
from library import connect, digest, search
from quality import confirm
from sample_pdf import Sample
from structure import remove_entries


def picture():
    pix = Image.new("RGB", (800, 180), "white")
    ImageDraw.Draw(pix).text(
        (45, 50), "Schnittbreite 240 mm", fill="black", font=ImageFont.load_default(60)
    )
    return pix


def mixed(path):
    with Sample() as doc:
        doc.new_page().insert_text(
            (50, 90), "Beschreibung der normalen Textseite mit digitalem Inhalt", 14
        )
        doc.new_page().insert_text((50, 90), "Reine Textseite")
        doc.save(path)
    with pdf.open(path) as doc:
        page = doc.get_page(0)
        image = engine.PdfImage.new(doc)
        stream = io.BytesIO()
        picture().save(stream, "JPEG")
        stream.seek(0)
        image.load_jpeg(stream, inline=True)
        image.set_matrix(engine.PdfMatrix(300, 0, 0, 67.5, 80, 460))
        page.insert_obj(image)
        page.gen_content()
        out = io.BytesIO()
        doc.save(out)
    path.write_bytes(out.getvalue())


def quiet(*_):
    pass


class TestGraphics(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "db"
        self.path = self.root.parent / "Grössen.pdf"
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        mixed(self.path)
        self.key = digest(self.path)

    def scan(self, vision=None):
        return scan_graphics(self.root, quiet, lambda: False, quiet, vision=vision)

    def test_mixed(self):
        import_batch(self.root, [self.path], quiet, workers=2)
        self.assertEqual(search(self.db, "Schnittbreite")[2][0]["number"], 1)
        body, boxes, method = self.db.execute(
            "select body,boxes,method from pages where number=1"
        ).fetchone()
        self.assertEqual(method, "PDF + OCR")
        self.assertEqual(body.count("Beschreibung"), 1)
        self.assertIn("240 mm", body)
        label = next(b for b in json.loads(boxes) if b[0] == "Schnittbreite")
        self.assertTrue(0.13 < label[1] < 0.20 and 0.37 < label[2] < 0.47)
        self.scan()
        self.assertEqual(
            self.db.execute("select body from pages where number=1").fetchone()[0], body
        )

    def test_backfill(self):
        with patch.object(pdf.Page, "graphic_words", return_value=("", [])):
            import_batch(self.root, [self.path], quiet, workers=1)
        confirm(self.db, self.key, 1, "Eiche")
        self.assertFalse(search(self.db, "Schnittbreite")[2])
        self.scan()
        self.assertTrue(search(self.db, "Schnittbreite")[2])
        confirm(self.db, self.key, 1, "Ahorn")
        self.assertFalse(search(self.db, "Eiche")[2])
        self.assertTrue(search(self.db, "Ahorn")[2])

    @patch("analysis_local.request")
    def test_opt_in(self, req):
        import_batch(self.root, [self.path], quiet, workers=1)
        req.assert_not_called()
        req.side_effect = [
            {"capabilities": ["vision"]},
            {"response": "Kreissäge mit Anschlag"},
        ]
        import_batch(
            self.root, [self.path], quiet, workers=1, vision=("Ollama", "test")
        )
        self.assertEqual(req.call_count, 2)
        # Verify the actual model input contains the readable embedded graphic.
        data = base64.b64decode(req.call_args.args[1]["images"][0])
        with (
            Image.open(io.BytesIO(data)) as page,
            tesserocr.PyTessBaseAPI(
                path=str(pdf.DATA), lang="deu+eng", psm=tesserocr.PSM.SPARSE_TEXT
            ) as api,
        ):
            w, h = page.size
            api.SetImage(
                page.crop((int(0.12 * w), int(0.36 * h), int(0.66 * w), int(0.47 * h)))
            )
            self.assertIn("Schnittbreite 240 mm", api.GetUTF8Text())
        self.assertTrue(search(self.db, "Kreissäge", scope="notes")[2])
        req.side_effect = [{}, {"response": "Zusammenfassung"}]
        analyze(self.root, self.key, "text", number=1, missing=True)
        self.assertTrue(search(self.db, "Zusammenfassung", scope="notes")[2])
        self.assertTrue(search(self.db, "Kreissäge", scope="notes")[2])
        remove_entries(self.db, [self.key])
        self.assertFalse(self.db.execute("select * from graphic_notes").fetchall())

    def test_standalone(self):
        for ext in ("jpeg", "png"):
            path = self.path.with_suffix("." + ext)
            picture().save(path)
            original = digest(path)
            import_batch(self.root, [path], quiet, workers=2)
            self.assertEqual(digest(path), original)
            doc = self.db.execute(
                "select doc from originals where path=?", (str(path.resolve()),)
            ).fetchone()[0]
            self.assertTrue(search(self.db, "Schnittbreite", doc)[2])
            self.assertEqual(digest(self.root / "pdf" / (doc + ".pdf")), doc)
            self.assertIn(
                "1 Duplikate", import_batch(self.root, [path], quiet, workers=1)
            )

    @patch("analysis_local.request", return_value={"capabilities": ["completion"]})
    def test_text_only_model_does_not_block_ocr(self, request):
        with patch.object(pdf.Page, "graphic_words", return_value=("", [])):
            import_batch(self.root, [self.path], quiet, workers=1)
        report = self.scan(("Ollama", "text"))
        self.assertIn("Bildmodell nicht verfügbar", report)
        self.assertTrue(search(self.db, "Schnittbreite")[2])
        request.assert_called_once_with("show", {"model": "text"})

    def test_vector_and_scope(self):
        drawing = self.path.with_name("Detail.pdf")
        with Sample() as doc:
            p = doc.new_page()
            p.insert_text(
                (55, 75), "Technische Zeichnung mit einer normalen Beschriftung"
            )
            p.content.append("100 200 300 300 re S")
            doc.save(drawing)
        import_batch(self.root, [drawing, self.path], quiet, workers=1)
        with patch("graphics_analysis.local_reader") as build:
            build.return_value.return_value = "Bildbeschreibung · Testzeichnung"
            scan_graphics(
                self.root,
                quiet,
                lambda: False,
                quiet,
                keys={digest(drawing)},
                vision=("Ollama", "vision"),
            )
            build.return_value.assert_called_once()
            self.assertEqual(
                search(self.db, "Testzeichnung")[2][0]["doc"], digest(drawing)
            )

    def test_line_graph(self):
        with Sample() as doc:
            page = doc.new_page()
            page.content.append(
                "90 300 m 90 550 l S 90 300 m 430 300 l S 120 300 m 120 420 l S"
            )
            doc.save(self.path)
        with pdf.open(self.path) as doc:
            self.assertTrue(pdf.Page(doc.get_page(0)).visual)
