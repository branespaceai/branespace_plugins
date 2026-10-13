"""One live session per device; sends use it; nothing reconnects or retries."""

from __future__ import annotations

import threading
import time
import unittest

from signal_channel import devices, signal_cli
from signal_channel.devices import DeviceLock, DeviceUnavailable
from signal_channel.routing import Route
from signal_channel.session import (
    REGISTRY,
    SendOutcomeUnknown,
    SendRefused,
    SessionKey,
    SessionUnavailable,
)
from tests.doubles import ACI, isolated_state, link_device, script, sent

ROUTE = Route(ACI)


class SessionTests(unittest.TestCase):
    def setUp(self):
        state = isolated_state()
        state.__enter__()
        self.addCleanup(state.__exit__, None, None, None)
        self.cli, _ = signal_cli.find()
        self.device = link_device()
        self.key = SessionKey(self.device.device_id, self.cli.path, self.cli.digest)

    def open(self, *, active=lambda: True, **behavior):
        script(self.device.path, **behavior)
        session = REGISTRY.open(
            self.key,
            ROUTE,
            device=self.device.path,
            command=signal_cli.session_command(self.cli, self.device.path, self.device.selector),
            env=signal_cli.environment(self.cli.path),
            active=active,
            start_timeout=20,
        )
        self.addCleanup(REGISTRY.release, session)
        return session

    def test_start_subscribes_and_receives_after_live(self):
        session = self.open(notifications=[{"text": "!brane hello"}])
        self.assertTrue(session.alive)
        params = None
        deadline = time.monotonic() + 5
        while params is None and time.monotonic() < deadline:
            params = session.receive(timeout=0.25)
        self.assertEqual(
            params["result"]["envelope"]["syncMessage"]["sentMessage"]["message"], "!brane hello"
        )
        self.assertEqual(REGISTRY.busy(), frozenset((self.device.device_id,)))
        with self.assertRaises(DeviceUnavailable):
            DeviceLock(self.device.path).acquire(timeout=0)

    def test_sends_go_through_the_live_session_exactly_once(self):
        session = self.open()
        self.assertIs(REGISTRY.find(self.key, ROUTE, timeout=1), session)
        self.assertEqual(session.send("[Branespace] Done"), "accepted")
        self.assertEqual(
            sent(self.device.path), [{"noteToSelf": True, "message": "[Branespace] Done"}]
        )

    def test_unclear_results_are_unknown_and_protocol_refusals_dispatch_nothing(self):
        for behavior, expected in (
            ("partial", SendOutcomeUnknown),
            ("empty", SendOutcomeUnknown),
            ("other", SendOutcomeUnknown),
            (-1, SendOutcomeUnknown),
            (-5, SendOutcomeUnknown),
            (-32602, SendRefused),
        ):
            with self.subTest(behavior=behavior):
                session = self.open(send=behavior)
                with self.assertRaises(expected):
                    session.send("[Branespace] Done")
                REGISTRY.release(session)
        # The fake answers error codes before it would record a send.
        self.assertEqual(len(sent(self.device.path)), 3)

    def test_a_lost_signal_cli_is_unknown_and_ends_intake(self):
        session = self.open(send="exit")
        with self.assertRaises(SendOutcomeUnknown):
            session.send("[Branespace] Done")
        self.assertFalse(session.alive)
        with self.assertRaises(SessionUnavailable):
            session.receive(timeout=0.1)
        with self.assertRaises(SendRefused):
            session.send("[Branespace] again")

    def test_exit_after_start_ends_intake_without_restart(self):
        session = self.open(notifications=["EXIT"])
        deadline = time.monotonic() + 5
        with self.assertRaises(SessionUnavailable):
            while time.monotonic() < deadline:
                session.receive(timeout=0.25)
        self.assertIsNone(REGISTRY.find(self.key, ROUTE, timeout=0))

    def test_revocation_during_a_slow_start_returns_promptly(self):
        stop = threading.Event()
        threading.Timer(0.5, stop.set).start()
        started = time.monotonic()
        with self.assertRaises(SessionUnavailable):
            self.open(active=lambda: not stop.is_set(), version="hang")
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(REGISTRY.busy(), frozenset())
        DeviceLock(self.device.path).acquire(timeout=0).release()

    def test_failed_start_releases_everything(self):
        for behavior in ({"subscribeReceive": -1}, {"version": "exit"}):
            with self.subTest(behavior=behavior), self.assertRaises(SessionUnavailable):
                self.open(**behavior)
        self.assertEqual(REGISTRY.busy(), frozenset())
        DeviceLock(self.device.path).acquire(timeout=0).release()

    def test_one_session_per_device(self):
        self.open()
        with self.assertRaises(SessionUnavailable):
            self.open()

    def test_a_route_without_its_live_session_finds_nothing(self):
        other = SessionKey(self.device.device_id, self.cli.path, "sha256:" + "0" * 64)
        self.open()
        self.assertIsNone(REGISTRY.find(other, ROUTE, timeout=0.2))
        self.assertIsNone(
            REGISTRY.find(self.key, Route("00000000-0000-4000-8000-000000000000"), timeout=0.2)
        )
        self.assertEqual(devices.linked_device().aci, ACI)


if __name__ == "__main__":
    unittest.main()
