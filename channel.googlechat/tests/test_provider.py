"""Registered handlers over Core's public contracts with a fake Google API."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_CONTRACT_DIGESTS,
    CHANNEL_SETUP_RISKS,
)
from branespace.plugin_api.contracts.channels.text_v1 import (
    CHANNEL_CONTRACT_DIGESTS,
    CHANNEL_INSPECT_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from googlechat_channel import google_api, provider, service_account
from googlechat_channel.google_api import GoogleIdle, GoogleUnavailable
from googlechat_channel.native_setup import SETTINGS_JSON
from tests.doubles import (
    EMAIL,
    PROJECT,
    SETTINGS,
    SPACE,
    USER,
    Context,
    Google,
    canonical,
    dm,
    human,
    key_document,
    route,
)

ROOT = Path(__file__).parents[1]
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
OTHER_SPACE, OTHER_USER = "spaces/BBBBfixture2", "users/998877665544332211009"


def request(payload):
    return SimpleNamespace(payload=payload)


def failed(result):
    return type(result) is CapabilityProviderFailure


class Clock:
    """The provider's own view of time: a settable monotonic clock and a recorded sleep."""

    def __init__(self, log=None):
        self.now = 1000.0
        self.slept = []
        self.log = log

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(round(seconds, 6))
        if self.log is not None:
            self.log.append("sleep")
        self.now += seconds

    def time(self):
        return 1_790_000_000.0


class ProviderTestCase(unittest.TestCase):
    def setUp(self):
        for cache in (service_account._tokens, provider._labels, provider._last_send):
            cache.clear()
            self.addCleanup(cache.clear)

    def google(self, **responses):
        google = Google(**responses)
        patcher = patch.object(google_api, "https_transport", google)
        patcher.start()
        self.addCleanup(patcher.stop)
        return google


class ManifestTests(ProviderTestCase):
    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(google_api, "https_transport", side_effect=AssertionError("network")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        self.assertEqual(context.declare_provider_contract.call_count, 5)
        text = (ROOT / "plugin.json").read_text()
        manifest = json.loads(text)
        self.assertEqual(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", text)
        self.assertEqual(
            (manifest["id"], manifest["name"], manifest["version"]),
            (provider.PLUGIN_ID, "Google Chat", "0.1.0"),
        )
        self.assertEqual(
            manifest["entrypoints"], {"python": "googlechat_channel.provider:register"}
        )
        self.assertEqual(
            {
                item["name"]: item["contract_references"][0]["contract_digest"]
                for item in manifest["capabilities"]["provides"]
            },
            {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS},
        )
        for call in context.provide_capability.call_args_list:
            self.assertEqual(
                call.kwargs["risk_class"],
                CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"),
            )
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], provider.CONNECTION_TYPE)
        self.assertEqual(connection["aliases"], ["googlechat"])
        self.assertEqual(connection["settings_schema"]["properties"], {})
        self.assertEqual(connection["settings_schema"]["required"], [])
        self.assertEqual(connection["advertised_roles"], ["channel.send_message"])
        self.assertEqual(
            connection["secret_requirements"],
            {
                "service_account_key": {
                    "kind": "service_account_key",
                    "required": True,
                    "display_name": "Google Cloud service-account key (JSON)",
                }
            },
        )
        self.assertEqual(manifest["runtime_artifacts"], sorted(manifest["runtime_artifacts"]))
        declared = set(manifest["runtime_artifacts"])
        shipped = {
            f"googlechat_channel/{path.name}"
            for path in (ROOT / "googlechat_channel").iterdir()
            if path.suffix == ".py"
        }
        self.assertEqual(declared, shipped)
        pyproject = (ROOT / "pyproject.toml").read_text()
        self.assertIn('version = "0.1.0"', pyproject)
        catalog = json.loads((ROOT / "catalog.json").read_text())
        self.assertEqual(catalog["plugin_id"], provider.PLUGIN_ID)


