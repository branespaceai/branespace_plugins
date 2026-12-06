"""Pinned hosts, request headers, URL checks, the opener, TLS, bounded reads and send classes."""

from __future__ import annotations

import contextlib
import os
import socket
import ssl
import types
import unittest
from unittest import mock
from urllib.error import URLError
from urllib.request import HTTPSHandler, ProxyHandler

from tests.script_support import (
    EU_API,
    EU_STORAGE,
    JOB_PATH,
    US_API,
    US_STORAGE,
    FakeOpener,
    ScriptTestCase,
    allocate_step,
    fail,
    reply,
    storage_url,
    submit_step,
    token_step,
    upload_step,
)


class HostAndHeaderTests(ScriptTestCase):
    def submit(self, region, opener):
        return self.run_script(self.submit_argv(region=region), opener)

    def test_each_region_uses_only_its_own_hosts(self):
        for region, api, storage in (("us", US_API, US_STORAGE), ("eu", EU_API, EU_STORAGE)):
            location = "https://" + api + JOB_PATH["compresspdf"]
            opener = FakeOpener(
                token_step(api),
                allocate_step(api, storage),
                upload_step(storage),
                submit_step(host=api, location=location),
            )
            code, lines = self.submit(region, opener)
            self.assertEqual(code, 0, region)
            opener.assert_done(self)
            self.assertEqual(opener.requests[0]["url"], "https://" + api + "/token")
            for record in opener.requests:
                self.assertTrue(record["url"].startswith("https://"), record["url"])
            for path in ("jobs",):
                os.rename(
                    os.path.join(self.state_root(), path), os.path.join(self.base, region + path)
                )

    def test_credentials_go_only_to_the_api_host_and_storage_gets_exact_headers(self):
        opener = FakeOpener(token_step(), allocate_step(), upload_step(), submit_step())
        code, _ = self.submit("us", opener)
        self.assertEqual(code, 0)
        token, allocate, upload, submit = opener.requests
        self.assertEqual(
            token["headers"],
            {
                "Content-type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-agent": "branespace-skill-adobe-pdf/0.2.0",
            },
        )
        for record in (allocate, submit):
            self.assertEqual(
                record["headers"]["Authorization"], "Bearer fake-token-placeholder-0001"
            )
            self.assertEqual(record["headers"]["X-api-key"], "test-client-0001")
            self.assertEqual(record["headers"]["Content-type"], "application/json")
        self.assertIn("X-request-id", submit["headers"])
        # Only the Request object's own headers are visible here; urllib adds Host,
        # Accept-Encoding, Connection and Content-Length inside its handlers.
        self.assertEqual(
            upload["headers"],
            {"Content-type": "application/pdf", "User-agent": "branespace-skill-adobe-pdf/0.2.0"},
        )
        with open(self.submit_argv()[3][len("--input=") :], "rb") as stream:
            self.assertEqual(upload["body"], stream.read())
        for record in opener.requests:
            self.assertEqual(record["headers"]["User-agent"], "branespace-skill-adobe-pdf/0.2.0")
            self.assertFalse([k for k in record["headers"] if k.lower().startswith("x-amz")])

    def test_storage_download_sends_only_accept_and_user_agent(self):
        run = self.mod._Run(
            self.home,
            FakeOpener(("GET", US_STORAGE, "/file-0001", reply(200, b"x"))),
            self.clock.now,
            self.clock.monotonic,
            self.clock.sleep,
            None,
            1090.0,
        )
        result = run.http("GET", storage_url(), {"Accept": "*/*"}, None, 10)
        self.assertEqual((result.sent, result.status, result.body), ("yes", 200, b"x"))
        headers = run.opener.requests[0]["headers"]
        self.assertEqual(
            headers, {"Accept": "*/*", "User-agent": "branespace-skill-adobe-pdf/0.2.0"}
        )

    def test_header_injection_is_refused_before_sending(self):
        opener = FakeOpener()
        run = self.mod._Run(
            self.home, opener, self.clock.now, self.clock.monotonic, self.clock.sleep, None, 1090.0
        )
        for value in ("a\r\nX-Evil: 1", "a\nb", "caf\u00e9", ""):
            with self.assertRaises(ValueError):
                run.http("GET", storage_url(), {"Accept": value})
        self.assertEqual(opener.requests, [])


