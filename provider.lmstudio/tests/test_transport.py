from __future__ import annotations

import os
import subprocess
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from unittest.mock import patch

from lmstudio_provider import transport

PRIVATE_MARKER = "synthetic-private-transport-marker"


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *, status=200, body=b'{"ok":true}', redirect=None, slow=False):
        self.status = status
        self.body = body
        self.redirect = redirect
        self.slow = slow
        self.stop = threading.Event()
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


def request(url, *, body=b'{"messages":[]}'):
    return urllib.request.Request(
        url,
        data=body,
        headers={"Authorization": f"Bearer {PRIVATE_MARKER}", "Content-Type": "application/json"},
        method="POST" if body is not None else "GET",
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


class TransportTests(unittest.TestCase):
    def test_local_http_preserves_body_and_scoped_auth_without_command_line_secret(self):
        with server() as target, processes() as children:
            result = transport.run_lmstudio_http_transport_process(request(target.url()), timeout=2)
        self.assertEqual(result, b'{"ok":true}')
        self.assertEqual(len(target.requests), 1)
        method, path, headers, body = target.requests[0]
        self.assertEqual((method, path, body), ("POST", "/v1/chat/completions", b'{"messages":[]}'))
        self.assertEqual(headers["Authorization"], f"Bearer {PRIVATE_MARKER}")
        self.assertEqual(len(children), 1)
        self.assertNotIn(PRIVATE_MARKER, repr(children[0].args))
        self.assertEqual(children[0].returncode, 0)
        self.assertTrue(children[0].stdin.closed)
        self.assertTrue(children[0].stdout.closed)

    def test_models_get_and_streaming_result_are_bounded_and_close_pipes(self):
        with server() as target, processes() as children:
            self.assertEqual(
                transport.run_lmstudio_http_transport_process(
                    request(target.url("/api/v1/models"), body=None), timeout=2
                ),
                target.body,
            )
            chunks = []
            self.assertEqual(
                transport.run_lmstudio_http_transport_process(
                    request(target.url()), timeout=2, on_chunk=chunks.append
                ),
                target.body,
            )
        self.assertEqual(b"".join(chunks), target.body)
        self.assertTrue(all(child.stdout.closed and child.stdin.closed for child in children))

    def test_environment_proxies_are_not_used(self):
        with (
            server() as proxy,
            server() as target,
            patch.dict(
                os.environ,
                {
                    "HTTP_PROXY": proxy.url(),
                    "http_proxy": proxy.url(),
                    "ALL_PROXY": proxy.url(),
                    "all_proxy": proxy.url(),
                    "NO_PROXY": "",
                    "no_proxy": "",
                },
            ),
        ):
            self.assertEqual(
                transport.run_lmstudio_http_transport_process(request(target.url()), timeout=2),
                target.body,
            )
        self.assertEqual(proxy.requests, [])
        self.assertEqual(len(target.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            server() as target,
            server(status=307, redirect=target.url()) as origin,
            self.assertRaises(transport.LmStudioHttpTransportError) as raised,
        ):
            transport.run_lmstudio_http_transport_process(request(origin.url()), timeout=2)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(target.requests, [])
        self.assertEqual(len(origin.requests), 1)

    def test_http_failure_is_typed_without_private_response_or_url(self):
        for status, code in (
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (422, "request_rejected"),
        ):
            with (
                self.subTest(status=status),
                server(status=status, body=PRIVATE_MARKER.encode()) as target,
                self.assertRaises(transport.LmStudioHttpTransportError) as raised,
            ):
                transport.run_lmstudio_http_transport_process(request(target.url()), timeout=2)
            self.assertEqual(raised.exception.failure_code, code)
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertNotIn(target.url(), str(raised.exception))

    def test_trickling_response_cannot_extend_absolute_deadline_and_child_is_reaped(self):
        with server(body=b"x" * 50, slow=True) as target, processes() as children:
            start = monotonic()
            with self.assertRaises(transport.LmStudioHttpTransportError) as raised:
                transport.run_lmstudio_http_transport_process(request(target.url()), timeout=0.35)
            elapsed = monotonic() - start
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertLess(elapsed, 1.2)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_response_limit_stops_oversized_body(self):
        with (
            server(body=b"x" * 65) as target,
            self.assertRaises(transport.LmStudioHttpTransportError) as raised,
        ):
            transport.run_lmstudio_http_transport_process(
                request(target.url()), timeout=2, max_response_bytes=64
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_invalid_urls_and_limits_are_rejected_before_spawning(self):
        chat = "/v1/chat/completions"
        invalid_urls = (
            "http://example.com:1234" + chat,
            "http://192.168.1.20:1234" + chat,
            "http://localhost:1234" + chat,
            "http://127.0.0.1:1234/other",
            "https://127.0.0.1:1234" + chat,
            "http://user:password@127.0.0.1:1234" + chat,
            "http://127.0.0.1:1234" + chat + "?secret=private",
            "http://127.0.0.1" + chat,
            "http://127.0.0.1:0" + chat,
            "http://127.0.0.1:1234" + chat + "#private",
        )
        with patch.object(transport, "_spawn_transport_process") as spawn:
            for url in invalid_urls:
                with self.subTest(url=url), self.assertRaises(transport.LmStudioHttpTransportError):
                    transport.run_lmstudio_http_transport_process(request(url), timeout=2)
            for limit in (0, True, transport.HTTP_MAX_RESPONSE_BYTES + 1):
                with (
                    self.subTest(limit=limit),
                    self.assertRaises(transport.LmStudioHttpTransportError),
                ):
                    transport.run_lmstudio_http_transport_process(
                        request("http://127.0.0.1:1234" + chat),
                        timeout=2,
                        max_response_bytes=limit,
                    )
            spawn.assert_not_called()

    def test_each_route_has_one_method_and_model_management_is_unreachable(self):
        base = "http://127.0.0.1:1234"
        refused = (
            ("GET", "/v1/chat/completions"),
            ("GET", "/v1/embeddings"),
            ("POST", "/api/v1/models"),
            ("POST", "/api/v1/models/load"),
            ("POST", "/api/v1/models/unload"),
            ("POST", "/api/v1/models/download"),
            ("GET", "/api/v1/models/download/status"),
            ("GET", "/v1/models"),
            ("POST", "/api/v1/chat"),
            ("POST", "/v1/responses"),
            ("POST", "/v1/completions"),
        )
        namespace = {}
        program = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace("raise SystemExit(main())", "")
        exec(compile(program, "transport_child", "exec"), namespace)
        with patch.object(transport, "_spawn_transport_process") as spawn:
            for method, path in refused:
                body = None if method == "GET" else b"{}"
                with self.subTest(method=method, path=path):
                    with self.assertRaises(transport.LmStudioHttpTransportError):
                        transport.run_lmstudio_http_transport_process(
                            request(base + path, body=body), timeout=2
                        )
                    with self.assertRaises(ValueError):
                        namespace["require_url"](base + path, method)
            spawn.assert_not_called()
        for method, path in (
            ("GET", "/api/v1/models"),
            ("POST", "/v1/chat/completions"),
            ("POST", "/v1/embeddings"),
        ):
            namespace["require_url"](base + path, method)

    def test_framed_output_rejects_unknown_status_mismatched_size_and_error_body(self):
        for status, size, body in ((b"S", 2, b"a"), (b"?", 0, b""), (b"A", 1, b"x")):
            with (
                self.subTest(status=status),
                self.assertRaises(transport.LmStudioHttpTransportError),
            ):
                transport._parse_output(
                    transport._HTTP_TRANSPORT_FRAME_HEADER.pack(status, size) + body,
                    max_response_bytes=64,
                )

    def test_oversized_input_is_rejected_before_process_or_request(self):
        with (
            patch.object(transport, "_HTTP_TRANSPORT_MAX_INPUT_BYTES", 128),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.LmStudioHttpTransportError),
        ):
            transport.run_lmstudio_http_transport_process(
                request("http://127.0.0.1:1234/v1/chat/completions", body=b"x" * 256),
                timeout=1,
            )
        spawn.assert_not_called()

    def test_delayed_process_acquisition_retains_custody_of_abandoned_child(self):
        entered = threading.Event()
        release = threading.Event()
        finished = threading.Event()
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

        with (
            patch.object(transport, "_spawn_transport_process", new=delayed_spawn),
            patch.object(transport, "_kill_and_reap", new=record_reap),
        ):
            try:
                with self.assertRaises(transport.LmStudioHttpTransportError) as raised:
                    transport.run_lmstudio_http_transport_process(
                        request("http://127.0.0.1:1234/v1/chat/completions"), timeout=0.1
                    )
                self.assertEqual(raised.exception.failure_code, "timeout")
                self.assertTrue(entered.is_set())
            finally:
                release.set()
                self.assertTrue(finished.wait(2))
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)


if __name__ == "__main__":
    unittest.main()
