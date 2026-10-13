"""One live WhatsApp connection per linked device, owned by its Core listener.

WhatsApp admits one connection per linked device, so a route's sends use its
listener's live session (ADR-170, 2026-09-28 clarification). No session exists
without active receive custody, and no send is ever retried here.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .devices import DeviceLock
from .routing import InvalidEvidence, Route, normalize_jid
from .rpc import RpcClient, RpcError, RpcUnavailable

NOTIFICATIONS = frozenset(("state", "message", "closed"))
_REFUSALS = frozenset(
    (
        "not_live",
        "not_authorized",
        "invalid_text",
        "send_busy",
        "invalid_request",
        "unknown_method",
    )
)
_MESSAGE_ID_LIMIT = 64


class SessionUnavailable(RuntimeError):
    """Content-free: intake is closed and must not restart automatically."""


class SendRefused(RuntimeError):
    """This call dispatched nothing (no live session, or a pre-dispatch refusal)."""


class SendOutcomeUnknown(RuntimeError):
    """Dispatch may have happened. Neither this adapter nor its caller may retry."""


@dataclass(frozen=True, repr=False)
class SessionKey:
    device_id: str
    node_path: str
    node_digest: str
    helper_digest: str


class LiveSession:
    send_timeout = 45.0

    def __init__(self, key: SessionKey, route: Route, client: RpcClient, lock: DeviceLock):
        self.key, self.route = key, route
        self._client, self._lock = client, lock
        self._send_guard = threading.Lock()
        self._close_guard = threading.Lock()
        self._closed = threading.Event()
        self._sent = deque(maxlen=256)
        self.live_at: datetime | None = None

    @property
    def alive(self) -> bool:
        return self.live_at is not None and not self._closed.is_set()

    def start(self, *, deadline: float, active) -> None:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SessionUnavailable("session_start_timeout")
            # Core's stop/shutdown must never wait for a slow WhatsApp login.
            if active() is not True:
                raise SessionUnavailable("session_revoked")
            try:
                item = self._client.poll(timeout=min(remaining, 0.5))
            except RpcUnavailable:
                raise SessionUnavailable("session_closed") from None
            if item is None:
                continue
            method, params = item
            if method == "state" and params == {"state": "open"}:
                continue
            if (
                method != "state"
                or set(params) != {"state", "account", "lid"}
                or params["state"] != "live"
            ):
                raise SessionUnavailable("session_closed")
            try:
                account = normalize_jid(params["account"], server="s.whatsapp.net")
                lid = params["lid"]
                if lid != "":
                    lid = normalize_jid(lid, server="lid")
            except InvalidEvidence:
                raise SessionUnavailable("session_identity_invalid") from None
            # A changed account or alias is identity drift; pair again locally.
            if (params["account"], params["lid"]) != (account, lid) or (account, lid) != (
                self.route.account,
                self.route.lid,
            ):
                raise SessionUnavailable("session_identity_changed")
            break
        try:
            self._client.call("authorize", {"chats": list(self.route.chats)}, timeout=10)
        except RpcError, RpcUnavailable:
            raise SessionUnavailable("session_authorization_failed") from None
        self.live_at = datetime.now(UTC)

    def receive(self, *, timeout: float) -> dict | None:
        if self._closed.is_set():
            raise SessionUnavailable("session_closed")
        try:
            item = self._client.poll(timeout=timeout)
        except RpcUnavailable:
            self.close()
            raise SessionUnavailable("session_closed") from None
        if item is None:
            return None
        method, params = item
        if method != "message":
            # Connection loss or an unexpected state change ends intake; no reconnect.
            self.close()
            raise SessionUnavailable("session_closed")
        if params.get("id") in self._sent:
            return None
        return params

    def send(self, text: str) -> str:
        with self._send_guard:
            if not self.alive:
                raise SendRefused("session_unavailable")
            try:
                result = self._client.call(
                    "send", {"chat": self.route.account, "text": text}, timeout=self.send_timeout
                )
            except RpcError as error:
                if error.code in _REFUSALS:
                    raise SendRefused(error.code) from None
                raise SendOutcomeUnknown("send_outcome_unknown") from None
            except RpcUnavailable:
                # The helper's state is unknown; stop intake too rather than guess.
                self.close()
                raise SendOutcomeUnknown("send_outcome_unknown") from None
            message_id = (
                result.get("id") if type(result) is dict and set(result) == {"id"} else None
            )
            if type(message_id) is not str or not 0 < len(message_id) <= _MESSAGE_ID_LIMIT:
                raise SendOutcomeUnknown("send_outcome_unknown")
            self._sent.append(message_id)
            return "accepted"

    def close(self) -> None:
        with self._close_guard:
            if self._closed.is_set():
                return
            self._closed.set()
            try:
                self._client.close()
            finally:
                self._lock.release()


class SessionRegistry:
    """Process-local owners. The device lock also excludes other runtimes/processes."""

    def __init__(self):
        self._condition = threading.Condition()
        self._sessions: dict[str, LiveSession | None] = {}

    def open(
        self,
        key: SessionKey,
        route: Route,
        *,
        device: Path,
        command: tuple[str, ...],
        env: dict[str, str],
        cwd: str,
        active,
        start_timeout: float = 45.0,
    ) -> LiveSession:
        with self._condition:
            if key.device_id in self._sessions:
                raise SessionUnavailable("device_busy")
            self._sessions[key.device_id] = None
        session = lock = None
        try:
            lock = DeviceLock(device).acquire(timeout=3)
            client = RpcClient(command, cwd=cwd, env=env, notifications=NOTIFICATIONS)
            session = LiveSession(key, route, client, lock)
            client.open()
            session.start(deadline=time.monotonic() + start_timeout, active=active)
        except BaseException:
            if session is not None:
                session.close()
            elif lock is not None:
                lock.release()
            with self._condition:
                self._sessions.pop(key.device_id, None)
                self._condition.notify_all()
            raise
        with self._condition:
            self._sessions[key.device_id] = session
            self._condition.notify_all()
        return session

    def release(self, session: LiveSession) -> None:
        try:
            session.close()
        finally:
            with self._condition:
                if self._sessions.get(session.key.device_id) is session:
                    del self._sessions[session.key.device_id]
                self._condition.notify_all()

    def find(self, key: SessionKey, route: Route, *, timeout: float) -> LiveSession | None:
        """The exact live session for this route, waiting briefly for a listener start."""
        deadline = time.monotonic() + timeout
        with self._condition:
            while True:
                session = self._sessions.get(key.device_id)
                if (
                    session is not None
                    and session.alive
                    and (session.key, session.route)
                    == (
                        key,
                        route,
                    )
                ):
                    return session
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._condition.wait(min(remaining, 0.5))

    def busy(self) -> frozenset[str]:
        with self._condition:
            return frozenset(self._sessions)


REGISTRY = SessionRegistry()
