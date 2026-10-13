"""Registered handlers over Core's public contracts with a fake Bot API."""

from __future__ import annotations

import json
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

from telegram_channel import bot_api, polling, provider
from telegram_channel.bot_api import TelegramUnavailable
from telegram_channel.native_setup import SETTINGS_JSON
from tests.doubles import (
    BOT,
    SETTINGS,
    TOKEN,
    USER,
    USERNAME,
    BotApi,
    Context,
    Receiver,
    canonical,
    route,
    sender,
    update,
)

ROOT = Path(__file__).parents[1]
_CALL = bot_api.call
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}


def request(payload):
    return SimpleNamespace(payload=payload)


class ProviderTests(unittest.TestCase):
    def telegram(self, **responses):
        api = BotApi(**responses)
        replacement = patch.object(
            provider.bot_api, "call", side_effect=lambda *a, **k: _CALL(*a, transport=api, **k)
        )
        replacement.start()
        self.addCleanup(replacement.stop)
        return api

    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(provider.bot_api, "call", side_effect=AssertionError("network")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        text = (ROOT / "plugin.json").read_text()
        manifest = json.loads(text)
        self.assertEqual(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", text)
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
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"bot_token": True},
        )
        self.assertEqual(manifest["runtime_artifacts"], sorted(manifest["runtime_artifacts"]))
        declared = set(manifest["runtime_artifacts"])
        shipped = {
            f"telegram_channel/{path.name}"
            for path in (ROOT / "telegram_channel").iterdir()
            if path.suffix == ".py"
        }
        self.assertEqual(declared, shipped)

    def test_inspection_lists_private_chats_with_people_without_confirming(self):
        api = self.telegram(
            getUpdates=[
                [
                    update(
                        1,
                        user="5000000009",
                        **{
                            "from": sender(
                                "5000000009", first_name="Zed", username=None, last_name=None
                            )
                        },
                    ),
                    update(2),
                    update(3, **{"from": sender(first_name="Ivan", last_name="Renamed")}),
                    update(4, chat={"id": -100123, "type": "supergroup", "title": "Team"}),
                    update(5, user=BOT, **{"from": sender(BOT, is_bot=True)}),
                    {"update_id": 6, "channel_post": {"chat": {"id": -1001, "type": "channel"}}},
                    {"update_id": 7, "message": {"chat": {"id": 8, "type": "private"}}},
                ]
            ]
        )
        context = Context()
        result = provider.inspect_destinations(request(INSPECT), context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        common = {"account_id": BOT, "direction": "incoming", "settings_json": canonical(SETTINGS)}
        self.assertEqual(
            result["destinations"],
            [
                {
                    **common,
                    "chat_id": USER,
                    "participant_id": USER,
                    "label": "@ivanfixture · Ivan Renamed · Telegram",
                },
                {
                    **common,
                    "chat_id": "5000000009",
                    "participant_id": "5000000009",
                    "label": "Zed · id 5000000009 · Telegram",
                },
            ],
        )
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertEqual(api.methods(), ["getMe", "getWebhookInfo", "getUpdates"])
        self.assertEqual(
            api.params("getUpdates"), [{"limit": 100, "timeout": 0, "allowed_updates": ["message"]}]
        )
        self.assertEqual(api.tokens, {TOKEN})

    def test_self_direction_and_failures_never_produce_destinations(self):
        self.telegram()
        empty = provider.inspect_destinations(request({**INSPECT, "direction": "self"}), Context())
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        cases = (
            (Context(secrets={}), {}),
            (Context(secrets={"bot_token": "not-a-token"}), {}),
            (Context(connection_type="ai.example.other"), {}),
            (Context(), {"getMe": {"id": int(BOT), "is_bot": False, "username": USERNAME}}),
            (Context(), {"getMe": {"id": 7000000002, "is_bot": True, "username": USERNAME}}),
            (Context(), {"getWebhookInfo": {"url": "https://example.invalid/hook"}}),
            (Context(), {"getUpdates": [(409, b"")]}),
            (Context(), {"getUpdates": [{"not": "a list"}]}),
        )
        for context, responses in cases:
            with self.subTest(responses=responses):
                self.telegram(**responses)
                result = provider.inspect_destinations(request(INSPECT), context)
                self.assertIs(type(result), CapabilityProviderFailure)
        changed = provider.inspect_destinations(
            request({**INSPECT, "settings_json": '{"transport":"webhook"}'}), Context()
        )
        self.assertIs(type(changed), CapabilityProviderFailure)

    def test_inspection_never_reads_while_the_bot_listens_here(self):
        api = self.telegram()
        with polling.claim(BOT):
            result = provider.inspect_destinations(request(INSPECT), Context())
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertNotIn("getUpdates", api.methods())

    def receive(self, receiver=None, **responses):
        api = self.telegram(**responses)
        receiver = receiver or Receiver(stop_after=1)
        result = provider.receive_text(
            request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
        )
        return result, receiver, api

    def test_receive_offers_only_the_paired_users_fresh_text(self):
        result, receiver, api = self.receive(
            getUpdates=[
                [update(40, date=int(time.time()) - 600)],
                [
                    update(41, user="5000000009"),
                    update(42, "/status@" + USERNAME),
                    update(43, "Book a table"),
                ],
            ]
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
            ("142", BOT, USER, USER, "incoming", "/status"),
        )
        self.assertEqual(api.methods()[:4], ["getMe", "getWebhookInfo", "getUpdates", "getUpdates"])
        self.assertEqual([params["offset"] for params in api.params("getUpdates")][:2], [-1, 41])
        with polling.claim(BOT):  # Released for the next listener, as /new requires.
            pass

    def test_receive_fails_closed_before_reading_on_identity_drift(self):
        for responses in (
            {"getMe": {"id": 7000000002, "is_bot": True, "username": USERNAME}},
            {"getMe": {"id": int(BOT), "is_bot": False, "username": USERNAME}},
            {"getWebhookInfo": {"url": "https://example.invalid/hook"}},
        ):
            with self.subTest(responses=responses):
                result, receiver, api = self.receive(**responses)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertNotIn("getUpdates", api.methods())
        with patch.object(provider.bot_api, "call") as network:
            for context in (
                Context(),
                Context(receiver=Receiver(stop_after=0)),
                Context(receiver=Receiver(), secrets={"bot_token": "7000000002:" + "A" * 35}),
                Context(receiver=Receiver(), secrets={}),
            ):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": route()}), context
                )
                self.assertIs(type(result), CapabilityProviderFailure)
        network.assert_not_called()

    def test_a_second_reader_for_the_same_bot_is_refused(self):
        with polling.claim(BOT):
            result, _, api = self.receive()
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertNotIn("getUpdates", api.methods())

    def test_a_refused_poll_ends_intake_without_restart(self):
        result, _, api = self.receive(getUpdates=[[], (409, b"")])
        self.assertIs(type(result), CapabilityProviderFailure)
        time.sleep(0.05)
        self.assertEqual(api.methods(), ["getMe", "getWebhookInfo", "getUpdates", "getUpdates"])

    def test_revocation_stops_listening_promptly(self):
        receiver = Receiver(stop_after=100, deadline=0.3)
        started = time.monotonic()
        result, _, _ = self.receive(receiver)
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 2.0)

    def send(self, text="[Branespace] Done: https://example.com @someone /approve", **responses):
        api = self.telegram(**responses)
        result = provider.send_text(
            request({"schema_version": 1, "route": route(), "text": text}), Context()
        )
        return result, api

    def test_send_posts_once_as_plain_text(self):
        result, api = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        [(method, params, _)] = api.calls
        self.assertEqual(
            (method, params),
            (
                "sendMessage",
                {
                    "chat_id": int(USER),
                    "text": "[Branespace] Done: https://example.com @someone /approve",
                    "link_preview_options": {"is_disabled": True},
                },
            ),
        )

    def test_send_outcomes_are_never_retried(self):
        cases = (
            ({"sendMessage": (403, b"")}, "failure"),
            ({"sendMessage": (429, b"")}, "failure"),
            ({"sendMessage": TelegramUnavailable("telegram_unreachable")}, "outcome_unknown"),
            ({"sendMessage": (502, b"")}, "outcome_unknown"),
            ({"sendMessage": {"message_id": 9, "chat": {"id": 5000000009}}}, "outcome_unknown"),
            ({"sendMessage": {"chat": {"id": int(USER)}}}, "outcome_unknown"),
            ({"sendMessage": True}, "outcome_unknown"),
        )
        for responses, expected in cases:
            with self.subTest(responses=responses):
                result, api = self.send(**responses)
                self.assertEqual(api.methods(), ["sendMessage"])
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        for text in ("No prefix", "[Branespace] " + "x" * 4_084):
            with self.subTest(size=len(text)):
                result, api = self.send(text)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(api.calls, [])
        self.assertEqual(self.send("[Branespace] " + "x" * 4_083)[0]["state"], "accepted")
        for secrets in ({}, {"bot_token": "7000000002:" + "A" * 35}):
            api = self.telegram()
            result = provider.send_text(
                request(
                    {
                        "schema_version": 1,
                        "route": route(),
                        "text": "[Branespace] x",
                    }
                ),
                Context(secrets=secrets),
            )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertEqual(api.calls, [])


if __name__ == "__main__":
    unittest.main()
