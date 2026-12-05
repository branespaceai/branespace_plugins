"""Fixed requests, opener hardening, caps, error mapping, deadlines and no retries."""

from __future__ import annotations

import http.client
import os
import socket
import ssl
import unittest
import urllib.error
import urllib.request
from unittest import mock

from tests.fakes import (
    FAKE_TOKEN,
    KEY,
    RENDER_URL,
    VERSION,
    FakeClock,
    FakeOpener,
    FakeResponse,
    ScriptTestCase,
    http_error,
    images_body,
    me_body,
    meta_body,
    respond,
)

PRIVATE_BODY = "private-error-body-text"


class OpenerTests(ScriptTestCase):
    def test_environment_proxies_are_ignored(self):
        proxies = {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}
        proxies.update({"http_proxy": "http://127.0.0.1:9", "ALL_PROXY": "http://127.0.0.1:9"})
        with mock.patch.dict(os.environ, proxies):
            opener = self.figma.build_opener()
            default = urllib.request.build_opener()
        # An empty ProxyHandler registers no protocol, so urllib keeps no proxy handler at all,
        # while a default opener would pick the environment's proxies up.
        proxy = urllib.request.ProxyHandler
        self.assertTrue(any(isinstance(h, proxy) for h in default.handlers))
        self.assertFalse(any(isinstance(h, proxy) for h in opener.handlers))
        self.assertFalse(any(hasattr(h, "proxy_open") for h in opener.handlers))

    def test_redirects_are_never_followed(self):
        opener = self.figma.build_opener()
        redirects = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertEqual([type(h) for h in redirects], [self.figma.NoRedirect])
        request = urllib.request.Request("https://api.figma.com/v1/me")
        for code in (301, 302, 303, 307, 308):
            self.assertIsNone(
                redirects[0].redirect_request(request, None, code, "", {}, "https://evil.example/")
            )

    def test_tls_verifies_certificates_and_host_names(self):
        opener = self.figma.build_opener()
        (https,) = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        context = getattr(https, "_context", None)
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_building_the_opener_opens_no_socket(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("socket")):
            self.figma.build_opener()


class RequestShapeTests(ScriptTestCase):
    def context(self, opener):
        ctx = self.figma._Context(opener, FakeClock(), str(self.home), str(self.turn), "x")
        ctx.token = FAKE_TOKEN
        return ctx

    def refused(self, endpoint, path, params=None, method="GET", token=FAKE_TOKEN):
        opener = FakeOpener()
        ctx = self.context(opener)
        ctx.token = token
        with self.assertRaises(self.figma.Failure) as caught:
            self.figma.api_request(ctx, endpoint, path, params, method)
        self.assertEqual(caught.exception.code, "request_refused")
        self.assertEqual(opener.requests, [])

    def test_only_get_on_fixed_paths_with_allowed_query_keys(self):
        files = "/v1/files/" + KEY
        for method in ("DELETE", "POST", "PUT", "PATCH", "HEAD", "get"):
            self.refused("me", "/v1/me", method=method)
        for endpoint, path in (
            ("me", "/v1/me/"),
            ("me", "https://api.figma.com/v1/me"),
            ("me", "/v1/me?x=1"),
            ("meta", files + "/../me/meta"),
            ("file", files + "/meta"),
            ("comments", files + "/comments/123"),
            ("comments", files + "/comments/123/reactions"),
            ("images", files),
            ("projects", "/v1/projects/1"),
            ("webhooks", "/v2/webhooks"),
        ):
            self.refused(endpoint, path)
        self.refused("file", files, {"plugin_data": "shared"})
        self.refused("file", files, {"geometry": "paths"})
        self.refused("nodes", files + "/nodes", {"ids": "1:2", "plugin_data": "x"})
        self.refused("comments", files + "/comments", {"as_md": "true"})
        for image_format in ("svg", "jpg", "pdf", None):
            params = {"ids": "1:2", "format": image_format}
            self.refused("images", "/v1/images/" + KEY, {k: v for k, v in params.items() if v})
        self.refused("me", "/v1/me", token=None)

    def test_request_url_method_headers_and_timeout(self):
        _, _, opener, _ = self.execute(["whoami"], respond(me_body()))
        (request,) = opener.requests
        self.assertEqual(request["url"], "https://api.figma.com/v1/me")
        self.assertEqual(request["method"], "GET")
        self.assertIsNone(request["data"])
        self.assertEqual(
            request["headers"],
            {
                "Accept": "application/json",
                "User-agent": "BranespaceFigmaSkill/0.2.0",
                "X-figma-token": FAKE_TOKEN,
            },
        )
        self.assertEqual(request["timeout"], 20)


