"""Private HTTPS child custody; every request goes to a disposable loopback peer.

Adapted from the Anthropic provider's AGPL transport regression fixtures.
"""

from __future__ import annotations

import base64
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
from unittest.mock import Mock, call, patch

from fixtures import CHILD_PROGRAM, LOOPBACK_GUARD, loopback_pins
from transport_test_peer import RawHTTPStallServer

from deepseek_provider import transport

CHAT_URL = "https://api.deepseek.com/chat/completions"
MODELS_URL = "https://api.deepseek.com/models"
PRIVATE_MARKER = "child-private-response-marker"
CREDENTIAL = "Bearer not-a-real-deepseek-credential"


def chat_request(url=CHAT_URL, *, body=b'{"messages":[]}', method="POST"):
    return urllib.request.Request(
        url,
        data=body,
        headers={"Authorization": CREDENTIAL, "Content-Type": "application/json"},
        method=method,
    )


@contextmanager
def capture_processes():
    launched = []
    real_popen = subprocess.Popen

    def launch(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        launched.append(process)
        return process

    with patch.object(transport.subprocess, "Popen", new=launch):
        yield launched


class ResponseServer:
    def __init__(self, *, status=200, body=b"{}", redirect_path=None):
        self.status, self.body, self.redirect_path = status, body, redirect_path
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.answer()

            def do_POST(self):
                self.answer()

            def answer(self):
                length = int(self.headers.get("Content-Length", "0"))
                owner.requests.append(
                    (self.command, self.path, dict(self.headers), self.rfile.read(length))
                )
                if owner.redirect_path is not None:
                    self.send_response(302)
                    self.send_header("Location", owner.origin + owner.redirect_path)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(owner.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(owner.body)))
                self.end_headers()
                with suppress(BrokenPipeError, ConnectionResetError):
                    self.wfile.write(owner.body)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.origin = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)
        return False


