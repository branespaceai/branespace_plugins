"""One live signal-cli session per linked device, owned by its Core listener.

signal-cli must never run twice over the same keys, so a route's sends use its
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
from .routing import Route, may_be_note_to_self
from .rpc import PROTOCOL_REFUSALS, RpcClient, RpcError, RpcUnavailable

NOTIFICATIONS = frozenset(("receive",))


class SessionUnavailable(RuntimeError):
    """Content-free: intake is closed and must not restart automatically."""


class SendRefused(RuntimeError):
    """This call dispatched nothing (no live session, or a pre-dispatch refusal)."""


class SendOutcomeUnknown(RuntimeError):
    """Dispatch may have happened. Neither this adapter nor its caller may retry."""


@dataclass(frozen=True, repr=False)
class SessionKey:
    device_id: str
    cli_path: str
    cli_digest: str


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

    def _start_call(self, method, *, deadline, active):
        """One startup request; revocation or shutdown never waits for signal-cli."""
        box, done = {}, threading.Event()

        def run():
            try:
                box["result"] = self._client.call(
                    method, {}, timeout=max(0.1, deadline - time.monotonic())
                )
            except BaseException:
                box["failed"] = True
            finally:
                done.set()

        threading.Thread(target=run, name="signal-start", daemon=True).start()
        while not done.wait(0.25):
            if active() is not True or time.monotonic() > deadline:
                self.close(grace=1.0)
                raise SessionUnavailable("session_revoked")
        if box.get("failed"):
            raise SessionUnavailable("session_start_failed")
        return box["result"]

    def start(self, *, deadline: float, active) -> None:
        version = self._start_call("version", deadline=deadline, active=active)
        if type(version) is not dict or type(version.get("version")) is not str:
            raise SessionUnavailable("session_start_failed")
        subscription = self._start_call("subscribeReceive", deadline=deadline, active=active)
        if type(subscription) is not int:
            raise SessionUnavailable("session_start_failed")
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
        return item[1]

    def send(self, text: str) -> str:
        with self._send_guard:
            if not self.alive:
                raise SendRefused("session_unavailable")
            try:
                result = self._client.call(
                    "send", {"noteToSelf": True, "message": text}, timeout=self.send_timeout
                )
            except RpcError as error:
                if error.code in PROTOCOL_REFUSALS:
                    raise SendRefused("send_refused") from None
                # signal-cli's own errors cover partial and uncertain network outcomes.
                raise SendOutcomeUnknown("send_outcome_unknown") from None
            except RpcUnavailable:
                # signal-cli's state is unknown; stop intake too rather than guess.
                self.close()
                raise SendOutcomeUnknown("send_outcome_unknown") from None
            if not self._accepted(result):
                raise SendOutcomeUnknown("send_outcome_unknown")
            self._sent.append(result["timestamp"])
            return "accepted"

    def _accepted(self, result) -> bool:
        """One successful sync transcript to this account's own devices, and nothing else."""
        if type(result) is not dict or type(result.get("timestamp")) is not int:
            return False
        results = result.get("results")
        if type(results) is not list or len(results) != 1 or type(results[0]) is not dict:
            return False
        address = results[0].get("recipientAddress")
        uuid = address.get("uuid") if type(address) is dict else None
        return results[0].get("type") == "SUCCESS" and uuid in (None, self.route.account)

    def close(self, *, grace: float = 5.0) -> None:
        with self._close_guard:
            if self._closed.is_set():
                return
            self._closed.set()
            try:
                self._client.close(grace=grace)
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
        active,
        start_timeout: float = 60.0,
    ) -> LiveSession:
        with self._condition:
            if key.device_id in self._sessions:
                raise SessionUnavailable("device_busy")
            self._sessions[key.device_id] = None
        session = lock = None
        try:
            lock = DeviceLock(device).acquire(timeout=3)
            client = RpcClient(
                command,
                cwd=str(device),
                env=env,
                notifications=NOTIFICATIONS,
                keep=lambda params: may_be_note_to_self(params, route.account),
            )
            session = LiveSession(key, route, client, lock)
            client.open()
            session.start(deadline=time.monotonic() + start_timeout, active=active)
        except BaseException:
            if session is not None:
                session.close(grace=1.0)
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
                    and (session.key, session.route) == (key, route)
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