class InspectTests(ProviderTestCase):
    def inspect(self, context=None, payload=INSPECT):
        return provider.inspect_destinations(request(payload), context or Context())

    def test_lists_direct_messages_by_name_and_full_user_id_without_touching_delivery(self):
        google = self.google()
        result = self.inspect()
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        [destination] = result["destinations"]
        self.assertEqual(
            destination,
            {
                "account_id": EMAIL,
                "chat_id": SPACE,
                "participant_id": USER,
                "direction": "incoming",
                "settings_json": canonical(SETTINGS),
                "label": f"Ivan Fixture · {USER} · Google Chat",
            },
        )
        self.assertEqual(
            json.loads(destination["settings_json"]),
            {
                "project": PROJECT,
                "subscription": "branespace-google-chat",
                "transport": "pubsub_pull",
            },
        )
        kinds = google.kinds()
        self.assertEqual(
            kinds, ["token", "token", "subscription", "consume", "publish", "spaces", "members"]
        )
        self.assertNotIn("pull", kinds)
        self.assertNotIn("acknowledge", kinds)
        scopes = {
            call[0]: call[3].get("Authorization", "").split("-")[1]
            for call in google.calls
            if call[0] != "token"
        }
        self.assertEqual(scopes["subscription"], "pubsub")
        self.assertEqual(scopes["spaces"], "chat.bot")
        self.assertEqual(scopes["members"], "chat.bot")

    def test_three_inspections_list_identical_destinations(self):
        google = self.google()
        first = self.inspect()
        google.responses["members"] = {"memberships": [human(name="Renamed Meanwhile")]}
        second, third = self.inspect(), self.inspect()
        self.assertEqual(first, second)
        self.assertEqual(second, third)
        later = SimpleNamespace(monotonic=lambda: 10**9, sleep=None)
        with patch.object(provider, "time", later):  # The provider's clock only.
            renamed = self.inspect()
        self.assertIn("Renamed Meanwhile", renamed["destinations"][0]["label"])

    def test_only_single_person_direct_messages_are_pairable(self):
        self.google(
            spaces={
                "spaces": [
                    dm(),
                    dm("spaces/NAMED", spaceType="SPACE", type="ROOM"),
                    dm("spaces/GROUP", spaceType="GROUP_CHAT", type=None),
                    dm("spaces/NOTSINGLE", singleUserBotDm=False),
                    dm("spaces/NOFLAG", singleUserBotDm=None),
                    dm("spaces/bad name"),
                    "junk",
                ]
            }
        )
        result = self.inspect()
        self.assertEqual([d["chat_id"] for d in result["destinations"]], [SPACE])

    def test_members_must_be_one_joined_identified_person(self):
        for members in (
            {"memberships": []},
            {"memberships": [human(), human(OTHER_USER)]},
            {"memberships": [human(member={"name": USER, "type": "BOT"})]},
            {"memberships": [human(state="INVITED")]},
            {"memberships": [human(user="users/abc")]},
            {"memberships": [human(member={"name": USER, "type": "HUMAN", "isAnonymous": True})]},
            {"memberships": [human()], "nextPageToken": "more"},
        ):
            with self.subTest(members=members):
                provider._labels.clear()
                self.google(members=members)
                self.assertEqual(self.inspect()["destinations"], [])

    def test_one_direct_message_without_a_name_is_listed_by_id(self):
        self.google(members={"memberships": [human(name=None)]})
        [destination] = self.inspect()["destinations"]
        self.assertEqual(destination["label"], f"{USER} · Google Chat")

    def test_direct_messages_with_more_than_one_person_list_nothing(self):
        spaces = {"spaces": [dm(), dm(OTHER_SPACE)]}
        # Distinct, missing, identical and cross-script look-alike names are all refused:
        # no standard-library comparison can tell a look-alike letter from the owner's.
        for other_name in ("Zed", None, "Ivan Fixture", "Iv\u0430n Fixture", "\U0001f642"):
            with self.subTest(other=other_name):
                provider._labels.clear()
                google = self.google(
                    spaces=spaces,
                    members=[
                        {"memberships": [human()]},
                        {"memberships": [human(OTHER_USER, other_name)]},
                    ],
                )
                self.assertTrue(failed(self.inspect()))
                self.assertNotIn("members", google.kinds())  # Refused before any name is read.
        google = self.google(
            spaces=spaces, members=[{"memberships": [human()]}, {"memberships": [human()]}]
        )
        self.assertTrue(failed(self.inspect()))  # The same person twice as well.

    def test_a_lone_name_cannot_imitate_the_label_separators_or_an_id(self):
        forged = f"Ivan Fixture \u2027 users\u2215{USER[6:]} \u2027 Google Chat"
        self.google(members={"memberships": [human(OTHER_USER, forged)]})
        [destination] = self.inspect()["destinations"]
        self.assertEqual(
            destination["label"],
            f"Ivan Fixture users {USER[6:]} Google Chat · {OTHER_USER} · Google Chat",
        )
        self.assertEqual(destination["participant_id"], OTHER_USER)

    def test_bounds_on_listing(self):
        self.google(spaces={"spaces": [dm()], "nextPageToken": "more"})
        self.assertTrue(failed(self.inspect()))
        self.google(
            spaces={"spaces": [dm(f"spaces/S{i:03d}", spaceType="SPACE") for i in range(101)]}
        )
        self.assertTrue(failed(self.inspect()))
        rooms = [dm(f"spaces/S{i:03d}", spaceType="SPACE", type="ROOM") for i in range(99)]
        google = self.google(spaces={"spaces": [*rooms, dm()]})
        [destination] = self.inspect()["destinations"]
        self.assertEqual(destination["chat_id"], SPACE)
        self.assertEqual(google.kinds().count("members"), 1)

    def test_the_subscription_and_permissions_are_checked_first(self):
        for responses in (
            {"subscription": {"name": "projects/x/subscriptions/y"}},
            {"subscription": {"pushConfig": {"pushEndpoint": "https://evil.example"}}},
            {"consume": {"permissions": []}},
            {"publish": {"permissions": ["pubsub.topics.publish"]}},
            {"token": (400, b"")},
            {"spaces": (403, b"")},
        ):
            with self.subTest(responses=responses):
                service_account._tokens.clear()
                google = self.google(**responses)
                self.assertTrue(failed(self.inspect()))
                self.assertNotIn("pull", google.kinds())

    def test_inputs_and_credentials(self):
        google = self.google()
        self_direction = {**INSPECT, "direction": "self"}
        self.assertEqual(
            self.inspect(payload=self_direction), {"schema_version": 1, "destinations": []}
        )
        for payload in (
            {**INSPECT, "settings_json": '{"transport":"push"}'},
            {"schema_version": 1},
        ):
            with self.subTest(payload=payload):
                self.assertTrue(failed(self.inspect(payload=payload)))
        for secrets in ({}, {"service_account_key": key_document(type="authorized_user")}):
            with self.subTest(secrets=list(secrets)):
                self.assertTrue(failed(self.inspect(Context(secrets=secrets))))
        self.assertTrue(failed(self.inspect(Context(connection_type="other.type"))))
        self.assertEqual(google.calls, [])


