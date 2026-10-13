"""The user's own sign-in (4.3): terminal only, PKCE, one loopback callback, checks, save."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qsl, urlencode, urlsplit

from tests.fakes import (
    ACCOUNT,
    FAKE_ACCESS,
    FAKE_ROTATED,
    HOST,
    READ_A,
    READ_B,
    READ_CHANGES,
    READ_SCOPES,
    WRITE_SCOPES,
    FakeClock,
    ScriptTestCase,
    Turn,
    error,
    token,
    user,
)
from tests.support import SKILL_DIR, load

CLIENT = "typed-public-client-id-0001"
PORT = 54321
WRITE_CHANGES = (".config/branespace-zoom", ".config/branespace-zoom/write.*")
SIGNIN_CHANGES = READ_CHANGES + (".config/branespace-zoom/read.*",)


class Answers:
    """The user's typed answers, in order; records every prompt."""

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.answers.pop(0)


class FakeClient:
    """One browser connection: a scripted request in small pieces, and what it was sent."""

    def __init__(self, request):
        self.request, self.sent, self.closed = request, b"", False

    def recv(self, size):
        chunk, self.request = self.request[: min(size, 100)], self.request[min(size, 100) :]
        return chunk

    def sendall(self, data):
        self.sent += data

    def close(self):
        self.closed = True


class FakeListener:
    """Stands in for the 127.0.0.1 listener; each accept makes the next scripted request from the
    authorize address the script printed."""

    def __init__(self, said, *makers):
        self.said, self.makers, self.port, self.closed, self.clients = (
            said,
            list(makers),
            PORT,
            False,
            [],
        )
        self.timeouts = []

    def __call__(self):
        return self

    def query(self):
        lines = [line for line in self.said if line.startswith("https://zoom.us/oauth/authorize?")]
        return dict(parse_qsl(urlsplit(lines[-1]).query))

    def accept(self, timeout):
        self.timeouts.append(timeout)
        if not self.makers:
            raise OSError("timed out")
        client = FakeClient(self.makers.pop(0)(self.query()))
        self.clients.append(client)
        return client

    def close(self):
        self.closed = True


def callback(query, path="/callback", host=f"127.0.0.1:{PORT}", method="GET", **fields):
    values = {"code": "fake-authorization-code", "state": query["state"]}
    values.update(fields)
    target = path + "?" + urlencode({k: v for k, v in values.items() if v is not None})
    return (method + " " + target + " HTTP/1.1\r\nHost: " + host + "\r\n\r\n").encode("ascii")


