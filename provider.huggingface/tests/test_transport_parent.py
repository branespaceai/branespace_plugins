"""Parent-side custody of the transport child; fake processes, no network."""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import sys
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from fixtures import CHAT_URL, MODELS_URL, USER_AGENT

from huggingface_provider import transport

PRIVATE_MARKER = "transport-private-marker"


def child_definitions():
    """The child program's own definitions, loaded without running its main()."""
    program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
    entry = "\nraise SystemExit(main())\n"
    if not program.endswith(entry):
        raise AssertionError("the child program's entry point moved")
    namespace = {}
    exec(program.removesuffix(entry), namespace)
    return namespace


def child_input(definitions, url, method, body):
    """Feed one input frame to the child's own reader, shaped as the parent sends it."""
    payload = json.dumps(
        {
            "schema_version": 1,
            "method": method,
            "url": url,
            "headers": {},
            "body_present": body is not None,
            "body_base64": base64.b64encode(body or b"").decode("ascii"),
            "timeout_seconds": 1,
            "max_response_bytes": 8,
        }
    ).encode("ascii")
    frame = definitions["INPUT_LENGTH"].pack(len(payload)) + payload
    with patch.object(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(frame))):
        return definitions["read_input"]()


def huggingface_request(url: str = CHAT_URL, *, data=b'{"model":"test"}', method="POST"):
    return urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": "Bearer not-a-real-credential",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method=method,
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


