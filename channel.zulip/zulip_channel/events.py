"""One Zulip event queue: registered at the live tail, long-polled, never re-registered.

The queue receives direct-message events only, and only those that happen after
it was registered, so nothing earlier is replayed. The server keeps each event
until a later read acknowledges it through last_event_id, so a failed read is
repeated at the same position, at most three times within seconds (ADR-170's
polling clarification): each repeat asks for an immediate answer (dont_block) and
gives up after RETRY_READ_SECONDS without data, and none skips or replays input. A
refusal (any 4xx answer, such as BAD_EVENT_QUEUE_ID once the queue has expired),
a protocol violation or a persistent failure ends intake, which never restarts
on its own. The queue is deleted when intake ends; the server would remove it
ten idle minutes later anyway.
"""

from __future__ import annotations

import json
import re
import threading
from contextlib import contextmanager

from .api import ZulipApiError, ZulipUnavailable
from .routing import MAX_MESSAGE_CHARACTERS

# Zulip 7.0 (feature level 185) is the first release with both the "direct" message
# type for sending (feature level 174) and the "is:dm" narrow (feature level 177).
MIN_FEATURE_LEVEL = 185
REGISTER_PARAMS = {
    "event_types": json.dumps(["message"]),
    "narrow": json.dumps([["is", "dm"]]),
    "fetch_event_types": json.dumps(["realm"]),
    "apply_markdown": "false",
    "all_public_streams": "false",
}
RETRY_DELAYS = (1.0, 2.0, 4.0)
# Socket timeouts: each bounds one wait for data, not a whole request, and name
# lookups keep the system resolver's own limits.
RETRY_READ_SECONDS = 5.0  # A repeat asks for an immediate answer.
# Zulip sends a heartbeat every 45 to 55 seconds and advises a 90-second read timeout.
MAX_READ_SECONDS = 120
MAX_BATCH = 1_000
REGISTER_SECONDS = 15.0
DELETE_SECONDS = 10.0
_QUEUE_ID = re.compile(r"[A-Za-z0-9:._-]{1,128}")


class EventQueueUnavailable(RuntimeError):
    """Content-free: intake ended and must not restart automatically."""


_claims: set[tuple[str, int]] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(server: str, bot_user: int):
    """One event queue reader per bot in this process."""
    key = (server, bot_user)
    with _claims_guard:
        if key in _claims:
            raise EventQueueUnavailable("zulip_bot_busy")
        _claims.add(key)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(key)


