from __future__ import annotations

import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic, sleep
from types import ModuleType
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from tests.provider.raw_stall_server import (
    RawHTTPStallScenario,
    RawHTTPStallServer,
)
from tests.provider.support import (
    PLUGIN_ROOT,
    TRANSPORT_PATH,
    FakeModelInferRequest,
    FakeOllamaContext,
    load_ollama_provider_module,
    model_request_payload,
)

_OLLAMA_TRANSPORT_PATH = TRANSPORT_PATH
_PROCESS_TIMEOUT_SECONDS = 0.6
_PROCESS_TIMEOUT_MAX_ELAPSED_SECONDS = 1.4
_SECRET_MARKER = "transport-secret-marker"
_STALL_SCENARIOS: tuple[RawHTTPStallScenario, ...] = (
    "accepted_no_headers",
    "slow_headers",
    "slow_body",
    "accepted_no_headers",
)


def _provider_source_bytecode_inventory() -> tuple[str, ...]:
    return tuple(
        sorted(
            path.relative_to(PLUGIN_ROOT).as_posix()
            for path in PLUGIN_ROOT.rglob("*")
            if path.name == "__pycache__" or path.suffix == ".pyc"
        )
    )


def _load_transport_module(*, path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"transport module spec is unavailable: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ollama_request(url: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        data=b'{"prompt":"deadline probe"}',
        headers={"Content-Type": "application/json", "X-Test-Marker": _SECRET_MARKER},
        method="POST",
    )


@contextmanager
def _capture_transport_processes(module: ModuleType) -> Iterator[list[subprocess.Popen[bytes]]]:
    processes: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def launch(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        processes.append(process)
        return process

    with patch.object(module.subprocess, "Popen", new=launch):
        yield processes


def _open_file_descriptor_count() -> int | None:
    for directory in (Path("/dev/fd"), Path("/proc/self/fd")):
        try:
            return len(tuple(directory.iterdir()))
        except OSError:
            continue
    return None


class _RecordingTransportServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        *,
        redirect_url: str | None = None,
        response_body: bytes = b'{"response":"direct"}',
        response_status: int = 200,
    ) -> None:
        self.redirect_url = redirect_url
        self.response_body = response_body
        self.response_status = response_status
        self.request_bodies: list[bytes] = []
        super().__init__(("127.0.0.1", 0), _RecordingTransportHandler)

    def url(self, path: str = "/api/generate") -> str:
        host, port = self.server_address
        return f"http://{host}:{port}{path}"


