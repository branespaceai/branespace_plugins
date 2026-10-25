"""Fake network for the higgsfield skill tests: the API connection with explicit phases, the
download connections, the resolver, the clock, and reply builders.

A FakeNetwork hands out one scripted step per API connection and records every phase each
request reaches; a failure can be injected in connect(), request(), getresponse() or a body
read. FakeDownloads does the same for output hosts, per checked address. Every script test also
blocks real sockets, processes and libraries; child processes get GUARD. Python 3.9 or later,
standard library only.
"""

import http.client
import json
import socket

API = "https://api.higgsfield.ai"


class Phase:
    """A step that fails in one phase: connect, request, getresponse or read."""

    def __init__(self, phase, error):
        self.phase, self.error = phase, error


class FakeResponse:
    """A scripted reply handing out its body in chunks through read1 and read."""

    def __init__(self, status=200, body=b"", headers=None, chunk=None, fail_read=None, pace=0.0):
        self.status, self.body, self.chunk, self.fail_read = status, body, chunk, fail_read
        self.position, self.reads, self.pace, self.link = 0, 0, pace, None
        self.headers = http.client.HTTPMessage()
        for name, value in headers.items() if isinstance(headers, dict) else headers or ():
            self.headers[name] = value

    def read1(self, size=-1):
        self.reads += 1
        if self.fail_read is not None and self.position > 0:
            raise self.fail_read
        clock = getattr(self.link, "clock", None)
        if clock is not None and self.pace:
            clock.now += self.pace
        count = len(self.body) - self.position if size is None or size < 0 else size
        count = min(count, self.chunk) if self.chunk else count
        data = self.body[self.position : self.position + count]
        self.position += len(data)
        return data

    read = read1

    def close(self):
        pass


class FakeConnection:
    """One API connection of a FakeNetwork: records every phase it reaches."""

    def __init__(self, network, entry, step):
        self.network, self.entry, self.step, self.clock = network, entry, step, network.clock

    def _phase(self, name):
        self.entry["phase"] = name
        hook = self.network.hooks.get(name)
        if hook is not None:
            hook(self.entry)
        if isinstance(self.step, Phase) and self.step.phase == name:
            raise self.step.error

    def connect(self):
        self._phase("connect")

    def request(self, method, target, body=None, headers=None):
        self.entry.update(method=method, target=target, body=body, headers=dict(headers or {}))
        self._phase("request")

    def getresponse(self):
        self._phase("getresponse")
        step = self.step
        if callable(step) and not isinstance(step, (FakeResponse, Phase)):
            step = self.step = step(self.entry)
        if isinstance(step, Phase) and step.phase == "read":
            step = FakeResponse(200, b'{"partial": ', {"Content-Type": "application/json"})
            step.fail_read, step.position = self.step.error, 1
        step.link = self
        return step

    def close(self):
        self.entry["closed"] = True


class FakeNetwork:
    """Hands out scripted steps in order, one per API connection, and records each request."""

    def __init__(self, *steps, hooks=None, clock=None):
        self.steps, self.requests, self.hooks, self.clock = (
            list(steps),
            [],
            dict(hooks or {}),
            clock,
        )

    def __call__(self, host, timeout):
        entry = {"host": host, "timeout": timeout, "phase": None}
        self.requests.append(entry)
        if not self.steps:
            raise AssertionError("unexpected request to " + host)
        return FakeConnection(self, entry, self.steps.pop(0))

    def targets(self):
        return [(r.get("method"), r.get("target")) for r in self.requests]

    def bodies(self):
        return [r.get("body") for r in self.requests]


class FakeResolver:
    """getaddrinfo: per host a list of addresses (or an exception); records each lookup."""

    def __init__(self, answers=None, default=("93.184.215.14",)):
        self.answers, self.default, self.asked = dict(answers or {}), default, []

    def __call__(self, host, port, type=None):
        self.asked.append((host, port, type))
        found = self.answers.get(host, self.default)
        if isinstance(found, BaseException):
            raise found
        family = lambda a: socket.AF_INET6 if ":" in a else socket.AF_INET  # noqa: E731
        return [(family(a), socket.SOCK_STREAM, 6, "", (a, port)) for a in found]


