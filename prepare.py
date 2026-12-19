"""Download OCR models once during setup, never at runtime."""

import ssl
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import certifi

hashes = {
    "deu": "19d219bbb6672c869d20a9636c6816a81eb9a71796cb93ebe0cb1530e2cdb22d",
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}
folder = Path("tessdata")
folder.mkdir(exist_ok=True)
for lang, expected in hashes.items():
    path = folder / (lang + ".traineddata")
    if path.exists() and sha256(path.read_bytes()).hexdigest() == expected:
        continue
    with urlopen(
        "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/"
        + path.name,
        context=ssl.create_default_context(cafile=certifi.where()),
        timeout=90,
    ) as r:
        data = r.read()
    if sha256(data).hexdigest() != expected:
        raise ValueError(path.name)
    path.write_bytes(data)
