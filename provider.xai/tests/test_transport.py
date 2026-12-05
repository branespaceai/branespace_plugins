"""Transport custody against disposable loopback servers; api.x.ai is never contacted."""

import os
import subprocess
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from unittest.mock import patch

from fixtures import pin, serving

from xai_provider import transport

PRIVATE_MARKER = "synthetic-private-transport-marker"


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *, status=200, body=b'{"ok":true}', redirect=None, slow=False):
        self.status, self.body, self.redirect, self.slow = status, body, redirect, slow
        self.stop = threading.Event()
        self.requests = []
        super().__init__(("127.0.0.1", 0), Handler)

    @property
    def base(self):
        return f"http://127.0.0.1:{self.server_address[1]}/v1"

    def url(self, path="/responses"):
        return self.base + path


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
    try:
        with serving(instance):
            yield instance
    finally:
        instance.stop.set()


def request(url, *, body=b'{"input":[]}'):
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


def child_namespace():
    namespace = {"__name__": "transport_child"}
    program = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace("raise SystemExit(main())", "")
    exec(compile(program, "transport_child", "exec"), namespace)
    return namespace


class AllowlistTests(unittest.TestCase):
    accepted = (
        ("POST", "https://api.x.ai/v1/responses"),
        ("POST", "https://api.x.ai/v1/images/generations"),
        ("GET", "https://api.x.ai/v1/language-models"),
        ("GET", "https://api.x.ai/v1/language-models/grok-4.20-0309-reasoning"),
        ("GET", "https://api.x.ai/v1/models/grok-4.7"),
    )
    rejected = (
        ("GET", "https://api.x.ai/v1/responses"),
        ("POST", "https://api.x.ai/v1/language-models"),
        ("POST", "https://api.x.ai/v1/chat/completions"),
        ("GET", "https://api.x.ai/v1/models"),
        ("POST", "http://api.x.ai/v1/responses"),
        ("POST", "https://us.api.x.ai/v1/responses"),
        ("POST", "https://api.x.ai.example/v1/responses"),
        ("POST", "https://user:key@api.x.ai/v1/responses"),
        ("POST", "https://api.x.ai/v1/responses?key=private"),
        ("POST", "https://api.x.ai/v1/responses#private"),
        ("POST", "https://api.x.ai/v1/responses/"),
        ("GET", "https://api.x.ai/v1/models/a/b"),
        ("GET", "https://api.x.ai/v1/models/..%2Fresponses"),
        ("GET", "https://api.x.ai/v1/models/.hidden"),
        ("GET", "https://api.x.ai/v1/models/grok\n4"),
        ("DELETE", "https://api.x.ai/v1/models/grok-4.7"),
    )

    def test_parent_and_child_admit_exactly_the_same_fixed_pairs(self):
        child = child_namespace()
        for method, url in self.accepted:
            with self.subTest(method=method, url=url):
                transport.require_xai_request(method, url)
                child["require_request"](method, url)
        for method, url in self.rejected:
            with self.subTest(method=method, url=url):
                with self.assertRaises(transport.XaiHttpTransportError):
                    transport.require_xai_request(method, url)
                with self.assertRaises(ValueError):
                    child["require_request"](method, url)
        self.assertEqual(child["API_BASE"], "https://api.x.ai/v1")
        self.assertEqual(child["MODEL_PATH_SEGMENT"], transport.MODEL_PATH_SEGMENT)

    def test_rejected_destinations_and_limits_never_spawn_a_process(self):
        with patch.object(transport, "_spawn_transport_process") as spawn:
            for method, url in self.rejected:
                body = None if method == "GET" else b"{}"
                with self.subTest(url=url), self.assertRaises(transport.XaiHttpTransportError):
                    transport.run_xai_http_transport_process(
                        urllib.request.Request(url, data=body, method=method), timeout=2
                    )
            for limit in (0, True, transport.HTTP_MAX_RESPONSE_BYTES + 1):
                with self.subTest(limit=limit), self.assertRaises(transport.XaiHttpTransportError):
                    transport.run_xai_http_transport_process(
                        request("https://api.x.ai/v1/responses"),
                        timeout=2,
                        max_response_bytes=limit,
                    )
            for timeout in (0, -1, float("nan"), float("inf"), "1"):
                with (
                    self.subTest(timeout=timeout),
                    self.assertRaises(transport.XaiHttpTransportError),
                ):
                    transport.run_xai_http_transport_process(
                        request("https://api.x.ai/v1/responses"), timeout=timeout
                    )
            with self.assertRaises(transport.XaiHttpTransportError):
                transport.run_xai_http_transport_process(
                    urllib.request.Request(
                        "https://api.x.ai/v1/language-models", data=b"{}", method="GET"
                    ),
                    timeout=2,
                )
            spawn.assert_not_called()

    def test_oversized_input_is_rejected_before_process_or_request(self):
        with (
            patch.object(transport, "_HTTP_TRANSPORT_MAX_INPUT_BYTES", 128),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.XaiHttpTransportError),
        ):
            transport.run_xai_http_transport_process(
                request("https://api.x.ai/v1/responses", body=b"x" * 256), timeout=1
            )
        spawn.assert_not_called()

    def test_framed_output_rejects_unknown_status_mismatched_size_and_error_body(self):
        for status, size, body in (
            (b"S", 2, b"a"),
            (b"?", 0, b""),
            (b"A", 1, b"x"),
            (b"I", 0, b""),
        ):
            with self.subTest(status=status), self.assertRaises(transport.XaiHttpTransportError):
                transport._parse_output(
                    transport._HTTP_TRANSPORT_FRAME_HEADER.pack(status, size) + body,
                    max_response_bytes=64,
                )