class FakeDownload:
    """One download connection: connect() may fail as scripted for its address."""

    def __init__(self, downloads, host, address, connect_timeout, timeout):
        self.downloads, self.host, self.address = downloads, host, address
        self.entry = {"host": host, "address": address, "connect_timeout": connect_timeout}
        self.entry.update(timeout=timeout, timeouts=[])
        self.clock = downloads.clock
        downloads.connections.append(self.entry)

    def connect(self):
        failure = self.downloads.failures.get((self.host, self.address))
        if failure is not None:
            raise failure() if isinstance(failure, type) else failure
        self.entry["connected"] = True

    def settimeout(self, seconds):
        self.entry["timeouts"].append(seconds)

    def request(self, method, target, headers=None, body=None):
        self.entry.update(method=method, target=target, headers=dict(headers or {}), body=body)
        if not self.downloads.replies:
            raise AssertionError("unexpected download from " + self.host)
        self.reply = self.downloads.replies.pop(0)
        self.reply.link = self

    def getresponse(self):
        return self.reply

    def close(self):
        self.entry["closed"] = True


class FakeDownloads:
    """The download factory: scripted replies in order, connect failures per (host, address)."""

    def __init__(self, *replies, failures=None, clock=None):
        self.replies, self.failures, self.clock = list(replies), dict(failures or {}), clock
        self.connections = []

    def __call__(self, host, address, connect_timeout, timeout):
        return FakeDownload(self, host, address, connect_timeout, timeout)


class FakeClock:
    def __init__(self, start=1000.0, step=0.0):
        self.now, self.step = start, step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


def json_reply(value, status=200, headers=None, chunk=None, correlation=None):
    body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
    head = {"Content-Type": "application/json"}
    head.update({"X-Correlation-ID": correlation} if correlation else {})
    head.update(headers or {})
    return FakeResponse(status, body, head, chunk)


def estimate_reply(usd="0.035", credits="0.560", **keywords):
    return json_reply({"usd": usd, "credits": credits}, **keywords)


def error_reply(status, detail="private-higgsfield-error-text", **keywords):
    return json_reply({"detail": detail}, status, **keywords)


def submit_reply(request_id, status="queued", http=200, **fields):
    value = {"status": status, "request_id": request_id}
    value["status_url"] = API + "/requests/" + request_id + "/status"
    value["cancel_url"] = API + "/requests/" + request_id + "/cancel"
    value.update(fields)
    return json_reply({k: v for k, v in value.items() if v is not None}, http)


def status_reply(request_id, status="queued", images=None, video=None, error=None, **fields):
    value = {"status": status, "request_id": request_id}
    value["status_url"] = API + "/requests/" + request_id + "/status"
    value["cancel_url"] = API + "/requests/" + request_id + "/cancel"
    if images is not None:
        value["images"] = [{"url": url} for url in images]
    if video is not None:
        value["video"] = {"url": video}
    if error is not None:
        value["error"] = error
    value.update(fields)
    return json_reply(value)


def media_reply(data, content_type="image/png", status=200, headers=None, chunk=None, length=True):
    head = {"Content-Type": content_type} if content_type else {}
    head.update({"Content-Length": str(len(data))} if length else {})
    head.update(headers or {})
    return FakeResponse(status, data, head, chunk)


def redirect_reply(location, status=302, extra=None):
    head = {"Location": location} if location is not None else {}
    head.update(extra or {})
    return FakeResponse(status, b"moved", head)


# Runs in a child before the script, which then sees the same flags and environment but cannot
# open a connection, look up a name, spawn a process or load a native library: any attempt ends
# the child with exit code 99. With "home" the account home is reported as HOME, so that a
# disposable home stands in for the account.
GUARD = """\
import ctypes, os, socket, subprocess, sys
def _blocked(*arguments, **keywords):
    sys.stderr.write("a script test tried to use the network, a process or a library\\n")
    raise SystemExit(99)
class _BlockedSocket(socket.socket):
    def __init__(self, *arguments, **keywords):
        _blocked()
socket.socket = _BlockedSocket
for _name in ("create_connection", "getaddrinfo", "gethostbyname"):
    setattr(socket, _name, _blocked)
subprocess.Popen = subprocess.run = _blocked
ctypes.CDLL = _blocked
if hasattr(ctypes, "WinDLL"):
    ctypes.WinDLL = _blocked
if sys.argv[1] == "home":
    import pwd
    class _Account:
        pw_dir = os.environ.get("HOME")
        pw_name = os.environ.get("USER", "tester")
    pwd.getpwuid = lambda uid: _Account
_path = sys.argv[2]
sys.argv = sys.argv[2:]
with open(_path, encoding="ascii") as _source:
    _code = compile(_source.read(), _path, "exec")
exec(_code, {"__name__": "__main__", "__file__": _path})
"""
