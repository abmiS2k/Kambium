"""Bounded page preparation, model routing and exact model-input deduplication."""

import hashlib
import json
import math
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import copy

import hermes_library as lib


def prepared(root, index, keys, vision, check, state, lean=False):
    """One reader ahead of inference. All PDFium work stays on the reader thread."""
    import fast_analysis
    from retrieval import page_index

    def read():
        with closing(sqlite3.connect(root / "library.sqlite", timeout=15)) as reader:
            reader.row_factory = sqlite3.Row
            page_index(reader)
            local = copy(index)
            local.db = reader
            timings = {"image_seconds": 0}
            for group in fast_analysis.groups(
                root, reader, local, keys, vision, check, timings, lean=lean
            ):
                yield group, timings["image_seconds"]

    source = read()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            future = pool.submit(next, source, None)
            while (result := future.result()) is not None:
                group, state["image_seconds"] = result
                future = pool.submit(next, source, None)
                yield group
        finally:
            pool.submit(source.close).result()


def edge(page, method, text):
    if method == "OCR" or not text or page.marks():
        return 1900
    if not page.visual:
        return 0
    images, drawing = page.graphics
    if drawing or re.search(
        r"\b(?:schnitt|massstab|diagramm|detail|zeichnung|schema|skizze)\b", text, re.I
    ):
        return 1900
    if len(text) > 150 and page.margin_only:
        return 0
    # Keep scans, drawings and small labels sharp. Avoid enlarging a single
    # low-resolution photo on a text-rich page beyond its native resolution.
    if len(images) == 1 and len(text) >= 150:
        area, dpi = images[0]
        if area >= 0.12 and 0 < dpi <= 90:
            return 960
    return 1600 if len(images) > 1 or len(text) < 100 else 1200


def illustration(page, method, text, lean):
    import pdf_backend

    resolution = edge(page, method, text)
    if not lean:
        return page.png(resolution) if resolution else None
    if method == "OCR" or not text or page.marks():
        return page.png(1900)
    images, drawing = page.graphics
    if page.nested_art:
        return page.png(max(resolution, 1900))
    if not resolution:
        return None
    if len(text) < 150 or not page.art_bounds:
        return page.png(resolution)
    # Avoid upscaling several low-resolution photos on text-rich pages.
    # edge() reserves 1900 for detailed figures, plans and drawings.
    if (
        len(images) > 1
        and not drawing
        and resolution == 1600
        and all(0 < dpi <= 90 for _, dpi in images)
    ):
        resolution = min(
            resolution,
            max(
                960,
                math.ceil(
                    max(page.width, page.height) * max(dpi for _, dpi in images) / 72
                ),
            ),
        )
    # Keep all artwork together with nearby labels. Only discard marginal
    # decoration when the entire graphic layer sits in the header/footer.
    boxes = page.art_bounds
    if all(b[3] <= 0.095 or b[1] >= 0.905 for b in boxes):
        if not re.search(
            r"diagramm|zeichnung|schema|skizze|massstab|schnitt", text, re.I
        ):
            return None
        return page.png(resolution)
    xs, ys, xe, ye = zip(*boxes)
    left, top = max(0, min(xs) - 0.08), max(0, min(ys) - 0.08)
    right, bottom = min(1, max(xe) + 0.08), min(1, max(ye) + 0.08)
    if left >= right or top >= bottom or (right - left) * (bottom - top) > 0.70:
        return page.png(resolution)
    image = page.render(resolution / max(page.width, page.height))
    return pdf_backend.png(
        image.crop(
            (
                int(left * image.width),
                int(top * image.height),
                min(image.width, int(right * image.width) + 1),
                min(image.height, int(bottom * image.height) + 1),
            )
        )
    )


def route(config, group):
    light = config.get("light")
    if (
        light
        and group
        and all(
            not img
            and not p["standard"]
            and len(p["text"]) < 1500
            and not re.search(r"[=±≤≥²³%]|\d+[.,]\d+", p["text"])
            for _, p, _, img in group
        )
    ):
        return config | dict(model=light)
    return config


def fingerprint(config, item):
    _, p, _, img = item
    if len(p["text"]) < 120 and not img:
        return None
    h = hashlib.sha256(
        json.dumps(
            [
                item[0].split(":")[0],
                config.get("runtime"),
                config.get("lean"),
                config["model"],
                p["standard"],
                p["text"],
                p.get("comparison"),
                [(m["ref"], quote) for m, quote in item[2]],
            ],
            ensure_ascii=False,
        ).encode()
    )
    h.update(img or b"")
    return h.digest()


def draft(db, ref):
    doc, n = ref.split(":")
    return db.execute(
        "select summary from hermes_drafts where doc=? and number=?", (doc, int(n))
    ).fetchone()


def process(db, config, group, check, report, state):
    import fast_analysis

    if config.get("replace"):
        # Only answers produced during this run can replace earlier analyses.
        if config.get("allow_light"):
            config = route(config, group)
        if config.get("light") == config["model"]:
            state["light_pages"] += len(group)
        cache = config.get("_fresh")
        if cache is None:
            return fast_analysis.analyze(db, config, group, check, report)
        todo = []
        copies = []
        signatures = {}
        for item in group:
            ref, prompt, _, image = item
            # Keep source PDF and exact comparison targets in the key.
            sig = hashlib.sha256(
                json.dumps(
                    [
                        ref.split(":")[0],
                        [(m["ref"], excerpt) for m, excerpt in item[2]],
                        config["model"],
                        {k: v for k, v in prompt.items() if k != "id"},
                    ],
                    sort_keys=True,
                ).encode()
            )
            sig.update(image or b"")
            key = sig.digest()
            if key in cache or key in signatures.values():
                copies.append((ref, key))
            else:
                signatures[ref] = key
                todo.append(item)
        fresh = {}
        saved = (
            fast_analysis.analyze(db, config | {"_answers": fresh}, todo, check, report)
            if todo
            else 0
        )
        for ref, answer in fresh.items():
            cache[signatures[ref]] = answer
        for ref, key in copies:
            check()
            if key in cache:
                text, links = cache[key]
                lib.save(
                    db,
                    ref,
                    text,
                    links,
                    replace=True,
                    keep_links=config.get("lean", False),
                    audit=config.get("_audit"),
                    model="Wiederverwendet · " + config["model"],
                )
                state["duplicates"] += 1
                saved += 1
        while len(cache) > 256:
            cache.pop(next(iter(cache)))
        return saved
    config = route(config, group)
    unique = {}
    copies = []
    todo = []
    for item in group:
        sig = fingerprint(config, item)
        if sig:
            row = db.execute(
                "select doc,number from reusable_pages where signature=?", (sig,)
            ).fetchone()
            source = f"{row[0]}:{row[1]}" if row else unique.get(sig)
            if source:
                copies.append((item[0], source))
                continue
            unique[sig] = item[0]
        todo.append(item)
    saved = fast_analysis.analyze(db, config, todo, check, report)
    if config.get("light") == config["model"]:
        state["light_pages"] += len(todo)
    for sig, ref in unique.items():
        if draft(db, ref):
            doc, n = ref.split(":")
            with db:
                db.execute(
                    "insert or replace into reusable_pages values(?,?,?)",
                    (sig, doc, int(n)),
                )
    for ref, src in copies:
        check()
        row = draft(db, src)
        if row:
            lib.save(
                db,
                ref,
                row[0],
                [],
                audit=config.get("_audit"),
                model="Wiederverwendet · " + config["model"],
            )
            state["duplicates"] += 1
            saved += 1
    return saved
