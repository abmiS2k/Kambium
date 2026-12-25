"""Maintainer-only promotion of an explicitly selected, already tested public release."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from updates import REPO, VERSION, version_tuple

SOURCE = "abmiS2k/Kambium"


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def publish(tag):
    if tag != "v" + VERSION or version_tuple(tag) <= version_tuple("0.9.1"):
        raise ValueError("Nur eine neue, geprüfte Version mit PDFium freigeben.")
    if (
        gh("repo", "view", SOURCE, "--json", "visibility", "--jq", ".visibility")
        != "PUBLIC"
    ):
        raise ValueError("Nur bereits öffentliche Releases übertragen.")
    if (
        gh("repo", "view", REPO, "--json", "visibility", "--jq", ".visibility")
        != "PUBLIC"
    ):
        raise ValueError("Download-Ziel muss öffentlich sein.")
    info = json.loads(gh("api", f"repos/{SOURCE}/releases/tags/{tag}"))
    if info["draft"] or info["prerelease"] or info["tag_name"] != tag:
        raise ValueError("Stabile Version erforderlich.")
    (asset,) = [a for a in info["assets"] if a["name"] == "Kambium.dmg"]
    expected = asset["digest"]
    if not re.fullmatch("sha256:[0-9a-f]{64}", expected or ""):
        raise ValueError("Prüfsumme fehlt.")
    with TemporaryDirectory() as tmp:
        dmg = Path(tmp) / "Kambium.dmg"
        gh(
            "release",
            "download",
            tag,
            "--repo",
            SOURCE,
            "--pattern",
            dmg.name,
            "--dir",
            tmp,
        )
        with dmg.open("rb") as f:
            if "sha256:" + hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("Abweichende Prüfsumme.")
        # Never push source commits or copy release notes to the public repo.
        print(
            gh(
                "release",
                "create",
                tag,
                str(dmg),
                "--repo",
                REPO,
                "--target",
                "main",
                "--title",
                f"Kambium {tag} für Apple Silicon",
                "--notes",
                f"macOS 15 oder neuer. Die App ist nicht von Apple notarisiert. SHA-256 für Kambium.dmg: {expected[7:]}",
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Geprüfte DMG öffentlich bereitstellen"
    )
    parser.add_argument("--publish", required=True, metavar="vX.Y.Z")
    publish(parser.parse_args().publish)
