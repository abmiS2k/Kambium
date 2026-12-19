import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import ImageChops

import pdf_backend as pdf
from sample_pdf import Sample


class Geometry(unittest.TestCase):
    def test_rotated_and_cropped(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Pläne.pdf"
            with Sample() as src:
                src.new_page().insert_text((125, 170), "Schreinerei", 28)
                src.save(path)
            for rotation in (0, 90, 180, 270):
                with self.subTest(rotation=rotation):
                    with pdf.open(path) as source:
                        page = source.get_page(0)
                        page.set_cropbox(20, 40, 500, 800)
                        page.set_rotation(rotation)
                        p = source[0]
                        mode, _, boxes = p.extract()
                        self.assertEqual(mode, "PDF")
                        image = p.render(2)
                        actual = ImageChops.invert(image).getbbox()
                        word, *box = boxes[0]
                        self.assertEqual(word, "Schreinerei")
                        for value, dim, pixel in zip(box, image.size * 2, actual):
                            self.assertAlmostEqual(value * dim, pixel, delta=4)

    def test_memory_and_ocr(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Test.pdf"
            with Sample() as src:
                src.new_page().insert_text((55, 95), "Werkvertrag", 36)
                src.save(path)
            with pdf.open(stream=path.read_bytes()) as doc:
                page = doc[0]
                mode, text, boxes = page.extract(True)
                self.assertEqual(mode, "OCR")
                self.assertIn("Werkvertrag", text)
                self.assertEqual(boxes[0][0], "Werkvertrag")
                self.assertTrue(all(0 <= v <= 1 for v in boxes[0][1:]))
                self.assertTrue(page.png(640).startswith(b"\x89PNG"))
