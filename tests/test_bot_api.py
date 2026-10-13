"""Strict Bot API client over an injected transport; nothing reaches Telegram."""

from __future__ import annotations

import json
import os
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from telegram_channel import bot_api
from telegram_channel.bot_api import TelegramApiError, TelegramUnavailable, call
from tests.doubles import TOKEN

ROOT = Path(__file__).parents[1]


class Recorder:
    def __init__(self, status=200, body=None):
        self.status, self.body, self.requests = status, body, []

    def __call__(self, url, body, timeout):
        self.requests.append((url, body, timeout))
        payload = self.body if self.body is not None else b'{"ok":true,"result":{"x":1}}'
        return self.status, payload


class BotApiTests(unittest.TestCase):
    def test_requests_use_the_fixed_host_and_exact_json_body(self):
        recorder = Recorder()
        result = call(TOKEN, "sendMessage", {"chat_id": 5, "text": "é"}, transport=recorder)
        self.assertEqual(result, {"x": 1})
        [(url, body, timeout)] = recorder.requests
        self.assertEqual(url, "https://api.telegram.org/bot" + TOKEN + "/sendMessage")
        self.assertEqual(json.loads(body), {"chat_id": 5, "text": "é"})
        self.assertEqual(timeout, 15.0)

    def test_only_closed_methods_and_well_formed_tokens_are_sent(self):
        recorder = Recorder()
        with self.assertRaises(ValueError):
            call(TOKEN, "deleteWebhook", {}, transport=recorder)
        for token in (
            "",
            "123",
            "abc:" + "A" * 30,
            "1:" + "A" * 30 + "/x",
            "1:short",
            None,
            "1:" + "A" * 30 + "\n",
            "1:" + "é" * 30,
        ):
            with self.subTest(token=token), self.assertRaises(ValueError):
                call(token, "getMe", {}, transport=recorder)
        self.assertEqual(recorder.requests, [])

    def test_refusals_are_distinct_from_uncertain_transport(self):
        cases = (
            (Recorder(400, b""), TelegramApiError),
            (Recorder(401, b""), TelegramApiError),
            (Recorder(409, b""), TelegramApiError),
            (Recorder(429, b""), TelegramApiError),
            (Recorder(500, b""), TelegramUnavailable),
            (Recorder(302, b""), TelegramUnavailable),
            (Recorder(body=b"not json"), TelegramUnavailable),
            (Recorder(body=b'{"ok":true,"ok":false,"result":1}'), TelegramUnavailable),
            (
                Recorder(body=b'{"ok":false,"error_code":400,"description":"x"}'),
                TelegramUnavailable,
            ),
            (Recorder(body=b'{"ok":true}'), TelegramUnavailable),
            (Recorder(body=b"[]"), TelegramUnavailable),
            (Recorder(body=b"x" * (bot_api.MAX_RESPONSE_BYTES + 1)), TelegramUnavailable),
            (Recorder(body="not bytes"), TelegramUnavailable),
        )
        for recorder, error in cases:
            with self.subTest(status=recorder.status, body=str(recorder.body)[:40]):
                with self.assertRaises(error) as raised:
                    call(TOKEN, "getMe", {}, transport=recorder)
                self.assertNotIn(TOKEN, str(raised.exception))
        with self.assertRaises(TelegramApiError) as raised:
            call(TOKEN, "getMe", {}, transport=Recorder(401, b""))
        self.assertEqual(
            (raised.exception.status, str(raised.exception)), (401, "telegram_http_401")
        )

    def test_the_opener_ignores_environment_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1", "https_proxy": "x"}):
            opener = bot_api._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsInstance(redirect, bot_api._NoRedirect)
        self.assertIsNone(
            redirect.redirect_request(None, None, 302, "Found", {}, "https://x.invalid")
        )

    def test_transport_errors_never_carry_the_url(self):
        class Opener:
            def __init__(self, error):
                self.error = error

            def open(self, request, timeout):
                raise self.error

        url = "https://api.telegram.org/bot" + TOKEN + "/getMe"
        for error in (
            urllib.error.URLError("dns " + TOKEN),
            OSError("reset " + TOKEN),
            TimeoutError("timed out"),
        ):
            with self.subTest(error=type(error).__name__):
                with patch.object(bot_api, "_opener", return_value=Opener(error)):
                    with self.assertRaises(TelegramUnavailable) as raised:
                        bot_api.https_transport(url, b"{}", 1.0)
                self.assertEqual(str(raised.exception), "telegram_unreachable")
                self.assertIsNone(raised.exception.__cause__)
                self.assertTrue(raised.exception.__suppress_context__)
        refusal = urllib.error.HTTPError(url, 403, "Forbidden " + TOKEN, {}, None)
        with patch.object(bot_api, "_opener", return_value=Opener(refusal)):
            self.assertEqual(bot_api.https_transport(url, b"{}", 1.0), (403, b""))

    def test_the_user_agent_names_this_plugins_release(self):
        seen = []

        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, limit):
                return b'{"ok":true,"result":1}'

        class Opener:
            def open(self, request, timeout):
                seen.append(request)
                return Response()

        url = "https://api.telegram.org/bot" + TOKEN + "/getMe"
        with patch.object(bot_api, "_opener", return_value=Opener()):
            self.assertEqual(bot_api.https_transport(url, b"{}", 1.0)[0], 200)
        [request] = seen
        version = json.loads((ROOT / "plugin.json").read_text())["version"]
        release = ".".join(version.split(".")[:2])
        self.assertEqual(request.get_header("User-agent"), "Branespace-Telegram-Channel/" + release)


if __name__ == "__main__":
    unittest.main()
