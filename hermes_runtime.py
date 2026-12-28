"""Hermes Desktop's machine-local llama.cpp router. Never persist or log credentials."""

import http.client
import json
import os
import re
import stat
import time
from pathlib import Path

import psutil

from models import local_name


class RuntimeIssue(ValueError):
    pass


class Rejected(RuntimeIssue):
    """The completion endpoint rejected the input, not a discovery failure."""

    category = "Unbekannt"

    @classmethod
    def from_response(cls, response):
        error = cls("HTTP 422 · Anfrage abgelehnt")
        try:
            body = response.read(4096).lower()
        except (OSError, http.client.HTTPException):
            return error
        for category, markers in (
            ("Kontextlänge", (b"context_length_exceeded", b"context length", b"context window")),
            ("Bildformat", (b"invalid_image", b"invalid image", b"unsupported image")),
            ("Bildunterstützung", (b"does not support images", b"vision not supported")),
            ("Antwortformat", (b"response_format", b"json_schema")),
        ):
            if any(marker in body for marker in markers):
                error.category = category
                break
        return error


class Unavailable(RuntimeIssue):
    pass


def profile_path():
    home = os.getenv("HERMES_HOME", "").strip()
    root = (
        Path(home).expanduser()
        if home
        else Path.home() / (".hermes" + os.getenv("HERMES_DATA_DIR_SUFFIX", ""))
    )
    return root


def state_path():
    root = profile_path()
    if root.parent.name == "profiles":
        root = root.parent.parent
    return root / "runtimes" / "llamacpp" / "server.json"


def rapid_path():
    return profile_path().resolve() / "plugin-data" / "rapid-mlx"


def rapid_key():
    # Only use the credential saved by Hermes for this profile. Never evaluate .env.
    name = "HERMES_RAPID_MLX_LOCAL_API_KEY"
    key = os.getenv(name)
    if key:
        return key
    with os.fdopen(
        os.open(profile_path() / ".env", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK),
        "rb",
    ) as f:
        st = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(st.st_mode)
            or st.st_uid != os.getuid()
            or st.st_mode & 0o022
        ):
            raise RuntimeIssue("Rapid-MLX · Rechte des Hermes-Profils prüfen.")
        for line in f:
            match = re.fullmatch(
                rb"""(?:export\s+)?HERMES_RAPID_MLX_LOCAL_API_KEY\s*=\s*['"]?([A-Za-z0-9_-]{16,256})['"]?""",
                line.strip(),
            )
            if match:
                return match[1].decode("ascii")
    raise RuntimeIssue(
        "Rapid-MLX · Im aktiven Hermes-Profil «Use» wählen und lokalen Schlüssel prüfen."
    )


