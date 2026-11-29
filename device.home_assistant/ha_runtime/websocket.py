"""A minimal RFC 6455 client for the one short registry exchange.

Text frames only, client frames masked, no extensions or subprotocols, every
message bounded before its payload is read, and every wait bounded by the
call deadline. The upgrade request carries no credential: Home Assistant
authenticates in-band after the connection is established.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import struct
from typing import Any

from ha_runtime.transport import (
    USER_AGENT,
    DeadlineExceeded,
    HomeAssistantError,
    HomeAssistantTransport,
    ResponseRejected,
    TransportUnavailable,
    decode_json,
)

WEBSOCKET_PATH = "/api/websocket"
_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_MAX_HANDSHAKE_BYTES = 16 * 1_024
_MAX_CONTROL_BYTES = 125
_TEXT = 0x1
_CONTINUATION = 0x0
_CLOSE = 0x8
_PING = 0x9
_PONG = 0xA


class WebSocketConnection:
    """One upgraded connection. Close it in a ``finally`` block."""

    def __init__(self, transport: HomeAssistantTransport) -> None:
        self._transport = transport
        self._deadline = transport.deadline
        self._buffer = b""
        self._sock: socket.socket | None = transport.connect()
        try:
            self._handshake()
        except BaseException:
            self.close()
            raise

    def send_json(self, value: Any) -> None:
        payload = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        self._send_frame(_TEXT, payload)

    def receive_json(self, maximum_bytes: int) -> Any:
        return decode_json(self._receive_message(maximum_bytes))

    def close(self) -> None:
        sock, self._sock = self._sock, None
        if sock is None:
            return
        try:
            sock.settimeout(0.5)
            sock.sendall(_frame(_CLOSE, struct.pack("!H", 1000)))
        except OSError:
            pass
        finally:
            sock.close()

    def _handshake(self) -> None:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {WEBSOCKET_PATH} HTTP/1.1\r\n"
            f"Host: {self._transport.origin.host_header}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            f"User-Agent: {USER_AGENT}\r\n"
            "\r\n"
        ).encode("ascii")
        self._send(request)
        head = self._read_until(b"\r\n\r\n", _MAX_HANDSHAKE_BYTES)
        try:
            lines = head.decode("iso-8859-1").split("\r\n")
        except UnicodeDecodeError:
            raise ResponseRejected("websocket_handshake_invalid") from None
        status = lines[0].split(" ", 2)
        if len(status) < 2 or status[0] not in ("HTTP/1.1", "HTTP/1.0"):
            raise ResponseRejected("websocket_handshake_invalid")
        if status[1] != "101":
            raise ResponseRejected("websocket_refused")
        headers: dict[str, str] = {}
        for line in lines[1:]:
            name, separator, value = line.partition(":")
            if not separator or not name.strip():
                raise ResponseRejected("websocket_handshake_invalid")
            normalized = name.strip().lower()
            if normalized in headers:
                raise ResponseRejected("websocket_handshake_invalid")
            headers[normalized] = value.strip()
        accept = base64.b64encode(hashlib.sha1((key + _GUID).encode("ascii")).digest())
        connection = {part.strip() for part in headers.get("connection", "").lower().split(",")}
        if (
            headers.get("upgrade", "").lower() != "websocket"
            or "upgrade" not in connection
            or headers.get("sec-websocket-accept", "") != accept.decode("ascii")
            or "sec-websocket-extensions" in headers
            or "sec-websocket-protocol" in headers
        ):
            raise ResponseRejected("websocket_handshake_invalid")

    def _receive_message(self, maximum_bytes: int) -> bytes:
        fragments: list[bytes] = []
        total = 0
        started = False
        while True:
            fin, opcode, length = self._read_header(maximum_bytes - total)
            payload = self._read_exact(length)
            if opcode == _PING:
                self._send_frame(_PONG, payload)
                continue
            if opcode == _PONG:
                continue
            if opcode == _CLOSE:
                raise TransportUnavailable("websocket_closed")
            if opcode != (_CONTINUATION if started else _TEXT):
                raise ResponseRejected("websocket_frame_invalid")
            started = True
            total += length
            fragments.append(payload)
            if fin:
                return b"".join(fragments)

    def _read_header(self, budget: int) -> tuple[bool, int, int]:
        first, second = self._read_exact(2)
        fin = bool(first & 0x80)
        opcode = first & 0x0F
        if first & 0x70 or second & 0x80:
            raise ResponseRejected("websocket_frame_invalid")
        length = second & 0x7F
        if length == 126:
            (length,) = struct.unpack("!H", self._read_exact(2))
        elif length == 127:
            (length,) = struct.unpack("!Q", self._read_exact(8))
            if length >> 63:
                raise ResponseRejected("websocket_frame_invalid")
        if opcode >= 0x8:
            if not fin or length > _MAX_CONTROL_BYTES:
                raise ResponseRejected("websocket_frame_invalid")
        elif length > budget:
            raise ResponseRejected("websocket_message_too_large")
        return fin, opcode, length

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        self._send(_frame(opcode, payload))

    def _send(self, data: bytes) -> None:
        sock = self._require_socket()
        try:
            sock.settimeout(self._deadline.timeout())
            sock.sendall(data)
        except HomeAssistantError:
            raise
        except TimeoutError:
            raise DeadlineExceeded("websocket_send_timeout") from None
        except OSError:
            raise TransportUnavailable("websocket_send_failed") from None

    def _read_until(self, marker: bytes, maximum_bytes: int) -> bytes:
        while marker not in self._buffer:
            if len(self._buffer) > maximum_bytes:
                raise ResponseRejected("websocket_handshake_invalid")
            self._fill()
        head, _, rest = self._buffer.partition(marker)
        self._buffer = rest
        if len(head) > maximum_bytes:
            raise ResponseRejected("websocket_handshake_invalid")
        return head

    def _read_exact(self, length: int) -> bytes:
        while len(self._buffer) < length:
            self._fill(length - len(self._buffer))
        data, self._buffer = self._buffer[:length], self._buffer[length:]
        return data

    def _fill(self, wanted: int = 4_096) -> None:
        sock = self._require_socket()
        try:
            sock.settimeout(self._deadline.timeout())
            chunk = sock.recv(max(1, min(wanted, 256 * 1_024)))
        except HomeAssistantError:
            raise
        except TimeoutError:
            raise DeadlineExceeded("websocket_receive_timeout") from None
        except OSError:
            raise TransportUnavailable("websocket_receive_failed") from None
        if not chunk:
            raise TransportUnavailable("websocket_closed")
        self._buffer += chunk

    def _require_socket(self) -> socket.socket:
        if self._sock is None:
            raise TransportUnavailable("websocket_closed")
        return self._sock


def _frame(opcode: int, payload: bytes) -> bytes:
    """A final, masked client frame."""
    mask = os.urandom(4)
    length = len(payload)
    if length <= 125:
        header = struct.pack("!BB", 0x80 | opcode, 0x80 | length)
    elif length <= 0xFFFF:
        header = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, length)
    else:
        header = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, length)
    masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
    return header + mask + masked


__all__ = ("WEBSOCKET_PATH", "WebSocketConnection")
