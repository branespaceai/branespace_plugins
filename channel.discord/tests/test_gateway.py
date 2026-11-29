"""Gateway session semantics with in-memory sockets and a hand-driven clock; no network."""

from __future__ import annotations

import sys
import threading
import time
import unittest
from unittest import mock

from discord_channel import gateway
from discord_channel.gateway import GatewaySession, GatewayUnavailable
from tests.doubles import (
    APPLICATION,
    BOT,
    GATEWAY_URL,
    OTHER,
    RESUME_URL,
    TOKEN,
    Clock,
    Connector,
    FakeSocket,
    dispatch,
    message,
    ready,
)

INTERVAL = 41.25


def session(*sockets, clock=None, jitter=0.5):
    connector = Connector(*sockets)
    value = GatewaySession(
        token=TOKEN,
        bot=BOT,
        application=APPLICATION,
        connect=connector,
        clock=clock or Clock(),
        jitter=lambda: jitter,
    )
    return value, connector


def drain(value, attempts=20):
    items = []
    for _ in range(attempts):
        item = value.receive(timeout=0.01)
        if item is not None:
            items.append(item)
    return items


class GatewayTestCase(unittest.TestCase):
    def setUp(self):
        gateway._identified.clear()
        self.addCleanup(gateway._identified.clear)


class StartTests(GatewayTestCase):
    def test_identify_asks_only_for_direct_messages(self):
        socket = FakeSocket([ready()])
        value, connector = session(socket)
        value.start(GATEWAY_URL)
        self.assertEqual(connector.opened, [GATEWAY_URL])
        self.assertEqual(
            socket.sent,
            [
                {
                    "op": 2,
                    "d": {
                        "token": TOKEN,
                        "intents": 4096,
                        "properties": {
                            "os": sys.platform,
                            "browser": "Branespace",
                            "device": "Branespace",
                        },
                    },
                }
            ],
        )
        self.assertEqual(gateway.INTENTS, 1 << 12)
        value.close()
        self.assertEqual(socket.codes, [1000])  # 1000 ends the session at Discord.

    def test_ready_must_name_this_bot_and_application(self):
        for changes in (
            {"user": OTHER},
            {"application": OTHER},
            {"v": 9},
            {"session_id": "bad id!"},
            {"session_id": None},
            {"resume_gateway_url": "wss://gateway.discord.gg.evil.test"},
            {"resume_gateway_url": "ws://gateway-us-east1-b.discord.gg"},
        ):
            with self.subTest(changes=changes):
                gateway._identified.clear()
                socket = FakeSocket([ready(**changes)])
                value, _ = session(socket)
                with self.assertRaises(GatewayUnavailable):
                    value.start(GATEWAY_URL)
                self.assertEqual(socket.codes, [1000])
        robot = ready()
        robot["d"]["user"]["bot"] = False
        socket = FakeSocket([robot])
        gateway._identified.clear()
        with self.assertRaises(GatewayUnavailable):
            session(socket)[0].start(GATEWAY_URL)

    def test_a_connection_must_begin_with_hello(self):
        for first in (
            {"op": 7, "d": None},
            {"op": 10, "d": {"heartbeat_interval": 0}},
            {"op": 10, "d": {"heartbeat_interval": "41250"}},
            {"op": 10, "d": None},
            "not json",
            "[]",
        ):
            with self.subTest(first=first):
                gateway._identified.clear()
                socket = FakeSocket([first, ready()], hello=False)
                with self.assertRaises(GatewayUnavailable):
                    session(socket)[0].start(GATEWAY_URL)
                self.assertTrue(socket.closed)
                self.assertEqual(socket.sent, [])  # Nothing, not even Identify.

    def test_only_gateway_hosts_are_opened(self):
        value, connector = session(FakeSocket([ready()]))
        for url in (
            "wss://evil.test",
            "https://gateway.discord.gg",
            "wss://gateway.discord.gg/?v=9",
        ):
            with self.subTest(url=url), self.assertRaises(GatewayUnavailable):
                value.start(url)
        self.assertEqual(connector.opened, [])

    def test_ready_must_arrive_in_time(self):
        clock = Clock()
        socket = FakeSocket()
        value, _ = session(socket, clock=clock)
        value.ready_seconds = 0.0
        clock_thread = threading.Timer(0.05, lambda: setattr(clock, "now", clock.now + 1))
        clock_thread.start()
        self.addCleanup(clock_thread.cancel)
        with self.assertRaises(GatewayUnavailable):
            value.start(GATEWAY_URL)
        self.assertEqual(socket.codes, [1000])

    def test_identify_waits_out_discords_spacing_and_stops_when_abandoned(self):
        with mock.patch.object(gateway, "IDENTIFY_SPACING", 0.3):
            gateway._identified[BOT] = time.monotonic()
            started = time.monotonic()
            session(FakeSocket([ready()]))[0].start(GATEWAY_URL)
            self.assertGreaterEqual(time.monotonic() - started, 0.25)
            gateway._identified[BOT] = time.monotonic()
            value, connector = session(FakeSocket([ready()]))
            threading.Timer(0.05, value.abandon).start()
            with self.assertRaises(GatewayUnavailable):
                value.start(GATEWAY_URL)
            self.assertEqual(connector.opened, [])
        self.assertEqual(gateway.IDENTIFY_SPACING, 5.5)

    def test_abandon_during_connect_closes_the_late_socket(self):
        release = threading.Event()
        socket = FakeSocket([ready()])

        def slow(url, *, timeout):
            release.wait(2)
            return socket

        value = GatewaySession(token=TOKEN, bot=BOT, application=APPLICATION, connect=slow)
        outcome = []
        worker = threading.Thread(target=lambda: outcome.append(_start(value)))
        worker.start()
        time.sleep(0.05)
        value.abandon()
        release.set()
        worker.join(3)
        self.assertEqual(outcome, ["revoked"])
        self.assertTrue(socket.closed)
        self.assertEqual([item["op"] for item in socket.sent], [])
        with self.assertRaises(GatewayUnavailable):
            value.receive(timeout=0.01)

    def test_an_abandoned_session_opens_nothing_more(self):
        value, connector = session(FakeSocket([ready()]))
        value.require_open()
        value.abandon()
        with self.assertRaises(GatewayUnavailable):
            value.require_open()
        with self.assertRaises(GatewayUnavailable):
            value.start(GATEWAY_URL)
        self.assertEqual(connector.opened, [])