def _integer(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def queue_id(answer: object) -> str:
    """The id of the queue a register answer allocated."""
    value = answer.get("queue_id") if type(answer) is dict else None
    if type(value) is not str or _QUEUE_ID.fullmatch(value) is None:
        raise EventQueueUnavailable("queue_invalid")
    return value


def position(answer: dict) -> tuple[int, int]:
    """(last_event_id, long-poll seconds) of a supported server, or a refusal.

    The server must be Zulip 7.0 or later and accept messages of at least the
    local reply limit, so it never truncates a reply this plugin sends.
    """
    last = answer.get("last_event_id")
    seconds = answer.get("event_queue_longpoll_timeout_seconds")
    if (
        not _integer(last, -1, 2**53)
        or not _integer(answer.get("zulip_feature_level"), MIN_FEATURE_LEVEL, 2**31)
        or not _integer(answer.get("max_message_length"), MAX_MESSAGE_CHARACTERS, 2**31)
        or not _integer(seconds, 60, 600)
    ):
        raise EventQueueUnavailable("server_unsupported")
    return last, seconds


def batch(answer: object, queue: str, after: int, *, blocking: bool) -> tuple[list, int]:
    """The events of one read and the newest id, each id above the last one read."""
    if type(answer) is not dict:
        raise EventQueueUnavailable("events_protocol")
    events = answer.get("events")
    # A blocking read returns only when the queue holds an event (a heartbeat at least);
    # only an immediate (dont_block) read may find none.
    # Zulip names the queue only in answers to reads that named none; this one did.
    if (
        answer.get("queue_id", queue) != queue
        or type(events) is not list
        or not (1 if blocking else 0) <= len(events) <= MAX_BATCH
    ):
        raise EventQueueUnavailable("events_protocol")
    newest = after
    for event in events:
        if type(event) is not dict or not _integer(event.get("id"), newest + 1, 2**53):
            raise EventQueueUnavailable("events_protocol")
        newest = event["id"]
    return events, newest


class EventQueue:
    """Registers one queue, then reads it on a daemon thread; events are taken one by one.

    `call(method, path, params, timeout)` performs one request on the paired server.
    A batch is acknowledged by the next read only after every event in it was taken.
    """

    def __init__(self, call, *, delays=None):
        self._call = call
        self._delays = tuple(RETRY_DELAYS if delays is None else delays)
        self._guard = threading.Condition()
        self._queue = None
        self._pending: list = []
        self._failed = False
        self._stopped = False

    def start(self) -> None:
        """Register the queue, then start reading it. Blocks only for the registration."""
        with self._guard:
            if self._stopped:
                raise EventQueueUnavailable("session_revoked")
        try:
            answer = self._call("POST", "register", dict(REGISTER_PARAMS), REGISTER_SECONDS)
        except ZulipApiError, ZulipUnavailable:
            raise EventQueueUnavailable("register_unavailable") from None
        queue = queue_id(answer)
        with self._guard:
            revoked = self._stopped
            if not revoked:
                self._queue = queue
        if revoked:
            self._delete(queue)  # Core stopped listening while the queue was being registered.
            raise EventQueueUnavailable("session_revoked")
        try:
            last, seconds = position(answer)
            reader = threading.Thread(
                target=self._run, args=(queue, last, seconds), name="zulip-events", daemon=True
            )
            reader.start()
        except BaseException:
            self.stop()
            raise

    def _run(self, queue: str, last: int, seconds: int) -> None:
        try:
            self._read(queue, last, seconds)
        finally:
            self._fail()  # However reading ended, intake ends; take() reports a stop first.

    def _read(self, queue: str, last: int, seconds: int) -> None:
        """Returns once stopped, refused or persistently failing."""
        wait, repeats = float(min(seconds, MAX_READ_SECONDS)), 0
        while True:
            with self._guard:
                if self._stopped:
                    return
            params = {"queue_id": queue, "last_event_id": str(last)}
            if repeats:
                params["dont_block"] = "true"
            try:
                answer = self._call(
                    "GET", "events", params, RETRY_READ_SECONDS if repeats else wait
                )
                events, newest = batch(answer, queue, last, blocking=not repeats)
            except ZulipUnavailable:
                if repeats == len(self._delays):
                    return
                delay, repeats = self._delays[repeats], repeats + 1
                with self._guard:
                    if self._guard.wait_for(lambda: self._stopped, delay):
                        return
                continue
            except Exception:
                return  # A refusal, an expired queue or a protocol violation.
            repeats = 0
            with self._guard:
                if self._stopped:
                    return
                self._pending.extend(events)
                self._guard.notify_all()
                self._guard.wait_for(lambda: self._stopped or not self._pending)
                if self._stopped:
                    return
            last = newest

    def _fail(self) -> None:
        with self._guard:
            self._failed = True
            self._guard.notify_all()

    def take(self, *, timeout: float):
        """The next event, or None when none arrived in time. Raises once reading ended."""
        with self._guard:
            self._guard.wait_for(
                lambda: self._pending or self._failed or self._stopped, timeout
            )
            if self._stopped:
                raise EventQueueUnavailable("session_closed")
            if self._pending:
                event = self._pending.pop(0)
                if not self._pending:
                    self._guard.notify_all()
                return event
            if self._failed:
                raise EventQueueUnavailable("events_unavailable")
            return None

    def stop(self) -> None:
        """End reading at once. The queue is deleted on a daemon thread, never awaited."""
        with self._guard:
            if self._stopped:
                return
            self._stopped = True
            queue, self._queue = self._queue, None
            self._pending.clear()
            self._guard.notify_all()
        if queue is not None:
            try:
                threading.Thread(
                    target=self._delete, args=(queue,), name="zulip-delete", daemon=True
                ).start()
            except RuntimeError:
                pass  # The server removes an unread queue after ten idle minutes.

    def _delete(self, queue: str) -> None:
        """One attempt to delete the queue; its outcome changes nothing here."""
        try:
            self._call("DELETE", "events", {"queue_id": queue}, DELETE_SECONDS)
        except Exception:
            pass
