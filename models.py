"""Local adapters. Discovery lists models without sending any document content."""

import http.client
import json
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OLLAMA = "Ollama"
APPLE = "Apple Intelligence"
LM = "LM Studio"
LLAMA = "llama.cpp"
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


def call(provider, path, data=None):
    conn = http.client.HTTPConnection(
        "127.0.0.1", PORTS[provider], timeout=2 if data is None else 240
    )
    try:
        if data is None:
            conn.request("GET", path)
        else:
            conn.request(
                "POST", path, json.dumps(data), {"Content-Type": "application/json"}
            )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(
                f"{provider} · HTTP {response.status} · Modell und Server prüfen."
            )
        return json.loads(response.read())
    finally:
        conn.close()


def local_name(name):
    return (
        isinstance(name, str)
        and bool(name.strip())
        and "cloud" not in name.lower()
        and "://" not in name
    )


def available(provider):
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
    if not local_name(model):
        raise ValueError("Lokales Modell wählen")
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
    result = call(
        provider,
        "/v1/chat/completions",
        {
            "model": data["model"],
            "messages": messages,
            "temperature": 0,
            "max_tokens": data["options"]["num_predict"],
            "stream": False,
        },
    )
    return result["choices"][0]["message"]["content"].strip()
