"""A bounded set of Codex clients. Only approved page content leaves the Mac."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack
from threading import Event, get_ident

from account import session
from batch import run_pages

MAX_CLIENTS = 3


def _parallel(pages, clients, model, stop, halt):
    """Reserve one client per in-flight page. Never share a protocol stream."""
    free = list(clients)
    pending = {}
    exhausted = False

    def submit(client, page, image):
        if stop():
            raise InterruptedError
        return client.generate(model, page.body, image)

    with ThreadPoolExecutor(max_workers=len(free)) as pool:
        try:
            while pending or not exhausted:
                while free and not exhausted and not stop():
                    if any(job.done() for job in pending):
                        break
                    try:
                        page, image = next(pages)
                    except StopIteration:
                        exhausted = True
                        break
                    if page is None:
                        yield page, image
                        continue
                    if stop():
                        break
                    client = free.pop()
                    pending[pool.submit(submit, client, page, image)] = (client, page)
                if not pending:
                    break
                if stop():
                    halt.set()
                done, _ = wait(pending, timeout=0.15, return_when=FIRST_COMPLETED)
                # Persist completed work before reporting errors from other requests.
                for job in sorted(done, key=lambda f: f.exception() is not None):
                    client, page = pending.pop(job)
                    yield page, job.result()
                    free.append(client)
        finally:
            halt.set()
            for future in pending:
                future.cancel()


def analyze_cloud(
    root,
    key,
    number,
    name,
    model,
    images,
    missing,
    notify,
    cancelled,
    emit,
    *,
    preferred="",
    parallel=True,
):
    halt = Event()
    owner = get_ident()

    def stop():
        # Poll the QThread only on its owner. Workers watch the shared event.
        if get_ident() == owner and cancelled():
            halt.set()
        return halt.is_set()

    with ExitStack() as stack:

        def connect_client():
            if stop():
                raise InterruptedError
            client = stack.enter_context(session(stop, preferred))
            if not name or client.account() != name:
                raise ValueError("Konto geändert. Bitte erneut bestätigen.")
            models = client.models()
            if model not in models or (images and not models[model][1]):
                raise ValueError(
                    "Modell nicht mehr verfügbar oder ohne Bildunterstützung."
                )
            return client

        def dispatch(pages, total):
            if not total:
                return
            count = min(total, MAX_CLIENTS if parallel else 1)
            notify(
                f"ChatGPT · {count} gleichzeitige Anfragen vorbereiten"
                if count > 1
                else "ChatGPT · Verbindung vorbereiten"
            )
            clients = [connect_client() for _ in range(count)]
            yield from _parallel(pages, clients, model, stop, halt)

        try:
            return run_pages(
                root,
                key,
                number,
                f"ChatGPT · {model}",
                images,
                None,
                notify,
                cancelled,
                emit,
                missing,
                dispatch=dispatch,
            )
        except InterruptedError:
            return "Cloud-Analyse gestoppt · fertige Entwürfe bleiben erhalten"
