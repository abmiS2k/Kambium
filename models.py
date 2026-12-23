"""Local adapters. Discovery lists models without sending any document content."""

import http.client
import json
import platform
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OLLAMA = "Ollama"
APPLE = "Apple Intelligence"
LM = "LM Studio"
LLAMA = "llama.cpp"
HERMES = "Hermes"
PROVIDERS = (APPLE, LM, LLAMA, OLLAMA, HERMES)
# Only set by the in-window connection form. Never persisted to settings.
_hermes_session = None
PORTS = {LM: 1234, LLAMA: 8080, OLLAMA: 11434}
SYSTEM = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "KambiumSystemModel"


def apple(prompt=None, topic=False):
    if (
        sys.platform != "darwin"
        or int(platform.mac_ver()[0].split(".")[0]) < 26
        or not SYSTEM.is_file()
    ):
        raise ValueError(
            "Apple Intelligence benötigt macOS 26 und den Systemmodell-Helfer."
        )
    cmd = [str(SYSTEM)]
    if prompt is None:
        cmd.append("--check")
    elif topic:
        from topics import INSTRUCTION

        cmd.extend(["--topic", INSTRUCTION])
    result = subprocess.run(
        cmd,
        input=prompt or "",
        capture_output=True,
        text=True,
        timeout=5 if prompt is None else 180,
    )
    text = result.stdout.strip()
    if result.returncode or not text:
        raise ValueError(text or "Apple Intelligence ist nicht verfügbar.")
    return text


def call(provider, path, data=None, *, token=None, port=None):
    headers = {}
    if provider == HERMES:
        if not token or not token.isascii() or not token.isprintable():
            raise ValueError("Hermes · gültigen API_SERVER_KEY eingeben.")
        headers["Authorization"] = "Bearer " + token
    else:
        port = PORTS[provider]
    conn = http.client.HTTPConnection(
        "127.0.0.1", port, timeout=2 if data is None else 240
    )
    try:
        if data is None:
            conn.request("GET", path, headers=headers)
        else:
            conn.request(
                "POST",
                path,
                json.dumps(data),
                {"Content-Type": "application/json", **headers},
            )
        response = conn.getresponse()
        if provider == HERMES and response.status in (401, 403):
            raise ValueError(
                f"Hermes · HTTP {response.status}. Nur den Wert von API_SERVER_KEY aus der .env des laufenden Profils eingeben. Nach Änderungen Gateway neu starten."
            )
        if response.status != 200:
            raise ValueError(
                f"{provider} · HTTP {response.status} · Modell und Server prüfen."
            )
        return json.loads(response.read())
    except (OSError, http.client.HTTPException):
        if provider == HERMES:
            raise ValueError(
                f"Hermes auf 127.0.0.1:{port} nicht erreichbar. Gateway und Port prüfen."
            ) from None
        raise
    finally:
        conn.close()


def local_name(name):
    return (
        isinstance(name, str)
        and bool(name.strip())
        and "cloud" not in name.lower()
        and "://" not in name
    )


