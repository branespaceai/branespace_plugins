"""Lark's long connection for one app: one WebSocket of protobuf frames, no replay or reconnect.

What the official SDKs do, read as documentation and never vendored or run
(larksuite/oapi-sdk-go at 096eb92a220ce1a42a4c558887f2024a4889abf0, files under ws/;
larksuite/oapi-sdk-python at 2bff3fbf434a9b6514fc882f7e4bc36ade355bcf, lark_oapi/ws/):

- The endpoint call (api.ENDPOINT) answers a wss URL whose query names service_id,
  and a ClientConfig with PingInterval in seconds (client_transport.go, model.go).
- The client sends a ping control frame at once and then every PingInterval, and a
  connection silent for two intervals and five seconds is lost (client_session.go:
  pingLoop, pongWait, setReadDeadline). A pong may carry a new ClientConfig.
- A data frame's headers name its type (event or card), message_id, sum and seq; an
  event split into sum parts is joined by message_id within 5 seconds (combine).
- An event is acknowledged by sending its frame back with a biz_rt header and the
  payload {"code":200,"headers":null,"data":null} (client_message.go,
  writeEventResponse). Other data frames are not answered there.

Lark's documentation (read 2026-12-06) adds: an event not acknowledged within 3
seconds is pushed again; delivery is to one random connection of the app; at most
50 connections per app. This client never reconnects: a lost or silent connection
ends intake, and Core decides whether listening starts again.
"""

from __future__ import annotations

import dataclasses
import re
import threading
import time
import urllib.parse
from contextlib import contextmanager
from dataclasses import dataclass

from . import frames, websocket
from .frames import CONTROL, DATA, Frame, FrameInvalid
from .routing import SOCKET_DOMAINS, InvalidEvidence, platform, strict_json
from .websocket import WebSocketClosed

MAX_URL_CHARACTERS = 4_096
DEFAULT_PING_SECONDS = 120  # The SDKs' default when the server names no interval.
MIN_PING_SECONDS, MAX_PING_SECONDS = 10, 120
GRACE_SECONDS = 5
MAX_PARTS = 16
MAX_PENDING = 4
MAX_EVENT_BYTES = 1_048_576
PART_SECONDS = 5.0
ACK = b'{"code":200,"headers":null,"data":null}'
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_DECIMAL = re.compile(r"0|[1-9][0-9]{0,9}")
_QUERY = re.compile(r"[A-Za-z0-9._~%=&+-]*")


class LongConnectionUnavailable(RuntimeError):
    """Content-free: intake ended and must not restart automatically."""


_claims: set[tuple[str, str]] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(platform_name: str, app: str):
    """One long connection per app in this process."""
    key = (platform_name, app)
    with _claims_guard:
        if key in _claims:
            raise LongConnectionUnavailable("lark_app_busy")
        _claims.add(key)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(key)


def _decimal(value: object, low: int, high: int) -> int:
    if type(value) is not str or _DECIMAL.fullmatch(value) is None:
        raise LongConnectionUnavailable("frame_invalid")
    number = int(value)
    if not low <= number <= high:
        raise LongConnectionUnavailable("frame_invalid")
    return number


