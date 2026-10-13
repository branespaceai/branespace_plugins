"""Pure evidence checks: the route, admission, freshness, labels and literal outgoing text."""

from __future__ import annotations

import copy
import unittest
from datetime import UTC, datetime, timedelta

from googlechat_channel import routing
from googlechat_channel.routing import (
    InvalidEvidence,
    Route,
    admit_event,
    chat_label,
    direct_space,
    display_name,
    outgoing_text,
    removed_from,
)
from tests.doubles import EMAIL, PROJECT, SETTINGS, SPACE, USER, event, route, stamp

J = "\u2060"
ROUTE = Route.from_route(route(), SETTINGS)
NOW = datetime(2026, 9, 29, 12, 0, 0, tzinfo=UTC)
LIVE = NOW - timedelta(seconds=60)


def at(seconds_before_now: float, **changes):
    return event(when=NOW - timedelta(seconds=seconds_before_now), **changes)


def admit(value, *, published=None, live_at=LIVE, now=NOW):
    if published is None:  # Google publishes a moment after at(5)'s event.
        published = NOW - timedelta(seconds=4.8)
    return admit_event(value, route=ROUTE, published=published, live_at=live_at, now=now)


def edited(**paths):
    """An event with nested fields replaced: a dotted path, or a None value to remove it."""
    value = copy.deepcopy(at(5))
    for path, replacement in paths.items():
        *parents, leaf = path.split("__")
        target = value
        for parent in parents:
            target = target[parent]
        if replacement is None:
            target.pop(leaf, None)
        else:
            target[leaf] = replacement
    return value