class _RecordingTransportHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        self.server.request_bodies.append(self.rfile.read(content_length))
        if self.server.redirect_url is not None:
            self.send_response(302)
            self.send_header("Location", self.server.redirect_url)
            self.end_headers()
            return
        body = self.server.response_body
        self.send_response(self.server.response_status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        del format, args


@contextmanager
def _running_transport_server(
    *,
    redirect_url: str | None = None,
    response_body: bytes = b'{"response":"direct"}',
    response_status: int = 200,
):
    server = _RecordingTransportServer(
        redirect_url=redirect_url,
        response_body=response_body,
        response_status=response_status,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class ProviderHTTPTransportAbsoluteDeadlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ollama = _load_transport_module(
            path=_OLLAMA_TRANSPORT_PATH,
            name="branespace_test_ollama_http_transport_process",
        )

    def test_ollama_transport_enforces_one_deadline_and_reaps_every_child(self) -> None:
        before_fds = _open_file_descriptor_count()
        with _capture_transport_processes(self.ollama) as processes:
            for scenario in _STALL_SCENARIOS:
                with self.subTest(scenario=scenario):
                    server = RawHTTPStallServer(scenario)
                    with server:
                        self._assert_transport_timeout(
                            runner=self.ollama.run_ollama_http_transport_process,
                            error_type=self.ollama.OllamaHttpTransportError,
                            request=_ollama_request(server.url("/api/generate")),
                            server=server,
                        )
                    server.assert_clean()

        self.assertEqual(len(processes), len(_STALL_SCENARIOS))
        self.assertEqual(
            [process.args[:4] for process in processes],
            [(sys.executable, "-I", "-B", "-c")] * len(_STALL_SCENARIOS),
        )
        self.assertTrue(all(process.poll() is not None for process in processes))
        after_fds = _open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_success_closes_transport_pipes_while_process_remains_referenced(self) -> None:
        for streaming in (False, True):
            chunks = []
            with (
                self.subTest(streaming=streaming),
                _running_transport_server() as server,
                _capture_transport_processes(self.ollama) as processes,
            ):
                result = self.ollama.run_ollama_http_transport_process(
                    _ollama_request(server.url()),
                    timeout=2,
                    on_chunk=chunks.append if streaming else None,
                )
                self.assertEqual(result, server.response_body)
                self.assertEqual(chunks, [server.response_body] if streaming else [])
                self.assertEqual(len(server.request_bodies), 1)
                self.assertEqual(len(processes), 1)
                process = processes[0]
                self.assertEqual(process.poll(), 0)
                self.assertTrue(process.stdin.closed)
                self.assertTrue(process.stdout.closed)

    def test_production_child_bypasses_ambient_proxy(self) -> None:
        with (
            _running_transport_server() as proxy,
            _running_transport_server() as target,
            patch.dict(
                os.environ,
                {
                    "HTTP_PROXY": proxy.url(),
                    "http_proxy": proxy.url(),
                    "HTTPS_PROXY": proxy.url(),
                    "https_proxy": proxy.url(),
                    "ALL_PROXY": proxy.url(),
                    "all_proxy": proxy.url(),
                    "NO_PROXY": "",
                    "no_proxy": "",
                },
            ),
        ):
            result = self.ollama.run_ollama_http_transport_process(
                _ollama_request(target.url()),
                timeout=2,
            )

        self.assertEqual(result, b'{"response":"direct"}')
        self.assertEqual(proxy.request_bodies, [])
        self.assertEqual(target.request_bodies, [b'{"prompt":"deadline probe"}'])

    def test_explicit_http_error_is_a_closed_inference_failure_in_both_transports(self):
        provider = load_ollama_provider_module(use_process_transport=True)
        request = FakeModelInferRequest(model_request_payload(("Test.",), model_id="local:test"))
        with (
            _running_transport_server(
                response_status=500, response_body=_SECRET_MARKER.encode()
            ) as origin,
            patch.object(
                provider, "_require_current_ollama_local_model", return_value=("a" * 64, {})
            ),
        ):
            for streaming in (False, True):
                with self.subTest(streaming=streaming):
                    context = FakeOllamaContext(settings={"base_url": origin.url("")})
                    context.activity_available = streaming
                    before = len(origin.request_bodies)
                    result = provider.handle_model_infer(request, context)
                    self.assertEqual(
                        result,
                        CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED),
                    )
                    self.assertEqual(len(origin.request_bodies), before + 1)

    def test_production_child_rejects_redirect_before_second_disclosure(self) -> None:
        with (
            _running_transport_server() as redirect_target,
            _running_transport_server(redirect_url=redirect_target.url()) as origin,
            self.assertRaises(self.ollama.OllamaHttpTransportError) as raised,
        ):
            self.ollama.run_ollama_http_transport_process(
                _ollama_request(origin.url()),
                timeout=2,
            )

        self.assertEqual(str(raised.exception), "provider HTTP failure")
        self.assertNotIsInstance(raised.exception, self.ollama.OllamaHttpErrorResponse)
        self.assertEqual(origin.request_bodies, [b'{"prompt":"deadline probe"}'])
        self.assertEqual(redirect_target.request_bodies, [])

    def test_parent_path_allowlist_rejects_before_spawning_child(self) -> None:
        rejected_paths = ("/", "/api", "/api/pull", "/api/generate/extra")
        for path in rejected_paths:
            request = _ollama_request(f"http://127.0.0.1:11434{path}")
            with (
                self.subTest(path=path),
                patch.object(self.ollama.subprocess, "Popen") as popen,
                self.assertRaises(self.ollama.OllamaHttpTransportError) as raised,
            ):
                self.ollama.run_ollama_http_transport_process(request, timeout=1)
            self.assertEqual(str(raised.exception), "provider network failure")
            popen.assert_not_called()

    def test_production_child_enforces_response_size_limit_and_reaps(self) -> None:
        original_limit = "MAX_RESPONSE_BYTES = 16 * 1024 * 1024"
        self.assertEqual(
            self.ollama._HTTP_TRANSPORT_CHILD_PROGRAM.count(original_limit),
            1,
        )
        bounded_child = self.ollama._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
            original_limit,
            "MAX_RESPONSE_BYTES = 4",
        )
        with (
            _running_transport_server(response_body=b"12345") as server,
            _capture_transport_processes(self.ollama) as processes,
            patch.object(self.ollama, "HTTP_MAX_RESPONSE_BYTES", 4),
            patch.object(self.ollama, "_HTTP_TRANSPORT_CHILD_PROGRAM", bounded_child),
            self.assertRaises(self.ollama.OllamaHttpTransportError) as raised,
        ):
            self.ollama.run_ollama_http_transport_process(
                _ollama_request(server.url()),
                timeout=2,
            )

        self.assertEqual(str(raised.exception), "provider response exceeded size limit")
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_production_child_parser_failure_reaps_without_retry(self) -> None:
        sentinel = "private callback detail"
        before_fds = _open_file_descriptor_count()

        def reject_chunk(_chunk: bytes) -> None:
            try:
                raise ValueError(sentinel)
            except ValueError:
                raise RuntimeError("provider streaming response was invalid") from None

        with (
            _running_transport_server(response_body=b'{"model":"local"}\n') as server,
            _capture_transport_processes(self.ollama) as processes,
            self.assertRaisesRegex(
                RuntimeError,
                "^provider streaming response was invalid$",
            ) as raised,
        ):
            self.ollama.run_ollama_http_transport_process(
                _ollama_request(server.url()),
                timeout=2,
                on_chunk=reject_chunk,
            )

        self.assertNotIn(sentinel, str(raised.exception))
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())
        after_fds = _open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def _assert_transport_timeout(
        self,
        *,
        runner,
        error_type: type[RuntimeError],
        request: urllib.request.Request,
        server: RawHTTPStallServer,
    ) -> None:
        started = monotonic()
        with self.assertRaises(error_type) as raised:
            runner(request, timeout=_PROCESS_TIMEOUT_SECONDS)
        elapsed = monotonic() - started

        self.assertEqual(str(raised.exception), "provider timeout")
        self.assertNotIn(_SECRET_MARKER, str(raised.exception))
        self.assertGreaterEqual(elapsed, _PROCESS_TIMEOUT_SECONDS * 0.75)
        self.assertLess(elapsed, _PROCESS_TIMEOUT_MAX_ELAPSED_SECONDS)
        self.assertTrue(server.wait_for_request(), "transport child never reached the peer")
        self.assertTrue(
            server.wait_for_peer_disconnect(),
            "timed-out transport child retained its peer socket",
        )


