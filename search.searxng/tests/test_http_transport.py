from __future__ import annotations

import ast
import http.client
import io
import os
import ssl
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, patch

import branespace_searxng_http_transport as transport
from tests.test_base_url import child_require_url

LOCAL_URL = "http://127.0.0.1:8888/search"


class _StallingProcess:
    def __init__(self) -> None:
        self.args = ("fake-searxng-child",)
        self.returncode = None
        self.killed = False

    def communicate(self, input=None, timeout=None):
        if input is not None and not self.killed:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return b"", b""

    def poll(self):
        return self.returncode

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        del timeout
        return self.returncode


class _StaticOutputProcess:
    args = ("fake-searxng-child",)
    returncode = 0

    def __init__(self, output: bytes) -> None:
        self.output = output
        self.communicate_calls = 0

    def communicate(self, input=None, timeout=None):
        del input, timeout
        self.communicate_calls += 1
        return self.output, b""

    def poll(self):
        return self.returncode


class _LateSpawnProcess:
    args = ("fake-searxng-child",)

    def __init__(self) -> None:
        self.returncode = None
        self.kill_calls = 0
        self.communicate_inputs = []
        self.reaped = threading.Event()

    def poll(self):
        return self.returncode

    def kill(self) -> None:
        self.kill_calls += 1
        self.returncode = -9

    def communicate(self, input=None, timeout=None):
        del timeout
        self.communicate_inputs.append(input)
        self.reaped.set()
        return b"", b""

    def wait(self, timeout=None):
        del timeout
        self.reaped.set()
        return self.returncode


class _ExitFailureProcess:
    args = ("fake-searxng-child",)
    returncode = 1

    def communicate(self, input=None, timeout=None):
        del input, timeout
        return b"", b""

    def poll(self):
        return self.returncode


class _ReplaySocket:
    """A connected socket stand-in: http.client reads these bytes, then the end."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def makefile(self, mode, *args, **kwargs):
        del mode, args, kwargs
        return io.BytesIO(self._data)


class _ReplayOpener:
    """Answers with a real HTTPResponse that http.client parses from fixed bytes."""

    def __init__(self, child: dict[str, object], answer: bytes) -> None:
        self._child = child
        self._answer = answer

    def open(self, request, timeout=None):
        del request, timeout
        # A real connect() sets the flag before any request byte is written.
        self._child["ConnectionState"].established = True
        response = http.client.HTTPResponse(_ReplaySocket(self._answer), method="POST")
        response.begin()
        return response


def child_definitions() -> dict[str, object]:
    """The child program's definitions, without running its main()."""

    tree = ast.parse(transport._HTTP_TRANSPORT_CHILD_PROGRAM)
    body = [node for node in tree.body if not isinstance(node, ast.Raise)]
    namespace: dict[str, object] = {"__name__": "searxng_http_transport_child"}
    exec(compile(ast.Module(body=body, type_ignores=[]), "<child>", "exec"), namespace)
    return namespace


def request(url=LOCAL_URL, *, method="POST", data=b"q=bounded&format=json"):
    return urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method=method,
    )


TRANSPORT_URLS = (
    (LOCAL_URL, True),
    ("http://[::1]:8888/search", True),
    ("http://127.0.0.1/searxng/search", True),
    ("https://search.example.org/search", True),
    ("https://search.example.org:8443/searxng/search", True),
    ("https://203.0.113.7/search", True),
    ("https://[2001:db8::1]/search", True),
    ("http://localhost:8888/search", False),
    ("http://192.168.1.10:8888/search", False),
    ("http://search.example.org/search", False),
    ("ftp://127.0.0.1/search", False),
    ("https://search.example.org/", False),
    ("https://search.example.org/other", False),
    ("https://search.example.org/xsearch", False),
    ("https://search.example.org/search/", False),
    ("https://search.example.org//search", False),
    ("https://search.example.org/../search", False),
    ("https://search.example.org/search?q=x", False),
    ("https://search.example.org/search#x", False),
    ("https://user@search.example.org/search", False),
    ("https://search.example.org/%73earch", False),
    ("https://[v1.fe]/search", False),
    ("https://exa_mple.org/search", False),
    ("https://example..org/search", False),
    ("https://example.org:0/search", False),
    ("https://example.org:65536/search", False),
    ("https://example.org/se arch", False),
    ("https://b" + chr(0xFC) + "cher.test/search", False),
    ("https://search.example.org/" + "a" * 4096 + "/search", False),
)


