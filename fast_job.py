"""One detached local analysis per library. No HTTP listener or API secrets."""

import json
import os
import subprocess
import sys
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Thread

import batch_metrics as metrics
import fast_analysis as engine
import hermes_library as lib
import page_pipeline
from semantic_index import Index

CONFIG = "llama-batch.json"
STATE = "llama-progress.json"
STOP = "llama-pause"
ACTIVE = {"Start", "Indexierung", "Analyse", "Vernetzung"}


def read(root, name):
    try:
        return json.loads((root / name).read_text())
    except (OSError, ValueError):
        return {}


def write(root, name, data):
    temp = root / (name + uuid.uuid4().hex)
    temp.write_text(json.dumps(data))
    temp.replace(root / name)


@contextmanager
def lock(root, name):
    import fcntl

    with (root / name).open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise engine.Problem("Analyse läuft bereits.") from None
        yield


def status(root):
    data = read(root, STATE)
    if data.get("phase") in ACTIVE:
        try:
            with lock(root, "llama-worker.lock"):
                if time.time() - data["started"] > 25:
                    data["phase"] = "Unterbrochen"
        except engine.Problem:
            pass
    return {
        "phase": "Bereit",
        "configured": bool(read(root, CONFIG)),
        **metrics.snapshot(data, time.time()),
    }


def command(root, action, limit=None):
    if action == "status":
        current = status(root)
        return current | {"performance": metrics.details(current)}
    with lock(root, "llama-control.lock"):
        previous = status(root)
        if action == "pause":
            (root / STOP).touch()
            return previous | {"pause_requested": True}
        if not lib.access(root) or not read(root, CONFIG):
            raise engine.Problem(
                "Zuerst unter Einstellungen → Hermes-Zugriff und Schnellanalyse freigeben."
            )
        if previous["phase"] in ACTIVE:
            raise engine.Problem("Analyse läuft bereits.")
        graph_only = False
        if action == "resume":
            if previous["phase"] not in ("Pausiert", "Unterbrochen", "Fehler"):
                raise engine.Problem("Kein unterbrochener Auftrag.")
            limit = previous["limit"]
            graph_only = previous.get("graph_only", False)
            if limit and not graph_only:
                limit -= previous["attempted"]
                if limit <= 0:
                    raise engine.Problem("Umfang abgeschlossen.")
        elif action != "start" or type(limit) != int or not 0 <= limit <= 1000000:
            raise engine.Problem("Umfang fehlt. limit 0 für alle offenen Seiten.")
        (root / STOP).unlink(missing_ok=True)
        state = dict(
            phase="Start",
            graph_only=graph_only,
            started=time.time(),
            limit=limit,
            attempted=0,
            duplicates=0,
            light_pages=0,
            saved=0,
            calls=0,
            input_tokens=0,
            output_tokens=0,
            elapsed=0,
            indexed=0,
            total=0,
            run=uuid.uuid4().hex,
            **metrics.initial(),
        )
        write(root, STATE, state)
        args = [sys.executable]
        if not getattr(sys, "frozen", False):
            args.append(str(Path(__file__).with_name("app.py").resolve()))
        try:
            child = subprocess.Popen(
                [*args, "kambium-worker", state["run"]],
                env=os.environ | {"PYINSTALLER_RESET_ENVIRONMENT": "1"},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            write(
                root, STATE, state | dict(phase="Fehler", error="Start fehlgeschlagen.")
            )
            raise
        Thread(target=child.wait, daemon=True).start()
        return metrics.snapshot(state, time.time())


class Pause(Exception):
    pass


def worker(root, run):
    from library import connect, page_index

    with lock(root, "llama-worker.lock"):
        state = read(root, STATE)
        if state.get("run") != run or state.get("phase") != "Start":
            return
        config = read(root, CONFIG)

        def check():
            if (
                (root / STOP).exists()
                or not lib.access(root)
                or not config
                or config != read(root, CONFIG)
            ):
                raise Pause

        def update(**values):
            state.update(values, elapsed=round(time.time() - state["started"], 1))
            write(root, STATE, state)

        def checkpoint(n):
            state["index_seconds"] = time.monotonic() - index_start
            check()
            update(indexed=n)

        def report(usage):
            metrics.server_sample(state, usage)
            state["request_seconds"] += usage["request_seconds"]
            update(
                calls=state["calls"] + 1,
                input_tokens=state["input_tokens"]
                + int(usage.get("prompt_tokens") or 0),
                output_tokens=state["output_tokens"]
                + int(usage.get("completion_tokens") or 0),
            )

        try:
            check()
            with closing(connect(root)) as db:
                page_index(db)
                keys = [
                    tuple(r)
                    for r in db.execute(
                        """select p.doc,p.number from page_lookup p join documents d on p.doc=d.id
                left join hermes_drafts h on p.doc=h.doc and p.number=h.number where h.doc is null and not exists(select 1 from other_drafts o where o.doc=p.doc and o.number=p.number)
                order by d.standard,p.doc,p.number limit ?""",
                        (0 if state.get("graph_only") else (state["limit"] or -1),),
                    )
                ]
                update(
                    phase="Indexierung", total=len(keys), library=lib.stats(db)["pages"]
                )
                if keys:
                    if not {
                        config["model"],
                        config.get("light", config["model"]),
                    }.issubset(
                        engine.discover(
                            None
                            if config.get("runtime") == "hermes"
                            else config["port"],
                            check,
                        )
                    ):
                        raise engine.Problem(
                            "Gewähltes Modell nicht verfügbar. Modellliste aktualisieren."
                        )
                    index_start = time.monotonic()
                    index = Index(db, checkpoint)
                    update(
                        phase="Analyse", embedded=sum(map(len, index.signs.values()))
                    )
                    failures = 0
                    last = time.monotonic()
                    for group in page_pipeline.prepared(
                        root, index, keys, config["vision"], check, state
                    ):
                        check()
                        saved = page_pipeline.process(
                            db, config, group, check, report, state
                        )
                        now = time.monotonic()
                        metrics.completed(state, group, now - last)
                        last = now
                        update(
                            saved=state["saved"] + saved,
                            _last_elapsed=time.time() - state["started"],
                        )
                        if group:
                            failures = 0 if saved else failures + 1
                            if failures >= 3:
                                raise engine.Problem(
                                    "Drei Gruppen ohne gültigen Entwurf. JSON-Ausgabe und Denkmodus prüfen."
                                )
                import knowledge

                update(phase="Vernetzung", indexed=0, graph_only=True)
                knowledge.rebuild(db, check, lambda n: update(indexed=n))
                update(phase="Beendet")
        except Pause:
            update(phase="Pausiert")
        except engine.Problem as e:
            update(phase="Fehler", error=str(e))
        except Exception as e:
            update(
                phase="Fehler",
                error=f"{type(e).__name__} · Originale, Server und Bibliothek prüfen.",
            )