class _StaticOutputProcess:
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


class _StreamingOutputProcess:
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


class _CallbackFailureProcess(_StreamingOutputProcess):
    def __init__(self, output: bytes) -> None:
        super().__init__(output)
        self.returncode: int | None = None
        self.communicate_calls = 0

    def communicate(self, *, input=None, timeout=None):
        del input, timeout
        self.communicate_calls += 1
        return b"", b""

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.kill_calls += 1
        self.returncode = -9


class _KillRaceProcess:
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


class _LateSpawnProcess:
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


class ProviderHTTPTransportParentValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ollama = _load_transport_module(
            path=_OLLAMA_TRANSPORT_PATH,
            name="branespace_test_ollama_http_transport_validation",
        )

    def test_malformed_and_oversized_child_frames_are_sanitized(self) -> None:
        for module, runner, error_type, request in self._transport_cases():
            frame_header = module._HTTP_TRANSPORT_FRAME_HEADER
            malformed_outputs = (
                b"",
                frame_header.pack(module._HTTP_TRANSPORT_SUCCESS, 2) + b"x",
                frame_header.pack(b"?", 0),
            )
            for output in malformed_outputs:
                with self.subTest(module=module.__name__, output=output[:16]):
                    process = _StaticOutputProcess(output)
                    with (
                        patch.object(module.subprocess, "Popen", return_value=process),
                        self.assertRaises(error_type) as raised,
                    ):
                        runner(request, timeout=1)
                    self.assertEqual(str(raised.exception), "provider network failure")
                    self.assertNotIn(_SECRET_MARKER, str(raised.exception))
                    self.assertEqual(process.communicate_calls, 1)

            oversized_body = b"12345"
            oversized_output = (
                frame_header.pack(
                    module._HTTP_TRANSPORT_SUCCESS,
                    len(oversized_body),
                )
                + oversized_body
            )
            process = _StaticOutputProcess(oversized_output)
            with (
                patch.object(module, "HTTP_MAX_RESPONSE_BYTES", 4),
                patch.object(module.subprocess, "Popen", return_value=process),
                self.assertRaises(error_type) as raised,
            ):
                runner(request, timeout=1)
            self.assertEqual(str(raised.exception), "provider network failure")

    def test_error_frame_after_a_stream_chunk_remains_uncertain(self) -> None:
        for module, runner, error_type, request in self._transport_cases():
            header = module._HTTP_TRANSPORT_FRAME_HEADER
            process = _StreamingOutputProcess(
                header.pack(module._HTTP_TRANSPORT_CHUNK, 1)
                + b"x"
                + header.pack(module._HTTP_TRANSPORT_ERROR_RESPONSE, 0)
            )
            chunks = []
            with (
                patch.object(module.subprocess, "Popen", return_value=process),
                self.assertRaises(error_type) as raised,
            ):
                runner(request, timeout=1, on_chunk=chunks.append)
            self.assertNotIsInstance(raised.exception, module.OllamaHttpErrorResponse)
            self.assertEqual(chunks, [b"x"])

    def test_streaming_frames_are_relayed_in_order_on_the_invoking_thread(self) -> None:
        invoking_thread = threading.get_ident()
        for module, runner, _, request in self._transport_cases():
            frame_header = module._HTTP_TRANSPORT_FRAME_HEADER
            output = b"".join(
                (
                    frame_header.pack(module._HTTP_TRANSPORT_CHUNK, 5) + b"first",
                    frame_header.pack(module._HTTP_TRANSPORT_CHUNK, 6) + b"second",
                    frame_header.pack(module._HTTP_TRANSPORT_SUCCESS, 0),
                )
            )
            process = _StreamingOutputProcess(output)
            observed: list[tuple[int, bytes]] = []

            with (
                self.subTest(module=module.__name__),
                patch.object(module.subprocess, "Popen", return_value=process),
            ):
                response = runner(
                    request,
                    timeout=1,
                    on_chunk=lambda chunk, exact_observed=observed: exact_observed.append(
                        (threading.get_ident(), chunk)
                    ),
                )

            self.assertEqual(response, b"firstsecond")
            self.assertEqual(
                observed,
                [(invoking_thread, b"first"), (invoking_thread, b"second")],
            )
            self.assertEqual(process.wait_calls, 1)
            self.assertEqual(process.kill_calls, 0)

    def test_streaming_parser_failure_reaps_child_without_retry_or_detail_leak(self) -> None:
        module, runner, _, request = self._transport_cases()[0]
        frame_header = module._HTTP_TRANSPORT_FRAME_HEADER
        output = b"".join(
            (
                frame_header.pack(module._HTTP_TRANSPORT_CHUNK, 5) + b"first",
                frame_header.pack(module._HTTP_TRANSPORT_SUCCESS, 0),
            )
        )
        process = _CallbackFailureProcess(output)
        launches = 0
        before_fds = _open_file_descriptor_count()

        def launch(*args, **kwargs):
            nonlocal launches
            del args, kwargs
            launches += 1
            return process

        def reject_chunk(chunk: bytes) -> None:
            self.assertEqual(chunk, b"first")
            raise RuntimeError("provider streaming response was invalid")

        with (
            patch.object(module.subprocess, "Popen", side_effect=launch),
            self.assertRaisesRegex(
                RuntimeError,
                "^provider streaming response was invalid$",
            ) as raised,
        ):
            runner(request, timeout=1, on_chunk=reject_chunk)

        self.assertNotIn(_SECRET_MARKER, str(raised.exception))
        self.assertEqual(launches, 1)
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_calls, 1)
        self.assertEqual(process.returncode, -9)
        after_fds = _open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_spawn_failures_are_sanitized_and_do_not_leak_pipe_descriptors(self) -> None:
        for module, runner, error_type, request in self._transport_cases():
            with self.subTest(module=module.__name__):
                before_fds = _open_file_descriptor_count()
                with (
                    patch.object(
                        module.subprocess,
                        "Popen",
                        side_effect=OSError(f"spawn failed: {_SECRET_MARKER}"),
                    ),
                    self.assertRaises(error_type) as raised,
                ):
                    runner(request, timeout=1)
                self.assertEqual(str(raised.exception), "provider network failure")
                self.assertNotIn(_SECRET_MARKER, str(raised.exception))
                after_fds = _open_file_descriptor_count()
                if before_fds is not None and after_fds is not None:
                    self.assertLessEqual(after_fds, before_fds)

    def test_stalled_spawn_times_out_without_request_and_late_child_is_reaped(self) -> None:
        for module, runner, error_type, request in self._transport_cases():
            with self.subTest(module=module.__name__):
                entered = threading.Event()
                release = threading.Event()
                captured_read_fds: list[int] = []
                process = _LateSpawnProcess()

                def stalled_spawn(
                    custody_read_fd: int,
                    captured: list[int] = captured_read_fds,
                    entered_event: threading.Event = entered,
                    release_event: threading.Event = release,
                    late_process: _LateSpawnProcess = process,
                ) -> _LateSpawnProcess:
                    captured.append(custody_read_fd)
                    entered_event.set()
                    release_event.wait(timeout=2)
                    return late_process

                try:
                    started = monotonic()
                    with (
                        patch.object(module, "_spawn_transport_process", side_effect=stalled_spawn),
                        self.assertRaises(error_type) as raised,
                    ):
                        runner(request, timeout=0.05)
                    elapsed = monotonic() - started

                    self.assertEqual(str(raised.exception), "provider timeout")
                    self.assertNotIn(_SECRET_MARKER, str(raised.exception))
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

    def test_post_thread_start_interruption_abandons_before_transport_spawn(self) -> None:
        exact_start = threading.Thread.start
        for module, runner, _, request in self._transport_cases():
            with self.subTest(module=module.__name__):
                before_fds = _open_file_descriptor_count()
                spawn_called = threading.Event()

                def start_then_interrupt(thread: threading.Thread) -> None:
                    exact_start(thread)
                    raise KeyboardInterrupt("injected post-start interruption")

                with (
                    patch.object(
                        module.threading.Thread,
                        "start",
                        autospec=True,
                        side_effect=start_then_interrupt,
                    ),
                    patch.object(
                        module,
                        "_spawn_transport_process",
                        side_effect=lambda _, called=spawn_called: called.set(),
                    ),
                    self.assertRaisesRegex(KeyboardInterrupt, "post-start interruption"),
                ):
                    runner(request, timeout=1)

                self.assertFalse(spawn_called.wait(0.1))
                after_fds = _open_file_descriptor_count()
                if before_fds is not None and after_fds is not None:
                    self.assertLessEqual(after_fds, before_fds)

    def test_timeout_kill_race_is_sanitized_and_cleanup_is_idempotent(self) -> None:
        for module, runner, error_type, request in self._transport_cases():
            with self.subTest(module=module.__name__):
                process = _KillRaceProcess()
                with (
                    patch.object(module.subprocess, "Popen", return_value=process),
                    self.assertRaises(error_type) as raised,
                ):
                    runner(request, timeout=1)
                self.assertEqual(str(raised.exception), "provider timeout")
                self.assertEqual(process.communicate_calls, 2)
                self.assertEqual(process.kill_calls, 1)
                self.assertGreaterEqual(process.poll_calls, 2)

    def _transport_cases(self):
        return (
            (
                self.ollama,
                self.ollama.run_ollama_http_transport_process,
                self.ollama.OllamaHttpTransportError,
                _ollama_request("http://127.0.0.1:11434/api/generate"),
            ),
        )


