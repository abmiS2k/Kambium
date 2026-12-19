"""PDFium rendering, normalised page positions and local Tesseract OCR."""

import io
import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import pypdfium2 as engine
import pypdfium2.raw as raw
import tesserocr
from PIL import Image, ImageChops

DATA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "tessdata"


def png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


@dataclass
class Mark:
    kind: str
    box: tuple


class Document(engine.PdfDocument):
    def __getitem__(self, index):
        return Page(self.get_page(index))


def open(path=None, *, stream=None):
    return Document(stream if stream is not None else path)


class Page:
    def __init__(self, page):
        self.page = page
        self.width, self.height = page.get_size()
        self.bounds = page.get_bbox()
        self.rotation = page.get_rotation()
        if (
            min(self.width, self.height) <= 0
            or self.bounds[0] >= self.bounds[2]
            or self.bounds[1] >= self.bounds[3]
        ):
            raise ValueError("Ungültiges Seitenformat")

    def norm(self, box):
        x, y, r, t = box
        l, b, right, top = self.bounds
        a, c = (x - l) / (right - l), (r - l) / (right - l)
        d, f = (top - t) / (top - b), (top - y) / (top - b)
        if self.rotation == 90:
            return 1 - f, a, 1 - d, c
        if self.rotation == 180:
            return 1 - c, 1 - f, 1 - a, 1 - d
        if self.rotation == 270:
            return d, 1 - c, f, 1 - a
        return a, d, c, f

    def render(self, scale, annotations=True):
        scale = min(scale, 5500 / max(self.width, self.height))
        bitmap = self.page.render(scale=scale, draw_annots=annotations)
        try:
            return bitmap.to_pil().convert("RGB")
        finally:
            bitmap.close()

    def png(self, long_edge):
        return png(self.render(long_edge / max(self.width, self.height)))

    def get_text(self):
        tp = self.page.get_textpage()
        try:
            return tp.get_text_bounded().replace("\r\n", "\n")
        finally:
            tp.close()

    def words(self):
        tp = self.page.get_textpage()
        words = []
        chars = []
        bounds = []

        def flush():
            if bounds:
                x, y, r, t = zip(*bounds)
                box = self.norm((min(x), min(y), max(r), max(t)))
                words.append(["".join(chars), *[round(v, 6) for v in box]])
            chars.clear()
            bounds.clear()

        try:
            for i in range(tp.count_chars()):
                value = raw.FPDFText_GetUnicode(tp, i)
                if not value or value > 0x10FFFF or 0xD800 <= value <= 0xDFFF:
                    continue
                char = chr(value)
                if char.isspace():
                    flush()
                else:
                    chars.append(char)
                    try:
                        bounds.append(tp.get_charbox(i))
                    except engine.PdfiumError:
                        pass
            flush()
            return words
        finally:
            tp.close()

    @cached_property
    def graphics(self):
        images = []
        drawing = False
        for obj in self.page.get_objects(
            filter=[raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_PATH]
        ):
            if obj.type == raw.FPDF_PAGEOBJ_PATH:
                drawing = True
                continue
            l, b, r, t = self.norm(obj.get_bounds())
            w, h = obj.get_px_size()
            if self.rotation in (90, 270):
                w, h = h, w
            dx, dy = r - l, t - b
            if dx > 0 and dy > 0:
                area = max(0, min(1, r) - max(l, 0)) * max(0, min(1, t) - max(b, 0))
                images.append(
                    (area, min(w / (dx * self.width), h / (dy * self.height)) * 72)
                )
        return images, drawing

    def marks(self):
        kinds = {raw.FPDF_ANNOT_INK: "Ink", raw.FPDF_ANNOT_STAMP: "Stamp"}
        marks = []
        for i in range(raw.FPDFPage_GetAnnotCount(self.page)):
            a = raw.FPDFPage_GetAnnot(self.page, i)
            if not a:
                continue
            try:
                kind = kinds.get(raw.FPDFAnnot_GetSubtype(a))
                rect = raw.FS_RECTF()
                if kind and raw.FPDFAnnot_GetRect(a, rect):
                    marks.append(
                        Mark(
                            kind,
                            self.norm((rect.left, rect.bottom, rect.right, rect.top)),
                        )
                    )
            finally:
                raw.FPDFPage_CloseAnnot(a)
        return marks

    def handwriting(self, marks):
        # Keep just pixels changed by annotations inside ink/stamp bounds.
        scale = min(4, 3600 / max(self.width, self.height))
        annotated = self.render(scale)
        diff = ImageChops.difference(annotated, self.render(scale, False)).convert("L")
        out = Image.new("RGB", annotated.size, "white")
        w, h = out.size
        for mark in marks:
            l, t, r, b = mark.box
            rect = (
                max(0, int(l * w) - 4),
                max(0, int(t * h) - 4),
                min(w, int(r * w) + 5),
                min(h, int(b * h) + 5),
            )
            if rect[0] < rect[2] and rect[1] < rect[3]:
                out.paste(
                    annotated.crop(rect),
                    rect,
                    diff.crop(rect).point(lambda x: 255 if x else 0),
                )
        bounds = ImageChops.invert(out).getbbox()
        if not bounds:
            raise ValueError("Keine sichtbaren Markierungen")
        from PIL import ImageOps

        return png(ImageOps.expand(out.crop(bounds), 20, fill="white"))

    def extract(self, force=False):
        text = self.get_text()
        images, drawing = self.graphics
        broken = (
            sum(ord(c) < 32 and c not in "\r\t\n" or c == "�" for c in text)
            > len(text) * 0.02
        )
        if not (
            force
            or broken
            or any(area > 0.38 for area, _ in images)
            or (len(text.strip()) < 35 and (images or drawing))
        ):
            return "PDF", text, self.words()
        image = self.render(190 / 72)
        w, h = image.size
        boxes = []
        with tesserocr.PyTessBaseAPI(
            path=str(DATA), lang="deu+eng", psm=tesserocr.PSM.AUTO
        ) as api:
            api.SetImage(image)
            api.SetSourceResolution(190)
            text = api.GetUTF8Text()
            for line in api.GetTSVText(0).splitlines():
                fields = line.split("\t", 11)
                if len(fields) != 12 or fields[0] != "5" or not fields[11].strip():
                    continue
                x, y, dx, dy = map(int, fields[6:10])
                boxes.append([fields[11], x / w, y / h, (x + dx) / w, (y + dy) / h])
        return "OCR", text, boxes
