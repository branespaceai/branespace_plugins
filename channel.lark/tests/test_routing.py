"""Pure evidence checks: identities, routes, admission, literal replies and labels."""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta

from lark_channel import routing
from lark_channel.routing import (
    InvalidEvidence,
    Route,
    admit_event,
    message_body,
    message_time,
    outgoing_content,
    owner_label,
)
from tests.doubles import APP_ID, APP_SECRET, BOT, MESSAGE, OTHER, SETTINGS, USER, event, route

ROUTE = Route("lark", APP_ID, BOT, USER)


def admit(value, *, live_at=None, now=None):
    now = now or datetime.now(UTC)
    return admit_event(value, route=ROUTE, live_at=live_at or now - timedelta(seconds=60), now=now)


def at(moment: datetime) -> str:
    return str(int(moment.timestamp() * 1000))


class IdentityTests(unittest.TestCase):
    def test_platforms_and_ids_have_one_shape(self):
        self.assertEqual(routing.platform("feishu"), "feishu")
        self.assertEqual(routing.app_id(APP_ID), APP_ID)
        self.assertEqual(routing.open_id(USER), USER)
        self.assertEqual(routing.message_id(MESSAGE), MESSAGE)
        self.assertEqual(routing.require_app_secret(APP_SECRET), APP_SECRET)
        for check, value in (
            (routing.platform, "Lark"),
            (routing.platform, "larksuite"),
            (routing.app_id, "cli_"),
            (routing.app_id, "app_a1b2c3d4"),
            (routing.app_id, APP_ID + "\n"),
            (routing.app_id, "cli_a1b2-c3d4"),
            (routing.app_id, "cli_a1b2.c3d4"),
            (routing.app_id, "cli_a1b2/c3d4"),
            (routing.app_id, "cli_a1b2 c3d4"),
            (routing.app_id, "cli_a1b2\u00e9c3d4"),
            (routing.open_id, "on_8ed6aa67826108097d9ee143816345"),
            (routing.open_id, "ou_" + "a" * 65),
            (routing.open_id, "ou_a\u00e9cd"),
            (routing.message_id, "om_x"),
            (routing.message_id, "oc_5ce6d572455d361153b7cb51da133945"),
            (routing.require_app_secret, "short"),
            (routing.require_app_secret, 'secret"with"quotes00'),
            (routing.require_app_secret, "secret with spaces 0"),
            (routing.require_app_secret, "s" * 129),
        ):
            for bad in (value, None, 7):
                with self.subTest(check=check.__name__, value=bad), self.assertRaises(ValueError):
                    check(bad)

    def test_message_times_are_whole_milliseconds_as_text(self):
        self.assertEqual(
            message_time("1609073151345"),
            datetime(2020, 12, 27, 12, 45, 51, 345000, tzinfo=UTC),
        )
        for value in ("0", "01609073151345", "1e12", "-1", "", "100000000000000", 1609073151345):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                message_time(value)


