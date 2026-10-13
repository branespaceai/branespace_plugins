"""Fake network, listener and clock for the mailopoly skill tests, with reply builders.

A FakeNetwork hands out one scripted step per connection and records every phase each request
reaches; failures can be injected in connect(), request(), getresponse() or a body read. Replies
come as JSON or as SSE streams, chunked across line and CR LF boundaries, with priming events,
comments, notifications, server requests, foreign IDs, early ends, and silent or trickling
streams driven by the injected clock. Every script test also blocks real sockets; child processes
get GUARD. Python 3.9 or later, standard library only.
"""

from __future__ import annotations

import http.client
import json
import socket
from urllib.parse import parse_qsl

from mailopoly_harness.fakes_data import (
    FAKE_ACCESS,
    FAKE_CODE,
    FAKE_FRESH,
    FAKE_REFRESH,
    FAKE_SESSION,
    ISSUER,
    catalog,
)

ORIGIN = ISSUER
ENDPOINT = ORIGIN + "/mcp-server/"


class Phase:
    """A step that fails in one phase: connect, request, getresponse or read."""

    def __init__(self, phase, error):
        self.phase, self.error = phase, error


class FakeResponse:
    """A scripted reply handing out its body in chunks through read1. pace advances the clock
    per read (a trickle); silent_after makes the read after that many bytes wait out the socket
    timeout and raise socket.timeout."""

    def __init__(
        self,
        status=200,
        body=b"",
        headers=None,
        chunk=None,
        pace=0.0,
        silent_after=None,
        fail_read=None,
    ):
        self.status, self.body, self.chunk, self.pace = status, body, chunk, pace
        self.silent_after, self.fail_read, self.position, self.reads = silent_after, fail_read, 0, 0
        self.link = None
        self.headers = http.client.HTTPMessage()
        for name, value in headers.items() if isinstance(headers, dict) else headers or ():
            self.headers[name] = value

    def read1(self, size=-1):
        self.reads += 1
        clock = self.link.network.clock if self.link is not None else None
        if self.fail_read is not None and self.position > 0:
            raise self.fail_read
        if self.silent_after is not None and self.position >= self.silent_after:
            if clock is not None:
                clock.now += self.link.entry["timeouts"][-1]
            raise socket.timeout("silent")
        if clock is not None and self.pace:
            clock.now += self.pace
        count = len(self.body) - self.position if size is None or size < 0 else size
        count = min(count, self.chunk) if self.chunk else count
        if self.silent_after is not None:
            count = min(count, self.silent_after - self.position) or 1
        data = self.body[self.position : self.position + count]
        self.position += len(data)
        return data

    read = read1

    def close(self):
        pass


class FakeConnection:
    """One connection of a FakeNetwork: records every phase it reaches and every timeout."""

    def __init__(self, network, entry, step):
        self.network, self.entry, self.step = network, entry, step

    def _phase(self, name):
        self.entry["phase"] = name
        hook = self.network.hooks.get(name)
        if hook is not None:
            hook(self.entry)
        if isinstance(self.step, Phase) and self.step.phase == name:
            raise self.step.error

    def connect(self):
        self._phase("connect")

    def settimeout(self, seconds):
        self.entry["timeouts"].append(seconds)

    def request(self, method, target, body=None, headers=None):
        self.entry.update(method=method, target=target, body=body, headers=dict(headers or {}))
        self._phase("request")

    def getresponse(self):
        self._phase("getresponse")
        step = self.step
        if callable(step) and not isinstance(step, (FakeResponse, Phase)):
            step = self.step = step(self.entry)
        if isinstance(step, Phase) and step.phase == "read":
            step = FakeResponse(
                200, b'{"partial": ', {"Content-Type": "application/json"}, fail_read=step.error
            )
            step.position = 1
        step.link = self
        return step

    def close(self):
        self.entry["closed"] = True


class FakeNetwork:
    """Hands out scripted steps in order, one per connection, and records each request."""

    def __init__(self, *steps, hooks=None, clock=None):
        self.steps, self.requests, self.hooks, self.clock = (
            list(steps),
            [],
            dict(hooks or {}),
            clock,
        )

    def __call__(self, host, timeout, address=None):
        entry = {
            "host": host,
            "timeout": timeout,
            "address": address,
            "phase": None,
            "timeouts": [],
        }
        self.requests.append(entry)
        if not self.steps:
            raise AssertionError("unexpected request to " + host)
        return FakeConnection(self, entry, self.steps.pop(0))

    def bodies(self):
        """The JSON bodies of the M1 requests, parsed."""
        return [
            json.loads(r["body"])
            for r in self.requests
            if r.get("target") == "/mcp-server/" and r.get("body")
        ]

    def methods(self):
        return [m.get("method") for m in self.bodies()]

    def paths(self):
        return [(r.get("method"), r.get("target")) for r in self.requests]

    def form(self, index):
        return dict(parse_qsl(self.requests[index]["body"].decode("ascii"), keep_blank_values=True))


