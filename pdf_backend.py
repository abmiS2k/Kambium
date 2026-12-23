"""PDFium rendering, normalised page positions and local Tesseract OCR."""

import io
import sys
from contextlib import nullcontext
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import pypdfium2 as engine
import pypdfium2.raw as raw
import tesserocr
from PIL import Image, ImageChops, ImageDraw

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
        self.margin_only = True
        self.art_bounds = []
        self.nested_art = False
        images = []
        drawing = False
        paths = 0
        substantial = False
        strokes = []
        for obj in self.page.get_objects(
            filter=[raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_PATH]
        ):
            self.nested_art |= bool(getattr(obj, "level", 0))
            if (
                len(self.art_bounds) < 512
                or obj.type == raw.FPDF_PAGEOBJ_IMAGE
                or paths < 12
            ):
                bounds = self.norm(obj.get_bounds())
                if len(self.art_bounds) < 512:
                    self.art_bounds.append(bounds)
                else:
                    self.nested_art = True
            else:
                self.nested_art = True
            if obj.type == raw.FPDF_PAGEOBJ_PATH:
                drawing = True
                paths += 1
                if not substantial and paths < 12:
                    x, y, u, v = bounds
                    # Thin axes and bars may only form a diagram together.
                    if max(u - x, v - y) > 0.04 and min(u - x, v - y) < 0.04:
                        strokes.append((x, y, u, v))
                    substantial = (
                        0.012 < (u - x) * (v - y) < 0.92 and min(u - x, v - y) > 0.04
                    )
                continue
            l, b, r, t = bounds
            w, h = obj.get_px_size()
            if self.rotation in (90, 270):
                w, h = h, w
            dx, dy = r - l, t - b
            if dx > 0 and dy > 0:
                area = max(0, min(1, r) - max(l, 0)) * max(0, min(1, t) - max(b, 0))
                if area > 0.035 or not (t <= 0.12 or b >= 0.88):
                    self.margin_only = False
                images.append(
                    (area, min(w / (dx * self.width), h / (dy * self.height)) * 72)
                )
        if len(strokes) >= 3:
            left, top, right, bottom = zip(*strokes)
            substantial |= (
                max(right) - min(left) > 0.12 and max(bottom) - min(top) > 0.12
            )
        self._visual = (
            substantial or paths >= 12 or sum(area for area, _ in images) >= 0.004
        )
        return images, drawing

    @property
    def visual(self):
        self.graphics
        return self._visual

    def graphic_words(self, boxes, image=None, engine_api=None):
        """Read isolated labels on the visible page, excluding known text and annotations."""
        if image is None:
            image = self.render(230 / 72, annotations=False)
        w, h = image.size
        gray = image.convert("L")
        pen = ImageDraw.Draw(gray)
        for _, x, y, u, v in boxes:
            if x < u and y < v:
                pen.rectangle(
                    (int(x * w) - 2, int(y * h) - 2, int(u * w) + 2, int(v * h) + 2),
                    fill=255,
                )
        # Tighten the OCR pass around remaining ink, not the whole white page.
        bounds = gray.point([255] * 221 + [0] * 35).getbbox()
        if not bounds:
            return "", []
        left, top, right, bottom = bounds
        left, top = max(0, left - 15), max(0, top - 15)
        if (right - left) * (bottom - top) < w * h * 0.7:
            gray = gray.crop((left, top, min(w, right + 15), min(h, bottom + 15)))
        else:
            left = top = 0
        lines = {}
        extra = []
        with (
            nullcontext(engine_api)
            if engine_api is not None
            else tesserocr.PyTessBaseAPI(path=str(DATA), lang="deu+eng")
        ) as api:
            api.SetPageSegMode(tesserocr.PSM.SPARSE_TEXT)
            api.SetImage(gray)
            api.SetSourceResolution(max(70, round(72 * w / self.width)))
            for line in api.GetTSVText(0).splitlines():
                fields = line.split("\t", 11)
                if len(fields) != 12 or fields[0] != "5" or float(fields[10]) < 60:
                    continue
                word = fields[11].strip()
                if not word:
                    continue
                x, y, dx, dy = map(int, fields[6:10])
                x += left
                y += top
                key = tuple(fields[2:5])
                lines.setdefault(key, []).append(
                    [word, x / w, y / h, (x + dx) / w, (y + dy) / h]
                )
        text = []
        for words in lines.values():
            content = " ".join(row[0] for row in words)
            if sum(c.isalnum() for c in content) >= 2:
                text.append(content)
                extra.extend(words)
        return "\n".join(text), extra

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
        if not (force or broken or (len(text.strip()) < 35 and (images or drawing))):
            boxes = self.words()
            if self.visual:
                labels, extra = self.graphic_words(boxes)
                if extra:
                    return "PDF + OCR", text.rstrip() + "\n" + labels, boxes + extra
            return "PDF", text, boxes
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
            if self.visual:
                labels, extra = self.graphic_words(boxes, image, api)
                if extra:
                    text = (text.rstrip() + "\n" + labels).strip()
                    boxes.extend(extra)
        return "OCR", text, boxes


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")


def image_page(path):
    """Deterministic single-page PDF. Embed pixels losslessly, never modify the source."""
    import zlib

    from PIL import ImageOps

    with Image.open(path, formats=["PNG", "JPEG"]) as source:
        if (
            source.width * source.height > 40_000_000
            or getattr(source, "n_frames", 1) != 1
        ):
            raise ValueError("Bitte ein Einzelbild mit höchstens 40 Megapixeln wählen.")
        image = ImageOps.exif_transpose(source)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
        else:
            image = image.convert("RGB")
        w, h = image.size
        pixels = zlib.compress(image.tobytes(), 3)
    scale = min(1, 1600 / max(w, h))
    size = f"{w * scale:.4f} {h * scale:.4f}"
    commands = f"q {w * scale:.4f} 0 0 {h * scale:.4f} 0 0 cm /Pic Do Q".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {size}] /Resources << /XObject << /Pic 4 0 R >> >> /Contents 5 0 R >>".encode(),
        f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length {len(pixels)} >>\nstream\n".encode()
        + pixels
        + b"\nendstream",
        f"<< /Length {len(commands)} >>\nstream\n".encode() + commands + b"\nendstream",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode())
        out.write(obj)
        out.write(b"\nendobj\n")
    start = out.tell()
    out.write(b"xref\n0 6\n0000000000 65535 f \n")
    for pos in offsets:
        out.write(f"{pos:010} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    )
    return out.getvalue()
