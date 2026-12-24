"""Locate the equation in the indexed words and render its original PDF pixels."""

import json
import re
import unicodedata

import pdf_backend as pdf
from structure import resolve_pdf

SYMBOLS = str.maketrans(
    {
        "π": "pi",
        "·": "*",
        "×": "*",
        "−": "-",
        "÷": "/",
        "²": "**2",
        "³": "**3",
        "^": "**",
        "√": "sqrt",
        ",": ".",
    }
)


def compact(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text).translate(SYMBOLS))


def bounds(expr, boxes):
    target = compact(expr)
    lhs = target.partition("=")[0]
    for start, (word, *_) in enumerate(boxes):
        if not compact(word).split(":")[-1].startswith(lhs):
            continue
        text = ""
        for end in range(start, min(start + 100, len(boxes))):
            token = compact(boxes[end][0])
            if end == start:
                token = token.split(":")[-1]
            if token in ("x", "X") and target[len(text) :].startswith("*"):
                token = "*"
            text += token
            if not target.startswith(text):
                break
            if text == target:
                _, left, top, right, bottom = zip(*boxes[start : end + 1])
                if end + 1 < len(boxes):
                    following, _, y, _, v = boxes[end + 1]
                    if (
                        y < max(bottom)
                        and v > min(top)
                        and compact(following).startswith(("+", "-", "*", "/", "="))
                    ):
                        break
                height = max(bottom) - min(top)
                if 0 < height < 0.15 and min(left) < max(right):
                    return (
                        max(0, min(left) - 0.035),
                        max(0, min(top) - max(0.024, height * 1.25)),
                        min(1, max(right) + 0.035),
                        min(1, max(bottom) + max(0.024, height * 1.25)),
                    )
                break


def excerpt(root, db, key, number, expr):
    row = db.execute(
        "select boxes from pages where rowid=(select pid from page_lookup where doc=? and number=?)",
        (key, number),
    ).fetchone()
    if not row or not row[0]:
        return
    region = bounds(expr, json.loads(row[0]))
    if not region:
        return
    with pdf.open(resolve_pdf(root, db, key)) as doc:
        page = doc[number - 1]
        # Crop in the same oriented coordinate system as the page viewer.
        import math

        image = page.render(3200 / max(page.width, page.height))
        x, y, u, v = region
        return image.crop(
            (
                math.floor(x * image.width),
                math.floor(y * image.height),
                math.ceil(u * image.width),
                math.ceil(v * image.height),
            )
        )
