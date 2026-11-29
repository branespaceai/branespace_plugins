"""Strict HTTP client over an injected transport; nothing reaches Discord."""

from __future__ import annotations

import json
import os
import unittest
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from discord_channel import rest
from discord_channel.rest import DiscordApiError, DiscordUnavailable, Holds, call
from tests.doubles import CHAT, TOKEN

ROOT = Path(__file__).parents[1]


class Recorder:
    def __init__(self, status=200, body=None, headers=None):
        self.status, self.body, self.headers, self.requests = status, body, headers, []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body, timeout))
        payload = self.body if self.body is not None else b'{"id":"1"}'
        return self.status, self.headers or {}, payload


class RestTests(unittest.TestCase):
    def test_requests_use_the_fixed_host_the_bot_header_and_exact_json(self):
        recorder = Recorder()
        answer = call(
            TOKEN,
            "POST",
            f"/channels/{CHAT}/messages",
            {"content": chr(0xE9)},
            transport=recorder,
        )
        self.assertEqual((answer.value, answer.hold), ({"id": "1"}, 0.0))
        [(method, url, headers, body, timeout)] = recorder.requests
        self.assertEqual(
            (method, url), ("POST", "https://discord.com/api/v10/channels/" + CHAT + "/messages")
        )
        self.assertEqual(headers["Authorization"], "Bot " + TOKEN)
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(json.loads(body), {"content": chr(0xE9)})
        self.assertEqual(timeout, 15.0)
        call(TOKEN, "GET", "/users/@me", transport=recorder)
        method, url, headers, body, _ = recorder.requests[1]
        self.assertEqual(
            (method, url, body), ("GET", "https://discord.com/api/v10/users/@me", None)
        )
        self.assertNotIn("Content-Type", headers)

    def test_only_the_closed_requests_and_header_safe_tokens_are_sent(self):
        recorder = Recorder()
        for method, path, body in (
            ("GET", f"/channels/{CHAT}/messages", None),
            ("POST", f"/channels/{CHAT}/messages/1", {}),
            ("POST", "/channels/0/messages", {}),
            ("POST", f"/channels/{2**64}/messages", {}),
            ("POST", "/channels/1/messages?wait=true", {}),
            ("DELETE", "/users/@me/channels", None),
            ("PATCH", "/applications/@me", {}),
            ("POST", "/guilds/1/channels", {}),
            ("GET", "/users/@me", {"unexpected": "body"}),
            ("GET", None, None),
        ):
            with self.subTest(method=method, path=path), self.assertRaises(ValueError):
                call(TOKEN, method, path, body, transport=recorder)
        for token in (
            "",
            "short",
            None,
            TOKEN + "\n",
            TOKEN + " x",
            "Bot " + TOKEN,
            TOKEN[:20] + chr(0xE9) + TOKEN[20:],
            "x" * 513,
        ):
            with self.subTest(token=str(token)[:12]), self.assertRaises(ValueError):
                call(token, "GET", "/users/@me", transport=recorder)
        self.assertEqual(recorder.requests, [])

    def test_refusals_are_distinct_from_uncertain_transport(self):
        cases = (
            (Recorder(400, b""), DiscordApiError),
            (Recorder(401, b""), DiscordApiError),
            (Recorder(403, b""), DiscordApiError),
            (Recorder(404, b""), DiscordApiError),
            (Recorder(429, b""), DiscordApiError),
            (Recorder(500, b""), DiscordUnavailable),
            (Recorder(502, b""), DiscordUnavailable),
            (Recorder(204, b""), DiscordUnavailable),
            (Recorder(302, b""), DiscordUnavailable),
            (Recorder("200", b"{}"), DiscordUnavailable),
            (Recorder(body=b"not json"), DiscordUnavailable),
            (Recorder(body=b'{"id":"1","id":"2"}'), DiscordUnavailable),
            (Recorder(body=b"[]"), DiscordUnavailable),
            (Recorder(body=b"x" * (rest.MAX_RESPONSE_BYTES + 1)), DiscordUnavailable),
            (Recorder(body="not bytes"), DiscordUnavailable),
        )
        for recorder, error in cases:
            with self.subTest(status=recorder.status, body=str(recorder.body)[:40]):
                with self.assertRaises(error) as raised:
                    call(TOKEN, "GET", "/users/@me", transport=recorder)
                self.assertNotIn(TOKEN, str(raised.exception))
        with self.assertRaises(DiscordApiError) as raised:
            call(TOKEN, "GET", "/users/@me", transport=Recorder(403, b""))
        self.assertEqual(
            (raised.exception.status, str(raised.exception), raised.exception.retry_after),
            (403, "discord_http_403", 0.0),
        )

    def test_rate_limit_headers_become_bounded_waits(self):
        limited = Recorder(429, b"", {"retry-after": "1.5"})
        with self.assertRaises(DiscordApiError) as raised:
            call(TOKEN, "GET", "/users/@me", transport=limited)
        self.assertEqual(raised.exception.retry_after, 1.5)
        for headers, hold in (
            ({"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "0.25"}, 0.25),
            ({"x-ratelimit-remaining": "4", "x-ratelimit-reset-after": "0.25"}, 0.0),
            ({"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "soon"}, 0.0),
            ({"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "-1"}, 0.0),
            ({"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "99999"}, 0.0),
            ({"x-ratelimit-remaining": "0"}, 0.0),
        ):
            with self.subTest(headers=headers):
                answer = call(TOKEN, "GET", "/users/@me", transport=Recorder(headers=headers))
                self.assertEqual(answer.hold, hold)
        for value in (None, "", "nan", "inf", "0", "1" * 17):
            with self.subTest(value=value):
                limited = Recorder(429, b"", {"retry-after": value} if value is not None else {})
                with self.assertRaises(DiscordApiError) as raised:
                    call(TOKEN, "GET", "/users/@me", transport=limited)
                self.assertEqual(raised.exception.retry_after, 0.0)

    def test_only_single_rate_limit_headers_are_kept(self):
        headers = Message()
        headers["X-RateLimit-Remaining"] = "0"
        headers["X-RateLimit-Reset-After"] = "1.0"
        headers["Retry-After"] = "2"
        headers["Retry-After"] = "3"
        headers["Set-Cookie"] = "secret=1"
        self.assertEqual(
            rest._kept(headers), {"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "1.0"}
        )
        self.assertEqual(rest._kept(None), {})

    def test_the_opener_ignores_environment_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1", "https_proxy": "x"}):
            opener = rest._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsInstance(redirect, rest._NoRedirect)
        self.assertIsNone(
            redirect.redirect_request(None, None, 302, "Found", {}, "https://x.invalid")
        )

    def test_transport_errors_never_carry_the_url_or_token(self):
        class Opener:
            def __init__(self, error):
                self.error = error

            def open(self, request, timeout):
                raise self.error

        url = rest.API + "/users/@me"
        for error in (
            urllib.error.URLError("dns " + TOKEN),
            OSError("reset " + TOKEN),
            TimeoutError("timed out"),
            rest.http.client.IncompleteRead(b"partial " + TOKEN.encode()),
        ):
            with self.subTest(error=type(error).__name__):
                with patch.object(rest, "_opener", return_value=Opener(error)):
                    with self.assertRaises(DiscordUnavailable) as raised:
                        rest.https_transport("GET", url, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "discord_unreachable")
                self.assertIsNone(raised.exception.__cause__)
                self.assertTrue(raised.exception.__suppress_context__)
        headers = Message()
        headers["Retry-After"] = "4"
        refusal = urllib.error.HTTPError(url, 429, "Too Many " + TOKEN, headers, None)
        with patch.object(rest, "_opener", return_value=Opener(refusal)):
            self.assertEqual(
                rest.https_transport("GET", url, {}, None, 1.0), (429, {"retry-after": "4"}, b"")
            )

    def test_the_user_agent_follows_discords_format_and_names_this_release(self):
        seen = []

        class Response:
            status = 200
            headers = Message()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, limit):
                return b'{"id":"1"}'

        class Opener:
            def open(self, request, timeout):
                seen.append(request)
                return Response()

        with patch.object(rest, "_opener", return_value=Opener()):
            call(TOKEN, "GET", "/users/@me")
        [request] = seen
        version = json.loads((ROOT / "plugin.json").read_text())["version"]
        release = ".".join(version.split(".")[:2])
        self.assertEqual(
            request.get_header("User-agent"), f"DiscordBot (https://branespace.ai, {release})"
        )
        self.assertEqual(request.get_header("Authorization"), "Bot " + TOKEN)


class HoldTests(unittest.TestCase):
    def holds(self):
        clock, slept = [100.0], []
        holds = Holds(clock=lambda: clock[0], sleep=slept.append)
        return holds, clock, slept

    def test_a_short_hold_is_waited_out_before_the_one_attempt(self):
        holds, clock, slept = self.holds()
        holds.note("bot", 2.0)
        holds.wait("bot", limit=5.0)
        self.assertEqual(slept, [2.0])
        holds.wait("other", limit=5.0)
        self.assertEqual(slept, [2.0])

    def test_a_long_hold_refuses_and_an_expired_one_is_forgotten(self):
        holds, clock, slept = self.holds()
        holds.note("bot", 30.0)
        with self.assertRaises(ValueError):
            holds.wait("bot", limit=5.0)
        holds.note("bot", 1.0)  # A shorter later hold never shortens a longer one.
        with self.assertRaises(ValueError):
            holds.wait("bot", limit=5.0)
        clock[0] += 31
        holds.wait("bot", limit=5.0)
        self.assertEqual((slept, holds._until), ([], {}))

    def test_only_bounded_float_waits_are_noted(self):
        holds, _, slept = self.holds()
        for value in (0.0, -1.0, 4000.0, 2, "2", None, float("nan")):
            holds.note("bot", value)
        holds.wait("bot", limit=5.0)
        self.assertEqual((slept, holds._until), ([], {}))


if __name__ == "__main__":
    unittest.main()
