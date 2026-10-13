"""Outbound getUpdates long polling for one bot; an ended poller never restarts itself.

Telegram keeps an update until a later request's offset confirms it. A batch is
therefore confirmed only after the listener has taken every update in it, and a
failed read repeats the same unconfirmed position at most three times (ADR-170,
2026-09-28 clarification): nothing is skipped or replayed. A refusal, a competing
poller, revoked credentials or persistent failure ends intake.
"""

from __future__ import annotations

import threading
from collections import deque
from contextlib import contextmanager

from .bot_api import TelegramUnavailable

POLL_SECONDS = 10
MAX_BATCH = 100
RETRY_DELAYS = (1.0, 2.0, 4.0)
ALLOWED_UPDATES = ("message",)


class PollingUnavailable(RuntimeError):
    """Content-free end of intake."""


_claims: set[str] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(bot: str):
    """One getUpdates reader per bot in this process: Telegram ends the older of two."""
    with _claims_guard:
        if bot in _claims:
            raise PollingUnavailable("telegram_bot_busy")
        _claims.add(bot)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(bot)


def update_ids(batch: object, *, offset: int, limit: int) -> list[int]:
    """Ascending update ids, none below the requested offset; anything else is refused."""
    if type(batch) is not list or len(batch) > limit:
        raise PollingUnavailable("telegram_batch_invalid")
    ids = []
    for update in batch:
        if type(update) is not dict or type(update.get("update_id")) is not int:
            raise PollingUnavailable("telegram_batch_invalid")
        ids.append(update["update_id"])
    if ids != sorted(set(ids)) or (ids and ids[0] < offset):
        raise PollingUnavailable("telegram_batch_invalid")
    return ids


class Poller:
    """fetch(params, timeout) performs one getUpdates request and returns its result."""

    def __init__(self, fetch, *, poll_seconds=POLL_SECONDS, delays=RETRY_DELAYS):
        self._fetch = fetch
        self._poll_seconds = poll_seconds
        self._delays = tuple(delays)
        self._guard = threading.Condition()
        self._pending = deque()
        self._offset = None
        self._failed = self._stopped = False

    def start(self):
        """Begin at the live tail: nothing already waiting at Telegram is ever offered."""
        with self._guard:
            if self._stopped:  # An abandoned start never reads after its claim was released.
                raise PollingUnavailable("telegram_polling_ended")
        params = {"offset": -1, "limit": 1, "timeout": 0, "allowed_updates": list(ALLOWED_UPDATES)}
        ids = update_ids(self._fetch(params, 15.0), offset=-(2**63), limit=1)
        with self._guard:
            if self._stopped:
                raise PollingUnavailable("telegram_polling_ended")
            self._offset = ids[-1] + 1 if ids else 0
            threading.Thread(target=self._run, name="telegram-poll", daemon=True).start()

    def _read(self, offset):
        params = {
            "offset": offset,
            "limit": MAX_BATCH,
            "timeout": self._poll_seconds,
            "allowed_updates": list(ALLOWED_UPDATES),
        }
        return self._fetch(params, self._poll_seconds + 15.0)

    def _run(self):
        try:
            repeats = 0
            while True:
                with self._guard:
                    while self._pending and not self._stopped:
                        self._guard.wait()  # Confirm a batch only once all of it was taken.
                    if self._stopped:
                        return
                    offset = self._offset
                try:
                    batch = self._read(offset)
                except TelegramUnavailable:
                    if repeats == len(self._delays):
                        raise
                    with self._guard:
                        self._guard.wait_for(lambda: self._stopped, self._delays[repeats])
                    repeats += 1
                    continue
                ids = update_ids(batch, offset=offset, limit=MAX_BATCH)
                repeats = 0
                with self._guard:
                    if self._stopped:
                        return
                    self._pending.extend(batch)
                    if ids:
                        self._offset = ids[-1] + 1
                    self._guard.notify_all()
        except BaseException:
            with self._guard:
                self._failed = True
                self._guard.notify_all()

    def take(self, timeout: float):
        """The next update or None; raises once intake ended and every update was taken."""
        with self._guard:
            self._guard.wait_for(lambda: self._pending or self._failed or self._stopped, timeout)
            if self._pending:
                update = self._pending.popleft()
                if not self._pending:
                    self._guard.notify_all()
                return update
            if self._failed or self._stopped:
                raise PollingUnavailable("telegram_polling_ended")
            return None

    def stop(self):
        """Never waits on the network; an in-flight read's result is discarded unconfirmed."""
        with self._guard:
            self._stopped = True
            self._pending.clear()
            self._guard.notify_all()
