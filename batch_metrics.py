"""Shared batch measurements for the UI and MCP. Duration fields are seconds."""

import math
from datetime import datetime


def initial():
    return dict(
        index_seconds=0,
        image_seconds=0,
        request_seconds=0,
        text_pages=0,
        image_pages=0,
        skipped_pages=0,
        _recent=[],
        _generated=0,
        _generation_ms=0,
        _inference_ms=0,
        timed_calls=0,
        inference_calls=0,
    )


def server_sample(state, usage):
    timings = usage.get("timings") or {}
    if not isinstance(timings, dict):
        return

    def number(name):
        v = timings.get(name)
        return v if type(v) in (int, float) and 0 <= v < 1e12 else None

    count = number("predicted_n")
    ms = number("predicted_ms")
    prompt = number("prompt_ms")
    rate = number("predicted_per_second")
    if rate and not ms:
        count = count or usage.get("completion_tokens")
        if type(count) in (int, float) and 0 < count < 1e9:
            ms = 1000 * count / rate
    if count and ms:
        state["_generated"] += count
        state["_generation_ms"] += ms
        state["timed_calls"] += 1
    if ms is not None and prompt is not None:
        state["_inference_ms"] += ms + prompt
        state["inference_calls"] += 1


def completed(state, group, seconds):
    # Count pages once even when long pages are split or a request is retried.
    images = sum(bool(item[3]) for item in group)
    # Image pages are submitted individually, text groups share a request.
    if group:
        key = "image_group_seconds" if images else "text_group_seconds"
        state[key] = state.get(key, 0) + seconds
    state["image_pages"] += images
    state["text_pages"] += len(group) - images
    state["skipped_pages"] += int(not group)
    n = max(len(group), 1)
    state["_recent"] = (state["_recent"] + [seconds / n] * n)[-12:]
    state["attempted"] += n


def snapshot(state, now):
    result = {k: v for k, v in state.items() if not k.startswith("_")}
    if "attempted" not in state:
        return result
    running = state["phase"] in {"Start", "Indexierung", "Analyse", "Vernetzung"}
    elapsed = max(0, now - state["started"]) if running else state["elapsed"]
    n = state["attempted"]
    total = state["total"]
    remaining = max(0, total - n)
    deferred = state.get("deferred", 0)
    saved = state.get("pass_saved", state.get("saved", 0))
    result.update(
        unattempted_pages=remaining,
        pending_pages=remaining + deferred,
        pass_saved=saved,
    )
    if deferred and state.get("network_updated") and state["phase"] == "Pausiert" and not remaining:
        result["pass_summary"] = (
            f"Durchgang beendet · {saved} gespeichert · {deferred} erneut versuchen"
        )
    result.update(
        elapsed=round(elapsed, 2),
        remaining_pages=remaining,
        progress_percent=round(100 * n / total, 1) if total else None,
        seconds_per_page=round(elapsed / n, 2) if n and elapsed else None,
        pages_per_hour=round(3600 * n / elapsed, 1) if n and elapsed else None,
        recent_pages_per_hour=None,
        estimated_remaining_seconds=None,
        estimated_finish=None,
    )
    recent = state.get("_recent", [])
    if recent and sum(recent) > 0:
        pace = sum(recent) / len(recent)
        result["recent_pages_per_hour"] = round(3600 / pace, 1)
        if state["phase"] == "Analyse" and remaining:
            since = max(0, elapsed - state.get("_last_elapsed", elapsed))
            eta = math.ceil(remaining * pace - since)
            if eta > 0:
                result["estimated_remaining_seconds"] = eta
                result["estimated_finish"] = (
                    datetime.fromtimestamp(now + eta)
                    .astimezone()
                    .isoformat(timespec="seconds")
                )
    if not remaining and state["phase"] == "Beendet":
        result["estimated_remaining_seconds"] = 0
    if "_recent" not in state:
        return result  # prior versions have no detailed measurements
    measured = n - state["skipped_pages"]
    for kind in ("text", "image"):
        result[kind + "_percent"] = (
            round(100 * state[kind + "_pages"] / measured, 1) if measured else None
        )
    result["generation_tokens_per_second"] = (
        round(1000 * state["_generated"] / state["_generation_ms"], 2)
        if state["_generation_ms"]
        else None
    )
    result["inference_seconds"] = (
        round(state["_inference_ms"] / 1000, 3) if state["inference_calls"] else None
    )
    for k in ("index_seconds", "image_seconds", "request_seconds"):
        result[k] = round(state[k], 3)
    return result


def remaining(seconds):
    minutes = max(1, math.ceil(seconds / 60))
    return (
        f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"
    )


def details(s):
    lines = []
    if s.get("pass_summary"):
        lines.append(s["pass_summary"])
    elif s.get("deferred"):
        lines.append(
            f"{s['unattempted_pages']} noch nicht versucht · {s['deferred']} zurückgestellt"
        )
    if s.get("seconds_per_page") is not None:
        lines.append(
            f"Ø {s['seconds_per_page']:.1f} s/Seite · {s['pages_per_hour']:.1f} Seiten/h"
        )
    if s.get("recent_pages_per_hour") is not None:
        lines.append(f"Zuletzt {s['recent_pages_per_hour']:.1f} Seiten/h")
    if s.get("estimated_finish"):
        end = datetime.fromisoformat(s["estimated_finish"])
        duration = remaining(s["estimated_remaining_seconds"])
        lines.append(f"Noch ca. {duration} · Ende ca. {end:%d.%m. %H:%M}")
    if s.get("duplicates") or s.get("light_pages"):
        lines.append(
            f"{s['duplicates']} wiederverwendet · {s['light_pages']} mit Zweitmodell"
        )
    if "image_pages" in s:
        if s["image_percent"] is not None:
            lines.append(
                f"Nur Text {s['text_pages']} ({s['text_percent']:.1f} %) · Mit Bild {s['image_pages']} ({s['image_percent']:.1f} %)"
            )
        rates = []
        for kind, label in (("text", "Nur Text"), ("image", "Mit Bild")):
            duration = s.get(kind + "_group_seconds")
            if duration and s[kind + "_pages"]:
                rates.append(
                    f"{label} {3600 * s[kind + '_pages'] / duration:.1f} Seiten/h"
                )
        if rates:
            lines.append(" · ".join(rates))
        if s.get("failed_calls"):
            lines.append(
                f"Fehlgeschlagene Anfragen · {s['failed_calls']} von {s['calls']}"
            )
        if s["skipped_pages"]:
            lines.append(
                f"Ohne verwertbaren Inhalt übersprungen · {s['skipped_pages']}"
            )
        lines.append(
            f"Index {s['index_seconds']:.1f} s · Bildaufbereitung {s['image_seconds']:.1f} s · Modellanfragen {s['request_seconds']:.1f} s"
        )
        if s["inference_seconds"] is not None:
            lines.append(
                f"Davon Inferenz laut Server · {s['inference_seconds']:.1f} s ({s['inference_calls']}/{s['calls']} Aufrufe)"
            )
        if s["generation_tokens_per_second"] is not None:
            lines.append(
                f"Generierung · {s['generation_tokens_per_second']:.1f} Token/s ({s['timed_calls']}/{s['calls']} Aufrufe)"
            )
    return "\n".join(lines)
