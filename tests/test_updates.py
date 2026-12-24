import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from updates import API, RELEASES, AssetRedirects, download, latest, version_tuple


def asset(tag="v9.1.0", data=b"dmg", **kwargs):
    item = dict(
        name="Kambium.dmg",
        digest="sha256:" + hashlib.sha256(data).hexdigest(),
        size=len(data),
        state="uploaded",
    )
    item.update(kwargs)
    return io.BytesIO(
        json.dumps(
            dict(tag_name=tag, draft=False, prerelease=False, assets=[item])
        ).encode()
    )


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        home = patch("updates.Path.home", return_value=self.folder)
        home.start()
        self.addCleanup(home.stop)

    @patch("updates.build_opener")
    def test_anonymous(self, opener):
        op = opener.return_value.open
        op.side_effect = [asset(), asset(), io.BytesIO(b"dmg"), asset("v0.1.0")]
        self.assertEqual(latest(), "v9.1.0")
        self.assertEqual(download("v9.1.0").read_bytes(), b"dmg")
        self.assertEqual(latest(), "")
        requests = [c.args[0] for c in op.call_args_list]
        self.assertEqual(
            [r.full_url for r in requests],
            [
                API + "/latest",
                API + "/tags/v9.1.0",
                RELEASES + "/download/v9.1.0/Kambium.dmg",
                API + "/latest",
            ],
        )
        for req in requests:
            self.assertEqual(set(req.headers), {"User-agent"})
            self.assertIn("Kambium-Downloads/", req.full_url)

    @patch("updates.fetch")
    def test_invalid(self, fetch):
        for metadata, body in [
            (asset(), b"bad"),
            (asset(), b"d"),
            (asset(), b"more"),
            (asset("v9.1.1"), b"dmg"),
            (asset(digest=None), b"dmg"),
            (asset(name="AndereApp.dmg"), b"dmg"),
        ]:
            fetch.side_effect = [metadata, io.BytesIO(body)]
            with self.assertRaises(ValueError):
                download("v9.1.0")
        self.assertFalse(list(self.folder.rglob("*.dmg")))
        with self.assertRaises(ValueError):
            version_tuple("v0.3.0/extra")

    @patch("updates.build_opener")
    def test_no_browser_fallback(self, opener):
        opener.return_value.open.side_effect = HTTPError(API, 404, "missing", {}, None)
        with self.assertRaisesRegex(ValueError, "öffentlich"):
            latest()
        for url in ["http://github.com/x", "https://untrusted.example/x"]:
            with self.assertRaises(ValueError):
                AssetRedirects().redirect_request(None, None, 302, "", {}, url)


class Publication(unittest.TestCase):
    @patch("publish_download.gh")
    def test_old_builds_blocked(self, gh):
        from publish_download import publish

        with self.assertRaises(ValueError):
            publish("v0.9.1")
        gh.assert_not_called()

    @patch("publish_download.VERSION", "9.1.0")
    @patch("publish_download.gh")
    def test_binary_only(self, gh):
        from publish_download import publish

        def simulate(*args):
            if args[0] == "repo":
                return "PUBLIC" if args[2].endswith("-Downloads") else "PRIVATE"
            if args[0] == "api":
                return asset().read().decode()
            if args[1] == "download":
                (Path(args[-1]) / "Kambium.dmg").write_bytes(b"dmg")
            if args[1] == "create":
                self.assertEqual(args[5], "abmiS2k/Kambium-Downloads")
                self.assertEqual(Path(args[3]).read_bytes(), b"dmg")
                self.assertEqual(
                    [Path(a).name for a in args if Path(a).is_file()], ["Kambium.dmg"]
                )
                return "test"

        gh.side_effect = simulate
        with patch("builtins.print"):
            publish("v9.1.0")
        self.assertEqual(gh.call_args.args[1], "create")
