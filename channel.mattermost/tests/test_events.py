"""Event stream semantics with in-memory sockets; no network."""

from __future__ import annotations

import json
import threading
import time
import unittest

from mattermost_channel import events
from mattermost_channel.events import EventStream, EventStreamUnavailable
from tests.doubles import BOT_USER, OTHER, SERVER, FakeSocket, hello, posted


def stream(*sockets):
    opened = []
    queue = list(sockets)

    def connect():
        opened.append(True)
        return queue.pop(0)

    return EventStream(connect=connect, bot_user=BOT_USER), opened


def drain(value, *, attempts=20):
    items = []
    for _ in range(attempts):
        item = value.receive(timeout=0.01)
        if item is not None:
            items.append(item)
    return items


class EventStreamTests(unittest.TestCase):
    def test_the_first_event_must_be_hello_for_the_paired_bot(self):
        wrong_bot = FakeSocket(user=OTHER)
        not_hello = FakeSocket([posted(0)], greeting=False)
        silent = FakeSocket(greeting=False)
        no_sequence = FakeSocket([{**hello(), "seq": "0"}], greeting=False)
        garbage = FakeSocket(["not json"], greeting=False)
        lost = FakeSocket(["LOSS"], greeting=False)
        for socket in (wrong_bot, not_hello, silent, no_sequence, garbage, lost):
            value, _ = stream(socket)
            value.hello_seconds = 0.05
            with self.subTest(first=socket.inbound[:1]), self.assertRaises(EventStreamUnavailable):
                value.start()
            self.assertTrue(socket.closed)

    def test_events_arrive_in_exact_sequence_and_replies_carry_nothing(self):
        socket = FakeSocket(
            [
                posted(1, "one"),
                {"status": "OK", "seq_reply": 1},
                {"event": "typing", "data": {}, "broadcast": {}, "seq": 2},
                posted(3, "three"),
            ]
        )
        value, opened = stream(socket)
        value.start()
        items = drain(value)
        self.assertEqual([item["seq"] for item in items], [1, 2, 3])
        self.assertEqual(json.loads(items[2]["data"]["post"])["message"], "three")
        self.assertEqual(len(opened), 1)

    def test_a_gap_a_repeat_or_a_second_hello_ends_intake(self):
        for script in (
            [posted(2)],
            [posted(1), posted(1)],
            [posted(0)],
            [{**posted(1), "seq": True}],
            [{**posted(1), "seq": None}],
            [hello(seq=1)],
        ):
            with self.subTest(script=[item.get("seq") for item in script]):
                value, opened = stream(FakeSocket(script), FakeSocket())
                value.start()
                with self.assertRaises(EventStreamUnavailable):
                    drain(value)
                self.assertEqual(len(opened), 1, "never reconnected")

    def test_malformed_messages_and_loss_never_reconnect(self):
        for message in ("not json", "[]", '{"event":"posted","seq":1,"seq":2}', "LOSS"):
            with self.subTest(message=message):
                value, opened = stream(FakeSocket([message]), FakeSocket())
                value.start()
                with self.assertRaises(EventStreamUnavailable):
                    drain(value)
                self.assertEqual(len(opened), 1)

    def test_an_unanswered_ping_is_loss(self):
        socket = FakeSocket(pong=False)
        value, _ = stream(socket)
        value.ping_seconds, value.pong_seconds = 0.0, 0.05
        value.start()
        with self.assertRaises(EventStreamUnavailable):
            for _ in range(50):
                value.receive(timeout=0.01)
                time.sleep(0.01)
        self.assertGreaterEqual(socket.pings, 1)

    def test_answered_pings_keep_a_quiet_stream_alive(self):
        socket = FakeSocket()
        value, _ = stream(socket)
        value.ping_seconds, value.pong_seconds = 0.0, 0.05
        value.start()
        for _ in range(20):
            self.assertIsNone(value.receive(timeout=0.01))
            time.sleep(0.01)
        self.assertGreaterEqual(socket.pings, 2)

    def test_abandon_during_start_closes_the_late_socket(self):
        release = threading.Event()
        socket = FakeSocket()

        def slow_connect():
            release.wait(2)
            return socket

        value = EventStream(connect=slow_connect, bot_user=BOT_USER)
        outcomes = []
        worker = threading.Thread(target=lambda: outcomes.append(_start(value)))
        worker.start()
        value.abandon()
        release.set()
        worker.join(3)
        self.assertEqual(outcomes, ["revoked"])
        self.assertTrue(socket.closed)
        with self.assertRaises(EventStreamUnavailable):
            value.receive(timeout=0.01)

    def test_a_failed_connect_is_content_free(self):
        def refuse():
            raise OSError("reset by chat.example.test")

        value = EventStream(connect=refuse, bot_user=BOT_USER)
        with self.assertRaises(EventStreamUnavailable) as raised:
            value.start()
        self.assertEqual(str(raised.exception), "socket_unavailable")


class ClaimTests(unittest.TestCase):
    def test_one_event_connection_per_bot(self):
        with events.claim(SERVER, BOT_USER):
            with self.assertRaises(EventStreamUnavailable), events.claim(SERVER, BOT_USER):
                pass
            with events.claim(SERVER, OTHER):
                pass
            with events.claim("https://other.example.test", BOT_USER):
                pass
        with events.claim(SERVER, BOT_USER):
            pass


def _start(value):
    try:
        value.start()
        return "started"
    except EventStreamUnavailable:
        return "revoked"


if __name__ == "__main__":
    unittest.main()
