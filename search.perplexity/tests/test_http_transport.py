from __future__ import annotations

import os
import subprocess
import threading
import unittest
import urllib.request
from time import monotonic
from unittest.mock import patch

import branespace_perplexity_http_transport as transport


class _StallingProcess:
    def __init__(self) -> None:
        self.args = ("fake-perplexity-child",)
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
    args = ("fake-perplexity-child",)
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
    args = ("fake-perplexity-child",)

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
        headers={"Authorization": "Bearer test-key-do-not-log"},
        method="POST",
    )


class PerplexityHttpTransportTests(unittest.TestCase):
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
                self.assertRaises(transport.PerplexityHttpTransportError) as raised,
            ):
                transport.run_perplexity_http_transport_process(request(), timeout=1)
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
                        transport.run_perplexity_http_transport_process(
                            request(), timeout=1, max_response_bytes=selected_limit
                        ),
                        body,
                    )
                else:
                    with self.assertRaises(transport.PerplexityHttpTransportError) as raised:
                        transport.run_perplexity_http_transport_process(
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
                self.assertRaises(transport.PerplexityHttpTransportError) as raised,
            ):
                transport.run_perplexity_http_transport_process(request(), timeout=0.05)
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
            self.assertRaises(transport.PerplexityHttpTransportError) as raised,
        ):
            transport.run_perplexity_http_transport_process(request(), timeout=0.01)

        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertTrue(process.killed)
        self.assertEqual(process.poll(), -9)

    def test_transport_rejects_every_non_perplexity_endpoint_before_spawn(self) -> None:
        self.assertEqual(transport._ALLOWED_URL, "https://api.perplexity.ai/search")
        get_request = request()
        get_request.method = "GET"
        cases = (
            request("https://example.test/not-perplexity"),
            request("http://api.perplexity.ai/search"),
            request("https://api.perplexity.ai/v1/agent"),
            request("https://api.perplexity.ai/search?debug=1"),
            request("https://api.perplexity.ai.example.test/search"),
            get_request,
        )
        for case in cases:
            with (
                self.subTest(url=case.full_url, method=case.get_method()),
                patch.object(transport, "_spawn_transport_process") as spawn,
                self.assertRaises(transport.PerplexityHttpTransportError) as raised,
            ):
                transport.run_perplexity_http_transport_process(case, timeout=1)

            self.assertEqual(raised.exception.failure_code, "transport_failed")
            spawn.assert_not_called()

    def test_transport_errors_are_fixed_and_secret_free(self) -> None:
        secret = "test-key-do-not-log"
        failure = transport.PerplexityHttpTransportError(f"failed with {secret}")

        self.assertEqual(failure.failure_code, "provider_failed")
        self.assertNotIn(secret, str(failure))
        self.assertNotIn(secret, repr(failure))


if __name__ == "__main__":
    unittest.main()
