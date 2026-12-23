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


class Unavailable(RuntimeIssue):
    pass


def state_path():
    home = os.getenv("HERMES_HOME", "").strip()
    root = (
        Path(home).expanduser()
        if home
        else Path.home() / (".hermes" + os.getenv("HERMES_DATA_DIR_SUFFIX", ""))
    )
    if root.parent.name == "profiles":
        root = root.parent.parent
    return root / "runtimes" / "llamacpp" / "server.json"


def read_state():
    path = state_path()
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
    except (OSError, ValueError) as e:
        if isinstance(e, RuntimeIssue):
            raise
        raise Unavailable(
            "Hermes Desktop öffnen und die lokale Runtime starten."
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
        if proc.uids().effective != os.getuid() or exe.name != "llama-server":
            return False
        if "create_time" in state or "executable" in state:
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
    except (OSError, psutil.Error, IndexError, ValueError):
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
    result = exchange(endpoint, "/models")
    if not isinstance(result, dict) or not isinstance(result.get("data"), list):
        raise RuntimeIssue("Hermes liefert keine gültige Modellliste.")
    return list(
        dict.fromkeys(
            m["id"]
            for m in result["data"]
            if isinstance(m, dict)
            and local_name(m.get("id"))
            and m["id"].isprintable()
            and m["id"] != endpoint[0]["api_key"]
        )
    )


def run(payload=None, check=None):
    # Resolve again after restarts, including key rotation. No manual-port fallback.
    for delay in (0, 1, 2, 4):
        if delay:
            time.sleep(delay)
        if check:
            check()
        try:
            endpoint = read_state()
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
