"""Long polling over an injected fetch: live tail, confirmation order and bounded repeats."""

from __future__ import annotations

import threading
import time
import unittest

from telegram_channel import polling
from telegram_channel.bot_api import TelegramApiError, TelegramUnavailable
from telegram_channel.polling import Poller, PollingUnavailable, update_ids


class Fetch:
    """Scripted getUpdates results; an exhausted script answers like an idle long poll."""

    def __init__(self, *results):
        self.results = list(results)
        self.calls = []
        self.gate = None
        self._guard = threading.Lock()

    def __call__(self, params, timeout):
        with self._guard:
            self.calls.append((dict(params), timeout))
            result = self.results.pop(0) if self.results else None
        if result == "BLOCK":
            self.gate.wait(5)
            return [{"update_id": 99}]
        if result is None:
            time.sleep(0.01)
            return []
        if isinstance(result, Exception):
            raise result
        return result

    def offsets(self):
        with self._guard:
            return [params["offset"] for params, _ in self.calls]


def batch(*ids):
    return [{"update_id": value, "message": {}} for value in ids]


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
        taken.append(item["update_id"])
    return taken


class PollerTests(unittest.TestCase):
    def poller(self, fetch, **options):
        poller = Poller(fetch, poll_seconds=0, delays=options.pop("delays", (0, 0, 0)), **options)
        self.addCleanup(poller.stop)
        return poller

    def test_start_skips_everything_already_waiting(self):
        fetch = Fetch(batch(41), batch(42, 43))
        poller = self.poller(fetch)
        poller.start()
        self.assertEqual(drain(poller, 2), [42, 43])
        tail, timeout = fetch.calls[0]
        self.assertEqual(
            (tail, timeout),
            ({"offset": -1, "limit": 1, "timeout": 0, "allowed_updates": ["message"]}, 15.0),
        )
        wait_until(lambda: len(fetch.calls) >= 3)
        self.assertEqual(fetch.offsets()[:3], [-1, 42, 44])
        self.assertEqual(fetch.calls[1][0]["limit"], 100)

    def test_an_empty_queue_starts_from_the_next_update(self):
        fetch = Fetch([], batch(5))
        poller = self.poller(fetch)
        poller.start()
        self.assertEqual(drain(poller, 1), [5])
        self.assertEqual(fetch.offsets()[:2], [-1, 0])

    def test_a_batch_is_confirmed_only_after_all_of_it_was_taken(self):
        fetch = Fetch([], batch(1, 2, 3))
        poller = self.poller(fetch)
        poller.start()
        self.assertEqual(drain(poller, 1), [1])
        time.sleep(0.05)
        self.assertEqual(fetch.offsets(), [-1, 0])  # Nothing confirms 1-3 yet.
        self.assertEqual(drain(poller, 2), [2, 3])
        wait_until(lambda: len(fetch.calls) >= 3)
        self.assertEqual(fetch.offsets()[2], 4)

    def test_unavailability_repeats_the_same_position_at_most_three_times(self):
        lost = TelegramUnavailable("telegram_unreachable")
        fetch = Fetch(batch(9), lost, lost, lost, lost, batch(10))
        poller = self.poller(fetch)
        poller.start()
        with self.assertRaises(PollingUnavailable):
            poller.take(2.0)
        self.assertEqual(fetch.offsets(), [-1, 10, 10, 10, 10])

    def test_recovery_within_the_repeats_continues_without_skipping(self):
        lost = TelegramUnavailable("telegram_unreachable")
        fetch = Fetch([], lost, lost, batch(3), lost, lost, lost, batch(4))
        poller = self.poller(fetch)
        poller.start()
        self.assertEqual(drain(poller, 2), [3, 4])
        self.assertEqual(fetch.offsets()[:8], [-1, 0, 0, 0, 4, 4, 4, 4])

    def test_repeats_wait_the_bounded_delays(self):
        lost = TelegramUnavailable("telegram_unreachable")
        fetch = Fetch([], lost, batch(1))
        poller = self.poller(fetch, delays=(0.2, 0.2, 0.2))
        started = time.monotonic()
        poller.start()
        self.assertEqual(drain(poller, 1), [1])
        self.assertGreaterEqual(time.monotonic() - started, 0.2)
        self.assertEqual(polling.RETRY_DELAYS, (1.0, 2.0, 4.0))

    def test_refusals_and_conflicts_end_intake_at_once(self):
        for status in (401, 409, 429):
            with self.subTest(status=status):
                fetch = Fetch([], TelegramApiError(status), batch(1))
                poller = self.poller(fetch)
                poller.start()
                with self.assertRaises(PollingUnavailable):
                    poller.take(2.0)
                self.assertEqual(fetch.offsets(), [-1, 0])

    def test_malformed_batches_end_intake(self):
        for bad in (
            batch(3, 2),
            batch(2, 2),
            batch(1),
            [{"update_id": "7"}],
            {"result": []},
            batch(*range(10, 111)),
        ):
            with self.subTest(bad=str(bad)[:40]):
                fetch = Fetch(batch(4), bad)
                poller = self.poller(fetch)
                poller.start()
                with self.assertRaises(PollingUnavailable):
                    poller.take(2.0)

    def test_a_malformed_tail_never_starts_polling(self):
        for bad in (batch(1, 2), "x", TelegramApiError(409), TelegramUnavailable("lost")):
            with self.subTest(bad=str(bad)[:40]):
                fetch = Fetch(bad)
                with self.assertRaises((PollingUnavailable, TelegramApiError, TelegramUnavailable)):
                    self.poller(fetch).start()
                time.sleep(0.02)
                self.assertEqual(len(fetch.calls), 1)

    def test_stop_discards_an_in_flight_result_and_reads_nothing_more(self):
        fetch = Fetch([], "BLOCK")
        fetch.gate = threading.Event()
        poller = self.poller(fetch)
        poller.start()
        wait_until(lambda: len(fetch.calls) == 2)
        poller.stop()
        fetch.gate.set()
        time.sleep(0.05)
        self.assertEqual(len(fetch.calls), 2)
        with self.assertRaises(PollingUnavailable):
            poller.take(0.01)

    def test_a_stopped_poller_never_starts(self):
        fetch = Fetch([])
        poller = self.poller(fetch)
        poller.stop()
        with self.assertRaises(PollingUnavailable):
            poller.start()
        self.assertEqual(fetch.calls, [])


class ClaimTests(unittest.TestCase):
    def test_one_reader_per_bot(self):
        with polling.claim("1"):
            with self.assertRaises(PollingUnavailable), polling.claim("1"):
                pass
            with polling.claim("2"):
                pass
        with polling.claim("1"):
            pass

    def test_update_ids_accepts_only_ascending_ids_from_the_offset(self):
        self.assertEqual(update_ids(batch(5, 7), offset=5, limit=2), [5, 7])
        self.assertEqual(update_ids([], offset=0, limit=1), [])
        with self.assertRaises(PollingUnavailable):
            update_ids(batch(5, 7), offset=5, limit=1)


if __name__ == "__main__":
    unittest.main()