class FakeResolver:
    def __init__(self, answers=None):
        self.answers, self.asked = answers if answers is not None else ["8.8.8.8"], []

    def __call__(self, host, port, type=None):
        self.asked.append((host, port, type))
        if isinstance(self.answers, BaseException):
            raise self.answers
        return [
            (socket.AF_INET6 if ":" in a else socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port))
            for a in self.answers
        ]


class FakeClock:
    def __init__(self, start=1000.0, step=0.0):
        self.now, self.step = start, step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


class FakeSocket:
    """One accepted connection of a FakeListener: a raw request and the page sent back."""

    def __init__(self, request):
        self.request, self.sent, self.closed = request, b"", False

    def recv(self, size):
        data, self.request = self.request[:size], self.request[size:]
        return data

    def sendall(self, data):
        self.sent += data

    def settimeout(self, seconds):
        pass

    def close(self):
        self.closed = True


class FakeListener:
    """Hands out scripted raw requests; an empty queue waits out the time (deadline)."""

    def __init__(self, requests, clock=None):
        self.requests, self.clock, self.accepted, self.closed = list(requests), clock, [], False

    def __call__(self):
        return self

    def accept(self, timeout):
        if not self.requests:
            if self.clock is not None:
                self.clock.now += timeout
            raise socket.timeout("no callback")
        connection = FakeSocket(self.requests.pop(0))
        self.accepted.append(connection)
        return connection

    def close(self):
        self.closed = True


def callback_request(query, host="127.0.0.1:41735", path="/callback", method="GET", extra=""):
    return (
        method + " " + path + "?" + query + " HTTP/1.1\r\nHost: " + host + "\r\n" + extra + "\r\n"
    ).encode("ascii")


def message(result=None, ident=1, error=None):
    value = {"jsonrpc": "2.0", "id": ident}
    value.update({"error": error} if error is not None else {"result": result})
    return value


def json_reply(value, status=200, headers=None, session=None, chunk=None):
    body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
    head = {"Content-Type": "application/json"}
    head.update({"Mcp-Session-Id": session} if session else {})
    head.update(headers or {})
    return FakeResponse(status, body, head, chunk)


def sse_body(*events, newline="\n", prime=False, comment=False):
    """An event stream: each event a JSON-RPC message (dict) or raw text (str) for data."""
    lines = []
    if prime:  # MCP 2025-11-25: a priming event is an event ID and an empty data field
        lines += ["id: 0", "data:", "retry: 1000", ""]
    if comment:
        lines += [": keep-alive", ""]
    for event in events:
        text = event if isinstance(event, str) else json.dumps(event)
        lines += ["event: message"] + ["data: " + part for part in text.split("\n")] + [""]
    return (newline.join(lines) + newline).encode("utf-8")


def sse_reply(
    *events, status=200, session=None, chunk=None, newline="\n", prime=False, comment=False, **kw
):
    head = {"Content-Type": "text/event-stream"}
    head.update({"Mcp-Session-Id": session} if session else {})
    body = sse_body(*events, newline=newline, prime=prime, comment=comment)
    return FakeResponse(status, body, head, chunk, **kw)


def status_reply(status, body=b"", headers=None):
    return FakeResponse(status, body, headers or {})


def accepted():
    return FakeResponse(202, b"", {})


def deleted(status=204):
    return FakeResponse(status, b"", {})


def initialize_result(version="2025-11-25", instructions=None, server=None, capabilities=None):
    result = {
        "protocolVersion": version,
        "capabilities": capabilities or {"tools": {"listChanged": True}},
    }
    result["serverInfo"] = server or {"name": "Mailopoly MCP (fake)", "version": "1.0.0"}
    if instructions is not None:
        result["instructions"] = instructions
    return result


def init_reply(
    version="2025-11-25", session=FAKE_SESSION, instructions=None, server=None, sse=False
):
    value = message(initialize_result(version, instructions, server), 1)
    return sse_reply(value, session=session) if sse else json_reply(value, session=session)


def page_reply(tools, ident=2, cursor=None, sse=False):
    result = {"tools": tools}
    if cursor is not None:
        result["nextCursor"] = cursor
    value = message(result, ident)
    return sse_reply(value) if sse else json_reply(value)


def tool_result(text=None, structured=None, is_error=None, blocks=()):
    result = {"content": [{"type": "text", "text": text}] if text is not None else []}
    result["content"] += list(blocks)
    if structured is not None:
        result["structuredContent"] = structured
    if is_error is not None:
        result["isError"] = is_error
    return result


