"""Owned-process HTTP custody; only disposable loopback servers are contacted."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from mistral_provider import transport

PRIVATE_MARKER = "synthetic-private-transport-marker"
PRODUCTION = {
    "https://api.mistral.ai/v1/chat/completions",
    "https://api.mistral.ai/v1/embeddings",
    "https://api.mistral.ai/v1/models",
}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *, status=200, body=b'{"ok":true}', redirect=None, slow=False, stall=False):
        self.status, self.body, self.redirect = status, body, redirect
        self.slow, self.stall = slow, stall
        self.stop = threading.Event()
        self.received = threading.Event()
        self.requests = []
        super().__init__(("127.0.0.1", 0), Handler)

    def url(self, path="/v1/chat/completions"):
        return f"http://127.0.0.1:{self.server_address[1]}{path}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append((self.command, self.path, dict(self.headers), body))
        self.server.received.set()
        if self.server.stall:
            self.server.stop.wait(10)
            return
        self.send_response(self.server.status)
        if self.server.redirect:
            self.send_header("Location", self.server.redirect)
        else:
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(self.server.body)))
        self.end_headers()
        try:
            if self.server.slow:
                for value in self.server.body:
                    self.wfile.write(bytes((value,)))
                    self.wfile.flush()
                    if self.server.stop.wait(0.07):
                        break
            else:
                self.wfile.write(self.server.body)
        except OSError:
            pass

    def log_message(self, format, *args):
        pass


@contextmanager
def server(**options):
    instance = Server(**options)
    worker = threading.Thread(
        target=lambda: instance.serve_forever(poll_interval=0.02), daemon=True
    )
    worker.start()
    try:
        yield instance
    finally:
        instance.stop.set()
        instance.shutdown()
        instance.server_close()
        worker.join(timeout=2)


@contextmanager
def pinned(*urls):
    # Loopback authority exists only inside this disposable test: both the parent
    # and the child copy of the allowlist name exactly these URLs.
    allowed = frozenset(urls)
    with (
        patch.object(transport, "_ALLOWED_URLS", allowed),
        patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", transport._child_program(allowed)),
    ):
        yield


def request(url, *, body=b'{"messages":[]}', method=None):
    return urllib.request.Request(
        url,
        data=body,
        headers={"Authorization": f"Bearer {PRIVATE_MARKER}", "Content-Type": "application/json"},
        method=method or ("POST" if body is not None else "GET"),
    )


@contextmanager
def processes():
    launched = []
    real_popen = subprocess.Popen

    def spawn(*args, **kwargs):
        result = real_popen(*args, **kwargs)
        launched.append(result)
        return result

    with patch.object(transport.subprocess, "Popen", new=spawn):
        yield launched


class AllowlistTests(unittest.TestCase):
    def test_production_destinations_are_exactly_the_global_https_endpoints(self):
        self.assertEqual(transport._ALLOWED_URLS, PRODUCTION)
        program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
        for url in PRODUCTION:
            self.assertEqual(program.count(repr(url)), 1)
        for absent in ("__ALLOWED_URLS__", "http://", "api.eu.mistral.ai", "api.us.mistral.ai"):
            self.assertNotIn(absent, program)

    def test_unlisted_destinations_methods_bodies_and_limits_fail_before_spawning(self):
        with patch.object(transport, "_spawn_transport_process") as spawn:
            for url in (
                "http://api.mistral.ai/v1/chat/completions",
                "https://api.eu.mistral.ai/v1/chat/completions",
                "https://api.us.mistral.ai/v1/models",
                "https://api.mistral.ai/openai/v1/chat/completions",
                "https://api.mistral.ai/v1/models/mistral-small-latest",
                "https://api.mistral.ai/v1/models?model=private",
                "https://api.mistral.ai/v1/chat/completions/",
                "https://user:key@api.mistral.ai/v1/models",
                "https://API.MISTRAL.AI/v1/models",
                "https://api.mistral.ai:443/v1/models",
                "https://api.mistral.ai/v1/files",
                "https://api.mistral.ai/v1/models#fragment",
            ):
                with (
                    self.subTest(url=url),
                    self.assertRaises(transport.MistralHttpTransportError) as raised,
                ):
                    transport.run_mistral_http_transport_process(request(url), timeout=2)
                self.assertEqual(raised.exception.failure_code, "transport_failed")
            allowed = "https://api.mistral.ai/v1/chat/completions"
            for case in (
                {"max_response_bytes": 0},
                {"max_response_bytes": True},
                {"max_response_bytes": transport.HTTP_MAX_RESPONSE_BYTES + 1},
            ):
                with (
                    self.subTest(case=case),
                    self.assertRaises(transport.MistralHttpTransportError),
                ):
                    transport.run_mistral_http_transport_process(
                        request(allowed), timeout=2, **case
                    )
            for outgoing in (
                request(allowed, method="PUT"),
                request(allowed, method="DELETE"),
                request(allowed, body=None, method="POST"),
                request("https://api.mistral.ai/v1/models", body=b"{}", method="GET"),
            ):
                with (
                    self.subTest(method=outgoing.get_method()),
                    self.assertRaises(transport.MistralHttpTransportError),
                ):
                    transport.run_mistral_http_transport_process(outgoing, timeout=2)
            for timeout in (0, -1, float("nan"), True, "2"):
                with (
                    self.subTest(timeout=timeout),
                    self.assertRaises(transport.MistralHttpTransportError),
                ):
                    transport.run_mistral_http_transport_process(request(allowed), timeout=timeout)
            spawn.assert_not_called()

    def test_oversized_input_is_rejected_before_process_or_request(self):
        with (
            patch.object(transport, "_HTTP_TRANSPORT_MAX_INPUT_BYTES", 128),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.MistralHttpTransportError),
        ):
            transport.run_mistral_http_transport_process(
                request("https://api.mistral.ai/v1/chat/completions", body=b"x" * 256), timeout=1
            )
        spawn.assert_not_called()

    def test_framed_output_rejects_unknown_status_mismatched_size_and_error_body(self):
        for status, size, body in (
            (b"S", 2, b"a"),
            (b"?", 0, b""),
            (b"A", 1, b"x"),
            (b"I", 0, b""),
        ):
            with (
                self.subTest(status=status),
                self.assertRaises(transport.MistralHttpTransportError),
            ):
                transport._parse_output(
                    transport._HTTP_TRANSPORT_FRAME_HEADER.pack(status, size) + body,
                    max_response_bytes=64,
                )


class LoopbackTransportTests(unittest.TestCase):
    def test_body_and_scoped_auth_travel_without_a_command_line_secret(self):
        with server() as target, pinned(target.url()), processes() as children:
            result = transport.run_mistral_http_transport_process(request(target.url()), timeout=2)
        self.assertEqual(result, b'{"ok":true}')
        self.assertEqual(len(target.requests), 1)
        method, path, headers, body = target.requests[0]
        self.assertEqual((method, path, body), ("POST", "/v1/chat/completions", b'{"messages":[]}'))
        self.assertEqual(headers["Authorization"], f"Bearer {PRIVATE_MARKER}")
        self.assertEqual(len(children), 1)
        self.assertNotIn(PRIVATE_MARKER, repr(children[0].args))
        self.assertEqual(children[0].returncode, 0)
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_get_and_streaming_results_are_bounded_and_close_pipes(self):
        with (
            server() as target,
            pinned(target.url(), target.url("/v1/models")),
            processes() as children,
        ):
            self.assertEqual(
                transport.run_mistral_http_transport_process(
                    request(target.url("/v1/models"), body=None), timeout=2
                ),
                target.body,
            )
            chunks = []
            self.assertEqual(
                transport.run_mistral_http_transport_process(
                    request(target.url()), timeout=2, on_chunk=chunks.append
                ),
                target.body,
            )
        self.assertEqual(b"".join(chunks), target.body)
        self.assertTrue(all(child.stdout.closed and child.stdin.closed for child in children))

    def test_environment_proxies_are_not_used(self):
        names = ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
        with (
            server() as proxy,
            server() as target,
            pinned(target.url()),
            patch.dict(
                os.environ,
                {name: proxy.url() for name in names} | {"NO_PROXY": "", "no_proxy": ""},
            ),
        ):
            self.assertEqual(
                transport.run_mistral_http_transport_process(request(target.url()), timeout=2),
                target.body,
            )
        self.assertEqual(proxy.requests, [])
        self.assertEqual(len(target.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            server() as target,
            server(status=307, redirect=target.url()) as origin,
            pinned(origin.url(), target.url()),
            self.assertRaises(transport.MistralHttpTransportError) as raised,
        ):
            transport.run_mistral_http_transport_process(request(origin.url()), timeout=2)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(target.requests, [])
        self.assertEqual(len(origin.requests), 1)

    def test_http_failures_are_typed_without_private_body_or_url(self):
        for status, code in (
            (400, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (408, "timeout"),
            (409, "request_rejected"),
            (413, "request_rejected"),
            (418, "provider_failed"),
            (422, "request_rejected"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (503, "provider_unavailable"),
            (504, "timeout"),
        ):
            with (
                self.subTest(status=status),
                server(status=status, body=PRIVATE_MARKER.encode()) as target,
                pinned(target.url()),
                self.assertRaises(transport.MistralHttpTransportError) as raised,
            ):
                transport.run_mistral_http_transport_process(request(target.url()), timeout=2)
            self.assertEqual(raised.exception.failure_code, code)
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertNotIn(target.url(), str(raised.exception))

    def test_trickling_response_cannot_extend_the_absolute_deadline(self):
        with (
            server(body=b"x" * 50, slow=True) as target,
            pinned(target.url()),
            processes() as children,
        ):
            start = monotonic()
            with self.assertRaises(transport.MistralHttpTransportError) as raised:
                transport.run_mistral_http_transport_process(request(target.url()), timeout=0.35)
            elapsed = monotonic() - start
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertLess(elapsed, 1.2)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_response_limit_stops_an_oversized_body(self):
        with (
            server(body=b"x" * 65) as target,
            pinned(target.url()),
            self.assertRaises(transport.MistralHttpTransportError) as raised,
        ):
            transport.run_mistral_http_transport_process(
                request(target.url()), timeout=2, max_response_bytes=64
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_child_allowlist_is_independent_of_the_parent_allowlist(self):
        # Only the parent copy is widened; the child keeps the production list.
        with (
            server() as target,
            processes() as children,
            patch.object(transport, "_ALLOWED_URLS", frozenset((target.url(),))),
            self.assertRaises(transport.MistralHttpTransportError) as raised,
        ):
            transport.run_mistral_http_transport_process(request(target.url()), timeout=2)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(target.requests, [])
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())

    def test_delayed_acquisition_retains_custody_of_an_abandoned_child(self):
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        children = []
        original_spawn = transport._spawn_transport_process
        original_reap = transport._kill_and_reap

        def delayed_spawn(descriptor):
            entered.set()
            if not release.wait(2):
                raise AssertionError("spawn test did not release its worker")
            child = original_spawn(descriptor)
            children.append(child)
            return child

        def record_reap(child):
            original_reap(child)
            finished.set()

        url = "https://api.mistral.ai/v1/chat/completions"
        with (
            patch.object(transport, "_spawn_transport_process", new=delayed_spawn),
            patch.object(transport, "_kill_and_reap", new=record_reap),
        ):
            try:
                with self.assertRaises(transport.MistralHttpTransportError) as raised:
                    transport.run_mistral_http_transport_process(request(url), timeout=0.1)
                self.assertEqual(raised.exception.failure_code, "timeout")
                self.assertTrue(entered.is_set())
            finally:
                release.set()
                self.assertTrue(finished.wait(2))
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)


HARD_CRASH_PARENT = r"""
import importlib.util
import os
import sys
import urllib.request

