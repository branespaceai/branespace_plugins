"""The real isolated listener child over loopback: only signed deliveries get through.

Windows branches run through doubles that record the Windows arguments while the
listener still runs as a real POSIX child, so pipes, deliveries and kills are real.
"""

from __future__ import annotations

import contextlib
import http.server
import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from teams_channel import ingress, native_process
from teams_channel.ingress import Ingress, IngressUnavailable
from teams_channel.native_process import CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW
from tests.doubles import CLIENT, activity, free_port, jwks, post, token
from tests.platform_doubles import (
    REAL_POPEN,
    WINDOWS_ENVIRON,
    WINDOWS_PYTHON,
    WindowsProcesses,
    kill_quietly,
    read_pid,
    wait_dead,
)

TASKKILL = "C:\\Windows\\System32\\taskkill.exe"
# Stands in for the listener child: reports ready, starts a grandchild, ignores EOF.
STUBBORN_CHILD = """
import json, os, subprocess, sys, time
sys.stdin.readline()
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
with open({record!r} + ".tmp", "w") as stream:
    stream.write(f"{{child.pid}}\\n")
os.replace({record!r} + ".tmp", {record!r})
sys.stdout.write(json.dumps({{"event": "ready"}}) + "\\n")
sys.stdout.flush()
time.sleep(60)
"""
# Stands in for Windows when taskkill fails: only the venv launcher (this child) is
# killed, while the real interpreter, out of the kill's reach, keeps stdout open.
ESCAPED_HOLDER = """
import json, os, subprocess, sys, time
sys.stdin.readline()
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"],
    stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
)
with open({record!r} + ".tmp", "w") as stream:
    stream.write(f"{{child.pid}}\\n")
os.replace({record!r} + ".tmp", {record!r})
sys.stdout.write(json.dumps({{"event": "ready"}}) + "\\n")
sys.stdout.flush()
time.sleep(60)
"""


@contextlib.contextmanager
def windows(processes: WindowsProcesses):
    with (
        mock.patch.object(native_process, "_system", return_value="win32"),
        mock.patch.dict(os.environ, WINDOWS_ENVIRON, clear=True),
        mock.patch.object(native_process.subprocess, "Popen", processes.popen),
        mock.patch.object(native_process.subprocess, "run", processes.run),
    ):
        yield


def load_child():
    """ingress_child.py loaded as the listener runs it: a script beside bot_auth.py."""
    spec = importlib.util.spec_from_file_location("teams_ingress_child", ingress._CHILD)
    module = importlib.util.module_from_spec(spec)
    had_bot_auth = "bot_auth" in sys.modules
    with mock.patch.object(sys, "path", list(sys.path)):
        spec.loader.exec_module(module)
    if not had_bot_auth:
        sys.modules.pop("bot_auth", None)
    return module


class RecordingSocket:
    def __init__(self):
        self.options = []

    def setsockopt(self, level, option, value):
        self.options.append((level, option, value))


