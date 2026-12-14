"""Event queue semantics over an injected call; no network."""

from __future__ import annotations

import threading
import time
import unittest

from tests.doubles import BOT_USER, OTHER, QUEUE, SERVER, event, heartbeat, registered
from zulip_channel import events
from zulip_channel.api import ZulipApiError, ZulipUnavailable
from zulip_channel.events import REGISTER_PARAMS, EventQueue, EventQueueUnavailable

FAST = (0.01, 0.01, 0.01)


def wait_until(predicate, seconds=2.0):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


class FakeCall:
    """The paired server's API: a register answer, scripted reads, then heartbeats.

    A read is a list of events, an answer dict, an Exception, or a callable
    producing one of those.
    """

    def __init__(self, reads=(), *, register=None, delete=None):
        self.calls = []
        self.reads = list(reads)
        self.register = registered() if register is None else register
        self.delete = delete
        self._guard = threading.Lock()

    def __call__(self, method, path, params, timeout):
        with self._guard:
            self.calls.append((method, path, dict(params), timeout))
            item = self.reads.pop(0) if path == "events" and method == "GET" and self.reads else None
        if path == "register":
            item = self.register
        elif method == "DELETE":
            item = self.delete or {"result": "success", "msg": ""}
        elif item is None:
            time.sleep(0.01)
            item = [heartbeat(int(params["last_event_id"]) + 1)]
        if callable(item):
            item = item()
        if isinstance(item, BaseException):
            raise item
        return item if type(item) is dict else {"result": "success", "msg": "", "events": item}

    def named(self, method, path):
        with self._guard:
            return [call for call in self.calls if call[:2] == (method, path)]

    def reads_made(self):
        return [params["last_event_id"] for _, _, params, _ in self.named("GET", "events")]


def started(fake, **options):
    queue = EventQueue(fake, delays=options.pop("delays", FAST))
    queue.start()
    return queue


def take_messages(queue, count, seconds=2.0):
    taken, until = [], time.monotonic() + seconds
    while len(taken) < count and time.monotonic() < until:
        item = queue.take(timeout=0.05)
        if item is not None and item["type"] == "message":
            taken.append(item)
    return taken


