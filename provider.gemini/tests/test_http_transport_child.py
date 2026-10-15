from __future__ import annotations

import base64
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
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_http_transport_parent import gemini_request, open_file_descriptor_count
from transport_test_peer import RawHTTPStallServer

import gemini_transport as transport

GEMINI_RESPONSES_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/future-text-2099:generateContent"
)
PRIVATE_MARKER = "child-private-response-marker"
PROCESS_TIMEOUT_SECONDS = 0.6
PROCESS_TIMEOUT_MAX_ELAPSED_SECONDS = 1.4
STALL_SCENARIOS = (
    "accepted_no_headers",
    "slow_headers",
    "slow_body",
    "accepted_no_headers",
)


_DESTINATION_GUARD = None


def setUpModule():
    global _DESTINATION_GUARD
    # A forgotten fixture substitution must fail before any external DNS or HTTP.
    guarded = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
        "def require_url(value):\n",
        "def require_url(value):\n    raise ValueError('unsubstituted test destination')\n",
    )
    _DESTINATION_GUARD = patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", guarded)
    _DESTINATION_GUARD.start()


def tearDownModule():
    _DESTINATION_GUARD.stop()


@contextmanager
def loopback_child_program(url: str) -> Iterator[None]:
    child_program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
    if child_program.count("def require_url(value):\n") != 1:
        raise AssertionError("Gemini child URL validator changed unexpectedly")
    with (
        patch.object(transport, "_ALLOWED_URLS", frozenset((url,))),
        patch.object(
            transport,
            "_HTTP_TRANSPORT_CHILD_PROGRAM",
            child_program.replace(
                "def require_url(value):\n",
                "def require_url(value):\n    if value == " + repr(url) + ":\n        return\n",
            ),
        ),
    ):
        yield


@contextmanager
def capture_transport_processes() -> Iterator[list[subprocess.Popen[bytes]]]:
    processes: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def launch(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        processes.append(process)
        return process

    with patch.object(transport.subprocess, "Popen", new=launch):
        yield processes


class ResponseServer:
    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"{}",
        redirect_path: str | None = None,
        streaming: bool = False,
    ) -> None:
        self.status = status
        self.body = body
        self.redirect_path = redirect_path
        self.streaming = streaming
        self.requests: list[str] = []
        self.peer_disconnected = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                owner.requests.append(self.path)
                content_length = int(self.headers.get("Content-Length", "0"))
                if content_length:
                    self.rfile.read(content_length)
                if owner.redirect_path is not None:
                    self.send_response(302)
                    self.send_header(
                        "Location",
                        owner.url(owner.redirect_path),
                    )
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(owner.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(owner.body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if owner.streaming:
                    for chunk in (owner.body[:5], owner.body[5:]):
                        try:
                            self.wfile.write(chunk)
                            self.wfile.flush()
                        except BrokenPipeError, ConnectionResetError:
                            owner.peer_disconnected.set()
                            return
                        sleep(0.05)
                else:
                    try:
                        self.wfile.write(owner.body)
                    except BrokenPipeError, ConnectionResetError:
                        owner.peer_disconnected.set()

            def log_message(self, format: str, *args: object) -> None:
                del format, args

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> ResponseServer:
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=1)
        return False

    def url(self, path: str = "/v1/responses") -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}{path}"


