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

import analysis_inventory as inventory
import batch_metrics as metrics
import fast_analysis as engine
import hermes_library as lib
import page_pipeline
from semantic_index import Index

CONFIG = "llama-batch.json"
STATE = "llama-progress.json"
STOP = "llama-pause"
SOURCE_LOCK = "automatic-sources.lock"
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


def active(root):
    return status(root)["phase"] in ACTIVE


def wait_for_sources(root, check):
    # Start is already visible. Let any automatic import roll back its current
    # document and shut down the OCR pool before opening the analysis index.
    while True:
        check()
        try:
            with lock(root, SOURCE_LOCK):
                return
        except engine.Problem:
            time.sleep(0.15)


def command(root, action, limit=None, scope="open"):
    if scope not in inventory.SCOPES or (action != "start" and scope != "open"):
        raise engine.Problem("Ungültige Seitenauswahl.")

    if action == "status":
        current = status(root)
        from library import connect

        model = read(root, CONFIG).get("model", "")
        with closing(connect(root)) as db:
            return current | {
                "performance": metrics.details(current),
                "current_model": model,
                **inventory.summary(db, model),
            }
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
        benchmark = action == "benchmark"
        if benchmark:
            if previous["phase"] in (
                "Pausiert",
                "Unterbrochen",
                "Fehler",
            ) and not previous.get("benchmark"):
                raise engine.Problem(
                    "Bitte den unterbrochenen Auftrag zuerst abschliessen."
                )
            action, limit = "start", 3
        graph_only = False
        task = uuid.uuid4().hex
        continuing = False
        model = read(root, CONFIG).get("model", "")
        if action == "resume":
            if previous["phase"] not in ("Pausiert", "Unterbrochen", "Fehler"):
                raise engine.Problem("Kein unterbrochener Auftrag.")
            if previous.get("benchmark"):
                raise engine.Problem("Vergleich bitte neu starten.")
            scope = previous.get("scope", "open")
            continuing = previous.get("queue_ready", False)
            if continuing:
                task = previous["task"]
            if (
                scope != "open"
                and previous.get("task_model", previous.get("model")) != model
                and not previous.get("graph_only")
            ):
                raise engine.Problem(
                    "Modell geändert. Für eine Neuanalyse bitte das ursprüngliche Modell wählen."
                )
            limit = previous["limit"]
            graph_only = previous.get("graph_only", False)
            if limit and not graph_only:
                limit -= previous["attempted"] - previous.get("deferred", 0)
                if limit <= 0:
                    raise engine.Problem("Umfang abgeschlossen.")
        elif action != "start" or type(limit) != int or not 0 <= limit <= 1000000:
            raise engine.Problem("Umfang fehlt. limit 0 für alle offenen Seiten.")
        (root / STOP).unlink(missing_ok=True)
        state = dict(
            phase="Start",
            audit_version=1,
            benchmark=benchmark,
            graph_only=graph_only,
            scope=scope,
            model=model,
            task=task,
            continue_queue=continuing,
            queue_ready=continuing,
            started=time.time(),
            limit=limit,
            deferred=previous.get("deferred", 0) if graph_only else 0,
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
        if graph_only:
            # A graph restart has no model calls of its own.
            state["task_model"] = previous.get("task_model", previous.get("model"))
            state["pass_saved"] = previous.get("pass_saved", previous["saved"])
            state["rejections"] = previous.get("rejections", [])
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
            if usage.get("failed"):
                state["failed_calls"] = state.get("failed_calls", 0) + 1
            if "rejection" in usage:
                state.setdefault("rejections", []).append(usage["rejection"])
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
            wait_for_sources(root, check)
            with closing(connect(root)) as db:
                page_index(db)
                state.setdefault("task", run)
                state.setdefault("scope", "open")
                if state.get("model", config["model"]) != config["model"]:
                    raise engine.Problem("Modell geändert. Auftrag erneut starten.")
                lean = engine.compact_mode(config)
                state["lean"] = lean
                if state.get("benchmark"):
                    from local_benchmark import run as trial

                    trial(root, db, config | dict(lean=lean), check, update, report)
                    return
                keys = inventory.select(db, state, config["model"])
                update(
                    phase="Indexierung",
                    total=len(keys),
                    library=lib.stats(db)["pages"],
                    queue_ready=True,
                )
                run_config = (
                    config
                    if state["scope"] == "open"
                    else config
                    | {
                        "replace": True,
                        "_fresh": {},
                        "allow_light": bool(config.get("light_reanalysis"))
                        and state["scope"] in ("all", "incomplete"),
                    }
                )
                run_config = run_config | dict(
                    lean=lean, _audit=(run, state["started"], state["scope"])
                )
                if keys:
                    if not {
                        config["model"],
                        config.get("light", config["model"])
                        if state["scope"] == "open" or run_config.get("allow_light")
                        else config["model"],
                    }.issubset(
                        engine.discover(
                            None
                            if config.get("runtime") == "hermes"
                            else "rapid-mlx"
                            if config.get("runtime") == "rapid-mlx"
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
                        root, index, keys, config["vision"], check, state, lean=lean
                    ):
                        check()
                        deferred = set()
                        saved = page_pipeline.process(
                            db,
                            run_config | {"_deferred": deferred},
                            group,
                            check,
                            report,
                            state,
                        )
                        pos = state["attempted"]
                        batch_keys = keys[pos : pos + max(1, len(group))]
                        # Leave rejected pages in the durable queue, with their
                        # existing analysis and provenance completely unchanged.
                        inventory.finish_group(
                            db,
                            [
                                (doc, n)
                                for doc, n in batch_keys
                                if f"{doc}:{n}" not in deferred
                            ],
                            state["task"],
                        )
                        if deferred:
                            for item in state.get("rejections", []):
                                if item["ref"] in deferred:
                                    item["deferred"] = True
                        state["deferred"] += len(deferred)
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
                                    "HTTP 422 · Wiederholte Ablehnung. Modell und Kontext prüfen."
                                    if deferred
                                    else "Drei Gruppen ohne gültigen Entwurf. JSON-Ausgabe und Denkmodus prüfen."
                                )
                import knowledge

                update(phase="Vernetzung", indexed=0, graph_only=True)
                knowledge.rebuild(db, check, lambda n: update(indexed=n))
                if state.get("deferred"):
                    update(
                        phase="Pausiert",
                        graph_only=False,
                        network_updated=True,
                        error="HTTP 422 · Alle anderen Seiten bearbeitet. Fortsetzen versucht nur die zurückgestellten Seiten erneut.",
                    )
                else:
                    update(phase="Beendet", graph_only=False, network_updated=True)
        except Pause:
            update(phase="Pausiert")
        except engine.Problem as e:
            update(phase="Fehler", error=str(e))
        except Exception as e:
            update(
                phase="Fehler",
                error=f"{type(e).__name__} · Originale, Server und Bibliothek prüfen.",
            )
