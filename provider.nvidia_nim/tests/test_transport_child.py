"""Real transport children against loopback peers; a guard refuses other sockets."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import CHAT_URL, LOOPBACK_GUARD, MODELS_URL, loopback_nvidia_nim
from test_transport_parent import nvidia_nim_request, open_file_descriptor_count
from transport_test_peer import RawHTTPStallServer

from nvidia_nim_provider import transport

PRIVATE_MARKER = "child-private-response-marker"
SECRET = "not-a-real-credential"


@contextmanager
def children():
    launched = []
    real_popen = subprocess.Popen

    def launch(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        launched.append(process)
        return process

    with patch.object(transport.subprocess, "Popen", new=launch):
        yield launched


class Peer:
    def __init__(self, *, status=200, body=b"{}", redirect=None, headers=()):
        self.status, self.body, self.redirect, self.headers = status, body, redirect, headers
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.respond()

            def do_POST(self):
                self.respond()

            def respond(self):
                length = int(self.headers.get("Content-Length", "0"))
                owner.requests.append(
                    (self.command, self.path, dict(self.headers), self.rfile.read(length))
                )
                self.send_response(owner.status)
                if owner.redirect is not None:
                    self.send_header("Location", owner.redirect)
                for name, value in owner.headers:
                    self.send_header(name, value)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(owner.body)))
                self.end_headers()
                with suppress(BrokenPipeError, ConnectionResetError):
                    self.wfile.write(owner.body)

            def log_message(self, format, *args):
                del format, args

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)
        return False

    def url(self, path="/v1/chat/completions"):
        host, port = self._server.server_address
        return f"http://{host}:{port}{path}"


def outgoing(url, *, method="POST"):
    request = nvidia_nim_request(
        url, data=b'{"model":"m"}' if method == "POST" else None, method=method
    )
    request.headers["Authorization"] = "Bearer " + SECRET
    return request


@contextmanager
def wire_deadline_after_child_startup(launched):
    """Start the wire-stall clock once this real child is ready to read its frame."""
    with tempfile.TemporaryDirectory() as directory:
        ready = Path(directory) / "ready"
        entry = "raise SystemExit(main())"
        program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
        assert program.endswith(entry + "\n")
        program = program.removesuffix(entry + "\n") + (
            f"with open({str(ready)!r}, 'xb'):\n    pass\n" + entry + "\n"
        )
        child_index = len(launched)
        startup_deadline = monotonic() + 5
        wire_start = None

        def wire_elapsed():
            nonlocal wire_start
            if wire_start is None:
                if monotonic() >= startup_deadline:
                    raise AssertionError("NVIDIA fixture child did not finish startup")
                if len(launched) == child_index:
                    return 0.0
                child = launched[child_index]
                while not ready.exists():
                    if child.poll() is not None or monotonic() >= startup_deadline:
                        raise AssertionError("NVIDIA fixture child did not finish startup")
                    sleep(0.01)
                wire_start = monotonic()
            return monotonic() - wire_start

        with (
            patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", program),
            patch.object(transport, "monotonic", wire_elapsed),
        ):
            yield wire_elapsed


class RealChildTests(unittest.TestCase):
    def test_exact_body_and_scoped_key_travel_only_through_stdin(self):
        with (
            Peer(body=b'{"ok":true}') as peer,
            loopback_nvidia_nim(peer.url()),
            children() as launched,
        ):
            result = transport.run_nvidia_nim_http_transport_process(
                outgoing(peer.url()), timeout=3
            )
        self.assertEqual(
            result, transport.NvidiaNimHttpResponse(body=b'{"ok":true}', end_proven=True)
        )
        method, path, headers, body = peer.requests[0]
        self.assertEqual((method, path, body), ("POST", "/v1/chat/completions", b'{"model":"m"}'))
        self.assertEqual(headers["Authorization"], "Bearer " + SECRET)
        self.assertEqual(len(launched), 1)
        self.assertEqual(launched[0].args[:4], (sys.executable, "-I", "-B", "-c"))
        self.assertNotIn(SECRET, repr(launched[0].args))
        self.assertEqual(launched[0].returncode, 0)
        self.assertTrue(launched[0].stdin.closed and launched[0].stdout.closed)

    def test_models_get_uses_its_own_pinned_destination(self):
        with Peer(body=b'{"object":"list","data":[]}') as peer:
            chat, listing = peer.url(), peer.url("/v1/models")
            with loopback_nvidia_nim(chat, listing):
                self.assertEqual(
                    transport.run_nvidia_nim_http_transport_process(
                        outgoing(listing, method="GET"), timeout=3
                    ),
                    transport.NvidiaNimHttpResponse(body=peer.body, end_proven=True),
                )
        self.assertEqual(peer.requests[0][:2], ("GET", "/v1/models"))
        self.assertEqual(peer.requests[0][3], b"")

    def test_http_status_is_classified_without_body_headers_or_retry(self):
        cases = (
            (400, "request_rejected"),
            (409, "request_rejected"),
            (413, "request_rejected"),
            (422, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (402, "rate_or_quota_limited"),
            (429, "rate_or_quota_limited"),
            (498, "provider_failed"),
            (408, "timeout"),
            (504, "timeout"),
            (500, "provider_unavailable"),
            (502, "provider_unavailable"),
            (503, "provider_unavailable"),
            (424, "provider_failed"),
            (418, "provider_failed"),
        )
        limit_headers = (
            ("retry-after", "7"),
            ("x-ratelimit-remaining-requests", "0"),
            ("x-ratelimit-reset-tokens", "7.66s"),
        )
        for status, code in cases:
            body = json.dumps(
                {"error": {"message": PRIVATE_MARKER, "type": "invalid_request_error"}}
            )
            with (
                Peer(status=status, body=body.encode(), headers=limit_headers) as peer,
                self.subTest(status=status),
                loopback_nvidia_nim(peer.url()),
                self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
            ):
                transport.run_nvidia_nim_http_transport_process(outgoing(peer.url()), timeout=3)
            self.assertEqual(raised.exception.failure_code, code)
            for hidden in (PRIVATE_MARKER, "7.66s", "retry", str(status), peer.url()):
                self.assertNotIn(hidden, str(raised.exception))
            self.assertEqual(len(peer.requests), 1)

    def test_a_400_is_request_rejected_whatever_its_body_says(self):
        # NVIDIA documents no failed-generation shape; no body is interpreted.
        refused = {
            "message": PRIVATE_MARKER,
            "type": "invalid_request_error",
            "failed_generation": PRIVATE_MARKER,
            "code": "tool_use_failed",
        }
        for raw in (json.dumps({"error": refused}).encode(), b"<html>" + PRIVATE_MARKER.encode()):
            with (
                Peer(status=400, body=raw) as peer,
                self.subTest(raw=raw[:20]),
                loopback_nvidia_nim(peer.url()),
                self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
            ):
                transport.run_nvidia_nim_http_transport_process(outgoing(peer.url()), timeout=3)
            self.assertIs(type(raised.exception), transport.NvidiaNimHttpTransportError)
            self.assertEqual(raised.exception.failure_code, "request_rejected")
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertEqual(len(peer.requests), 1)

    def test_a_success_status_other_than_200_carries_no_result(self):
        # NVIDIA documents 202 as "result is pending", to be polled by request ID.
        # This plugin never polls, so the outcome is unknown, like a timeout.
        for status, code in ((201, "provider_failed"), (202, "timeout"), (203, "provider_failed")):
            with (
                Peer(
                    status=status,
                    body=b'{"choices":[]}',
                    headers=(("NVCF-REQID", "3fa85f64-5717-4562-b3fc-2c963f66afa6"),),
                ) as peer,
                self.subTest(status=status),
                loopback_nvidia_nim(peer.url()),
                self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
            ):
                transport.run_nvidia_nim_http_transport_process(outgoing(peer.url()), timeout=3)
            self.assertEqual(raised.exception.failure_code, code)
            self.assertNotIn("3fa85f64", str(raised.exception))
            self.assertEqual(len(peer.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            Peer() as target,
            Peer(status=307, redirect=target.url()) as origin,
            loopback_nvidia_nim(origin.url()),
            self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
        ):
            transport.run_nvidia_nim_http_transport_process(outgoing(origin.url()), timeout=3)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual((len(origin.requests), target.requests), (1, []))

    def test_oversized_body_is_refused(self):
        with (
            Peer(body=b"x" * 65) as peer,
            loopback_nvidia_nim(peer.url()),
            self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
        ):
            transport.run_nvidia_nim_http_transport_process(
                outgoing(peer.url()), timeout=3, max_response_bytes=64
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_child_pins_and_method_pairs_are_independent_of_the_parent(self):
        with Peer() as peer:
            url = peer.url()
            for allowed, request in (
                ({url: "POST"}, outgoing(url)),
                ({CHAT_URL: "GET"}, outgoing(CHAT_URL, method="GET")),
            ):
                with (
                    self.subTest(allowed=allowed),
                    patch.object(transport, "_ALLOWED_REQUESTS", allowed),
                    patch.object(
                        transport,
                        "_HTTP_TRANSPORT_CHILD_PROGRAM",
                        LOOPBACK_GUARD + transport._HTTP_TRANSPORT_CHILD_PROGRAM,
                    ),
                    children() as launched,
                    self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
                ):
                    transport.run_nvidia_nim_http_transport_process(request, timeout=3)
                self.assertEqual(raised.exception.failure_code, "transport_failed")
                self.assertEqual(len(launched), 1)
                self.assertIsNotNone(launched[0].poll())
        self.assertEqual(peer.requests, [])

    def test_ambient_proxy_environment_is_ignored(self):
        with Peer(body=b"{}") as target, Peer(body=b"proxy") as proxy:
            proxy_url = proxy.url("/").removesuffix("/")
            environment = {
                name: proxy_url
                for name in (
                    "ALL_PROXY",
                    "HTTP_PROXY",
                    "HTTPS_PROXY",
                    "all_proxy",
                    "http_proxy",
                    "https_proxy",
                )
            }
            environment |= {"NO_PROXY": "", "no_proxy": ""}
            with patch.dict(os.environ, environment), loopback_nvidia_nim(target.url()):
                self.assertEqual(
                    transport.run_nvidia_nim_http_transport_process(
                        outgoing(target.url()), timeout=3
                    ),
                    transport.NvidiaNimHttpResponse(body=b"{}", end_proven=True),
                )
        self.assertEqual((len(target.requests), proxy.requests), (1, []))

    def test_deadline_before_dispatch_sends_nothing_and_reaps_child(self):
        server = RawHTTPStallServer("accepted_no_headers")
        before = open_file_descriptor_count()
        with server, children() as launched:
            url = server.url("/v1/chat/completions")
            with loopback_nvidia_nim(url):
                # Hold the real child before HTTP. Acquiring and starting it still
                # consumes the same wall-clock budget as sending the request.
                hook = "def perform(payload):\n"
                program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
                self.assertEqual(program.count(hook), 1)
                with (
                    patch.object(
                        transport,
                        "_HTTP_TRANSPORT_CHILD_PROGRAM",
                        program.replace(hook, hook + "    threading.Event().wait()\n"),
                    ),
                    self.assertRaises(transport.NvidiaNimHttpTransportError) as raised,
                ):
                    started = monotonic()
                    transport.run_nvidia_nim_http_transport_process(outgoing(url), timeout=0.6)
                elapsed = monotonic() - started
            self.assertEqual(raised.exception.failure_code, "timeout")
            self.assertGreaterEqual(elapsed, 0.45)
            self.assertLess(elapsed, 1.4)
            self.assertEqual(len(launched), 1)
            self.assertIsNotNone(launched[0].returncode)
            self.assertFalse(server.request_received.is_set())
        server.assert_clean()
        after = open_file_descriptor_count()
        if before is not None and after is not None:
            self.assertLessEqual(after, before)

    def test_one_absolute_deadline_and_every_child_is_reaped(self):
        before = open_file_descriptor_count()
        scenarios = ("accepted_no_headers", "slow_headers", "slow_body")
        with children() as launched:
            for scenario in scenarios:
                server = RawHTTPStallServer(scenario)
                with self.subTest(scenario=scenario), server:
                    url = server.url("/v1/chat/completions")
                    with (
                        loopback_nvidia_nim(url),
                        wire_deadline_after_child_startup(launched) as wire_elapsed,
                    ):
                        with self.assertRaises(transport.NvidiaNimHttpTransportError) as raised:
                            transport.run_nvidia_nim_http_transport_process(
                                outgoing(url), timeout=0.6
                            )
                        elapsed = wire_elapsed()
                    self.assertEqual(raised.exception.failure_code, "timeout")
                    self.assertGreaterEqual(elapsed, 0.45)
                    self.assertLess(elapsed, 1.4)
                    self.assertTrue(server.wait_for_request())
                    self.assertTrue(server.wait_for_peer_disconnect())
                server.assert_clean()
        self.assertEqual(len(launched), len(scenarios))
        self.assertTrue(all(process.returncode is not None for process in launched))
        after = open_file_descriptor_count()
        if before is not None and after is not None:
            self.assertLessEqual(after, before)

    def test_child_builds_a_proxy_free_redirect_rejecting_opener(self):
        namespace = {}
        exec(
            transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n"),
            namespace,
        )
        handlers = []

        class Response:
            served = False
            status = 200
            # The declared Content-Length was reached.
            length = 0

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read1(self, amount):
                del amount
                if self.served:
                    return b""
                self.served = True
                return b"{}"

        class Opener:
            def open(self, request, *, timeout):
                del request, timeout
                return Response()

        def build_opener(*items):
            handlers.extend(items)
            return Opener()

        with patch("urllib.request.build_opener", side_effect=build_opener):
            status, body = namespace["perform"](
                {
                    "url": CHAT_URL,
                    "method": "POST",
                    "headers": {},
                    "body_present": True,
                    "body_base64": base64.b64encode(b"{}").decode("ascii"),
                    "timeout_seconds": 1,
                    "max_response_bytes": 8,
                }
            )
        self.assertEqual((status, body), (namespace["SUCCESS"], b"{}"))
        self.assertIsInstance(handlers[0], urllib.request.ProxyHandler)
        self.assertEqual(handlers[0].proxies, {})
        self.assertEqual(type(handlers[1]).__name__, "RejectRedirects")
        for url, method in ((MODELS_URL, "POST"), (CHAT_URL, "GET"), (CHAT_URL + "/", "POST")):
            with self.subTest(url=url, method=method), self.assertRaises(ValueError):
                namespace["require_request"](url, method)

    def test_child_reads_at_most_one_byte_past_the_response_limit(self):
        namespace = {}
        exec(
            transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n"),
            namespace,
        )
        chunk = namespace["READ_CHUNK_BYTES"]

        class Response:
            def __init__(self, size):
                self.left, self.taken = size, 0

            def read1(self, amount):
                data = b"x" * min(amount, self.left)
                self.left -= len(data)
                self.taken += len(data)
                return data

        for limit in (1, 64, chunk - 1, chunk, chunk + 1, 3 * chunk):
            # Far more than the limit is on offer; the child takes one byte past it.
            response = Response(4 * chunk + 2 * limit)
            with self.subTest(limit=limit):
                with self.assertRaises(namespace["BodyOversized"]):
                    namespace["read_body"](response, limit)
                self.assertEqual(response.taken, limit + 1)
        exact = Response(64)
        # No declared length and no chunked framing: only the close ended it.
        self.assertEqual(
            namespace["read_body"](exact, 64), (namespace["SUCCESS_AT_CLOSE"], b"x" * 64)
        )
        self.assertEqual(exact.taken, 64)


HARD_CRASH_PARENT_PROGRAM = r"""
import importlib.util
import pathlib
import subprocess
import sys
import urllib.request

