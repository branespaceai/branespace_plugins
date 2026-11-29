"""One Mattermost event stream: the live tail of one fresh WebSocket, never resumed.

The client never sends connection_id or sequence_number, so the server opens a
new connection and replays nothing. Its first event must be hello for the paired
bot; every later event must carry the next sequence number. A gap, a repeat, a
second hello, a silent socket or any loss ends intake. Mattermost announces no
connection refresh, so intake never reconnects (ADR-170).
"""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager

from .websocket import WebSocketClosed

HELLO = "hello"


class EventStreamUnavailable(RuntimeError):
    """Content-free: intake ended and must not restart automatically."""


_claims: set[tuple[str, str]] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(server: str, bot_user: str):
    """One event connection per bot in this process."""
    key = (server, bot_user)
    with _claims_guard:
        if key in _claims:
            raise EventStreamUnavailable("mattermost_bot_busy")
        _claims.add(key)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(key)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _decode(text):
    if text is None:
        return None
    try:
        value = json.loads(text, object_pairs_hook=_pairs)
    except ValueError, RecursionError:
        raise EventStreamUnavailable("socket_protocol") from None
    if type(value) is not dict:
        raise EventStreamUnavailable("socket_protocol")
    return value


class EventStream:
    hello_seconds = 10.0
    ping_seconds = 20.0
    pong_seconds = 30.0

    def __init__(self, *, connect, bot_user: str):
        self._connect, self.bot_user = connect, bot_user
        self._socket = None
        self._next = 0
        self._ping_at = None
        self._guard = threading.Lock()
        self._abandoned = False

    def start(self) -> None:
        websocket, sequence = self._open()
        with self._guard:
            if self._abandoned:
                websocket.close()
                raise EventStreamUnavailable("session_revoked")
            self._socket, self._next = websocket, sequence + 1

    def abandon(self) -> None:
        """Called when Core revokes intake; a start still in flight closes itself."""
        with self._guard:
            self._abandoned = True
            websocket, self._socket = self._socket, None
        if websocket is not None:
            websocket.close()

    close = abandon

    def _open(self):
        try:
            websocket = self._connect()
        except EventStreamUnavailable:
            raise
        except Exception:
            raise EventStreamUnavailable("socket_unavailable") from None
        try:
            hello = _decode(websocket.receive(timeout=self.hello_seconds))
            broadcast = hello.get("broadcast") if hello else None
            sequence = hello.get("seq") if hello else None
            if (
                hello is None
                or hello.get("event") != HELLO
                or type(broadcast) is not dict
                or broadcast.get("user_id") != self.bot_user
                or type(sequence) is not int
                or sequence < 0
            ):
                raise EventStreamUnavailable("socket_identity_invalid")
        except WebSocketClosed:
            websocket.close()
            raise EventStreamUnavailable("socket_lost") from None
        except BaseException:
            websocket.close()
            raise
        return websocket, sequence

    def receive(self, *, timeout: float) -> dict | None:
        """The next event in exact sequence, or None when none arrived in time."""
        websocket = self._socket
        if websocket is None:
            raise EventStreamUnavailable("session_closed")
        try:
            self._keepalive(websocket)
            message = _decode(websocket.receive(timeout=timeout))
        except WebSocketClosed:
            raise EventStreamUnavailable("socket_lost") from None
        if message is None or "event" not in message:
            return None  # Nothing arrived, or a reply to a request this client never sends.
        sequence = message.get("seq")
        if type(sequence) is not int or sequence != self._next:
            raise EventStreamUnavailable("socket_sequence")  # Lost, repeated or replayed events.
        self._next += 1
        if message["event"] == HELLO:
            raise EventStreamUnavailable("socket_reset")  # The server started this socket over.
        return message

    def _keepalive(self, websocket):
        now = time.monotonic()
        if self._ping_at is not None and websocket.last_pong >= self._ping_at:
            self._ping_at = None
        if self._ping_at is None:
            if now - websocket.last_pong >= self.ping_seconds:
                websocket.ping()
                self._ping_at = now
        elif now - self._ping_at > self.pong_seconds:
            # A silent half-open socket (sleep, network change) is loss, not quiet.
            raise EventStreamUnavailable("socket_stale")