class ParentTests(unittest.TestCase):
    def test_limits_and_destinations_are_fixed(self) -> None:
        self.assertEqual(transport.HTTP_DEFAULT_MAX_RESPONSE_BYTES, 16 * 1024 * 1024)
        self.assertEqual(transport.HTTP_MAX_RESPONSE_BYTES, 32 * 1024 * 1024)
        self.assertEqual(dict(transport._ALLOWED_REQUESTS), {CHAT_URL: "POST", MODELS_URL: "GET"})
        with self.assertRaises(TypeError):
            transport._ALLOWED_REQUESTS["https://attacker.invalid/"] = "POST"
        program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
        self.assertIn("MAX_RESPONSE_BYTES = 32 * 1024 * 1024", program)
        # The child holds its own literal copy of exactly the same set.
        self.assertEqual(child_definitions()["ALLOWED_REQUESTS"], dict(transport._ALLOWED_REQUESTS))
        self.assertEqual(program.count(f'"{CHAT_URL}": "POST"'), 1)
        self.assertEqual(program.count(f'"{MODELS_URL}": "GET"'), 1)

    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        success, proven = transport._HTTP_TRANSPORT_SUCCESS, transport._HTTP_TRANSPORT_END_PROVEN
        at_close, no_body = (
            transport._HTTP_TRANSPORT_END_AT_CLOSE,
            transport._HTTP_TRANSPORT_NO_BODY,
        )
        for output in (
            b"",
            header.pack(success, proven, 2) + b"x",
            header.pack(b"?", no_body, 0),
            header.pack(transport._HTTP_TRANSPORT_AUTHENTICATION_FAILED, no_body, 1) + b"x",
            header.pack(b"G", no_body, 0),
            # The end kind is checked strictly: a success says how its body ended,
            # and a failure carries neither a body nor an end.
            header.pack(success, no_body, 2) + b"{}",
            header.pack(success, b"p", 2) + b"{}",
            header.pack(success, b"\x00", 2) + b"{}",
            header.pack(transport._HTTP_TRANSPORT_NETWORK_FAILURE, proven, 0),
            header.pack(transport._HTTP_TRANSPORT_TIMEOUT, at_close, 0),
        ):
            process = StaticOutputProcess(output)
            with (
                self.subTest(output=output[:16]),
                patch.object(transport.subprocess, "Popen", return_value=process),
                self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
            ):
                transport.run_huggingface_http_transport_process(huggingface_request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, "provider_failed")
            self.assertIs(type(raised.exception), transport.HuggingFaceHttpTransportError)
            self.assertEqual(process.communicate_calls, 1)
        for body_size, accepted in ((4, True), (5, False)):
            body = b"x" * body_size
            process = StaticOutputProcess(header.pack(success, proven, len(body)) + body)
            with (
                self.subTest(body_size=body_size),
                patch.object(transport.subprocess, "Popen", return_value=process),
            ):
                if accepted:
                    self.assertEqual(
                        transport.run_huggingface_http_transport_process(
                            huggingface_request(), timeout=1, max_response_bytes=4
                        ),
                        transport.HuggingFaceHttpResponse(body=body, end_proven=True),
                    )
                else:
                    with self.assertRaises(transport.HuggingFaceHttpTransportError) as raised:
                        transport.run_huggingface_http_transport_process(
                            huggingface_request(), timeout=1, max_response_bytes=4
                        )
                    self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_a_success_frame_says_whether_framing_proved_the_bodys_end(self) -> None:
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        for end, end_proven in (
            (transport._HTTP_TRANSPORT_END_PROVEN, True),
            (transport._HTTP_TRANSPORT_END_AT_CLOSE, False),
        ):
            output = header.pack(transport._HTTP_TRANSPORT_SUCCESS, end, 2) + b"{}"
            with (
                self.subTest(end=end),
                patch.object(
                    transport.subprocess, "Popen", return_value=StaticOutputProcess(output)
                ),
            ):
                self.assertEqual(
                    transport.run_huggingface_http_transport_process(
                        huggingface_request(), timeout=1
                    ),
                    transport.HuggingFaceHttpResponse(body=b"{}", end_proven=end_proven),
                )

    def test_child_status_frames_map_to_closed_codes(self) -> None:
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        for status, code in (
            (b"R", "request_rejected"),
            (b"A", "authentication_failed"),
            (b"D", "access_denied"),
            (b"U", "resource_unavailable"),
            (b"Q", "rate_or_quota_limited"),
            (b"V", "provider_unavailable"),
            (b"T", "timeout"),
            (b"N", "transport_failed"),
            (b"H", "provider_failed"),
            (b"B", "provider_failed"),
            (b"L", "provider_failed"),
            (b"G", "provider_failed"),
            (b"?", "provider_failed"),
        ):
            with (
                self.subTest(status=status),
                patch.object(
                    transport.subprocess,
                    "Popen",
                    return_value=StaticOutputProcess(
                        header.pack(status, transport._HTTP_TRANSPORT_NO_BODY, 0)
                    ),
                ),
                self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
            ):
                transport.run_huggingface_http_transport_process(huggingface_request(), timeout=1)
            self.assertEqual(raised.exception.failure_code, code)
            self.assertIs(type(raised.exception), transport.HuggingFaceHttpTransportError)

    def test_spawn_failure_is_sanitized_without_descriptor_leak(self) -> None:
        before = open_file_descriptor_count()
        with (
            patch.object(transport.subprocess, "Popen", side_effect=OSError(PRIVATE_MARKER)),
            self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
        ):
            transport.run_huggingface_http_transport_process(huggingface_request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
        after = open_file_descriptor_count()
        if before is not None and after is not None:
            self.assertLessEqual(after, before)

    def test_stalled_spawn_times_out_and_reaps_late_child_without_request(self) -> None:
        entered, release = threading.Event(), threading.Event()
        descriptors: list[int] = []
        process = LateSpawnProcess()

        def stalled_spawn(custody_read_fd: int) -> LateSpawnProcess:
            descriptors.append(custody_read_fd)
            entered.set()
            release.wait(timeout=2)
            return process

        try:
            started = monotonic()
            with (
                patch.object(transport, "_spawn_transport_process", side_effect=stalled_spawn),
                self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
            ):
                transport.run_huggingface_http_transport_process(
                    huggingface_request(), timeout=0.05
                )
            self.assertEqual(raised.exception.failure_code, "timeout")
            self.assertLess(monotonic() - started, 0.5)
            self.assertTrue(entered.is_set())
            self.assertEqual(process.communicate_inputs, [])
            release.set()
            self.assertTrue(process.reaped.wait(1.0))
            self.assertEqual(process.kill_calls, 1)
            self.assertEqual(process.communicate_inputs, [None])
            with self.assertRaises(OSError):
                os.fstat(descriptors[0])
        finally:
            release.set()

    def test_post_thread_start_interruption_abandons_before_spawn(self) -> None:
        exact_start = threading.Thread.start
        spawned = threading.Event()

        def start_then_interrupt(thread: threading.Thread) -> None:
            exact_start(thread)
            raise KeyboardInterrupt("injected post-start interruption")

        with (
            patch.object(
                transport.threading.Thread, "start", autospec=True, side_effect=start_then_interrupt
            ),
            patch.object(
                transport, "_spawn_transport_process", side_effect=lambda _: spawned.set()
            ),
            self.assertRaisesRegex(KeyboardInterrupt, "post-start interruption"),
        ):
            transport.run_huggingface_http_transport_process(huggingface_request(), timeout=1)
        self.assertFalse(spawned.wait(0.1))

    def test_timeout_kill_race_is_sanitized_and_cleanup_is_idempotent(self) -> None:
        process = KillRaceProcess()
        with (
            patch.object(transport.subprocess, "Popen", return_value=process),
            self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
        ):
            transport.run_huggingface_http_transport_process(huggingface_request(), timeout=1)
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertEqual((process.communicate_calls, process.kill_calls), (2, 1))

    def test_foreign_urls_wrong_methods_bodies_and_limits_are_rejected_before_spawn(self) -> None:
        foreign = (
            huggingface_request("https://attacker.invalid/v1/chat/completions"),
            huggingface_request("http://router.huggingface.co/v1/chat/completions"),
            huggingface_request("https://router.huggingface.co/v1/chat/completions/"),
            huggingface_request("https://api-inference.huggingface.co/v1/chat/completions"),
            huggingface_request("https://huggingface.co/v1/chat/completions"),
            huggingface_request(CHAT_URL + "?key=private"),
            huggingface_request("https://router.huggingface.co/v1/embeddings"),
            huggingface_request("https://router.huggingface.co/v1/responses"),
            huggingface_request("https://router.huggingface.co/v1/messages"),
            huggingface_request("https://router.huggingface.co/novita/v3/openai/chat/completions"),
            huggingface_request(
                "https://router.huggingface.co/v1/models/zai-org/GLM-5.3", data=None, method="GET"
            ),
            huggingface_request(MODELS_URL + "?provider=novita", data=None, method="GET"),
            huggingface_request(CHAT_URL, data=None, method="GET"),
            huggingface_request(MODELS_URL, data=b"{}", method="POST"),
            huggingface_request(CHAT_URL, method="PUT"),
        )
        # Allowed destinations with the wrong body: a GET with one, a POST without.
        misshapen = (
            huggingface_request(MODELS_URL, data=b"{}", method="GET"),
            huggingface_request(CHAT_URL, data=None, method="POST"),
        )
        for outgoing in foreign + misshapen:
            with (
                self.subTest(url=outgoing.full_url, method=outgoing.get_method()),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.HuggingFaceHttpTransportError) as raised,
            ):
                transport.run_huggingface_http_transport_process(outgoing, timeout=1)
            self.assertEqual(raised.exception.failure_code, "transport_failed")
            popen.assert_not_called()
        # The child holds its own check and refuses every foreign pair by itself.
        require_request = child_definitions()["require_request"]
        for outgoing in foreign:
            with (
                self.subTest(child=outgoing.full_url, method=outgoing.get_method()),
                self.assertRaises(ValueError),
            ):
                require_request(outgoing.full_url, outgoing.get_method())
        for kwargs in (
            {"timeout": 0},
            {"timeout": float("nan")},
            {"timeout": True},
            {"timeout": 1, "max_response_bytes": 0},
            {"timeout": 1, "max_response_bytes": True},
            {"timeout": 1, "max_response_bytes": transport.HTTP_MAX_RESPONSE_BYTES + 1},
        ):
            with (
                self.subTest(kwargs=kwargs),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.HuggingFaceHttpTransportError),
            ):
                transport.run_huggingface_http_transport_process(huggingface_request(), **kwargs)
            popen.assert_not_called()

    def test_the_child_takes_a_body_only_with_post(self) -> None:
        definitions = child_definitions()
        # Both destinations with the right body are read...
        self.assertIs(child_input(definitions, CHAT_URL, "POST", b"{}")["body_present"], True)
        self.assertIs(child_input(definitions, MODELS_URL, "GET", None)["body_present"], False)
        # ...and the child refuses the wrong body by itself: a GET with one, a POST without.
        for url, method, body in ((MODELS_URL, "GET", b"{}"), (CHAT_URL, "POST", None)):
            with self.subTest(url=url, method=method), self.assertRaises(ValueError):
                child_input(definitions, url, method, body)

    def test_oversized_input_is_rejected_before_process_or_request(self) -> None:
        with (
            patch.object(transport, "_HTTP_TRANSPORT_MAX_INPUT_BYTES", 128),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.HuggingFaceHttpTransportError),
        ):
            transport.run_huggingface_http_transport_process(
                huggingface_request(data=b"x" * 256), timeout=1
            )
        spawn.assert_not_called()


