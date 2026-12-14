"""The closed set of Open Platform calls and the strict HTTPS transport."""

from __future__ import annotations

import http.client
import io
import json
import os
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from lark_channel import api
from lark_channel.api import Credentials, LarkApiError, LarkUnavailable
from tests.doubles import APP_ID, APP_SECRET, SOCKET_URL, TOKEN, LarkServer, answer

ROOT = Path(__file__).parents[1]
LARK = Credentials("lark", APP_ID, APP_SECRET)
FEISHU = Credentials("feishu", APP_ID, APP_SECRET)
OK = b'{"code":0,"msg":"success","data":{}}'


class Recorder:
    def __init__(self, status=200, body=OK):
        self.status, self.body, self.requests = status, body, []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body, timeout))
        return self.status, self.body


class CallTests(unittest.TestCase):
    def test_each_call_has_one_fixed_method_url_and_authority(self):
        expected = {
            api.TOKEN: ("POST", "/open-apis/auth/v3/tenant_access_token/internal"),
            api.BOT: ("GET", "/open-apis/bot/v3/info"),
            api.APP: ("GET", "/open-apis/application/v6/applications/me?lang=en_us"),
            api.ENDPOINT: ("POST", "/callback/ws/endpoint"),
            api.SEND: ("POST", "/open-apis/im/v1/messages?receive_id_type=open_id"),
        }
        self.assertEqual(api.CALLS, expected)
        for credentials, origin in (
            (LARK, "https://open.larksuite.com"),
            (FEISHU, "https://open.feishu.cn"),
        ):
            for name, (method, path) in expected.items():
                with self.subTest(platform=credentials.platform, call=name):
                    recorder = Recorder()
                    signed = name in (api.BOT, api.APP, api.SEND)
                    body = b'{"receive_id":"x"}' if name == api.SEND else None
                    api.call(credentials, name, body, token=TOKEN if signed else None,
                             transport=recorder)  # fmt: skip
                    [(sent_method, url, headers, data, timeout)] = recorder.requests
                    self.assertEqual((sent_method, url, timeout), (method, origin + path, 15.0))
                    self.assertEqual(
                        headers.get("Authorization"), f"Bearer {TOKEN}" if signed else None
                    )
                    self.assertEqual(headers["User-Agent"], "Branespace-Lark-Channel/0.1")

    def test_the_secret_goes_only_in_the_token_and_endpoint_bodies(self):
        recorder = Recorder()
        api.call(LARK, api.TOKEN, transport=recorder)
        api.call(LARK, api.ENDPOINT, transport=recorder)
        api.call(LARK, api.SEND, b"{}", token=TOKEN, transport=recorder)
        api.call(LARK, api.BOT, token=TOKEN, transport=recorder)
        token, endpoint, send, bot = recorder.requests
        self.assertEqual(json.loads(token[3]), {"app_id": APP_ID, "app_secret": APP_SECRET})
        self.assertEqual(json.loads(endpoint[3]), {"AppID": APP_ID, "AppSecret": APP_SECRET})
        self.assertEqual(endpoint[2]["locale"], "zh")
        self.assertEqual(token[2]["Content-Type"], "application/json; charset=utf-8")
        for method, url, headers, body, _ in (send, bot):
            self.assertNotIn(APP_SECRET, url + repr(headers) + repr(body))
        self.assertIsNone(bot[3])
        self.assertNotIn("Authorization", token[2])
        self.assertNotIn("Authorization", endpoint[2])

    def test_nothing_is_sent_for_a_call_outside_the_closed_set_or_a_bad_argument(self):
        recorder = Recorder()
        for args, kwargs in (
            ((LARK, "chats"), {}),
            ((LARK, "GET /open-apis/im/v1/chats"), {}),
            (("lark", api.TOKEN), {}),
            ((LARK, api.TOKEN), {"token": TOKEN}),
            ((LARK, api.BOT), {}),
            ((LARK, api.BOT), {"token": "t-bad token"}),
            ((LARK, api.BOT), {"token": "t-x\r\nX: y"}),
            ((LARK, api.BOT, b"{}"), {"token": TOKEN}),
            ((LARK, api.TOKEN, b"{}"), {}),
            ((LARK, api.SEND), {"token": TOKEN}),
            ((LARK, api.SEND, "{}"), {"token": TOKEN}),
            ((LARK, api.SEND, b""), {"token": TOKEN}),
            ((LARK, api.SEND, b"x" * 30_001), {"token": TOKEN}),
            ((LARK, api.TOKEN), {"timeout": 0}),
            ((LARK, api.TOKEN), {"timeout": 61}),
            ((LARK, api.TOKEN), {"timeout": "5"}),
        ):
            with self.subTest(args=args[1:], kwargs=kwargs), self.assertRaises(ValueError):
                api.call(*args, transport=recorder, **kwargs)
        self.assertEqual(recorder.requests, [])

    def test_credentials_are_checked_and_never_shown(self):
        for values in (
            ("slack", APP_ID, APP_SECRET),
            ("lark", "app", APP_SECRET),
            ("lark", APP_ID, "x"),
        ):
            with self.subTest(values=values[:2]), self.assertRaises(ValueError):
                Credentials(*values)
        self.assertNotIn(APP_SECRET, repr(LARK))

    def test_refusals_are_distinct_from_uncertain_answers(self):
        for status, body, code in (
            (400, b'{"code":230020,"msg":"rate limited"}', 230020),
            (401, b'{"code":99991663,"msg":"token invalid"}', 99991663),
            (400, b"not json", None),
            (429, b"", None),
            (403, b'{"code":0}', None),
        ):
            with self.subTest(status=status, body=body):
                with self.assertRaises(LarkApiError) as raised:
                    api.call(LARK, api.TOKEN, transport=Recorder(status, body))
                self.assertEqual((raised.exception.status, raised.exception.code), (status, code))
                self.assertEqual(str(raised.exception), f"lark_http_{status}")
        for status, body in (
            (200, b'{"code":1,"msg":"system busy"}'),
            (200, b'{"msg":"no code"}'),
            (200, b'{"code":0.0}'),
            (200, b'{"code":false}'),
            (200, b'{"code":0,"code":0}'),
            (200, b'{"code":NaN}'),
            (200, b"[0]"),
            (200, b"\xff"),
            (200, OK + b" " * (api.MAX_RESPONSE_BYTES + 1 - len(OK))),
            (500, OK),
            (302, OK),
            (None, OK),
        ):
            with self.subTest(status=status, body=body[:20]):
                with self.assertRaises(LarkUnavailable):
                    api.call(LARK, api.TOKEN, transport=Recorder(status, body))

    def test_an_answer_may_fill_the_size_bound_exactly(self):
        body = OK + b" " * (api.MAX_RESPONSE_BYTES - len(OK))
        self.assertEqual(api.call(LARK, api.TOKEN, transport=Recorder(200, body))["code"], 0)

    def test_a_tenant_token_must_be_a_plain_token(self):
        self.assertEqual(api.tenant_token(LARK, transport=LarkServer()), TOKEN)
        for token in (None, "", "short", "t-has space here", "t-\u00e9" * 4, 7):
            body = json.dumps({"code": 0, "tenant_access_token": token}).encode()
            with self.subTest(token=token), self.assertRaises(LarkUnavailable):
                api.tenant_token(LARK, transport=LarkServer(tenant_token=(200, body)))

    def test_the_endpoint_answer_yields_its_url_and_config(self):
        url, config = api.endpoint(LARK, transport=LarkServer())
        self.assertEqual((url, config["PingInterval"]), (SOCKET_URL, 120))
        for data in (None, {}, {"URL": 7}, "wss://x"):
            with self.subTest(data=data), self.assertRaises(LarkUnavailable):
                api.endpoint(LARK, transport=LarkServer(endpoint=(200, answer(data=data))))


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


