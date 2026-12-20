import unittest
from unittest.mock import Mock, patch

from account import Client, link


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.client = Client.__new__(Client)
        self.client.call = Mock()
        self.client.events = Mock()

    def test_key_login_not_accepted(self):
        self.client.call.return_value = {"account": {"type": "apiKey"}}
        self.assertIsNone(self.client.account())

    def test_login(self):
        browser = Mock()
        self.client.call.return_value = {
            "authUrl": "https://example.org",
            "loginId": "id",
        }
        with self.assertRaises(ValueError):
            self.client.login(browser)
        browser.assert_not_called()
        self.client.call.return_value["authUrl"] = "https://auth.openai.com/authorize"
        self.client.events.return_value = [
            {
                "method": "account/login/completed",
                "params": {"loginId": "id", "success": True},
            }
        ]
        self.client.login(browser)
        browser.assert_called_once()

    def test_list(self):
        self.client.call.side_effect = [
            {
                "data": [
                    {"model": "one", "displayName": "One", "inputModalities": ["text"]}
                ],
                "nextCursor": "2",
            },
            {
                "data": [
                    {"hidden": True},
                    {
                        "model": "two",
                        "displayName": "Two",
                        "inputModalities": ["text", "image"],
                    },
                ]
            },
        ]
        self.assertEqual(
            self.client.models(), {"one": ("One", False), "two": ("Two", True)}
        )

    @patch("account.session")
    def test_logout(self, session):
        link("logout", lambda: False)
        session.return_value.__enter__.return_value.call.assert_called_once_with(
            "account/logout", {}
        )

    def test_optional_low_effort(self):
        self.client.call.return_value = {
            "data": [
                {
                    "model": "fast",
                    "displayName": "Fast",
                    "supportedReasoningEfforts": [{"reasoningEffort": "low"}],
                }
            ]
        }
        self.client.models()
        self.assertEqual(self.client.low_effort, {"fast"})
        self.client.call.return_value = {"data": []}
        self.client.models()
        self.assertFalse(self.client.low_effort)

    def test_result(self):
        for status in ("completed", "failed"):
            self.client.low_effort = {"x"}
            self.client.call.side_effect = [
                {"model": "x", "modelProvider": "openai", "thread": {"id": "a"}},
                {"turn": {"id": "b"}},
                {},
            ]
            self.client.events.return_value = [
                {
                    "method": "item/completed",
                    "params": {
                        "threadId": "a",
                        "turnId": "b",
                        "item": {"type": "agentMessage", "text": "Holz"},
                    },
                },
                {
                    "method": "turn/completed",
                    "params": {"threadId": "a", "turn": {"id": "b", "status": status}},
                },
            ]
            if status == "failed":
                with self.assertRaises(ValueError):
                    self.client.generate("x", "test", None)
            else:
                self.assertEqual(self.client.generate("x", "test", None), "Holz")
                self.assertTrue(self.client.call.call_args_list[0].args[1]["ephemeral"])
                self.assertEqual(
                    self.client.call.call_args_list[1].args[1]["effort"], "low"
                )

    def test_quota(self):
        from account import QuotaReached

        self.client.call.side_effect = [
            {"model": "x", "modelProvider": "openai", "thread": {"id": "a"}},
            {"turn": {"id": "b"}},
            {
                "rateLimits": {
                    "primary": {"usedPercent": 100, "resetsAt": 1000},
                    "secondary": {"usedPercent": 40, "resetsAt": 2000},
                }
            },
        ]
        self.client.events.return_value = [
            {
                "method": "turn/completed",
                "params": {
                    "threadId": "a",
                    "turn": {
                        "id": "b",
                        "status": "failed",
                        "error": {"codexErrorInfo": "usageLimitExceeded"},
                    },
                },
            }
        ]
        with self.assertRaises(QuotaReached):
            self.client.generate("x", "test", None)
        self.assertEqual(self.client.quota_reset(), 1000)


class Discovery(unittest.TestCase):
    def test_cli_locations(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from account import find_cli

        with TemporaryDirectory() as tmp:
            home = Path(tmp)

            def auto():
                return find_cli(
                    home=home, applications=home / "System", search=str(home / "empty")
                )

            app = home / "Applications" / "Codex.app"
            exe = app / "Contents" / "Resources" / "codex"
            exe.parent.mkdir(parents=True)
            exe.touch()
            self.assertIsNone(auto())
            exe.chmod(0o755)
            self.assertEqual(auto(), exe)
            self.assertEqual(find_cli(str(app)), exe)
            self.assertEqual(find_cli(str(exe)), exe)
            self.assertIsNone(find_cli(str(home / "missing")))
            moved = app.rename(home / "OpenAI.app")
            self.assertIsNone(auto())
            self.assertEqual(
                find_cli(str(moved)), moved / "Contents" / "Resources" / "codex"
            )
            gui = moved / "Contents" / "MacOS" / "Codex"
            gui.parent.mkdir()
            gui.touch(mode=0o755)
            self.assertIsNone(find_cli(str(gui)))

    def test_integrated_chatgpt(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from account import find_cli

        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            apps = home / "Applications"
            app = apps / "ChatGPT.app"
            resources = app / "Contents" / "Resources"
            cli = resources / "codex-cli/CodexCLI.app/Contents/MacOS/codex"
            cli.parent.mkdir(parents=True)
            cli.touch(mode=0o755)
            self.assertEqual(
                find_cli(home=home, applications=apps, search=str(home)), cli
            )
            self.assertEqual(find_cli(str(app)), cli)
            legacy = resources / "codex"
            legacy.touch(mode=0o755)
            self.assertEqual(find_cli(str(app)), cli)
            cli.chmod(0o644)
            self.assertEqual(find_cli(str(app)), legacy)


class Startup(unittest.TestCase):
    def test_cli_startup(self):
        import tempfile
        from pathlib import Path

        from account import session

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("account.HOME", Path(tmp) / "state"),
        ):
            cli = Path(tmp) / "codex"
            cli.write_text("""#!/bin/sh
case "$*" in
 *features.skills*) exit 2 ;;
esac
read -r init
echo "Codex starting"
echo '{"id":1,"result":{}}'
read -r ready
read -r account
echo '{"id":2,"result":{"account":null}}'
""")
            cli.chmod(0o755)
            with session(preferred=str(cli)) as client:
                self.assertIsNone(client.account())

    def test_diagnostic_without_raw_logs(self):
        import tempfile
        from pathlib import Path

        from account import session

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("account.HOME", Path(tmp) / "state"),
        ):
            cli = Path(tmp) / "codex"
            cli.write_text("""#!/bin/sh
echo 'private-info unknown configuration field `features.apps`' >&2
exit 2
""")
            cli.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "features.apps") as exc:
                with session(preferred=str(cli)):
                    self.fail("Start should have failed")
            self.assertNotIn("private-info", str(exc.exception))