class WindowsAdapterTests(unittest.TestCase):
    @contextmanager
    def windows_api(self, *, spawn=None, inherit=None, get_handle=None):
        api = SimpleNamespace(
            **{**vars(os), "name": "nt", "set_handle_inheritable": Mock(side_effect=inherit)}
        )
        crt = SimpleNamespace(get_osfhandle=Mock(return_value=123456, side_effect=get_handle))
        with (
            patch.object(transport, "os", api),
            patch.dict("sys.modules", {"msvcrt": crt}),
            patch.object(
                transport.subprocess, "STARTUPINFO", return_value=SimpleNamespace(), create=True
            ),
            patch.object(transport.subprocess, "Popen", side_effect=spawn) as popen,
        ):
            yield api, crt, popen

    def test_windows_spawn_inherits_only_native_read_handle_and_restores_flag(self):
        process = LateSpawnProcess()

        def spawn(argv, **options):
            self.assertNotIn("pass_fds", options)
            self.assertEqual(options["startupinfo"].lpAttributeList, {"handle_list": [123456]})
            self.assertEqual(argv[-1], "123456")
            self.assertEqual(argv[:4], (transport.sys.executable, "-I", "-B", "-c"))
            self.assertIs(options["close_fds"], True)
            self.assertIs(options["shell"], False)
            self.assertNotIn("env", options)
            return process

        with self.windows_api(spawn=spawn) as (api, crt, popen):
            self.assertIs(transport._spawn_transport_process(17), process)
        crt.get_osfhandle.assert_called_once_with(17)
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )
        popen.assert_called_once()

    def test_windows_handle_or_inheritance_failure_dispatches_nothing(self):
        with (
            self.windows_api(get_handle=OSError("invalid handle")) as (api, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        api.set_handle_inheritable.assert_not_called()
        popen.assert_not_called()
        with (
            self.windows_api(inherit=[OSError("set failed"), None]) as (api, _, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_not_called()
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )

    def test_windows_reset_failure_reaps_child_before_losing_ownership(self):
        process = LateSpawnProcess()
        with (
            self.windows_api(
                spawn=lambda *args, **kwargs: process, inherit=[None, OSError("reset failed")]
            ) as (
                _,
                _,
                popen,
            ),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_called_once()
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_inputs, [None])


if __name__ == "__main__":
    unittest.main()
