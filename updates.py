"""Anonymous macOS release reader. No GitHub client, cookies or credentials."""

import hashlib
import json
import os
import re
import ssl
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import certifi

VERSION = "0.29.0"
REPO = "abmiS2k/Kambium-Downloads"
API = f"https://api.github.com/repos/{REPO}/releases"
RELEASES = f"https://github.com/{REPO}/releases"
MAX_SIZE = 512 * 1024 * 1024


def version_tuple(tag):
    if not isinstance(tag, str) or not re.fullmatch(
        r"v?[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}", tag
    ):
        raise ValueError("Die Versionsnummer auf GitHub ist ungültig.")
    return tuple(map(int, tag.removeprefix("v").split(".")))


class AssetRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or url.netloc not in {
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "github.com",
        }:
            raise ValueError("Unerwartete Download-Adresse. Update gestoppt.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    opener = build_opener(AssetRedirects(), HTTPSHandler(context=context))
    req = Request(url, headers={"User-Agent": f"Kambium/{VERSION}"})
    try:
        return opener.open(req, timeout=30)
    except HTTPError as exc:
        exc.close()
        if exc.code == 404:
            raise ValueError("Noch kein öffentliches Update verfügbar.") from None
        if exc.code in (403, 429):
            raise ValueError(
                "GitHub beschränkt die Anfragen. Bitte später erneut versuchen."
            ) from None
        raise ValueError(f"Update-Server meldet HTTP {exc.code}.") from None
    except (URLError, TimeoutError):
        raise ValueError(
            "Update-Server nicht erreichbar. Bitte Internetverbindung prüfen."
        ) from None


def release(route):
    with fetch(f"{API}/{route}") as response:
        info = json.loads(response.read(2 * 1024 * 1024))
    if (
        not isinstance(info, dict)
        or info.get("draft") is not False
        or info.get("prerelease") is not False
    ):
        raise ValueError("Keine stabile Veröffentlichung.")
    tag = info.get("tag_name")
    version_tuple(tag)
    assets = [a for a in info.get("assets", []) if a.get("name") == "Kambium.dmg"]
    if len(assets) != 1 or assets[0].get("state") != "uploaded":
        raise ValueError("Kambium.dmg fehlt oder ist unvollständig.")
    asset = assets[0]
    checksum = asset.get("digest") or ""
    size = asset.get("size")
    if not re.fullmatch("sha256:[0-9a-f]{64}", checksum):
        raise ValueError("Keine verifizierbare Prüfsumme für Kambium.dmg.")
    if type(size) is not int or not 0 < size <= MAX_SIZE:
        raise ValueError("Ungültige Grösse des Installationsabbilds.")
    return tag, checksum[7:], size


def latest():
    tag, _, _ = release("latest")
    return tag if version_tuple(tag) > version_tuple(VERSION) else ""


def download(tag):
    if version_tuple(tag) <= version_tuple(VERSION):
        raise ValueError("Kein neueres Update.")
    actual, checksum, size = release(f"tags/{tag}")
    if actual != tag:
        raise ValueError("Die angebotene Version hat sich geändert.")
    folder = Path.home() / "Downloads"
    folder.mkdir(exist_ok=True)
    dest = folder / f"Kambium-{tag}.dmg"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "Kambium.dmg"
        h = hashlib.sha256()
        with (
            fetch(f"{RELEASES}/download/{tag}/Kambium.dmg") as response,
            path.open("xb") as out,
        ):
            while chunk := response.read(1024 * 1024):
                if out.tell() + len(chunk) > size:
                    raise ValueError("Download grösser als angekündigt.")
                h.update(chunk)
                out.write(chunk)
        if path.stat().st_size != size or h.hexdigest() != checksum:
            raise ValueError("Prüfsumme stimmt nicht. Download verworfen.")
        if dest.is_file() and not dest.is_symlink():
            with dest.open("rb") as current:
                if hashlib.file_digest(current, "sha256").hexdigest() == checksum:
                    return dest
        os.link(path, dest)
    return dest