class UrlTests(unittest.TestCase):
    def setUp(self):
        from tests.script_support import load_script

        self.mod = load_script()

    def test_location_must_be_a_status_path_on_the_region_api_hosts(self):
        good = "https://pdf-services-ue1.adobe.io/operation/compresspdf/abc-1_2/status"
        self.assertEqual(
            self.mod._location(good, "us", "compresspdf"), "/operation/compresspdf/abc-1_2/status"
        )
        self.assertTrue(self.mod._location(good.replace("-ue1", ""), "us", "compresspdf"))
        self.assertIsNone(self.mod._location(good.replace("-ue1", ""), "eu", "compresspdf"))
        for bad in (
            good.replace("https", "http"),
            good.replace("adobe.io", "adobe.io.evil.com"),
            good.replace("adobe.io/", "adobe.io:8443/"),
            good + "?x=1",
            good + "#x",
            good.replace("https://", "https://user:pw@"),
            good.replace("compresspdf", "extractpdf"),
            good.replace("/status", "/status/x"),
            good.replace("abc-1_2", "abc/../x"),
            "",
            None,
        ):
            self.assertIsNone(self.mod._location(bad, "us", "compresspdf"), bad)

    def test_storage_url_must_be_on_the_exact_storage_host(self):
        good = storage_url()
        self.assertEqual(self.mod._storage_url(good, "us"), good)
        self.assertIsNone(self.mod._storage_url(good, "eu"))
        self.assertEqual(
            self.mod._storage_url(storage_url(EU_STORAGE), "eu"), storage_url(EU_STORAGE)
        )
        other = good.replace("prod-us-east-1.s3-accelerate", "prod-us-east-2.s3")
        for bad in (
            other,
            good.replace(US_STORAGE, "evil.s3.amazonaws.com"),
            good.replace("https", "http"),
            good.replace("/file-0001", "/../file-0001"),
            good.replace("/file-0001", "/a/%2e%2e/file"),
            good.split("?")[0],
            good.split("?")[0] + "?",
            good.replace(".com/", ".com:444/"),
            good.replace("https://", "https://u@"),
            good + "#f",
            good.replace("/file-0001", "/"),
            good + "x" * 16001,
            good + " ",
            None,
        ):
            self.assertIsNone(self.mod._storage_url(bad, "us"), bad)

    def test_api_paths_are_a_closed_list(self):
        asset = "/assets/urn%3Aaaid%3AAS%3AUE1%3A11111111-2222-4333-8444-555555555555"
        allowed = (
            ("POST", "/assets"),
            ("POST", "/operation/extractpdf"),
            ("GET", JOB_PATH["pdfproperties"]),
            ("GET", asset),
            ("DELETE", asset),
        )
        for method, path in allowed:
            self.mod._check_path(method, path)
        for method, path in (
            ("POST", "/operation/ocr"),
            ("GET", "/assets"),
            ("DELETE", "/assets/urn:aaid:AS:UE1:11111111-2222-4333-8444-555555555555"),
            ("PUT", "/assets"),
            ("PUT", asset),
            ("POST", asset),
            ("PATCH", asset),
            ("GET", "/token"),
            ("POST", "/operation/compresspdf/x/status"),
            ("DELETE", JOB_PATH["compresspdf"]),
        ):
            with self.assertRaises(ValueError):
                self.mod._check_path(method, path)

    def test_retry_after_parsing(self):
        cases = (({"retry-after": "7"}, 7), ({"retry-after": "2.1"}, 3), ({"retry-after": "0"}, 1))
        cases += (({"retry-after": "-4"}, 5), ({"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}, 5))
        cases += (({}, 5), ({"retry-after": "nan"}, 5), ({"retry-after": "99999"}, 3600))
        for headers, expected in cases:
            self.assertEqual(self.mod._retry_after(headers, 5), expected, headers)

    def test_strict_json_refuses_ambiguous_input(self):
        for raw in (
            b'{"a": 1, "a": 2}',
            b"NaN",
            b'{"a": Infinity}',
            b'{"a": 1e999}',
            b"1" * 50,
            b"{",
            b"\xff",
        ):
            self.assertIsNone(self.mod._strict_json(raw, 1000), raw)
        self.assertIsNone(self.mod._strict_json(b"[1]", 2))
        self.assertEqual(
            self.mod._strict_json(b'\xef\xbb\xbf{"a": [1, 2.5]}', 100), {"a": [1, 2.5]}
        )


class OpenerTests(unittest.TestCase):
    def setUp(self):
        from tests.script_support import load_script

        self.mod = load_script()

    def test_opener_ignores_proxies_and_refuses_redirects(self):
        with mock.patch.dict(
            os.environ, {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}
        ):
            opener = self.mod.build_real_opener()
        # ProxyHandler({}) registers nothing, and it keeps build_opener from adding the
        # default ProxyHandler that would read the proxy variables set above.
        proxies = [h.proxies for h in opener.handlers if isinstance(h, ProxyHandler)]
        self.assertEqual(proxies, [])
        redirects = [h for h in opener.handlers if isinstance(h, self.mod._NoRedirect)]
        self.assertEqual(len(redirects), 1)
        self.assertIsNone(redirects[0].redirect_request(None, None, 302, "Found", {}, "https://x"))

    def test_tls_context_verifies_and_requires_tls_12(self):
        real = ssl.create_default_context

        def weakened():
            context = real()
            context.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
            return context

        with mock.patch.object(self.mod.ssl, "create_default_context", weakened):
            opener = self.mod.build_real_opener()
        (handler,) = [h for h in opener.handlers if isinstance(h, HTTPSHandler)]
        context = handler._context
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)


class SendClassTests(ScriptTestCase):
    def send(self, action, limit=100):
        opener = FakeOpener(("GET", US_STORAGE, "/file-0001", action))
        run = self.mod._Run(
            self.home, opener, self.clock.now, self.clock.monotonic, self.clock.sleep, None, 1090.0
        )
        return run.http("GET", storage_url(), {"Accept": "*/*"}, None, limit), opener

    def test_provably_unsent_failures(self):
        for reason, error in (
            (socket.gaierror(8, "nodename nor servname provided"), "not_sent"),
            (ConnectionRefusedError(61, "refused"), "not_sent"),
            (
                ssl.SSLCertVerificationError(1, "certificate verify failed"),
                "tls_verification_failed",
            ),
        ):
            result, _ = self.send(fail(URLError(reason)))
            self.assertEqual((result.sent, result.error), ("no", error), reason)

    def test_possibly_sent_failures(self):
        for exception in (
            URLError(socket.timeout("timed out")),
            URLError(ConnectionResetError(54, "reset")),
            URLError(ssl.SSLError(1, "handshake failure")),
            URLError("unknown"),
            socket.timeout("timed out"),
            ConnectionResetError(54, "reset"),
            ssl.SSLError(1, "bad record"),
            OSError("broken pipe"),
        ):
            result, _ = self.send(fail(exception))
            self.assertEqual(result.sent, "maybe", exception)

    def test_reading_the_reply_is_bounded(self):
        result, opener = self.send(reply(200, b"x" * 100), limit=100)
        self.assertEqual((result.sent, len(result.body)), ("yes", 100))
        self.assertEqual(opener.responses[0].read_sizes, [101])
        result, _ = self.send(reply(200, b"x" * 101), limit=100)
        self.assertEqual((result.sent, result.error), ("maybe", "response_too_large"))

    def test_http_errors_are_complete_replies_and_redirects_are_not_followed(self):
        for status in (302, 403, 404, 500):
            result, _ = self.send(reply(status, b"{}", {"Location": "https://evil.example/"}))
            self.assertEqual((result.sent, result.status), ("yes", status))

    def test_stop_signal_in_flight_raises_and_outside_only_sets_the_flag(self):
        self.mod._on_signal(15, None)
        self.assertTrue(self.mod._FLAGS["stop"])
        self.mod._FLAGS["stop"] = False

        def signal_in_flight(request):
            self.assertTrue(self.mod._FLAGS["in_request"])
            self.mod._on_signal(15, None)

        opener = FakeOpener(("GET", US_STORAGE, "/file-0001", reply(200, b"ok"), signal_in_flight))
        run = self.mod._Run(
            self.home, opener, self.clock.now, self.clock.monotonic, self.clock.sleep, None, 1090.0
        )
        result = run.http("GET", storage_url(), {"Accept": "*/*"})
        self.assertEqual((result.sent, result.error), ("maybe", "stopped"))
        self.assertFalse(self.mod._FLAGS["in_request"])

    def test_a_short_time_budget_never_sends(self):
        opener = FakeOpener()
        run = self.mod._Run(
            self.home, opener, self.clock.now, self.clock.monotonic, self.clock.sleep, None, 1005.5
        )
        result = run.http("GET", storage_url(), {"Accept": "*/*"})
        self.assertEqual((result.sent, result.error), ("no", "time_budget"))
        self.assertEqual(opener.requests, [])


class FlushTests(ScriptTestCase):
    def test_full_fsync_where_it_exists_and_fsync_elsewhere(self):
        calls = []
        fake = types.SimpleNamespace(
            F_FULLFSYNC=51, fcntl=lambda fd, op: calls.append(("fcntl", op))
        )
        plain = types.SimpleNamespace(fcntl=lambda fd, op: calls.append(("fcntl", op)))
        path = os.path.join(self.base, "flush-me")
        for module, expected in ((fake, ("fcntl", 51)), (plain, ("fsync", "fd"))):
            calls.clear()
            with contextlib.ExitStack() as stack:
                stream = stack.enter_context(open(path, "wb"))
                stack.enter_context(mock.patch.object(self.mod, "fcntl", module))
                fsync = mock.patch.object(
                    self.mod.os, "fsync", lambda fd: calls.append(("fsync", "fd"))
                )
                stack.enter_context(fsync)
                self.mod._flush(stream.fileno())
                self.mod._flush(self.base)
            self.assertEqual(calls, [expected, expected])

    def test_receipt_writes_flush_the_file_and_the_folder(self):
        flushed = []
        real = self.mod._flush
        with mock.patch.object(
            self.mod, "_flush", lambda target: flushed.append(target) or real(target)
        ):
            code, _ = self.run_script(self.submit_argv(), FakeOpener(token_step(status=401)))
        self.assertEqual(code, 4)
        folders = [t for t in flushed if isinstance(t, str)]
        files = [t for t in flushed if isinstance(t, int)]
        self.assertGreaterEqual(len(files), 2)
        self.assertEqual(set(folders), {os.path.join(self.state_root(), "jobs")})


if __name__ == "__main__":
    unittest.main()
