"""Comparable Hermes trials without writing drafts, links, or queue entries."""

import hashlib
import json
import time

import fast_analysis
from semantic_index import Index

FILE = "local-comparison.json"


def run(root, db, config, check, update, report):
    import fast_job

    ids = db.execute(
        "select doc,number from page_lookup order by doc,number"
    ).fetchall()
    if not ids:
        raise fast_analysis.Problem("Keine Seiten für den Vergleich.")
    keys = [tuple(ids[i]) for i in sorted({0, len(ids) // 2, len(ids) - 1})]
    update(phase="Indexierung", total=len(keys), library=len(ids))
    index = Index(db, lambda n: (check(), update(indexed=n)))
    update(phase="Analyse")
    sig = hashlib.sha256()
    valid = images = 0
    start = time.monotonic()
    for i, key in enumerate(keys, 1):
        check()
        sig.update(json.dumps(key).encode())
        for group in fast_analysis.groups(
            root, db, index, [key], config["vision"], check
        ):
            if group:
                _, prompt, _, image = group[0]
                sig.update(json.dumps(prompt, sort_keys=True).encode())
                sig.update(image or b"")
                images += int(bool(image))
                valid += fast_analysis.analyze(
                    db, config | {"_benchmark": True}, group, check, report
                )
        update(attempted=i, valid=valid)
    check()
    seconds = round(time.monotonic() - start, 2)
    data = fast_job.read(root, FILE)
    if data.get("sample") != sig.hexdigest():
        data = {"sample": sig.hexdigest(), "results": {}}
    name = (
        ("Rapid-MLX" if config.get("runtime") == "rapid-mlx" else "llama.cpp")
        + " · "
        + config["model"]
    )
    data["results"][name] = dict(
        seconds=seconds, images=images, valid=valid, total=len(keys)
    )
    fast_job.write(root, FILE, data)
    update(phase="Beendet", trial_seconds=seconds)


def results(root):
    from fast_job import read

    lines = []
    for name, r in read(root, FILE).get("results", {}).items():
        lines.append(
            f"{name} · {r['seconds']} s · {r['valid']}/{r['total']} gültig · {r['images']} mit Bild"
        )
    return "\n".join(lines)
