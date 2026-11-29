"""Bounded IMAP polling of one folder from the live tail; an ended poller never restarts.

The session starts at the folder's UIDNEXT, so mail that arrived earlier is never
offered. Every POLL_SECONDS a NOOP, the RFC's periodic poll (RFC 3501 6.1.2), and
a UID SEARCH find newer messages, which are fetched read-only. A later poll waits
until every fetched message was taken. A refusal, a lost or silent connection or
a UIDVALIDITY change ends intake: nothing is repeated, reconnected or backfilled.
"""

from __future__ import annotations

import threading
from collections import deque
from contextlib import contextmanager

POLL_SECONDS = 10.0


class PollingUnavailable(RuntimeError):
    """Content-free end of intake."""


_claims: set[tuple] = set()
_claims_guard = threading.Lock()


@contextmanager
def claim(key: tuple):
    """One listener per route in this process."""
    with _claims_guard:
        if key in _claims:
            raise PollingUnavailable("email_route_busy")
        _claims.add(key)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(key)


class Poller:
    """open_mailbox() returns a connected, read-only mail_api.Mailbox."""

    def __init__(self, open_mailbox, *, poll_seconds=None):
        self._open = open_mailbox
        self._poll_seconds = POLL_SECONDS if poll_seconds is None else poll_seconds
        self._guard = threading.Condition()
        self._pending = deque()
        self._failed = self._stopped = False

    def start(self):
        """Open the session at the live tail; an abandoned start closes what it opened."""
        with self._guard:
            if self._stopped:
                raise PollingUnavailable("email_polling_ended")
        mailbox = self._open()
        with self._guard:
            if self._stopped:
                mailbox.close()
                raise PollingUnavailable("email_polling_ended")
            thread = threading.Thread(target=self._run, args=(mailbox,), name="email-poll")
            thread.daemon = True
            thread.start()

    def _wait(self):
        """True once stopped; otherwise returns when the next poll is due."""
        with self._guard:
            while self._pending and not self._stopped:
                self._guard.wait()  # Fetch more only once everything fetched was taken.
            return self._guard.wait_for(lambda: self._stopped, self._poll_seconds)

    def _run(self, mailbox):
        try:
            while not self._wait():
                for uid in mailbox.poll():
                    item = mailbox.fetch(uid)
                    with self._guard:
                        if self._stopped:
                            return
                        if item is not None:
                            self._pending.append(item)
                            self._guard.notify_all()
        except BaseException:
            with self._guard:
                self._failed = True
                self._guard.notify_all()
        finally:
            mailbox.close()

    def take(self, timeout: float):
        """The next fetched message or None; raises once intake ended and all were taken."""
        with self._guard:
            self._guard.wait_for(lambda: self._pending or self._failed or self._stopped, timeout)
            if self._pending:
                item = self._pending.popleft()
                if not self._pending:
                    self._guard.notify_all()
                return item
            if self._failed or self._stopped:
                raise PollingUnavailable("email_polling_ended")
            return None

    def stop(self):
        """Never waits on the network; the session closes itself after any command in flight."""
        with self._guard:
            self._stopped = True
            self._pending.clear()
            self._guard.notify_all()
