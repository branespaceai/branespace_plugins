"""Socket Mode session semantics with in-memory sockets; no network."""

from __future__ import annotations

import threading
import time
import unittest

from slack_channel.socket_mode import SocketModeSession, SocketModeUnavailable, claim, claimed
from tests.doubles import APP, FakeSocket, envelope


class Sockets:
    """Hands out scripted sockets in order and records every opened URL."""

    def __init__(self, *sockets):
        self.sockets, self.opened = list(sockets), []

    def open_url(self):
        return f"wss://wss-primary.slack.com/link/?ticket={len(self.opened)}"

    def connect(self, url):
        self.opened.append(url)
        return self.sockets.pop(0)


def session(*sockets):
    factory = Sockets(*sockets)
    value = SocketModeSession(open_url=factory.open_url, connect=factory.connect, app_id=APP)
    return value, factory


def drain(value, *, attempts=20):
    items = []
    for _ in range(attempts):
        item = value.receive(timeout=0.01)
        if item is not None:
            items.append(item)
    return items


class SocketModeTests(unittest.TestCase):
    def test_hello_must_name_the_paired_app(self):
        wrong_app, not_hello, silent = FakeSocket(app_id="A0OTHER"), FakeSocket(), FakeSocket()
        not_hello.inbound[0] = '{"type":"events_api"}'
        silent.inbound = []
        for socket in (wrong_app, not_hello, silent):
            value, _ = session(socket)
            with self.subTest(first=socket.inbound[:1]), self.assertRaises(SocketModeUnavailable):
                value.start()
            self.assertTrue(socket.closed)

    def test_each_delivery_is_acknowledged_before_it_is_returned(self):
        socket = FakeSocket([
            envelope("events_api", {"event": {"type": "message"}}, "e1"),
            envelope("slash_commands", {"command": "/brane"}, "e2"),
            {"type": "hello", "connection_info": {"app_id": APP}},
            {"type": "future_kind"},
        ])
        value, _ = session(socket)
        value.start()
        items = drain(value)
        self.assertEqual([item["type"] for item in items], ["events_api", "slash_commands"])
        self.assertEqual(socket.sent, [{"envelope_id": "e1"}, {"envelope_id": "e2"}])

    def test_malformed_envelopes_end_intake(self):
        for message in ("not json", "[]", {"type": "events_api", "payload": {}},
                        {"type": "events_api", "envelope_id": "bad id!", "payload": {}},
                        {"type": "events_api", "envelope_id": "e1", "payload": "x"}):
            with self.subTest(message=message):
                value, _ = session(FakeSocket([message]))
                value.start()
                with self.assertRaises(SocketModeUnavailable):
                    drain(value)

    def test_announced_refresh_hands_over_without_a_gap(self):
        old = FakeSocket([
            {"type": "disconnect", "reason": "refresh_requested"},
            envelope("events_api", {"n": "already-sent-to-old"}, "e-old"),
        ])
        new = FakeSocket([envelope("events_api", {"n": "on-new"}, "e-new")])
        value, factory = session(old, new)
        value.start()
        items = drain(value)
        self.assertEqual([item["payload"]["n"] for item in items], ["already-sent-to-old", "on-new"])
        self.assertEqual(len(factory.opened), 2)
        self.assertTrue(old.closed)
        self.assertFalse(new.closed)
        self.assertEqual((old.sent, new.sent), ([{"envelope_id": "e-old"}], [{"envelope_id": "e-new"}]))
        self.assertEqual(value.refreshes, 1)

    def test_refresh_to_a_different_app_ends_intake(self):
        value, _ = session(FakeSocket([{"type": "disconnect", "reason": "warning"}]),
                           FakeSocket(app_id="A0OTHER"))
        value.start()
        with self.assertRaises(SocketModeUnavailable):
            drain(value)

    def test_other_disconnects_and_loss_never_reconnect(self):
        for message in ({"type": "disconnect", "reason": "link_disabled"},
                        {"type": "disconnect", "reason": "too_many_websockets"}, "LOSS"):
            with self.subTest(message=message):
                value, factory = session(FakeSocket([message]), FakeSocket())
                value.start()
                with self.assertRaises(SocketModeUnavailable):
                    drain(value)
                self.assertEqual(len(factory.opened), 1)

    def test_unanswered_ping_is_treated_as_loss(self):
        socket = FakeSocket(pong=False)
        value, _ = session(socket)
        value.ping_seconds, value.pong_seconds = 0.0, 0.05
        value.start()
        with self.assertRaises(SocketModeUnavailable):
            for _ in range(50):
                value.receive(timeout=0.01)
                time.sleep(0.01)
        self.assertGreaterEqual(socket.pings, 1)

    def test_abandon_during_start_closes_the_late_socket(self):
        release = threading.Event()
        socket = FakeSocket()

        def slow_url():
            release.wait(2)
            return "wss://wss-primary.slack.com/link/?ticket=slow"

        value = SocketModeSession(open_url=slow_url, connect=lambda url: socket, app_id=APP)
        failures = []
        worker = threading.Thread(target=lambda: failures.append(_start(value)))
        worker.start()
        value.abandon()
        release.set()
        worker.join(3)
        self.assertEqual(failures, ["revoked"])
        self.assertTrue(socket.closed)
        with self.assertRaises(SocketModeUnavailable):
            value.receive(timeout=0.01)

    def test_one_listener_per_app_in_this_process(self):
        # Slack may send each envelope to any one of the app's open connections.
        with claim(APP):
            with self.assertRaises(SocketModeUnavailable), claim(APP):
                pass
            with claim("A0OTHERAPP"):
                pass
        with claim(APP):  # Released for the next listener, as /new requires.
            pass
        with claim(APP) as hold:
            release = hold()
        self.assertTrue(claimed(APP))  # A start still connecting keeps the app.
        with self.assertRaises(SocketModeUnavailable), claim(APP):
            pass
        release()
        self.assertFalse(claimed(APP))


def _start(value):
    try:
        value.start()
        return "started"
    except SocketModeUnavailable:
        return "revoked"


if __name__ == "__main__":
    unittest.main()
