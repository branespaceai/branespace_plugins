"""One Discord Gateway session for one bot: Hello, Identify, heartbeats and dispatches.

Intake starts at the live tail and is never backfilled. Only the Gateway's own
Reconnect request (opcode 7) moves the session: a replacement connection is opened
before the old one closes, and the same session resumes from the last processed
sequence (ADR-170, 2026-09-28 clarification). Any other loss, Invalid Session,
close or unacknowledged heartbeat ends intake without restart.
"""

from __future__ import annotations

import json
import random
import re
import sys
import threading
import time
from collections import deque
from contextlib import contextmanager

from .websocket import WebSocketClosed, gateway_endpoint

INTENTS = 1 << 12  # DIRECT_MESSAGES only: content in DMs needs no privileged intent.
VERSION = 10
IDENTIFY_SPACING = 5.5  # Discord allows one Identify per 5 seconds for a small bot.
SEND_LIMIT = 60  # Payloads per minute: half of the 120 Discord allows.
_SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")
_RESUME_SECONDS = 30.0


class GatewayUnavailable(RuntimeError):
    """Content-free: intake ended and must not restart automatically."""


_claims: set[str] = set()
_identified: dict[str, float] = {}
_guard = threading.Lock()


@contextmanager
def claim(bot: str):
    """One Gateway session per bot in this process: Discord would deliver to every one."""
    with _guard:
        if bot in _claims:
            raise GatewayUnavailable("discord_bot_busy")
        _claims.add(bot)
    try:
        yield
    finally:
        with _guard:
            _claims.discard(bot)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _decode(text):
    try:
        value = json.loads(text, object_pairs_hook=_pairs)
    except ValueError, TypeError, RecursionError:
        raise GatewayUnavailable("gateway_protocol") from None
    if type(value) is not dict or type(value.get("op")) is not int:
        raise GatewayUnavailable("gateway_protocol")
    return value


def _always():
    return True