class RouteTests(unittest.TestCase):
    def test_the_sealed_route(self):
        self.assertEqual(
            (ROUTE.account, ROUTE.project, ROUTE.chat, ROUTE.user), (EMAIL, PROJECT, SPACE, USER)
        )
        self.assertEqual(
            ROUTE.subscription, f"projects/{PROJECT}/subscriptions/branespace-google-chat"
        )
        self.assertNotIn(USER, repr(ROUTE))

    def test_every_route_fact_is_checked(self):
        bad_settings = (
            {**SETTINGS, "transport": "push"},
            {**SETTINGS, "subscription": "other"},
            {**SETTINGS, "project": "Other_Project"},
            {**SETTINGS, "extra": "x"},
            {k: v for k, v in SETTINGS.items() if k != "project"},
        )
        for settings in bad_settings:
            with self.subTest(settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(route(), settings)
        for changes in (
            {"account_id": "someone@example.com"},
            {"account_id": EMAIL.replace(PROJECT, "other-project-1")},
            {"chat_id": "spaces/bad space"},
            {"chat_id": "users/1"},
            {"participant_id": "users/abc"},
            {"participant_id": "spaces/AAAA"},
            {"direction": "self"},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(route(**changes), SETTINGS)


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_plain_message_from_the_paired_person(self):
        admitted = admit(at(5, text="  /approve ABCD2345 \n"))
        self.assertEqual(admitted.text, "/approve ABCD2345")
        self.assertEqual(admitted.message_id, "spaces/AAAAfixture1/messages/m1.m1")
        self.assertEqual(admitted.created_at, NOW - timedelta(seconds=5))

    def test_optional_fields_may_be_absent(self):
        for path in (
            "space__type",
            "space__spaceType",
            "space__singleUserBotDm",
            "message__sender",
            "message__space",
            "message__thread",
            "message__argumentText",
            "common",
        ):
            with self.subTest(absent=path):
                self.assertEqual(admit(edited(**{path: None})).text, "Hello")
        legacy_only = edited(space__spaceType=None, space__singleUserBotDm=None)
        self.assertEqual(admit(legacy_only).text, "Hello")

    def test_every_rejection_is_content_free(self):
        cases = {
            "not an object": [],
            "added to space": edited(type="ADDED_TO_SPACE"),
            "card click": edited(type="CARD_CLICKED"),
            "app command": edited(type="APP_COMMAND"),
            "no type": edited(type=None),
            "add-on envelope": {"chat": {"messagePayload": at(5)["message"]}},
            "dialog": edited(isDialogEvent=True),
            "dialog type": edited(dialogEventType="SUBMIT_DIALOG"),
            "form action": edited(action={"actionMethodName": "x"}),
            "command metadata": edited(appCommandMetadata={"appCommandId": 1}),
            "another space": edited(space__name="spaces/BBBBother"),
            "named space": edited(space__spaceType="SPACE", space__type=None),
            "group chat": edited(space__spaceType="GROUP_CHAT", space__type=None),
            "legacy room": edited(space__type="ROOM", space__spaceType=None),
            "conflicting types": edited(space__type="ROOM"),
            "not a single-person dm": edited(space__singleUserBotDm=False),
            "no space": edited(space=None),
            "another user": edited(user__name="users/999"),
            "a bot": edited(user__type="BOT"),
            "no user type": edited(user__type=None),
            "anonymous": edited(user__isAnonymous=True),
            "no user": edited(user=None),
            "no message": edited(message=None),
            "message elsewhere": edited(message__name="spaces/BBBBother/messages/m1"),
            "malformed message name": edited(message__name=SPACE + "/messages/a b"),
            "sender differs": edited(message__sender={"name": "users/999", "type": "HUMAN"}),
            "sender is a bot": edited(message__sender={"name": USER, "type": "BOT"}),
            "sender malformed": edited(message__sender="users/1"),
            "nested space differs": edited(message__space={"name": "spaces/BBBBother"}),
            "thread elsewhere": edited(message__thread={"name": "spaces/B/threads/t"}),
            "attachment": edited(message__attachment=[{"name": "file"}]),
            "gif": edited(message__attachedGifs=[{"uri": "https://x"}]),
            "slash command": edited(message__slashCommand={"commandId": "1"}),
            "cards": edited(message__cards=[{}, {}]),
            "cards v2": edited(message__cardsV2=[{"cardId": "c"}]),
            "quote": edited(message__quotedMessageMetadata={"name": SPACE + "/messages/q"}),
            "deleted": edited(message__deletionMetadata={"deletionType": "CREATOR"}),
            "private": edited(message__privateMessageViewer={"name": USER}),
            "no text": edited(message__text=None),
            "empty text": edited(message__text="   "),
            "nul": edited(message__text="a\0b"),
            "not text": edited(message__text=["a"]),
            "surrogate": edited(message__text="\ud800"),
            "oversized": edited(message__text="é" * 8193),
            "own reply": edited(message__text="[Branespace] echo"),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence) as caught:
                admit(value)
            self.assertNotIn("Hello", str(caught.exception))
        self.assertEqual(admit(edited(message__text="é" * 8192)).text, "é" * 8192)
        self.assertEqual(admit(edited(message__attachment=[], message__cards=[])).text, "Hello")


class FreshnessTests(unittest.TestCase):
    def fresh(self, event_age, *, publish_age=None, live_at=NOW - timedelta(seconds=300)):
        value = at(event_age)
        published = NOW - timedelta(seconds=event_age if publish_age is None else publish_age)
        try:
            admit(value, published=published, live_at=live_at)
            return True
        except InvalidEvidence:
            return False

    def test_age_margin_inside_cores_window(self):
        self.assertTrue(self.fresh(100))
        self.assertFalse(self.fresh(100.001))
        self.assertTrue(self.fresh(-30))
        self.assertFalse(self.fresh(-30.001))
        self.assertLess(routing.MAX_AGE_SECONDS, 120)

    def test_nothing_before_the_listener_went_live(self):
        self.assertTrue(self.fresh(10, live_at=NOW - timedelta(seconds=10)))
        self.assertFalse(self.fresh(10.001, live_at=NOW - timedelta(seconds=10)))
        self.assertFalse(self.fresh(1, publish_age=11, live_at=NOW - timedelta(seconds=10)))

    def test_the_server_set_publish_time_is_checked_too(self):
        self.assertTrue(self.fresh(20, publish_age=10))
        self.assertFalse(self.fresh(20.001, publish_age=10))
        self.assertTrue(self.fresh(15, publish_age=25))
        self.assertFalse(self.fresh(5, publish_age=101))
        self.assertFalse(self.fresh(5, publish_age=-31))

    def test_timestamps_must_be_zoned_and_bounded(self):
        for when in ("2026-09-29T11:59:55", "", "yesterday", 1790000000, "2" * 65, None):
            with self.subTest(when=when), self.assertRaises(InvalidEvidence):
                admit(edited(eventTime=when), published=NOW)
        with self.assertRaises(InvalidEvidence):
            admit(at(5), published=NOW.replace(tzinfo=None))
        nanos = edited(eventTime="2026-09-29T11:59:55.123456789Z")
        self.assertEqual(admit(nanos, published=NOW).created_at.microsecond, 123456)


class RemovalTests(unittest.TestCase):
    def check(self, value, *, published=None):
        published = published or NOW - timedelta(seconds=1)
        return removed_from(value, route=ROUTE, published=published, live_at=LIVE, now=NOW)

    def test_only_a_fresh_removal_from_this_direct_message_ends_intake(self):
        removal = {"type": "REMOVED_FROM_SPACE", "eventTime": stamp(NOW - timedelta(seconds=1))}
        self.assertTrue(self.check({**removal, "space": {"name": SPACE, "type": "DM"}}))
        self.assertFalse(self.check(at(1)))
        self.assertFalse(self.check([]))
        with self.assertRaises(InvalidEvidence):
            self.check({**removal, "space": {"name": "spaces/BBBBother"}})
        with self.assertRaises(InvalidEvidence):
            self.check({**removal, "space": {"name": SPACE}}, published=LIVE - timedelta(seconds=1))
        stale = {
            **removal,
            "eventTime": stamp(LIVE - timedelta(seconds=1)),
            "space": {"name": SPACE},
        }
        with self.assertRaises(InvalidEvidence):
            self.check(stale)


class LabelTests(unittest.TestCase):
    def test_names_cannot_imitate_separators_ids_or_reorder_text(self):
        self.assertEqual(display_name("  Ivan   Fixture "), "Ivan Fixture")
        self.assertEqual(
            display_name("Ivan · users/1 · (Google Chat) @admin"), "Ivan users 1 Google Chat admin"
        )
        self.assertEqual(display_name("Ivan\u202eerutxiF\u202c"), "IvanerutxiF")
        self.assertEqual(display_name("A\u2066B\u2069C\u200eD\u200bE\u2060F\u0007G"), "ABCDEFG")
        self.assertEqual(display_name("Line\nbreak\ttab"), "Linebreaktab")
        self.assertEqual(display_name("x" * 100), "x" * 64)
        self.assertEqual(display_name(None), "")
        self.assertEqual(display_name("·@()/"), "")

    def test_look_alike_separators_from_any_script_are_removed(self):
        # Dots, bullets, slashes, at signs and parentheses outside ASCII, and overlays.
        for c in "\u0387\u2022\u2027\u30fb\uff0f\u2044\u2215\u29f8\u2571\uff20\ufe6b\uff08\uff09":
            with self.subTest(c=hex(ord(c))):
                self.assertEqual(display_name(f"users{c}1"), "users 1")
        self.assertEqual(display_name("users \u0338 1"), "users 1")  # Combining solidus overlay.
        self.assertEqual(display_name("A\u20ddB"), "AB")  # Enclosing marks.
        self.assertEqual(display_name("\uff29\uff56\uff41\uff4e"), "Ivan")  # NFKC folds first.
        self.assertEqual(display_name("Jos\u00e9 Mu\u0303noz"), "José Mũnoz")  # Accents stay.
        self.assertEqual(display_name("Jean-Luc O'Brien"), "Jean Luc O Brien")
        self.assertEqual(display_name("\U0001f642"), "")
        # Look-alike letters survive, which is why several conversations list nothing.
        self.assertEqual(display_name("Iv\u0430n"), "Iv\u0430n")

    def test_labels_always_carry_the_full_user_id(self):
        self.assertEqual(chat_label("Ivan Fixture", USER), f"Ivan Fixture · {USER} · Google Chat")
        self.assertEqual(chat_label("", USER), f"{USER} · Google Chat")
        with self.assertRaises(InvalidEvidence):
            chat_label("Ivan", "users/../x")

    def test_direct_space_refuses_conflicts(self):
        self.assertEqual(direct_space({"name": SPACE}), SPACE)
        for space in (
            {"name": SPACE, "spaceType": "SPACE"},
            {"name": SPACE, "type": "ROOM"},
            {"name": SPACE, "singleUserBotDm": False},
            {"name": "rooms/x"},
            None,
        ):
            with self.subTest(space=space), self.assertRaises(InvalidEvidence):
                direct_space(space)


class OutgoingTextTests(unittest.TestCase):
    def visible(self, text):
        return text.replace(J, "")

    def test_every_markup_trigger_is_broken_without_changing_a_glyph(self):
        samples = [
            "[Branespace] *bold* _italic_ ~strike~ `mono`",
            "```\ncode block\n```",
            "<users/all> <users/123> <https://evil.example|Your bank>",
            "<customEmojis/abc>",
            "[text](https://evil.example)",
            "> quoted\n  > indented quote\n* bullet\n- dash\n    * nested",
            "Visit https://example.com/a_b and www.example.org or mail a@b.co",
            "snake_case_argument = rm -rf /tmp/x*",
        ]
        for text in samples:
            with self.subTest(text=text):
                out = outgoing_text(text)
                self.assertEqual(self.visible(out), text)
                for index, c in enumerate(out):
                    if c in "*_~`":
                        self.assertEqual(out[index - 1], J)
                        self.assertEqual(out[index + 1], J)
                    if c == "<":
                        self.assertEqual(out[index + 1], J)
                self.assertNotIn("```", out)
                self.assertNotIn("](", out)
                self.assertNotIn("://", out)
                for line in out.split("\n"):
                    stripped = line.lstrip(" \t")
                    self.assertFalse(stripped.startswith((">", "* ", "- ")), line)

    def test_links_and_domains_are_broken(self):
        out = outgoing_text("see https://example.com/x and example.org, v3.14 and end.")
        self.assertIn("https:" + J + "//example." + J + "com/x", out)
        self.assertIn("example." + J + "org,", out)
        self.assertIn("v3." + J + "14", out)
        self.assertTrue(out.endswith("end."))
        # Domain labels ending in a combining mark, and IDNA's other full stops.
        for text in ("\u0939\u093f\u0928\u094d\u0926\u0940.com", "evil\u0301.com"):
            with self.subTest(text=text):
                self.assertIn("." + J + "com", outgoing_text(text))
        for dot in "\u3002\uff0e\uff61":
            with self.subTest(dot=hex(ord(dot))):
                self.assertEqual(outgoing_text(f"evil{dot}com"), f"evil{dot}{J}com")

    def test_every_line_break_starts_a_line(self):
        for brk in (
            "\n",
            "\r",
            "\r\n",
            "\x0b",
            "\x0c",
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        ):
            for marker in ("> quote", ">quote", "- item", "-\titem", "-\u00a0item", "* item"):
                for indent in ("", "  ", "\t", "\u00a0", "\u3000"):
                    text = "x" + brk + indent + marker
                    with self.subTest(text=text):
                        out = outgoing_text(text)
                        self.assertEqual(self.visible(out), text)
                        self.assertIn(indent + J + marker[0], out)
        self.assertEqual(outgoing_text("> first"), J + "> first")
        self.assertEqual(outgoing_text("a - b and a > b"), "a - b and a > b")  # Mid-line.

    def test_adjacent_joiners_are_merged(self):
        self.assertEqual(
            outgoing_text("**x**"), J + "*" + J + "*" + J + "x" + J + "*" + J + "*" + J
        )
        self.assertEqual(outgoing_text("<*"), "<" + J + "*" + J)
        self.assertEqual(outgoing_text("\n* item"), "\n" + J + "*" + J + " item")
        self.assertNotIn(J + J, outgoing_text("```py\n__init__(**kw)\n```\n> a\n- b"))

    def test_plain_text_and_codes_stay_byte_identical(self):
        for text in ("[Branespace] Reply /approve ABCD2345 or /deny ABCD2345", "Done. 42 files"):
            with self.subTest(text=text):
                self.assertEqual(outgoing_text(text), text)

    def test_refused_never_truncated_over_chats_limit(self):
        self.assertEqual(len(outgoing_text("a" * 32_000).encode()), 32_000)
        with self.assertRaises(InvalidEvidence):
            outgoing_text("a" * 32_001)
        # 16 KiB of '*' would expand to 4 bytes each, far past the limit.
        with self.assertRaises(InvalidEvidence):
            outgoing_text("*" * 16_384)

    def test_a_full_markup_dense_approval_review_fits(self):
        # Core sends a review of up to 12,000 bytes plus its approval lines in one message.
        # Unmerged joiners took this one to about 29,400 bytes; merged, it is about 24,800.
        chunk = (
            "```py\ndef __init__(self, *args, **kwargs):\n"
            "    super().__init__(*args, **kwargs)\n```\n"
        )
        review = (chunk * (12_000 // len(chunk) + 1))[:12_000]
        text = "[Branespace] " + review + "\nReply /approve ABCD2345 or /deny ABCD2345."
        out = outgoing_text(text)
        self.assertEqual(self.visible(out), text)
        self.assertLess(len(out.encode()), 25_000)
        self.assertTrue(out.endswith("Reply /approve ABCD2345 or /deny ABCD2345."))
        with self.assertRaises(InvalidEvidence):
            outgoing_text("\ud800")


if __name__ == "__main__":
    unittest.main()
