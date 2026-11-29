"""Pure admission evidence: only the paired person's fresh original direct-message text."""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta

from mattermost_channel.routing import (
    MAX_POST_CHARACTERS,
    InvalidEvidence,
    Route,
    admit_event,
    direct_peer,
    mattermost_id,
    outgoing_message,
    person_label,
    post_time,
    require_token,
    server_url,
)
from tests.doubles import (
    BOT_USER,
    CHAT,
    OTHER,
    SERVER,
    SETTINGS,
    TOKEN,
    USER,
    direct,
    dm_name,
    person,
    post,
    posted,
    route,
)

ROUTE = Route(SERVER, BOT_USER, CHAT, USER)
EMOJI = chr(0x1F600)


def millis(moment: datetime) -> int:
    return int(moment.timestamp()) * 1000 + moment.microsecond // 1000


class ServerUrlTests(unittest.TestCase):
    def test_canonical_https_addresses(self):
        for given, expected in (
            (SERVER, SERVER),
            ("https://Chat.Example.Test/", SERVER),
            ("https://chat.example.test:443", SERVER),
            ("https://chat.example.test:8065/", "https://chat.example.test:8065"),
            ("https://example.test/company/mattermost/", "https://example.test/company/mattermost"),
            ("https://[2001:DB8::1]:8443/", "https://[2001:db8::1]:8443"),
            ("https://192.0.2.10", "https://192.0.2.10"),
            ("https://localhost:8065", "https://localhost:8065"),
        ):
            with self.subTest(given=given):
                self.assertEqual(server_url(given), expected)
                self.assertEqual(server_url(expected), expected)

    def test_everything_else_is_refused(self):
        for value in (
            "http://chat.example.test",
            "http://127.0.0.1:8065",
            "wss://chat.example.test",
            "chat.example.test",
            "https://",
            "https://user:pw@chat.example.test",
            "https://chat.example.test/?team=x",
            "https://chat.example.test/#x",
            "https://chat.example.test?",
            "https://chat.example.test/a%20b",
            "https://[fe80::1%25en0]/",
            "https://chat.example.test/../x",
            "https://chat.example.test/./x",
            "https://chat.example.test//x",
            "https://chat.example.test/a b",
            "https://chat.example.test\\x",
            "https://-bad.example.test",
            "https://bad_.example.test",
            "https://chat.example.test:0",
            "https://chat.example.test:99999",
            "https://chat.example.test/\n",
            " https://chat.example.test",
            "https://chat." + chr(0xE9) + "xample.test",
            "https://" + "a" * 64 + ".test",
            "https://chat.example.test/" + "a" * 2048,
            "",
            None,
            7,
        ):
            with self.subTest(value=ascii(value)[:60]), self.assertRaises(InvalidEvidence):
                server_url(value)