class EventQueueTests(unittest.TestCase):
    def test_one_queue_for_direct_messages_read_from_its_registered_position(self):
        fake = FakeCall([[event(0, "one"), event(3, "two")]], register=registered(last_event_id=-1))
        queue = started(fake)
        self.addCleanup(queue.stop)
        taken = take_messages(queue, 2)
        self.assertEqual([item["message"]["content"] for item in taken], ["one", "two"])
        self.assertEqual(
            fake.calls[0],
            (
                "POST",
                "register",
                {
                    "event_types": '["message"]',
                    "narrow": '[["is", "dm"]]',
                    "fetch_event_types": '["realm"]',
                    "apply_markdown": "false",
                    "all_public_streams": "false",
                },
                15.0,
            ),
        )
        self.assertEqual(REGISTER_PARAMS, fake.calls[0][2])
        first_read = fake.named("GET", "events")[0]
        self.assertEqual(first_read[2:], ({"queue_id": QUEUE, "last_event_id": "-1"}, 90.0))
        self.assertTrue(wait_until(lambda: "3" in fake.reads_made()))  # Ids may skip numbers.
        self.assertEqual(len(fake.named("POST", "register")), 1)

    def test_a_batch_is_acknowledged_only_after_every_event_was_taken(self):
        fake = FakeCall([[event(0), event(1)], [event(2)]])
        queue = started(fake)
        self.addCleanup(queue.stop)
        self.assertIsNotNone(queue.take(timeout=1))
        time.sleep(0.1)
        self.assertEqual(fake.reads_made(), ["-1"])
        self.assertIsNotNone(queue.take(timeout=1))
        self.assertIsNotNone(queue.take(timeout=1))
        self.assertTrue(wait_until(lambda: fake.reads_made()[:3] == ["-1", "1", "2"]))

    def test_a_failed_read_repeats_at_the_same_position_at_most_three_times(self):
        lost = ZulipUnavailable("zulip_unreachable")
        fake = FakeCall([lost, lost, lost, [event(0)], lost, lost, lost, [event(1)]])
        queue = started(fake)
        self.addCleanup(queue.stop)
        self.assertEqual(len(take_messages(queue, 2)), 2)
        self.assertEqual(fake.reads_made()[:8], ["-1"] * 4 + ["0"] * 4)
        # A repeat asks for an immediate answer, so the repeats end within seconds.
        self.assertTrue(wait_until(lambda: len(fake.named("GET", "events")) >= 9))
        reads = fake.named("GET", "events")[:9]
        blocking = {"queue_id": QUEUE, "last_event_id": "0"}
        self.assertEqual(reads[0][2:], ({"queue_id": QUEUE, "last_event_id": "-1"}, 90.0))
        for read in reads[1:4]:
            self.assertEqual(
                read[2:],
                ({"queue_id": QUEUE, "last_event_id": "-1", "dont_block": "true"}, 5.0),
            )
        self.assertEqual(reads[4][2:], (blocking, 90.0))  # A success resets the repeats.
        self.assertEqual(reads[8][2:], ({**blocking, "last_event_id": "1"}, 90.0))
        failing = FakeCall([lost] * 4 + [[event(0)]])
        queue = started(failing)
        self.addCleanup(queue.stop)
        with self.assertRaises(EventQueueUnavailable):
            take_messages(queue, 1)
        self.assertEqual(failing.reads_made(), ["-1"] * 4)
        self.assertEqual(len(failing.named("POST", "register")), 1)  # Never re-registered.

    def test_the_default_repeats_are_three_within_seconds(self):
        self.assertEqual(events.RETRY_DELAYS, (1.0, 2.0, 4.0))
        self.assertEqual(events.RETRY_READ_SECONDS, 5.0)
        window = sum(events.RETRY_DELAYS) + len(events.RETRY_DELAYS) * events.RETRY_READ_SECONDS
        self.assertLessEqual(window, 25)

    def test_an_empty_answer_to_a_repeat_confirms_the_position(self):
        lost = ZulipUnavailable("zulip_unreachable")
        fake = FakeCall([lost, [], [event(0, "late")]])
        queue = started(fake)
        self.addCleanup(queue.stop)
        [taken] = take_messages(queue, 1)
        self.assertEqual(taken["message"]["content"], "late")
        reads = [read[2:] for read in fake.named("GET", "events")[:3]]
        position = {"queue_id": QUEUE, "last_event_id": "-1"}
        immediate = {**position, "dont_block": "true"}
        self.assertEqual(reads, [(position, 90.0), (immediate, 5.0), (position, 90.0)])

    def test_reads_wait_for_the_servers_timeout_but_at_most_two_minutes(self):
        for advertised, expected in ((60, 60.0), (90, 90.0), (120, 120.0), (600, 120.0)):
            with self.subTest(advertised=advertised):
                register = registered(event_queue_longpoll_timeout_seconds=advertised)
                fake = FakeCall(register=register)
                queue = started(fake)
                self.addCleanup(queue.stop)
                self.assertTrue(wait_until(lambda: fake.named("GET", "events")))
                self.assertEqual(fake.named("GET", "events")[0][3], expected)

    def test_however_reading_ends_intake_ends(self):
        # SystemExit is a BaseException that a thread ends on without any report.
        for ending in (SystemExit(), RuntimeError("bug")):
            with self.subTest(ending=type(ending).__name__):
                fake = FakeCall([ending])
                queue = started(fake)
                self.addCleanup(queue.stop)
                with self.assertRaises(EventQueueUnavailable):
                    take_messages(queue, 1)

    def test_refusals_and_protocol_violations_end_intake_at_once(self):
        cases = {
            "expired queue": ZulipApiError(400),
            "revoked key": ZulipApiError(401),
            "rate limit": ZulipApiError(429),
            "nothing sent": ValueError("invalid_zulip_parameters"),
            "empty batch": [],
            "repeated id": [event(1), event(1)],
            "decreasing id": [event(2), event(1)],
            "already acknowledged": [heartbeat(-1)],
            "id as bool": [{"type": "heartbeat", "id": True}],
            "id as text": [{"type": "heartbeat", "id": "1"}],
            "not an event": ["x"],
            "too many": [heartbeat(n) for n in range(events.MAX_BATCH + 1)],
            "other queue": {"result": "success", "events": [heartbeat(0)], "queue_id": "other"},
            "no events": {"result": "success", "msg": ""},
        }
        for name, read in cases.items():
            with self.subTest(name):
                fake = FakeCall([read])
                queue = started(fake)
                self.addCleanup(queue.stop)
                with self.assertRaises(EventQueueUnavailable):
                    take_messages(queue, 1)
                self.assertEqual(fake.reads_made(), ["-1"])
                self.assertEqual(len(fake.named("POST", "register")), 1)
        named = FakeCall([{"result": "success", "events": [event(0)], "queue_id": QUEUE}])
        queue = started(named)
        self.addCleanup(queue.stop)
        self.assertEqual(len(take_messages(queue, 1)), 1)

    def test_unsupported_servers_are_refused_and_their_queue_deleted(self):
        for changes in (
            {"zulip_feature_level": 184},
            {"max_message_length": 9_999},
            {"event_queue_longpoll_timeout_seconds": 59},
            {"event_queue_longpoll_timeout_seconds": 601},
            {"event_queue_longpoll_timeout_seconds": None},
            {"last_event_id": -2},
            {"last_event_id": True},
            {"zulip_feature_level": "527"},
        ):
            with self.subTest(changes=changes):
                fake = FakeCall(register=registered(**changes))
                with self.assertRaises(EventQueueUnavailable):
                    started(fake)
                self.assertTrue(wait_until(lambda: len(fake.named("DELETE", "events")) == 1))
                self.assertEqual(fake.named("DELETE", "events")[0][2], {"queue_id": QUEUE})
                self.assertEqual(fake.named("GET", "events"), [])

    def test_unusable_registrations_are_refused_before_reading(self):
        for register in (
            registered(queue_id=None),
            registered(queue_id=""),
            registered(queue_id="a b"),
            registered(queue_id="q" * 129),
            ZulipApiError(400),
            ZulipUnavailable("zulip_unreachable"),
        ):
            with self.subTest(register=str(register)[:40]):
                fake = FakeCall(register=register)
                with self.assertRaises(EventQueueUnavailable):
                    started(fake)
                time.sleep(0.02)
                self.assertEqual([call[:2] for call in fake.calls], [("POST", "register")])

    def test_stop_never_waits_on_the_network_and_deletes_the_queue_once(self):
        release, reading = threading.Event(), threading.Event()

        def blocked():
            reading.set()
            release.wait(2)
            return [heartbeat(0)]

        fake = FakeCall([blocked])
        queue = started(fake)
        self.addCleanup(release.set)
        self.assertTrue(reading.wait(2))
        begun = time.monotonic()
        queue.stop()
        queue.stop()
        self.assertLess(time.monotonic() - begun, 0.2)
        self.assertTrue(wait_until(lambda: len(fake.named("DELETE", "events")) == 1))
        with self.assertRaises(EventQueueUnavailable):
            queue.take(timeout=0.01)
        release.set()
        time.sleep(0.1)
        self.assertEqual(len(fake.named("GET", "events")), 1)  # The late answer is dropped.
        self.assertEqual(len(fake.named("DELETE", "events")), 1)

    def test_a_stop_during_registration_deletes_the_late_queue(self):
        release, registering = threading.Event(), threading.Event()

        def slow():
            registering.set()
            release.wait(2)
            return registered()

        fake = FakeCall(register=slow)
        queue = EventQueue(fake, delays=FAST)
        outcomes = []
        worker = threading.Thread(target=lambda: outcomes.append(_start(queue)))
        worker.start()
        self.assertTrue(registering.wait(2))
        queue.stop()
        release.set()
        worker.join(3)
        self.assertEqual(outcomes, ["revoked"])
        self.assertEqual(len(fake.named("DELETE", "events")), 1)
        self.assertEqual(fake.named("GET", "events"), [])
        with self.assertRaises(EventQueueUnavailable):
            queue.start()

    def test_a_failed_delete_changes_nothing(self):
        fake = FakeCall(delete=ZulipUnavailable("zulip_unreachable"))
        queue = started(fake)
        queue.stop()
        self.assertTrue(wait_until(lambda: len(fake.named("DELETE", "events")) == 1))


class ClaimTests(unittest.TestCase):
    def test_one_reader_per_bot(self):
        with events.claim(SERVER, BOT_USER):
            with self.assertRaises(EventQueueUnavailable), events.claim(SERVER, BOT_USER):
                pass
            with events.claim(SERVER, OTHER):
                pass
            with events.claim("https://other.example.test", BOT_USER):
                pass
        with events.claim(SERVER, BOT_USER):
            pass


def _start(queue):
    try:
        queue.start()
        return "started"
    except EventQueueUnavailable:
        return "revoked"


if __name__ == "__main__":
    unittest.main()