class IngressTests(unittest.TestCase):
    def listener(self, *, keys=None):
        port = free_port()
        listener = Ingress(port=port, audience=CLIENT, keys=keys or jwks())
        listener.start()
        self.addCleanup(listener.close)
        return listener, port

    def take(self, listener, seconds=3.0):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            item = listener.take(0.1)
            if item is not None:
                return item
        return None

    def test_a_signed_delivery_is_relayed_and_acknowledged(self):
        listener, port = self.listener()
        body = activity()
        self.assertEqual(post(port, body, authorization="Bearer " + token()), 200)
        self.assertEqual(self.take(listener), body)

    def test_everything_unsigned_or_mismatched_is_refused_without_relaying(self):
        listener, port = self.listener()
        signed = "Bearer " + token()
        cases = (
            (dict(authorization=None), 401),
            (
                dict(authorization="Bearer " + token(aud="00000000-0000-4000-8000-000000000000")),
                401,
            ),
            (dict(authorization="Bearer " + token(serviceUrl="https://evil.example/")), 403),
            (dict(authorization=signed, body=activity(channelId="webchat")), 403),
            (dict(authorization=signed, method="GET"), 404),
            (dict(authorization=signed, path="/api/messages?x=1"), 404),
            (dict(authorization=signed, path="/"), 404),
            (dict(authorization=signed, body=b"[1, 2"), 400),
            (dict(authorization=signed, body=b'{"a":1,"a":2}'), 400),
            (dict(authorization=signed, headers={"Content-Type": "text/plain"}), 415),
        )
        for options, status in cases:
            with self.subTest(options=str(options)[:60]):
                body = options.pop("body", activity())
                self.assertEqual(post(port, body, **options), status)
        self.assertIsNone(self.take(listener, 0.5))

    def test_bodies_are_bounded_and_never_read_before_the_token(self):
        listener, port = self.listener()
        signed = b"Authorization: Bearer " + token().encode() + b"\r\n"
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            raw.sendall(
                b"POST /api/messages HTTP/1.1\r\nHost: x\r\nContent-Length: 300000\r\n"
                + signed
                + b"Content-Type: application/json\r\n\r\n"
            )
            self.assertIn(b" 413 ", raw.recv(128))
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            # A huge declared body with no valid token is refused at the headers.
            raw.sendall(
                b"POST /api/messages HTTP/1.1\r\nHost: x\r\nContent-Length: 999999999\r\n\r\n"
            )
            self.assertIn(b" 401 ", raw.recv(128))
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            raw.sendall(
                b"POST /api/messages HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n"
                b"Authorization: Bearer " + token().encode() + b"\r\n\r\n"
            )
            self.assertIn(b" 411 ", raw.recv(128))
        self.assertIsNone(self.take(listener, 0.3))

    def test_an_unknown_key_asks_for_a_refresh_and_new_keys_apply(self):
        listener, port = self.listener(keys=jwks(kid="old-key"))
        self.assertEqual(post(port, activity(), authorization="Bearer " + token()), 401)
        deadline = time.monotonic() + 3
        while not listener.key_refresh_wanted():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        listener.update_keys(jwks())
        time.sleep(0.2)
        self.assertEqual(post(port, activity(), authorization="Bearer " + token()), 200)
        self.assertIsNotNone(self.take(listener))

    def test_the_child_runs_isolated_and_ends_with_its_parent_pipe(self):
        listener, port = self.listener()
        command = listener._command
        self.assertEqual(command[:4], (sys.executable, "-I", "-S", "-B"))
        self.assertTrue(command[4].endswith("ingress_child.py"))
        listener.close()
        self.assertIsNotNone(listener._process.poll())
        with self.assertRaises(IngressUnavailable):
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                listener.take(0.1)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=1).close()

    def test_a_taken_port_or_bad_configuration_fails_to_start(self):
        with socket.socket() as holder:
            holder.bind(("127.0.0.1", 0))
            holder.listen()
            port = holder.getsockname()[1]
            with self.assertRaises(IngressUnavailable):
                Ingress(port=port, audience=CLIENT, keys=jwks()).start(timeout=5)
        for audience, keys in (("not-a-guid", jwks()), (CLIENT, {"keys": []})):
            with self.subTest(audience=audience), self.assertRaises(IngressUnavailable):
                Ingress(port=free_port(), audience=audience, keys=keys).start(timeout=5)

    def test_one_listener_per_port_in_this_process(self):
        with ingress.claim(4001):
            with self.assertRaises(IngressUnavailable), ingress.claim(4001):
                pass
            with ingress.claim(4002):
                pass
        with ingress.claim(4001):
            pass
        self.assertTrue(os.path.exists(ingress._CHILD))