class RealChildTests(unittest.TestCase):
    def test_success_preserves_body_and_headers_without_argv_secret(self):
        with (
            ResponseServer(body=b'\n\n{"ok":true}') as server,
            loopback_pins(server.origin),
            capture_processes() as children,
        ):
            result = transport.run_deepseek_http_transport_process(
                chat_request(server.origin + "/chat/completions"), timeout=2
            )
        self.assertEqual(result, b'\n\n{"ok":true}')
        method, path, headers, body = server.requests[0]
        self.assertEqual((method, path, body), ("POST", "/chat/completions", b'{"messages":[]}'))
        self.assertEqual(headers["Authorization"], CREDENTIAL)
        self.assertEqual(len(children), 1)
        self.assertNotIn(CREDENTIAL, repr(children[0].args))
        self.assertEqual(children[0].args[:4], (sys.executable, "-I", "-B", "-c"))
        self.assertTrue(children[0].stdin.closed and children[0].stdout.closed)

    def test_child_enforces_one_deadline_and_parent_reaps_every_process(self):
        scenarios = ("accepted_no_headers", "slow_headers", "slow_body")
        with capture_processes() as children:
            for scenario in scenarios:
                server = RawHTTPStallServer(scenario)
                with self.subTest(scenario=scenario), server:
                    origin = server.url("/").removesuffix("/")
                    with loopback_pins(origin):
                        started = monotonic()
                        with self.assertRaises(transport.DeepSeekHttpTransportError) as raised:
                            transport.run_deepseek_http_transport_process(
                                chat_request(origin + "/chat/completions"), timeout=0.6
                            )
                        elapsed = monotonic() - started
                    self.assertEqual(raised.exception.failure_code, "timeout")
                    self.assertGreaterEqual(elapsed, 0.45)
                    self.assertLess(elapsed, 1.4)
                    self.assertTrue(server.wait_for_request())
                    self.assertTrue(server.wait_for_peer_disconnect())
                server.assert_clean()
        self.assertEqual(len(children), len(scenarios))
        self.assertTrue(all(child.poll() is not None for child in children))

    def test_documented_error_statuses_map_without_exposing_private_body(self):
        cases = (
            (400, "request_rejected"),
            (401, "authentication_failed"),
            (402, "rate_or_quota_limited"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (408, "timeout"),
            (409, "request_rejected"),
            (413, "request_rejected"),
            (422, "request_rejected"),
            (429, "rate_or_quota_limited"),
            (500, "provider_unavailable"),
            (503, "provider_unavailable"),
            (504, "timeout"),
            (599, "provider_unavailable"),
            (418, "provider_failed"),
        )
        for status, expected in cases:
            with (
                ResponseServer(status=status, body=PRIVATE_MARKER.encode()) as server,
                self.subTest(status=status),
                loopback_pins(server.origin),
                self.assertRaises(transport.DeepSeekHttpTransportError) as raised,
            ):
                transport.run_deepseek_http_transport_process(
                    chat_request(server.origin + "/chat/completions"), timeout=2
                )
            self.assertEqual(raised.exception.failure_code, expected)
            self.assertNotIn(PRIVATE_MARKER, str(raised.exception))
            self.assertNotIn(server.origin, str(raised.exception))
            self.assertEqual(len(server.requests), 1)

    def test_redirect_cannot_disclose_a_second_request(self):
        with (
            ResponseServer(redirect_path="/collect") as server,
            loopback_pins(server.origin),
            self.assertRaises(transport.DeepSeekHttpTransportError) as raised,
        ):
            transport.run_deepseek_http_transport_process(
                chat_request(server.origin + "/chat/completions"), timeout=2
            )
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual([row[1] for row in server.requests], ["/chat/completions"])

    def test_oversized_body_and_malformed_child_frame_fail_closed(self):
        with (
            ResponseServer(body=b"x" * 9) as server,
            loopback_pins(server.origin),
            self.assertRaises(transport.DeepSeekHttpTransportError) as raised,
        ):
            transport.run_deepseek_http_transport_process(
                chat_request(server.origin + "/chat/completions"),
                timeout=2,
                max_response_bytes=8,
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")
        child = transport._HTTP_TRANSPORT_CHILD_PROGRAM
        exact, perform = (
            "        write_frame(status, body)",
            "        status, body = perform(read_input())",
        )
        self.assertEqual((child.count(exact), child.count(perform)), (1, 1))
        malformed = child.replace(
            exact,
            '        sys.stdout.buffer.write(b"malformed")\n        sys.stdout.buffer.flush()',
        ).replace(perform, '        read_input(); status, body = SUCCESS, b""')
        with (
            patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", LOOPBACK_GUARD + malformed),
            self.assertRaises(transport.DeepSeekHttpTransportError) as broken,
        ):
            transport.run_deepseek_http_transport_process(chat_request(), timeout=5)
        self.assertEqual(broken.exception.failure_code, "provider_failed")

    def test_child_allowlist_is_independent_of_parent_allowlist(self):
        with ResponseServer() as server:
            url = server.origin + "/chat/completions"
            with (
                patch.object(transport, "_ALLOWED_REQUESTS", frozenset((("POST", url),))),
                patch.object(
                    transport,
                    "_HTTP_TRANSPORT_CHILD_PROGRAM",
                    LOOPBACK_GUARD + transport._HTTP_TRANSPORT_CHILD_PROGRAM,
                ),
                capture_processes() as children,
                self.assertRaises(transport.DeepSeekHttpTransportError) as raised,
            ):
                transport.run_deepseek_http_transport_process(chat_request(url), timeout=2)
        self.assertEqual(raised.exception.failure_code, "transport_failed")
        self.assertEqual(server.requests, [])
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())

    def test_ambient_proxy_environment_is_ignored(self):
        with ResponseServer() as target, ResponseServer(body=b"proxy") as proxy:
            environment = {
                name: proxy.origin
                for name in ("ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "http_proxy")
            } | {"https_proxy": proxy.origin, "NO_PROXY": "", "no_proxy": ""}
            with patch.dict(os.environ, environment), loopback_pins(target.origin):
                result = transport.run_deepseek_http_transport_process(
                    chat_request(target.origin + "/chat/completions"), timeout=2
                )
        self.assertEqual(result, b"{}")
        self.assertEqual(len(target.requests), 1)
        self.assertEqual(proxy.requests, [])

    def test_child_builds_proxy_free_redirect_rejecting_opener(self):
        program = CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n")
        namespace = {}
        exec(program, namespace)
        handlers = []

        class Response:
            served = False

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read1(self, amount):
                if self.served:
                    return b""
                self.served = True
                return b"{}"

        def build_opener(*items):
            handlers.extend(items)
            return SimpleNamespace(open=lambda request, *, timeout: Response())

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


class ParentValidationTests(unittest.TestCase):
    def test_only_exact_method_and_url_pairs_reach_a_child(self):
        cases = (
            chat_request("https://attacker.invalid/chat/completions"),
            chat_request("http://api.deepseek.com/chat/completions"),
            chat_request("https://api.deepseek.com/beta/chat/completions"),
            chat_request("https://api.deepseek.com/v1/chat/completions"),
            chat_request(CHAT_URL + "?key=private"),
            chat_request("https://user:pass@api.deepseek.com/chat/completions"),
            chat_request(MODELS_URL),
            chat_request(CHAT_URL, body=None, method="GET"),
            chat_request(CHAT_URL, method="PUT"),
            chat_request(CHAT_URL, body=None),
            chat_request(MODELS_URL, method="GET"),
        )
        for request in cases:
            with (
                self.subTest(url=request.full_url, method=request.get_method()),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.DeepSeekHttpTransportError),
            ):
                transport.run_deepseek_http_transport_process(request, timeout=1)
            popen.assert_not_called()
        for options in (
            {"timeout": 0},
            {"timeout": float("nan")},
            {"timeout": True},
            {"timeout": 1, "max_response_bytes": 0},
            {"timeout": 1, "max_response_bytes": transport.HTTP_MAX_RESPONSE_BYTES + 1},
        ):
            with (
                self.subTest(options=options),
                patch.object(transport.subprocess, "Popen") as popen,
                self.assertRaises(transport.DeepSeekHttpTransportError),
            ):
                transport.run_deepseek_http_transport_process(chat_request(), **options)
            popen.assert_not_called()

    def test_framed_output_rejects_unknown_status_wrong_size_and_error_body(self):
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        for status, size, body in (
            (b"S", 2, b"a"),
            (b"?", 0, b""),
            (b"A", 1, b"x"),
            (b"I", 0, b""),
        ):
            with (
                self.subTest(status=status),
                self.assertRaises(transport.DeepSeekHttpTransportError),
            ):
                transport._parse_output(header.pack(status, size) + body, max_response_bytes=64)
        with self.assertRaises(transport.DeepSeekHttpTransportError) as raised:
            transport._parse_output(header.pack(b"Q", 0), max_response_bytes=64)
        self.assertEqual(raised.exception.failure_code, "rate_or_quota_limited")

    def test_oversized_input_is_rejected_before_a_process_exists(self):
        with (
            patch.object(transport, "_HTTP_TRANSPORT_MAX_INPUT_BYTES", 128),
            patch.object(transport, "_spawn_transport_process") as spawn,
            self.assertRaises(transport.DeepSeekHttpTransportError),
        ):
            transport.run_deepseek_http_transport_process(chat_request(body=b"x" * 256), timeout=1)
        spawn.assert_not_called()

    def test_delayed_acquisition_retains_custody_of_an_abandoned_child(self):
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        children = []
        original_spawn, original_reap = transport._spawn_transport_process, transport._kill_and_reap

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
                with self.assertRaises(transport.DeepSeekHttpTransportError) as raised:
                    transport.run_deepseek_http_transport_process(chat_request(), timeout=0.1)
                self.assertEqual(raised.exception.failure_code, "timeout")
                self.assertTrue(entered.is_set())
            finally:
                release.set()
                self.assertTrue(finished.wait(2))
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())