class GeminiHTTPTransportRealChildTests(unittest.TestCase):
    def test_child_enforces_one_deadline_and_parent_reaps_every_process(self) -> None:
        before_fds = open_file_descriptor_count()
        with capture_transport_processes() as processes:
            for scenario in STALL_SCENARIOS:
                server = RawHTTPStallServer(scenario)
                with self.subTest(scenario=scenario), server:
                    url = server.url("/v1/responses")
                    with loopback_child_program(url):
                        started = monotonic()
                        with self.assertRaises(transport.GeminiHttpTransportError) as raised:
                            transport.run_gemini_http_transport_process(
                                gemini_request(url),
                                timeout=PROCESS_TIMEOUT_SECONDS,
                            )
                        elapsed = monotonic() - started
                    self.assertEqual(raised.exception.failure_code, "timeout")
                    self.assertGreaterEqual(elapsed, PROCESS_TIMEOUT_SECONDS * 0.75)
                    self.assertLess(elapsed, PROCESS_TIMEOUT_MAX_ELAPSED_SECONDS)
                    self.assertTrue(server.wait_for_request())
                    self.assertTrue(server.wait_for_peer_disconnect())
                server.assert_clean()

        self.assertEqual(len(processes), len(STALL_SCENARIOS))
        self.assertEqual(
            [process.args[:4] for process in processes],
            [(sys.executable, "-I", "-B", "-c")] * len(STALL_SCENARIOS),
        )
        self.assertTrue(all(process.poll() is not None for process in processes))
        after_fds = open_file_descriptor_count()
        if before_fds is not None and after_fds is not None:
            self.assertLessEqual(after_fds, before_fds)

    def test_child_classifies_http_status_without_reading_private_error_body(self) -> None:
        cases = (
            (400, "request_rejected"),
            (409, "request_rejected"),
            (422, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (503, "provider_unavailable"),
            (599, "provider_unavailable"),
            (418, "provider_failed"),
        )
        self.assertNotIn("error.read(", transport._HTTP_TRANSPORT_CHILD_PROGRAM)

        for status, expected_code in cases:
            with ResponseServer(
                status=status,
                body=PRIVATE_MARKER.encode("ascii"),
            ) as server:
                url = server.url()
                with (
                    self.subTest(status=status),
                    loopback_child_program(url),
                    self.assertRaises(transport.GeminiHttpTransportError) as raised,
                ):
                    transport.run_gemini_http_transport_process(
                        gemini_request(url),
                        timeout=1,
                    )
            self.assertEqual(raised.exception.failure_code, expected_code)
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertEqual(server.requests, ["/v1/responses"])

    def test_child_rejects_redirect_without_a_second_request(self) -> None:
        with ResponseServer(redirect_path="/collect") as server:
            url = server.url()
            with (
                loopback_child_program(url),
                self.assertRaises(transport.GeminiHttpTransportError) as raised,
            ):
                transport.run_gemini_http_transport_process(
                    gemini_request(url),
                    timeout=1,
                )

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(server.requests, ["/v1/responses"])

    def test_child_rejects_oversized_body_and_parent_rejects_malformed_frame(self) -> None:
        with ResponseServer(body=b"x" * 9) as server:
            url = server.url()
            with (
                loopback_child_program(url),
                self.assertRaises(transport.GeminiHttpTransportError) as raised,
            ):
                transport.run_gemini_http_transport_process(
                    gemini_request(url),
                    timeout=1,
                    max_response_bytes=8,
                )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

        child_program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
        exact = "        write_frame(status, body)"
        self.assertEqual(child_program.count(exact), 1)
        malformed_program = child_program.replace(
            exact,
            '        sys.stdout.buffer.write(b"malformed")\n        sys.stdout.buffer.flush()',
        ).replace(
            "        status, body = perform(read_input())",
            "        status, body = SUCCESS, b''",
        )
        with (
            patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", malformed_program),
            self.assertRaises(transport.GeminiHttpTransportError) as malformed,
        ):
            transport.run_gemini_http_transport_process(
                gemini_request(),
                # This branch verifies malformed-frame classification, not the
                # one-second deadline exercised by the dedicated timeout cases.
                timeout=5,
            )
        self.assertEqual(malformed.exception.failure_code, "provider_failed")

    def test_child_allowlist_is_independent_of_parent_allowlist(self) -> None:
        parent_only_url = "http://127.0.0.1:9/v1/responses"
        with (
            patch.object(transport, "_ALLOWED_URLS", frozenset((parent_only_url,))),
            capture_transport_processes() as processes,
            self.assertRaises(transport.GeminiHttpTransportError) as raised,
        ):
            transport.run_gemini_http_transport_process(
                gemini_request(parent_only_url),
                timeout=1,
            )

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_callback_failure_is_sanitized_and_reaped_once(self) -> None:
        body = b"first-second-stream-body"
        with ResponseServer(body=body, streaming=True) as server:
            url = server.url()
            calls: list[bytes] = []

            def fail_callback(chunk: bytes) -> None:
                calls.append(chunk)
                raise RuntimeError(PRIVATE_MARKER)

            with (
                loopback_child_program(url),
                capture_transport_processes() as processes,
                self.assertRaises(transport.GeminiHttpTransportError) as raised,
            ):
                transport.run_gemini_http_transport_process(
                    gemini_request(url),
                    timeout=1,
                    on_chunk=fail_callback,
                )

        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_fatal_callback_propagates_only_after_reap(self) -> None:
        with ResponseServer(body=b"fatal-callback-body", streaming=True) as server:
            url = server.url()
            calls: list[bytes] = []

            def interrupt_callback(chunk: bytes) -> None:
                calls.append(chunk)
                raise KeyboardInterrupt("intentional callback interruption")

            with (
                loopback_child_program(url),
                capture_transport_processes() as processes,
                self.assertRaisesRegex(
                    KeyboardInterrupt,
                    "intentional callback interruption",
                ),
            ):
                transport.run_gemini_http_transport_process(
                    gemini_request(url),
                    timeout=1,
                    on_chunk=interrupt_callback,
                )

        self.assertEqual(len(calls), 1)
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_ignores_ambient_proxy_environment(self) -> None:
        with (
            ResponseServer(body=b"{}") as target,
            ResponseServer(body=b"proxy must not receive the request") as proxy,
        ):
            target_url = target.url()
            proxy_url = proxy.url("/").removesuffix("/")
            proxy_environment = {
                "ALL_PROXY": proxy_url,
                "HTTP_PROXY": proxy_url,
                "HTTPS_PROXY": proxy_url,
                "NO_PROXY": "",
                "all_proxy": proxy_url,
                "http_proxy": proxy_url,
                "https_proxy": proxy_url,
                "no_proxy": "",
            }
            with (
                patch.dict(os.environ, proxy_environment),
                loopback_child_program(target_url),
            ):
                response = transport.run_gemini_http_transport_process(
                    gemini_request(target_url),
                    timeout=1,
                )

        self.assertEqual(response, b"{}")
        self.assertEqual(target.requests, ["/v1/responses"])
        self.assertEqual(proxy.requests, [])

    def test_child_fails_before_request_when_selected_ca_file_is_missing(self) -> None:
        child_program = transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix(
            "\nraise SystemExit(main())\n"
        )
        namespace: dict[str, object] = {}
        exec(child_program, namespace)
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"SSL_CERT_FILE": str(Path(directory) / "missing.pem")}),
            patch("urllib.request.build_opener") as build_opener,
        ):
            status, body = namespace["perform"](
                {
                    "url": "https://example.invalid/",
                    "method": "GET",
                    "headers": {},
                    "body_present": False,
                    "body_base64": "",
                    "timeout_seconds": 1,
                    "max_response_bytes": 8,
                    "stream_response": False,
                }
            )
        self.assertEqual(status, namespace["NETWORK_FAILURE"])
        self.assertEqual(body, b"")
        build_opener.assert_not_called()

    def test_child_constructs_proxy_free_redirect_rejecting_opener(self) -> None:
        self.assertIn(
            "urllib.request.ProxyHandler({})",
            transport._HTTP_TRANSPORT_CHILD_PROGRAM,
        )
        child_program = transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix(
            "\nraise SystemExit(main())\n"
        )
        namespace: dict[str, object] = {}
        exec(child_program, namespace)
        captured_handlers: list[object] = []

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback) -> bool:
                return False

            def read1(self, amount: int) -> bytes:
                del amount
                if hasattr(self, "read"):
                    return b""
                self.read = True
                return b"{}"

        class Opener:
            def open(self, request, *, timeout):
                del request, timeout
                return Response()

        def build_opener(*handlers):
            captured_handlers.extend(handlers)
            return Opener()

        with (
            patch("urllib.request.build_opener", side_effect=build_opener),
            patch.dict(
                os.environ,
                {"SSL_CERT_FILE": "/fixture/ca.pem", "SSL_CERT_DIR": "/fixture/empty-ca"},
            ),
            patch("ssl.create_default_context") as trust,
        ):
            status, body = namespace["perform"](
                {
                    "url": GEMINI_RESPONSES_URL,
                    "method": "POST",
                    "headers": {},
                    "body_present": True,
                    "body_base64": base64.b64encode(b"{}").decode("ascii"),
                    "timeout_seconds": 1,
                    "max_response_bytes": 8,
                    "stream_response": False,
                }
            )

        self.assertEqual(status, namespace["SUCCESS"])
        self.assertEqual(body, b"{}")
        self.assertEqual(len(captured_handlers), 3)
        self.assertIsInstance(captured_handlers[0], urllib.request.ProxyHandler)
        self.assertEqual(captured_handlers[0].proxies, {})
        self.assertEqual(type(captured_handlers[1]).__name__, "RejectRedirects")
        self.assertIsInstance(captured_handlers[2], urllib.request.HTTPSHandler)
        self.assertIs(captured_handlers[2]._context, trust.return_value)
        trust.assert_called_once_with(cafile="/fixture/ca.pem", capath="/fixture/empty-ca")