transport_path, url, pid_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("hard_crash_transport", transport_path)
module = importlib.util.module_from_spec(spec)
# The import system registers a module before running it; do the same.
sys.modules[spec.name] = module
spec.loader.exec_module(module)
original = "https://integrate.api.nvidia.com/v1/chat/completions"
module._ALLOWED_REQUESTS = {url: "POST"}
module._HTTP_TRANSPORT_CHILD_PROGRAM = module._HTTP_TRANSPORT_CHILD_PROGRAM.replace(original, url)
request = urllib.request.Request(url, data=b"{}", headers={"Authorization": "Bearer x"}, method="POST")
real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
module.run_nvidia_nim_http_transport_process(request, timeout=30)
"""


def pid_exited(process_id):
    try:
        state = Path(f"/proc/{process_id}/stat").read_text().split(") ", 1)[1][0]
        if state == "Z":
            # An unreaped orphan in a container whose test runner is PID 1.
            return True
    except OSError, IndexError:
        pass
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


@unittest.skipIf(os.name == "nt", "POSIX parent-death custody check")
class ParentDeathTests(unittest.TestCase):
    def test_transport_child_exits_when_its_parent_is_killed(self):
        transport_path = Path(transport.__file__).resolve()
        server = RawHTTPStallServer("accepted_no_headers")
        with server, tempfile.TemporaryDirectory() as directory:
            url = server.url("/v1/chat/completions")
            pid_path = Path(directory) / "child.pid"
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
                command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
            ) as parent:
                child = None
                try:
                    deadline = monotonic() + 5
                    while child is None and monotonic() < deadline:
                        try:
                            child = int(pid_path.read_text(encoding="ascii"))
                        except FileNotFoundError, ValueError:
                            if parent.poll() is not None:
                                self.fail(
                                    "parent exited before spawning: "
                                    + parent.stderr.read().decode(errors="replace")
                                )
                            sleep(0.02)
                    self.assertIsNotNone(child)
                    self.assertTrue(server.wait_for_request(5))
                    parent.kill()
                    parent.wait(timeout=2)
                    self.assertTrue(server.wait_for_peer_disconnect(5))
                    deadline = monotonic() + 5
                    while not pid_exited(child) and monotonic() < deadline:
                        sleep(0.02)
                    self.assertTrue(pid_exited(child))
                finally:
                    if parent.poll() is None:
                        parent.kill()
                        parent.wait(timeout=2)
                    if child is not None and not pid_exited(child):
                        os.kill(child, 9)
        server.assert_clean()


class WindowsChildTests(unittest.TestCase):
    def namespace(self):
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
        namespace = self.namespace()
        crt = SimpleNamespace(open_osfhandle=Mock(return_value=17))
        with patch.dict("sys.modules", {"msvcrt": crt}):
            self.assertEqual(namespace["custody_descriptor"]("123456"), 17)
            for value in ("0", "-1", "not-a-handle"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    namespace["custody_descriptor"](value)
        crt.open_osfhandle.assert_called_once_with(123456, 0x8000 | 0x80)

    def test_windows_adoption_failure_never_reads_credentials_or_starts_request(self):
        for adoption in (OSError("invalid native handle"), 1):
            namespace = self.namespace()
            crt = SimpleNamespace(open_osfhandle=Mock())
            if isinstance(adoption, BaseException):
                crt.open_osfhandle.side_effect = adoption
            else:
                crt.open_osfhandle.return_value = adoption
            namespace["sys"] = SimpleNamespace(argv=["child", "123456"])
            namespace["threading"] = SimpleNamespace(Thread=Mock())
            for name in ("read_input", "perform", "write_frame"):
                namespace[name] = Mock()
            with self.subTest(adoption=adoption), patch.dict("sys.modules", {"msvcrt": crt}):
                self.assertEqual(namespace["main"](), 0)
            namespace["read_input"].assert_not_called()
            namespace["perform"].assert_not_called()
            namespace["write_frame"].assert_called_once_with(namespace["NETWORK_FAILURE"], b"")


if __name__ == "__main__":
    unittest.main()