def socket_endpoint(platform_name: object, url: object) -> tuple[str, str, int]:
    """(host, request target, service id) of the long-connection URL Lark handed out.

    Checked structurally: wss only, a host under the platform's own domain, port
    443 only, no userinfo, fragment, percent-encoded or dot path segment, and a
    query naming one service_id.
    """
    domain = SOCKET_DOMAINS[platform(platform_name)]
    if (
        type(url) is not str
        or not 0 < len(url) <= MAX_URL_CHARACTERS
        or not url.isascii()
        or any(c.isspace() or not c.isprintable() or c in "\\@#" for c in url)
    ):
        raise LongConnectionUnavailable("endpoint_invalid")
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        raise LongConnectionUnavailable("endpoint_invalid") from None
    host = parts.hostname or ""
    labels = host.split(".")
    if (
        parts.scheme != "wss"
        or parts.netloc != host + ("" if port is None else ":443")
        or port not in (None, 443)
        or not host.endswith("." + domain)
        or len(host) > 253
        or not all(_HOST_LABEL.fullmatch(label) for label in labels)
        or not parts.path.startswith("/")
        or "%" in parts.path
        or any(segment in (".", "..") for segment in parts.path.split("/"))
        or _QUERY.fullmatch(parts.query) is None
    ):
        raise LongConnectionUnavailable("endpoint_invalid")
    try:
        query = urllib.parse.parse_qs(parts.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise LongConnectionUnavailable("endpoint_invalid") from None
    services = query.get("service_id", [])
    if len(services) != 1:
        raise LongConnectionUnavailable("endpoint_invalid")
    service = _decimal(services[0], 0, 2**31 - 1)
    return host, f"{parts.path}?{parts.query}", service


def ping_seconds(config: object, default: int = DEFAULT_PING_SECONDS) -> int:
    """The server's ping interval, kept within 10 to 120 seconds; default if it names none."""
    value = config.get("PingInterval") if type(config) is dict else None
    if type(value) is not int:
        return default
    return min(max(value, MIN_PING_SECONDS), MAX_PING_SECONDS)


def _json(payload: bytes | None) -> object:
    try:
        return strict_json(payload.decode("utf-8")) if payload is not None else None
    except UnicodeError, InvalidEvidence:
        return None


@dataclass(frozen=True)
class Delivery:
    """One whole event: the frame that completed it and its JSON, None when unreadable."""

    frame: Frame
    event: object
    received: float


class LongConnection:
    def __init__(self, *, connect=None, clock=time.monotonic):
        self._connect, self._clock = connect, clock
        self._socket = None
        self._service = 0
        self._ping = DEFAULT_PING_SECONDS
        self._next_ping = self._heard = 0.0
        self._parts: dict[str, tuple[int, list, float]] = {}
        self._guard = threading.Lock()
        self._abandoned = False

    def require_open(self) -> None:
        """Raises once intake was abandoned, so a start in flight sends nothing more."""
        with self._guard:
            if self._abandoned:
                raise LongConnectionUnavailable("session_revoked")

    def start(self, platform_name: str, url: str, config: object) -> None:
        host, target, service = socket_endpoint(platform_name, url)
        self.require_open()  # Nothing opened.
        try:
            socket = (self._connect or websocket.connect)(host, target)
        except WebSocketClosed:
            raise LongConnectionUnavailable("socket_unavailable") from None
        with self._guard:
            if self._abandoned:
                socket.close()
                raise LongConnectionUnavailable("session_revoked")
            self._socket = socket
        self._service, self._ping = service, ping_seconds(config)
        self._heard = self._next_ping = self._clock()  # The first ping goes at once.

    def abandon(self) -> None:
        """Called when Core revokes intake; a start still in flight closes itself."""
        with self._guard:
            self._abandoned = True
            socket, self._socket = self._socket, None
        if socket is not None:
            socket.close()

    close = abandon

    def receive(self, *, timeout: float) -> Delivery | None:
        """The next whole event, or None when none arrived in time."""
        socket = self._socket
        if socket is None:
            raise LongConnectionUnavailable("session_closed")
        try:
            self._keepalive(socket)
            message = socket.receive(timeout=timeout)
        except WebSocketClosed:
            raise LongConnectionUnavailable("socket_lost") from None
        if message is None:
            return None
        self._heard = self._clock()
        try:
            frame = frames.decode(message)
        except FrameInvalid:
            raise LongConnectionUnavailable("frame_invalid") from None
        if frame.method == CONTROL:
            if frame.header("type") == "pong" and frame.payload:
                self._ping = ping_seconds(_json(frame.payload), self._ping)
            return None
        if frame.method != DATA:
            raise LongConnectionUnavailable("frame_invalid")
        payload = self._assemble(frame)
        if payload is None or frame.header("type") != "event":
            return None  # A part of a larger event, or a card callback, never subscribed.
        event = _json(payload) if frame.payload_encoding == "" else None
        return Delivery(frame, event, self._heard)

    def ack(self, delivery: Delivery) -> None:
        """Tell Lark this event was handled, so it is not pushed again."""
        socket = self._socket
        if socket is None:
            raise LongConnectionUnavailable("session_closed")
        elapsed = max(0, int((self._clock() - delivery.received) * 1000))
        # Every header goes back, repeated names included, as in both SDKs; a biz_rt the
        # frame already had is replaced, where the SDKs append a second one.
        headers = tuple(item for item in delivery.frame.headers if item[0] != "biz_rt")
        answer = dataclasses.replace(
            delivery.frame, headers=(*headers, ("biz_rt", str(elapsed))), payload=ACK
        )
        try:
            socket.send_binary(frames.encode(answer))
        except WebSocketClosed, FrameInvalid:
            raise LongConnectionUnavailable("socket_lost") from None

    def _keepalive(self, socket) -> None:
        now = self._clock()
        if now - self._heard > 2 * self._ping + GRACE_SECONDS:
            # A silent half-open socket (sleep, network change) is loss, not quiet.
            raise LongConnectionUnavailable("socket_silent")
        if now >= self._next_ping:
            socket.send_binary(frames.encode(frames.ping(self._service)))
            self._next_ping = now + self._ping

    def _assemble(self, frame: Frame) -> bytes | None:
        """The whole payload, or None while parts of a split event are still missing."""
        sum_text, seq_text = frame.header("sum"), frame.header("seq")
        total = 1 if sum_text is None else _decimal(sum_text, 1, MAX_PARTS)
        payload = frame.payload or b""
        if total == 1:
            return payload
        index = 0 if seq_text is None else _decimal(seq_text, 0, total - 1)
        key = frame.header("message_id")
        if not key:
            raise LongConnectionUnavailable("frame_invalid")
        now = self._clock()
        for name in [k for k, (_, _, at) in self._parts.items() if now - at > PART_SECONDS]:
            del self._parts[name]
        entry = self._parts.get(key)
        if entry is None:
            if len(self._parts) >= MAX_PENDING:
                raise LongConnectionUnavailable("too_many_parts")
            entry = self._parts[key] = (total, [None] * total, now)
        if entry[0] != total:
            raise LongConnectionUnavailable("frame_invalid")
        entry[1][index] = payload
        if sum(len(part) for part in entry[1] if part is not None) > MAX_EVENT_BYTES:
            raise LongConnectionUnavailable("event_too_large")
        if any(part is None for part in entry[1]):
            return None
        del self._parts[key]
        return b"".join(entry[1])
