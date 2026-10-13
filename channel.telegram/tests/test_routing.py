"""Pure admission evidence: only the paired user's fresh original private text."""

from __future__ import annotations

import time
import unittest
from datetime import UTC, datetime, timedelta

from telegram_channel.routing import (
    InvalidEvidence,
    Route,
    admit_message,
    chat_label,
    outgoing_text,
    telegram_id,
)
from tests.doubles import BOT, SETTINGS, USER, USERNAME, route, sender, update

ROUTE = Route(BOT, USER)


def admit(value, *, live_at=None, now=None):
    now = now or datetime.now(UTC)
    return admit_message(
        value,
        route=ROUTE,
        username=USERNAME,
        live_at=live_at or now - timedelta(seconds=5),
        now=now,
    )


class RouteTests(unittest.TestCase):
    def test_route_facts_are_exact(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        for value, settings in (
            (route(), {**SETTINGS, "bot_username": USERNAME}),
            (route(), {**SETTINGS, "transport": "webhook"}),
            (route(), {**SETTINGS, "bot_id": "-100123"}),
            (route(account_id="7000000009"), SETTINGS),
            (route(chat_id="5000000009"), SETTINGS),
            (route(direction="self"), SETTINGS),
            (route(participant_id=BOT, chat_id=BOT), SETTINGS),
        ):
            with self.subTest(value=value, settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(value, settings)

    def test_ids_are_positive_decimal_integers(self):
        self.assertEqual(telegram_id(5), "5")
        self.assertEqual(telegram_id("5000000002"), "5000000002")
        for value in (0, -100123, True, 2**53, "007", "-5", "5 ", 5.0, None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                telegram_id(value)


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_original_private_text_is_admitted(self):
        admitted = admit(update(7, "  Plan my afternoon  "))
        self.assertEqual((admitted.message_id, admitted.text), ("107", "Plan my afternoon"))
        self.assertIsNotNone(admitted.created_at.utcoffset())

    def test_commands_addressed_to_this_bot_lose_the_suffix(self):
        self.assertEqual(admit(update(7, "/status@" + USERNAME.lower())).text, "/status")
        self.assertEqual(
            admit(update(7, "/approve@" + USERNAME + " ABCD2345")).text, "/approve ABCD2345"
        )
        self.assertEqual(admit(update(7, "/status")).text, "/status")
        self.assertEqual(admit(update(7, "mail me@example.com")).text, "mail me@example.com")
        with self.assertRaises(InvalidEvidence):
            admit(update(7, "/status@OtherBot"))

    def test_everything_but_the_paired_users_original_text_is_rejected(self):
        group = {"id": -100123, "type": "supergroup", "title": "G"}
        cases = {
            "other user": update(7, user="5000000009"),
            "group": update(7, chat=group),
            "chat of another user": update(7, chat={"id": 5000000009, "type": "private"}),
            "bot sender": update(7, **{"from": sender(is_bot=True)}),
            "missing bot flag": update(7, **{"from": {"id": int(USER), "first_name": "I"}}),
            "forwarded": update(7, forward_origin={"type": "user", "date": 1}),
            "reply": update(7, reply_to_message={"message_id": 1}),
            "quote": update(7, quote={"text": "x"}),
            "edited": update(7, edit_date=int(time.time())),
            "via bot": update(7, via_bot={"id": 1, "is_bot": True}),
            "topic": update(7, message_thread_id=3),
            "business": update(7, business_connection_id="b"),
            "sender chat": update(7, sender_chat={"id": -100123, "type": "channel"}),
            "photo caption": {
                "update_id": 7,
                "message": {**update(7)["message"], "caption": "x", "photo": [{}]},
            },
            "no text": {
                "update_id": 7,
                "message": {k: v for k, v in update(7)["message"].items() if k != "text"},
            },
            "edited update": {"update_id": 7, "edited_message": update(7)["message"]},
            "extra update key": {**update(7), "callback_query": {}},
            "own reply": update(7, "[Branespace] done"),
            "empty": update(7, "   "),
            "nul": update(7, "a\0b"),
            "oversized": update(7, "é" * 8_193),
            "lone surrogate": update(7, "\ud800"),
            "bad message id": update(7, message_id=0),
            "bool date": update(7, date=True),
            "not a dict": [update(7)],
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                admit(value)

    def test_only_messages_after_the_live_second_and_inside_the_window(self):
        now = datetime(2026, 9, 28, 12, 0, 0, 500_000, UTC)
        stamp = int(now.timestamp())
        with self.assertRaises(InvalidEvidence):
            admit(update(7, date=stamp), live_at=now, now=now)  # The live second itself.
        self.assertEqual(admit(update(7, date=stamp + 1), live_at=now, now=now).text, "Hello")
        early = now - timedelta(seconds=200)
        for date in (stamp - 99, stamp + 30):
            with self.subTest(date=date - stamp):
                self.assertEqual(admit(update(7, date=date), live_at=early, now=now).text, "Hello")
        for date in (stamp - 101, stamp + 31):
            with self.subTest(date=date - stamp), self.assertRaises(InvalidEvidence):
                admit(update(7, date=date), live_at=early, now=now)
        with self.assertRaises(InvalidEvidence):
            admit(update(7), live_at=datetime(2026, 9, 28), now=now)


class OutgoingTests(unittest.TestCase):
    def test_text_is_bounded_in_utf16_units_and_never_truncated(self):
        self.assertEqual(outgoing_text("x" * 4_096), "x" * 4_096)
        self.assertEqual(len(outgoing_text("😀" * 2_048)), 2_048)
        for text in ("x" * 4_097, "😀" * 2_049, "\udfff"):
            with self.subTest(size=len(text)), self.assertRaises(InvalidEvidence):
                outgoing_text(text)

    def test_labels_lead_with_the_unique_handle_and_names_cannot_imitate_one(self):
        self.assertEqual(chat_label(sender()), "@ivanfixture · Ivan Fixture · Telegram")
        self.assertEqual(
            chat_label(sender(username=None, last_name=None)), "Ivan · id 5000000002 · Telegram"
        )
        self.assertEqual(
            chat_label(sender(first_name="Iv\u202ean\n", last_name="  ")),
            "@ivanfixture · Ivan · Telegram",
        )
        self.assertEqual(
            chat_label(sender(username="bad name!")), "Ivan Fixture · id 5000000002 · Telegram"
        )
        mimic = sender(
            first_name="@ivanfixture · Ivan (id 1)", last_name=None, username="x_attacker"
        )
        self.assertEqual(chat_label(mimic), "@x_attacker · ivanfixture Ivan id 1 · Telegram")
        self.assertEqual(
            len(chat_label(sender(first_name="A" * 300))), len("@ivanfixture ·  · Telegram") + 64
        )
        for value in (sender(first_name="\n@", last_name=None), None, {"id": 1}):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                chat_label(value)


if __name__ == "__main__":
    unittest.main()
