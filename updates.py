"""Only query private GitHub releases on user request. No bundled credentials."""

import os
import re
import subprocess
from pathlib import Path

VERSION = "0.2.0"
REPO = "abmiS2k/Werkblatt"
RELEASES = f"https://github.com/{REPO}/releases/latest"


def version_tuple(tag):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+", tag):
        raise ValueError("Die Versionsnummer auf GitHub ist ungültig.")
    return tuple(map(int, tag.removeprefix("v").split(".")))


def cli():
    return next(
        (
            p
            for p in ["/opt/homebrew/bin/gh", "/usr/local/bin/gh", "/usr/bin/gh"]
            if os.access(p, os.X_OK)
        ),
        None,
    )


def latest():
    gh = cli()
    if not gh:
        return None
    try:
        result = subprocess.run(
            [
                gh,
                "api",
                f"repos/{REPO}/releases/latest",
                "--hostname",
                "github.com",
                "--jq",
                ".tag_name",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            env={**os.environ, "GH_PROMPT_DISABLED": "1"},
            cwd=Path.home(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    tag = result.stdout.strip()
    return tag if version_tuple(tag) > version_tuple(VERSION) else ""


def download(tag):
    import tempfile

    from library import digest

    if version_tuple(tag) <= version_tuple(VERSION):
        raise ValueError("Kein neueres Update.")
    gh = cli()
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_HOST": "github.com"}
    folder = Path.home() / "Downloads"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        options = dict(cwd=temp, env=env, check=True, capture_output=True, text=True)
        checksum = subprocess.run(
            [
                gh,
                "api",
                f"repos/{REPO}/releases/tags/{tag}",
                "--jq",
                '.assets[] | select(.name=="Werkblatt.dmg") | .digest',
            ],
            timeout=20,
            **options,
        ).stdout.strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", checksum):
            raise ValueError("Keine verifizierbare Prüfsumme für Werkblatt.dmg.")
        subprocess.run(
            [
                gh,
                "release",
                "download",
                tag,
                "--repo",
                REPO,
                "--pattern",
                "Werkblatt.dmg",
            ],
            timeout=300,
            **options,
        )
        path = Path(temp) / "Werkblatt.dmg"
        if "sha256:" + digest(path) != checksum:
            raise ValueError("Prüfsumme stimmt nicht. Download verworfen.")
        dest = folder / f"Werkblatt-{tag}.dmg"
        if dest.exists() and not dest.is_symlink() and digest(dest) == checksum[7:]:
            return dest
        os.link(path, dest)
        return dest
