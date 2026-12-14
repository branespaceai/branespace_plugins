"""Real transport children against loopback peers; a guard refuses other sockets."""

from __future__ import annotations

import base64
import http.client
import io
import json
import os
import socket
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

from fixtures import (
    CATALOG_URL,
    CHAT_URL,
    LOOPBACK_GUARD,
    MODEL_URL_PREFIX,
    TOOL_MODEL,
    USER_AGENT,
    card,
    connection,
    loopback_fireworks,
)
from test_transport_parent import (
    child_definitions,
    fireworks_request,
    open_file_descriptor_count,
)
from transport_test_peer import RawHTTPStallServer

from fireworks_provider import api, catalog, transport
from fireworks_provider.api import FireworksProviderError

PRIVATE_MARKER = "child-private-response-marker"
SECRET = "not-a-real-credential"
CHAT_PATH = "/inference/v1/chat/completions"
CATALOG_PATH = "/v1/accounts/fireworks/models?filter=supports_serverless%3Dtrue&pageSize=200"


def loopback(chat_url):
    """Pin every Fireworks destination to the loopback origin of this chat URL."""
    return loopback_fireworks(chat_url.removesuffix(CHAT_PATH))


HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
# A whole Get Model card, and what the card read returns. The chat read takes
# any object.
WHOLE_ANSWER = card(TOOL_MODEL)
READ_VALUE = WHOLE_ANSWER


def read_over_loopback(read, url):
    """One chat POST, or the read made before anything is sent: its value or code."""
    try:
        if read == "chat":
            return api.request_json(
                connection=connection(), url=url, payload={"model": "m"}, timeout=5
            )
        return catalog.model_card(connection(), TOOL_MODEL, timeout=5)
    except transport.FireworksHttpTransportError as error:
        return error.failure_code
    except FireworksProviderError:
        return "provider_failed"


@contextmanager
def recorded_frames():
    """Every frame a real child writes, as the parent receives it."""
    frames, parse = [], transport._parse_output

    def record(output, *, max_response_bytes):
        frames.append(output)
        return parse(output, max_response_bytes=max_response_bytes)

    with patch.object(transport, "_parse_output", record):
        yield frames


class ReplaySocket:
    """A connected socket stand-in: http.client reads these bytes, then the end."""

    def __init__(self, data):
        self.data = data

    def makefile(self, mode, *args, **kwargs):
        del mode, args, kwargs
        return io.BytesIO(self.data)


class ReplayOpener:
    """Answers with a real HTTPResponse that http.client parses from fixed bytes."""

    def __init__(self, answer):
        self.answer = answer

    def open(self, request, *, timeout):
        del request, timeout
        response = http.client.HTTPResponse(ReplaySocket(self.answer), method="POST")
        response.begin()
        return response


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

    def url(self, path=CHAT_PATH):
        host, port = self._server.server_address
        return f"http://{host}:{port}{path}"