class ErrorMappingTests(ScriptTestCase):
    def failed(self, error, code, exit_code):
        with mock.patch.object(self.figma.time, "sleep", side_effect=AssertionError("sleep")):
            result = self.execute(["meta", "--file=" + KEY], error)
        self.assertError(result, code, exit_code)
        self.assertEqual(len(result[2].requests), 1, "exactly one attempt")
        self.assertNotIn(PRIVATE_BODY, result[3])
        self.assertEqual(result[1]["calls"], [{"endpoint": "meta", "tier": 3}])
        return result[1]["error"]

    def test_http_status_codes(self):
        for status, code, exit_code in (
            (400, "figma_bad_request", 2),
            (401, "figma_forbidden", 4),
            (403, "figma_forbidden", 4),
            (404, "figma_not_found", 5),
            (429, "rate_limited", 7),
            (500, "figma_unavailable", 8),
            (503, "figma_unavailable", 8),
            (418, "figma_unavailable", 8),
            (302, "figma_unavailable", 8),
        ):
            error = self.failed(http_error(status), code, exit_code)
            self.assertEqual(error["http_status"], status)

    def test_rate_limit_reports_documented_headers_and_never_retries(self):
        headers = {
            "Retry-After": "90",
            "X-Figma-Plan-Tier": "pro",
            "X-Figma-Rate-Limit-Type": "low",
            "X-Figma-Upgrade-Link": "https://www.figma.com/pricing?upgrade-placeholder",
        }
        error = self.failed(http_error(429, headers), "rate_limited", 7)
        self.assertEqual(
            (error["retry_after_seconds"], error["plan_tier"], error["rate_limit_type"]),
            (90, "pro", "low"),
        )
        self.assertNotIn("upgrade", str(error))
        odd = {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT", "X-Figma-Plan-Tier": "gold"}
        odd["X-Figma-Rate-Limit-Type"] = "medium"
        error = self.failed(http_error(429, odd), "rate_limited", 7)
        self.assertEqual(
            (error["retry_after_seconds"], error["plan_tier"], error["rate_limit_type"]),
            (None, None, None),
        )
        for value in ("1e3", "-5", "12345678901", " 9"):
            error = self.failed(http_error(429, {"Retry-After": value}), "rate_limited", 7)
            self.assertIsNone(error["retry_after_seconds"], value)

    def test_network_failures(self):
        for failure in (
            urllib.error.URLError("refused"),
            socket.timeout("timed out"),
            ssl.SSLError("bad certificate"),
            ConnectionResetError("reset"),
            http.client.RemoteDisconnected("gone"),
            OSError("unreachable"),
        ):
            error = self.failed(failure, "network_error", 8)
            self.assertEqual(sorted(error), ["code", "message"])

    def test_a_render_host_network_error_names_no_url_or_path(self):
        argv = ["render", "--file=" + KEY, "--version=" + VERSION, "--node=2:1", "--scale=1"]
        for failure in (urllib.error.URLError("refused"), socket.timeout("timed out")):
            steps = [respond(meta_body()), respond(images_body()), failure]
            code, envelope, opener, text = self.execute(argv, *steps)
            self.assertEqual((code, envelope["error"]["code"]), (8, "network_error"))
            self.assertEqual(sorted(envelope["error"]), ["code", "message"])
            self.assertEqual(opener.requests[2]["url"], RENDER_URL)
            for private in ("amazonaws", "placeholder-render-id", "/images/", "://"):
                self.assertNotIn(private, text)
            self.assertEqual(self.outputs_listing(), [])

    def test_failure_while_reading_the_body(self):
        def broken(response):
            raise http.client.IncompleteRead(b"partial")

        result = self.execute(["whoami"], FakeResponse(b'{"id":', on_read=broken))
        self.assertError(result, "network_error", 8)

    def test_error_bodies_are_closed_and_never_read(self):
        error = http_error(403)
        self.failed(error, "figma_forbidden", 4)
        self.assertTrue(error.fp is None or error.fp.closed)


class CapsAndParsingTests(ScriptTestCase):
    limit = 8 * 1024 * 1024

    def test_content_length_over_the_cap_is_refused_unread(self):
        response = FakeResponse(b"{}", headers={"Content-Length": str(self.limit + 1)})
        result = self.execute(["whoami"], response)
        self.assertError(result, "response_too_large", 2)
        self.assertEqual(response.read1_calls, 0)
        self.assertTrue(response.closed)

    def test_streamed_body_one_byte_over_the_cap_is_refused(self):
        prefix, suffix = b'{"id":"1001","handle":"', b'"}'
        exact = prefix + b"a" * (self.limit - len(prefix) - len(suffix)) + suffix
        self.assertEqual(self.execute(["whoami"], FakeResponse(exact))[0], 0)
        over = prefix + b"a" * (self.limit + 1 - len(prefix) - len(suffix)) + suffix
        self.assertError(self.execute(["whoami"], FakeResponse(over)), "response_too_large", 2)

    def test_json_must_be_a_finite_object(self):
        for body in (
            b"[]",
            b'"text"',
            b"null",
            b'{"id": NaN}',
            b'{"id": Infinity}',
            b'{"id": -Infinity}',
            b'{"id": 1e400}',
            b'{"id": "\xff"}',
            b'{"id": "1"',
            b"",
            b'{"a":' * 200000 + b"1" + b"}" * 200000,
        ):
            result = self.execute(["whoami"], FakeResponse(body))
            self.assertError(result, "bad_response", 1)

    def test_body_is_read_in_bounded_chunks(self):
        response = FakeResponse(b'{"id":"1001","handle":"Pat"}', chunk=3)
        self.assertEqual(self.execute(["whoami"], response)[0], 0)
        self.assertGreater(response.read1_calls, 5)
        self.assertTrue(response.closed)


class OutputContractTests(ScriptTestCase):
    def test_the_last_output_guard_refuses_what_cannot_be_trimmed(self):
        with mock.patch.object(self.figma, "STDOUT_BUDGET", 120):
            code, envelope, _, text = self.execute(["whoami"], respond(me_body()))
        self.assertEqual(code, 1)
        self.assertEqual(
            envelope["error"],
            {"code": "output_too_large", "message": "The result does not fit the output limit."},
        )
        self.assertEqual(envelope["calls"], [{"endpoint": "me", "tier": 3}])
        self.assertNotIn("Pat Example", text)

    def test_an_unexpected_error_names_only_its_type(self):
        def broken(ctx, options):
            raise FileNotFoundError(2, "No such file", "/Users/someone/private/path")

        with mock.patch.dict(self.figma.HANDLERS, {"whoami": broken}):
            code, envelope, _, text = self.execute(["whoami"])
        self.assertEqual(code, 1)
        self.assertEqual(
            envelope["error"],
            {
                "code": "internal_error",
                "message": "Unexpected internal error.",
                "type": "FileNotFoundError",
            },
        )
        self.assertNotIn("someone", text)
        self.assertNotIn("No such file", text)

    def test_every_error_code_has_one_fixed_ascii_message(self):
        for code, (exit_code, message) in self.figma.ERRORS.items():
            self.assertIn(exit_code, (1, 2, 3, 4, 5, 6, 7, 8, 10), code)
            self.assertTrue(message and all(32 <= ord(c) <= 126 for c in message), code)
            self.assertNotIn("://", message)


class DeadlineTests(ScriptTestCase):
    def test_a_trickling_body_stops_at_the_command_deadline(self):
        response = FakeResponse(b'{"id":"1001","handle":"' + b"a" * 500 + b'"}', chunk=1)
        result = self.execute(["whoami"], response, clock=FakeClock(step=1.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertLessEqual(response.read1_calls, 80)
        self.assertTrue(response.closed)

    def test_no_request_starts_with_less_than_25_seconds_left(self):
        result = self.execute(["whoami"], respond(me_body()), clock=FakeClock(step=56.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[2].requests, [])
        self.assertEqual(result[1]["calls"], [])

    def test_the_socket_timeout_is_twenty_seconds(self):
        _, _, opener, _ = self.execute(["whoami"], respond(me_body()), clock=FakeClock(step=1.0))
        self.assertEqual(opener.requests[0]["timeout"], 20)


if __name__ == "__main__":
    unittest.main()
