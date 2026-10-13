"""Pure admission evidence: only the paired user's fresh original personal-chat text."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta

from teams_channel.routing import (
    InvalidEvidence,
    Route,
    admit_activity,
    pairable,
    service_url,
)
from tests.doubles import CHAT, CLIENT, SERVICE_URL, SETTINGS, TENANT, USER, activity, route

ROUTE = Route(TENANT, CLIENT, CHAT, USER, SERVICE_URL)
OTHER = "00000000-0000-4000-8000-000000000000"


def admit(value, *, live_at=None, now=None):
    now = now or datetime.now(UTC)
    return admit_activity(
        value, route=ROUTE, live_at=live_at or now - timedelta(seconds=5), now=now
    )


class RouteTests(unittest.TestCase):
    def test_route_facts_are_exact(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        self.assertEqual(ROUTE.account, f"{TENANT}:{CLIENT}")
        for value, settings in (
            (route(), {**SETTINGS, "transport": "webhook"}),
            (route(), {**SETTINGS, "extra": "x"}),
            (route(), {**SETTINGS, "service_url": "https://evil.example/"}),
            (route(), {**SETTINGS, "client_id": CLIENT.upper()}),
            (route(account_id=f"{OTHER}:{CLIENT}"), SETTINGS),
            (route(chat_id="19:group@thread.v2"), SETTINGS),
            (route(participant_id="29:not-an-aad-id"), SETTINGS),
            (route(direction="self"), SETTINGS),
        ):
            with self.subTest(value=value, settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(value, settings)

    def test_only_commercial_bot_connector_hosts(self):
        for good in (
            SERVICE_URL,
            "https://smba.trafficmanager.net/amer/",
            "https://smba.trafficmanager.net/emea/" + TENANT + "/",
        ):
            with self.subTest(good=good):
                self.assertEqual(service_url(good), good)
        for bad in (
            "http://smba.trafficmanager.net/emea/",
            "https://smba.trafficmanager.net.evil/",
            "https://evil.example/",
            "https://smba.trafficmanager.net:444/emea/",
            "https://user@smba.trafficmanager.net/emea/",
            "https://smba.trafficmanager.net/emea/?x=1",
            "https://smba.trafficmanager.net/emea",
            "https://smba.trafficmanager.net/emea/../x/",
            None,
        ):
            with self.subTest(bad=bad), self.assertRaises(InvalidEvidence):
                service_url(bad)


class PairingTests(unittest.TestCase):
    def test_a_personal_message_to_this_bot_names_its_chat(self):
        self.assertEqual(
            pairable(activity(), tenant=TENANT, client=CLIENT),
            {
                "chat": CHAT,
                "user": USER,
                "service_url": SERVICE_URL,
                "label": "Ivan Fixture · Teams",
            },
        )
        unnamed = activity(
            **{
                "from": {
                    "id": "29:1FixtureTeamsUserIdentifier",
                    "aadObjectId": USER,
                    "name": "\u202e·\n",
                }
            }
        )
        self.assertEqual(
            pairable(unnamed, tenant=TENANT, client=CLIENT)["label"], "Teams user · Teams"
        )

    def test_groups_other_tenants_bots_and_services_never_pair(self):
        cases = {
            "group": activity(
                conversation={
                    "conversationType": "groupChat",
                    "tenantId": TENANT,
                    "id": "19:x@thread.v2",
                }
            ),
            "channel": activity(
                conversation={"conversationType": "channel", "tenantId": TENANT, "id": CHAT}
            ),
            "other tenant": activity(channelData={"tenant": {"id": OTHER}}),
            "other bot": activity(recipient={"id": "28:" + OTHER}),
            "webchat": activity(channelId="webchat"),
            "no aad id": activity(**{"from": {"id": "29:1FixtureTeamsUserIdentifier"}}),
            "evil service": activity(serviceUrl="https://evil.example/"),
            "typing": activity(type="typing"),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                pairable(value, tenant=TENANT, client=CLIENT)


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_original_text_is_admitted(self):
        admitted = admit(activity("  /approve ABCD2345  "))
        self.assertEqual(
            (admitted.message_id, admitted.text), ("1790000000001", "/approve ABCD2345")
        )
        plain = activity(attachments=None, entities=None)
        self.assertEqual(admit(plain).text, "Plan my afternoon")

    def test_everything_but_the_paired_users_original_text_is_rejected(self):
        cases = {
            "other user": activity(
                **{"from": {"id": "29:1FixtureTeamsUserIdentifier", "aadObjectId": OTHER}}
            ),
            "other chat": activity(
                conversation={
                    "conversationType": "personal",
                    "tenantId": TENANT,
                    "id": "a:1OtherPersonalConversationIdentifier",
                }
            ),
            "other service url": activity(serviceUrl="https://smba.trafficmanager.net/amer/"),
            "reply": activity(replyToId="1789999999999"),
            "card submit": activity(value={"action": "approve"}),
            "file": activity(
                attachments=[{"contentType": "application/vnd.microsoft.teams.file.download.info"}]
            ),
            "card": activity(
                attachments=[{"contentType": "application/vnd.microsoft.card.adaptive"}]
            ),
            "mention": activity(entities=[{"type": "mention"}]),
            "event data": activity(channelData={"tenant": {"id": TENANT}, "eventType": "x"}),
            "markdown": activity(textFormat="markdown"),
            "edit": activity(type="messageUpdate"),
            "reaction": activity(type="messageReaction"),
            "own reply": activity("[Branespace] done"),
            "empty": activity("   "),
            "nul": activity("a\0b"),
            "oversized": activity("é" * 8_193),
            "lone surrogate": activity("\ud800"),
            "bad id": activity(activity_id="has spaces"),
            "naive time": activity(timestamp="2026-09-28T12:00:00"),
            "bad time": activity(timestamp="yesterday"),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                admit(value)

    def test_only_messages_after_listening_went_live_and_inside_the_window(self):
        now = datetime.now(UTC)
        live = now - timedelta(seconds=5)
        with self.assertRaises(InvalidEvidence):
            admit(activity(at=live - timedelta(milliseconds=1)), live_at=live, now=now)
        self.assertTrue(admit(activity(at=live + timedelta(milliseconds=1)), live_at=live, now=now))
        early = now - timedelta(seconds=300)
        for offset in (-99, 29):
            with self.subTest(offset=offset):
                self.assertTrue(
                    admit(activity(at=now + timedelta(seconds=offset)), live_at=early, now=now)
                )
        for offset in (-101, 31):
            with self.subTest(offset=offset), self.assertRaises(InvalidEvidence):
                admit(activity(at=now + timedelta(seconds=offset)), live_at=early, now=now)
        seven = activity(timestamp="2026-09-28T12:00:00.1234567Z")
        with self.assertRaises(InvalidEvidence):  # Parsed (seven digits) but long past.
            admit(seven)


if __name__ == "__main__":
    unittest.main()