class SendTests(ProviderTestCase):
    def send(self, text="[Branespace] Done", *, context=None, **changes):
        return provider.send_text(
            request({"schema_version": 1, "route": route(**changes), "text": text}),
            context or Context(),
        )

    def clock(self, log=None):
        clock = Clock(log)
        patcher = patch.object(provider, "time", clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        return clock

    def test_one_post_of_neutralized_text_to_the_route_space(self):
        google = self.google()
        self.clock()
        result = self.send("[Branespace] *done* see https://example.com <users/all>")
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        [(kind, method, url, headers, body, timeout, _)] = [
            call for call in google.calls if call[0] == "create"
        ]
        self.assertEqual(url, f"https://chat.googleapis.com/v1/{SPACE}/messages")
        self.assertNotIn("?", url)  # No messageId or requestId: there is never a retry.
        self.assertTrue(headers["Authorization"].startswith("Bearer fixture-chat.bot-"))
        sent = json.loads(body)
        self.assertEqual(set(sent), {"text", "markupSyntax"})
        self.assertEqual(sent["markupSyntax"], "MARKUP_SYNTAX_CHAT")
        self.assertEqual(
            sent["text"].replace("\u2060", ""),
            "[Branespace] *done* see https://example.com <users/all>",
        )
        self.assertNotIn("<users", sent["text"])
        self.assertEqual(timeout, 20.0)

    def test_pacing_precedes_the_authority_recheck_and_nothing_sits_between_it_and_the_post(self):
        google = self.google()
        clock = self.clock(google.events)
        context = Context(log=google.events)
        self.assertEqual(self.send(context=context)["state"], "accepted")
        clock.now += 0.3
        self.assertEqual(self.send(context=context)["state"], "accepted")
        self.assertEqual(clock.slept, [0.8])
        second = google.events[google.events.index("sleep") :]
        self.assertEqual(second, ["sleep", "reveal", "create"])  # The token was cached.
        first = google.events[: google.events.index("sleep")]
        self.assertEqual(first, ["reveal", "token", "reveal", "create"])  # Rechecked after it.
        clock.now += 5
        self.send(context=context)
        self.send(context=context, chat_id=SPACE.replace("fixture1", "fixture9"))
        self.assertEqual(clock.slept, [0.8])  # Long after, or another space: no pause.

    def test_stop_during_the_pause_fences_the_post(self):
        google = self.google()
        clock = self.clock()
        self.assertEqual(self.send()["state"], "accepted")
        revoked = Context(secrets={})  # Stop or Disable: the secret no longer resolves.
        self.assertTrue(failed(self.send(context=revoked)))
        self.assertEqual(len(clock.slept), 1)
        self.assertEqual(google.kinds().count("create"), 1)

    def test_stop_during_a_token_grant_fences_the_post(self):
        google = self.google()
        self.clock()
        context = Context()
        real = google_api.https_transport

        def transport(method, url, headers, body, timeout, limit):
            if url == google_api.TOKEN_URL:
                context._secrets = {}  # Stop or Disable lands while the grant is in flight.
            return real(method, url, headers, body, timeout, limit)

        with patch.object(google_api, "https_transport", transport):
            self.assertTrue(failed(self.send(context=context)))
        self.assertEqual(google.kinds(), ["token"])
        self.assertEqual(context.log, ["reveal", "reveal"])
        self.assertEqual(service_account._tokens, {})  # A refused token is not kept.

    def test_nothing_is_sent_for_invalid_input_or_a_changed_account(self):
        google = self.google()
        self.clock()
        cases = (
            {"text": "no prefix"},
            {"text": "[Branespace] " + "*" * 10_000},
            {"account_id": EMAIL.replace("branespace", "another")},
            {"chat_id": "spaces/other one"},
            {"settings_json": canonical({**SETTINGS, "project": "other-project-1"})},
        )
        for changes in cases:
            with self.subTest(changes=changes):
                text = changes.pop("text", "[Branespace] Done")
                self.assertTrue(failed(self.send(text, **changes)))
        other_key = key_document(
            project_id="other-project-1",
            client_email="branespace-google-chat@other-project-1.iam.gserviceaccount.com",
        )
        self.assertTrue(
            failed(self.send(context=Context(secrets={"service_account_key": other_key})))
        )
        self.assertNotIn("create", google.kinds())

    def test_outcome_mapping(self):
        accepted = {"schema_version": 1, "state": "accepted"}
        unknown = {"schema_version": 1, "state": "outcome_unknown"}
        cases = [
            ({"name": SPACE + "/messages/abc.def"}, accepted),
            ((400, b""), "failure"),
            ((403, b""), "failure"),
            ((404, b""), "failure"),
            ((429, b""), "failure"),
            ((408, b""), unknown),
            ((499, b""), unknown),
            ((500, b""), unknown),
            ((503, b""), unknown),
            ((101, b""), unknown),
            ((302, b""), unknown),
            ((200, b"not json"), unknown),
            ({"name": "spaces/OTHER/messages/abc"}, unknown),
            ({"name": SPACE + "/messages/"}, unknown),
            ({"name": 7}, unknown),
            ({}, unknown),
            (GoogleIdle("google_idle"), unknown),
            (GoogleUnavailable("google_unreachable"), unknown),
            (OSError("reset"), unknown),
        ]
        for response, expected in cases:
            with self.subTest(response=response):
                provider._last_send.clear()
                google = self.google(create=response)
                self.clock()
                result = self.send()
                if expected == "failure":
                    self.assertTrue(failed(result))
                else:
                    self.assertEqual(result, expected)
                self.assertEqual(google.kinds().count("create"), 1)  # Never retried.

    def test_a_failed_token_grant_sends_nothing(self):
        google = self.google(token=(401, b""))
        self.clock()
        self.assertTrue(failed(self.send()))
        self.assertNotIn("create", google.kinds())


class SetupHandlerTests(unittest.TestCase):
    def test_setup_handlers_validate_both_ways(self):
        result = provider.setup_inspect(request({"schema_version": 1}), None)
        self.assertEqual(result["settings_json"], SETTINGS_JSON)
        self.assertTrue(failed(provider.setup_inspect(request({"schema_version": 2}), None)))
        payload = {"schema_version": 1, "action_id": "open_google_chat", "settings_json": "{}"}
        with patch.object(provider, "perform_setup_action", return_value={"bad": True}):
            self.assertTrue(failed(provider.setup_action(request(payload), None)))
        changed = provider.setup_action(request(payload), None)
        self.assertEqual(changed["reason_code"], "setup_changed")

    def test_setup_needs_no_credentials(self):
        context = Context()
        provider.setup_inspect(request({"schema_version": 1}), context)
        self.assertEqual(context.requested, [])


if __name__ == "__main__":
    unittest.main()