def _start(value):
    try:
        value.start(GATEWAY_URL)
        return "started"
    except GatewayUnavailable:
        return "revoked"


class HeartbeatTests(GatewayTestCase):
    def started(self, socket):
        clock = Clock()
        value, _ = session(socket, clock=clock)
        value.start(GATEWAY_URL)
        socket.sent.clear()
        return value, clock

    def test_the_first_heartbeat_waits_for_the_jitter_then_carries_the_sequence(self):
        socket = FakeSocket([ready(1)])
        value, clock = self.started(socket)
        value.receive(timeout=0.01)
        self.assertEqual(socket.sent, [])
        clock.now += INTERVAL * 0.5
        value.receive(timeout=0.01)
        self.assertEqual(socket.sent, [{"op": 1, "d": 1}])

    def test_acknowledged_heartbeats_continue_and_an_unanswered_one_ends_intake(self):
        socket = FakeSocket([ready(1)])
        value, clock = self.started(socket)
        clock.now += INTERVAL * 0.5
        value.receive(timeout=0.01)
        socket.inbound.append('{"op":11}')
        value.receive(timeout=0.01)
        clock.now += INTERVAL
        value.receive(timeout=0.01)
        self.assertEqual(socket.sent, [{"op": 1, "d": 1}, {"op": 1, "d": 1}])
        clock.now += INTERVAL
        with self.assertRaises(GatewayUnavailable):
            value.receive(timeout=0.01)  # A zombied connection is loss, never resumed.

    def test_the_gateway_may_ask_for_a_heartbeat_at_once(self):
        socket = FakeSocket([ready(3), {"op": 1, "d": None}])
        value, _ = self.started(socket)
        drain(value, 3)
        self.assertEqual(socket.sent, [{"op": 1, "d": 3}])

    def test_a_requested_heartbeat_restarts_the_interval(self):
        socket = FakeSocket([ready(1)])
        value, clock = self.started(socket)
        clock.now += INTERVAL * 0.5 - 0.05  # Just before the scheduled heartbeat.
        socket.inbound.append('{"op":1,"d":null}')
        value.receive(timeout=0.01)
        clock.now += 0.1  # The scheduled time passes before the acknowledgement arrives.
        value.receive(timeout=0.01)
        self.assertEqual(socket.sent, [{"op": 1, "d": 1}])
        socket.inbound.append('{"op":11}')
        value.receive(timeout=0.01)
        clock.now += INTERVAL
        value.receive(timeout=0.01)
        self.assertEqual(socket.sent, [{"op": 1, "d": 1}, {"op": 1, "d": 1}])

    def test_too_many_payloads_end_intake(self):
        socket = FakeSocket([ready(1)] + [{"op": 1, "d": None}] * 4)
        value, _ = self.started(socket)
        with mock.patch.object(gateway, "SEND_LIMIT", 3), self.assertRaises(GatewayUnavailable):
            drain(value, 6)


