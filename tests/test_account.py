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

    @patch("account.webbrowser.open")
    def test_login(self, browser):
        self.client.call.return_value = {
            "authUrl": "https://example.org",
            "loginId": "id",
        }
        with self.assertRaises(ValueError):
            self.client.login()
        browser.assert_not_called()
        self.client.call.return_value["authUrl"] = "https://auth.openai.com/authorize"
        self.client.events.return_value = [
            {
                "method": "account/login/completed",
                "params": {"loginId": "id", "success": True},
            }
        ]
        self.client.login()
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

    def test_result(self):
        for status in ("completed", "failed"):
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
