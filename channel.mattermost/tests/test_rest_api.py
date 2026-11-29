"""Strict REST client over an injected transport; nothing reaches a Mattermost server."""

from __future__ import annotations

import http.client
import json
import os
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from mattermost_channel import rest_api
from mattermost_channel.rest_api import MattermostApiError, MattermostUnavailable, call
from tests.doubles import SERVER, TOKEN

ROOT = Path(__file__).parents[1]


class Recorder:
    def __init__(self, status=200, body=None):
        self.status, self.body, self.requests = status, body, []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body, timeout))
        payload = self.body if self.body is not None else b'{"id":"x"}'
        return self.status, payload


class RestApiTests(unittest.TestCase):
    def test_requests_use_the_configured_server_bearer_and_exact_json(self):
        recorder = Recorder()
        self.assertEqual(call(SERVER, TOKEN, "GET", "users/me", transport=recorder), {"id": "x"})
        [(method, url, headers, body, timeout)] = recorder.requests
        self.assertEqual((method, url, body, timeout), ("GET", SERVER + "/api/v4/users/me", None, 15.0))
        self.assertEqual(headers["Authorization"], "Bearer " + TOKEN)
        self.assertNotIn("Content-Type", headers)
        created = Recorder(201)
        message = {"channel_id": "c", "message": chr(0xE9)}
        call(SERVER, TOKEN, "POST", "posts", message, transport=created)
        [(method, url, headers, body, _)] = created.requests
        self.assertEqual((method, url), ("POST", SERVER + "/api/v4/posts"))
        self.assertEqual(json.loads(body), message)
        self.assertEqual(headers["Content-Type"], "application/json")
        subpath = Recorder()
        call(SERVER + "/team/chat", TOKEN, "POST", "users/ids", ["a"], transport=subpath)
        self.assertEqual(subpath.requests[0][1], SERVER + "/team/chat/api/v4/users/ids")

    def test_only_the_closed_calls_canonical_servers_and_well_formed_tokens_are_sent(self):
        recorder = Recorder()
        for method, path in (("DELETE", "posts"), ("GET", "users"), ("POST", "users/me")):
            with self.subTest(path=path), self.assertRaises(ValueError):
                call(SERVER, TOKEN, method, path, transport=recorder)
        for server in (SERVER + "/", "http://chat.example.test", "https://x.test/?a", None):
            with self.subTest(server=server), self.assertRaises(ValueError):
                call(server, TOKEN, "GET", "users/me", transport=recorder)
        for token in ("", TOKEN.upper(), TOKEN + "\n", TOKEN[:-1] + " ", "x" * 512, None):
            with self.subTest(token=ascii(token)), self.assertRaises(ValueError):
                call(SERVER, token, "GET", "users/me", transport=recorder)
        self.assertEqual(recorder.requests, [])

    def test_refusals_are_distinct_from_uncertain_transport(self):
        cases = (
            (Recorder(400, b""), MattermostApiError),
            (Recorder(401, b""), MattermostApiError),
            (Recorder(403, b""), MattermostApiError),
            (Recorder(413, b""), MattermostApiError),
            (Recorder(429, b""), MattermostApiError),
            (Recorder(500, b""), MattermostUnavailable),
            (Recorder(502, b""), MattermostUnavailable),
            (Recorder(302, b""), MattermostUnavailable),
            (Recorder(201), MattermostUnavailable),
            (Recorder(body=b"not json"), MattermostUnavailable),
            (Recorder(body=b'{"id":"a","id":"b"}'), MattermostUnavailable),
            (Recorder(body=b"[NaN]"), MattermostUnavailable),
            (Recorder(body=b"\xff"), MattermostUnavailable),
            (Recorder(body=b" " * (rest_api.MAX_RESPONSE_BYTES + 1)), MattermostUnavailable),
            (Recorder(body="not bytes"), MattermostUnavailable),
            (Recorder(status=True), MattermostUnavailable),
        )
        for recorder, error in cases:
            with self.subTest(status=recorder.status, body=str(recorder.body)[:40]):
                with self.assertRaises(error) as raised:
                    call(SERVER, TOKEN, "GET", "users/me", transport=recorder)
                self.assertNotIn(TOKEN, str(raised.exception))
        with self.assertRaises(MattermostUnavailable):
            call(SERVER, TOKEN, "POST", "posts", {}, transport=Recorder(200))
        with self.assertRaises(MattermostApiError) as raised:
            call(SERVER, TOKEN, "GET", "users/me", transport=Recorder(401, b""))
        self.assertEqual((raised.exception.status, str(raised.exception)), (401, "mattermost_http_401"))

    def test_the_opener_ignores_environment_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1", "https_proxy": "x"}):
            opener = rest_api._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsInstance(redirect, rest_api._NoRedirect)
        self.assertIsNone(
            redirect.redirect_request(None, None, 302, "Found", {}, "https://x.invalid")
        )
        [https] = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        context = https._context
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, rest_api.ssl.CERT_REQUIRED)
        self.assertGreaterEqual(context.minimum_version, rest_api.ssl.TLSVersion.TLSv1_2)

    def test_transport_errors_never_carry_the_url_or_token(self):
        class Opener:
            def __init__(self, error):
                self.error = error

            def open(self, request, timeout):
                raise self.error

        url = SERVER + "/api/v4/users/me"
        for error in (
            urllib.error.URLError("dns " + TOKEN),
            OSError("reset " + TOKEN),
            TimeoutError("timed out"),
            http.client.IncompleteRead(b"partial " + TOKEN.encode()),
        ):
            with self.subTest(error=type(error).__name__):
                with patch.object(rest_api, "_opener", return_value=Opener(error)):
                    with self.assertRaises(MattermostUnavailable) as raised:
                        rest_api.https_transport("GET", url, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "mattermost_unreachable")
                self.assertIsNone(raised.exception.__cause__)
                self.assertTrue(raised.exception.__suppress_context__)
        refusal = urllib.error.HTTPError(url, 403, "Forbidden " + TOKEN, {}, None)
        with patch.object(rest_api, "_opener", return_value=Opener(refusal)):
            self.assertEqual(rest_api.https_transport("GET", url, {}, None, 1.0), (403, b""))

    def test_the_request_names_this_plugins_release_and_method(self):
        seen = []

        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, limit):
                return b"{}"

        class Opener:
            def open(self, request, timeout):
                seen.append(request)
                return Response()

        with patch.object(rest_api, "_opener", return_value=Opener()):
            status, _ = rest_api.https_transport(
                "POST", SERVER + "/api/v4/posts", {"User-Agent": rest_api._USER_AGENT}, b"{}", 1.0
            )
        self.assertEqual(status, 200)
        [request] = seen
        self.assertEqual(request.get_method(), "POST")
        version = json.loads((ROOT / "plugin.json").read_text())["version"]
        release = ".".join(version.split(".")[:2])
        self.assertEqual(request.get_header("User-agent"), "Branespace-Mattermost-Channel/" + release)


if __name__ == "__main__":
    unittest.main()