class DispatchTests(GatewayTestCase):
    def test_only_message_create_is_returned(self):
        first, second = message("1300000000000000101"), message("1300000000000000102")
        socket = FakeSocket(
            [
                ready(1),
                dispatch(2, "TYPING_START", {"user_id": "1"}),
                dispatch(3, "MESSAGE_CREATE", first),
                dispatch(4, "MESSAGE_UPDATE", first),
                dispatch(5, "MESSAGE_CREATE", "not an object"),
                {"op": 42, "d": None},
                dispatch(6, "MESSAGE_CREATE", second),
            ]
        )
        value, _ = session(socket)
        value.start(GATEWAY_URL)
        self.assertEqual(drain(value), [first, second])

    def test_sequences_must_increase(self):
        for bad in (
            dispatch(1, "MESSAGE_CREATE", message()),
            dispatch(None, "MESSAGE_CREATE", message()),
            dispatch(True, "MESSAGE_CREATE", message()),
            dispatch("3", "MESSAGE_CREATE", message()),
            {"op": 0, "s": 4, "t": None, "d": {}},
            ready(5),
        ):
            with self.subTest(bad=str(bad)[:50]):
                gateway._identified.clear()
                value, _ = session(FakeSocket([ready(1), bad]))
                value.start(GATEWAY_URL)
                with self.assertRaises(GatewayUnavailable):
                    drain(value)

    def test_invalid_session_close_and_loss_end_intake_without_reconnecting(self):
        for ending in ({"op": 9, "d": True}, {"op": 9, "d": False}, "LOSS"):
            with self.subTest(ending=ending):
                gateway._identified.clear()
                value, connector = session(FakeSocket([ready(1), ending]), FakeSocket([ready(1)]))
                value.start(GATEWAY_URL)
                with self.assertRaises(GatewayUnavailable):
                    drain(value)
                self.assertEqual(connector.opened, [GATEWAY_URL])