class RouteTests(unittest.TestCase):
    def test_a_canonical_route_names_the_app_bot_and_person(self):
        parsed = Route.from_route(route(), dict(SETTINGS))
        self.assertEqual(parsed, ROUTE)
        self.assertEqual((parsed.account, parsed.chat), (APP_ID, USER))

    def test_every_mismatch_is_refused(self):
        for value, settings in (
            (route(), {**SETTINGS, "extra": "x"}),
            (route(), {k: v for k, v in SETTINGS.items() if k != "bot_open_id"}),
            (route(), {**SETTINGS, "transport": "webhook"}),
            (route(), {**SETTINGS, "platform": "slack"}),
            (route(), {**SETTINGS, "app_id": "cli_"}),
            (route(), {**SETTINGS, "bot_open_id": "on_123456"}),
            (route(participant_id="ou_x"), SETTINGS),
            (route(account_id="cli_other0001"), SETTINGS),
            (route(chat_id=OTHER), SETTINGS),
            (route(direction="self"), SETTINGS),
            (route(chat_id=BOT, participant_id=BOT), SETTINGS),
        ):
            with self.subTest(value=value, settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(value, dict(settings))


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_text_from_the_paired_person_is_admitted_trimmed(self):
        now = datetime.now(UTC)
        admitted = admit(event("  Plan my afternoon \n", create_time=at(now)), now=now)
        self.assertEqual(admitted.text, "Plan my afternoon")
        self.assertEqual(admitted.message_id, MESSAGE)
        self.assertEqual(at(admitted.created_at), at(now))

    def refused(self, value, **kwargs):
        with self.assertRaises(InvalidEvidence):
            admit(value, **kwargs)

    def test_only_a_schema_two_message_event_for_this_app(self):
        for value in (
            None,
            [],
            {**event(), "schema": "1.0"},
            {k: v for k, v in event().items() if k != "schema"},
            {**event(), "header": None},
            {**event(), "event": None},
            event(header={"event_type": "im.message.message_read_v1"}),
            event(header={"app_id": "cli_other0001"}),
            {**event(), "event": {"sender": None, "message": event()["event"]["message"]}},
            {**event(), "event": {"sender": event()["event"]["sender"], "message": None}},
        ):
            with self.subTest(value=str(value)[:80]):
                self.refused(value)

    def test_only_the_paired_person_as_a_user(self):
        for sender in (
            {"sender_type": "app"},
            {"sender_id": {"open_id": OTHER}},
            {"sender_id": {"union_id": "on_8ed6aa67826108097d9ee143816345"}},
            {"sender_id": USER},
        ):
            with self.subTest(sender=sender):
                self.refused(event(sender=sender))

    def test_only_the_one_to_one_chat(self):
        self.refused(event(chat_type="group"))
        self.refused(event(chat_type=None))

    def test_only_original_plain_text(self):
        for changes in (
            {"message_type": "post"},
            {"message_type": "image"},
            {"message_type": "merge_forward"},
            {"mentions": [{"key": "@_user_1", "name": "Tom"}]},
            {"mentions": {}},
            {"root_id": MESSAGE},
            {"parent_id": MESSAGE},
            {"thread_id": "omt_d4be107c616"},
            {"thread_id": False},
        ):
            with self.subTest(changes=changes):
                self.refused(event(**changes))
        for changes in (
            {"mentions": []},
            {"mentions": None},
            {"root_id": "", "parent_id": "", "thread_id": ""},
            {"root_id": None, "parent_id": None, "thread_id": None},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(admit(event(**changes)).text, "Hello")

    def test_ids_and_times_must_be_well_formed(self):
        for changes in ({"message_id": "om_x"}, {"message_id": None}, {"create_time": 1}):
            with self.subTest(changes=changes):
                self.refused(event(**changes))

    def test_only_messages_since_listening_started_and_at_most_100_seconds_old(self):
        now = datetime.now(UTC)
        self.refused(event(create_time=at(now - timedelta(seconds=10))), live_at=now, now=now)
        self.refused(event(create_time=at(now - timedelta(seconds=101))), now=now,
                     live_at=now - timedelta(hours=1))  # fmt: skip
        self.refused(event(create_time=at(now + timedelta(seconds=31))), now=now)
        admitted = admit(event(create_time=at(now - timedelta(seconds=99))), now=now,
                         live_at=now - timedelta(hours=1))  # fmt: skip
        self.assertEqual(admitted.text, "Hello")
        self.assertEqual(admit(event(create_time=at(now + timedelta(seconds=29))), now=now).text,
                         "Hello")  # fmt: skip
        naive = datetime.now()
        with self.assertRaises(InvalidEvidence):
            admit_event(event(), route=ROUTE, live_at=naive - timedelta(minutes=1), now=naive)

    def test_strict_json_refuses_duplicate_keys_and_non_finite_numbers(self):
        self.assertEqual(routing.strict_json('{"a":[1.5,"x"]}'), {"a": [1.5, "x"]})
        for text in ('{"a":1,"a":1}', "NaN", "[Infinity]", '{"a":-Infinity}', "[1", None, b"{}"):
            with self.subTest(text=text), self.assertRaises(routing.InvalidEvidence):
                routing.strict_json(text)

    def test_content_must_be_strict_json_holding_only_text(self):
        for content in (
            "not json",
            '{"text":"a","text":"b"}',
            '{"text":NaN}',
            '{"text":"a","extra":1}',
            '{"text":1}',
            "{}",
            '["a"]',
            None,
            '{"text":"\\u0000x"}',
            '{"text":"   "}',
            '{"text":"\\ud800"}',
            json.dumps({"text": "a" * (routing.MAX_TEXT_BYTES + 1)}),
            json.dumps({"text": "[Branespace] earlier reply"}),
        ):
            with self.subTest(content=str(content)[:40]):
                self.refused(event(content=content))
        self.assertEqual(
            admit(event(content=json.dumps({"text": "\u00e9" * 8192}))).text, "\u00e9" * 8192
        )


class OutgoingTests(unittest.TestCase):
    def test_a_reply_is_one_plain_text_code_block(self):
        text = 'Line `one`\n\t**two** <at user_id="all"></at> [x](https://example.com) :smile:'
        self.assertEqual(
            json.loads(outgoing_content(text)),
            {"en_us": {"content": [[{"tag": "code_block", "text": text}]]}},
        )
        self.assertNotIn("language", outgoing_content(text))

    def test_controls_other_than_tab_and_line_feed_are_refused(self):
        for character in ("\x00", "\x01", "\x02", "\x03", "\r", "\x1b", "\x7f", "\x85", "\x9f"):
            with self.subTest(character=hex(ord(character))):
                with self.assertRaises(InvalidEvidence):
                    outgoing_content(f"a{character}b")
        for text in ("", None, 7, "a\ud800"):
            with self.subTest(text=text), self.assertRaises(InvalidEvidence):
                outgoing_content(text)
        self.assertIn("\\t", outgoing_content("a\tb\nc\u00a0d"))

    def test_the_request_body_names_the_person_and_is_bounded_not_truncated(self):
        body = json.loads(message_body(USER, "hi"))
        self.assertEqual(set(body), {"receive_id", "msg_type", "content"})
        self.assertEqual((body["receive_id"], body["msg_type"]), (USER, "post"))
        overhead = len(message_body(USER, "a")) - 1
        fits = "a" * (routing.MAX_BODY_BYTES - overhead)
        self.assertEqual(len(message_body(USER, fits)), routing.MAX_BODY_BYTES)
        with self.assertRaises(InvalidEvidence):
            message_body(USER, fits + "a")
        with self.assertRaises(InvalidEvidence):
            message_body(USER, "\u4e2d" * 10_000)  # 30,000 bytes of text, plus the envelope.
        with self.assertRaises(InvalidEvidence):
            message_body("oc_5ce6d572455d361153b7xx51da133945", "hi")


class LabelTests(unittest.TestCase):
    def test_the_creator_is_labelled_by_app_name_open_id_and_platform(self):
        self.assertEqual(
            owner_label("Branespace", USER, "lark"), f"Creator of Branespace ({USER}) - Lark"
        )
        self.assertEqual(
            owner_label(" Evil (admin)\n\u202eapp ", USER, "feishu"),
            f"Creator of Evil admin app ({USER}) - Feishu",
        )
        self.assertEqual(owner_label(None, USER, "lark"), f"Creator of this app ({USER}) - Lark")
        self.assertEqual(len(owner_label("x" * 500, USER, "lark")), 64 + len(USER) + 21)
        for user, name in ((None, "lark"), ("on_123456", "lark"), (USER, "slack")):
            with self.subTest(user=user, name=name), self.assertRaises(InvalidEvidence):
                owner_label("app", user, name)


if __name__ == "__main__":
    unittest.main()
