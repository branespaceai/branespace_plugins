from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_CONTRACT_DIGESTS,
    CHANNEL_SETUP_RISKS,
)
from branespace.plugin_api.contracts.channels.text_v1 import CHANNEL_CONTRACT_DIGESTS
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from imessage_channel import provider
from imessage_channel.native_setup import inspect_setup
from imessage_channel.routing import InvalidEvidence, Route, admit_text
from imessage_channel.rpc import RpcUnavailable
from imessage_channel.transport import DirectTextTransport, SendOutcomeUnknown
from tests.test_native_setup import FakeAccess
from tests.test_transport import CHAT, message


class _Rpc:
    def __init__(self, send=None):
        self.calls = []
        self.closed = False
        self.send_result = send or {"ok": True}

    def call(self, method, params):
        self.calls.append((method, params))
        if method == "chats.list":
            return {"chats": [dict(CHAT)]}
        if method == "watch.subscribe":
            # imsg's public RPC rejects undocumented keys, including "reactions".
            # Keep this independent of the adapter's request construction.
            allowed = {
                "chat_id", "since_rowid", "participants", "start", "end",
                "attachments", "include_reactions", "debounce_ms", "buffer_limit",
            }
            if set(params) - allowed:
                raise AssertionError("unsupported imsg watch parameter")
            return {"subscription": 1}
        if method == "send":
            return self.send_result
        raise AssertionError("unexpected method")

    def close(self):
        self.closed = True


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.settings = json.dumps({
            "helper_digest": "sha256:" + "a" * 64, "helper_path": "/fixture/imsg",
        }, sort_keys=True, separators=(",", ":"))

    def test_registration_is_inert_and_matches_manifest_contracts(self):
        context = Mock()
        with patch.object(provider, "open_native_helper", side_effect=AssertionError("native I/O")), \
                patch.object(provider, "inspect_setup", side_effect=AssertionError("native I/O")), \
                patch.object(provider, "perform_setup_action", side_effect=AssertionError("native I/O")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        self.assertEqual(context.declare_provider_contract.call_count, 5)
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        self.assertEqual({
            item["name"]: item["contract_references"][0]["contract_digest"]
            for item in manifest["capabilities"]["provides"]
        }, {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS})
        for call in context.provide_capability.call_args_list:
            self.assertEqual(call.kwargs["risk_class"], CHANNEL_SETUP_RISKS.get(
                call.kwargs["capability_name"], "high",
            ))

    def test_setup_inspection_uses_closed_schema_and_never_opens_transport(self):
        result = inspect_setup(access=FakeAccess())
        with patch.object(provider, "inspect_setup", return_value=result) as inspect, \
                patch.object(provider, "open_native_helper", side_effect=AssertionError("native I/O")):
            value = provider.setup_inspect(SimpleNamespace(payload={"schema_version": 1}), None)
            self.assertEqual(value, result)
            inspect.assert_called_once_with()
            inspect.reset_mock()
            failure = provider.setup_inspect(SimpleNamespace(payload={
                "schema_version": 1, "command": "exec",
            }), None)
            self.assertIs(type(failure), CapabilityProviderFailure)
            inspect.assert_not_called()

    def test_setup_action_uses_contract_and_fixed_action_provider(self):
        outcome = {"schema_version": 1, "state": "completed", "reason_code": "opened", "message": "Opened."}
        with patch.object(provider, "perform_setup_action", return_value=outcome) as action:
            result = provider.setup_action(SimpleNamespace(payload={
                "schema_version": 1, "action_id": "open_messages", "settings_json": "",
            }), None)
            self.assertEqual(result, outcome)
            action.assert_called_once_with("open_messages", "")
            action.reset_mock()
            failure = provider.setup_action(SimpleNamespace(payload={
                "schema_version": 1, "action_id": "open_messages", "settings_json": "",
                "argv": ["anything"],
            }), None)
            self.assertIs(type(failure), CapabilityProviderFailure)
            action.assert_not_called()

    def test_incomplete_direct_chats_are_not_eligible_destinations(self):
        request = SimpleNamespace(payload={
            "schema_version": 1, "settings_json": self.settings, "direction": "incoming",
        })
        for missing in ("account_id", "account_login", "participants", "is_group"):
            chat = dict(CHAT)
            del chat[missing]
            rpc = _Rpc()
            rpc.call = Mock(return_value={"chats": [chat]})
            with patch.object(provider, "open_native_helper", return_value=rpc):
                result = provider.inspect_destinations(request, None)
            self.assertEqual(result, {"schema_version": 1, "destinations": []})
            self.assertTrue(rpc.closed)

    def test_incomplete_chat_does_not_hide_valid_choices(self):
        for mode in ("self", "incoming"):
            for missing in ("account_id", "account_login", "participants", "is_group"):
                with self.subTest(mode=mode, missing=missing):
                    incomplete = {**CHAT, "id": 99}
                    del incomplete[missing]
                    rpc = _Rpc()
                    rpc.call = Mock(return_value={"chats": [incomplete, dict(CHAT)]})
                    with patch.object(provider, "open_native_helper", return_value=rpc):
                        result = provider.inspect_destinations(SimpleNamespace(payload={
                            "schema_version": 1, "settings_json": self.settings, "direction": mode,
                        }), None)
                    self.assertEqual(len(result["destinations"]), 1)
                    route, _ = provider._route(result["destinations"][0])
                    self.assertEqual(route, Route.from_chat(CHAT, mode=mode))
                    with self.assertRaises(InvalidEvidence):
                        Route.from_chat(incomplete, mode=mode)
                    self.assertTrue(rpc.closed)

    def test_failed_or_malformed_catalog_is_not_a_successful_empty_list(self):
        for value in (None, [], {"chats": "wrong"}, {"chats": [None]},
                      RpcUnavailable("private diagnostic")):
            with self.subTest(value=value):
                rpc = _Rpc()
                rpc.call = (Mock(side_effect=value) if isinstance(value, Exception)
                            else Mock(return_value=value))
                with patch.object(provider, "open_native_helper", return_value=rpc):
                    result = provider.inspect_destinations(SimpleNamespace(payload={
                        "schema_version": 1, "settings_json": self.settings, "direction": "self",
                    }), None)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertTrue(rpc.closed)

    def test_irrelevant_sms_and_group_chats_allow_empty_destinations(self):
        rpc = _Rpc()
        rpc.call = Mock(return_value={"chats": [
            {"service": "SMS", "guid": "SMS;-;+15555550123"},
            {"service": "iMessage", "is_group": True},
            {"service": "iMessage", "guid": "iMessage;+;group"},
        ]})
        with patch.object(provider, "open_native_helper", return_value=rpc):
            result = provider.inspect_destinations(SimpleNamespace(payload={
                "schema_version": 1, "settings_json": self.settings, "direction": "incoming",
            }), None)
        self.assertEqual(result["destinations"], [])
        self.assertTrue(rpc.closed)

    def test_local_inspection_seals_route_settings_and_closes_helper(self):
        rpc = _Rpc()
        request = SimpleNamespace(payload={
            "schema_version": 1, "settings_json": self.settings, "direction": "incoming",
        })
        with patch.object(provider, "open_native_helper", return_value=rpc):
            result = provider.inspect_destinations(request, None)
        self.assertEqual(result["destinations"][0]["chat_id"], CHAT["guid"])
        route, helper = provider._route(result["destinations"][0])
        self.assertEqual(route, Route.from_chat(CHAT, mode="incoming"))
        self.assertEqual(helper[0], "/fixture/imsg")
        self.assertTrue(rpc.closed)
        self.assertEqual([kind for kind, _ in rpc.calls], ["chats.list"])

    def test_native_account_identity_round_trips_without_address_normalization(self):
        for login in ("P:+15555550123", "E:Fixture@example.invalid"):
            with self.subTest(login=login):
                chat = {**CHAT, "account_login": login,
                        "guid": "any;-;" + CHAT["identifier"]}
                rpc = _Rpc()
                rpc.call = Mock(return_value={"chats": [chat]})
                with patch.object(provider, "open_native_helper", return_value=rpc):
                    result = provider.inspect_destinations(SimpleNamespace(payload={
                        "schema_version": 1, "settings_json": self.settings, "direction": "self",
                    }), None)
                self.assertEqual(len(result["destinations"]), 1)
                selected = result["destinations"][0]
                self.assertEqual(json.loads(selected["settings_json"])["account_login"], login)
                route, _ = provider._route(selected)
                self.assertEqual(route.account_login, login)
                route.require_current(chat)

    def test_receive_requires_host_context_before_native_io(self):
        value = {
            "account_id": CHAT["account_id"], "chat_id": CHAT["guid"],
            "participant_id": CHAT["identifier"], "direction": "incoming",
            "settings_json": "{}",
        }
        with patch.object(provider, "open_native_helper", side_effect=AssertionError("native I/O")):
            result = provider.receive_text(SimpleNamespace(payload={
                "schema_version": 1, "route": value,
            }), SimpleNamespace())
        self.assertIs(type(result), CapabilityProviderFailure)

    def test_watch_requests_metadata_so_attachments_can_be_rejected(self):
        rpc = _Rpc()
        transport = DirectTextTransport(rpc, Route.from_chat(CHAT, mode="incoming"))
        transport.start()
        subscribe = next(params for method, params in rpc.calls if method == "watch.subscribe")
        self.assertIs(subscribe["attachments"], True)
        self.assertEqual(subscribe["since_rowid"], 0)
        self.assertIs(subscribe["include_reactions"], False)
        self.assertNotIn("convert_attachments", subscribe)
        transport.close()

    def test_threaded_or_identified_forwarded_controls_are_rejected(self):
        now = datetime.now(UTC)
        for key, value in (
            ("reply_to_guid", "quoted"), ("thread_originator_guid", "thread"),
            ("reply_to_text", "quoted control"), ("is_forwarded", True),
        ):
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                admit_text(
                    {**message(now), key: value, "text": "/approve ABCD2345"},
                    route=Route.from_chat(CHAT, mode="incoming"), observed_chat=CHAT,
                    enabled_at=now-timedelta(seconds=1), now=now,
                )

    def test_conflicting_acknowledgement_is_uncertain_and_never_retried(self):
        for field, value in (("service", "SMS"), ("transport", "bridge"), ("chat_guid", "other")):
            rpc = _Rpc({"ok": True, field: value})
            transport = DirectTextTransport(rpc, Route.from_chat(CHAT, mode="incoming"))
            with self.assertRaises(SendOutcomeUnknown):
                transport.send("[Branespace] test")
            self.assertTrue(rpc.closed)
            self.assertEqual(sum(kind == "send" for kind, _ in rpc.calls), 1)


if __name__ == "__main__":
    unittest.main()