HARD_CRASH_PARENT_PROGRAM = r"""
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

module._HTTP_TRANSPORT_CHILD_PROGRAM = module._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
    "def require_url(value):\n",
    "def require_url(value):\n    raise ValueError('unsubstituted test destination')\n",
)

original_url = "https://generativelanguage.googleapis.com/v1beta/models/future-text-2099:generateContent"
module._ALLOWED_URLS = frozenset((url,))
module._HTTP_TRANSPORT_CHILD_PROGRAM = (
    module._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
        "def require_url(value):\n",
        "def require_url(value):\n    if value == " + repr(url) + ":\n        return\n",
    )
)
request = urllib.request.Request(
    url,
    data=b'{"input":"hard crash"}',
    headers={"Authorization": "Bearer not-a-real-credential"},
    method="POST",
)
real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
module.run_gemini_http_transport_process(request, timeout=30)
"""


class GeminiHTTPTransportParentDeathTests(unittest.TestCase):
    def test_transport_child_exits_when_parent_is_killed(self) -> None:
        transport_path = Path(transport.__file__).resolve()
        initial_bytecode = self._bytecode_inventory(transport_path.parent)
        server = RawHTTPStallServer("accepted_no_headers")
        with server, tempfile.TemporaryDirectory() as tmpdir:
            url = server.url("/v1/responses")
            pid_path = Path(tmpdir) / "transport-child.pid"
            command = (
                sys.executable,
                "-I",
                "-B",
                "-c",
                HARD_CRASH_PARENT_PROGRAM,
                str(transport_path),
                url,
                str(pid_path),
            )
            with subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                close_fds=True,
            ) as parent:
                child_pid: int | None = None
                try:
                    child_pid = self._wait_for_child_pid(parent, pid_path)
                    self.assertTrue(server.wait_for_request(3.0))
                    parent.kill()
                    parent.wait(timeout=2.0)
                    self.assertTrue(server.wait_for_peer_disconnect(3.0))
                    self.assertTrue(wait_for_pid_to_exit(child_pid, timeout_seconds=3.0))
                finally:
                    if parent.poll() is None:
                        parent.kill()
                        parent.wait(timeout=2.0)
                    if child_pid is not None and pid_exists(child_pid):
                        os.kill(child_pid, 9)
        server.assert_clean()
        self.assertEqual(self._bytecode_inventory(transport_path.parent), initial_bytecode)

    def _wait_for_child_pid(
        self,
        parent: subprocess.Popen[bytes],
        path: Path,
    ) -> int:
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
        self.fail("hard-crash parent did not publish transport child pid")

    @staticmethod
    def _bytecode_inventory(root: Path) -> tuple[str, ...]:
        return tuple(
            sorted(
                path.relative_to(root).as_posix()
                for path in root.rglob("*")
                if path.name == "__pycache__" or path.suffix == ".pyc"
            )
        )


