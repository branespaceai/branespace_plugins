"""Isolated loopback listener for Bot Framework push delivery (ADR-170, 2026-09-28).

Run as ``python -I -S -B ingress_child.py``: no site packages, no Core modules and
no credentials. stdin carries one configuration line, then key updates; EOF stops
the listener. stdout carries JSON events. No request body is read before its Bot
Framework token verifies, and nothing is logged.
"""

from __future__ import annotations

import http.server
import json
import re
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_auth  # noqa: E402

MAX_BODY_BYTES = 262_144
MAX_CONCURRENT = 8
SOCKET_TIMEOUT = 10
_AUDIENCE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# winsock2.h: SO_EXCLUSIVEADDRUSE is ~SO_REUSEADDR; Python names it only on Windows.
_SO_EXCLUSIVEADDRUSE = -5
_output = threading.Lock()
_state = {"keys": {}, "audience": None, "unknown_at": 0.0}
_keys_guard = threading.Lock()


def _system() -> str:
    """The running OS; tests replace this seam to exercise the Windows branch."""
    return sys.platform


def emit(event: dict) -> None:
    line = json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n"
    with _output:
        sys.stdout.write(line)
        sys.stdout.flush()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "Branespace"
    sys_version = ""
    timeout = SOCKET_TIMEOUT

    def log_message(self, *args):
        pass  # Requests, addresses and headers are never logged.

    def _reply(self, status: int) -> None:
        self.send_response_only(status)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def do_GET(self):
        self._reply(404)

    do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_GET

    def do_POST(self):
        if self.path != "/api/messages":
            return self._reply(404)
        authorization = self.headers.get_all("Authorization") or []
        with _keys_guard:
            keys, audience = _state["keys"], _state["audience"]
        try:
            if len(authorization) != 1:
                raise bot_auth.TokenRejected("missing_token")
            service_url, endorsements = bot_auth.verify(
                authorization[0], keys, audience=audience, now=time.time()
            )
        except bot_auth.UnknownKey:
            with _keys_guard:
                ask = time.monotonic() - _state["unknown_at"] > 60
                if ask:
                    _state["unknown_at"] = time.monotonic()
            if ask:
                emit({"event": "unknown_key"})
            return self._reply(401)
        except bot_auth.TokenRejected:
            return self._reply(401)
        # Only now, for a verified Bot Framework request, is the body read.
        length = self.headers.get("Content-Length", "")
        if self.headers.get("Transfer-Encoding") is not None or not length.isdigit():
            return self._reply(411)
        if not 0 < int(length) <= MAX_BODY_BYTES:
            return self._reply(413)
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._reply(415)
        try:
            body = self.rfile.read(int(length))
            if len(body) != int(length):
                raise ValueError
            activity = json.loads(body.decode("utf-8"), object_pairs_hook=_pairs)
        except OSError, ValueError, UnicodeError, RecursionError:
            return self._reply(400)
        if type(activity) is not dict or activity.get("serviceUrl") != service_url:
            return self._reply(403)
        channel = activity.get("channelId")
        if type(channel) is not str or channel not in endorsements:
            return self._reply(403)
        emit({"event": "activity", "activity": activity})
        return self._reply(200)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    # socketserver would set SO_REUSEADDR on Windows too, where it lets another
    # process bind this very port; server_bind chooses the option per OS.
    allow_reuse_address = False
    request_queue_size = 16

    def __init__(self, address):
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT)
        super().__init__(address, Handler)

    def server_bind(self):
        if _system() == "win32":
            # No other socket can then bind this port, whatever options it sets. A
            # restart may briefly fail while old connections linger (port_unavailable).
            option = getattr(socket, "SO_EXCLUSIVEADDRUSE", _SO_EXCLUSIVEADDRUSE)
        else:
            # POSIX: only a restart over TIME_WAIT, never a second listener.
            option = socket.SO_REUSEADDR
        self.socket.setsockopt(socket.SOL_SOCKET, option, 1)
        super().server_bind()

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            try:
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def _configure(line: str) -> dict:
    value = json.loads(line, object_pairs_hook=_pairs)
    if type(value) is not dict or set(value) != {"port", "audience", "keys"}:
        raise ValueError
    port, audience = value["port"], value["audience"]
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError
    if type(audience) is not str or _AUDIENCE.fullmatch(audience) is None:
        raise ValueError
    return {"port": port, "audience": audience, "keys": bot_auth.parse_keys(value["keys"])}


def main() -> int:
    try:
        config = _configure(sys.stdin.readline(1_048_576))
    except ValueError, RecursionError:
        emit({"event": "failed", "code": "invalid_configuration"})
        return 2
    _state.update(keys=config["keys"], audience=config["audience"])
    try:
        server = Server(("127.0.0.1", config["port"]))
    except OSError:
        emit({"event": "failed", "code": "port_unavailable"})
        return 3
    threading.Thread(target=server.serve_forever, name="teams-ingress", daemon=True).start()
    emit({"event": "ready"})
    try:
        for line in sys.stdin:
            try:
                update = json.loads(line, object_pairs_hook=_pairs)
                keys = bot_auth.parse_keys(update["keys"]) if type(update) is dict else None
            except ValueError, KeyError, RecursionError:
                keys = None
            if keys is None:
                continue
            with _keys_guard:
                _state["keys"] = keys
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
