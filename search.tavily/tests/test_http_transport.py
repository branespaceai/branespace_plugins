from __future__ import annotations

import ast
import os
import subprocess
import threading
import unittest
import urllib.request
from time import monotonic
from unittest.mock import patch

import branespace_tavily_http_transport as transport


class _StallingProcess:
    def __init__(self) -> None:
        self.args = ("fake-tavily-child",)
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
    args = ("fake-tavily-child",)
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
    args = ("fake-tavily-child",)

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


def request(url=transport._ALLOWED_URL):
    return urllib.request.Request(
        url,
        data=b'{"query":"bounded"}',
        headers={"Authorization": "Bearer tvly-test-key-do-not-log"},
        method="POST",
    )


class TavilyHttpTransportTests(unittest.TestCase):
    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        malformed = (
            b"",
            transport._FRAME_HEADER.pack(transport._SUCCESS, 2) + b"x",
            transport._FRAME_HEADER.pack(b"?", 0),
        )
        for output in malformed:
            process = _StaticOutputProcess(output)
            with (
                self.subTest(output=output),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.TavilyHttpTransportError) as raised,
            ):
                transport.run_tavily_http_transport_process(request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            self.assertEqual(process.communicate_calls, 1)

        selected_limit = 4
        for body_size, accepted in ((selected_limit, True), (selected_limit + 1, False)):
            body = b"x" * body_size
            process = _StaticOutputProcess(
                transport._FRAME_HEADER.pack(transport._SUCCESS, len(body)) + body
            )
            with (
                self.subTest(body_size=body_size),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                if accepted:
                    self.assertEqual(
                        transport.run_tavily_http_transport_process(
                            request(), timeout=1, max_response_bytes=selected_limit
                        ),
                        body,
                    )
                else:
                    with self.assertRaises(transport.TavilyHttpTransportError) as raised:
                        transport.run_tavily_http_transport_process(
                            request(), timeout=1, max_response_bytes=selected_limit
                        )
                    self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_stalled_spawn_times_out_and_reaps_late_child_without_request(self) -> None:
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
                self.assertRaises(transport.TavilyHttpTransportError) as raised,
            ):
                transport.run_tavily_http_transport_process(request(), timeout=0.05)
            elapsed = monotonic() - started

            self.assertEqual(raised.exception.failure_code, "timeout")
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
            self.assertRaises(transport.TavilyHttpTransportError) as raised,
        ):
            transport.run_tavily_http_transport_process(request(), timeout=0.01)

        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertTrue(process.killed)
        self.assertEqual(process.poll(), -9)

    def test_transport_rejects_every_non_tavily_endpoint_before_spawn(self) -> None:
        with (
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.TavilyHttpTransportError) as raised,
        ):
            transport.run_tavily_http_transport_process(
                request("https://example.test/not-tavily"), timeout=1
            )

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        spawn.assert_not_called()

    def test_transport_rejects_lookalike_endpoints_and_other_methods_before_spawn(self) -> None:
        lookalikes = (
            "http://api.tavily.com/search",
            "https://api.tavily.com/search/",
            "https://api.tavily.com/search?api_key=x",
            "https://api.tavily.com/extract",
            "https://api.tavily.com.example.test/search",
        )
        for url in lookalikes:
            with (
                self.subTest(url=url),
                patch.object(transport, "_spawn_transport_process") as spawn,
                self.assertRaises(transport.TavilyHttpTransportError) as raised,
            ):
                transport.run_tavily_http_transport_process(request(url), timeout=1)
            self.assertEqual(raised.exception.failure_code, "transport_failed")
            spawn.assert_not_called()

        get_request = urllib.request.Request(transport._ALLOWED_URL, method="GET")
        with (
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.TavilyHttpTransportError),
        ):
            transport.run_tavily_http_transport_process(get_request, timeout=1)
        spawn.assert_not_called()

    def test_child_maps_documented_tavily_statuses(self) -> None:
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
            )
        }
        exec(
            compile(ast.Module(body=[function], type_ignores=[]), "<child-status>", "exec"),
            namespace,
        )
        # The whole table the README documents. 408 and 504 must stay timeouts
        # ahead of the 5xx range: Core reports a timeout as an unknown outcome,
        # and Tavily may already have run and billed a search behind a 504.
        expected = {
            400: b"R",
            409: b"R",
            422: b"R",
            401: b"A",
            403: b"D",
            404: b"U",
            429: b"Q",
            432: b"Q",
            433: b"Q",
            434: b"Q",
            408: b"T",
            504: b"T",
            500: b"V",
            502: b"V",
            503: b"V",
            599: b"V",
            418: b"N",
            431: b"N",
            435: b"N",
            600: b"N",
            None: b"N",
            "429": b"N",
        }
        for status, code in expected.items():
            with self.subTest(status=status):
                self.assertEqual(namespace["http_failure_status"](status), code)

    def test_transport_errors_are_fixed_and_secret_free(self) -> None:
        secret = "tvly-test-key-do-not-log"
        failure = transport.TavilyHttpTransportError(f"failed with {secret}")

        self.assertEqual(failure.failure_code, "provider_failed")
        self.assertNotIn(secret, str(failure))
        self.assertNotIn(secret, repr(failure))


if __name__ == "__main__":
    unittest.main()
