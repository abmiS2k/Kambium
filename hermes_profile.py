"""Opt-in repair for toolsets that Hermes enables despite api_server: [].

Mirror the per-platform acknowledgement in Hermes' tools_config.py. Never
rewrite other platforms or the user's model, key, or global agent settings.
"""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml


def profile_file():
    return Path.home() / ".hermes" / "config.yaml"


def _parse(text):
    try:
        if any(
            isinstance(token, (yaml.AliasToken, yaml.AnchorToken, yaml.TagToken))
            for token in yaml.scan(text)
        ):
            raise ValueError(
                "Profil enthält YAML-Verweise oder Tags. Bitte mit hermes tools konfigurieren."
            )
        data = yaml.safe_load(text)
        node = yaml.compose(text, Loader=yaml.SafeLoader)
    except (yaml.YAMLError, RecursionError):
        raise ValueError("config.yaml konnte nicht eindeutig gelesen werden.") from None
    if not isinstance(data, dict) or node.flow_style or len(node.value) != len(data):
        raise ValueError("Mehrdeutiges Hermes-Profil. Bitte mit hermes tools prüfen.")
    return data, dict((k.value, v) for k, v in node.value)


def adjusted(text):
    data, nodes = _parse(text)
    platform = data.get("platform_toolsets")
    if (
        not isinstance(platform, dict)
        or platform.get("api_server") != []
        or len(nodes["platform_toolsets"].value) != len(platform)
    ):
        raise ValueError(
            "Im aktiven Profil zuerst unter platform_toolsets den Eintrag api_server: [] setzen. Bei mehreren Profilen den Gateway-Port prüfen."
        )
    edits = []
    newline = "\r\n" if "\r\n" in text else "\n"
    section = "known_plugin_toolsets"
    groups = ["mobile_device"]
    table = data.setdefault(section, {})
    node = nodes.get(section)
    if not isinstance(table, dict) or (node and len(node.value) != len(table)):
        raise ValueError(f"{section} ist mehrdeutig. Bitte mit hermes tools prüfen.")
    known = table.get("api_server", [])
    if not isinstance(known, list) or not all(isinstance(g, str) for g in known):
        raise ValueError("Unerwartete Werkzeugliste. Bitte mit hermes tools prüfen.")
    extra = sorted(set(groups) - set(known))
    if not extra:
        raise ValueError(
            "mobile_device ist bereits ausgeschlossen. Prüfe das aktive Profil und starte das Gateway neu."
        )
    table["api_server"] = known + extra
    value = json.dumps(known + extra)
    if node is None:
        edits.append(
            (
                len(text),
                len(text),
                f"{newline}{section}:{newline}  api_server: {value}{newline}",
            )
        )
    elif node.flow_style:
        edits.append((node.start_mark.index, node.end_mark.index, json.dumps(table)))
    elif (
        old := next((v for k, v in node.value if k.value == "api_server"), None)
    ) is not None:
        start, end = old.start_mark.index, old.end_mark.index
        if not old.flow_style:
            end = len(text[:end].rstrip())
        if "#" in text[start:end]:
            raise ValueError(
                "Kommentierte Werkzeugliste bitte mit hermes tools bearbeiten."
            )
        edits.append((start, end, value))
    else:
        start = node.start_mark.index
        edits.append(
            (
                start,
                start,
                "api_server: " + value + newline + " " * node.start_mark.column,
            )
        )
    for start, end, new in sorted(edits, reverse=True):
        text = text[:start] + new + text[end:]
    if _parse(text)[0] != data:
        raise ValueError(
            "Profil konnte nicht eindeutig angepasst werden. Keine Änderung."
        )
    return text


def repair():
    path = profile_file()
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 2_000_000:
        raise ValueError(
            "Keine passende ~/.hermes/config.yaml gefunden. Aktives Profil prüfen."
        )
    raw = path.read_bytes()
    changed = adjusted(raw.decode("utf-8")).encode("utf-8")
    with NamedTemporaryFile(
        dir=path.parent, prefix="config.kambium-", suffix=".bak", delete=False
    ) as backup:
        backup.write(raw)
        backup.flush()
        os.fsync(backup.fileno())
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(changed)
            tmp.flush()
            os.fsync(tmp.fileno())
            if path.is_symlink() or path.read_bytes() != raw:
                raise ValueError(
                    "Das Profil wurde inzwischen geändert. Bitte erneut verbinden."
                )
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return Path(backup.name).name