path, url, pid_path = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("mistral_transport_under_test", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
allowed = frozenset((url,))
module._ALLOWED_URLS = allowed
module._HTTP_TRANSPORT_CHILD_PROGRAM = module._child_program(allowed)
original = module.subprocess.Popen

def launch(*args, **kwargs):
    process = original(*args, **kwargs)
    with open(pid_path + ".tmp", "w", encoding="ascii") as handle:
        handle.write(str(process.pid))
    os.replace(pid_path + ".tmp", pid_path)
    return process

module.subprocess.Popen = launch
module.run_mistral_http_transport_process(
    urllib.request.Request(url, data=b"{}", method="POST"), timeout=30
)
"""


def alive(process_id):
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        # An exited orphan stays a zombie until its new parent reaps it; in a
        # container the test runner may be that parent. Linux exposes the state.
        stat = Path(f"/proc/{process_id}/stat").read_text(encoding="ascii")
        return stat.rsplit(")", 1)[1].split()[0] != "Z"
    except OSError, IndexError:
        return True


@unittest.skipIf(os.name == "nt", "POSIX process inspection")
class ParentDeathTests(unittest.TestCase):
    def test_child_exits_when_its_parent_is_killed(self):
        with server(stall=True) as target, tempfile.TemporaryDirectory() as folder:
            pid_path = Path(folder) / "child.pid"
            parent = subprocess.Popen(
                (
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    HARD_CRASH_PARENT,
                    transport.__file__,
                    target.url(),
                    str(pid_path),
                ),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            child = None
            try:
                deadline = monotonic() + 5
                while child is None and monotonic() < deadline and parent.poll() is None:
                    if pid_path.exists():
                        child = int(pid_path.read_text(encoding="ascii"))
                    else:
                        sleep(0.02)
                self.assertIsNotNone(child, "the parent did not start a transport child")
                self.assertTrue(target.received.wait(5))
                parent.kill()
                parent.wait(timeout=5)
                deadline = monotonic() + 5
                while alive(child) and monotonic() < deadline:
                    sleep(0.02)
                self.assertFalse(alive(child))
            finally:
                if parent.poll() is None:
                    parent.kill()
                    parent.wait(timeout=5)
                if child is not None and alive(child):
                    os.kill(child, signal.SIGKILL)


if __name__ == "__main__":
    unittest.main()
