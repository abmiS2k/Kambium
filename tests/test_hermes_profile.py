import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from hermes_profile import adjusted, repair
from models import ActiveTools, hermes_models

BASE = """# Hermes
platform_toolsets:
  cli: [terminal, web]
  telegram: [hermes-telegram]
  api_server: []
# Platform settings
model: local
"""


class Profile(unittest.TestCase):
    def test_mobile(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch(
                "hermes_profile.profile_file", return_value=Path(td) / "config.yaml"
            ) as profile,
        ):
            path = profile.return_value
            path.write_text(BASE)

            def gateway(provider, endpoint, **kwargs):
                if endpoint == "/v1/models":
                    return {"data": [{"id": "hermes-agent"}]}
                self.assertEqual(endpoint, "/v1/toolsets")
                conf = yaml.safe_load(path.read_text())
                known = conf.get("known_plugin_toolsets", {}).get("api_server", [])
                return {
                    "data": [
                        {
                            "name": "mobile_device",
                            "enabled": "mobile_device" not in known,
                        }
                    ]
                }

            with patch("models.call", side_effect=gateway):
                with self.assertRaisesRegex(ActiveTools, "mobile_device"):
                    hermes_models(8642, "test")
                backup = path.with_name(repair())
                self.assertEqual(backup.read_text(), BASE)
                self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
                self.assertTrue(path.read_text().startswith(BASE))
                self.assertEqual(hermes_models(8642, "test"), ["hermes-agent"])
                with self.assertRaises(ValueError):
                    repair()

    def test_preserve(self):
        for old in (
            "  cli: [other]",
            "  api_server: [other]",
            "  api_server:\n    - other",
            " {}",
        ):
            src = BASE + "known_plugin_toolsets:\n" + old + "\nkey: value\n"
            before = yaml.safe_load(src)
            after = yaml.safe_load(adjusted(src))
            before["known_plugin_toolsets"].setdefault("api_server", []).append(
                "mobile_device"
            )
            self.assertEqual(before, after)

    def test_reject(self):
        for src in (
            "",
            BASE + BASE,
            BASE.replace("[]", "[web]"),
            BASE + "known_plugin_toolsets: 1",
            BASE + "key: &a [other]",
        ):
            with self.assertRaises(ValueError):
                adjusted(src)