class ActiveTools(ValueError):
    def __init__(self, items):
        groups = [item.get("name") for item in items if item["enabled"]]
        self.groups = tuple(
            g
            for g in groups
            if isinstance(g, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", g)
        )
        if len(self.groups) != len(groups):
            self.groups = ()
        display = ", ".join(self.groups[:8]) or "unbekannte Gruppen"
        if len(self.groups) > 8:
            display += f" und {len(groups) - 8} weitere"
        super().__init__(
            f"Hermes · aktive Werkzeuge ({len(groups)}) · {display}. Analyse gesperrt. Prüfe das Profil am gewählten Port."
        )


def hermes_tools(port, token):
    reply = call(HERMES, "/v1/toolsets", port=port, token=token)
    items = reply.get("data") if isinstance(reply, dict) else None
    if not isinstance(items, list) or any(
        not isinstance(item, dict) or type(item.get("enabled")) is not bool
        for item in items
    ):
        raise ValueError(
            "Hermes · Werkzeugstatus unter /v1/toolsets unklar. Hermes-Version und aktives Profil prüfen. Die Analyse bleibt gesperrt."
        )
    if any(item["enabled"] for item in items):
        raise ActiveTools(items)


def hermes_models(port, token):
    if not 1 <= port <= 65535:
        raise ValueError("Hermes · Port von 1 bis 65535 eingeben.")
    reply = call(HERMES, "/v1/models", port=port, token=token)
    items = reply.get("data") if isinstance(reply, dict) else None
    if not isinstance(items, list):
        raise ValueError("Hermes · ungültige Modellliste.")
    names = [
        x["id"]
        for x in items
        if isinstance(x, dict)
        and local_name(x.get("id"))
        and local_name(x.get("root", x["id"]))
        and not x.get("remote_host")
        and not x.get("remote_model")
    ]
    if not names:
        raise ValueError("Hermes · kein lokales Modell gefunden.")
    hermes_tools(port, token)
    return names


def use_hermes(port, token, model, vision):
    global _hermes_session
    _hermes_session = (port, token, model, vision)


def disconnect_hermes():
    global _hermes_session
    _hermes_session = None


def hermes_connection(model):
    if not _hermes_session or model != _hermes_session[2]:
        raise ValueError(
            "Hermes unter Einstellungen → Lokale Modelle für diese Sitzung verbinden."
        )
    return _hermes_session


def available(provider):
    if provider == HERMES:
        if not _hermes_session:
            return {}
        port, token, model, vision = _hermes_session
        return {model: vision} if model in hermes_models(port, token) else {}
    if provider == APPLE:
        apple()
        return {"Systemmodell": False}
    if provider == OLLAMA:
        items = call(provider, "/api/tags")["models"]
        return {
            x["name"]: None
            for x in items
            if local_name(x.get("name"))
            and not (x.get("remote_model") or x.get("remote_host"))
        }
    if provider == LM:
        try:
            items = call(provider, "/api/v1/models")["models"]
            return {
                x["key"]: bool((x.get("capabilities") or {}).get("vision"))
                for x in items
                if x.get("type") == "llm" and local_name(x.get("key"))
            }
        except (ValueError, KeyError):
            pass
    vision = False
    if provider == LLAMA:
        props = call(provider, "/props")
        vision = bool(props.get("modalities", {}).get("vision"))
    return {
        x["id"]: vision
        for x in call(provider, "/v1/models")["data"]
        if local_name(x.get("id"))
    }


def discover():
    def check(provider):
        try:
            return provider, available(provider)
        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError,
            KeyError,
            subprocess.SubprocessError,
            http.client.HTTPException,
        ):
            return provider, {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(check, [APPLE, LM, LLAMA, OLLAMA]))


def capabilities(provider, model, request):
    from analysis_session import Profile

    if isinstance(provider, Profile):
        provider.check()
        return provider.config.get("vision", False)
    if not local_name(model):
        raise ValueError("Lokales Modell wählen")
    if provider == HERMES:
        hermes_connection(model)
    if provider == OLLAMA:
        info = request("show", {"model": model})
        if info.get("remote_host") or info.get("remote_model"):
            raise ValueError("Nur lokale Modelle zulässig")
        return "vision" in info.get("capabilities", [])
    models = available(provider)
    if model not in models:
        raise ValueError("Modell nicht mehr verfügbar. Bitte erneut suchen.")
    return models[model]


def generate(provider, data, request):
    if provider == OLLAMA:
        return request("generate", data)["response"].strip()
    if provider == APPLE:
        # Keep each context small, including on long pages.
        body = data["prompt"]
        return "\n".join(
            apple(body[i : i + 3500], topic=i + 3500 >= len(body))
            for i in range(0, len(body), 3500)
        )
    content = [{"type": "text", "text": data["prompt"]}]
    for encoded in data.get("images", []):
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64," + encoded},
            }
        )
    messages = []
    if data.get("system"):
        messages.append({"role": "system", "content": data["system"]})
    messages.append(
        {"role": "user", "content": content if data.get("images") else data["prompt"]}
    )
    from analysis_session import Profile

    auth = {}
    if provider == HERMES:
        port, token, _, vision = hermes_connection(data["model"])
        if data.get("images") and not vision:
            raise ValueError("Hermes · Bildanalyse für dieses Modell nicht aktiviert.")
        hermes_tools(port, token)
        auth = dict(port=port, token=token)
    payload = dict(
        model=data["model"],
        messages=messages,
        temperature=0,
        max_tokens=data["options"]["num_predict"],
        stream=False,
    )
    if isinstance(provider, Profile):
        result = provider.image(payload)
    else:
        result = call(provider, "/v1/chat/completions", payload, **auth)
    try:
        answer = result["choices"][0]["message"]["content"]
    except (IndexError, TypeError, KeyError):
        answer = None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(f"{provider} · keine Textantwort erhalten.")
    return answer.strip()
