"""Registered handlers over Core's public contracts with a fake Mattermost server."""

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

from mattermost_channel import events, provider, rest_api
from mattermost_channel.native_setup import SETTINGS_JSON
from mattermost_channel.rest_api import MattermostUnavailable
from tests.doubles import (
    BOT_USER,
    CHAT,
    OTHER,
    SERVER,
    SETTINGS,
    TOKEN,
    USER,
    Context,
    FakeSocket,
    MattermostApi,
    Receiver,
    canonical,
    direct,
    dm_name,
    person,
    posted,
    route,
)

ROOT = Path(__file__).parents[1]
_CALL = rest_api.call
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
ME = "GET users/me"
CHANNELS = "GET users/me/channels"
USERS = "POST users/ids"
POSTS = "POST posts"


def request(payload):
    return SimpleNamespace(payload=payload)


def chat_id(number: int) -> str:
    return f"dmchannel{number:017d}"


def user_id(number: int) -> str:
    return f"person{number:020d}"


class ProviderTests(unittest.TestCase):
    def mattermost(self, responses=None):
        api = MattermostApi(**(responses or {}))
        replacement = patch.object(
            provider.rest_api, "call", side_effect=lambda *a, **k: _CALL(*a, transport=api, **k)
        )
        replacement.start()
        self.addCleanup(replacement.stop)
        return api

    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with (
            patch.object(provider.rest_api, "call", side_effect=AssertionError("network")),
            patch.object(provider.websocket, "connect", side_effect=AssertionError("network")),
        ):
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
        self.assertEqual(connection["settings_schema"]["required"], ["server_url"])
        self.assertEqual(set(connection["settings_schema"]["properties"]), {"server_url"})
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"bot_token": True},
        )

    def test_inspection_lists_people_in_the_bots_direct_messages(self):
        api = self.mattermost(
            {
                CHANNELS: [
                    direct(chat_id(2), OTHER, last_post_at=1_700_000_000_000),
                    direct(CHAT, USER),
                    direct(chat_id(3), user_id(3), type="G"),
                    {"id": chat_id(4), "type": "O", "name": "town-square", "delete_at": 0},
                    direct(chat_id(5), BOT_USER, name=BOT_USER + "__" + BOT_USER),
                    direct(chat_id(6), user_id(6), delete_at=5),
                ],
                USERS: [
                    person(OTHER, username="zed", nickname="Zed"),
                    person(USER, nickname="Ivan Renamed"),
                ],
            }
        )
        context = Context()
        result = provider.inspect_destinations(request(INSPECT), context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        common = {"account_id": BOT_USER, "direction": "incoming", "settings_json": canonical(SETTINGS)}
        self.assertEqual(
            result["destinations"],
            [
                {**common, "chat_id": CHAT, "participant_id": USER,
                 "label": "@ivan.fixture (Ivan Renamed) - Mattermost"},
                {**common, "chat_id": chat_id(2), "participant_id": OTHER,
                 "label": "@zed (Zed) - Mattermost"},
            ],
        )
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertEqual(api.keys(), [ME, CHANNELS, USERS])
        self.assertEqual(api.bodies(USERS), [[USER, OTHER]])  # Most recent first.
        self.assertTrue(all(h["Authorization"] == "Bearer " + TOKEN for _, h, _, _ in api.calls))

    def test_inspection_offers_the_fifty_most_recent_direct_messages(self):
        channels = [direct(chat_id(n), user_id(n), last_post_at=1_000 + n) for n in range(60)]
        people = [person(user_id(n), username=f"p{n:02d}") for n in range(59, 9, -1)]
        api = self.mattermost({CHANNELS: channels, USERS: people})
        result = provider.inspect_destinations(request(INSPECT), Context())
        self.assertEqual(len(result["destinations"]), 50)
        self.assertEqual(api.bodies(USERS), [[user_id(n) for n in range(59, 9, -1)]])
        self.assertEqual(result["destinations"][0]["label"], "@p10 (Ivan) - Mattermost")

    def test_inspection_skips_bots_and_inactive_or_remote_accounts(self):
        api = self.mattermost(
            {
                CHANNELS: [direct(CHAT, USER), direct(chat_id(2), OTHER), direct(chat_id(3), user_id(3))],
                USERS: [
                    person(USER, is_bot=True),
                    person(OTHER, delete_at=1_790_000_000_000),
                    person(user_id(3), remote_id="remotefixture0000000000001"),
                ],
            }
        )
        result = provider.inspect_destinations(request(INSPECT), Context())
        self.assertEqual(result, {"schema_version": 1, "destinations": []})
        self.assertEqual(api.keys(), [ME, CHANNELS, USERS])

    def test_an_empty_inbox_reads_no_people(self):
        api = self.mattermost({CHANNELS: []})
        result = provider.inspect_destinations(request(INSPECT), Context())
        self.assertEqual(result, {"schema_version": 1, "destinations": []})
        self.assertEqual(api.keys(), [ME, CHANNELS])

    def test_self_direction_and_failures_never_produce_destinations(self):
        self.mattermost()
        empty = provider.inspect_destinations(request({**INSPECT, "direction": "self"}), Context())
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        cases = (
            (Context(secrets={}), {}),
            (Context(secrets={"bot_token": "not-a-token"}), {}),
            (Context(connection_type="ai.example.other"), {}),
            (Context(settings={}), {}),
            (Context(settings={"server_url": "http://chat.example.test"}), {}),
            (Context(), {ME: {"id": USER, "username": "ivan", "delete_at": 0}}),
            (Context(), {ME: {"id": BOT_USER, "is_bot": True, "delete_at": 5}}),
            (Context(), {ME: (401, b"")}),
            (Context(), {CHANNELS: (403, b"")}),
            (Context(), {CHANNELS: {"not": "a list"}}),
            (Context(), {CHANNELS: [direct(), direct(chat_id(2), USER)]}),
            (Context(), {USERS: [person(), person()]}),
            (Context(), {USERS: [person(), person(OTHER)]}),
            (Context(), {USERS: MattermostUnavailable("mattermost_unreachable")}),
        )
        for context, responses in cases:
            with self.subTest(responses=responses):
                self.mattermost(responses)
                result = provider.inspect_destinations(request(INSPECT), context)
                self.assertIs(type(result), CapabilityProviderFailure)
        changed = provider.inspect_destinations(
            request({**INSPECT, "settings_json": '{"transport":"webhook"}'}), Context()
        )
        self.assertIs(type(changed), CapabilityProviderFailure)

    def receive(self, messages=(), receiver=None, context=None, socket=None, responses=None):
        api = self.mattermost(responses)
        socket = socket or FakeSocket(messages)
        receiver = receiver or Receiver(stop_after=1)
        with patch.object(provider.websocket, "connect", return_value=socket) as connect:
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}),
                context or Context(receiver=receiver),
            )
        return result, receiver, socket, connect, api

    def test_receive_offers_only_the_paired_persons_fresh_posts(self):
        result, receiver, socket, connect, api = self.receive(
            [
                posted(1, "from someone else", user_id=OTHER),
                {"event": "typing", "data": {}, "broadcast": {"channel_id": CHAT}, "seq": 2},
                posted(3, "elsewhere", broadcast={"channel_id": OTHER},
                       data={"channel_name": dm_name(BOT_USER, OTHER)}),
                posted(4, "too old", created=int(time.time() * 1000) - 600_000),
                posted(5, " /status", post_id="postfixture000000000000005"),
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
            ("postfixture000000000000005", BOT_USER, CHAT, USER, "incoming", "/status"),
        )
        connect.assert_called_once_with(SERVER, TOKEN)
        self.assertEqual(api.keys(), [ME])
        self.assertTrue(socket.closed)
        with events.claim(SERVER, BOT_USER):  # Released for the next listener, as /new requires.
            pass

    def test_receive_fails_closed_before_listening_on_identity_drift(self):
        for responses in (
            {ME: {"id": OTHER, "is_bot": True, "delete_at": 0}},
            {ME: {"id": BOT_USER, "delete_at": 0}},
            {ME: (401, b"")},
        ):
            with self.subTest(responses=responses):
                result, _, _, connect, _ = self.receive(responses=responses)
                self.assertIs(type(result), CapabilityProviderFailure)
                connect.assert_not_called()
        with patch.object(provider.rest_api, "call") as network:
            for context in (
                Context(),
                Context(receiver=Receiver(stop_after=0)),
                Context(receiver=Receiver(), settings={"server_url": "https://other.example.test"}),
                Context(receiver=Receiver(), secrets={"bot_token": TOKEN.upper()}),
                Context(receiver=Receiver(), secrets={}),
            ):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": route()}), context
                )
                self.assertIs(type(result), CapabilityProviderFailure)
        network.assert_not_called()

    def test_a_socket_for_another_account_never_offers(self):
        result, receiver, socket, _, _ = self.receive(socket=FakeSocket([posted(1)], user=OTHER))
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(receiver.offered, [])
        self.assertTrue(socket.closed)

    def test_a_second_listener_for_the_same_bot_is_refused(self):
        with events.claim(SERVER, BOT_USER):
            result, _, _, connect, api = self.receive([posted(1)])
        self.assertIs(type(result), CapabilityProviderFailure)
        connect.assert_not_called()
        self.assertEqual(api.calls, [])

    def test_loss_and_gaps_end_intake_without_reconnecting(self):
        for messages in (["LOSS"], [posted(2)], [posted(1, "x", user_id=OTHER), posted(3)]):
            with self.subTest(messages=str(messages)[:40]):
                result, receiver, socket, connect, _ = self.receive(messages)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(receiver.offered, [])
                self.assertEqual(connect.call_count, 1)
                self.assertTrue(socket.closed)

    def test_revocation_stops_listening_promptly(self):
        started = time.monotonic()
        result, _, socket, _, _ = self.receive(receiver=Receiver(stop_after=100, deadline=0.3))
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 2.0)
        self.assertTrue(socket.closed)

    def send(self, text="[Branespace] Done: *bold* @all [x](https://evil.test)", responses=None,
             context=None):
        api = self.mattermost(responses)
        result = provider.send_text(
            request({"schema_version": 1, "route": route(), "text": text}), context or Context()
        )
        return result, api

    def test_send_posts_once_as_a_literal_code_block(self):
        result, api = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        self.assertEqual(api.keys(), [ME, POSTS])
        self.assertEqual(
            api.bodies(POSTS),
            [{"channel_id": CHAT,
              "message": "```\n[Branespace] Done: *bold* @all [x](https://evil.test)\n```"}],
        )

    def test_send_outcomes_are_never_retried(self):
        posted_reply = {"id": "postfixture000000000000009", "channel_id": CHAT, "user_id": BOT_USER}
        cases = (
            ((403, b""), "failure"),
            ((413, b""), "failure"),
            ((429, b""), "failure"),
            (MattermostUnavailable("mattermost_unreachable"), "outcome_unknown"),
            ((502, b""), "outcome_unknown"),
            ((504, b""), "outcome_unknown"),
            ((200, posted_reply), "outcome_unknown"),
            ((201, {**posted_reply, "channel_id": OTHER}), "outcome_unknown"),
            ((201, {**posted_reply, "user_id": USER}), "outcome_unknown"),
            ((201, {**posted_reply, "id": None}), "outcome_unknown"),
            ((201, []), "outcome_unknown"),
        )
        for response, expected in cases:
            with self.subTest(response=str(response)[:50]):
                result, api = self.send(responses={POSTS: response})
                self.assertEqual(api.keys(), [ME, POSTS])
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        for text in ("No prefix", "[Branespace] " + "x" * (16_384 - 13)):
            with self.subTest(size=len(text)):
                result, api = self.send(text)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(api.calls, [])
        self.assertEqual(self.send("[Branespace] " + "x" * (16_375 - 13))[0]["state"], "accepted")
        for context in (
            Context(secrets={}),
            Context(secrets={"bot_token": "X" * 26}),
            Context(settings={"server_url": "https://other.example.test"}),
            Context(connection_type="ai.example.other"),
        ):
            with self.subTest(context=context.__dict__):
                result, api = self.send("[Branespace] x", context=context)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(api.calls, [])

    def test_a_token_that_is_not_the_paired_bot_never_posts(self):
        for me in (
            {"id": OTHER, "is_bot": True, "delete_at": 0},
            {"id": BOT_USER, "username": "ivan", "delete_at": 0},
            (401, b""),
            MattermostUnavailable("mattermost_unreachable"),
        ):
            with self.subTest(me=str(me)[:40]):
                result, api = self.send(responses={ME: me})
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(api.keys(), [ME])


if __name__ == "__main__":
    unittest.main()
