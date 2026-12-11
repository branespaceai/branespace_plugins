"""Minimal RFC 6455 client for Lark's long connection: one TLS socket, binary messages.

Adapted from channel.mattermost's client. It opens only the host and request target
that events.socket_endpoint took from the URL Lark's endpoint call returned, on port
443, over TLS 1.2 or later with a verified certificate and no proxy. That target's
query holds Lark's one-time connection credentials; it goes nowhere but the upgrade
request. Lark speaks in binary messages; a text message is read and dropped.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import select
import socket
import ssl
import threading
import time

MAX_MESSAGE_BYTES = 1_048_576
_READ_BYTES = 65_536
# A backstop never reached: _next_frame refuses a frame longer than MAX_MESSAGE_BYTES
# once its header is in, and receive() takes every whole frame before it reads again,
# so the buffer holds at most one partial frame (its header at most 14 bytes) and one
# read. The handshake stops at _MAX_HANDSHAKE_BYTES.
_MAX_BUFFER_BYTES = MAX_MESSAGE_BYTES + 14 + _READ_BYTES
_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_MAX_HANDSHAKE_BYTES = 16_384
_USER_AGENT = "Branespace-Lark-Channel/0.1"
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_TEXT, _BINARY = 0x1, 0x2


class WebSocketClosed(RuntimeError):
    """Content-free: the connection is unusable and is never reused."""


def tls_connect(host: str, port: int, timeout: float):
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    raw = socket.create_connection((host, port), timeout=timeout)
    try:
        return context.wrap_socket(raw, server_hostname=host)
    except BaseException:
        raw.close()
        raise


def connect(host: str, target: str, *, timeout: float = 15.0, connector=tls_connect) -> WebSocket:
    # Checked again here: nothing but a plain host and one printable request target
    # may reach the request line, so no header can be injected.
    if (
        type(host) is not str
        or _HOST.fullmatch(host) is None
        or type(target) is not str
        or not target.startswith("/")
        or not target.isascii()
        or not target.isprintable()
        or " " in target
    ):
        raise WebSocketClosed("invalid_endpoint")
    try:
        stream = connector(host, 443, timeout)
    except OSError, ValueError:
        raise WebSocketClosed("socket_unreachable") from None
    websocket = WebSocket(stream)
    try:
        websocket.handshake(host, target, timeout=timeout)
    except BaseException:
        websocket.close()
        raise
    return websocket


def _mask(payload: bytes, key: bytes) -> bytes:
    if not payload:
        return b""
    repeated = (key * (len(payload) // 4 + 1))[: len(payload)]
    value = int.from_bytes(payload, "big") ^ int.from_bytes(repeated, "big")
    return value.to_bytes(len(payload), "big")


class WebSocket:
    def __init__(self, stream):
        self._stream = stream
        self._buffer = bytearray()
        self._fragments: bytearray | None = None
        self._fragment_opcode = 0
        self._send_lock = threading.Lock()
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def handshake(self, host: str, target: str, *, timeout: float) -> None:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self._write(
            (
                f"GET {target} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
                f"User-Agent: {_USER_AGENT}\r\n\r\n"
            ).encode("ascii")
        )
        deadline = time.monotonic() + timeout
        while b"\r\n\r\n" not in self._buffer:
            remaining = deadline - time.monotonic()
            if len(self._buffer) > _MAX_HANDSHAKE_BYTES or remaining <= 0:
                raise WebSocketClosed("handshake_invalid")
            self._fill(remaining)
        head, _, rest = bytes(self._buffer).partition(b"\r\n\r\n")
        self._buffer = bytearray(rest)
        try:
            status, *lines = head.decode("ascii").split("\r\n")
        except UnicodeError:
            raise WebSocketClosed("handshake_invalid") from None
        headers = {}
        for line in lines:
            name, separator, value = line.partition(":")
            if not separator:
                raise WebSocketClosed("handshake_invalid")
            headers[name.strip().lower()] = value.strip()
        accept = base64.b64encode(hashlib.sha1(key.encode("ascii") + _GUID).digest()).decode()
        connection = {part.strip().lower() for part in headers.get("connection", "").split(",")}
        if (
            status.split(" ")[:2] != ["HTTP/1.1", "101"]
            or headers.get("upgrade", "").lower() != "websocket"
            or "upgrade" not in connection
            or headers.get("sec-websocket-accept") != accept
            or "sec-websocket-extensions" in headers
            or "sec-websocket-protocol" in headers
        ):
            raise WebSocketClosed("handshake_invalid")

    def receive(self, *, timeout: float) -> bytes | None:
        """One complete binary message; None when nothing complete arrived in time."""
        deadline = time.monotonic() + timeout
        while True:
            message = self._next_message()
            if message is not None:
                return message
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self._fill(remaining)

    def send_binary(self, payload: bytes) -> None:
        if type(payload) is not bytes or len(payload) > MAX_MESSAGE_BYTES:
            raise WebSocketClosed("message_invalid")
        self._send(_BINARY, payload)

    def close(self) -> None:
        if not self._closed:
            try:
                self._send(0x8, (1000).to_bytes(2, "big"))
            except WebSocketClosed:
                pass
        self._closed = True
        try:
            self._stream.close()
        except OSError:
            pass

    def _fill(self, timeout: float) -> None:
        if self._closed:
            raise WebSocketClosed("socket_closed")
        try:
            # TLS can hold decrypted bytes that select() cannot see.
            if not (getattr(self._stream, "pending", None) and self._stream.pending()):
                if not select.select([self._stream], [], [], max(0.0, timeout))[0]:
                    return
            self._stream.settimeout(max(0.001, timeout))
            data = self._stream.recv(_READ_BYTES)
        except TimeoutError, ssl.SSLWantReadError:
            return
        except OSError, ValueError:
            self._closed = True
            raise WebSocketClosed("socket_lost") from None
        if not data:
            self._closed = True
            raise WebSocketClosed("socket_lost")
        if len(self._buffer) + len(data) > _MAX_BUFFER_BYTES:
            self._closed = True
            raise WebSocketClosed("frame_too_large")
        self._buffer.extend(data)

    def _next_frame(self):
        buffer = self._buffer
        if len(buffer) < 2:
            return None
        first, second = buffer[0], buffer[1]
        # Reserved bits and masked server frames are protocol violations.
        if first & 0x70 or second & 0x80:
            raise self._violation("frame_invalid")
        opcode, length, offset = first & 0x0F, second & 0x7F, 2
        if length == 126:
            if len(buffer) < 4:
                return None
            length, offset = int.from_bytes(buffer[2:4], "big"), 4
        elif length == 127:
            if len(buffer) < 10:
                return None
            length, offset = int.from_bytes(buffer[2:10], "big"), 10
        if opcode >= 0x8 and (length > 125 or not first & 0x80):
            raise self._violation("frame_invalid")
        if length > MAX_MESSAGE_BYTES:
            raise self._violation("frame_too_large")
        if len(buffer) < offset + length:
            return None
        payload = bytes(buffer[offset : offset + length])
        del buffer[: offset + length]
        return bool(first & 0x80), opcode, payload

    def _next_message(self) -> bytes | None:
        while (frame := self._next_frame()) is not None:
            final, opcode, payload = frame
            if opcode == 0x9:
                self._send(0xA, payload)
            elif opcode == 0xA:
                pass  # Lark's liveness is its own pong frame; see events.LongConnection.
            elif opcode == 0x8:
                try:
                    self._send(0x8, payload[:2])
                except WebSocketClosed:
                    pass
                self._closed = True
                raise WebSocketClosed("socket_closed_by_peer")
            elif opcode in (_TEXT, _BINARY) and self._fragments is None:
                if final:
                    if opcode == _BINARY:
                        return payload
                    continue  # Lark sends binary frames; text is dropped, as its SDKs do.
                self._fragments, self._fragment_opcode = bytearray(payload), opcode
            elif opcode == 0x0 and self._fragments is not None:
                self._fragments.extend(payload)
                if len(self._fragments) > MAX_MESSAGE_BYTES:
                    raise self._violation("frame_too_large")
                if final:
                    data, self._fragments = bytes(self._fragments), None
                    if self._fragment_opcode == _BINARY:
                        return data
            else:
                raise self._violation("frame_invalid")
        return None

    def _violation(self, code: str) -> WebSocketClosed:
        self._closed = True
        return WebSocketClosed(code)

    def _send(self, opcode: int, payload: bytes) -> None:
        if self._closed:
            raise WebSocketClosed("socket_closed")
        key, length = os.urandom(4), len(payload)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65_536:
            header += bytes([0x80 | 126]) + length.to_bytes(2, "big")
        else:
            header += bytes([0x80 | 127]) + length.to_bytes(8, "big")
        with self._send_lock:
            self._write(bytes(header) + key + _mask(payload, key))

    def _write(self, data: bytes) -> None:
        try:
            self._stream.settimeout(10)
            self._stream.sendall(data)
        except OSError, ValueError:
            self._closed = True
            raise WebSocketClosed("socket_lost") from None