class IdentityTests(unittest.TestCase):
    def test_ids_and_tokens_are_26_lowercase_letters_or_digits(self):
        self.assertEqual(mattermost_id(USER), USER)
        self.assertEqual(require_token(TOKEN), TOKEN)
        for value in (
            USER.upper(),
            USER[:-1],
            USER + "a",
            USER[:-1] + chr(0x0663),
            USER[:-1] + "_",
            "",
            None,
            26,
        ):
            with self.subTest(value=ascii(value)):
                with self.assertRaises(InvalidEvidence):
                    mattermost_id(value)
                with self.assertRaises(ValueError):
                    require_token(value)

    def test_post_times_are_exact_milliseconds(self):
        moment = post_time(1_790_000_000_123)
        self.assertEqual((moment.microsecond, moment.utcoffset()), (123_000, timedelta(0)))
        for value in (0, -1, 2**53, True, 1.5, "1790000000123", None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                post_time(value)


class RouteTests(unittest.TestCase):
    def test_route_is_one_bot_direct_channel_with_one_person_on_one_server(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        for changes in (
            {"direction": "self"},
            {"chat_id": "town-square"},
            {"participant_id": BOT_USER},
            {"participant_id": "Ivan"},
            {"account_id": OTHER},
            {"account_id": SERVER + ":" + BOT_USER},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(route(**changes), SETTINGS)
        for settings in (
            {**SETTINGS, "transport": "webhook"},
            {**SETTINGS, "extra": "x"},
            {key: value for key, value in SETTINGS.items() if key != "server_url"},
            {**SETTINGS, "server_url": SERVER + "/"},
            {**SETTINGS, "server_url": "http://chat.example.test"},
            {**SETTINGS, "bot_user_id": "branespace"},
        ):
            with self.subTest(settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(route(), settings)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.live_at = self.now - timedelta(seconds=5)
        self.stamp = millis(self.now)

    def admit(self, event, *, live_at=None, now=None):
        return admit_event(
            event, route=ROUTE, live_at=live_at or self.live_at, now=now or self.now
        )

    def test_a_fresh_original_direct_message_is_admitted(self):
        admitted = self.admit(posted(1, "  Plan my afternoon  ", created=self.stamp))
        self.assertEqual(admitted.text, "Plan my afternoon")
        self.assertEqual(admitted.message_id, "postfixture000000000000002")
        self.assertEqual(admitted.created_at, post_time(self.stamp))

    def test_a_control_typed_after_a_space_reaches_core_as_typed(self):
        for typed, expected in ((" /status", "/status"), (" /approve ABCD2345", "/approve ABCD2345")):
            with self.subTest(typed=typed):
                self.assertEqual(self.admit(posted(1, typed, created=self.stamp)).text, expected)

    def test_ordinary_props_and_link_previews_are_still_text(self):
        admitted = self.admit(
            posted(
                1,
                "see https://example.test and ~town-square",
                created=self.stamp,
                props={"disable_group_highlight": True, "channel_mentions": {"town-square": {}}},
                metadata={"embeds": [{"type": "opengraph", "url": "https://example.test"}]},
            )
        )
        self.assertEqual(admitted.text, "see https://example.test and ~town-square")
        self.assertEqual(self.admit(posted(1, "x", created=self.stamp, props=None)).text, "x")

    def test_everything_but_the_paired_persons_original_text_is_rejected(self):
        stamp = self.stamp
        cases = {
            "other author": posted(1, created=stamp, user_id=OTHER),
            "other channel in post": posted(1, created=stamp, channel_id=OTHER),
            "other channel in broadcast": posted(1, created=stamp, broadcast={"channel_id": OTHER}),
            "public channel": posted(1, created=stamp, data={"channel_type": "O"}),
            "group message": posted(1, created=stamp, data={"channel_type": "G"}),
            "other direct channel": posted(
                1, created=stamp, data={"channel_name": dm_name(BOT_USER, OTHER)}
            ),
            "system message": posted(1, created=stamp, type="system_join_channel"),
            "me message": posted(1, created=stamp, type="me"),
            "missing type": {
                **posted(1),
                "data": {
                    **posted(1)["data"],
                    "post": json.dumps({k: v for k, v in post().items() if k != "type"}),
                },
            },
            "thread reply": posted(1, created=stamp, root_id="rootfixture000000000000001"),
            "edited": posted(1, created=stamp, edit_at=stamp),
            "edited as bool": posted(1, created=stamp, edit_at=False),
            "deleted": posted(1, created=stamp, delete_at=stamp),
            "file": posted(1, created=stamp, file_ids=["filefixture000000000000001"]),
            "file flag": posted(1, created=stamp, data={"otherFile": "true"}),
            "image flag": posted(1, created=stamp, data={"image": "true"}),
            "remote author": posted(1, created=stamp, remote_id="remotefixture0000000000001"),
            "webhook": posted(1, created=stamp, props={"from_webhook": "true"}),
            "override name": posted(1, created=stamp, props={"override_username": "Ivan"}),
            "bot": posted(1, created=stamp, props={"from_bot": "true"}),
            "plugin": posted(1, created=stamp, props={"from_plugin": "true"}),
            "oauth app": posted(1, created=stamp, props={"from_oauth_app": "true"}),
            "future marker": posted(1, created=stamp, props={"from_somewhere_new": "true"}),
            "attachment": posted(1, created=stamp, props={"attachments": [{"text": "x"}]}),
            "forward": posted(1, created=stamp, props={"previewed_post": "p" * 26}),
            "props not object": posted(1, created=stamp, props="x"),
            "metadata file": posted(1, created=stamp, metadata={"files": [{"id": "f"}]}),
            "permalink": posted(1, created=stamp, metadata={"embeds": [{"type": "permalink"}]}),
            "attachment embed": posted(
                1, created=stamp, metadata={"embeds": [{"type": "message_attachment"}]}
            ),
            "edited event": {**posted(1, created=stamp), "event": "post_edited"},
            "post object": {**posted(1), "data": {**posted(1)["data"], "post": post()}},
            "post duplicate key": {
                **posted(1),
                "data": {**posted(1)["data"], "post": '{"id":"a","id":"b"}'},
            },
            "post not json": {**posted(1), "data": {**posted(1)["data"], "post": "{"}},
            "no data": {"event": "posted", "broadcast": {"channel_id": CHAT}, "seq": 1},
            "not a dict": [posted(1, created=stamp)],
            "bad post id": posted(1, created=stamp, post_id="short"),
            "own reply": posted(1, "[Branespace] done", created=stamp),
            "empty": posted(1, "   ", created=stamp),
            "nul": posted(1, "a\0b", created=stamp),
            "oversized": posted(1, chr(0xE9) * 8_193, created=stamp),
            "lone surrogate": posted(1, "a" + chr(0xD800), created=stamp),
            "no text": posted(1, None, created=stamp),
        }
        for name, event in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                self.admit(event)

    def test_only_posts_from_the_live_moment_and_inside_the_window(self):
        now = datetime(2026, 11, 28, 12, 0, 0, 500_000, UTC)
        live = millis(now)
        self.assertEqual(self.admit(posted(1, created=live), live_at=now, now=now).text, "Hello")
        with self.assertRaises(InvalidEvidence):
            self.admit(posted(1, created=live - 1), live_at=now, now=now)
        early = now - timedelta(seconds=200)
        for offset in (-99_000, 30_000):
            with self.subTest(offset=offset):
                event = posted(1, created=live + offset)
                self.assertEqual(self.admit(event, live_at=early, now=now).text, "Hello")
        for offset in (-101_000, 31_000):
            with self.subTest(offset=offset), self.assertRaises(InvalidEvidence):
                self.admit(posted(1, created=live + offset), live_at=early, now=now)
        with self.assertRaises(InvalidEvidence):
            self.admit(posted(1, created=live), live_at=datetime(2026, 11, 28), now=now)


class OutgoingTests(unittest.TestCase):
    def test_host_text_is_one_literal_code_block(self):
        text = "[Branespace] *bold* @all <b>[link](https://evil.test)</b> :smile:"
        self.assertEqual(outgoing_message(text), "```\n" + text + "\n```")

    def test_the_fence_is_longer_than_any_backtick_run_in_the_text(self):
        for text, fence in (
            ("[Branespace] ``` x", "````"),
            ("[Branespace] a\n`````\nb", "``````"),
            ("[Branespace] `code`", "```"),
        ):
            with self.subTest(text=text):
                message = outgoing_message(text)
                self.assertEqual(message, fence + "\n" + text + "\n" + fence)
                inner = message.split("\n")[1:-1]
                self.assertFalse(any(line.strip().startswith(fence) for line in inner))

    def test_the_limit_counts_code_points_and_refuses_instead_of_truncating(self):
        room = MAX_POST_CHARACTERS - 8
        self.assertEqual(len(outgoing_message("x" * room)), MAX_POST_CHARACTERS)
        self.assertEqual(len(outgoing_message(EMOJI * room)), MAX_POST_CHARACTERS)
        for text in ("x" * (room + 1), EMOJI * (room + 1), "", "a\0b", "a" + chr(0xDFFF), None):
            with self.subTest(text=ascii(text)[:20]), self.assertRaises(InvalidEvidence):
                outgoing_message(text)


class DirectPeerTests(unittest.TestCase):
    def test_the_bots_direct_channel_names_the_other_person(self):
        self.assertEqual(direct_peer(direct(), BOT_USER), (CHAT, USER, 1_790_000_000_000))
        self.assertEqual(direct_peer(direct(last_post_at=None), BOT_USER)[2], 0)
        for channel in (
            direct(type="G"),
            direct(type="O"),
            direct(delete_at=5),
            direct(name=BOT_USER + "__" + BOT_USER),
            direct(name=USER + "__" + BOT_USER),
            direct(name=dm_name(OTHER, USER)),
            direct(name=BOT_USER),
            direct(name=None),
            direct(id="town-square"),
            None,
        ):
            with self.subTest(channel=channel), self.assertRaises(InvalidEvidence):
                direct_peer(channel, BOT_USER)


class LabelTests(unittest.TestCase):
    def test_labels_lead_with_the_unique_username(self):
        self.assertEqual(person_label(person(), USER), "@ivan.fixture (Ivan) - Mattermost")
        self.assertEqual(
            person_label(person(nickname=""), USER), "@ivan.fixture (Ivan Fixture) - Mattermost"
        )
        self.assertEqual(
            person_label(person(nickname="", first_name="", last_name=""), USER),
            "@ivan.fixture - Mattermost",
        )
        mimic = person(nickname="@ivan (admin) " + chr(0x202E) + "x\n")
        self.assertEqual(person_label(mimic, USER), "@ivan.fixture (ivan admin x) - Mattermost")
        long = person_label(person(nickname="A" * 300), USER)
        self.assertEqual(len(long), len("@ivan.fixture () - Mattermost") + 64)

    def test_only_active_local_people_are_listed(self):
        for user in (
            person(is_bot=True),
            person(delete_at=1_790_000_000_000),
            person(delete_at=False),
            person(remote_id="remotefixture0000000000001"),
            person(username="Ivan"),
            person(username="ivan:remote"),
            person(username=None),
            person(id=OTHER),
            None,
        ):
            with self.subTest(user=user), self.assertRaises(InvalidEvidence):
                person_label(user, USER)
        self.assertEqual(person_label(person(is_bot=False), USER), "@ivan.fixture (Ivan) - Mattermost")


if __name__ == "__main__":
    unittest.main()