def outgoing(url, *, method="POST"):
    request = fireworks_request(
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
                    raise AssertionError("Fireworks fixture child did not finish startup")
                if len(launched) == child_index:
                    return 0.0
                child = launched[child_index]
                while not ready.exists():
                    if child.poll() is not None or monotonic() >= startup_deadline:
                        raise AssertionError("Fireworks fixture child did not finish startup")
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
            loopback(peer.url()),
            children() as launched,
        ):
            result = transport.run_fireworks_http_transport_process(outgoing(peer.url()), timeout=3)
        self.assertEqual(
            result, transport.FireworksHttpResponse(body=b'{"ok":true}', end_proven=True)
        )
        method, path, headers, body = peer.requests[0]
        self.assertEqual((method, path, body), ("POST", CHAT_PATH, b'{"model":"m"}'))
        self.assertEqual(headers["Authorization"], "Bearer " + SECRET)
        self.assertEqual(headers["User-Agent"], USER_AGENT)
        self.assertEqual(len(launched), 1)
        self.assertEqual(launched[0].args[:4], (sys.executable, "-I", "-B", "-c"))
        self.assertNotIn(SECRET, repr(launched[0].args))
        self.assertEqual(launched[0].returncode, 0)
        self.assertTrue(launched[0].stdin.closed and launched[0].stdout.closed)

    def test_catalog_and_card_gets_use_their_own_pinned_destinations(self):
        model_path = "/v1/" + TOOL_MODEL
        with Peer(body=b'{"models":[]}') as peer, loopback(peer.url()):
            for path in (CATALOG_PATH, model_path):
                with self.subTest(path=path):
                    self.assertEqual(
                        transport.run_fireworks_http_transport_process(
                            outgoing(peer.url(path), method="GET"), timeout=3
                        ),
                        transport.FireworksHttpResponse(body=peer.body, end_proven=True),
                    )
        self.assertEqual(
            [request[:2] for request in peer.requests],
            [("GET", CATALOG_PATH), ("GET", model_path)],
        )
        self.assertEqual({request[3] for request in peer.requests}, {b""})

    def test_http_status_is_classified_without_body_headers_or_retry(self):
        # Fireworks' inference error-code page and the chat OpenAPI, read 2026-12-05.
        cases = (
            (400, "request_rejected"),
            (405, "request_rejected"),
            (413, "request_rejected"),
            (422, "request_rejected"),
            (401, "authentication_failed"),
            (402, "rate_or_quota_limited"),
            (403, "access_denied"),
            (412, "access_denied"),
            (404, "resource_unavailable"),
            (429, "rate_or_quota_limited"),
            (408, "timeout"),
            (504, "timeout"),
            (500, "provider_unavailable"),
            (502, "provider_unavailable"),
            (503, "provider_unavailable"),
            (520, "provider_unavailable"),
            (524, "timeout"),
            (409, "provider_failed"),
            (418, "provider_failed"),
        )
        limit_headers = (
            ("retry-after", "7"),
            ("x-ratelimit-remaining-requests", "0"),
            ("x-ratelimit-reset-tokens", "7.66s"),
        )
        for status, code in cases:
            # The error envelope captured from Fireworks on 2026-12-05.
            body = json.dumps(
                {
                    "error": {
                        "message": PRIVATE_MARKER,
                        "param": None,
                        "code": "UNAUTHORIZED",
                        "type": "error",
                    },
                    "request_id": "00000000-0000-4000-8000-000000000000",
                }
            )
            with (
                Peer(status=status, body=body.encode(), headers=limit_headers) as peer,
                self.subTest(status=status),
                loopback(peer.url()),
                self.assertRaises(transport.FireworksHttpTransportError) as raised,
            ):
                transport.run_fireworks_http_transport_process(outgoing(peer.url()), timeout=3)
            self.assertEqual(raised.exception.failure_code, code)
            for hidden in (PRIVATE_MARKER, "7.66s", "retry", str(status), peer.url()):
                self.assertNotIn(hidden, str(raised.exception))
            self.assertEqual(len(peer.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            Peer() as target,
            Peer(status=307, redirect=target.url()) as origin,
            loopback(origin.url()),
            self.assertRaises(transport.FireworksHttpTransportError) as raised,
        ):
            transport.run_fireworks_http_transport_process(outgoing(origin.url()), timeout=3)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual((len(origin.requests), target.requests), (1, []))

    def test_oversized_body_is_refused(self):
        with (
            Peer(body=b"x" * 65) as peer,
            loopback(peer.url()),
            self.assertRaises(transport.FireworksHttpTransportError) as raised,
        ):
            transport.run_fireworks_http_transport_process(
                outgoing(peer.url()), timeout=3, max_response_bytes=64
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_child_pins_and_method_pairs_are_independent_of_the_parent(self):
        with Peer() as peer:
            url = peer.url()
            root = url.removesuffix(CHAT_PATH)
            for name, allowed, request in (
                ("_POST_URLS", frozenset((url,)), outgoing(url)),
                ("_GET_URLS", frozenset((CHAT_URL,)), outgoing(CHAT_URL, method="GET")),
                (
                    "_MODEL_URL_PREFIX",
                    root + "/v1/",
                    outgoing(root + "/v1/" + TOOL_MODEL, method="GET"),
                ),
            ):
                with (
                    self.subTest(name=name),
                    patch.object(transport, name, allowed),
                    patch.object(
                        transport,
                        "_HTTP_TRANSPORT_CHILD_PROGRAM",
                        LOOPBACK_GUARD + transport._HTTP_TRANSPORT_CHILD_PROGRAM,
                    ),
                    children() as launched,
                    self.assertRaises(transport.FireworksHttpTransportError) as raised,
                ):
                    transport.run_fireworks_http_transport_process(request, timeout=3)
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
            with patch.dict(os.environ, environment), loopback(target.url()):
                self.assertEqual(
                    transport.run_fireworks_http_transport_process(
                        outgoing(target.url()), timeout=3
                    ),
                    transport.FireworksHttpResponse(body=b"{}", end_proven=True),
                )
        self.assertEqual((len(target.requests), proxy.requests), (1, []))

    def test_deadline_before_dispatch_sends_nothing_and_reaps_child(self):
        server = RawHTTPStallServer("accepted_no_headers")
        before = open_file_descriptor_count()
        with server, children() as launched:
            url = server.url(CHAT_PATH)
            with loopback(url):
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
                    self.assertRaises(transport.FireworksHttpTransportError) as raised,
                ):
                    started = monotonic()
                    transport.run_fireworks_http_transport_process(outgoing(url), timeout=0.6)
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
                    url = server.url(CHAT_PATH)
                    with (
                        loopback(url),
                        wire_deadline_after_child_startup(launched) as wire_elapsed,
                    ):
                        with self.assertRaises(transport.FireworksHttpTransportError) as raised:
                            transport.run_fireworks_http_transport_process(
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
            status, end, body = namespace["perform"](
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
        # A stand-in without a length or chunked framing proves no end.
        self.assertEqual(
            (status, end, body), (namespace["SUCCESS"], namespace["END_AT_CLOSE"], b"{}")
        )
        self.assertIsInstance(handlers[0], urllib.request.ProxyHandler)
        self.assertEqual(handlers[0].proxies, {})
        self.assertEqual(type(handlers[1]).__name__, "RejectRedirects")
        for url, method in (
            (CATALOG_URL, "POST"),
            (CHAT_URL, "GET"),
            (CHAT_URL + "/", "POST"),
            (CATALOG_URL + "&pageToken=next", "GET"),
            (MODEL_URL_PREFIX + TOOL_MODEL, "POST"),
            (MODEL_URL_PREFIX + TOOL_MODEL + "?readMask=name", "GET"),
            (MODEL_URL_PREFIX + "accounts/fireworks/routers/auto", "GET"),
            (MODEL_URL_PREFIX + "accounts/fireworks/deployments/private", "GET"),
            (MODEL_URL_PREFIX + "glm-5p3", "GET"),
            (MODEL_URL_PREFIX + "accounts/fireworks/models/GLM", "GET"),
            ("https://us.api.fireworks.ai/v1/" + TOOL_MODEL, "GET"),
            ("https://api.fireworks.ai/inference/v1/embeddings", "POST"),
            ("https://api.fireworks.ai/inference/v1/responses", "POST"),
        ):
            with self.subTest(url=url, method=method), self.assertRaises(ValueError):
                namespace["require_request"](url, method)
        for url, method in (
            (CHAT_URL, "POST"),
            (CATALOG_URL, "GET"),
            (MODEL_URL_PREFIX + TOOL_MODEL, "GET"),
            (MODEL_URL_PREFIX + "accounts/synthetic-lab/models/private-tune", "GET"),
        ):
            with self.subTest(url=url, method=method):
                namespace["require_request"](url, method)


class BodyEndTests(unittest.TestCase):
    def test_child_reports_a_cut_body_and_whether_framing_proved_its_end(self):
        # Real http.client parsing through perform(). At the end of the stream
        # read1 returns b"" without raising, so only the declared length shows a
        # cut body; a cut chunked body raises IncompleteRead. Without either
        # framing only the close ends the body, and a cut one looks the same.
        child = child_definitions()
        cut = (child["NETWORK_FAILURE"], child["NO_BODY"])
        proven = (child["SUCCESS"], child["END_PROVEN"])
        at_close = (child["SUCCESS"], child["END_AT_CLOSE"])
        chunked = HEAD + b"Transfer-Encoding: chunked\r\n\r\n"
        part = b'{"choices":'
        cases = {
            "length, cut": (HEAD + b"Content-Length: 100\r\n\r\n" + part, cut, b""),
            "chunked, cut in a chunk": (chunked + b"40\r\n" + part, cut, b""),
            "chunked, cut before the last chunk": (chunked + b"2\r\n{}\r\n", cut, b""),
            "length, whole": (HEAD + b"Content-Length: 2\r\n\r\n{}", proven, b"{}"),
            "length zero": (HEAD + b"Content-Length: 0\r\n\r\n", proven, b""),
            "no content": (b"HTTP/1.1 204 No Content\r\n\r\n", proven, b""),
            "chunked, whole": (chunked + b"2\r\n{}\r\n0\r\n\r\n", proven, b"{}"),
            "ended by close": (HEAD + b"Connection: close\r\n\r\n{}", at_close, b"{}"),
            "ended by close, cut": (HEAD + b"Connection: close\r\n\r\n" + part, at_close, part),
            "invalid length, cut": (HEAD + b"Content-Length: many\r\n\r\n" + part, at_close, part),
            "negative length, cut": (HEAD + b"Content-Length: -1\r\n\r\n" + part, at_close, part),
            "headers cut before the length": (HEAD, at_close, b""),
            "dropped after the status line": (b"HTTP/1.1 200 OK\r\n", at_close, b""),
        }
        payload = {
            "url": CHAT_URL,
            "method": "POST",
            "headers": {},
            "body_present": True,
            "body_base64": base64.b64encode(b"{}").decode("ascii"),
            "timeout_seconds": 1,
            "max_response_bytes": 1024,
        }
        for name, (answer, (status, end), body) in cases.items():
            with (
                self.subTest(case=name),
                patch("urllib.request.build_opener", return_value=ReplayOpener(answer)),
            ):
                self.assertEqual(child["perform"](payload), (status, end, body))

    def test_real_child_reports_a_cut_or_unframed_undecodable_body_as_uncertain(self):
        # Over a real socket. A body cut short of its length or chunked framing,
        # or one that only the connection's close ended and that does not decode,
        # is transport_failed: the request may have run. The read made before
        # anything is sent reports that as provider_unavailable. A whole unframed
        # body still succeeds, and a framed one that does not decode is the
        # provider's own provider_failed.
        whole = json.dumps(WHOLE_ANSWER).encode()
        header, child = transport._HTTP_TRANSPORT_FRAME_HEADER, child_definitions()
        proven, at_close = child["END_PROVEN"], child["END_AT_CLOSE"]
        ended_by_close = HEAD + b"Connection: close\r\n\r\n"
        cases = {
            "cut against its length": (
                HEAD + b"Content-Length: %d\r\n\r\n" % len(whole) + whole[:-1],
                None,
                "transport_failed",
            ),
            "chunked, cut": (
                HEAD + b"Transfer-Encoding: chunked\r\n\r\n%x\r\n" % len(whole) + whole[:-1],
                None,
                "transport_failed",
            ),
            "ended by close, cut": (ended_by_close + whole[:-1], at_close, "transport_failed"),
            "ended by close, whole": (ended_by_close + whole, at_close, None),
            "invalid length, cut": (
                HEAD + b"Content-Length: many\r\n\r\n" + whole[:-1],
                at_close,
                "transport_failed",
            ),
            "headers cut before the length": (HEAD, at_close, "transport_failed"),
            "dropped after the status line": (b"HTTP/1.1 200 OK\r\n", at_close, "transport_failed"),
            "whole invalid body with a length": (
                HEAD + b"Content-Length: 9\r\n\r\nnot json!",
                proven,
                "provider_failed",
            ),
        }
        before_sending = {
            "transport_failed": "provider_unavailable",
            "provider_failed": "provider_failed",
        }
        for name, (answer, end, code) in cases.items():
            if end is None:
                frame = header.pack(child["NETWORK_FAILURE"], child["NO_BODY"], 0)
            else:
                body = answer.partition(b"\r\n\r\n")[2]
                frame = header.pack(child["SUCCESS"], end, len(body)) + body
            for read, expected in (
                ("chat", json.loads(whole) if code is None else code),
                ("read", READ_VALUE if code is None else before_sending[code]),
            ):
                with self.subTest(answer=name, read=read):
                    server = RawHTTPStallServer("answer_then_close", answer=answer)
                    with server, recorded_frames() as frames:
                        url = server.url(CHAT_PATH)
                        with loopback(url):
                            outcome = read_over_loopback(read, url)
                        self.assertTrue(server.wait_for_request())
                    server.assert_clean()
                    self.assertEqual(frames, [frame])
                    self.assertEqual(outcome, expected)

    def test_real_child_reports_a_refused_connection_with_no_body(self):
        # Nothing listens on the port, so the connection is refused, urllib raises
        # URLError and the child writes a failure frame with no body:
        # transport_failed for the chat POST, and provider_unavailable for the
        # read made before anything is sent.
        header, child = transport._HTTP_TRANSPORT_FRAME_HEADER, child_definitions()
        frame = header.pack(child["NETWORK_FAILURE"], child["NO_BODY"], 0)
        # A port that was free a moment ago. A bound socket that never listens
        # does not refuse everywhere: on macOS the attempt hangs until it times out.
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        url = f"http://127.0.0.1:{port}{CHAT_PATH}"
        for read, expected in (("chat", "transport_failed"), ("read", "provider_unavailable")):
            with self.subTest(read=read):
                with recorded_frames() as frames, loopback(url):
                    outcome = read_over_loopback(read, url)
                self.assertEqual(frames, [frame])
                self.assertEqual(outcome, expected)

    def test_real_child_reports_its_own_timeout_with_no_body(self):
        # The child's socket timeout is set below the parent's deadline, so the
        # child's own timeout path writes the frame the parent reads.
        real_input_frame = transport._input_frame

        def short_child_timeout(request, *, timeout_seconds, max_response_bytes):
            del timeout_seconds
            return real_input_frame(
                request, timeout_seconds=0.3, max_response_bytes=max_response_bytes
            )

        header, child = transport._HTTP_TRANSPORT_FRAME_HEADER, child_definitions()
        server = RawHTTPStallServer("accepted_no_headers")
        with server:
            url = server.url(CHAT_PATH)
            with (
                loopback(url),
                patch.object(transport, "_input_frame", short_child_timeout),
                recorded_frames() as frames,
                self.assertRaises(transport.FireworksHttpTransportError) as raised,
            ):
                transport.run_fireworks_http_transport_process(outgoing(url), timeout=10)
            self.assertTrue(server.wait_for_request())
        server.assert_clean()
        self.assertEqual(raised.exception.failure_code, "timeout")
        self.assertEqual(frames, [header.pack(child["TIMEOUT"], child["NO_BODY"], 0)])


HARD_CRASH_PARENT_PROGRAM = r"""
import importlib.util
import pathlib
import subprocess
import sys
import urllib.request

transport_path, url, pid_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("hard_crash_transport", transport_path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
original = "https://api.fireworks.ai/inference/v1/chat/completions"
module._POST_URLS = frozenset((url,))
module._HTTP_TRANSPORT_CHILD_PROGRAM = module._HTTP_TRANSPORT_CHILD_PROGRAM.replace(original, url)
request = urllib.request.Request(url, data=b"{}", headers={"Authorization": "Bearer x"}, method="POST")
real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
module.run_fireworks_http_transport_process(request, timeout=30)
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
            url = server.url(CHAT_PATH)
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
            namespace["write_frame"].assert_called_once_with(
                namespace["NETWORK_FAILURE"], namespace["NO_BODY"], b""
            )


if __name__ == "__main__":
    unittest.main()
