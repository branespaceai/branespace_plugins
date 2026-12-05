"""Registered handlers over Core's public contracts with fake Slack I/O."""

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

from slack_channel import provider, socket_mode, web_api
from slack_channel.native_setup import SETTINGS_JSON
from slack_channel.web_api import SlackUnavailable
from tests.doubles import (
    APP,
    BOT_USER,
    CHAT,
    SETTINGS,
    TEAM,
    USER,
    Context,
    FakeSocket,
    Receiver,
    SlackApi,
    dm_event,
    envelope,
    route,
    slash,
)

ROOT = Path(__file__).parents[1]
_CALL = web_api.call


def request(payload):
    return SimpleNamespace(payload=payload)


class ProviderTests(unittest.TestCase):
    def slack(self, **responses):
        api = SlackApi(**responses)
        replacement = patch.object(
            provider.web_api, "call", side_effect=lambda *a, **k: _CALL(*a, transport=api, **k)
        )
        replacement.start()
        self.addCleanup(replacement.stop)
        provider._labels.clear()
        return api

    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(provider.web_api, "call", side_effect=AssertionError("network")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual({
            item["name"]: item["contract_references"][0]["contract_digest"]
            for item in manifest["capabilities"]["provides"]
        }, {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS})
        for call in context.provide_capability.call_args_list:
            self.assertEqual(call.kwargs["risk_class"],
                             CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"))
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], provider.CONNECTION_TYPE)
        self.assertEqual({name: item["required"] for name, item in connection["secret_requirements"].items()},
                         {"bot_token": True, "app_token": True})
        declared = set(manifest["runtime_artifacts"])
        for path in (ROOT / "slack_channel").iterdir():
            if path.suffix in (".py", ".json"):
                self.assertIn(f"slack_channel/{path.name}", declared)

    def test_inspection_lists_human_dms_with_exact_identity(self):
        api = self.slack(**{"conversations.list": {"ok": True, "channels": [
            {"id": CHAT, "is_im": True, "user": USER},
            {"id": "D0SLACKBOT", "is_im": True, "user": "USLACKBOT"},
            {"id": "D0SELFBOT", "is_im": True, "user": BOT_USER},
            {"id": "D0DELETED", "is_im": True, "user": "U0GONE", "is_user_deleted": True},
            {"id": "C0CHANNEL", "is_im": False, "user": USER},
            {"id": "D0NOUSER", "is_im": True},
        ]}})
        context = Context()
        result = provider.inspect_destinations(request({
            "schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming",
        }), context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        [destination] = result["destinations"]
        self.assertEqual(destination, {
            "account_id": f"{TEAM}:{BOT_USER}", "chat_id": CHAT, "participant_id": USER,
            "direction": "incoming", "settings_json": json.dumps(SETTINGS, sort_keys=True,
                                                                separators=(",", ":")),
            "label": "Ivan · Slack direct message",
        })
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertEqual(api.methods(), ["auth.test", "bots.info", "conversations.list", "users.info"])
        self.assertTrue(all(auth == "Bearer xoxb-fixture-bot-token" for _, auth, _ in api.calls))

    def test_self_direction_and_failures_never_produce_destinations(self):
        self.slack()
        empty = provider.inspect_destinations(request({
            "schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "self",
        }), Context())
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        for context, responses in (
            (Context(secrets={}), {}),
            (Context(secrets={"bot_token": "xapp-wrong-kind", "app_token": "xapp-x"}), {}),
            (Context(), {"auth.test": {"ok": True, "team_id": TEAM, "user_id": BOT_USER,
                                       "bot_id": "B1", "is_enterprise_install": True}}),
            (Context(), {"auth.test": {"ok": False, "error": "invalid_auth"}}),
            (Context(), {"conversations.list": {"ok": False, "error": "missing_scope"}}),
        ):
            with self.subTest(responses=responses):
                self.slack(**responses)
                result = provider.inspect_destinations(request({
                    "schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming",
                }), context)
                self.assertIs(type(result), CapabilityProviderFailure)

    def receive(self, messages, **responses):
        self.slack(**responses)
        socket = FakeSocket(messages)
        receiver = Receiver(stop_after=1)
        with patch.object(provider.websocket, "connect", return_value=socket) as connect:
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           Context(receiver=receiver))
        return result, receiver, socket, connect

    def test_receive_offers_only_the_paired_users_fresh_dm(self):
        fresh = f"{int(time.time()) + 2}.000100"
        result, receiver, socket, _ = self.receive([
            envelope("events_api", dm_event(fresh, user="U0OTHER"), "e1"),
            envelope("events_api", dm_event(fresh, text="Book a table &amp; call"), "e2"),
        ])
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [offered] = receiver.offered
        self.assertEqual((offered.external_id, offered.account_id, offered.chat_id,
                          offered.participant_id, offered.direction, offered.text),
                         (fresh, f"{TEAM}:{BOT_USER}", CHAT, USER, "incoming", "Book a table & call"))
        self.assertEqual(socket.sent, [{"envelope_id": "e1"}, {"envelope_id": "e2"}])
        self.assertTrue(socket.closed)

    def test_receive_maps_slash_controls(self):
        _, receiver, _, _ = self.receive([envelope("slash_commands", slash("approve ABCD2345"))])
        self.assertEqual(receiver.offered[0].text, "/approve ABCD2345")

    def test_receive_fails_closed_before_listening_on_identity_drift(self):
        drift = {"auth.test": {"ok": True, "team_id": TEAM, "user_id": "U0OTHERBOT", "bot_id": "B1",
                               "is_enterprise_install": False}}
        result, receiver, _, connect = self.receive([], **drift)
        self.assertIs(type(result), CapabilityProviderFailure)
        connect.assert_not_called()
        with patch.object(provider.web_api, "call", side_effect=AssertionError("network")):
            result = provider.receive_text(request({"schema_version": 1, "route": route()}), Context())
        self.assertIs(type(result), CapabilityProviderFailure)

    def test_receive_ends_on_loss_without_reconnect(self):
        result, _, _, connect = self.receive(["LOSS"])
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(connect.call_count, 1)

    def test_second_listener_for_the_same_app_opens_no_connection(self):
        # Slack hands each envelope to one open connection, and each is acknowledged at
        # once, so a second listener would take and drop the first route's messages.
        self.slack()
        with socket_mode.claim(APP), patch.object(provider.websocket, "connect") as connect:
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           Context(receiver=Receiver(stop_after=1)))
        self.assertIs(type(result), CapabilityProviderFailure)
        connect.assert_not_called()
        fresh = f"{int(time.time()) + 2}.000100"
        result, receiver, socket, _ = self.receive([envelope("events_api", dm_event(fresh))])
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertEqual(len(receiver.offered), 1)
        self.assertTrue(socket.closed)

    def test_a_start_that_gives_up_keeps_the_app_until_its_late_socket_closes(self):
        # Listening can give up while the start thread still connects. The socket it opens
        # late is closed before another listener in this process can claim the app.
        self.slack()
        gate, late = threading.Event(), FakeSocket()
        self.addCleanup(gate.set)

        def slow_url(app_token):
            gate.wait(10)
            return "wss://wss-primary.slack.com/link/?ticket=late"

        with (
            patch.object(provider, "_START_SECONDS", 0.3),
            patch.object(provider, "_socket_url", slow_url),
            patch.object(provider.websocket, "connect", return_value=late) as connect,
        ):
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           Context(receiver=Receiver(stop_after=1)))
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertTrue(socket_mode.claimed(APP))
            with self.assertRaises(socket_mode.SocketModeUnavailable), socket_mode.claim(APP):
                pass
            gate.set()
            deadline = time.monotonic() + 5
            while socket_mode.claimed(APP) and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertFalse(socket_mode.claimed(APP))
            self.assertTrue(late.closed)
            self.assertEqual(connect.call_count, 1)

    def test_a_start_thread_that_cannot_start_leaves_the_app_free(self):
        self.slack()
        with (
            patch.object(provider.threading, "Thread", side_effect=RuntimeError("no thread")),
            patch.object(provider.websocket, "connect") as connect,
        ):
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           Context(receiver=Receiver(stop_after=1)))
        self.assertIs(type(result), CapabilityProviderFailure)
        connect.assert_not_called()
        self.assertFalse(socket_mode.claimed(APP))

    def test_choosing_a_conversation_is_refused_while_this_app_listens_here(self):
        # A route paired now could not listen alongside the app's current listener.
        payload = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
        api = self.slack()
        with socket_mode.claim(APP):
            result = provider.inspect_destinations(request(payload), Context())
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(api.methods(), ["auth.test", "bots.info"])
        with socket_mode.claim("A0OTHERAPP"):
            result = provider.inspect_destinations(request(payload), Context())
        self.assertEqual([item["chat_id"] for item in result["destinations"]], [CHAT])

    def send(self, text="[Branespace] <!channel> & done", **responses):
        api = self.slack(**responses)
        result = provider.send_text(request({"schema_version": 1, "route": route(), "text": text}),
                                    Context())
        return result, api

    def test_send_posts_once_as_literal_text(self):
        result, api = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        [(method, _, params)] = api.calls
        self.assertEqual((method, params), ("chat.postMessage", {
            "channel": CHAT, "text": "[Branespace] &lt;!channel&gt; &amp; done", "mrkdwn": False,
            "parse": "none", "unfurl_links": False, "unfurl_media": False,
        }))

    def test_send_outcomes_are_never_retried(self):
        cases = (
            ({"chat.postMessage": {"ok": False, "error": "channel_not_found"}}, "failure"),
            ({"chat.postMessage": SlackUnavailable("slack_unreachable")}, "outcome_unknown"),
            ({"chat.postMessage": (500, b"")}, "outcome_unknown"),
            ({"chat.postMessage": {"ok": True, "channel": "D0OTHER", "ts": "1.000001"}},
             "outcome_unknown"),
        )
        for responses, expected in cases:
            with self.subTest(responses=responses):
                result, api = self.send(**responses)
                self.assertEqual(api.methods(), ["chat.postMessage"])
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        for text in ("No prefix", "[Branespace] " + "&" * 8_000):
            with self.subTest(size=len(text)):
                result, api = self.send(text)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(api.calls, [])
        self.slack()
        result = provider.send_text(request({
            "schema_version": 1, "route": route(), "text": "[Branespace] x",
        }), Context(secrets={}))
        self.assertIs(type(result), CapabilityProviderFailure)


if __name__ == "__main__":
    unittest.main()
