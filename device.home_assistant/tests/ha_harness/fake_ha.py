"""A fake Home Assistant: HTTP and WebSocket on loopback, never a real instance.

It serves ``/api/config``, ``/api/states``, ``/api/history/period/...`` and the
three registry ``list`` commands, records every request it sees, and can be
told to misbehave (slow, redirecting, oversized, malformed, refusing) so the
transport's failure paths run against real sockets.
"""

from __future__ import annotations

import base64
import hashlib
import json
import socket
import ssl
import struct
import threading
import time
import urllib.parse
from collections.abc import Mapping
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class FakeHomeAssistant:
    def __init__(
        self,
        *,
        token: str,
        home: Mapping[str, Any],
        tls_context: ssl.SSLContext | None = None,
        host: str = "127.0.0.1",
    ) -> None:
        self.token = token
        self.home = home
        self.behavior: dict[str, Any] = {}
        self.requests: list[dict[str, Any]] = []
        self.websocket_messages: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        handler = _handler_for(self)
        family = socket.AF_INET6 if ":" in host else socket.AF_INET

        class Server(ThreadingHTTPServer):
            address_family = family
            daemon_threads = True

        self._server = Server((host, 0), handler)
        if tls_context is not None:
            self._server.socket = tls_context.wrap_socket(self._server.socket, server_side=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self.scheme = "https" if tls_context is not None else "http"
        self.host = host

    @property
    def port(self) -> int:
        return self._server.server_address[1]

    @property
    def base_url(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.scheme}://{host}:{self.port}"

    def __enter__(self) -> FakeHomeAssistant:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    def record(self, entry: dict[str, Any]) -> None:
        with self._lock:
            self.requests.append(entry)

    def paths(self) -> list[str]:
        with self._lock:
            return [entry["path"] for entry in self.requests]


def _handler_for(fake: FakeHomeAssistant) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "FakeHomeAssistant/2026.10"
        sys_version = ""

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            entry = {
                "method": "GET",
                "path": parsed.path,
                "query": urllib.parse.parse_qs(parsed.query, keep_blank_values=True),
                "headers": {name.lower(): value for name, value in self.headers.items()},
            }
            fake.record(entry)
            self.close_connection = True
            if parsed.path == "/api/websocket":
                self._websocket()
                return
            behavior = fake.behavior.get(_route(parsed.path), {})
            if behavior.get("delay"):
                time.sleep(behavior["delay"])
            if behavior.get("redirect"):
                self._reply(302, b"", headers={"Location": "http://example.invalid/"})
                return
            if self.headers.get("Authorization") != "Bearer " + fake.token:
                self._json(401, {"message": "401: Unauthorized"})
                return
            if "status" in behavior:
                self._json(behavior["status"], {"message": "fake failure"})
                return
            if "raw" in behavior:
                self._reply(200, behavior["raw"], content_type=behavior.get("type"))
                return
            if parsed.path == "/api/config":
                self._json(200, fake.home["config"], behavior)
            elif parsed.path == "/api/states":
                self._json(200, fake.home["states"], behavior)
            elif parsed.path.startswith("/api/history/period/"):
                self._history(parsed, entry, behavior)
            else:
                self._json(404, {"message": "Not found"})

        def _history(self, parsed: Any, entry: dict[str, Any], behavior: Mapping[str, Any]) -> None:
            start = _seconds(urllib.parse.unquote(parsed.path.rsplit("/", 1)[1]))
            query = entry["query"]
            entity_id = query.get("filter_entity_id", [""])[0]
            end = _seconds(query.get("end_time", [""])[0])
            rows = []
            for index, (seconds, state, attributes) in enumerate(
                fake.home.get("history", {}).get(entity_id, ())
            ):
                if not start <= seconds < end:
                    continue
                stamp = datetime.fromtimestamp(seconds, UTC).isoformat()
                row: dict[str, Any] = {"state": state, "last_changed": stamp}
                if index == 0 or attributes:
                    row |= {"entity_id": entity_id, "last_updated": stamp}
                if attributes:
                    # Home Assistant ignores no_attributes for some domains.
                    row["attributes"] = attributes
                rows.append(row)
            self._json(200, [rows] if rows else [], behavior)

        def _json(self, status: int, value: Any, behavior: Mapping[str, Any] | None = None) -> None:
            body = json.dumps(value).encode("utf-8")
            if behavior and behavior.get("pad"):
                body = body[:-1] + b" " * behavior["pad"] + body[-1:]
            self._reply(status, body, chunked=bool(behavior and behavior.get("chunked")))

        def _reply(
            self,
            status: int,
            body: bytes,
            *,
            headers: Mapping[str, str] | None = None,
            content_type: str | None = None,
            chunked: bool = False,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type or "application/json")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            if chunked:
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                if chunked:
                    for offset in range(0, len(body), 65_536):
                        part = body[offset : offset + 65_536]
                        self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
                    self.wfile.write(b"0\r\n\r\n")
                else:
                    self.wfile.write(body)
                self.wfile.flush()
            except OSError:
                pass

        # WebSocket ------------------------------------------------------------------

        def _websocket(self) -> None:
            behavior = fake.behavior.get("websocket", {})
            key = self.headers.get("Sec-WebSocket-Key", "")
            accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
            if behavior.get("bad_accept"):
                accept = base64.b64encode(b"wrong").decode()
            if behavior.get("refuse"):
                self._json(403, {"message": "Forbidden"})
                return
            self.wfile.write(
                (
                    "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                    f"Connection: Upgrade\r\nSec-WebSocket-Accept: {accept}\r\n\r\n"
                ).encode()
            )
            self.wfile.flush()
            try:
                self._send({"type": "auth_required", "ha_version": "2026.10.3"})
                message = self._receive()
                if message is None:
                    return
                fake.websocket_messages.append({"type": message.get("type")})
                if message.get("type") != "auth" or message.get("access_token") != fake.token:
                    self._send({"type": "auth_invalid", "message": "Invalid access token"})
                    return
                self._send({"type": "auth_ok", "ha_version": "2026.10.3"})
                while True:
                    message = self._receive()
                    if message is None:
                        return
                    fake.websocket_messages.append(dict(message))
                    self._answer(message, behavior)
            except OSError, ValueError:
                return

        def _answer(self, message: Mapping[str, Any], behavior: Mapping[str, Any]) -> None:
            sources = {
                "config/area_registry/list": "areas",
                "config/device_registry/list": "devices",
                "config/entity_registry/list": "entities",
            }
            name = sources.get(message.get("type"))
            if behavior.get("delay"):
                time.sleep(behavior["delay"])
            if behavior.get("ping"):
                self._frame(0x9, b"ping")
            if behavior.get("noise"):
                self._send({"type": "event", "event": {"data": {}}})
            if name is None or behavior.get("error") == message.get("type"):
                self._send(
                    {
                        "id": message.get("id"),
                        "type": "result",
                        "success": False,
                        "error": {"code": behavior.get("error_code", "unknown_command")},
                    }
                )
                return
            reply = {"id": message["id"], "type": "result", "success": True}
            reply["result"] = fake.home[name]
            payload = json.dumps(reply).encode("utf-8")
            if behavior.get("pad"):
                payload = payload[:-1] + b" " * behavior["pad"] + payload[-1:]
            if behavior.get("fragment"):
                middle = len(payload) // 2
                self._frame(0x1, payload[:middle], fin=False)
                self._frame(0x0, payload[middle:])
            else:
                self._frame(0x1, payload)

        def _send(self, value: Any) -> None:
            self._frame(0x1, json.dumps(value).encode("utf-8"))

        def _frame(self, opcode: int, payload: bytes, *, fin: bool = True) -> None:
            first = (0x80 if fin else 0) | opcode
            length = len(payload)
            if length <= 125:
                header = struct.pack("!BB", first, length)
            elif length <= 0xFFFF:
                header = struct.pack("!BBH", first, 126, length)
            else:
                header = struct.pack("!BBQ", first, 127, length)
            self.wfile.write(header + payload)
            self.wfile.flush()

        def _receive(self) -> dict[str, Any] | None:
            while True:
                head = self.rfile.read(2)
                if len(head) < 2:
                    return None
                opcode = head[0] & 0x0F
                if not head[1] & 0x80:
                    raise ValueError("client frames must be masked")
                length = head[1] & 0x7F
                if length == 126:
                    (length,) = struct.unpack("!H", self.rfile.read(2))
                elif length == 127:
                    (length,) = struct.unpack("!Q", self.rfile.read(8))
                mask = self.rfile.read(4)
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(self.rfile.read(length)))
                if opcode == 0x8:
                    return None
                if opcode == 0xA:
                    continue
                return json.loads(data.decode("utf-8"))

    return Handler


def _route(path: str) -> str:
    if path.startswith("/api/history/period/"):
        return "history"
    return path.removeprefix("/api/")


def _seconds(value: str) -> float:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


__all__ = ("FakeHomeAssistant",)
