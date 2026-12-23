"""Collect bundled third-party notices without copying developer or user data."""

from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile, copytree
from sysconfig import get_path


def collect(destination):
    copytree("licenses", destination)
    copyfile(Path(get_path("stdlib")) / "LICENSE.txt", destination / "Python.txt")
    for name in ("pypdfium2", "pillow", "tesserocr", "certifi", "PyYAML", "psutil"):
        dist = distribution(name)
        files = []
        for path in dist.files:
            if ".dist-info/" not in str(path) or "license" not in str(path).lower():
                continue
            target = destination / name / Path(*path.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(dist.locate_file(path), target)
            files.append(target)
        if not files:
            raise RuntimeError("Lizenz fehlt für " + name)


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(dir="build") as tmp:
        collect(Path(tmp) / "Licenses")
        copytree(Path(tmp) / "Licenses", "build/Licenses", dirs_exist_ok=True)
