"""Cloud Pub/Sub pull for one subscription; an ended puller never restarts itself.

Pub/Sub leases each pulled message until it is acknowledged, or until its
10-second ack deadline passes and it is delivered again; inspection and listening
require exactly that deadline, well inside the freshness window. The listener therefore
acknowledges a batch only after handling every message in it: offered to Core,
or deliberately dropped. Pub/Sub may also redeliver after an acknowledgement, so
each receive call drops a message name it has already seen.

A client read timeout on an idle long pull is a normal idle round, not a
failure: a lease that pull may have taken returns after the ack deadline, so
nothing is lost or replayed. A refusal, a malformed batch or a failed pull or
acknowledgement ends intake after RETRY_DELAYS, which is empty until ADR-170's
polling clarification covers services that confirm by acknowledgement.
"""

from __future__ import annotations

import base64
import json
import re
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass

from .google_api import GoogleApiError, GoogleIdle, GoogleUnavailable
from .routing import InvalidEvidence, subscription_path, timestamp, topic_path

MAX_MESSAGES = 1
ACK_DEADLINE_SECONDS = 10  # A lapsed lease returns long before admission would drop it.
PULL_SECONDS = 30.0  # The client read timeout of one long pull.
IDLE_SECONDS = 1.0  # At most one pull a second, even if Google answers an empty pull at once.
RETRY_DELAYS: tuple[float, ...] = ()  # (1.0, 2.0, 4.0) once the ADR-170 rewording is approved.
CONFIRM_SECONDS = 2.0
SEEN_NAMES = 1024
MAX_EVENT_BYTES = 262_144
MAX_DATA_CHARS = 4 * (MAX_EVENT_BYTES // 3 + 1)
CONSUME = "pubsub.subscriptions.consume"
PUBLISH = "pubsub.topics.publish"
_ACK_ID = re.compile(r"[\x21-\x7e]{1,8192}")
_BASE64 = re.compile(r"[A-Za-z0-9+/]*={0,2}")


class PullingUnavailable(RuntimeError):
    """Content-free end of intake."""


_claims: set[str] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(subscription: str):
    """One reader per subscription in this process: a second would split its messages."""
    with _claims_guard:
        if subscription in _claims:
            raise PullingUnavailable("googlechat_subscription_busy")
        _claims.add(subscription)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(subscription)


def check_subscription(value: object, project: str) -> None:
    """The fixed pull subscription on the fixed topic, delivering every message unaltered.

    The 10-second ack deadline returns a lapsed lease well inside the freshness
    window, and without exactly-once delivery an acknowledgement of a lapsed lease
    is harmless rather than an error that would end intake.
    """
    if type(value) is not dict:
        raise PullingUnavailable("googlechat_subscription_invalid")
    push = value.get("pushConfig")
    deadline = value.get("ackDeadlineSeconds", 0)  # 0 or absent: Pub/Sub's 10-second default.
    if (
        value.get("name") != subscription_path(project)
        or value.get("topic") != topic_path(project)
        or type(deadline) is not int
        or deadline not in (0, ACK_DEADLINE_SECONDS)
        or value.get("enableExactlyOnceDelivery", False) is not False
        or value.get("state", "ACTIVE") != "ACTIVE"
        or (push is not None and (type(push) is not dict or bool(push.get("pushEndpoint"))))
        or any(
            value.get(key)
            for key in (
                "bigqueryConfig",
                "cloudStorageConfig",
                "bigtableConfig",
                "filter",
                "messageTransforms",
                "deadLetterPolicy",
            )
        )
        or value.get("detached", False) is not False
        or value.get("retainAckedMessages", False) is not False
    ):
        raise PullingUnavailable("googlechat_subscription_invalid")


def granted(value: object, permission: str) -> bool:
    """Whether a testIamPermissions answer lists the permission; malformed is refused."""
    listed = value.get("permissions", []) if type(value) is dict else None
    if type(listed) is not list or any(type(item) is not str for item in listed):
        raise PullingUnavailable("googlechat_permissions_invalid")
    return permission in listed


@dataclass(frozen=True, repr=False)
class Received:
    ack_id: str
    message: object


def parse_batch(value: object) -> tuple[Received, ...]:
    """The pulled messages; a batch whose messages cannot be acknowledged is refused."""
    listed = value.get("receivedMessages", []) if type(value) is dict else None
    if type(listed) is not list or len(listed) > MAX_MESSAGES:
        raise PullingUnavailable("googlechat_batch_invalid")
    batch = []
    for item in listed:
        ack_id = item.get("ackId") if type(item) is dict else None
        if type(ack_id) is not str or _ACK_ID.fullmatch(ack_id) is None:
            raise PullingUnavailable("googlechat_batch_invalid")
        batch.append(Received(ack_id, item.get("message")))
    return tuple(batch)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def decode_event(message: object):
    """(event, publishTime) of one PubsubMessage; InvalidEvidence means drop it."""
    if type(message) is not dict:
        raise InvalidEvidence("invalid_pubsub_message")
    data = message.get("data")
    if (
        type(data) is not str
        or not 0 < len(data) <= MAX_DATA_CHARS
        or len(data) % 4
        or _BASE64.fullmatch(data) is None
    ):
        raise InvalidEvidence("invalid_pubsub_message")
    published = timestamp(message.get("publishTime"))
    try:
        raw = base64.b64decode(data, validate=True)
        if len(raw) > MAX_EVENT_BYTES:
            raise ValueError
        event = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise InvalidEvidence("invalid_pubsub_message") from None
    if type(event) is not dict:
        raise InvalidEvidence("invalid_pubsub_message")
    return event, published


class Seen:
    """Message names already handled in this receive call, oldest forgotten first."""

    def __init__(self, limit: int = SEEN_NAMES):
        self._order = deque()
        self._names = set()
        self._limit = limit

    def add(self, name: str) -> bool:
        """False when the name was already seen."""
        if name in self._names:
            return False
        if len(self._order) == self._limit:
            self._names.discard(self._order.popleft())
        self._order.append(name)
        self._names.add(name)
        return True


class Puller:
    """pull(timeout) returns a parsed batch and ack(ack_ids) acknowledges one.

    The pulling thread never calls Core: the owner takes each batch, handles it
    and hands back what to acknowledge. The receiver answers only on its owner's
    thread, so the owner confirms each positive answer and a new token may be
    minted only while that confirmation is recent.
    """

    def __init__(
        self,
        pull,
        ack,
        *,
        delays=RETRY_DELAYS,
        pause=None,
        confirm=CONFIRM_SECONDS,
        idle=IDLE_SECONDS,
    ):
        self._pull, self._ack = pull, ack
        self._delays = tuple(delays)
        self._pause = pause  # A test seam for the retry delays.
        self._idle = idle
        self._confirm = confirm
        self._guard = threading.Condition()
        self._offered = None  # A batch waiting for the owner.
        self._handed = None  # (ack ids, end) the owner handed back.
        self._busy = False  # The owner holds a batch.
        self._failed = self._stopped = False
        self._confirmed = None

    def confirm_active(self):
        with self._guard:
            self._confirmed = time.monotonic()

    def require_live(self):
        """Refuses unless the owner saw the receiver active within the last moments."""
        with self._guard:
            confirmed = self._confirmed
            if self._stopped or confirmed is None or time.monotonic() - confirmed > self._confirm:
                raise PullingUnavailable("googlechat_receiver_inactive")

    def start(self):
        with self._guard:
            if self._stopped:  # An abandoned start never pulls after its claim was released.
                raise PullingUnavailable("googlechat_pulling_ended")
            threading.Thread(target=self._run, name="googlechat-pull", daemon=True).start()

    def _wait(self, seconds):
        if self._pause is not None:
            self._pause(seconds)
            with self._guard:
                return self._stopped
        with self._guard:
            return self._guard.wait_for(lambda: self._stopped, seconds)

    def _attempt(self, work):
        """work() once, repeated only after a transport failure and only per RETRY_DELAYS."""
        repeats = 0
        while True:
            try:
                return work()
            except GoogleApiError:
                raise  # A definite refusal is never repeated.
            except GoogleUnavailable:
                if repeats == len(self._delays):
                    raise
                if self._wait(self._delays[repeats]):
                    raise PullingUnavailable("googlechat_pulling_ended") from None
                repeats += 1

    def _pull_once(self):
        try:
            return self._pull(PULL_SECONDS)
        except GoogleIdle:
            return ()  # An idle long pull: nothing arrived before the read timeout.

    def _run(self):
        try:
            while True:
                with self._guard:
                    if self._stopped:
                        return
                started = time.monotonic()
                batch = self._attempt(self._pull_once)
                if not batch:
                    rest = self._idle - (time.monotonic() - started)
                    with self._guard:
                        if rest > 0 and self._guard.wait_for(lambda: self._stopped, rest):
                            return
                    continue
                with self._guard:
                    if self._stopped:
                        return
                    self._offered = batch
                    self._guard.notify_all()
                    self._guard.wait_for(lambda: self._handed is not None or self._stopped)
                    if self._stopped:
                        return  # Never acknowledge after stop; the leases lapse instead.
                    ack_ids, end = self._handed
                    self._handed = None
                if ack_ids:
                    self._attempt(lambda: self._ack(list(ack_ids)))
                if end:
                    raise PullingUnavailable("googlechat_intake_ended")
        except BaseException:
            with self._guard:
                self._failed = True
                self._guard.notify_all()

    def take(self, timeout: float):
        """The next batch or None; raises once intake ended and nothing is waiting."""
        with self._guard:
            if self._busy:
                raise PullingUnavailable("googlechat_batch_unhandled")
            self._guard.wait_for(
                lambda: self._offered is not None or self._failed or self._stopped, timeout
            )
            if self._offered is not None and not self._stopped:
                batch, self._offered, self._busy = self._offered, None, True
                return batch
            if self._failed or self._stopped:
                raise PullingUnavailable("googlechat_pulling_ended")
            return None

    def handled(self, ack_ids, *, end=False):
        """Hand back the batch: acknowledge these ids, then end intake if asked."""
        with self._guard:
            if not self._busy:
                raise PullingUnavailable("googlechat_batch_unhandled")
            self._busy = False
            self._handed = (tuple(ack_ids), end)
            self._guard.notify_all()

    def stop(self):
        """Never waits on the network; an in-flight pull's batch is never acknowledged."""
        with self._guard:
            self._stopped = True
            self._offered = None
            self._guard.notify_all()
