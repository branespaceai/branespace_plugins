from __future__ import annotations

import io
import os
import subprocess
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import branespace_openai_http_transport as transport

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
PRIVATE_MARKER = "transport-private-marker"


def openai_request(url: str = OPENAI_RESPONSES_URL) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        data=b'{"input":"deadline probe","model":"test"}',
        headers={
            "Authorization": "Bearer not-a-real-credential",
            "Content-Type": "application/json",
        },
        method="POST",
    )


def open_file_descriptor_count() -> int | None:
    for directory in (Path("/dev/fd"), Path("/proc/self/fd")):
        try:
            return len(tuple(directory.iterdir()))
        except OSError:
            continue
    return None


class StaticOutputProcess:
    args = ("transport-child",)
    returncode = 0

    def __init__(self, output: bytes) -> None:
        self.output = output
        self.communicate_calls = 0

    def communicate(self, *, input=None, timeout=None):
        del input, timeout
        self.communicate_calls += 1
        return self.output, b""

    def poll(self) -> int:
        return 0


class StreamingOutputProcess:
    args = ("transport-child",)
    returncode = 0

    def __init__(self, output: bytes) -> None:
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO(output)
        self.kill_calls = 0
        self.wait_calls = 0

    def communicate(self, *, input=None, timeout=None):
        del input, timeout
        return b"", b""

    def poll(self) -> int:
        return 0

    def kill(self) -> None:
        self.kill_calls += 1

    def wait(self, *, timeout=None) -> int:
        del timeout
        self.wait_calls += 1
        return 0


class CallbackFailureProcess:
    args = ("transport-child",)

    def __init__(self, output: bytes) -> None:
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO(output)
        self.returncode: int | None = None
        self.kill_calls = 0
        self.communicate_calls = 0
        self.wait_calls = 0

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.kill_calls += 1
        self.returncode = -9

    def communicate(self, *, input=None, timeout=None):
        del input, timeout
        self.communicate_calls += 1
        return b"", b""

    def wait(self, *, timeout=None) -> int:
        del timeout
        self.wait_calls += 1
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


class KillRaceProcess:
    args = ("transport-child",)
    returncode = 0

    def __init__(self) -> None:
        self.communicate_calls = 0
        self.poll_calls = 0
        self.kill_calls = 0

    def communicate(self, *, input=None, timeout=None):
        del input
        self.communicate_calls += 1
        if self.communicate_calls == 1:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return b"", b""

    def poll(self) -> int | None:
        self.poll_calls += 1
        return None if self.poll_calls == 1 else 0

    def kill(self) -> None:
        self.kill_calls += 1
        raise ProcessLookupError


class LateSpawnProcess:
    args = ("transport-child",)

    def __init__(self) -> None:
        self.returncode: int | None = None
        self.kill_calls = 0
        self.communicate_inputs: list[bytes | None] = []
        self.reaped = threading.Event()

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.kill_calls += 1
        self.returncode = -9

    def communicate(self, *, input=None, timeout=None):
        del timeout
        self.communicate_inputs.append(input)
        self.reaped.set()
        return b"", b""

    def wait(self) -> int:
        self.reaped.set()
        return -9


