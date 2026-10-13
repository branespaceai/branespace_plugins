"""One Socket Mode intake: acknowledge each envelope at once; no backfill or replay.

A service-announced refresh is replaced before the old socket closes (ADR-170,
2026-09-28 clarification). Any other loss, staleness or identity change ends intake.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import deque

from .websocket import WebSocketClosed

_ENVELOPE = re.compile(r"[A-Za-z0-9-]{1,128}")
_DELIVERED = frozenset(("events_api", "slash_commands", "interactive"))
_REFRESH = frozenset(("warning", "refresh_requested"))
_PENDING_LIMIT = 64


class SocketModeUnavailable(RuntimeError):
    """Content-free: intake ended and must not restart automatically."""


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
        raise SocketModeUnavailable("socket_protocol") from None
    if type(value) is not dict:
        raise SocketModeUnavailable("socket_protocol")
    return value


class SocketModeSession:
    hello_seconds = 10.0
    ping_seconds = 20.0
    pong_seconds = 30.0

    def __init__(self, *, open_url, connect, app_id: str):
        self._open_url, self._connect, self.app_id = open_url, connect, app_id
        self._socket = None
        self._pending = deque()
        self._ping_at = None
        self._guard = threading.Lock()
        self._abandoned = False
        self.refreshes = 0

    def start(self) -> None:
        websocket = self._open()
        with self._guard:
            if self._abandoned:
                websocket.close()
                raise SocketModeUnavailable("session_revoked")
            self._socket = websocket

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
            websocket = self._connect(self._open_url())
        except SocketModeUnavailable:
            raise
        except Exception:
            raise SocketModeUnavailable("socket_unavailable") from None
        try:
            hello = _decode(websocket.receive(timeout=self.hello_seconds))
            info = hello.get("connection_info") if hello else None
            if (
                hello is None
                or hello.get("type") != "hello"
                or type(info) is not dict
                or info.get("app_id") != self.app_id
            ):
                raise SocketModeUnavailable("socket_identity_invalid")
        except WebSocketClosed:
            websocket.close()
            raise SocketModeUnavailable("socket_lost") from None
        except BaseException:
            websocket.close()
            raise
        return websocket

    def receive(self, *, timeout: float) -> dict | None:
        """One acknowledged delivery as {"type", "payload"}, or None."""
        if self._pending:
            return self._pending.popleft()
        websocket = self._socket
        if websocket is None:
            raise SocketModeUnavailable("session_closed")
        try:
            self._keepalive(websocket)
            text = websocket.receive(timeout=timeout)
        except WebSocketClosed:
            raise SocketModeUnavailable("socket_lost") from None
        return None if text is None else self._handle(websocket, text)

    def _handle(self, websocket, text):
        envelope = _decode(text)
        kind = envelope.get("type")
        if kind in _DELIVERED:
            envelope_id, payload = envelope.get("envelope_id"), envelope.get("payload")
            if (
                type(envelope_id) is not str
                or not _ENVELOPE.fullmatch(envelope_id)
                or (type(payload) is not dict)
            ):
                raise SocketModeUnavailable("socket_protocol")
            try:
                # Acknowledged at once, so Slack does not deliver it again.
                websocket.send_text(json.dumps({"envelope_id": envelope_id}))
            except WebSocketClosed:
                raise SocketModeUnavailable("socket_lost") from None
            return {"type": kind, "payload": payload}
        if kind == "disconnect":
            if envelope.get("reason") in _REFRESH and websocket is self._socket:
                self._handover()
                return None
            raise SocketModeUnavailable("socket_disconnected")
        return None  # A repeated hello or an unknown kind carries no request.

    def _handover(self):
        old = self._socket
        replacement = self._open()  # Same verified app before the old socket closes.
        with self._guard:
            if self._abandoned:
                replacement.close()
                raise SocketModeUnavailable("session_revoked")
            self._socket = replacement
        try:
            # Deliver what the old socket already holds. Reading stops before the
            # queue is full: anything left unacknowledged there, Slack redelivers.
            while (
                len(self._pending) < _PENDING_LIMIT and (text := old.receive(timeout=0)) is not None
            ):
                item = self._handle(old, text)
                if item is not None:
                    self._pending.append(item)
        except WebSocketClosed, SocketModeUnavailable:
            pass
        finally:
            old.close()
        self._ping_at = None
        self.refreshes += 1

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
            raise SocketModeUnavailable("socket_stale")
