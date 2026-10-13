"""Registered handlers over Core's public contracts with the real isolated listener."""

from __future__ import annotations

import json
import threading
import time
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
    CHANNEL_SEND_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from teams_channel import bot_api, ingress, provider
from teams_channel.bot_api import TeamsUnavailable
from teams_channel.native_setup import SETTINGS_JSON
from tests.doubles import (
    CHAT,
    CLIENT,
    SECRET,
    SETTINGS,
    TENANT,
    USER,
    Context,
    Receiver,
    activity,
    canonical,
    free_port,
    jwks,
    post,
    route,
    token,
)
from tests.test_bot_api import Microsoft

ROOT = Path(__file__).parents[1]
_SEND, _TOKEN = bot_api.send_text, bot_api.access_token
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}


def request(payload):
    return SimpleNamespace(payload=payload)


class RegistrationTests(unittest.TestCase):
    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch("subprocess.Popen", side_effect=AssertionError("process")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["id"], provider.PLUGIN_ID)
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
        self.assertEqual(connection["settings_schema"]["required"], ["tenant_id", "client_id"])
        self.assertEqual(set(connection["secret_requirements"]), {"client_secret"})
        shipped = {
            f"teams_channel/{path.name}"
            for path in (ROOT / "teams_channel").iterdir()
            if path.suffix == ".py"
        }
        self.assertEqual(set(manifest["runtime_artifacts"]), shipped)


class ListeningTests(unittest.TestCase):
    def setUp(self):
        self.port = free_port()
        for replacement in (
            patch.object(ingress, "PORT", self.port),
            patch.object(provider.bot_api, "signing_keys", return_value=jwks()),
            patch.object(provider, "INSPECT_SECONDS", 8),
        ):
            replacement.start()
            self.addCleanup(replacement.stop)

    def deliver(self, *bodies, delay=0.0):
        def run():
            time.sleep(delay)
            for body in bodies:
                post(self.port, body, authorization="Bearer " + token(), wait=6)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        return thread

    def test_inspection_pairs_the_first_personal_chat_that_messages_the_bot(self):
        group = activity(
            conversation={
                "conversationType": "groupChat",
                "tenantId": TENANT,
                "id": "19:x@thread.v2",
            }
        )
        self.deliver(group, activity())
        result = provider.inspect_destinations(request(INSPECT), Context())
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        self.assertEqual(
            result["destinations"],
            [
                {
                    "account_id": f"{TENANT}:{CLIENT}",
                    "chat_id": CHAT,
                    "participant_id": USER,
                    "direction": "incoming",
                    "settings_json": canonical(SETTINGS),
                    "label": "Ivan Fixture · Teams",
                }
            ],
        )

    def test_inspection_without_a_message_lists_nothing_and_self_is_empty(self):
        with patch.object(provider, "INSPECT_SECONDS", 1):
            self.assertEqual(
                provider.inspect_destinations(request(INSPECT), Context()),
                {"schema_version": 1, "destinations": []},
            )
        with patch.object(provider.bot_api, "signing_keys", side_effect=AssertionError("network")):
            empty = provider.inspect_destinations(
                request({**INSPECT, "direction": "self"}), Context()
            )
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        for context in (Context(settings={}), Context(connection_type="ai.example.other")):
            with self.subTest(context=context):
                self.assertIs(
                    type(provider.inspect_destinations(request(INSPECT), context)),
                    CapabilityProviderFailure,
                )

    def test_inspection_never_competes_with_a_listener(self):
        with ingress.claim(self.port):
            result = provider.inspect_destinations(request(INSPECT), Context())
        self.assertIs(type(result), CapabilityProviderFailure)

    def test_receive_offers_only_the_paired_users_fresh_text(self):
        other = activity(
            **{
                "from": {
                    "id": "29:1FixtureTeamsUserIdentifier",
                    "aadObjectId": "00000000-0000-4000-8000-000000000000",
                }
            }
        )
        self.deliver(other, activity("[Branespace] loop"), activity("  /status  "), delay=0.3)
        receiver = Receiver(stop_after=1, deadline=10)
        result = provider.receive_text(
            request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
        )
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [offered] = receiver.offered
        self.assertEqual(
            (
                offered.external_id,
                offered.account_id,
                offered.chat_id,
                offered.participant_id,
                offered.direction,
                offered.text,
            ),
            ("1790000000001", f"{TENANT}:{CLIENT}", CHAT, USER, "incoming", "/status"),
        )
        with ingress.claim(self.port):  # Released for the next listener, as /new requires.
            pass

    def test_revocation_stops_listening_promptly(self):
        receiver = Receiver(stop_after=10, deadline=1.0)
        started = time.monotonic()
        result = provider.receive_text(
            request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
        )
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 4)

    def test_a_different_bot_or_missing_keys_fail_before_listening(self):
        other = Context(
            receiver=Receiver(),
            settings={"tenant_id": TENANT, "client_id": "00000000-0000-4000-8000-000000000000"},
        )
        self.assertIs(
            type(provider.receive_text(request({"schema_version": 1, "route": route()}), other)),
            CapabilityProviderFailure,
        )
        with patch.object(provider.bot_api, "signing_keys", side_effect=TeamsUnavailable("x")):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}), Context(receiver=Receiver())
            )
        self.assertIs(type(result), CapabilityProviderFailure)


class SendTests(unittest.TestCase):
    def send(self, text="[Branespace] Done", context=None, **responses):
        fake = Microsoft(**responses)
        bot_api._tokens.clear()
        with (
            patch.object(
                provider.bot_api,
                "send_text",
                side_effect=lambda *a, **k: _SEND(*a, transport=fake, **k),
            ),
            patch.object(
                provider.bot_api,
                "access_token",
                side_effect=lambda *a, **k: _TOKEN(*a, transport=fake, **k),
            ),
        ):
            result = provider.send_text(
                request({"schema_version": 1, "route": route(), "text": text}),
                context or Context(),
            )
        return result, fake

    def test_send_posts_once_as_plain_text_to_the_paired_chat(self):
        result, fake = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        (_, token_url, _, token_body), (_, send_url, _, body) = fake.requests
        self.assertIn(TENANT, token_url)
        self.assertIn(SECRET, token_body.decode())
        self.assertIn(CHAT.replace(":", "%3A"), send_url)
        self.assertEqual(json.loads(body)["text"], "[Branespace] Done")

    def test_send_outcomes_are_never_retried(self):
        for responses, expected in (
            ({"send": (403, b"")}, "failure"),
            ({"send": (429, b"")}, "failure"),
            ({"send": (502, b"")}, "outcome_unknown"),
            ({"send": TeamsUnavailable("lost")}, "outcome_unknown"),
            ({"send": {"no": "id"}}, "outcome_unknown"),
        ):
            with self.subTest(responses=str(responses)):
                result, fake = self.send(**responses)
                self.assertEqual(len([r for r in fake.requests if "/activities" in r[1]]), 1)
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        for text, context, responses in (
            ("No prefix", None, {}),
            ("[Branespace] x", Context(secrets={}), {}),
            (
                "[Branespace] x",
                Context(
                    settings={
                        "tenant_id": TENANT,
                        "client_id": "00000000-0000-4000-8000-000000000000",
                    }
                ),
                {},
            ),
            ("[Branespace] x", None, {"token": (401, b"")}),
            ("[Branespace] x", None, {"token": (503, b"")}),
        ):
            with self.subTest(text=text, responses=str(responses)):
                result, fake = self.send(text, context, **responses)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertFalse(any("/activities" in r[1] for r in fake.requests))


if __name__ == "__main__":
    unittest.main()