class ReconnectTests(GatewayTestCase):
    def test_reconnect_replaces_the_connection_first_and_resumes_the_same_session(self):
        log = []
        seen, unread, replayed = (
            message("1300000000000000201"),
            message("1300000000000000202"),
            message("1300000000000000203"),
        )
        old = FakeSocket(
            [
                ready(1),
                dispatch(2, "MESSAGE_CREATE", seen),
                {"op": 7, "d": None},
                dispatch(3, "MESSAGE_CREATE", unread),
            ],
            log=log,
        )
        new = FakeSocket(
            [dispatch(3, "MESSAGE_CREATE", replayed), dispatch(4, "RESUMED", None)], log=log
        )
        value = GatewaySession(
            token=TOKEN,
            bot=BOT,
            application=APPLICATION,
            connect=Connector(old, new, log=log),
            jitter=lambda: 0.5,
        )
        value.start(GATEWAY_URL)
        self.assertEqual(drain(value), [seen, replayed])
        self.assertEqual(log, [("open", GATEWAY_URL), ("open", RESUME_URL), ("close", 4000)])
        self.assertEqual(
            new.sent,
            [
                {
                    "op": 6,
                    "d": {
                        "token": TOKEN,
                        "session_id": "0123456789abcdef0123456789abcdef",
                        "seq": 2,
                    },
                }
            ],
        )
        self.assertEqual((value.refreshes, value._resume_by), (1, None))
        value.close()
        self.assertEqual((old.codes, new.codes), ([4000], [1000]))

    def test_a_reconnect_that_cannot_resume_ends_intake(self):
        cases = (
            (),  # No replacement can be opened.
            (FakeSocket([{"op": 9, "d": False}]),),
            (FakeSocket([{"op": 9, "d": True}]),),
            (FakeSocket(["LOSS"]),),
            (FakeSocket([{"op": 7, "d": None}], hello=False),),
        )
        for replacements in cases:
            with self.subTest(replacements=len(replacements)):
                gateway._identified.clear()
                old = FakeSocket([ready(1), {"op": 7, "d": None}])
                value, connector = session(old, *replacements)
                value.start(GATEWAY_URL)
                with self.assertRaises(GatewayUnavailable):
                    drain(value)
                self.assertEqual(connector.opened, [GATEWAY_URL, RESUME_URL])
                value.close()
                self.assertTrue(old.closed)

    def test_a_resume_that_never_completes_ends_intake(self):
        clock = Clock()
        new = FakeSocket()
        value, _ = session(FakeSocket([ready(1), {"op": 7, "d": None}]), new, clock=clock)
        value.start(GATEWAY_URL)
        drain(value, 3)
        clock.now += 31
        with self.assertRaises(GatewayUnavailable):
            value.receive(timeout=0.01)

    def test_a_resumed_event_may_repeat_or_omit_the_sequence(self):
        for resumed in (
            {"op": 0, "s": 3, "t": "RESUMED", "d": None},
            {"op": 0, "s": None, "t": "RESUMED", "d": {}},
            {"op": 0, "s": 4, "t": "RESUMED", "d": None},
        ):
            with self.subTest(resumed=resumed):
                gateway._identified.clear()
                messages = [message("1300000000000000302"), message("1300000000000000305")]
                old = FakeSocket([ready(1), {"op": 7, "d": None}])
                new = FakeSocket(
                    [
                        dispatch(3, "MESSAGE_CREATE", messages[0]),
                        resumed,
                        dispatch(5, "MESSAGE_CREATE", messages[1]),
                    ]
                )
                value, _ = session(old, new)
                value.start(GATEWAY_URL)
                self.assertEqual(drain(value), messages)
                self.assertIsNone(value._resume_by)
        gateway._identified.clear()
        old = FakeSocket([ready(1), {"op": 7, "d": None}])
        new = FakeSocket(
            [dispatch(3, "MESSAGE_CREATE", message()), {"op": 0, "s": 2, "t": "RESUMED"}]
        )
        value, _ = session(old, new)
        value.start(GATEWAY_URL)
        with self.assertRaises(GatewayUnavailable):  # Only an earlier sequence is refused.
            drain(value)

    def test_revocation_during_a_reconnect_neither_waits_nor_resumes(self):
        active, release = threading.Event(), threading.Event()
        active.set()
        self.addCleanup(release.set)
        old, new = FakeSocket([ready(1), {"op": 7, "d": None}]), FakeSocket()
        opened = []

        def connect(url, *, timeout):
            opened.append(url)
            if url == RESUME_URL:
                release.wait(3)
                return new
            return old

        value = GatewaySession(
            token=TOKEN,
            bot=BOT,
            application=APPLICATION,
            connect=connect,
            active=active.is_set,
            jitter=lambda: 0.5,
        )
        value.start(GATEWAY_URL)
        threading.Timer(0.1, active.clear).start()
        started = time.monotonic()
        self.assertIsNone(value.receive(timeout=0.01))  # The Reconnect, given up at once.
        self.assertLess(time.monotonic() - started, 1.5)
        with self.assertRaises(GatewayUnavailable):
            value.receive(timeout=0.01)
        release.set()
        until = time.monotonic() + 2
        while not new.closed and time.monotonic() < until:
            time.sleep(0.01)
        # Connected after revocation: closed by the helper and never resumed.
        self.assertEqual((new.closed, new.sent, old.codes), (True, [], []))
        value.close()
        self.assertEqual((old.codes, opened), ([1000], [GATEWAY_URL, RESUME_URL]))

    def test_a_replacement_ready_after_revocation_is_closed_unresumed(self):
        live = [True]
        old, new = FakeSocket([ready(1), {"op": 7, "d": None}]), FakeSocket()

        def connect(url, *, timeout):
            if url == RESUME_URL:
                live[0] = False
                return new
            return old

        value = GatewaySession(
            token=TOKEN, bot=BOT, application=APPLICATION, connect=connect, active=lambda: live[0]
        )
        value.start(GATEWAY_URL)
        self.assertIsNone(value.receive(timeout=0.01))
        self.assertEqual((new.closed, new.sent, old.codes, value.refreshes), (True, [], [], 0))

    def test_a_reconnect_before_ready_never_resumes(self):
        value, connector = session(FakeSocket([{"op": 7, "d": None}]), FakeSocket())
        with self.assertRaises(GatewayUnavailable):
            value.start(GATEWAY_URL)
        self.assertEqual(connector.opened, [GATEWAY_URL])


class ClaimTests(unittest.TestCase):
    def test_one_session_per_bot(self):
        with gateway.claim("1"):
            with self.assertRaises(GatewayUnavailable), gateway.claim("1"):
                pass
            with gateway.claim("2"):
                pass
        with gateway.claim("1"):
            pass


if __name__ == "__main__":
    unittest.main()