def read_state(rapid=False):
    path = rapid_path() / "server.json" if rapid else state_path()
    try:
        with os.fdopen(
            os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as f:
            st = os.fstat(f.fileno())
            if (
                not stat.S_ISREG(st.st_mode)
                or st.st_uid != os.getuid()
                or st.st_mode & 0o022
                or st.st_size > 65536
            ):
                raise RuntimeIssue("Hermes-Runtime · Rechte der Statusdatei prüfen.")
            state = json.loads(f.read(65537))
            if isinstance(state, dict):
                state["_rapid"] = rapid
                if rapid:
                    state["api_key"] = rapid_key()
    except (OSError, ValueError) as e:
        if isinstance(e, RuntimeIssue):
            raise
        raise Unavailable(
            "Rapid-MLX in Hermes starten und «Use» wählen."
            if rapid
            else "Hermes Desktop öffnen und die lokale Runtime starten."
        ) from None
    if isinstance(state, dict):
        match = re.fullmatch(
            r"http://127\.0\.0\.1:([1-9][0-9]{0,4})(?:/v1)?/?",
            str(state.get("base_url", "")),
        )
        key = state.get("api_key")
        pid = state.get("pid")
        if (
            match
            and int(match[1]) <= 65535
            and type(pid) is int
            and pid > 0
            and isinstance(key, str)
            and re.fullmatch(r"[!-~]{1,1024}", key)
        ):
            return state, int(match[1]), st.st_mtime
    raise RuntimeIssue(
        "Hermes-Runtime · Lokale Routerdaten unvollständig oder ungültig."
    )


def verified(state, port, mtime):
    """Never use a recycled port, stale PID or unrelated local service."""
    try:
        proc = psutil.Process(state["pid"])
        exe = Path(proc.exe())
        if proc.uids().effective != os.getuid():
            return False
        if state.get("_rapid"):
            args = proc.cmdline()
            cli = Path(args[1])
            base = rapid_path() / "runtime"
            if (
                cli.parent.parent.parent != base
                or cli.parent.name != "bin"
                or cli.name != "rapid-mlx"
                or cli.resolve() != cli
                or proc.create_time() != state.get("create_time")
                or str(exe) != state.get("executable")
                or not local_name(state.get("model"))
                or args[2:8]
                != ["serve", state["model"], "--host", "127.0.0.1", "--port", str(port)]
            ):
                return False
            receipt = json.loads(
                (cli.parent.parent / "hermes-install.json").read_text()
            )
            if (
                Path(receipt.get("interpreter_executable", "")).resolve()
                != exe.resolve()
            ):
                return False
        elif exe.name != "llama-server":
            return False
        elif "create_time" in state or "executable" in state:
            if str(exe) != state.get("executable") or proc.create_time() != state.get(
                "create_time"
            ):
                return False
        else:
            if proc.create_time() > mtime or not exe.is_relative_to(
                state_path().parent.resolve()
            ):
                return False
            args = proc.cmdline()
            if (
                "--api-key" not in args
                or args[args.index("--api-key") + 1] != state["api_key"]
            ):
                return False
            if "--models-dir" not in args and "--models-preset" not in args:
                return False
        return (
            any(
                c.status == psutil.CONN_LISTEN and tuple(c.laddr) == ("127.0.0.1", port)
                for c in proc.net_connections(kind="tcp4")
            )
            and proc.is_running()
        )
    except (OSError, psutil.Error, IndexError, ValueError, TypeError, AttributeError):
        return False


def exchange(endpoint, route, data=None, check=None):
    state, port, mtime = endpoint
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
    try:
        conn.connect()
        if not verified(state, port, mtime):
            raise Unavailable(
                "Hermes-Router konnte nicht bestätigt werden. Hermes Desktop neu starten."
            )
        if check:
            check()
        if data is not None:
            conn.sock.settimeout(600)
        conn.request(
            "GET" if data is None else "POST",
            route,
            None if data is None else json.dumps(data, ensure_ascii=False).encode(),
            {
                "Authorization": "Bearer " + state["api_key"],
                "Content-Type": "application/json",
            },
        )
        response = conn.getresponse()
        if response.status in (401, 403, 502, 503, 504):
            raise Unavailable(
                f"Hermes-Runtime · HTTP {response.status}. Router und Modell prüfen."
            )
        if response.status == 422 and data is not None:
            raise Rejected.from_response(response)
        if response.status != 200:
            raise RuntimeIssue(
                f"Hermes-Runtime · HTTP {response.status}. Modell, Bildunterstützung und Kontext prüfen."
            )
        return json.loads(response.read(4_000_000))
    except (OSError, http.client.HTTPException, json.JSONDecodeError):
        raise Unavailable(
            "Hermes-Runtime antwortet nicht. Nach dem Start fortsetzen."
        ) from None
    finally:
        conn.close()


def models(endpoint):
    rapid = endpoint[0].get("_rapid")
    result = exchange(endpoint, "/v1/models" if rapid else "/models")
    if not isinstance(result, dict) or not isinstance(result.get("data"), list):
        raise RuntimeIssue("Hermes liefert keine gültige Modellliste.")
    return list(
        dict.fromkeys(
            m["id"]
            for m in result["data"]
            if isinstance(m, dict)
            and local_name(m.get("id"))
            and (not rapid or m["id"] == endpoint[0].get("model"))
            and m["id"].isprintable()
            and m["id"] != endpoint[0]["api_key"]
        )
    )


def run(payload=None, check=None, *, rapid=False):
    if rapid and payload is not None:
        payload = dict(payload, enable_thinking=False, stream=False)
        payload.pop("cache_prompt", None)
    # Resolve again after restarts, including key rotation. No manual-port fallback.
    for delay in (0, 1, 2, 4):
        if delay:
            time.sleep(delay)
        if check:
            check()
        try:
            endpoint = read_state(True) if rapid else read_state()
            names = models(endpoint)
            if payload is None:
                return names
            if payload["model"] not in names:
                raise RuntimeIssue(
                    "Modell nicht mehr in Hermes eingerichtet. Auswahl prüfen."
                )
            return exchange(endpoint, "/v1/chat/completions", payload, check)
        except Unavailable:
            if delay == 4:
                raise
