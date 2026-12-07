"""Registered handlers over Core's public contracts with a fake Zulip server."""

from __future__ import annotations

import base64
import json
import time
import unittest
from datetime import UTC, datetime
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

from tests.doubles import (
    API_KEY,
    BOT_USER,
    EMAIL,
    OTHER,
    QUEUE,
    SERVER,
    SETTINGS,
    USER,
    Context,
    Receiver,
    ZulipServer,
    bot,
    canonical,
    event,
    me,
    registered,
    route,
    user,
)
from zulip_channel import api, events, provider
from zulip_channel.api import ZulipUnavailable
from zulip_channel.native_setup import SETTINGS_JSON

ROOT = Path(__file__).parents[1]
_CALL = api.call
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
ME = "GET users/me"
BOT = f"GET users/{BOT_USER}"
OWNER = f"GET users/{USER}"
REGISTER = "POST register"
EVENTS = "GET events"
DELETE = "DELETE events"
MESSAGES = "POST messages"
BASIC = "Basic " + base64.b64encode(f"{EMAIL}:{API_KEY}".encode()).decode()


def request(payload):
    return SimpleNamespace(payload=payload)


def wait_until(predicate, seconds=2.0):
    until = time.monotonic() + seconds
    while time.monotonic() < until and not predicate():
        time.sleep(0.005)
    return predicate()


