"""Pure evidence rules; synthetic identities only."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta

from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel.routing import (
    InvalidEvidence,
    Route,
    admit_text,
    normalize_jid,
    phone_label,
)

ROUTE = Route(ACCOUNT, LID)


def message(now, **changes):
    value = {
        "id": "3EB0C4F5A1B2C3D4", "chat": ACCOUNT, "chat_alt": "", "from_me": True,
        "timestamp": int(now.timestamp()), "text": "!brane Hello",
    }
    value.update(changes)
    return value


class JidTests(unittest.TestCase):
    def test_device_agent_and_legacy_server_are_normalized(self):
        self.assertEqual(normalize_jid("420700000001:12@s.whatsapp.net"), ACCOUNT)
        self.assertEqual(normalize_jid("420700000001_1:2@c.us"), ACCOUNT)
        self.assertEqual(normalize_jid("77000000000001:4@lid", server="lid"), LID)
        self.assertEqual(phone_label(ACCOUNT), "+420700000001")

    def test_groups_broadcasts_and_malformed_ids_are_rejected(self):
        for value in (
            "12345678@g.us", "status@broadcast", "123@newsletter", "0420700000001@s.whatsapp.net",
            "abc@s.whatsapp.net", "", None, 42, "420700000001@s.whatsapp.net ", "1" * 70 + "@lid",
        ):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                normalize_jid(value)
        with self.assertRaises(InvalidEvidence):
            normalize_jid(LID, server="s.whatsapp.net")


class RouteTests(unittest.TestCase):
    def payload(self, **changes):
        value = {"account_id": ACCOUNT, "chat_id": ACCOUNT, "participant_id": ACCOUNT,
                 "direction": "self"}
        value.update(changes)
        return value

    def test_only_the_accounts_own_chat_is_a_route(self):
        self.assertEqual(Route.from_route(self.payload(), lid=LID), ROUTE)
        self.assertEqual(ROUTE.chats, tuple(sorted((ACCOUNT, LID))))
        self.assertEqual(Route.from_route(self.payload(), lid="").chats, (ACCOUNT,))
        other = "420700000002@s.whatsapp.net"
        for changes in (
            {"direction": "incoming"}, {"chat_id": other}, {"participant_id": other},
            {"account_id": "420700000001:3@s.whatsapp.net"}, {"account_id": LID},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(self.payload(**changes), lid=LID)
        with self.assertRaises(InvalidEvidence):
            Route.from_route(self.payload(), lid=ACCOUNT)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.live_at = self.now - timedelta(seconds=5)

    def admit(self, payload):
        return admit_text(payload, route=ROUTE, live_at=self.live_at, now=self.now)

    def test_fresh_self_request_strips_the_command_prefix(self):
        admitted = self.admit(message(self.now, text="  !brane   Plan my day  "))
        self.assertEqual(admitted.text, "Plan my day")
        self.assertEqual(admitted.message_id, "3EB0C4F5A1B2C3D4")
        self.assertIsNotNone(admitted.created_at.utcoffset())
        for chat, alias in ((LID, ""), (ACCOUNT, LID), (LID, ACCOUNT)):
            with self.subTest(chat=chat, alias=alias):
                self.admit(message(self.now, chat=chat, chat_alt=alias))

    def test_message_older_than_100_seconds_is_refused_before_core_rechecks_it(self):
        # Core refuses evidence older than 120 seconds when it checks again slightly later.
        live_at = self.now - timedelta(minutes=10)
        for age in (90, 110):
            stamp = int((self.now - timedelta(seconds=age)).timestamp())
            payload = message(self.now, timestamp=stamp)
            if age < 100:
                admit_text(payload, route=ROUTE, live_at=live_at, now=self.now)
                continue
            with self.subTest(age=age), self.assertRaises(InvalidEvidence):
                admit_text(payload, route=ROUTE, live_at=live_at, now=self.now)

    def test_fail_closed_on_each_evidence_dimension(self):
        old = int((self.now - timedelta(minutes=5)).timestamp())
        future = int((self.now + timedelta(minutes=5)).timestamp())
        before_live = int((self.live_at - timedelta(seconds=2)).timestamp())
        for changes in (
            {"chat": "420700000002@s.whatsapp.net"},
            {"chat_alt": "420700000002@s.whatsapp.net"},
            {"chat": "420700000001:2@s.whatsapp.net"},
            {"from_me": False}, {"from_me": 1},
            {"timestamp": old}, {"timestamp": future}, {"timestamp": before_live},
            {"timestamp": "1"}, {"timestamp": True},
            {"text": "Hello"}, {"text": "!braneHello"}, {"text": "!brane    "},
            {"text": "[Branespace] !brane Hello"}, {"text": "!brane \0"},
            {"text": "!brane " + "x" * 16_384}, {"text": 7},
            {"id": ""}, {"id": "short"}, {"id": "has space 12345"}, {"id": 12345678},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                self.admit(message(self.now, **changes))

    def test_unexpected_or_missing_fields_are_rejected(self):
        extra = {**message(self.now), "quoted": "anything"}
        missing = message(self.now)
        del missing["chat_alt"]
        for payload in (extra, missing, None, [], "!brane Hello"):
            with self.subTest(payload=payload), self.assertRaises(InvalidEvidence):
                self.admit(payload)

    def test_message_stamped_in_the_live_second_is_dropped_not_offered(self):
        # Core's receiver started before the session: whole-second evidence from the
        # live second could predate it, so only later seconds are admissible.
        live_at = datetime.fromtimestamp(1_790_000_000.5, UTC)
        now = live_at + timedelta(seconds=3)
        with self.assertRaises(InvalidEvidence):
            admit_text(message(now, timestamp=1_790_000_000), route=ROUTE, live_at=live_at, now=now)
        admit_text(message(now, timestamp=1_790_000_001), route=ROUTE, live_at=live_at, now=now)

    def test_host_clock_without_timezone_is_rejected(self):
        with self.assertRaises(InvalidEvidence):
            admit_text(message(self.now), route=ROUTE, live_at=self.live_at.replace(tzinfo=None),
                       now=self.now)


if __name__ == "__main__":
    unittest.main()
