"""Pure Slack evidence rules with synthetic identities."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta

from slack_channel.routing import (
    InvalidEvidence,
    Route,
    admit_command,
    admit_event,
    outgoing_text,
    slack_time,
    user_label,
)
from tests.doubles import APP, BOT, BOT_USER, CHAT, SETTINGS, TEAM, USER, dm_event, route, slash

ROUTE = Route(TEAM, BOT_USER, BOT, APP, CHAT, USER)


def ts(moment: datetime) -> str:
    return f"{int(moment.timestamp())}.{moment.microsecond:06d}"


class RouteTests(unittest.TestCase):
    def test_route_is_one_workspace_bot_dm_with_one_human(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        self.assertEqual(ROUTE.account, f"{TEAM}:{BOT_USER}")
        for changes in (
            {"direction": "self"}, {"chat_id": "C0CHANNEL"}, {"chat_id": "G0PRIVATE"},
            {"participant_id": BOT_USER}, {"participant_id": "B0BOT"},
            {"account_id": f"{TEAM}:U0OTHERBOT"}, {"account_id": TEAM},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(route(**changes), SETTINGS)
        for settings in ({**SETTINGS, "transport": "events_api"}, {**SETTINGS, "extra": "x"},
                         {**SETTINGS, "app_id": "B0WRONG"}):
            with self.subTest(settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(route(), settings)

    def test_timestamps_keep_microseconds(self):
        moment = slack_time("1790000000.123456")
        self.assertEqual((moment.microsecond, moment.utcoffset()), (123456, timedelta(0)))
        for value in ("1790000000", "1790000000.12", "abc", 1790000000.5, None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                slack_time(value)


class EventTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.live_at = self.now - timedelta(seconds=5)

    def admit(self, payload):
        return admit_event(payload, route=ROUTE, live_at=self.live_at, now=self.now)

    def test_fresh_top_level_dm_text_is_admitted_with_entities_decoded(self):
        admitted = self.admit(dm_event(ts(self.now), text="  a &lt; b &amp;&amp; c &gt; d  "))
        self.assertEqual(admitted.text, "a < b && c > d")
        self.assertEqual(admitted.message_id, ts(self.now))

    def test_message_older_than_100_seconds_is_refused_before_core_rechecks_it(self):
        # Core refuses evidence older than 120 seconds when it checks again slightly later.
        live_at = self.now - timedelta(minutes=10)
        admit_event(
            dm_event(ts(self.now - timedelta(seconds=90))), route=ROUTE, live_at=live_at,
            now=self.now,
        )
        with self.assertRaises(InvalidEvidence):
            admit_event(
                dm_event(ts(self.now - timedelta(seconds=110))), route=ROUTE, live_at=live_at,
                now=self.now,
            )

    def test_every_other_event_shape_is_rejected(self):
        old, early = self.now - timedelta(minutes=5), self.live_at - timedelta(seconds=1)
        for payload in (
            dm_event(ts(self.now), channel="D0OTHER"), dm_event(ts(self.now), user="U0OTHER"),
            dm_event(ts(self.now), channel_type="channel"), dm_event(ts(self.now), type="app_mention"),
            dm_event(ts(self.now), team="T0EXTERNAL"), dm_event(ts(old)), dm_event(ts(early)),
            dm_event(ts(self.now), subtype="message_changed"), dm_event(ts(self.now), bot_id=BOT),
            dm_event(ts(self.now), thread_ts="1790000000.000001"),
            dm_event(ts(self.now), files=[{}]), dm_event(ts(self.now), attachments=[]),
            dm_event(ts(self.now), edited={"ts": "1"}), dm_event(ts(self.now), text=""),
            dm_event(ts(self.now), text="[Branespace] echo"), dm_event(ts(self.now), text="x\0"),
            dm_event(ts(self.now), text="x" * 16_385),
            {**dm_event(ts(self.now)), "team_id": "T0OTHER"},
            {**dm_event(ts(self.now)), "api_app_id": "A0OTHER"},
            {**dm_event(ts(self.now)), "type": "url_verification"},
        ):
            with self.subTest(payload=payload), self.assertRaises(InvalidEvidence):
                self.admit(payload)


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)

    def text(self, value, **changes):
        return admit_command(slash(value, **changes), route=ROUTE, now=self.now).text

    def test_exact_core_controls_are_rewritten_and_other_text_is_a_request(self):
        for typed, expected in (
            ("status", "/status"), ("Status", "/status"), ("/cancel", "/cancel"), ("new", "/new"),
            ("approve ABCD2345", "/approve ABCD2345"), ("/deny ABCD2345", "/deny ABCD2345"),
            ("new ideas for my blog", "new ideas for my blog"), ("approve", "approve"),
            ("Plan my afternoon", "Plan my afternoon"), ("/unknown thing", "/unknown thing"),
        ):
            with self.subTest(typed=typed):
                self.assertEqual(self.text(typed), expected)
        admitted = admit_command(slash("status"), route=ROUTE, now=self.now)
        self.assertEqual((admitted.message_id, admitted.created_at), ("slash:123.456.abcdefgh", self.now))

    def test_commands_from_elsewhere_are_rejected(self):
        for changes in (
            {"command": "/other"}, {"channel_id": "C0CHANNEL"}, {"user_id": "U0OTHER"},
            {"team_id": "T0OTHER"}, {"api_app_id": "A0OTHER"}, {"is_enterprise_install": "true"},
            {"trigger_id": "x"},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                admit_command(slash("status", **changes), route=ROUTE, now=self.now)
        with self.assertRaises(InvalidEvidence):
            admit_command(slash("   "), route=ROUTE, now=self.now)


class OutputTests(unittest.TestCase):
    def test_host_text_is_escaped_to_display_literally(self):
        self.assertEqual(outgoing_text("[Branespace] <!channel> <@U1> a&b"),
                         "[Branespace] &lt;!channel&gt; &lt;@U1&gt; a&amp;b")

    def test_text_slack_would_truncate_is_refused(self):
        with self.assertRaises(InvalidEvidence):
            outgoing_text("[Branespace] " + "&" * 8_000)

    def test_labels_come_only_from_real_profile_fields(self):
        self.assertEqual(user_label({"profile": {"display_name": "Ivan"}}),
                         "Ivan · Slack direct message")
        self.assertEqual(user_label({"profile": {"display_name": "", "real_name": "I F"}}),
                         "I F · Slack direct message")
        for value in ({}, {"profile": {"display_name": "\n\t"}}, None, {"name": 5}):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                user_label(value)


if __name__ == "__main__":
    unittest.main()
