"""Pure admission evidence: only the paired user's fresh original plain direct message."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta

from discord_channel.routing import (
    InvalidEvidence,
    Route,
    admit_message,
    outgoing_text,
    snowflake,
    user_label,
)
from tests.doubles import APPLICATION, BOT, CHAT, OTHER, SETTINGS, USER, message, owner, route

ROUTE = Route(APPLICATION, BOT, CHAT, USER)
DOT = chr(0x00B7)
SMILE = chr(0x1F600)


def admit(value, *, live_at=None, now=None):
    now = now or datetime.now(UTC)
    return admit_message(value, route=ROUTE, live_at=live_at or now - timedelta(seconds=5), now=now)


class RouteTests(unittest.TestCase):
    def test_route_facts_are_exact(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        for value, settings in (
            (route(), {**SETTINGS, "bot_username": "brane"}),
            (route(), {**SETTINGS, "transport": "webhook"}),
            (route(), {**SETTINGS, "bot_id": "0"}),
            (route(), {k: v for k, v in SETTINGS.items() if k != "application_id"}),
            (route(account_id=OTHER), SETTINGS),
            (route(account_id="12", chat_id="12"), {**SETTINGS, "bot_id": "12"}),
            (route(chat_id=USER), SETTINGS),
            (route(direction="self"), SETTINGS),
            (route(participant_id=BOT), SETTINGS),
            (route(participant_id="-5"), SETTINGS),
        ):
            with self.subTest(value=value, settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(value, settings)

    def test_ids_are_decimal_strings_below_two_to_the_64(self):
        self.assertEqual(snowflake("80351110224678912"), "80351110224678912")
        self.assertEqual(snowflake(str(2**64 - 1)), str(2**64 - 1))
        for value in (0, 80351110224678912, "0", "007", "-5", "5 ", str(2**64), "1e9", True, None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                snowflake(value)


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_plain_direct_message_is_admitted(self):
        admitted = admit(message(text="  Plan my afternoon  "))
        self.assertEqual(
            (admitted.message_id, admitted.text), ("1300000000000000100", "Plan my afternoon")
        )
        self.assertEqual(admitted.created_at.utcoffset(), timedelta(0))
        self.assertEqual(admit(message(text="/approve ABCD2345")).text, "/approve ABCD2345")

    def test_discords_own_additions_do_not_change_a_plain_message(self):
        for changes in (
            {"flags": 1 << 12},  # Sent silently.
            {"flags": 1 << 2},
            {"embeds": [{"type": "link", "url": "https://example.com"}]},  # A link preview.
            {"mentions": [{"id": OTHER}]},
            {"tts": True},
            {"pinned": False, "nonce": None},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(admit(message(**changes)).text, "Hello")
        lean = {k: v for k, v in message().items() if k not in ("channel_type", "flags")}
        self.assertEqual(admit(lean).text, "Hello")

    def test_everything_but_the_paired_users_plain_text_is_rejected(self):
        author = {"id": USER, "username": "ivan.fixture", "discriminator": "0"}
        cases = {
            "other user": message(user=OTHER),
            "other channel": message(channel_id="1200000000000000009"),
            "group dm": message(channel_type=3),
            "server channel": message(channel_type=0),
            "bool channel type": message(channel_type=True),
            "server": message(guild_id="1400000000000000001"),
            "member": message(member={"roles": []}),
            "webhook": message(webhook_id="1400000000000000002"),
            "bot author": message(author={**author, "bot": True}),
            "system author": message(author={**author, "system": True}),
            "no author": message(author=None),
            "reply": message(
                type=19, message_reference={"type": 0, "message_id": "1", "channel_id": CHAT}
            ),
            "reference on a default message": message(message_reference={"message_id": "1"}),
            "forward": message(
                message_reference={"type": 1, "message_id": "1", "channel_id": CHAT},
                message_snapshots=[{"message": {"content": "x"}}],
                flags=1 << 14,
            ),
            "replied message": message(referenced_message={"id": "1"}),
            "command": message(type=20, interaction_metadata={"id": "1"}),
            "bool type": message(type=False),
            "call": message(type=3, call={"participants": []}),
            "attachment": message(attachments=[{"id": "1", "filename": "a.png"}]),
            "no attachments field": {k: v for k, v in message().items() if k != "attachments"},
            "voice": message(attachments=[{"id": "1"}], flags=1 << 13),
            "sticker": message(sticker_items=[{"id": "1", "name": "x"}]),
            "poll": message(poll={"question": {"text": "x"}}),
            "components": message(components=[{"type": 1}]),
            "components v2": message(flags=1 << 15),
            "crosspost": message(flags=1 << 1),
            "bool flags": message(flags=True),
            "thread": message(thread={"id": "1"}),
            "activity": message(activity={"type": 1}),
            "application": message(application_id=APPLICATION),
            "edited": message(edited_timestamp="2026-11-28T10:00:00+00:00"),
            "own reply": message(text="[Branespace] done"),
            "empty": message(text="   "),
            "nul": message(text="a\0b"),
            "oversized": message(text=chr(0xE9) * 8_193),
            "lone surrogate": message(text=chr(0xD800)),
            "not text": message(content=None),
            "bad id": message(message_id="0"),
            "number id": message(message_id=1300000000000000100),
            "naive time": message(timestamp="2026-11-28T10:00:00"),
            "bad time": message(timestamp="yesterday"),
            "not a dict": [message()],
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                admit(value)

    def test_only_messages_after_going_live_and_inside_the_window(self):
        now = datetime(2026, 11, 28, 12, 0, 0, 500_000, UTC)
        live = now - timedelta(seconds=1)
        on_time = message(timestamp=live.isoformat())
        self.assertEqual(admit(on_time, live_at=live, now=now).text, "Hello")
        early = message(timestamp=(live - timedelta(microseconds=1)).isoformat())
        with self.assertRaises(InvalidEvidence):
            admit(early, live_at=live, now=now)
        long_ago = now - timedelta(seconds=300)
        for offset, admitted in ((-99, True), (30, True), (-101, False), (31, False)):
            with self.subTest(offset=offset):
                value = message(timestamp=(now + timedelta(seconds=offset)).isoformat())
                if admitted:
                    self.assertEqual(admit(value, live_at=long_ago, now=now).text, "Hello")
                else:
                    with self.assertRaises(InvalidEvidence):
                        admit(value, live_at=long_ago, now=now)
        with self.assertRaises(InvalidEvidence):
            admit(message(), live_at=datetime(2026, 11, 28), now=now)


class OutgoingTests(unittest.TestCase):
    def test_every_markup_character_is_escaped_and_nothing_else_changes(self):
        markup = "\\*_~|`#-.+[]()<>@:"
        self.assertEqual(outgoing_text(markup), "".join("\\" + c for c in markup))
        plain = "Plain words 0123 , ; ' \" ! ? / = & % $ ^ { }\n\tline " + chr(0xE9) + SMILE
        self.assertEqual(outgoing_text(plain), plain)
        self.assertEqual(
            outgoing_text("[Branespace] Run `ls -la` at https://example.com/a_b <@1> 1. ok"),
            "\\[Branespace\\] Run \\`ls \\-la\\` at https\\://example\\.com/a\\_b \\<\\@1\\> "
            "1\\. ok",
        )

    def test_the_limit_counts_utf16_units_after_escaping_and_never_truncates(self):
        self.assertEqual(outgoing_text("x" * 2_000), "x" * 2_000)
        self.assertEqual(len(outgoing_text("." * 1_000)), 2_000)
        self.assertEqual(outgoing_text(SMILE * 1_000), SMILE * 1_000)
        for text in ("x" * 2_001, "." * 1_001, SMILE * 1_001, "x" * 1_999 + "_", chr(0xDFFF)):
            with self.subTest(size=len(text)), self.assertRaises(InvalidEvidence):
                outgoing_text(text)

    def test_labels_lead_with_the_unique_handle_and_names_cannot_imitate_one(self):
        self.assertEqual(user_label(owner()), f"@ivan.fixture {DOT} Ivan Fixture {DOT} Discord")
        self.assertEqual(user_label(owner(global_name=None)), f"@ivan.fixture {DOT} Discord")
        self.assertEqual(
            user_label(owner(global_name="Iv" + chr(0x202E) + "an\n", username="Bad Name")),
            f"Ivan {DOT} id {USER} {DOT} Discord",
        )
        self.assertEqual(
            user_label(owner(discriminator="1234", global_name=None)), f"id {USER} {DOT} Discord"
        )
        mimic = owner(global_name=f"@ivan.fixture {DOT} Ivan (id 1)", username="x_attacker")
        self.assertEqual(
            user_label(mimic), f"@x_attacker {DOT} ivan.fixture Ivan id 1 {DOT} Discord"
        )
        self.assertEqual(
            len(user_label(owner(global_name="A" * 300))),
            len(f"@ivan.fixture {DOT}  {DOT} Discord") + 64,
        )
        for value in (None, {"id": "x"}, {"username": "ivan"}):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                user_label(value)


if __name__ == "__main__":
    unittest.main()