class ProviderTests(unittest.TestCase):
    def zulip(self, batches=(), responses=None):
        server = ZulipServer(batches, **(responses or {}))
        replacement = patch.object(
            provider.api, "call", side_effect=lambda *a, **k: _CALL(*a, transport=server, **k)
        )
        replacement.start()
        self.addCleanup(replacement.stop)
        return server

    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(provider.api, "call", side_effect=AssertionError("network")):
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
        self.assertEqual(connection["settings_schema"]["required"], ["server_url", "bot_email"])
        self.assertEqual(set(connection["settings_schema"]["properties"]), {"server_url", "bot_email"})
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"api_key": True},
        )

    def test_inspection_offers_only_the_bots_owner(self):
        server = self.zulip()
        context = Context()
        result = provider.inspect_destinations(request(INSPECT), context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        self.assertEqual(
            result["destinations"],
            [
                {
                    "account_id": "42",
                    "chat_id": "8",
                    "participant_id": "8",
                    "direction": "incoming",
                    "settings_json": canonical(SETTINGS),
                    "label": "Ivan Fixture (ivan@zulip.example.test) - Zulip",
                }
            ],
        )
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertEqual(server.keys(), [ME, BOT, OWNER])  # No messages, no event queue.
        self.assertTrue(all(h["Authorization"] == BASIC for _, h, *_ in server.calls))

    def test_inspection_lists_no_one_without_an_active_human_owner(self):
        for responses in (
            {BOT: {"user": bot(bot_owner_id=None)}},
            {OWNER: {"user": user(is_active=False)}},
            {OWNER: {"user": user(is_bot=True, bot_type=1)}},
            {OWNER: {"user": user(is_imported_stub=True)}},
        ):
            with self.subTest(responses=str(responses)[:60]):
                self.zulip(responses=responses)
                result = provider.inspect_destinations(request(INSPECT), Context())
                self.assertEqual(result, {"schema_version": 1, "destinations": []})

    def test_self_direction_and_failures_never_produce_destinations(self):
        server = self.zulip()
        empty = provider.inspect_destinations(request({**INSPECT, "direction": "self"}), Context())
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        self.assertEqual(server.calls, [])
        cases = (
            (Context(secrets={}), {}),
            (Context(secrets={"api_key": "not-a-key"}), {}),
            (Context(connection_type="ai.example.other"), {}),
            (Context(settings={}), {}),
            (Context(settings={"server_url": SERVER}), {}),
            (Context(settings={"server_url": SERVER, "bot_email": "bot:1@x.test"}), {}),
            (Context(settings={"server_url": "http://zulip.example.test", "bot_email": EMAIL}), {}),
            (Context(), {ME: me(is_bot=False)}),
            (Context(), {ME: me(is_active=False)}),
            (Context(), {ME: me(user_id="42")}),
            (Context(), {ME: (401, b"")}),
            (Context(), {BOT: {"user": bot(bot_type=2)}}),
            (Context(), {BOT: {"user": bot(bot_type=3)}}),
            (Context(), {BOT: {"user": bot(bot_type=True)}}),
            (Context(), {BOT: {"user": bot(user_id=OTHER)}}),
            (Context(), {BOT: {"user": bot(is_bot=False)}}),
            (Context(), {BOT: {"user": bot(bot_owner_id=BOT_USER)}}),
            (Context(), {BOT: {"user": bot(bot_owner_id="8")}}),
            (Context(), {BOT: {}}),
            (Context(), {OWNER: (403, b"")}),
            (Context(), {OWNER: ZulipUnavailable("zulip_unreachable")}),
        )
        for context, responses in cases:
            with self.subTest(responses=str(responses)[:60], settings=context._settings):
                self.zulip(responses=responses)
                result = provider.inspect_destinations(request(INSPECT), context)
                self.assertIs(type(result), CapabilityProviderFailure)
        changed = provider.inspect_destinations(
            request({**INSPECT, "settings_json": '{"transport":"webhook"}'}), Context()
        )
        self.assertIs(type(changed), CapabilityProviderFailure)

    def receive(self, batches=(), receiver=None, context=None, responses=None):
        server = self.zulip(batches, responses)
        receiver = receiver or Receiver(stop_after=1)
        result = provider.receive_text(
            request({"schema_version": 1, "route": route()}), context or Context(receiver=receiver)
        )
        return result, receiver, server

    def test_receive_offers_only_the_paired_persons_fresh_messages(self):
        result, receiver, server = self.receive(
            [
                [
                    event(0, "from someone else", sender_id=OTHER),
                    {"type": "heartbeat", "id": 1},
                    event(2, "in a channel", type="stream", subject="general"),
                    event(3, "too old", timestamp=int(time.time()) - 600),
                ],
                [event(5, "/status", message_id=105)],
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
            ("105", "42", "8", "8", "incoming", "/status"),
        )
        self.assertEqual(server.keys()[:5], [ME, BOT, REGISTER, EVENTS, EVENTS])
        self.assertEqual([f["last_event_id"] for f in server.fields(EVENTS)[:2]], ["-1", "3"])
        self.assertTrue(wait_until(lambda: server.fields(DELETE) == [{"queue_id": QUEUE}]))
        with events.claim(SERVER, BOT_USER):  # Released for the next listener, as /new requires.
            pass

    def test_a_message_timed_in_the_second_listening_started_is_dropped(self):
        # Core records its start before calling the provider and ends intake for any
        # older message; Zulip floors message times, so 12:00:00 may precede that start.
        started = datetime(2026, 12, 6, 12, 0, 0, 500_000, UTC)
        second = int(started.timestamp())
        clock = Mock(now=Mock(return_value=started))
        with patch.object(provider, "datetime", clock):
            result, receiver, _ = self.receive(
                [[event(0, "same second", timestamp=second), event(1, "next", timestamp=second + 1)]]
            )
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertEqual([offered.text for offered in receiver.offered], ["next"])

    def test_receive_fails_closed_before_listening_on_identity_drift(self):
        for responses in (
            {ME: me(user_id=OTHER)},
            {ME: me(is_bot=False)},
            {ME: (401, b"")},
            {BOT: {"user": bot(bot_type=4)}},
            {BOT: {"user": bot(bot_owner_id=OTHER)}},
            {BOT: {"user": bot(bot_owner_id=None)}},
        ):
            with self.subTest(responses=str(responses)[:60]):
                result, receiver, server = self.receive(responses=responses)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertNotIn(REGISTER, server.keys())
                self.assertEqual(receiver.offered, [])
        with patch.object(provider.api, "call") as network:
            for context in (
                Context(),
                Context(receiver=Receiver(stop_after=0)),
                Context(
                    receiver=Receiver(),
                    settings={"server_url": "https://other.example.test", "bot_email": EMAIL},
                ),
                Context(receiver=Receiver(), secrets={"api_key": API_KEY.upper()[:-1]}),
                Context(receiver=Receiver(), secrets={}),
            ):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": route()}), context
                )
                self.assertIs(type(result), CapabilityProviderFailure)
        network.assert_not_called()

    def test_an_unsupported_server_is_left_without_a_queue(self):
        old = {REGISTER: registered(zulip_feature_level=150)}
        result, receiver, server = self.receive(responses=old)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertNotIn(EVENTS, server.keys())
        self.assertTrue(wait_until(lambda: server.fields(DELETE) == [{"queue_id": QUEUE}]))

    def test_a_second_listener_for_the_same_bot_is_refused(self):
        with events.claim(SERVER, BOT_USER):
            result, _, server = self.receive([[event(0)]])
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(server.calls, [])

    def test_refusals_and_persistent_loss_end_intake_without_re_registering(self):
        lost = ZulipUnavailable("zulip_unreachable")
        for batches in (
            [(400, b'{"result":"error","code":"BAD_EVENT_QUEUE_ID"}')],
            [(401, b"")],
            [lost, lost, lost, lost],
            [[event(1), event(1)]],
        ):
            with self.subTest(batches=str(batches)[:50]):
                with patch.object(events, "RETRY_DELAYS", (0.01, 0.01, 0.01)):
                    result, receiver, server = self.receive(batches)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(receiver.offered, [])
                self.assertEqual(server.keys().count(REGISTER), 1)

    def test_revocation_stops_listening_promptly(self):
        started = time.monotonic()
        result, _, server = self.receive(receiver=Receiver(stop_after=100, deadline=0.3))
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 2.0)
        self.assertTrue(wait_until(lambda: server.fields(DELETE) == [{"queue_id": QUEUE}]))

    def send(self, text="[Branespace] Done: *bold* @**all** [x](https://evil.test)", responses=None,
             context=None):
        server = self.zulip(responses=responses)
        result = provider.send_text(
            request({"schema_version": 1, "route": route(), "text": text}), context or Context()
        )
        return result, server

    def test_send_posts_once_as_a_literal_direct_message(self):
        result, server = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        self.assertEqual(server.keys(), [ME, MESSAGES])
        self.assertEqual(
            server.fields(MESSAGES),
            [
                {
                    "type": "direct",
                    "to": "[8]",
                    "content": "```text\n[Branespace] Done: *bold* @**all** [x](https://evil.test)\n```",
                }
            ],
        )

    def test_send_outcomes_are_never_retried(self):
        cases = (
            ((400, b""), "failure"),
            ((403, b""), "failure"),
            ((429, b'{"result":"error","code":"RATE_LIMIT_HIT","retry-after":3}'), "failure"),
            (ZulipUnavailable("zulip_unreachable"), "outcome_unknown"),
            ((502, b""), "outcome_unknown"),
            ((504, b""), "outcome_unknown"),
            ((200, {"result": "error", "msg": "x"}), "outcome_unknown"),
            ((200, {"result": "success", "msg": ""}), "outcome_unknown"),
            ((200, {"result": "success", "id": "501"}), "outcome_unknown"),
            ((200, {"result": "success", "id": True}), "outcome_unknown"),
            ((200, []), "outcome_unknown"),
        )
        for response, expected in cases:
            with self.subTest(response=str(response)[:50]):
                result, server = self.send(responses={MESSAGES: response})
                self.assertEqual(server.keys(), [ME, MESSAGES])
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        room = 10_000 - len("```text\n\n```")
        for text in ("No prefix", "[Branespace] " + "x" * (room - 12)):
            with self.subTest(size=len(text)):
                result, server = self.send(text)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(server.calls, [])
        self.assertEqual(self.send("[Branespace] " + "x" * (room - 13))[0]["state"], "accepted")
        for context in (
            Context(secrets={}),
            Context(secrets={"api_key": "X" * 31}),
            Context(settings={"server_url": "https://other.example.test", "bot_email": EMAIL}),
            Context(settings={"server_url": SERVER}),
            Context(connection_type="ai.example.other"),
        ):
            with self.subTest(context=context._settings):
                result, server = self.send("[Branespace] x", context=context)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(server.calls, [])

    def test_a_key_that_is_not_the_paired_bot_never_sends(self):
        for answer in (
            me(user_id=OTHER),
            me(is_bot=False),
            me(is_active=False),
            (401, b""),
            ZulipUnavailable("zulip_unreachable"),
            me(user_id=True),
        ):
            with self.subTest(answer=str(answer)[:40]):
                result, server = self.send(responses={ME: answer})
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(server.keys(), [ME])


if __name__ == "__main__":
    unittest.main()
