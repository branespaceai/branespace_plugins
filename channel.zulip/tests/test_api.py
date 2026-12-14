"""Strict REST client over an injected transport; nothing reaches a Zulip server."""

from __future__ import annotations

import base64
import http.client
import io
import json
import os
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

from tests.doubles import API_KEY, EMAIL, SERVER
from zulip_channel import api
from zulip_channel.api import Credentials, ZulipApiError, ZulipUnavailable, call

ROOT = Path(__file__).parents[1]
CREDENTIALS = Credentials(EMAIL, API_KEY)
OK = b'{"result":"success","msg":"","id":7}'


class Recorder:
    def __init__(self, status=200, body=OK):
        self.status, self.body, self.requests = status, body, []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body, timeout))
        return self.status, self.body


class Response:
    """An http.client response after Python has read it: `length` is what Content-Length still owes."""

    def __init__(self, body, length=0, status=200):
        self.status, self._body, self.length, self.reads = status, body, length, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit):
        self.reads.append(limit)
        return self._body


class Opener:
    def __init__(self, outcome):
        self.outcome, self.requests = outcome, []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


class CallTests(unittest.TestCase):
    def test_requests_carry_basic_credentials_and_form_or_query_fields(self):
        recorder = Recorder()
        self.assertEqual(call(SERVER, CREDENTIALS, "GET", "users/me", transport=recorder)["id"], 7)
        [(method, url, headers, body, timeout)] = recorder.requests
        self.assertEqual((method, url, body, timeout), ("GET", SERVER + "/api/v1/users/me", None, 15.0))
        expected = base64.b64encode(f"{EMAIL}:{API_KEY}".encode()).decode()
        self.assertEqual(headers["Authorization"], "Basic " + expected)
        self.assertNotIn("Content-Type", headers)
        posted = Recorder()
        fields = {"type": "direct", "to": "[8]", "content": "```text\n" + chr(0xE9) + " & x=1\n```"}
        call(SERVER, CREDENTIALS, "POST", "messages", fields, transport=posted)
        [(method, url, headers, body, _)] = posted.requests
        self.assertEqual((method, url), ("POST", SERVER + "/api/v1/messages"))
        self.assertEqual(headers["Content-Type"], "application/x-www-form-urlencoded")
        self.assertEqual(dict(urllib.parse.parse_qsl(body.decode("ascii"))), fields)
        polled = Recorder()
        params = {"queue_id": "q-1", "last_event_id": "-1"}
        call(SERVER, CREDENTIALS, "GET", "events", params, timeout=90, transport=polled)
        [(method, url, headers, body, timeout)] = polled.requests
        self.assertEqual((body, timeout), (None, 90))
        self.assertEqual(url, SERVER + "/api/v1/events?queue_id=q-1&last_event_id=-1")
        deleted = Recorder()
        call(SERVER, CREDENTIALS, "DELETE", "events", {"queue_id": "q-1"}, transport=deleted)
        self.assertEqual(deleted.requests[0][3], b"queue_id=q-1")
        users = Recorder()
        call(SERVER, CREDENTIALS, "GET", "users/42", transport=users)
        self.assertEqual(users.requests[0][1], SERVER + "/api/v1/users/42")

    def test_only_the_closed_calls_canonical_servers_and_valid_credentials_are_sent(self):
        recorder = Recorder()
        for method, path in (
            ("GET", "messages"),
            ("POST", "users/me"),
            ("DELETE", "users/42"),
            ("GET", "users/042"),
            ("GET", "users/me/subscriptions"),
            ("GET", "users/42?x=1"),
            ("GET", "users"),
            ("PATCH", "messages"),
            ("GET", None),
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                call(SERVER, CREDENTIALS, method, path, transport=recorder)
        for server in (SERVER + "/", "http://zulip.example.test", SERVER + "/zulip", None):
            with self.subTest(server=server), self.assertRaises(ValueError):
                call(server, CREDENTIALS, "GET", "users/me", transport=recorder)
        for credentials in ((EMAIL, API_KEY), None, "Basic x"):
            with self.subTest(credentials=type(credentials)), self.assertRaises(ValueError):
                call(SERVER, credentials, "GET", "users/me", transport=recorder)
        for params in ({"Queue": "x"}, {"queue_id": 5}, ["queue_id"], {"queue-id": "x"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                call(SERVER, CREDENTIALS, "GET", "events", params, transport=recorder)
        for timeout in (0, -1, 601, True, "15"):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                call(SERVER, CREDENTIALS, "GET", "users/me", timeout=timeout, transport=recorder)
        self.assertEqual(recorder.requests, [])

    def test_credentials_are_checked_and_never_shown(self):
        for email, key in (
            ("bot:x@zulip.example.test", API_KEY),
            (EMAIL, API_KEY[:-1]),
            (EMAIL, API_KEY + "\r\nX: 1"),
            (None, API_KEY),
            (EMAIL, None),
        ):
            with self.subTest(email=email), self.assertRaises(ValueError) as raised:
                Credentials(email, key)
            self.assertNotIn(API_KEY[:20], str(raised.exception))
        self.assertNotIn(API_KEY, repr(CREDENTIALS) + str(CREDENTIALS))

    def test_refusals_are_distinct_from_uncertain_transport(self):
        cases = (
            (Recorder(400, b""), ZulipApiError),
            (Recorder(401, b""), ZulipApiError),
            (Recorder(403, b""), ZulipApiError),
            (Recorder(429, b""), ZulipApiError),
            (Recorder(500, b""), ZulipUnavailable),
            (Recorder(502, b""), ZulipUnavailable),
            (Recorder(302, b""), ZulipUnavailable),
            (Recorder(201), ZulipUnavailable),
            (Recorder(body=b'{"result":"error","msg":"x"}'), ZulipUnavailable),
            (Recorder(body=b'{"msg":""}'), ZulipUnavailable),
            (Recorder(body=b"[]"), ZulipUnavailable),
            (Recorder(body=b"not json"), ZulipUnavailable),
            (Recorder(body=b'{"result":"success","result":"success"}'), ZulipUnavailable),
            (Recorder(body=b'{"result":"success","id":NaN}'), ZulipUnavailable),
            (Recorder(body=b"\xff"), ZulipUnavailable),
            (Recorder(body=b" " * (api.MAX_RESPONSE_BYTES + 1)), ZulipUnavailable),
            (Recorder(body="not bytes"), ZulipUnavailable),
            (Recorder(status=True), ZulipUnavailable),
        )
        for recorder, error in cases:
            with self.subTest(status=recorder.status, body=str(recorder.body)[:40]):
                with self.assertRaises(error) as raised:
                    call(SERVER, CREDENTIALS, "GET", "users/me", transport=recorder)
                self.assertNotIn(API_KEY, str(raised.exception))
        with self.assertRaises(ZulipApiError) as raised:
            call(SERVER, CREDENTIALS, "GET", "users/me", transport=Recorder(401, b""))
        self.assertEqual((raised.exception.status, str(raised.exception)), (401, "zulip_http_401"))


class TransportTests(unittest.TestCase):
    URL = SERVER + "/api/v1/users/me"

    def test_the_opener_ignores_environment_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1", "https_proxy": "x"}):
            opener = api._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsInstance(redirect, api._NoRedirect)
        self.assertIsNone(redirect.redirect_request(None, None, 302, "Found", {}, "https://x.invalid"))
        [https] = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        context = https._context
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, api.ssl.CERT_REQUIRED)
        self.assertGreaterEqual(context.minimum_version, api.ssl.TLSVersion.TLSv1_2)

    def test_a_complete_answer_is_returned_whole(self):
        response = Response(OK)
        with patch.object(api, "_opener", return_value=Opener(response)):
            self.assertEqual(api.https_transport("GET", self.URL, {}, None, 1.0), (200, OK))
        self.assertEqual(response.reads, [api.MAX_RESPONSE_BYTES + 1])

    def test_a_200_cut_short_is_a_transport_failure(self):
        # Content-Length promised 40 more bytes than the connection delivered.
        for length in (40, 1):
            with self.subTest(length=length):
                opener = Opener(Response(OK[:10], length=length))
                with patch.object(api, "_opener", return_value=opener):
                    with self.assertRaises(ZulipUnavailable) as raised:
                        api.https_transport("GET", self.URL, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "zulip_response_incomplete")

    def test_the_real_response_class_reports_what_a_short_body_still_owes(self):
        # The CPython behavior the check above relies on, with an in-memory socket.
        class Socket:
            def __init__(self, data):
                self.data = data

            def makefile(self, mode):
                return io.BytesIO(self.data)

        def response(promised, sent):
            head = f"HTTP/1.1 200 OK\r\nContent-Length: {promised}\r\n\r\n".encode()
            value = http.client.HTTPResponse(Socket(head + sent), method="GET")
            value.begin()
            return value

        short = response(len(OK), OK[:10])
        self.assertEqual(short.read(api.MAX_RESPONSE_BYTES + 1), OK[:10])  # No error raised.
        self.assertEqual(short.length, len(OK) - 10)
        whole = response(len(OK), OK)
        self.assertEqual(whole.read(api.MAX_RESPONSE_BYTES + 1), OK)
        self.assertEqual(whole.length, 0)

    def test_transport_errors_never_carry_the_url_or_credentials(self):
        for error in (
            urllib.error.URLError("dns " + API_KEY),
            OSError("reset " + API_KEY),
            TimeoutError("timed out"),
            http.client.IncompleteRead(b"partial " + API_KEY.encode()),
        ):
            with self.subTest(error=type(error).__name__):
                with patch.object(api, "_opener", return_value=Opener(error)):
                    with self.assertRaises(ZulipUnavailable) as raised:
                        api.https_transport("GET", self.URL, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "zulip_unreachable")
                self.assertIsNone(raised.exception.__cause__)
                self.assertTrue(raised.exception.__suppress_context__)
        refusal = urllib.error.HTTPError(self.URL, 403, "Forbidden " + API_KEY, {}, None)
        with patch.object(api, "_opener", return_value=Opener(refusal)):
            self.assertEqual(api.https_transport("GET", self.URL, {}, None, 1.0), (403, b""))

    def test_the_request_names_this_plugins_release_and_method(self):
        opener = Opener(Response(OK))
        with patch.object(api, "_opener", return_value=opener):
            status, _ = api.https_transport(
                "DELETE", SERVER + "/api/v1/events", {"User-Agent": api._USER_AGENT}, b"x=1", 1.0
            )
        self.assertEqual(status, 200)
        [(request, timeout)] = opener.requests
        self.assertEqual((request.get_method(), timeout), ("DELETE", 1.0))
        version = json.loads((ROOT / "plugin.json").read_text())["version"]
        release = ".".join(version.split(".")[:2])
        self.assertEqual(request.get_header("User-agent"), "Branespace-Zulip-Channel/" + release)


if __name__ == "__main__":
    unittest.main()