class GatewaySession:
    """connect(url, timeout=...) opens one WebSocket; the session uses one at a time.

    active() is the caller's revocation check; a handover never outlasts it.
    """

    hello_seconds = 10.0
    ready_seconds = 30.0
    connect_seconds = 10.0

    def __init__(
        self,
        *,
        token,
        bot,
        application,
        connect,
        active=_always,
        clock=time.monotonic,
        jitter=random.random,
    ):
        self._token, self.bot, self.application = token, bot, application
        self._connect, self._active, self._clock, self._jitter = connect, active, clock, jitter
        self._socket = self._replacement = None
        self._guard = threading.Lock()
        self._abandoned = threading.Event()
        self._seq = 0
        self._session = self._resume_url = None
        self._interval = self._next_beat = 0.0
        self._awaiting = False
        self._resume_by = None
        self._sent = deque()
        self.refreshes = 0

    def require_open(self) -> None:
        """Raises once the session was abandoned, so no later step uses the token."""
        if self._abandoned.is_set():
            raise GatewayUnavailable("session_revoked")

    def start(self, url: str) -> None:
        """Connect, Identify and wait for this bot's Ready; GatewayUnavailable otherwise."""
        try:
            gateway_endpoint(url)
        except WebSocketClosed:
            raise GatewayUnavailable("gateway_url_invalid") from None
        self.require_open()
        self._space_identify()
        websocket, interval = self._open(url)
        with self._guard:
            if self._abandoned.is_set():
                websocket.close()
                raise GatewayUnavailable("session_revoked")
            self._socket = websocket
            self._schedule(interval)
        with _guard:
            _identified[self.bot] = time.monotonic()
        properties = {"os": sys.platform, "browser": "Branespace", "device": "Branespace"}
        try:
            self._send(
                websocket,
                {
                    "op": 2,
                    "d": {"token": self._token, "intents": INTENTS, "properties": properties},
                },
            )
            deadline = self._clock() + self.ready_seconds
            while self._session is None:
                if self._clock() > deadline:
                    raise GatewayUnavailable("gateway_ready_missing")
                self.receive(timeout=0.25)
        except BaseException:
            self.abandon()  # 1000: a session Discord may have created ends with the start.
            raise

    def abandon(self) -> None:
        """End the session: 1000 invalidates it, and a start still in flight closes itself."""
        self._abandoned.set()
        with self._guard:
            sockets = [item for item in (self._socket, self._replacement) if item is not None]
            self._socket = self._replacement = None
        for websocket in sockets:
            websocket.close()

    close = abandon

    def receive(self, *, timeout: float) -> dict | None:
        """One MESSAGE_CREATE payload or None; raises GatewayUnavailable once intake ended."""
        websocket = self._socket
        if websocket is None or self._abandoned.is_set():
            raise GatewayUnavailable("session_closed")
        now = self._clock()
        if self._resume_by is not None and now > self._resume_by:
            raise GatewayUnavailable("gateway_resume_incomplete")
        if now >= self._next_beat:
            if self._awaiting:
                # No acknowledgement since the last heartbeat: a zombied connection is loss.
                raise GatewayUnavailable("gateway_stale")
            self._beat(websocket)
            self._next_beat = now + self._interval
        try:
            text = websocket.receive(timeout=max(0.0, min(timeout, self._next_beat - now)))
        except WebSocketClosed:
            raise GatewayUnavailable("gateway_lost") from None
        return None if text is None else self._handle(websocket, text)

    def _space_identify(self):
        with _guard:
            last = _identified.get(self.bot)
        delay = 0.0 if last is None else last + IDENTIFY_SPACING - time.monotonic()
        if delay > 0 and self._abandoned.wait(delay):
            raise GatewayUnavailable("session_revoked")
        self.require_open()

    def _open(self, url):
        """A connection that has sent its Hello, and that Hello's heartbeat interval."""
        try:
            websocket = self._connect(url, timeout=self.connect_seconds)
        except WebSocketClosed:
            raise GatewayUnavailable("gateway_unreachable") from None
        try:
            hello = _decode(websocket.receive(timeout=self.hello_seconds))
            data = hello.get("d")
            interval = data.get("heartbeat_interval") if type(data) is dict else None
            if hello["op"] != 10 or type(interval) is not int or not 1_000 <= interval <= 300_000:
                raise GatewayUnavailable("gateway_hello_invalid")
        except WebSocketClosed:
            websocket.close()
            raise GatewayUnavailable("gateway_lost") from None
        except BaseException:
            websocket.close()
            raise
        return websocket, interval / 1000

    def _schedule(self, interval):
        # The first heartbeat waits a random part of the interval, as Discord asks.
        self._interval = interval
        self._next_beat = self._clock() + interval * self._jitter()
        self._awaiting = False

    def _beat(self, websocket):
        self._send(websocket, {"op": 1, "d": self._seq or None})
        self._awaiting = True

    def _handle(self, websocket, text):
        payload = _decode(text)
        op = payload["op"]
        if op == 0:
            return self._dispatch(payload)
        if op == 1:
            # The Gateway asked for a heartbeat now; the next one is a full interval later,
            # so its acknowledgement is never mistaken for a missing one.
            self._beat(websocket)
            self._next_beat = self._clock() + self._interval
        elif op == 11:
            self._awaiting = False
        elif op == 7:
            self._refresh(websocket)
        elif op == 9:
            raise GatewayUnavailable("gateway_invalid_session")
        return None  # Any other opcode carries no request.

    def _dispatch(self, payload):
        seq, kind, data = payload.get("s"), payload.get("t"), payload.get("d")
        if kind == "RESUMED" and (seq is None or (type(seq) is int and seq == self._seq)):
            # Discord does not document RESUMED's sequence. It carries no input, so a
            # repeated or missing one can neither skip nor repeat a message.
            self._resume_by = None
            return None
        if type(seq) is not int or seq <= self._seq or type(kind) is not str:
            raise GatewayUnavailable("gateway_sequence_invalid")
        self._seq = seq
        if kind == "READY":
            self._ready(data)
        elif kind == "RESUMED":
            self._resume_by = None
        elif kind == "MESSAGE_CREATE" and self._session is not None and type(data) is dict:
            return data
        return None

    def _ready(self, data):
        if self._session is not None or type(data) is not dict:
            raise GatewayUnavailable("gateway_protocol")
        user, application = data.get("user"), data.get("application")
        session, resume = data.get("session_id"), data.get("resume_gateway_url")
        if (
            data.get("v") != VERSION
            or type(user) is not dict
            or user.get("id") != self.bot
            or user.get("bot") is not True
            or type(application) is not dict
            or application.get("id") != self.application
            or type(session) is not str
            or _SESSION.fullmatch(session) is None
        ):
            raise GatewayUnavailable("gateway_identity_invalid")
        try:
            gateway_endpoint(resume)
        except WebSocketClosed:
            raise GatewayUnavailable("gateway_identity_invalid") from None
        self._session, self._resume_url = session, resume

    def _refresh(self, old):
        """Discord asked for a reconnect: open the replacement, close the old one, resume.

        The replacement connects on a helper thread, so revocation never waits on the
        network. A revoked handover resumes nothing: the replacement is closed, and the
        caller's close() ends the old connection with 1000.
        """
        if self._session is None:
            raise GatewayUnavailable("gateway_reconnect_unready")
        done, intervals = threading.Event(), []

        def connect():
            try:
                websocket, interval = self._open(self._resume_url)
                with self._guard:
                    late = self._abandoned.is_set()
                    if not late:
                        self._replacement = websocket
                        intervals.append(interval)
                if late:
                    websocket.close()
            except BaseException:
                pass
            finally:
                done.set()

        threading.Thread(target=connect, name="discord-reconnect", daemon=True).start()
        while not done.wait(0.25) and self._active() is True:
            pass
        with self._guard:
            replacement, self._replacement = self._replacement, None
            live = not self._abandoned.is_set() and self._active() is True
            if not live:
                self._abandoned.set()
            elif replacement is not None:
                self._socket = replacement
                self._schedule(intervals[0])
        if not live:
            if replacement is not None:
                replacement.close()
            return
        if replacement is None:
            raise GatewayUnavailable("gateway_unreachable")
        # Not 1000 or 1001: those would end the session the replacement resumes. Frames
        # still unread on the old connection were never processed, so Resume replays them.
        old.close(4000)
        self._send(
            replacement,
            {"op": 6, "d": {"token": self._token, "session_id": self._session, "seq": self._seq}},
        )
        self._resume_by = self._clock() + _RESUME_SECONDS
        self.refreshes += 1

    def _send(self, websocket, payload):
        now = self._clock()
        while self._sent and now - self._sent[0] >= 60:
            self._sent.popleft()
        if len(self._sent) >= SEND_LIMIT:
            raise GatewayUnavailable("gateway_send_limit")
        self._sent.append(now)
        try:
            websocket.send_text(json.dumps(payload, separators=(",", ":")))
        except WebSocketClosed:
            raise GatewayUnavailable("gateway_lost") from None
