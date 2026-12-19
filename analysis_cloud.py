"""Only explicitly confirmed page content enters a ChatGPT session."""

from account import session
from batch import run_pages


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
):
    try:
        with session(cancelled, preferred) as client:
            if not name or client.account() != name:
                raise ValueError("Konto geändert. Bitte erneut bestätigen.")
            models = client.models()
            if model not in models or (images and not models[model][1]):
                raise ValueError(
                    "Modell nicht mehr verfügbar oder ohne Bildunterstützung."
                )
            return run_pages(
                root,
                key,
                number,
                f"ChatGPT · {model}",
                images,
                lambda text, image: client.generate(model, text, image),
                notify,
                cancelled,
                emit,
                missing,
            )
    except InterruptedError:
        return "Cloud-Analyse gestoppt · fertige Entwürfe bleiben erhalten"
