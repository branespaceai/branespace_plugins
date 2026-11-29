from __future__ import annotations

import json
import os
import shutil
import ssl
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
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WebSearchRequest,
    WebSearchResponse,
    validate_web_search_response_for_request,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import branespace_searxng_http_transport as transport
import searxng_search_provider as provider
from tests.raw_stall_server import RawHTTPStallServer
from tests.support import (
    ProviderOperationContext,
    searxng_response,
    searxng_result,
    web_search_request,
)

FORM_BODY = b"q=local+fixture&format=json"
WERKZEUG_FORBIDDEN = (
    b"<!doctype html>\n<html lang=en>\n<title>403 Forbidden</title>\n<h1>Forbidden</h1>\n"
)


def searxng_request(url: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        data=FORM_BODY,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )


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


@contextmanager
def disposable_certificate() -> Iterator[tuple[Path, Path]]:
    executable = shutil.which("openssl")
    if executable is None:
        raise unittest.SkipTest("openssl is required only to create this disposable TLS fixture")
    with tempfile.TemporaryDirectory() as folder:
        cert, key = Path(folder) / "tls-cert.pem", Path(folder) / "tls-key.pem"
        subprocess.run(
            [
                executable,
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-keyout",
                str(key),
                "-out",
                str(cert),
                "-days",
                "1",
                "-subj",
                "/CN=127.0.0.1",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        yield cert, key


@contextmanager
def certificate_environment(cafile: Path | None) -> Iterator[None]:
    with patch.dict(os.environ):
        os.environ.pop("SSL_CERT_FILE", None)
        os.environ.pop("SSL_CERT_DIR", None)
        if cafile is not None:
            os.environ["SSL_CERT_FILE"] = str(cafile)
        yield


class ResponseServer:
    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"{}",
        redirect_url: str | None = None,
        certificate: tuple[Path, Path] | None = None,
    ) -> None:
        self.status = status
        self.body = body
        self.redirect_url = redirect_url
        self.requests: list[str] = []
        self.request_bodies: list[bytes] = []
        self.request_headers: list[dict[str, str]] = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                owner.requests.append(self.path)
                content_length = int(self.headers.get("Content-Length", "0"))
                owner.request_bodies.append(self.rfile.read(content_length))
                owner.request_headers.append(
                    {name.casefold(): value for name, value in self.headers.items()}
                )
                if owner.redirect_url is not None:
                    self.send_response(302)
                    self.send_header("Location", owner.redirect_url)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(owner.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(owner.body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(owner.body)

            def log_message(self, format: str, *args: object) -> None:
                del format, args

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._scheme = "http"
        if certificate is not None:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(*certificate)
            self._server.socket = context.wrap_socket(self._server.socket, server_side=True)
            self._scheme = "https"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)
        return False

    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"{self._scheme}://{host}:{port}"

    def url(self, path: str = "/search") -> str:
        return self.base_url() + path


class SearxngHttpTransportRealChildTests(unittest.TestCase):
    def test_real_search_handler_returns_validated_sources_after_one_request(self) -> None:
        response = searxng_response(
            searxng_result("https://example.test/result", "Result", "Synthetic snippet")
        )
        payload = web_search_request(query="synthetic query", max_sources=1)
        with ResponseServer(body=json.dumps(response).encode("utf-8")) as server:
            context = ProviderOperationContext(settings={"base_url": server.base_url() + "/"})
            with capture_transport_processes() as processes:
                result = provider.handle_web_search(SimpleNamespace(payload=payload), context)
        validated = WebSearchResponse.from_payload(result)
        validate_web_search_response_for_request(WebSearchRequest.from_payload(payload), validated)
        self.assertEqual(result["answer"], "Result\nSynthetic snippet")
        self.assertEqual(
            list(result["sources"]), [{"url": "https://example.test/result", "title": "Result"}]
        )
        self.assertEqual(server.requests, ["/search"])
        self.assertEqual(server.request_bodies, [b"q=synthetic+query&format=json"])
        self.assertEqual(server.request_headers[0]["accept"], "application/json")
        self.assertEqual(
            server.request_headers[0]["content-type"], "application/x-www-form-urlencoded"
        )
        self.assertEqual(context.default_connection_requests, [provider.SEARXNG_CONNECTION_TYPE_ID])
        self.assertEqual(context.secret_requests, [])
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_handler_reports_disabled_json_output_as_access_denied(self) -> None:
        with ResponseServer(status=403, body=WERKZEUG_FORBIDDEN) as server:
            result = provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(settings={"base_url": server.base_url()}),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.ACCESS_DENIED)
        self.assertEqual(server.requests, ["/search"])

    def test_real_child_success_preserves_exact_body_and_headers(self) -> None:
        with ResponseServer(body=b'{"results":[]}') as server:
            url = server.url()
            with capture_transport_processes() as processes:
                result = transport.run_searxng_http_transport_process(
                    searxng_request(url), timeout=2
                )

        self.assertEqual(result, b'{"results":[]}')
        self.assertEqual(server.requests, ["/search"])
        self.assertEqual(server.request_bodies, [FORM_BODY])
        self.assertEqual(server.request_headers[0]["accept"], "application/json")
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_maps_status_without_reading_private_error_body(self) -> None:
        cases = (
            (400, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (405, "transport_failed"),
            (408, "timeout"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (502, "provider_unavailable"),
            (503, "provider_unavailable"),
            (504, "timeout"),
        )
        self.assertNotIn("error.read(", transport._HTTP_TRANSPORT_CHILD_PROGRAM)

        for status, expected_code in cases:
            private_body = f"private-status-{status}-marker".encode("ascii")
            with ResponseServer(status=status, body=private_body) as server:
                url = server.url()
                with (
                    self.subTest(status=status),
                    self.assertRaises(transport.SearxngHttpTransportError) as raised,
                ):
                    transport.run_searxng_http_transport_process(searxng_request(url), timeout=2)
            self.assertEqual(raised.exception.failure_code, expected_code)
            self.assertNotIn("marker", str(raised.exception))
            self.assertEqual(server.requests, ["/search"])

    def test_real_child_rejects_redirect_before_second_request(self) -> None:
        with (
            ResponseServer() as target,
            ResponseServer(redirect_url=target.url("/collect")) as origin,
        ):
            url = origin.url()
            with self.assertRaises(transport.SearxngHttpTransportError) as raised:
                transport.run_searxng_http_transport_process(searxng_request(url), timeout=2)

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(origin.requests, ["/search"])
        self.assertEqual(target.requests, [])

    def test_real_child_refuses_unadmitted_destination_without_parent_check(self) -> None:
        with ResponseServer(body=b'{"results":[]}') as server:
            url = server.url("/collect")
            with (
                patch.object(transport, "_require_searxng_url"),
                capture_transport_processes() as processes,
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(searxng_request(url), timeout=2)

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(server.requests, [])
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_bypasses_ambient_proxy(self) -> None:
        with (
            ResponseServer(body=b"proxy must not receive request") as proxy,
            ResponseServer(body=b'{"ok":true}') as target,
        ):
            target_url = target.url()
            proxy_url = proxy.base_url()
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
            with patch.dict(os.environ, proxy_environment):
                result = transport.run_searxng_http_transport_process(
                    searxng_request(target_url), timeout=2
                )

        self.assertEqual(result, b'{"ok":true}')
        self.assertEqual(target.requests, ["/search"])
        self.assertEqual(proxy.requests, [])

    def test_real_child_enforces_response_limit_and_reaps(self) -> None:
        with ResponseServer(body=b"12345") as server:
            url = server.url()
            with (
                capture_transport_processes() as processes,
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(
                    searxng_request(url), timeout=2, max_response_bytes=4
                )

        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_real_child_timeout_kills_reaps_and_disconnects_peer(self) -> None:
        server = RawHTTPStallServer()
        with server:
            url = server.url()
            with capture_transport_processes() as processes:
                started = monotonic()
                with self.assertRaises(transport.SearxngHttpTransportError) as raised:
                    transport.run_searxng_http_transport_process(searxng_request(url), timeout=0.2)
                elapsed = monotonic() - started
            self.assertEqual(raised.exception.failure_code, "timeout")
            self.assertGreaterEqual(elapsed, 0.15)
            self.assertLess(elapsed, 1.0)
            self.assertTrue(server.wait_for_request())
            self.assertTrue(server.wait_for_peer_disconnect())
        server.assert_clean()
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())


class SearxngHttpsRealChildTests(unittest.TestCase):
    def test_untrusted_certificate_stops_the_query_before_any_request(self) -> None:
        with (
            disposable_certificate() as certificate,
            ResponseServer(body=b'{"results":[]}', certificate=certificate) as server,
        ):
            url = server.url()
            self.assertTrue(url.startswith("https://127.0.0.1:"))
            with (
                certificate_environment(None),
                self.assertRaises(transport.SearxngHttpTransportError) as raised,
            ):
                transport.run_searxng_http_transport_process(searxng_request(url), timeout=5)

        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(server.requests, [])
        self.assertEqual(server.request_bodies, [])

    def test_trusted_certificate_carries_the_form_over_verified_tls(self) -> None:
        with (
            disposable_certificate() as certificate,
            ResponseServer(body=b'{"results":[]}', certificate=certificate) as server,
            certificate_environment(certificate[0]),
        ):
            result = transport.run_searxng_http_transport_process(
                searxng_request(server.url()), timeout=5
            )

        self.assertEqual(result, b'{"results":[]}')
        self.assertEqual(server.requests, ["/search"])
        self.assertEqual(server.request_bodies, [FORM_BODY])


HARD_CRASH_PARENT_PROGRAM = r"""
import importlib.util
import pathlib
import subprocess
import sys
import urllib.request

transport_path, loopback_url, pid_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("hard_crash_searxng_transport", transport_path)
if spec is None or spec.loader is None:
    raise SystemExit(2)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
request = urllib.request.Request(
    loopback_url,
    data=b"q=hard+crash&format=json",
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)
real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
module.run_searxng_http_transport_process(request, timeout=30)
"""


class SearxngHttpTransportParentDeathTests(unittest.TestCase):
    def test_transport_child_exits_when_parent_is_killed(self) -> None:
        transport_path = Path(transport.__file__).resolve()
        server = RawHTTPStallServer()
        with server, tempfile.TemporaryDirectory() as temporary_directory:
            url = server.url()
            pid_path = Path(temporary_directory) / "transport-child.pid"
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
                child_pid = None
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

    def _wait_for_child_pid(self, parent, path: Path) -> int:
        deadline = monotonic() + 3.0
        while monotonic() < deadline:
            try:
                return int(path.read_text(encoding="ascii"))
            except FileNotFoundError, ValueError:
                pass
            if parent.poll() is not None:
                stderr = parent.stderr.read().decode("utf-8", errors="replace")
                self.fail(f"hard-crash parent exited before transport spawn: {stderr}")
            sleep(0.02)
        self.fail("hard-crash parent did not publish transport child pid")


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


if __name__ == "__main__":
    unittest.main()