HARD_CRASH_PARENT_PROGRAM = r"""
import importlib.util
import pathlib
import subprocess
import sys
import urllib.request

transport_path, url, pid_path = sys.argv[1:]
spec = importlib.util.spec_from_file_location("hard_crash_transport", transport_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module._ALLOWED_REQUESTS = frozenset((("POST", url),))
module._HTTP_TRANSPORT_CHILD_PROGRAM = module._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
    "https://api.deepseek.com/chat/completions", url
)
request = urllib.request.Request(
    url, data=b'{"messages":[]}', headers={"Authorization": "Bearer fixture"}, method="POST"
)
real_popen = subprocess.Popen
def launch(*args, **kwargs):
    process = real_popen(*args, **kwargs)
    pathlib.Path(pid_path).write_text(str(process.pid), encoding="ascii")
    return process
module.subprocess.Popen = launch
module.run_deepseek_http_transport_process(request, timeout=30)
"""


def pid_exists(process_id):
    if os.name == "nt":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, process_id)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return code.value == 259
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    status = Path(f"/proc/{process_id}/stat")
    # An unreaped zombie under a non-reaping container init has already exited.
    return not (status.exists() and status.read_text().split(") ", 1)[-1].startswith("Z"))


class ParentDeathTests(unittest.TestCase):
    def test_transport_child_exits_when_its_parent_is_killed(self):
        transport_path = Path(transport.__file__).resolve()
        server = RawHTTPStallServer("accepted_no_headers")
        with server, tempfile.TemporaryDirectory() as directory:
            url = server.url("/chat/completions")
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
                child_pid = None
                try:
                    deadline = monotonic() + 3
                    while child_pid is None and monotonic() < deadline:
                        if pid_path.exists() and pid_path.read_text():
                            child_pid = int(pid_path.read_text())
                        elif parent.poll() is not None:
                            self.fail("parent exited before spawning its transport child")
                        else:
                            sleep(0.02)
                    self.assertIsNotNone(child_pid)
                    self.assertTrue(server.wait_for_request(3))
                    parent.kill()
                    parent.wait(timeout=2)
                    self.assertTrue(server.wait_for_peer_disconnect(3))
                    deadline = monotonic() + 3
                    while pid_exists(child_pid) and monotonic() < deadline:
                        sleep(0.02)
                    self.assertFalse(pid_exists(child_pid))
                finally:
                    if parent.poll() is None:
                        parent.kill()
                        parent.wait(timeout=2)
                    if child_pid is not None and pid_exists(child_pid):
                        os.kill(child_pid, 9)
        server.assert_clean()