class _Socket:
    def __init__(self, data):
        self.data = data

    def makefile(self, mode):
        return io.BytesIO(self.data)


def real_response(promised: int, sent: bytes, status="200 OK") -> http.client.HTTPResponse:
    head = f"HTTP/1.1 {status}\r\nContent-Length: {promised}\r\n\r\n".encode()
    value = http.client.HTTPResponse(_Socket(head + sent), method="POST")
    value.begin()
    return value


class TransportTests(unittest.TestCase):
    URL = "https://open.larksuite.com/open-apis/bot/v3/info"

    def test_the_opener_ignores_environment_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1", "https_proxy": "x"}):
            opener = api._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsInstance(redirect, api._NoRedirect)
        self.assertIsNone(
            redirect.redirect_request(None, None, 302, "Found", {}, "https://x.invalid")
        )
        [https] = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        context = https._context
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, api.ssl.CERT_REQUIRED)
        self.assertGreaterEqual(context.minimum_version, api.ssl.TLSVersion.TLSv1_2)

    def test_tls_is_at_least_1_2_even_where_the_system_allows_less(self):
        real = api.ssl.create_default_context

        def permissive(*args, **kwargs):
            context = real(*args, **kwargs)
            context.minimum_version = api.ssl.TLSVersion.MINIMUM_SUPPORTED
            return context

        with patch.object(api.ssl, "create_default_context", permissive):
            opener = api._opener()
        [https] = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        self.assertEqual(https._context.minimum_version, api.ssl.TLSVersion.TLSv1_2)

    def test_a_complete_answer_is_returned_whole(self):
        response = Response(OK)
        with patch.object(api, "_opener", return_value=Opener(response)):
            self.assertEqual(api.https_transport("GET", self.URL, {}, None, 1.0), (200, OK))
        self.assertEqual(response.reads, [api.MAX_RESPONSE_BYTES + 1])

    def test_a_200_cut_short_is_a_transport_failure(self):
        for length in (40, 1):
            with self.subTest(length=length):
                opener = Opener(Response(OK[:10], length=length))
                with patch.object(api, "_opener", return_value=opener):
                    with self.assertRaises(LarkUnavailable) as raised:
                        api.https_transport("GET", self.URL, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "lark_response_incomplete")

    def test_the_real_response_class_reports_what_a_short_body_still_owes(self):
        short = real_response(len(OK), OK[:10])
        self.assertEqual(short.read(api.MAX_RESPONSE_BYTES + 1), OK[:10])  # No error raised.
        self.assertEqual(short.length, len(OK) - 10)
        whole = real_response(len(OK), OK)
        self.assertEqual(whole.read(api.MAX_RESPONSE_BYTES + 1), OK)
        self.assertEqual(whole.length, 0)

    def test_a_refusal_keeps_its_body_only_when_whole(self):
        refusal = b'{"code":230020,"msg":"limit"}'
        for sent, body in ((refusal, refusal), (refusal[:9], b"")):
            with self.subTest(sent=sent):
                fp = real_response(len(refusal), sent, "400 Bad Request")
                error = urllib.error.HTTPError(self.URL, 400, "Bad Request", {}, fp)
                with patch.object(api, "_opener", return_value=Opener(error)):
                    self.assertEqual(
                        api.https_transport("POST", self.URL, {}, b"{}", 1.0), (400, body)
                    )
        error = urllib.error.HTTPError(self.URL, 403, "Forbidden", {}, None)
        with patch.object(api, "_opener", return_value=Opener(error)):
            self.assertEqual(api.https_transport("GET", self.URL, {}, None, 1.0), (403, b""))

    def test_transport_errors_never_carry_the_url_or_secret(self):
        for error in (
            urllib.error.URLError("dns " + APP_SECRET),
            OSError("reset " + APP_SECRET),
            TimeoutError("timed out"),
            http.client.IncompleteRead(b"partial " + APP_SECRET.encode()),
            ValueError("bad url " + APP_SECRET),
        ):
            with self.subTest(error=type(error).__name__):
                with patch.object(api, "_opener", return_value=Opener(error)):
                    with self.assertRaises(LarkUnavailable) as raised:
                        api.https_transport("GET", self.URL, {}, None, 1.0)
                self.assertEqual(str(raised.exception), "lark_unreachable")
                self.assertIsNone(raised.exception.__cause__)
                self.assertTrue(raised.exception.__suppress_context__)

    def test_the_request_names_this_plugins_release_and_method(self):
        opener = Opener(Response(OK))
        with patch.object(api, "_opener", return_value=opener):
            status, _ = api.https_transport(
                "POST", self.URL, {"User-Agent": api._USER_AGENT}, b"{}", 1.0
            )
        self.assertEqual(status, 200)
        [(request, timeout)] = opener.requests
        self.assertEqual((request.get_method(), timeout), ("POST", 1.0))
        version = json.loads((ROOT / "plugin.json").read_text())["version"]
        release = ".".join(version.split(".")[:2])
        self.assertEqual(request.get_header("User-agent"), "Branespace-Lark-Channel/" + release)


if __name__ == "__main__":
    unittest.main()