_HARD_CRASH_PARENT_PROGRAM = r"""
import importlib.util
import pathlib
import subprocess
import sys
import urllib.request

transport_path, url, pid_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("hard_crash_transport", transport_path)
if spec is None or spec.loader is None:
    raise SystemExit(2)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

request = urllib.request.Request(url, data=b"{}", method="POST")
runner = module.run_ollama_http_transport_process

real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
runner(request, timeout=30)
"""


class ProviderHTTPTransportParentDeathTests(unittest.TestCase):
    def test_transport_children_exit_when_their_parent_is_killed(self) -> None:
        initial_bytecode_inventory = _provider_source_bytecode_inventory()

        def assert_source_bytecode_inventory_unchanged() -> None:
            self.assertEqual(
                _provider_source_bytecode_inventory(),
                initial_bytecode_inventory,
            )

        self.addCleanup(assert_source_bytecode_inventory_unchanged)
        server = RawHTTPStallServer("accepted_no_headers")
        with server, tempfile.TemporaryDirectory() as tmpdir:
            url = server.url("/api/generate")
            pid_path = Path(tmpdir) / "transport-child.pid"
            parent_command = (
                sys.executable,
                "-I",
                "-B",
                "-c",
                _HARD_CRASH_PARENT_PROGRAM,
                str(_OLLAMA_TRANSPORT_PATH),
                url,
                str(pid_path),
            )
            self.assertEqual(
                parent_command[:4],
                (sys.executable, "-I", "-B", "-c"),
            )
            with subprocess.Popen(
                parent_command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                close_fds=True,
            ) as parent:
                transport_pid: int | None = None
                try:
                    transport_pid = self._wait_for_transport_pid(parent, pid_path)
                    self.assertTrue(
                        server.wait_for_request(3.0),
                        "transport child never reached the hard-crash peer",
                    )
                    parent.kill()
                    parent.wait(timeout=2.0)
                    self.assertTrue(
                        server.wait_for_peer_disconnect(3.0),
                        "transport child survived loss of parent custody",
                    )
                    self.assertTrue(
                        _wait_for_pid_to_exit(transport_pid, timeout_seconds=3.0),
                        "transport child remained alive after parent death",
                    )
                finally:
                    if parent.poll() is None:
                        parent.kill()
                        parent.wait(timeout=2.0)
                    if transport_pid is not None and _pid_exists(transport_pid):
                        os.kill(transport_pid, 9)
        server.assert_clean()

    def _wait_for_transport_pid(self, parent: subprocess.Popen[bytes], path: Path) -> int:
        deadline = monotonic() + 3.0
        while monotonic() < deadline:
            try:
                return int(path.read_text(encoding="ascii"))
            except FileNotFoundError:
                pass
            if parent.poll() is not None:
                stderr = parent.stderr.read().decode("utf-8", errors="replace")
                self.fail(f"hard-crash parent exited before transport spawn: {stderr}")
            sleep(0.02)
        self.fail("hard-crash parent did not publish the transport child pid")


def _pid_exists(process_id: int) -> bool:
    if os.name == "nt":
        return _windows_pid_exists(process_id)
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _windows_pid_exists(process_id: int) -> bool:
    # os.kill(pid, 0) is not a liveness probe on Windows: use a read-only handle.
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.GetExitCodeProcess.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32))
    kernel.GetExitCodeProcess.restype = ctypes.c_int
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    kernel.CloseHandle.restype = ctypes.c_int
    handle = kernel.OpenProcess(0x1000, False, process_id)  # QUERY_LIMITED_INFORMATION
    if not handle:
        error = ctypes.get_last_error()
        if error == 87:  # ERROR_INVALID_PARAMETER: no such process.
            return False
        if error == 5:  # Access denied does not prove termination.
            return True
        raise ctypes.WinError(error)
    try:
        status = ctypes.c_uint32()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(status)):
            raise ctypes.WinError(ctypes.get_last_error())
        return status.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def _wait_for_pid_to_exit(process_id: int, *, timeout_seconds: float) -> bool:
    deadline = monotonic() + timeout_seconds
    while monotonic() < deadline:
        if not _pid_exists(process_id):
            return True
        sleep(0.02)
    return not _pid_exists(process_id)


if __name__ == "__main__":
    unittest.main()