def pid_exists(process_id: int) -> bool:
    if os.name == "nt":
        # os.kill(pid, 0) can terminate a Windows process; query a handle instead.
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        kernel.GetExitCodeProcess.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.restype = wintypes.BOOL
        handle = kernel.OpenProcess(0x1000, False, process_id)
        if not handle:
            error = ctypes.get_last_error()
            if error == 87:  # ERROR_INVALID_PARAMETER: the process is gone.
                return False
            raise OSError(error, "could not inspect test transport process")
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                raise OSError(ctypes.get_last_error(), "could not inspect test transport process")
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_for_pid_to_exit(process_id: int, *, timeout_seconds: float) -> bool:
    deadline = monotonic() + timeout_seconds
    while monotonic() < deadline:
        if not pid_exists(process_id):
            return True
        sleep(0.02)
    return not pid_exists(process_id)


class GeminiHTTPTransportWindowsChildTests(unittest.TestCase):
    def child_namespace(self):
        namespace = {}
        exec(
            transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n"),
            namespace,
        )
        namespace["os"] = SimpleNamespace(
            name="nt", O_RDONLY=0, O_BINARY=0x8000, O_NOINHERIT=0x80, close=Mock()
        )
        return namespace

    def test_windows_child_adopts_handle_as_binary_noninheritable_descriptor(self):
        namespace = self.child_namespace()
        crt = SimpleNamespace(open_osfhandle=Mock(return_value=17))
        with patch.dict("sys.modules", {"msvcrt": crt}):
            self.assertEqual(namespace["custody_descriptor"]("123456"), 17)
        crt.open_osfhandle.assert_called_once_with(123456, 0x8000 | 0x80)
        namespace["os"].close.assert_not_called()

    def test_windows_child_refuses_missing_or_invalid_handle_without_adoption(self):
        namespace = self.child_namespace()
        crt = SimpleNamespace(open_osfhandle=Mock())
        with patch.dict("sys.modules", {"msvcrt": crt}):
            for value in ("0", "-1", "not-a-handle"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    namespace["custody_descriptor"](value)
        crt.open_osfhandle.assert_not_called()

    def test_windows_adoption_failure_never_reads_credentials_or_starts_request(self):
        for adoption in (OSError("invalid native handle"), 1):
            namespace = self.child_namespace()
            crt = SimpleNamespace(open_osfhandle=Mock())
            if isinstance(adoption, BaseException):
                crt.open_osfhandle.side_effect = adoption
            else:
                crt.open_osfhandle.return_value = adoption
            namespace["sys"] = SimpleNamespace(argv=["child", "123456"])
            namespace["threading"] = SimpleNamespace(Thread=Mock())
            namespace["read_input"] = Mock()
            namespace["perform"] = Mock()
            namespace["write_frame"] = Mock()
            with self.subTest(adoption=adoption), patch.dict("sys.modules", {"msvcrt": crt}):
                self.assertEqual(namespace["main"](), 0)
            namespace["read_input"].assert_not_called()
            namespace["perform"].assert_not_called()
            namespace["threading"].Thread.assert_not_called()
            namespace["write_frame"].assert_called_once_with(namespace["NETWORK_FAILURE"], b"")
            if not isinstance(adoption, BaseException):
                namespace["os"].close.assert_called_once_with(1)


if __name__ == "__main__":
    unittest.main()
