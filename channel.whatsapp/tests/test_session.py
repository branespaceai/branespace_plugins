"""One live session per device with the helper double; no network or real keys."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.doubles import ROUTE, command, environment
from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel.devices import DeviceLock, DeviceUnavailable
from whatsapp_channel.session import (
    SendOutcomeUnknown,
    SendRefused,
    SessionKey,
    SessionRegistry,
    SessionUnavailable,
)

KEY = SessionKey("0" * 32, "/fixture/node", "sha256:" + "a" * 64, "sha256:" + "b" * 64)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.device = Path(self._temporary.name)
        self.log = self.device / "requests.jsonl"
        self.registry = SessionRegistry()

    def tearDown(self):
        self._temporary.cleanup()

    def open(self, scenario=None, *, route=ROUTE, active=lambda: True, timeout=5):
        return self.registry.open(
            KEY, route, device=self.device, command=command("session", self.device),
            env=environment({"log": str(self.log), **(scenario or {})}), cwd="/",
            active=active, start_timeout=timeout,
        )

    def requests(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_live_session_authorizes_only_the_routes_own_chats(self):
        session = self.open()
        try:
            self.assertTrue(session.alive)
            self.assertIsNotNone(session.live_at.utcoffset())
            self.assertEqual(self.registry.busy(), frozenset({KEY.device_id}))
            self.assertEqual(self.requests()[0]["method"], "authorize")
            self.assertEqual(self.requests()[0]["params"], {"chats": sorted((ACCOUNT, LID))})
        finally:
            self.registry.release(session)
        self.assertEqual(self.registry.busy(), frozenset())
        self.assertFalse(session.alive)

    def test_identity_drift_or_early_close_fails_start(self):
        for scenario in (
            {"identity": {"account": "420700000002@s.whatsapp.net", "lid": LID}},
            {"identity": {"account": ACCOUNT, "lid": ""}},
            {"identity": {"account": ACCOUNT + ":2", "lid": LID}},
            {"identity": {"account": ACCOUNT, "lid": "77000000000009@lid"}},
        ):
            with self.subTest(scenario=scenario), self.assertRaises(SessionUnavailable):
                self.open(scenario)
            self.assertEqual(self.registry.busy(), frozenset())
            DeviceLock(self.device).acquire().release()

    def test_revocation_during_slow_start_returns_promptly(self):
        revoked = threading.Event()
        threading.Timer(0.3, revoked.set).start()
        started = time.monotonic()
        with self.assertRaises(SessionUnavailable):
            self.open({"never_live": True}, active=lambda: not revoked.is_set(), timeout=30)
        self.assertLess(time.monotonic() - started, 3)
        with self.assertRaises(SessionUnavailable):
            self.open({"never_live": True}, timeout=0.5)

    def test_device_is_exclusive_across_registries_and_processes(self):
        session = self.open()
        try:
            with self.assertRaises(SessionUnavailable):
                self.open()
            with self.assertRaises(DeviceUnavailable):
                SessionRegistry().open(
                    KEY, ROUTE, device=self.device, command=command("session", self.device),
                    env=environment(), cwd="/", active=lambda: True, start_timeout=2,
                )
        finally:
            self.registry.release(session)

    def test_send_uses_exact_route_and_reports_acceptance_once(self):
        session = self.open()
        try:
            self.assertEqual(session.send("[Branespace] Hello"), "accepted")
            send = [item for item in self.requests() if item["method"] == "send"]
            self.assertEqual(send[0]["params"], {"chat": ACCOUNT, "text": "[Branespace] Hello"})
            self.assertEqual(len(send), 1)
        finally:
            self.registry.release(session)
        with self.assertRaises(SendRefused):
            session.send("[Branespace] After close")

    def test_refusal_is_not_dispatched_and_unknown_is_never_retried(self):
        for behavior, expected in (("not_authorized", SendRefused), ("send_unknown", SendOutcomeUnknown)):
            with self.subTest(behavior=behavior):
                session = self.open({"send": behavior})
                try:
                    with self.assertRaises(expected):
                        session.send("[Branespace] Hello")
                    self.assertTrue(session.alive)
                    sends = sum(item["method"] == "send" for item in self.requests())
                    self.assertEqual(sends, 1)
                finally:
                    self.registry.release(session)
                    self.log.unlink()

    def test_lost_acknowledgement_is_uncertain_and_closes_intake(self):
        session = self.open({"send": "hang"})
        session.send_timeout = 0.5
        try:
            with self.assertRaises(SendOutcomeUnknown):
                session.send("[Branespace] Hello")
            self.assertFalse(session.alive)
            self.assertEqual(sum(item["method"] == "send" for item in self.requests()), 1)
        finally:
            self.registry.release(session)

    def test_messages_arrive_and_own_sends_are_not_echoed(self):
        now = int(time.time())
        message = {"id": "INBOUND0001", "chat": ACCOUNT, "chat_alt": "", "from_me": True,
                   "timestamp": now, "text": "!brane Hello"}
        session = self.open({"messages": [message], "send": "echo"})
        try:
            self.assertEqual(self._next(session), message)
            session.send("[Branespace] Reply")
            self.assertIsNone(self._next(session, attempts=6))
        finally:
            self.registry.release(session)

    def test_connection_loss_ends_intake_without_reconnect(self):
        session = self.open({"messages": [], "close_after_messages": True})
        try:
            with self.assertRaises(SessionUnavailable):
                for _ in range(40):
                    session.receive(timeout=0.1)
            self.assertFalse(session.alive)
        finally:
            self.registry.release(session)

    def test_find_waits_for_a_restarted_listener_and_matches_exactly(self):
        found = []
        waiter = threading.Thread(target=lambda: found.append(self.registry.find(KEY, ROUTE, timeout=5)))
        waiter.start()
        time.sleep(0.2)
        session = self.open()
        try:
            waiter.join(6)
            self.assertIs(found[0], session)
            other_key = SessionKey(KEY.device_id, KEY.node_path, KEY.node_digest, "sha256:" + "c" * 64)
            self.assertIsNone(self.registry.find(other_key, ROUTE, timeout=0.1))
            self.assertIsNone(self.registry.find(KEY, type(ROUTE)(ACCOUNT, ""), timeout=0.1))
        finally:
            self.registry.release(session)
        self.assertIsNone(self.registry.find(KEY, ROUTE, timeout=0.2))

    @staticmethod
    def _next(session, attempts=20):
        for _ in range(attempts):
            item = session.receive(timeout=0.1)
            if item is not None:
                return item
        return None


if __name__ == "__main__":
    unittest.main()