class WindowsCustodyTests(unittest.TestCase):
    @contextmanager
    def windows_api(self, *, spawn=None, inherit=None):
        api = SimpleNamespace(
            **{**vars(os), "name": "nt", "set_handle_inheritable": Mock(side_effect=inherit)}
        )
        crt = SimpleNamespace(get_osfhandle=Mock(return_value=123456))
        with (
            patch.object(transport, "os", api),
            patch.dict("sys.modules", {"msvcrt": crt}),
            patch.object(transport.subprocess, "STARTUPINFO", SimpleNamespace, create=True),
            patch.object(transport.subprocess, "Popen", side_effect=spawn) as popen,
        ):
            yield api, popen

    def test_spawn_inherits_only_the_native_read_handle_and_restores_it(self):
        process = SimpleNamespace(poll=lambda: 0)

        def spawn(argv, **options):
            self.assertNotIn("pass_fds", options)
            self.assertEqual(options["startupinfo"].lpAttributeList, {"handle_list": [123456]})
            self.assertEqual(argv[-1], "123456")
            self.assertNotIn("env", options)
            return process

        with self.windows_api(spawn=spawn) as (api, popen):
            self.assertIs(transport._spawn_transport_process(17), process)
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )
        popen.assert_called_once()

    def test_inheritance_failure_dispatches_nothing_and_resets(self):
        with (
            self.windows_api(inherit=[OSError("set failed"), None]) as (api, popen),
            self.assertRaises(OSError),
        ):
            transport._spawn_transport_process(17)
        popen.assert_not_called()
        self.assertEqual(
            api.set_handle_inheritable.call_args_list, [call(123456, True), call(123456, False)]
        )

    def test_child_adoption_failure_never_reads_credentials_or_sends(self):
        namespace = {}
        exec(CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n"), namespace)
        namespace["os"] = SimpleNamespace(
            name="nt", O_RDONLY=0, O_BINARY=0x8000, O_NOINHERIT=0x80, close=Mock()
        )
        namespace["sys"] = SimpleNamespace(argv=["child", "123456"])
        for name in ("read_input", "perform", "write_frame"):
            namespace[name] = Mock()
        namespace["threading"] = SimpleNamespace(Thread=Mock())
        crt = SimpleNamespace(open_osfhandle=Mock(side_effect=OSError("invalid handle")))
        with patch.dict("sys.modules", {"msvcrt": crt}):
            self.assertEqual(namespace["main"](), 0)
        namespace["read_input"].assert_not_called()
        namespace["perform"].assert_not_called()
        namespace["write_frame"].assert_called_once_with(namespace["NETWORK_FAILURE"], b"")


if __name__ == "__main__":
    unittest.main()