class OpenAIHTTPTransportParentTests(unittest.TestCase):
    def test_transport_preserves_16_mib_default_with_32_mib_explicit_ceiling(self) -> None:
        self.assertEqual(transport.HTTP_DEFAULT_MAX_RESPONSE_BYTES, 16 * 1024 * 1024)
        self.assertEqual(transport.HTTP_MAX_RESPONSE_BYTES, 32 * 1024 * 1024)
        self.assertIn(
            "MAX_RESPONSE_BYTES = 32 * 1024 * 1024",
            transport._HTTP_TRANSPORT_CHILD_PROGRAM,
        )

    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        frame_header = transport._HTTP_TRANSPORT_FRAME_HEADER
        malformed_outputs = (
            b"",
            frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, 2) + b"x",
            frame_header.pack(b"?", 0),
        )
        for output in malformed_outputs:
            process = StaticOutputProcess(output)
            with (
                self.subTest(output=output[:16]),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.OpenAIHttpTransportError) as raised,
            ):
                transport.run_openai_http_transport_process(
                    openai_request(),
                    timeout=1,
                )
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertEqual(process.communicate_calls, 1)

        selected_limit = 4
        for body_size, accepted in ((selected_limit, True), (selected_limit + 1, False)):
            body = b"x" * body_size
            process = StaticOutputProcess(
                frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, len(body)) + body
            )
            with (
                self.subTest(body_size=body_size),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                if accepted:
                    self.assertEqual(
                        transport.run_openai_http_transport_process(
                            openai_request(),
                            timeout=1,
                            max_response_bytes=selected_limit,
                        ),
                        body,
                    )
                else:
                    with self.assertRaises(transport.OpenAIHttpTransportError) as raised:
                        transport.run_openai_http_transport_process(
                            openai_request(),
                            timeout=1,
                            max_response_bytes=selected_limit,
                        )
                    self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_nonstream_parent_retains_default_response_limit(self) -> None:
        frame_header = transport._HTTP_TRANSPORT_FRAME_HEADER
        oversized_body = b"x" * (transport.HTTP_DEFAULT_MAX_RESPONSE_BYTES + 1)
        process = StaticOutputProcess(
            frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, len(oversized_body))
            + oversized_body
        )

        with (
            patch.object(transport.subprocess, "Popen", return_value=process),
            self.assertRaises(transport.OpenAIHttpTransportError) as raised,
        ):
            transport.run_openai_http_transport_process(openai_request(), timeout=1)

        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_streaming_frames_are_relayed_in_order_on_invoking_thread(self) -> None:
        frame_header = transport._HTTP_TRANSPORT_FRAME_HEADER
        output = b"".join(
            (
                frame_header.pack(transport._HTTP_TRANSPORT_CHUNK, 5) + b"first",
                frame_header.pack(transport._HTTP_TRANSPORT_CHUNK, 6) + b"second",
                frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, 0),
            )
        )
        process = StreamingOutputProcess(output)
        invoking_thread = threading.get_ident()
        observed: list[tuple[int, bytes]] = []

        with patch.object(transport.subprocess, "Popen", return_value=process):
            response = transport.run_openai_http_transport_process(
                openai_request(),
                timeout=1,
                on_chunk=lambda chunk: observed.append((threading.get_ident(), chunk)),
            )

        self.assertEqual(response, b"firstsecond")
        self.assertEqual(b"".join(chunk for _, chunk in observed), b"firstsecond")
        self.assertTrue(all(owner == invoking_thread for owner, _ in observed))
        self.assertEqual(process.wait_calls, 1)
        self.assertEqual(process.kill_calls, 0)

    def test_already_received_frames_are_coalesced_under_existing_read_bound(self) -> None:
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        chunks = (b"a" * 32768, b"b" * 32768, b"c")
        process = StreamingOutputProcess(
            b"".join(
                header.pack(transport._HTTP_TRANSPORT_CHUNK, len(chunk)) + chunk for chunk in chunks
            )
            + header.pack(transport._HTTP_TRANSPORT_SUCCESS, 0)
        )
        observed = []

        # Preload the framed backlog deterministically; this is not a network wait.
        thread_factory = threading.Thread

        def reader(**kwargs):
            if kwargs.get("name") == "branespace-openai-http-stream-reader":
                return SimpleNamespace(start=kwargs["target"], join=lambda **_: None)
            return thread_factory(**kwargs)

        with (
            patch.object(transport.subprocess, "Popen", return_value=process),
            patch.object(transport.threading, "Thread", side_effect=reader),
        ):
            result = transport.run_openai_http_transport_process(
                openai_request(), timeout=1, on_chunk=observed.append
            )
        self.assertEqual(result, b"".join(chunks))
        self.assertEqual(observed, [chunks[0] + chunks[1], chunks[2]])

    def test_first_chunk_is_released_before_waiting_for_more_input(self) -> None:
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        first = header.pack(transport._HTTP_TRANSPORT_CHUNK, 5) + b"first"
        release = threading.Event()

        class GatedOutput(io.BytesIO):
            def read(self, size=-1):
                if self.tell() >= len(first) and not release.wait(1):
                    raise TimeoutError("first chunk was not released")
                return super().read(size)

        process = StreamingOutputProcess(b"")
        process.stdout = GatedOutput(first + header.pack(transport._HTTP_TRANSPORT_SUCCESS, 0))
        observed = []

        def receive(chunk):
            observed.append(chunk)
            release.set()

        try:
            with patch.object(transport.subprocess, "Popen", return_value=process):
                result = transport.run_openai_http_transport_process(
                    openai_request(), timeout=2, on_chunk=receive
                )
        finally:
            release.set()
        self.assertEqual(result, b"first")
        self.assertEqual(observed, [b"first"])

    def test_streaming_aggregate_limit_accepts_exact_and_rejects_plus_one(self) -> None:
        frame_header = transport._HTTP_TRANSPORT_FRAME_HEADER
        selected_limit = 7
        for chunks, accepted in (((b"abc", b"defg"), True), ((b"abc", b"defgh"), False)):
            output = b"".join(
                frame_header.pack(transport._HTTP_TRANSPORT_CHUNK, len(chunk)) + chunk
                for chunk in chunks
            ) + frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, 0)
            process = StreamingOutputProcess(output)
            observed: list[bytes] = []
            with (
                self.subTest(chunks=chunks),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                if accepted:
                    self.assertEqual(
                        transport.run_openai_http_transport_process(
                            openai_request(),
                            timeout=1,
                            max_response_bytes=selected_limit,
                            on_chunk=observed.append,
                        ),
                        b"".join(chunks),
                    )
                    self.assertEqual(b"".join(observed), b"".join(chunks))
                else:
                    with self.assertRaises(transport.OpenAIHttpTransportError) as raised:
                        transport.run_openai_http_transport_process(
                            openai_request(),
                            timeout=1,
                            max_response_bytes=selected_limit,
                            on_chunk=observed.append,
                        )
                    self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_callback_failure_is_sanitized_and_kills_reaps_without_retry(self) -> None:
        frame_header = transport._HTTP_TRANSPORT_FRAME_HEADER
        process = CallbackFailureProcess(
            b"".join(
                (
                    frame_header.pack(transport._HTTP_TRANSPORT_CHUNK, 5) + b"first",
                    frame_header.pack(transport._HTTP_TRANSPORT_SUCCESS, 0),
                )
            )
        )
        before_fds = open_file_descriptor_count()
        launches = 0

        def launch(*args, **kwargs):
            nonlocal launches
            del args, kwargs
            launches += 1
            return process

        def fail_callback(chunk: bytes) -> None:
            self.assertEqual(chunk, b"first")
            raise RuntimeError(PRIVATE_MARKER)

        with (
            patch.object(transport.subprocess, "Popen", side_effect=launch),
            self.assertRaises(transport.OpenAIHttpTransportError) as raised,
        ):
            transport.run_openai_http_transport_process(
                openai_request(),
                timeout=1,
                on_chunk=fail_callback,
            )

        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
        self.assertNotIn(PRIVATE_MARKER, repr(raised.exception))
        self.assertEqual(launches, 1)
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_calls, 1)
        self.assertIsNotNone(process.poll())
        after_fds = open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_spawn_failure_is_sanitized_without_descriptor_leak(self) -> None:
        before_fds = open_file_descriptor_count()
        with (
            patch.object(
                transport.subprocess,
                "Popen",
                side_effect=OSError(f"spawn failed: {PRIVATE_MARKER}"),
            ),
            self.assertRaises(transport.OpenAIHttpTransportError) as raised,
        ):
            transport.run_openai_http_transport_process(openai_request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
        after_fds = open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_stalled_spawn_times_out_and_reaps_late_child_without_request(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        captured_read_fds: list[int] = []
        process = LateSpawnProcess()

        def stalled_spawn(custody_read_fd: int) -> LateSpawnProcess:
            captured_read_fds.append(custody_read_fd)
            entered.set()
            release.wait(timeout=2)
            return process

        try:
            started = monotonic()
            with (
                patch.object(
                    transport,
                    "_spawn_transport_process",
                    side_effect=stalled_spawn,
                ),
                self.assertRaises(transport.OpenAIHttpTransportError) as raised,
            ):
                transport.run_openai_http_transport_process(
                    openai_request(),
                    timeout=0.05,
                )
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

    def test_post_thread_start_interruption_abandons_before_spawn(self) -> None:
        exact_start = threading.Thread.start
        before_fds = open_file_descriptor_count()
        spawn_called = threading.Event()

        def start_then_interrupt(thread: threading.Thread) -> None:
            exact_start(thread)
            raise KeyboardInterrupt("injected post-start interruption")

        with (
            patch.object(
                transport.threading.Thread,
                "start",
                autospec=True,
                side_effect=start_then_interrupt,
            ),
            patch.object(
                transport,
                "_spawn_transport_process",
                side_effect=lambda _: spawn_called.set(),
            ),
            self.assertRaisesRegex(KeyboardInterrupt, "post-start interruption"),
        ):
            transport.run_openai_http_transport_process(openai_request(), timeout=1)

        self.assertFalse(spawn_called.wait(0.1))
        after_fds = open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_timeout_kill_race_is_sanitized_and_cleanup_is_idempotent(self) -> None:
        process = KillRaceProcess()
        with (
            patch.object(transport.subprocess, "Popen", return_value=process),
            self.assertRaises(transport.OpenAIHttpTransportError) as raised,
        ):
            transport.run_openai_http_transport_process(openai_request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertEqual(process.communicate_calls, 2)
        self.assertEqual(process.kill_calls, 1)
        self.assertGreaterEqual(process.poll_calls, 2)

    def test_parent_rejects_invalid_urls_methods_bodies_limits_and_callbacks_before_spawn(
        self,
    ) -> None:
        cases = (
            urllib.request.Request(
                "https://attacker.invalid/v1/responses",
                data=b"{}",
                method="POST",
            ),
            urllib.request.Request(OPENAI_RESPONSES_URL, data=b"{}", method="PUT"),
            urllib.request.Request(OPENAI_RESPONSES_URL, method="POST"),
            urllib.request.Request(OPENAI_RESPONSES_URL, data=b"{}", method="GET"),
        )
        for request in cases:
            with (
                self.subTest(url=request.full_url, method=request.method),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.OpenAIHttpTransportError),
            ):
                transport.run_openai_http_transport_process(request, timeout=1)
            popen.assert_not_called()

        for kwargs in (
            {"timeout": 0},
            {"timeout": float("nan")},
            {"timeout": 1, "max_response_bytes": 0},
            {"timeout": 1, "max_response_bytes": transport.HTTP_MAX_RESPONSE_BYTES + 1},
            {"timeout": 1, "on_chunk": object()},
        ):
            with (
                self.subTest(kwargs=kwargs),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.OpenAIHttpTransportError),
            ):
                transport.run_openai_http_transport_process(openai_request(), **kwargs)
            popen.assert_not_called()


class OpenAIHTTPTransportWindowsAdapterTests(unittest.TestCase):
    @contextmanager
    def windows_api(self, *, spawn=None, inherit=None, get_handle=None):
        api = SimpleNamespace(
            **{**vars(os), "name": "nt", "set_handle_inheritable": Mock(side_effect=inherit)}
        )
        crt = SimpleNamespace(get_osfhandle=Mock(return_value=123456, side_effect=get_handle))
        startup = SimpleNamespace()
        with (
            patch.object(transport, "os", api),
            patch.dict("sys.modules", {"msvcrt": crt}),
            patch.object(transport.subprocess, "STARTUPINFO", return_value=startup, create=True),
            patch.object(transport.subprocess, "Popen", side_effect=spawn) as popen,
        ):
            yield api, crt, startup, popen

    def test_windows_spawn_inherits_only_native_read_handle_and_restores_flag(self):
        process = LateSpawnProcess()

        def spawn(argv, **options):
            self.assertNotIn("pass_fds", options)
            self.assertEqual(options["startupinfo"].lpAttributeList, {"handle_list": [123456]})
            self.assertEqual(argv[-1], "123456")
            self.assertEqual(argv[:4], (transport.sys.executable, "-I", "-B", "-c"))
            self.assertIs(options["close_fds"], True)
            self.assertIs(options["shell"], False)
            self.assertEqual(options["stdin"], subprocess.PIPE)
            self.assertEqual(options["stdout"], subprocess.PIPE)
            self.assertNotIn("env", options)
            return process

        with self.windows_api(spawn=spawn) as (api, crt, _, popen):
            self.assertIs(transport._spawn_transport_process(17), process)
        crt.get_osfhandle.assert_called_once_with(17)
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )
        popen.assert_called_once()
        self.assertEqual(process.communicate_inputs, [])

    def test_windows_handle_lookup_failure_dispatches_nothing(self):
        with (
            self.windows_api(get_handle=OSError("invalid handle")) as (api, _, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        api.set_handle_inheritable.assert_not_called()
        popen.assert_not_called()

    def test_windows_inheritance_failure_dispatches_nothing_and_resets(self):
        with (
            self.windows_api(inherit=[OSError("set failed"), None]) as (api, _, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_not_called()
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )

    def test_windows_spawn_failure_restores_flag_without_retry(self):
        with (
            self.windows_api(spawn=OSError("spawn failed")) as (api, _, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_called_once()
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )

    def test_windows_reset_failure_reaps_child_before_losing_ownership(self):
        process = LateSpawnProcess()
        with (
            self.windows_api(
                spawn=lambda *args, **kwargs: process,
                inherit=[None, OSError("reset failed")],
            ) as (_, _, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_called_once()
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_inputs, [None])
        self.assertIsNotNone(process.poll())

    def test_windows_spawn_failure_is_sanitized_and_closes_both_pipe_ends(self):
        before = open_file_descriptor_count()
        with (
            self.windows_api(spawn=OSError(PRIVATE_MARKER)) as (_, _, _, popen),
            self.assertRaises(transport.OpenAIHttpTransportError) as raised,
        ):
            transport.run_openai_http_transport_process(openai_request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
        popen.assert_called_once()
        after = open_file_descriptor_count()
        if before is not None and after is not None:
            self.assertLessEqual(after, before)

    def test_windows_late_spawn_restores_handle_and_reaps_without_request(self):
        entered = threading.Event()
        release = threading.Event()
        process = LateSpawnProcess()

        def stalled_spawn(*args, **kwargs):
            self.assertNotIn("pass_fds", kwargs)
            entered.set()
            release.wait(2)
            return process

        with self.windows_api(spawn=stalled_spawn) as (api, _, _, popen):
            try:
                started = monotonic()
                with self.assertRaises(transport.OpenAIHttpTransportError) as raised:
                    transport.run_openai_http_transport_process(openai_request(), timeout=0.05)
                self.assertEqual(raised.exception.failure_code, "timeout")
                self.assertLess(monotonic() - started, 0.5)
                self.assertTrue(entered.is_set())
                self.assertEqual(process.communicate_inputs, [])
                release.set()
                self.assertTrue(process.reaped.wait(1))
            finally:
                release.set()
        popen.assert_called_once()
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )
        self.assertEqual(process.communicate_inputs, [None])
        self.assertEqual(process.kill_calls, 1)


if __name__ == "__main__":
    unittest.main()