class SignInTests(ScriptTestCase):
    def sign_in(
        self, *steps, answers=(CLIENT, "yes"), makers=(callback,), allowed=SIGNIN_CHANGES, **hooks
    ):
        said = []
        listener = FakeListener(said, *makers)
        ask = Answers(*answers)
        hooks.setdefault("terminal", lambda: True)
        result = self.run_script(
            "rest",
            ["sign-in"],
            *steps,
            allowed=allowed,
            say=said.append,
            ask=ask,
            listener=listener,
            **hooks,
        )
        return result, SimpleNamespace(said=said, listener=listener, ask=ask)

    def test_the_read_sign_in_saves_after_the_typed_yes(self):
        os.unlink(str(self.folder / "read.json"))
        (code, envelope, network, text), seen = self.sign_in(token(refresh=FAKE_ROTATED), user())
        self.assertEqual(code, 0, text)
        self.assertEqual(
            envelope["data"],
            {
                "credential": "saved",
                "route": "user",
                "app": "read",
                "scopes": sorted(READ_SCOPES.split(" ")),
            },
        )
        self.assertFalse(envelope["untrusted"])
        self.assertEqual(
            seen.ask.prompts,
            ["Public client ID of your Zoom app: ", "Save this sign-in? Type yes: "],
        )
        query = seen.listener.query()
        redirect = f"http://127.0.0.1:{PORT}/callback"
        self.assertEqual(
            sorted(query),
            [
                "client_id",
                "code_challenge",
                "code_challenge_method",
                "redirect_uri",
                "response_type",
                "scope",
                "state",
            ],
        )
        self.assertEqual(
            (query["response_type"], query["client_id"], query["redirect_uri"]),
            ("code", CLIENT, redirect),
        )
        self.assertEqual((query["code_challenge_method"], query["scope"]), ("S256", READ_SCOPES))
        self.assertRegex(query["state"], "^[A-Za-z0-9_-]{22}$")
        form = network.form(0)
        self.assertEqual(
            sorted(form), ["client_id", "code", "code_verifier", "grant_type", "redirect_uri"]
        )
        self.assertEqual(
            (form["grant_type"], form["code"], form["client_id"], form["redirect_uri"]),
            ("authorization_code", "fake-authorization-code", CLIENT, redirect),
        )
        self.assertRegex(form["code_verifier"], "^[A-Za-z0-9_-]{64}$")
        digest = (
            base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest())
            .decode()
            .rstrip("=")
        )
        self.assertEqual(query["code_challenge"], digest)
        first, second = network.requests
        self.assertEqual(
            (first["host"], first["target"], "Authorization" in first["headers"]),
            ("zoom.us", "/oauth/token", False),
        )
        self.assertEqual(
            (second["target"], second["headers"]["Authorization"]),
            ("/v2/users/me", "Bearer " + FAKE_ACCESS),
        )
        self.assertEqual(envelope["calls"][0]["grant"], "authorization_code")
        saved = self.credential()
        self.assertEqual(
            saved,
            {
                "account_id": ACCOUNT,
                "client_id": CLIENT,
                "refresh_token": FAKE_ROTATED,
                "user_id": HOST,
            },
        )
        self.assertEqual(stat.S_IMODE((self.folder / "read.json").stat().st_mode), 0o600)
        page = seen.listener.clients[0].sent.decode("ascii")
        self.assertTrue(page.startswith("HTTP/1.1 200 OK\r\n"))
        for header in (
            "Content-Type: text/plain; charset=utf-8",
            "Cache-Control: no-store",
            "Referrer-Policy: no-referrer",
            "Connection: close",
        ):
            self.assertIn(header + "\r\n", page)
        self.assertTrue(page.endswith("\r\n\r\nSign-in received. Return to the terminal.\n"))
        self.assertTrue(seen.listener.closed and seen.listener.clients[0].closed)
        self.assertIn("Zoom user ID " + HOST + ", account ID " + ACCOUNT, seen.said)
        self.assertIn('Display name "Example Host"', seen.said)
        joined = "\n".join(seen.said)
        for secret in (FAKE_ROTATED, FAKE_ACCESS, form["code_verifier"]):
            self.assertNotIn(secret, joined + text)

    def test_stale_temporary_file_and_marker_are_removed(self):
        self.write_file("read.json.tmp", b"stale")
        self.write_file("read.pending", b"stale")
        (code, envelope, network, text), _ = self.sign_in(token(refresh=FAKE_ROTATED), user())
        self.assertEqual(code, 0, text)
        self.assertEqual(
            sorted(p.name for p in self.folder.iterdir()), ["local.key", "read.json", "read.lock"]
        )

    def test_other_requests_get_a_404_and_the_wait_goes_on(self):
        strays = (
            lambda q: callback(q, path="/other"),
            lambda q: callback(q, host=f"localhost:{PORT}"),
            lambda q: callback(q, host="127.0.0.1:9"),
            lambda q: callback(q, method="POST"),
            lambda q: b"GET /callback HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n\r\n" % PORT,
            lambda q: (
                b"GET /callback?code=x&state="
                + q["state"].encode()
                + b" HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nX: " % PORT
                + b"y" * 9000
                + b"\r\n\r\n"
            ),
            lambda q: b"\xff\xfe garbage\r\n\r\n",
            lambda q: b"GET /callback?code=x",
        )
        (code, envelope, network, text), seen = self.sign_in(
            token(refresh=FAKE_ROTATED), user(), makers=strays + (callback,)
        )
        self.assertEqual(code, 0, text)
        for client in seen.listener.clients[:-1]:
            self.assertTrue(client.sent.startswith(b"HTTP/1.1 404 Not Found\r\n"), client.sent)
            self.assertTrue(client.sent.endswith(b"Not found.\n"))
        self.assertEqual(len(seen.listener.clients), len(strays) + 1)

    def test_ten_strays_or_a_bad_callback_refuse_and_save_nothing(self):
        before = (self.folder / "read.json").read_bytes()
        stray = lambda q: callback(q, path="/favicon.ico")  # noqa: E731
        (result, seen) = self.sign_in(makers=(stray,) * 10 + (callback,))
        self.assertError(result, "signin_refused", 4)
        self.assertEqual((len(seen.listener.clients), result[2].requests), (10, []))
        for fields in (
            {"state": "wrong-state-value-00000"},
            {"state": None},
            {"error": "access_denied"},
            {"code": "x" * 2049},
            {"code": ""},
            {"code": "has space"},
        ):
            (result, seen) = self.sign_in(makers=(lambda q, f=fields: callback(q, **f),))
            self.assertError(result, "signin_refused", 4)
            self.assertTrue(
                seen.listener.clients[0].sent.startswith(b"HTTP/1.1 400 Bad Request\r\n"), fields
            )
            self.assertEqual(result[2].requests, [], fields)
        twice = (
            "GET /callback?code=a&code=b&state={} HTTP/1.1\r\nHost: 127.0.0.1:"
            + str(PORT)
            + "\r\n\r\n"
        )
        self.assertError(
            self.sign_in(makers=(lambda q: twice.format(q["state"]).encode(),))[0],
            "signin_refused",
            4,
        )
        self.assertEqual((self.folder / "read.json").read_bytes(), before)

    def test_the_wait_ends_after_600_seconds(self):
        (result, seen) = self.sign_in(makers=())
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(seen.listener.timeouts, [600.0])
        self.assertTrue(seen.listener.closed)
        stray = lambda q: callback(q, path="/x")  # noqa: E731
        (result, seen) = self.sign_in(makers=(stray,) * 5, clock=FakeClock(step=150.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertLess(len(seen.listener.clients), 5)
        self.assertEqual(result[2].requests, [])

    def test_answers_typed_in_the_terminal(self):
        before = (self.folder / "read.json").read_bytes()
        for client in ("", "has:colon", "has space", "x" * 257):
            (result, seen) = self.sign_in(answers=(client,))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((seen.listener.clients, seen.said), ([], []))
        for answer in ("no", "Yes", "yes ", ""):
            (result, seen) = self.sign_in(
                token(refresh=FAKE_ROTATED), user(), answers=(CLIENT, answer)
            )
            self.assertError(result, "input_invalid", 2)
            self.assertEqual(len(result[2].requests), 2)
        self.assertEqual((self.folder / "read.json").read_bytes(), before)

    def test_exchange_failures_and_scope_problems_save_nothing(self):
        before = (self.folder / "read.json").read_bytes()
        body = json.dumps({"reason": "private-zoom-error-text", "error": "invalid_grant"}).encode()
        (result, _) = self.sign_in(error(400, body=body))
        self.assertError(result, "signin_refused", 4)
        self.assertEqual(result[1]["error"]["oauth_error"], "invalid_grant")
        self.assertError(self.sign_in(token())[0], "bad_response", 1)
        self.assertError(self.sign_in(error(503))[0], "zoom_unavailable", 8)
        excess = self.sign_in(
            token(scope=READ_SCOPES + " meeting:write:meeting", refresh=FAKE_ROTATED)
        )[0]
        self.assertError(excess, "scope_excess", 4)
        self.assertEqual(len(excess[2].requests), 1, "no identity request")
        missing = READ_SCOPES.replace(" meeting:read:meeting", "")
        self.assertError(
            self.sign_in(token(scope=missing, refresh=FAKE_ROTATED))[0], "scope_missing", 4
        )
        self.assertError(
            self.sign_in(token(refresh=FAKE_ROTATED), user(identifier="bad id!"))[0],
            "bad_response",
            1,
        )
        self.assertEqual((self.folder / "read.json").read_bytes(), before)

    def test_terminal_and_workspace_rules(self):
        (result, seen) = self.sign_in(terminal=lambda: False)
        self.assertError(result, "terminal_required", 2)
        self.assertEqual((seen.ask.prompts, seen.said), ([], []))
        turn = Turn(self.temp)
        for hooks in (
            turn.hooks("zoom_rest.py"),
            {"cwd": str(self.temp), "script": str(turn.skill / "zoom_rest.py")},
            {"cwd": str(turn.work)},
        ):
            (result, seen) = self.sign_in(**hooks)
            self.assertError(result, "terminal_required", 2)
            self.assertEqual(seen.ask.prompts, [])

    def test_a_listener_that_cannot_bind_is_a_network_error(self):
        def broken():
            raise OSError("no port")

        said, ask = [], Answers(CLIENT)
        result = self.run_script(
            "rest", ["sign-in"], terminal=lambda: True, say=said.append, ask=ask, listener=broken
        )
        self.assertError(result, "network_error", 8)
        self.assertEqual(said, [])


class WriteSignInTests(ScriptTestCase):
    def sign_in(self, *steps, answers=(CLIENT, "yes")):
        self.said = []
        hooks = {"say": self.said.append, "ask": Answers(*answers), "terminal": lambda: True}
        hooks["listener"] = FakeListener(self.said, callback)
        return self.run_script("write", ["sign-in"], *steps, allowed=WRITE_CHANGES, **hooks)

    def test_the_write_app_pins_the_same_host_as_a_route_a_read_app(self):
        code, envelope, network, text = self.sign_in(
            token(scope=WRITE_SCOPES, refresh=FAKE_ROTATED), user()
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            (envelope["data"]["app"], envelope["data"]["scopes"]),
            ("write", sorted(WRITE_SCOPES.split(" "))),
        )
        self.assertEqual(
            self.credential("write.json"),
            {
                "account_id": ACCOUNT,
                "client_id": CLIENT,
                "refresh_token": FAKE_ROTATED,
                "user_id": HOST,
            },
        )
        self.assertEqual(self.credential(), READ_A, "the read file is untouched")
        query = FakeListener(self.said).query()
        self.assertEqual((query["scope"], query["client_id"]), (WRITE_SCOPES, CLIENT))

    def test_another_host_than_the_read_app_is_refused(self):
        self.write_file("read.json", dict(READ_A, user_id="SomeoneElse"))
        result = self.sign_in(token(scope=WRITE_SCOPES, refresh=FAKE_ROTATED), user())
        self.assertError(result, "host_mismatch", 4)
        self.assertFalse((self.folder / "write.json").exists())
        self.write_file("read.json", dict(READ_A, account_id="OtherAccount"))
        self.assertError(
            self.sign_in(token(scope=WRITE_SCOPES, refresh=FAKE_ROTATED), user()),
            "host_mismatch",
            4,
        )

    def test_a_route_b_or_missing_read_app_does_not_pin(self):
        self.write_file("read.json", dict(READ_B, host_user="OtherHost"))
        self.assertEqual(
            self.sign_in(token(scope=WRITE_SCOPES, refresh=FAKE_ROTATED), user())[0], 0
        )
        os.unlink(str(self.folder / "read.json"))
        os.unlink(str(self.folder / "write.json"))
        self.assertEqual(
            self.sign_in(token(scope=WRITE_SCOPES, refresh=FAKE_ROTATED), user())[0], 0
        )

    def test_read_scopes_on_the_write_app_are_excess(self):
        result = self.sign_in(
            token(scope=WRITE_SCOPES + " meeting:read:list_meetings", refresh=FAKE_ROTATED)
        )
        self.assertError(result, "scope_excess", 4)
        self.assertEqual(result[1]["error"]["scopes"], ["meeting:read:list_meetings"])
        self.assertFalse((self.folder / "write.json").exists())


class ListenerUnitTests(unittest.TestCase):
    def setUp(self):
        rest = load("rest")
        self.signin = rest.module(rest.SIGNIN_SPEC)

    def test_the_listener_binds_127_0_0_1_port_0_only(self):
        calls = []

        class Recorder:
            def __init__(self, family, kind):
                calls.append(("socket", family, kind))

            def bind(self, address):
                calls.append(("bind", address))

            def listen(self, backlog):
                calls.append(("listen", backlog))

            def getsockname(self):
                return ("127.0.0.1", 50123)

            def close(self):
                calls.append(("close",))

        fake = SimpleNamespace(socket=Recorder, AF_INET=2, SOCK_STREAM=1)
        with mock.patch.object(self.signin, "socket", fake):
            listener = self.signin.Listener()
        self.assertEqual(listener.port, 50123)
        self.assertEqual(calls, [("socket", 2, 1), ("bind", ("127.0.0.1", 0)), ("listen", 4)])

    def test_pkce_values(self):
        verifier, challenge, state = self.signin.pkce()
        self.assertRegex(verifier, "^[A-Za-z0-9_-]{64}$")
        self.assertRegex(state, "^[A-Za-z0-9_-]{22}$")
        expected = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        self.assertEqual(challenge, expected)
        self.assertNotEqual(self.signin.pkce()[0], verifier)


# A narrower guard than the script tests': only AF_INET sockets bound or connected to 127.0.0.1;
# every other address, family and name lookup ends the child with exit code 99.
LOOPBACK_GUARD = """\
import socket, sys
_Real = socket.socket
def _blocked(*arguments, **keywords):
    sys.stderr.write("the listener test tried another address\\n")
    raise SystemExit(99)
class _Loopback(_Real):
    def __init__(self, family=socket.AF_INET, type=socket.SOCK_STREAM, proto=0, fileno=None):
        if family != socket.AF_INET:
            _blocked()
        _Real.__init__(self, family, type, proto, fileno)
    def bind(self, address):
        if address[0] != "127.0.0.1":
            _blocked()
        return _Real.bind(self, address)
    def connect(self, address):
        if address[0] != "127.0.0.1":
            _blocked()
        return _Real.connect(self, address)
socket.socket = _Loopback
for _name in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex"):
    setattr(socket, _name, _blocked)
"""
CHILD = """\
import importlib.util, json, threading, time
spec = importlib.util.spec_from_file_location("zoom_signin", sys.argv[1])
signin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(signin)
listener = signin.Listener()
bound, state, replies = list(listener.socket.getsockname()), "S" * 22, []
def browser(request):
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.connect(("127.0.0.1", listener.port))
    connection.sendall(request.encode("ascii"))
    data = b""
    while True:
        chunk = connection.recv(4096)
        if not chunk:
            break
        data += chunk
    connection.close()
    replies.append(data.decode("ascii"))
def visits():
    host = "Host: 127.0.0.1:%d\\r\\n\\r\\n" % listener.port
    browser("GET /favicon.ico HTTP/1.1\\r\\n" + host)
    browser("GET /callback?code=fake-code&state=" + state + " HTTP/1.1\\r\\n" + host)
thread = threading.Thread(target=visits)
thread.start()
code = signin.wait(listener, state, time.monotonic)
listener.close()
thread.join(30)
print(json.dumps({"code": code, "bound": bound, "replies": replies}))
"""


class RealListenerTests(unittest.TestCase):
    """The only test that lets the real listener bind: a child with the loopback-only guard."""

    def test_the_real_listener_answers_one_callback_on_127_0_0_1(self):
        temp = Path(tempfile.mkdtemp(prefix="zoom-listener-")).resolve()
        self.addCleanup(shutil.rmtree, str(temp), True)
        copy = temp / "zoom_signin.py"
        shutil.copyfile(str(SKILL_DIR / "zoom_signin.py"), str(copy))
        command = [sys.executable, "-I", "-S", "-B", "-c", LOOPBACK_GUARD + CHILD, str(copy)]
        result = subprocess.run(
            command,
            cwd=str(temp),
            env={"PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
        )
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        value = json.loads(result.stdout)
        self.assertEqual((value["code"], value["bound"][0]), ("fake-code", "127.0.0.1"))
        self.assertTrue(value["replies"][0].startswith("HTTP/1.1 404 Not Found\r\n"))
        self.assertTrue(value["replies"][1].startswith("HTTP/1.1 200 OK\r\n"))
        self.assertTrue(value["replies"][1].endswith("Sign-in received. Return to the terminal.\n"))
        self.assertEqual(sorted(p.name for p in temp.iterdir()), ["zoom_signin.py"])

    def test_the_guard_refuses_other_addresses(self):
        for program in (
            "socket.socket(socket.AF_INET6, socket.SOCK_STREAM)",
            "socket.socket().bind(('0.0.0.0', 0))",
            "socket.getaddrinfo('localhost', 80)",
            "socket.socket().connect(('192.0.2.1', 443))",
        ):
            command = [sys.executable, "-I", "-S", "-B", "-c", LOOPBACK_GUARD + program]
            result = subprocess.run(
                command,
                env={"PATH": "/usr/bin:/bin"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 99, program)


if __name__ == "__main__":
    unittest.main()
