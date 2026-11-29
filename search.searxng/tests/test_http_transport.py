from __future__ import annotations

import os
import subprocess
import threading
import unittest
import urllib.request
from time import monotonic
from unittest.mock import patch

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
                self.assertEqual(raised.exception.failure_code, "transport_failed")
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
            self.assertEqual(raised.exception.failure_code, "transport_failed")
            spawn.assert_not_called()

    def test_oversized_request_frame_is_rejected_before_spawn(self) -> None:
        with (
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(
                request(data=b"q=" + b"x" * (256 * 1024)), timeout=1
            )
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        spawn.assert_not_called()

    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        malformed = (
            b"",
            transport._FRAME_HEADER.pack(transport._SUCCESS, 2) + b"x",
            transport._FRAME_HEADER.pack(b"?", 0),
            transport._FRAME_HEADER.pack(transport._ACCESS_DENIED, 1) + b"x",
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
                transport._FRAME_HEADER.pack(transport._SUCCESS, len(body)) + body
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
                        body,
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
        )
        for status, expected in cases:
            process = _StaticOutputProcess(transport._FRAME_HEADER.pack(status, 0))
            with (
                self.subTest(status=status),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, expected)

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
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(request(), timeout=0.05)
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
            self.assertRaises(transport.SearxngHttpTransportError) as raised,
        ):
            transport.run_searxng_http_transport_process(request(), timeout=0.01)

        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertTrue(process.killed)
        self.assertEqual(process.poll(), -9)

    def test_transport_errors_are_fixed_and_content_free(self) -> None:
        marker = "private-query-marker"
        failure = transport.SearxngHttpTransportError(f"failed with {marker}")

        self.assertEqual(failure.failure_code, "provider_failed")
        self.assertNotIn(marker, str(failure))
        self.assertNotIn(marker, repr(failure))


if __name__ == "__main__":
    unittest.main()
