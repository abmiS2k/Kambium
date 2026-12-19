"""Tiny, deterministic PDF fixtures for unit tests and the packaged self-test."""

from pathlib import Path


class Sheet:
    def __init__(self):
        self.content = []
        self.ink = []

    def insert_text(self, point, text, fontsize=12):
        x, y = point
        encoded = text.encode("cp1252").hex()
        self.content.append(f"BT /F {fontsize} Tf {x} {842 - y} Td <{encoded}> Tj ET")

    def add_ink_annot(self, strokes):
        self.ink.extend(strokes)


class Sample:
    def __enter__(self):
        self.pages = []
        return self

    def __exit__(self, *args):
        pass

    def new_page(self):
        p = Sheet()
        self.pages.append(p)
        return p

    def save(self, path):
        objs = [
            "<< /Type /Catalog /Pages 2 0 R >>",
            "",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        ]
        kids = []
        for page in self.pages:
            content = "\n".join(page.content)
            objs.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
            stream = len(objs)
            annots = []
            for stroke in page.ink:
                coords = " ".join(f"{x} {842 - y}" for x, y in stroke)
                pathdata = (
                    " ".join(
                        f"{x} {842 - y} {'l' if i else 'm'}"
                        for i, (x, y) in enumerate(stroke)
                    )
                    + " S"
                )
                objs.append(
                    f"<< /Type /XObject /Subtype /Form /BBox [0 0 595 842] /Length {len(pathdata)} >>\nstream\n{pathdata}\nendstream"
                )
                objs.append(
                    f"<< /Type /Annot /Subtype /Ink /Rect [0 0 595 842] /InkList [[{coords}]] /AP << /N {len(objs)} 0 R >> >>"
                )
                annots.append(f"{len(objs)} 0 R")
            objs.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F 3 0 R >> >> /Contents {stream} 0 R /Annots [{' '.join(annots)}] >>"
            )
            kids.append(f"{len(objs)} 0 R")
        objs[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(kids)}] >>"
        data = bytearray(b"%PDF-1.5\n")
        offsets = []
        for i, obj in enumerate(objs, 1):
            offsets.append(len(data))
            data.extend(f"{i} 0 obj\n{obj}\nendobj\n".encode())
        start = len(data)
        data.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
        for offset in offsets:
            data.extend(f"{offset:010} 00000 n \n".encode())
        data.extend(
            f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        )
        Path(path).write_bytes(data)