class SearxngHttpTransportTests(unittest.TestCase):
    def test_parent_and_child_admit_exactly_the_same_destinations(self) -> None:
        child_check = child_require_url()
        for url, admitted in TRANSPORT_URLS:
            with self.subTest(url=url):
                if admitted:
                    transport._require_searxng_url(url)
                    child_check(url)
                    continue
                with self.assertRaises(transport.SearxngHttpTransportError) as raised:
                    transport._require_searxng_url(url)
                self.assertEqual(raised.exception.failure_code, "provider_failed")
                with self.assertRaises(ValueError):
                    child_check(url)

    def test_unadmitted_destination_or_method_is_rejected_before_spawn(self) -> None:
        cases = (
            request("http://192.168.1.10:8888/search"),
            request("https://search.example.org/not-searxng"),
            request(method="GET", data=None),
            request(method="PUT"),
            request(data=None),
        )
        for case in cases:
            with (
                self.subTest(url=case.full_url, method=case.get_method()),
                patch.object(transport, "_spawn_transport_process") as spawn,
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(case, timeout=1)
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            spawn.assert_not_called()

    def test_oversized_request_frame_is_rejected_before_spawn(self) -> None:
        with (
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(
                request(data=b"q=" + b"x" * (256 * 1024)), timeout=1
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")
        spawn.assert_not_called()

    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        malformed = (
            b"",
            transport._FRAME_HEADER.pack(transport._SUCCESS, transport._END_PROVEN, 2) + b"x",
            transport._FRAME_HEADER.pack(b"?", transport._NO_BODY, 0),
            transport._FRAME_HEADER.pack(transport._ACCESS_DENIED, transport._NO_BODY, 1) + b"x",
        )
        for output in malformed:
            process = _StaticOutputProcess(output)
            with (
                self.subTest(output=output),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            self.assertEqual(process.communicate_calls, 1)

        selected_limit = 4
        for body_size, accepted in ((selected_limit, True), (selected_limit + 1, False)):
            body = b"x" * body_size
            process = _StaticOutputProcess(
                transport._FRAME_HEADER.pack(transport._SUCCESS, transport._END_PROVEN, len(body))
                + body
            )
            with (
                self.subTest(body_size=body_size),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                if accepted:
                    self.assertEqual(
                        transport.run_searxng_http_transport_process(
                            request(), timeout=1, max_response_bytes=selected_limit
                        ),
                        transport.SearxngHttpResponse(body=body, end_proven=True),
                    )
                else:
                    with self.assertRaises(transport.SearxngHttpTransportError) as raised:
                        transport.run_searxng_http_transport_process(
                            request(), timeout=1, max_response_bytes=selected_limit
                        )
                    self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_child_failure_frames_map_to_fixed_codes(self) -> None:
        cases = (
            (transport._ACCESS_DENIED, "access_denied"),
            (transport._RATE_OR_QUOTA_LIMITED, "rate_or_quota_limited"),
            (transport._REQUEST_REJECTED, "request_rejected"),
            (transport._RESOURCE_UNAVAILABLE, "resource_unavailable"),
            (transport._TIMEOUT, "timeout"),
            (transport._NETWORK_FAILURE, "transport_failed"),
            (transport._BODY_OVERSIZED, "provider_failed"),
            (transport._PROVIDER_FAILED, "provider_failed"),
        )
        for status, expected in cases:
            process = _StaticOutputProcess(
                transport._FRAME_HEADER.pack(status, transport._NO_BODY, 0)
            )
            with (
                self.subTest(status=status),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, expected)

    def test_frame_end_flag_is_checked_as_strictly_as_status_and_length(self) -> None:
        body = b'{"results":[]}'
        header = transport._FRAME_HEADER
        for end, end_proven in ((transport._END_PROVEN, True), (transport._END_AT_CLOSE, False)):
            process = _StaticOutputProcess(header.pack(transport._SUCCESS, end, len(body)) + body)
            with (
                self.subTest(end=end),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                self.assertEqual(
                    transport.run_searxng_http_transport_process(request(), timeout=1),
                    transport.SearxngHttpResponse(body=body, end_proven=end_proven),
                )
        refused = (
            # A success frame must say how its body ended.
            header.pack(transport._SUCCESS, transport._NO_BODY, len(body)) + body,
            header.pack(transport._SUCCESS, b"?", len(body)) + body,
            header.pack(transport._SUCCESS, b"p", 0),
            # A failure frame carries no body, so it has no end to report.
            header.pack(transport._NETWORK_FAILURE, transport._END_AT_CLOSE, 0),
            header.pack(transport._TIMEOUT, transport._END_PROVEN, 0),
            header.pack(transport._RATE_OR_QUOTA_LIMITED, b"?", 0),
        )
        for output in refused:
            process = _StaticOutputProcess(output)
            with (
                self.subTest(output=output),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=1)
            # A malformed flag is refused like a malformed status or length.
            self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_stalled_spawn_fails_definitely_and_reaps_late_child_without_request(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        captured_read_fds = []
        process = _LateSpawnProcess()

        def stalled_spawn(custody_read_fd):
            captured_read_fds.append(custody_read_fd)
            entered.set()
            release.wait(timeout=2)
            return process

        try:
            started = monotonic()
            with (
                patch.object(transport, "_spawn_transport_process", side_effect=stalled_spawn),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=0.05)
            elapsed = monotonic() - started

            # The late child never receives the frame, so nothing can have been sent.
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            self.assertTrue(entered.is_set())
            self.assertLess(elapsed, 0.5)
            self.assertEqual(process.communicate_inputs, [])
            release.set()
            self.assertTrue(process.reaped.wait(1.0))
            self.assertEqual(process.kill_calls, 1)
            self.assertEqual(process.communicate_inputs, [None])
            self.assertEqual(len(captured_read_fds), 1)
            with self.assertRaises(OSError):
                os.fstat(captured_read_fds[0])
        finally:
            release.set()

    def test_parent_deadline_kills_and_reaps_stalled_child(self) -> None:
        process = _StallingProcess()
        with (
            patch.object(transport, "_spawn_transport_process", return_value=process),
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=0.01)

        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertTrue(process.killed)
        self.assertEqual(process.poll(), -9)

    def test_failures_before_any_child_holds_the_frame_are_definite(self) -> None:
        for timeout in (0, -1, float("nan"), float("inf"), "1", True, None):
            with (
                self.subTest(timeout=timeout),
                patch.object(transport, "_spawn_transport_process") as spawn,
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=timeout)
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            spawn.assert_not_called()

        with (
            patch.object(transport.os, "pipe", side_effect=OSError("private pipe failure")),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "provider_failed")
        spawn.assert_not_called()

        with (
            patch.object(
                transport,
                "_spawn_transport_process",
                side_effect=OSError("private spawn failure"),
            ) as spawn,
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertEqual(spawn.call_count, 1)

    def test_deadline_passing_before_the_frame_is_written_is_definite(self) -> None:
        process = _LateSpawnProcess()
        clock = {"now": 100.0}
        real_acquire_until = transport._TransportProcessAcquisition.acquire_until

        def acquire_then_expire(acquisition, *, deadline):
            acquired = real_acquire_until(acquisition, deadline=deadline)
            clock["now"] = deadline
            return acquired

        with (
            patch.object(transport, "monotonic", side_effect=lambda: clock["now"]),
            patch.object(
                transport._TransportProcessAcquisition, "acquire_until", acquire_then_expire
            ),
            patch.object(transport, "_spawn_transport_process", return_value=process),
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)

        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_inputs, [None])

    def test_failures_after_the_frame_is_written_are_uncertain(self) -> None:
        with (
            patch.object(transport, "_spawn_transport_process", return_value=_ExitFailureProcess()),
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "transport_failed")

        process = _LateSpawnProcess()
        frames = []

        def broken_communicate(input=None, timeout=None):
            del timeout
            frames.append(input)
            if input is not None:
                raise OSError("private communicate failure")
            return b"", b""

        process.communicate = broken_communicate
        with (
            patch.object(transport, "_spawn_transport_process", return_value=process),
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(process.kill_calls, 1)
        self.assertIsInstance(frames[0], bytes)
        self.assertEqual(frames[1:], [None])

    def test_deadline_passing_after_the_child_answered_is_a_timeout(self) -> None:
        process = _LateSpawnProcess()
        clock = {"now": 100.0}
        frames = []

        def late_answer(input=None, timeout=None):
            del timeout
            frames.append(input)
            if input is None:
                return b"", b""
            # The child had the frame and answered, but only after the deadline.
            clock["now"] += 5.0
            process.returncode = 0
            return transport._FRAME_HEADER.pack(
                transport._SUCCESS, transport._END_PROVEN, 2
            ) + b"{}", b""

        process.communicate = late_answer
        with (
            patch.object(transport, "monotonic", side_effect=lambda: clock["now"]),
            patch.object(transport, "_spawn_transport_process", return_value=process),
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=1)

        # The search may have run, so the outcome is unknown, never definite.
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertIsInstance(frames[0], bytes)

    def test_child_maps_documented_searxng_statuses(self) -> None:
        tree = ast.parse(transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "http_failure_status"
        )
        namespace = {
            name: value.encode("ascii")
            for name, value in (
                ("REQUEST_REJECTED", "R"),
                ("AUTHENTICATION_FAILED", "A"),
                ("ACCESS_DENIED", "D"),
                ("RESOURCE_UNAVAILABLE", "U"),
                ("RATE_OR_QUOTA_LIMITED", "Q"),
                ("TIMEOUT", "T"),
                ("PROVIDER_UNAVAILABLE", "V"),
                ("NETWORK_FAILURE", "N"),
                ("PROVIDER_FAILED", "F"),
            )
        }
        exec(
            compile(ast.Module(body=[function], type_ignores=[]), "<child-status>", "exec"),
            namespace,
        )
        # The whole table the README documents. 408 and 504 must stay timeouts
        # ahead of the 5xx range: Core reports a timeout as an unknown outcome,
        # and the instance may already have run the search behind a 504.
        expected = {
            400: b"R",
            409: b"R",
            422: b"R",
            401: b"A",
            403: b"D",
            404: b"U",
            429: b"Q",
            408: b"T",
            504: b"T",
            500: b"V",
            502: b"V",
            503: b"V",
            599: b"V",
            # An interim answer ends the read before the final one: unknown outcome.
            100: b"N",
            102: b"N",
            103: b"N",
            199: b"N",
            # A response arrived but its status is not mapped: never an unknown outcome.
            301: b"F",
            308: b"F",
            402: b"F",
            405: b"F",
            418: b"F",
            431: b"F",
            432: b"F",
            600: b"F",
            None: b"F",
            "429": b"F",
        }
        for status, code in expected.items():
            with self.subTest(status=status):
                self.assertEqual(namespace["http_failure_status"](status), code)

    def test_child_classifies_failures_by_whether_a_connection_existed(self) -> None:
        child = child_definitions()
        state = child["ConnectionState"]
        classify = child["failure_without_answer"]
        self.assertIs(state.established, False)
        before_connection = (
            (urllib.error.URLError(ConnectionRefusedError()), b"V"),
            (urllib.error.URLError(TimeoutError()), b"V"),
            (urllib.error.URLError(ssl.SSLCertVerificationError()), b"V"),
            (ValueError("invalid header"), b"F"),
            (http.client.InvalidURL(), b"F"),
        )
        after_connection = (
            (TimeoutError(), b"T"),
            (urllib.error.URLError(TimeoutError()), b"T"),
            (ConnectionResetError(), b"N"),
            (urllib.error.URLError(BrokenPipeError()), b"N"),
            (http.client.RemoteDisconnected(), b"N"),
            (http.client.IncompleteRead(b""), b"N"),
            (ValueError("late failure"), b"N"),
        )
        for established, cases in ((False, before_connection), (True, after_connection)):
            state.established = established
            for error, code in cases:
                with self.subTest(established=established, error=type(error).__name__):
                    self.assertEqual(classify(error), code)

    def test_child_flags_a_connection_only_after_connect_returns(self) -> None:
        child = child_definitions()
        state = child["ConnectionState"]
        for tracked, stock in (
            (child["TrackedHTTPSConnection"], http.client.HTTPSConnection),
            (child["TrackedHTTPConnection"], http.client.HTTPConnection),
        ):
            with self.subTest(connection=tracked.__name__):
                state.established = False
                with (
                    patch.object(stock, "connect", side_effect=ConnectionRefusedError),
                    self.assertRaises(ConnectionRefusedError),
                ):
                    tracked("example.test").connect()
                self.assertIs(state.established, False)
                with patch.object(stock, "connect", return_value=None) as connect:
                    tracked("example.test").connect()
                connect.assert_called_once_with()
                self.assertIs(state.established, True)

    def test_child_keeps_default_tls_verification_and_no_proxy_or_redirect(self) -> None:
        child = child_definitions()
        opener = child["build_opener"]()

        def handlers(kind):
            return [handler for handler in opener.handlers if isinstance(handler, kind)]

        https_handlers = handlers(urllib.request.HTTPSHandler)
        self.assertEqual([type(h) for h in https_handlers], [child["TrackedHTTPSHandler"]])
        self.assertEqual(
            [type(h) for h in handlers(urllib.request.HTTPHandler)],
            [child["TrackedHTTPHandler"]],
        )
        # ProxyHandler({}) installs nothing and displaces the default handler that
        # would read proxy settings from the environment.
        self.assertEqual(handlers(urllib.request.ProxyHandler), [])
        self.assertEqual(
            [type(h) for h in handlers(urllib.request.HTTPRedirectHandler)],
            [child["RejectRedirects"]],
        )
        context = https_handlers[0]._context
        stock = urllib.request.HTTPSHandler()._context
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertIs(context.check_hostname, True)
        for setting in ("verify_mode", "check_hostname", "minimum_version", "options"):
            with self.subTest(setting=setting):
                self.assertEqual(getattr(context, setting), getattr(stock, setting))

        handler = https_handlers[0]
        with patch.object(handler, "do_open", Mock(return_value="response")) as do_open:
            self.assertEqual(handler.https_open("request"), "response")
        do_open.assert_called_once_with(
            child["TrackedHTTPSConnection"], "request", context=handler._context
        )

    def test_child_reports_a_cut_body_and_whether_framing_proved_its_end(self) -> None:
        # Real http.client parsing through perform(). At the end of the stream
        # read1 returns b"" without raising, so only the declared length shows a
        # cut body; a cut chunked body raises IncompleteRead. Without either
        # framing only the close ends the body, and a cut one looks the same.
        head = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        chunked = head + b"Transfer-Encoding: chunked\r\n\r\n"
        cut, proven, at_close = (b"N", b"-"), (b"S", b"P"), (b"S", b"C")
        part = b'{"results":'
        cases = {
            "length, cut": (head + b"Content-Length: 100\r\n\r\n" + part, cut, b""),
            "chunked, cut in a chunk": (chunked + b"40\r\n" + part, cut, b""),
            "chunked, cut before the last chunk": (chunked + b"2\r\n{}\r\n", cut, b""),
            "length, whole": (head + b"Content-Length: 2\r\n\r\n{}", proven, b"{}"),
            "length zero": (head + b"Content-Length: 0\r\n\r\n", proven, b""),
            "no content": (b"HTTP/1.1 204 No Content\r\n\r\n", proven, b""),
            "chunked, whole": (chunked + b"2\r\n{}\r\n0\r\n\r\n", proven, b"{}"),
            "ended by close": (head + b"Connection: close\r\n\r\n{}", at_close, b"{}"),
            "ended by close, cut": (head + b"Connection: close\r\n\r\n" + part, at_close, part),
            "invalid length, cut": (head + b"Content-Length: many\r\n\r\n" + part, at_close, part),
            "negative length, cut": (head + b"Content-Length: -1\r\n\r\n" + part, at_close, part),
            "headers cut before the length": (head, at_close, b""),
            "dropped after the status line": (b"HTTP/1.1 200 OK\r\n", at_close, b""),
        }
        payload = {
            "url": "https://example.test/search",
            "headers": {},
            "body_base64": "e30=",
            "timeout_seconds": 1,
            "max_response_bytes": 1024,
        }
        for name, (answer, (status, end), body) in cases.items():
            child = child_definitions()
            opener = _ReplayOpener(child, answer)
            child["build_opener"] = lambda opener=opener: opener
            with self.subTest(case=name):
                self.assertEqual(child["perform"](payload), (status, end, body))

    def test_child_main_reports_an_escape_after_connecting_as_uncertain(self) -> None:
        tree = ast.parse(transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        main = next(
            node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main"
        )

        class Interrupted(BaseException):
            """Escapes perform(), as an interrupt during the request would."""

        for established, expected in ((True, b"N"), (False, b"F")):
            state = SimpleNamespace(established=False)

            def perform(payload, state=state, established=established):
                del payload
                state.established = established
                raise Interrupted

            namespace = {
                "sys": SimpleNamespace(argv=["child", "7"]),
                "custody_descriptor": Mock(return_value=7),
                "custody_monitor": Mock(),
                "threading": SimpleNamespace(Thread=Mock()),
                "read_input": Mock(return_value={}),
                "perform": perform,
                "write_frame": Mock(),
                "ConnectionState": state,
                "NETWORK_FAILURE": b"N",
                "PROVIDER_FAILED": b"F",
                "NO_BODY": b"-",
            }
            exec(
                compile(ast.Module(body=[main], type_ignores=[]), "<child-main>", "exec"),
                namespace,
            )
            with self.subTest(established=established):
                # Once connected, the request may have left: never a definite failure.
                self.assertEqual(namespace["main"](), 0)
                namespace["write_frame"].assert_called_once_with(expected, b"-", b"")

    def test_transport_errors_are_fixed_and_content_free(self) -> None:
        marker = "private-query-marker"
        failure = transport.SearxngHttpTransportError(f"failed with {marker}")

        self.assertEqual(failure.failure_code, "provider_failed")
        self.assertNotIn(marker, str(failure))
        self.assertNotIn(marker, repr(failure))


if __name__ == "__main__":
    unittest.main()