class LoopbackTransportTests(unittest.TestCase):
    def test_body_and_scoped_auth_arrive_without_command_line_secret(self):
        with server() as target, processes() as children:
            result = transport.run_xai_http_transport_process(request(target.url()), timeout=3)
        self.assertEqual(result, b'{"ok":true}')
        method, path, headers, body = target.requests[0]
        self.assertEqual((method, path, body), ("POST", "/v1/responses", b'{"input":[]}'))
        self.assertEqual(headers["Authorization"], f"Bearer {PRIVATE_MARKER}")
        self.assertEqual(len(children), 1)
        self.assertNotIn(PRIVATE_MARKER, repr(children[0].args))
        self.assertEqual(children[0].returncode, 0)
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_model_metadata_get_is_admitted_and_bounded(self):
        with server() as target:
            self.assertEqual(
                transport.run_xai_http_transport_process(
                    request(target.url("/models/grok-4.7"), body=None), timeout=3
                ),
                target.body,
            )
        self.assertEqual(target.requests[0][:2], ("GET", "/v1/models/grok-4.7"))

    def test_environment_proxies_are_not_used(self):
        with (
            server() as proxy,
            server() as target,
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
            pin(target.base),
        ):
            transport.run_xai_http_transport_process(request(target.url()), timeout=3)
        self.assertEqual(proxy.requests, [])
        self.assertEqual(len(target.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            server() as target,
            server(status=307, redirect=target.url()) as origin,
            pin(origin.base),
            self.assertRaises(transport.XaiHttpTransportError) as raised,
        ):
            transport.run_xai_http_transport_process(request(origin.url()), timeout=3)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(target.requests, [])
        self.assertEqual(len(origin.requests), 1)

    def test_http_failure_is_typed_without_private_response_or_url(self):
        for status, code in (
            (400, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (408, "timeout"),
            (413, "request_rejected"),
            (415, "provider_failed"),
            (422, "request_rejected"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (503, "provider_unavailable"),
            (504, "timeout"),
        ):
            with (
                self.subTest(status=status),
                server(status=status, body=PRIVATE_MARKER.encode()) as target,
                self.assertRaises(transport.XaiHttpTransportError) as raised,
            ):
                transport.run_xai_http_transport_process(request(target.url()), timeout=3)
            self.assertEqual(raised.exception.failure_code, code)
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertNotIn(target.url(), str(raised.exception))

    def test_trickling_response_cannot_extend_absolute_deadline_and_child_is_reaped(self):
        with server(body=b"x" * 50, slow=True) as target, processes() as children:
            start = monotonic()
            with self.assertRaises(transport.XaiHttpTransportError) as raised:
                transport.run_xai_http_transport_process(request(target.url()), timeout=0.35)
            elapsed = monotonic() - start
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertLess(elapsed, 1.5)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_response_limit_stops_oversized_body(self):
        with (
            server(body=b"x" * 65) as target,
            self.assertRaises(transport.XaiHttpTransportError) as raised,
        ):
            transport.run_xai_http_transport_process(
                request(target.url()), timeout=3, max_response_bytes=64
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_test_child_cannot_reach_a_non_loopback_address(self):
        with (
            pin("https://api.x.ai/v1"),
            self.assertRaises(transport.XaiHttpTransportError) as raised,
        ):
            transport.run_xai_http_transport_process(
                request("https://api.x.ai/v1/responses"), timeout=3
            )
        self.assertEqual(raised.exception.failure_code, "transport_failed")

    def test_delayed_process_acquisition_retains_custody_of_abandoned_child(self):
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

        with (
            pin("http://127.0.0.1:9/v1"),
            patch.object(transport, "_spawn_transport_process", new=delayed_spawn),
            patch.object(transport, "_kill_and_reap", new=record_reap),
        ):
            try:
                with self.assertRaises(transport.XaiHttpTransportError) as raised:
                    transport.run_xai_http_transport_process(
                        request("http://127.0.0.1:9/v1/responses"), timeout=0.1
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