def call_reply(result, ident=3, sse=False, **kw):
    value = message(result, ident)
    return sse_reply(value, **kw) if sse else json_reply(value, **kw)


def session_steps(tools=None, session=FAKE_SESSION, pages=None, version="2025-11-25"):
    """initialize, initialized and the tools/list page(s), IDs 1, -, 2, ..."""
    steps = [init_reply(version=version, session=session), accepted()]
    if pages is None:
        pages = [catalog() if tools is None else tools]
    for index, page in enumerate(pages):
        cursor = "cursor-" + str(index + 1) if index + 1 < len(pages) else None
        steps.append(page_reply(page, 2 + index, cursor))
    return steps


def token_reply(
    access=FAKE_FRESH, refresh=None, expires_in=3600, scope="read write", status=200, **fields
):
    value = {"access_token": access, "token_type": "Bearer"}
    value.update({"expires_in": expires_in} if expires_in is not None else {})
    value.update({"refresh_token": refresh} if refresh is not None else {})
    value.update({"scope": scope} if scope is not None else {})
    value.update(fields)
    return json_reply(value, status)


def oauth_reply(status, error):
    return json_reply({"error": error, "error_description": "private-mailopoly-error-text"}, status)


def prm(**fields):
    value = {"resource": ORIGIN + "/mcp-server", "authorization_servers": [ORIGIN]}
    value.update(
        scopes_supported=["read", "write", "send", "openid", "email"],
        bearer_methods_supported=["header"],
    )
    value.update(fields)
    return {key: item for key, item in value.items() if item is not None}


def server_metadata(**fields):
    value = {"issuer": ORIGIN, "authorization_endpoint": ORIGIN + "/mcp/oauth/authorize"}
    value.update(
        token_endpoint=ORIGIN + "/mcp/oauth/token",
        registration_endpoint=ORIGIN + "/mcp/oauth/register",
    )
    value.update(
        revocation_endpoint=ORIGIN + "/mcp/oauth/revoke", response_types_supported=["code"]
    )
    value.update(grant_types_supported=["authorization_code", "refresh_token"])
    value.update(
        code_challenge_methods_supported=["S256"], scopes_supported=["read", "write", "send"]
    )
    value.update(
        token_endpoint_auth_methods_supported=["none", "client_secret_post", "client_secret_basic"]
    )
    value.update(fields)
    return {key: item for key, item in value.items() if item is not None}


def registration(client_id="fake-registered-client-id", status=201, **fields):
    value = {"client_id": client_id, "token_endpoint_auth_method": "none"}
    value.update(
        redirect_uris=["http://127.0.0.1:41735/callback"],
        grant_types=["authorization_code", "refresh_token"],
    )
    value.update(fields)
    return json_reply({key: item for key, item in value.items() if item is not None}, status)


SECRETS = {"access_token": FAKE_ACCESS, "fresh": FAKE_FRESH, "refresh_token": FAKE_REFRESH}
SECRETS.update(session_id=FAKE_SESSION, code=FAKE_CODE)

# Runs in a child before the script, which then sees the same flags and sealed environment but
# cannot open a connection or look up a name: any attempt ends the child with exit code 99. With
# "home" the account home is reported as HOME, so a disposable home stands in for the account.
GUARD = """\
import os, socket, sys
def _blocked(*arguments, **keywords):
    sys.stderr.write("a script test tried to use the network\\n")
    raise SystemExit(99)
class _BlockedSocket(socket.socket):
    def __init__(self, *arguments, **keywords):
        _blocked()
socket.socket = _BlockedSocket
for _name in ("create_connection", "getaddrinfo", "gethostbyname"):
    setattr(socket, _name, _blocked)
if sys.argv[1] == "home":
    import pwd
    class _Account:
        pw_dir = os.environ.get("HOME")
    pwd.getpwuid = lambda uid: _Account
_path = sys.argv[2]
sys.argv = sys.argv[2:]
with open(_path, encoding="ascii") as _source:
    _code = compile(_source.read(), _path, "exec")
exec(_code, {"__name__": "__main__", "__file__": _path})
"""
# A narrower guard for the one real-listener test: an AF_INET socket bound to 127.0.0.1 only;
# lookups and every other address still end the child.
LOOPBACK_GUARD = GUARD.replace(
    "class _BlockedSocket(socket.socket):\n    def __init__(self, *arguments, **keywords):\n        _blocked()\n",
    "class _BlockedSocket(socket.socket):\n    def bind(self, address):\n"
    "        if self.family != socket.AF_INET or address[0] != '127.0.0.1':\n            _blocked()\n"
    "        return super().bind(address)\n    def connect(self, address):\n        _blocked()\n",
)
