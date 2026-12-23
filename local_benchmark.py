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
    modes = ["Nur Text", "Mit Bild"] if config["vision"] else ["Nur Text"]
    update(phase="Indexierung", total=len(keys) * len(modes), library=len(ids))
    index = Index(db, lambda n: (check(), update(indexed=n)))
    update(phase="Analyse")
    sig = hashlib.sha256()
    sig.update(str(bool(config.get("lean"))).encode())
    scores = {
        mode: dict(seconds=0.0, images=0, valid=0, total=len(keys)) for mode in modes
    }
    attempted = 0
    for i, key in enumerate(keys):
        check()
        sig.update(json.dumps(key).encode())
        group = next(
            fast_analysis.groups(
                root,
                db,
                index,
                [key],
                config["vision"],
                check,
                lean=config.get("lean", False),
                force_image=True,
            )
        )
        if group:
            ref, prompt, matches, image = group[0]
            sig.update(json.dumps(prompt, sort_keys=True).encode())
            sig.update(image or b"")
        # Alternate the first variant so model warm-up is not always charged to text.
        for mode in modes if i % 2 == 0 else reversed(modes):
            check()
            score = scores[mode]
            if group and (mode == "Mit Bild" or prompt["text"]):
                bitmap = image if mode == "Mit Bild" else None
                score["images"] += int(bool(bitmap))
                start = time.monotonic()
                score["valid"] += fast_analysis.analyze(
                    db,
                    config | {"_benchmark": True},
                    [(ref, prompt, matches, bitmap)],
                    check,
                    report,
                )
                score["seconds"] += time.monotonic() - start
            attempted += 1
            update(attempted=attempted, valid=sum(v["valid"] for v in scores.values()))
    check()
    data = fast_job.read(root, FILE)
    if data.get("sample") != sig.hexdigest():
        data = {"sample": sig.hexdigest(), "results": {}}
    name = (
        ("Rapid-MLX" if config.get("runtime") == "rapid-mlx" else "llama.cpp")
        + " · "
        + config["model"]
    )
    for mode, score in scores.items():
        score["seconds"] = round(score["seconds"], 2)
        data["results"][name + " · " + mode] = score
    seconds = sum(r["seconds"] for r in scores.values())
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