class ChildProcessTests(unittest.TestCase):
    def spy(self):
        spawned = []

        def popen(argv, **options):
            spawned.append((tuple(argv), dict(options)))
            return REAL_POPEN(argv, **options)

        return spawned, mock.patch.object(ingress.subprocess, "Popen", popen)

    @unittest.skipIf(os.name != "posix", "real POSIX sessions")
    def test_the_child_gets_a_closed_environment_its_own_session_and_the_root(self):
        spawned, popen = self.spy()
        port = free_port()
        inherited = {"BRANESPACE_TEST_SECRET": "must-not-leak", "HTTPS_PROXY": "http://x.invalid"}
        with mock.patch.dict(os.environ, inherited), popen:
            listener = Ingress(port=port, audience=CLIENT, keys=jwks())
            listener.start()
        self.addCleanup(listener.close)
        [(argv, options)] = spawned
        self.assertEqual(argv[1:4], ("-I", "-S", "-B"))
        self.assertEqual(set(options["env"]), {"PATH", "HOME", "TMPDIR", "LANG"})
        self.assertEqual(options["cwd"], os.path.abspath(os.sep))
        self.assertIs(options["start_new_session"], True)
        self.assertIs(options["close_fds"], True)
        self.assertNotIn("creationflags", options)
        pid = listener._process.pid
        self.assertEqual(os.getsid(pid), pid)
        self.assertEqual(post(port, activity(), authorization="Bearer " + token()), 200)

    @unittest.skipIf(os.name != "posix", "real POSIX process groups")
    def test_a_child_that_ignores_eof_is_killed_with_its_tree(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        record = Path(folder.name) / "pid"
        stub = Path(folder.name) / "stubborn_child.py"
        stub.write_text(STUBBORN_CHILD.format(record=str(record)))
        with mock.patch.object(ingress, "_CHILD", stub):
            listener = Ingress(port=free_port(), audience=CLIENT, keys=jwks())
        listener.start()
        grandchild = read_pid(record)
        self.addCleanup(kill_quietly, grandchild)
        started = time.monotonic()
        listener.close()
        self.assertLess(time.monotonic() - started, 6)
        self.assertIsNotNone(listener._process.poll())
        self.assertTrue(wait_dead(grandchild), "the grandchild survived the tree kill")

    @unittest.skipIf(os.name != "posix", "real POSIX sessions")
    def test_closing_stays_bounded_while_a_process_out_of_reach_holds_the_pipe(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        record = Path(folder.name) / "pid"
        stub = Path(folder.name) / "escaped_holder.py"
        stub.write_text(ESCAPED_HOLDER.format(record=str(record)))
        with mock.patch.object(ingress, "_CHILD", stub):
            listener = Ingress(port=free_port(), audience=CLIENT, keys=jwks())
        listener.start()
        holder = read_pid(record)

        def release():
            kill_quietly(holder)
            listener._reader.join(10)
            listener._process.stdout.close()

        self.addCleanup(release)
        started = time.monotonic()
        listener.close()
        # Closing the pipe would wait for the blocked reader, that is for the holder.
        self.assertLess(time.monotonic() - started, 6)
        self.assertIsNotNone(listener._process.poll())
        self.assertTrue(listener._reader.is_alive(), "the holder still keeps the pipe open")

    def test_closing_never_blocks_on_a_child_that_outlives_the_kill(self):
        listener = Ingress(port=free_port(), audience=CLIENT, keys=jwks())
        process = mock.Mock(pid=424242)
        process.wait.side_effect = subprocess.TimeoutExpired("python", 2)
        listener._process = process
        with mock.patch.object(ingress, "kill_process_tree") as kill:
            listener.close()
        kill.assert_called_once_with(process)
        self.assertEqual(process.wait.call_count, 2)
        process.stdin.close.assert_called_once_with()
        process.stdout.close.assert_called_once_with()

    def test_only_an_absolute_interpreter_is_started(self):
        with mock.patch.object(ingress.subprocess, "Popen", side_effect=AssertionError):
            for python in ("python3", "./python3", "", "C:\\Python314\\python.exe"):
                with self.subTest(python=python), self.assertRaises(IngressUnavailable):
                    Ingress(port=free_port(), audience=CLIENT, keys=jwks(), python=python).start()
            with mock.patch.object(native_process, "_system", return_value="win32"):
                for python in ("C:\\Python314\\python.bat", "\\\\server\\py\\python.exe"):
                    with self.subTest(python=python), self.assertRaises(IngressUnavailable):
                        listener = Ingress(
                            port=free_port(), audience=CLIENT, keys=jwks(), python=python
                        )
                        listener.start()


@unittest.skipIf(os.name != "posix", "Windows doubles drive real POSIX children")
class WindowsIngressTests(unittest.TestCase):
    def test_windows_child_gets_its_own_group_no_window_and_a_closed_block(self):
        processes = WindowsProcesses()
        port = free_port()
        with windows(processes):
            listener = Ingress(port=port, audience=CLIENT, keys=jwks(), python=WINDOWS_PYTHON)
            listener.start()
            self.addCleanup(listener.close)
            self.assertEqual(post(port, activity(), authorization="Bearer " + token()), 200)
            listener.close()
        [(argv, options)] = processes.spawned
        self.assertEqual(argv[:4], (WINDOWS_PYTHON, "-I", "-S", "-B"))
        self.assertEqual(options["creationflags"], CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW)
        self.assertIs(options["close_fds"], True)
        self.assertNotIn("start_new_session", options)
        self.assertEqual(options["cwd"], os.path.abspath(os.sep))
        environment = options["env"]
        self.assertEqual(
            set(environment),
            {"APPDATA", "COMSPEC", "LOCALAPPDATA", "PATH", "PATHEXT", "SYSTEMROOT", "TEMP"}
            | {"TMP", "USERPROFILE", "WINDIR"},
        )
        self.assertEqual(environment["PATH"], "C:\\Windows\\System32;C:\\Windows")
        self.assertEqual(environment["SYSTEMROOT"], "C:\\Windows")
        # The child ended at EOF: nothing to kill, so taskkill never ran.
        self.assertEqual(processes.taskkills, [])

    def test_a_windows_child_that_ignores_eof_is_killed_with_taskkill_tree(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        record = Path(folder.name) / "pid"
        stub = Path(folder.name) / "stubborn_child.py"
        stub.write_text(STUBBORN_CHILD.format(record=str(record)))
        processes = WindowsProcesses()
        with windows(processes), mock.patch.object(ingress, "_CHILD", stub):
            listener = Ingress(
                port=free_port(), audience=CLIENT, keys=jwks(), python=WINDOWS_PYTHON
            )
            listener.start()
            grandchild = read_pid(record)
            self.addCleanup(kill_quietly, grandchild)
            listener.close()
        [(command, options)] = processes.taskkills
        self.assertEqual(command, (TASKKILL, "/PID", str(listener._process.pid), "/T", "/F"))
        self.assertEqual(options["creationflags"], CREATE_NO_WINDOW)
        self.assertEqual(options["timeout"], 5)
        self.assertNotIn("BRANESPACE_TEST_SECRET", options["env"])
        self.assertIsNot(options.get("shell"), True)
        self.assertIsNotNone(listener._process.poll())
        self.assertTrue(wait_dead(grandchild), "taskkill /T must end the whole tree")


class BindTests(unittest.TestCase):
    def setUp(self):
        self.child = load_child()

    def test_loopback_only_and_socketserver_never_sets_reuse_itself(self):
        source = ingress._CHILD.read_text(encoding="utf-8")
        self.assertIn('Server(("127.0.0.1", config["port"]))', source)
        self.assertEqual(source.count("Server(("), 1)
        self.assertFalse(self.child.Server.allow_reuse_address)
        self.assertFalse(getattr(self.child.Server, "allow_reuse_port", False))
        # Why it must be False: TCPServer would set SO_REUSEADDR on Windows as well.
        self.assertTrue(http.server.ThreadingHTTPServer.allow_reuse_address)

    @unittest.skipIf(os.name != "posix", "POSIX socket semantics")
    def test_posix_keeps_reuse_address_yet_refuses_a_second_listener(self):
        first = self.child.Server(("127.0.0.1", 0))
        self.addCleanup(first.server_close)
        self.assertNotEqual(first.socket.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR), 0)
        self.assertEqual(first.server_address[0], "127.0.0.1")
        with self.assertRaises(OSError):
            self.child.Server(("127.0.0.1", first.server_address[1]))

    def test_windows_binds_for_exclusive_use_and_never_reuse_address(self):
        server = object.__new__(self.child.Server)
        server.socket = RecordingSocket()
        with (
            mock.patch.object(self.child, "_system", return_value="win32"),
            mock.patch.object(http.server.HTTPServer, "server_bind") as bind,
        ):
            server.server_bind()
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", -5)
        self.assertEqual(server.socket.options, [(socket.SOL_SOCKET, exclusive, 1)])
        self.assertNotIn(socket.SO_REUSEADDR, [option for _, option, _ in server.socket.options])
        self.assertEqual(exclusive, ~socket.SO_REUSEADDR if os.name == "nt" else -5)
        bind.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
