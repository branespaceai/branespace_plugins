"""Bounded polling over a scripted mailbox: live tail, drain order and a final end."""

from __future__ import annotations

import threading
import time
import unittest

from email_channel import polling
from email_channel.mail_api import MailUnavailable
from email_channel.polling import Poller, PollingUnavailable


class Mailbox:
    """Scripted polls: each entry is a list of new UIDs, an Exception, or "BLOCK"."""

    def __init__(self, *polls):
        self.polls = list(polls)
        self.fetched = []
        self.closed = threading.Event()
        self.gate = threading.Event()
        self._guard = threading.Lock()

    def poll(self):
        with self._guard:
            result = self.polls.pop(0) if self.polls else []
        if result == "BLOCK":
            self.gate.wait(5)
            return [99]
        if isinstance(result, Exception):
            raise result
        return result

    def fetch(self, uid):
        with self._guard:
            self.fetched.append(uid)
        return None if uid == 13 else {"uid": uid}  # 13 was expunged meanwhile.

    def close(self):
        self.closed.set()


def wait_until(predicate, seconds=2.0):
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("condition not reached")
        time.sleep(0.005)


def drain(poller, count):
    taken = []
    while len(taken) < count:
        item = poller.take(1.0)
        if item is None:
            raise AssertionError("poller idle")
        taken.append(item["uid"])
    return taken


class PollerTests(unittest.TestCase):
    def poller(self, mailbox, poll_seconds=0):
        poller = Poller(lambda: mailbox, poll_seconds=poll_seconds)
        self.addCleanup(poller.stop)
        return poller

    def test_new_messages_are_offered_in_order_and_expunged_ones_skipped(self):
        mailbox = Mailbox([11, 12], [13, 14])
        poller = self.poller(mailbox)
        poller.start()
        self.assertEqual(drain(poller, 3), [11, 12, 14])
        self.assertEqual(mailbox.fetched[:4], [11, 12, 13, 14])

    def test_the_next_poll_waits_until_everything_fetched_was_taken(self):
        mailbox = Mailbox([1, 2, 3], [4])
        poller = self.poller(mailbox)
        poller.start()
        self.assertEqual(drain(poller, 1), [1])
        time.sleep(0.05)
        self.assertEqual(mailbox.fetched, [1, 2, 3])
        self.assertEqual(len(mailbox.polls), 1)  # Not polled again yet.
        self.assertEqual(drain(poller, 3), [2, 3, 4])

    def test_polls_are_spaced_by_the_interval(self):
        self.assertEqual(polling.POLL_SECONDS, 10.0)
        mailbox = Mailbox([], [5])
        poller = self.poller(mailbox, poll_seconds=0.2)
        started = time.monotonic()
        poller.start()
        self.assertEqual(drain(poller, 1), [5])
        self.assertGreaterEqual(time.monotonic() - started, 0.4)

    def test_any_failure_ends_intake_once_without_repeat(self):
        for error in (MailUnavailable("imap_unavailable"), OSError("lost"), ValueError("x")):
            with self.subTest(error=type(error).__name__):
                mailbox = Mailbox([7], error, [8])
                poller = self.poller(mailbox)
                poller.start()
                self.assertEqual(drain(poller, 1), [7])
                with self.assertRaises(PollingUnavailable):
                    poller.take(2.0)
                self.assertTrue(mailbox.closed.wait(1))
                self.assertEqual(mailbox.polls, [[8]])  # Never polled again.

    def test_stop_discards_an_in_flight_result_and_closes_the_session(self):
        mailbox = Mailbox("BLOCK")
        poller = self.poller(mailbox)
        poller.start()
        time.sleep(0.05)
        poller.stop()
        mailbox.gate.set()
        self.assertTrue(mailbox.closed.wait(1))
        with self.assertRaises(PollingUnavailable):
            poller.take(0.01)
        self.assertEqual(mailbox.fetched, [99])

    def test_a_stopped_poller_never_opens_and_an_abandoned_start_closes(self):
        opened = []
        poller = Poller(lambda: opened.append(True), poll_seconds=0)
        poller.stop()
        with self.assertRaises(PollingUnavailable):
            poller.start()
        self.assertEqual(opened, [])
        mailbox = Mailbox()
        late = Poller(lambda: (late.stop(), mailbox)[1], poll_seconds=0)
        with self.assertRaises(PollingUnavailable):
            late.start()
        self.assertTrue(mailbox.closed.is_set())


class ClaimTests(unittest.TestCase):
    def test_one_listener_per_route(self):
        with polling.claim(("a", "INBOX", "x")):
            with self.assertRaises(PollingUnavailable), polling.claim(("a", "INBOX", "x")):
                pass
            with polling.claim(("a", "INBOX", "y")):
                pass
        with polling.claim(("a", "INBOX", "x")):
            pass


if __name__ == "__main__":
    unittest.main()
