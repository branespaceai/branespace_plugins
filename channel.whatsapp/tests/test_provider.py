"""Registered handlers over Core's public contracts with the helper double."""

from __future__ import annotations

import json
import tempfile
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
    CHANNEL_RECEIVE_CAPABILITY,
    CHANNEL_SEND_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from tests.doubles import IDENTITY, Receiver, command, environment
from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel import provider
from whatsapp_channel.devices import LinkedDevice
from whatsapp_channel.helper import HelperIdentity
from whatsapp_channel.session import REGISTRY

DEVICE_ID = "0" * 32
SETTINGS = {"device_id": DEVICE_ID, "helper_digest": IDENTITY.helper_digest,
            "node_digest": IDENTITY.node_digest, "node_path": IDENTITY.node_path}
# The helper double runs from an existing directory; digests match IDENTITY.
CURRENT = HelperIdentity(IDENTITY.node_path, IDENTITY.node_digest, IDENTITY.helper_digest, "/")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes):
    value = {"account_id": ACCOUNT, "chat_id": ACCOUNT, "participant_id": ACCOUNT,
             "direction": "self", "settings_json": canonical({**SETTINGS, "account_lid": LID})}
    value.update(changes)
    return value


def request(payload):
    return SimpleNamespace(payload=payload)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.device = LinkedDevice(DEVICE_ID, Path(self._temporary.name), ACCOUNT, LID)
        self.patches = [
            patch.object(provider.helper, "require_identity", return_value=CURRENT),
            patch.object(provider.devices, "linked_device", return_value=self.device),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self._temporary.cleanup()

    def native(self, scenario):
        return (
            patch.object(provider.helper, "command", side_effect=lambda _c, mode, path: command(mode, path)),
            patch.object(provider.helper, "environment", return_value=environment(scenario)),
        )

    def test_registration_is_inert_and_matches_manifest_contracts(self):
        context = Mock()
        with patch.object(provider.REGISTRY, "open", side_effect=AssertionError("native I/O")), \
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
            self.assertEqual(call.kwargs["risk_class"],
                             CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"))
        declared = set(manifest["runtime_artifacts"])
        for folder in ("whatsapp_channel", "whatsapp_helper"):
            for path in (Path(__file__).parents[1] / folder).iterdir():
                if path.suffix in (".py", ".mjs", ".json"):
                    self.assertIn(f"{folder}/{path.name}", declared)

    def test_inspection_offers_only_the_self_chat_with_exact_evidence(self):
        result = provider.inspect_destinations(request({
            "schema_version": 1, "settings_json": canonical(SETTINGS), "direction": "self",
        }), None)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        [destination] = result["destinations"]
        self.assertEqual({destination[key] for key in ("account_id", "chat_id", "participant_id")},
                         {ACCOUNT})
        self.assertEqual(destination["label"], "Message yourself (+420700000001)")
        self.assertEqual(json.loads(destination["settings_json"])["account_lid"], LID)
        route_value, key, _ = provider._route(destination)
        self.assertEqual((route_value.account, route_value.lid, key.device_id), (ACCOUNT, LID, DEVICE_ID))
        incoming = provider.inspect_destinations(request({
            "schema_version": 1, "settings_json": canonical(SETTINGS), "direction": "incoming",
        }), None)
        self.assertEqual(incoming, {"schema_version": 1, "destinations": []})

    def test_changed_identity_or_settings_fail_inspection(self):
        for settings in ({**SETTINGS, "extra": "x"}, {k: v for k, v in SETTINGS.items() if k != "device_id"}):
            with self.subTest(settings=settings):
                result = provider.inspect_destinations(request({
                    "schema_version": 1, "settings_json": canonical(settings), "direction": "self",
                }), None)
                self.assertIs(type(result), CapabilityProviderFailure)
        with patch.object(provider.helper, "require_identity", side_effect=provider.helper.HelperUnavailable):
            result = provider.inspect_destinations(request({
                "schema_version": 1, "settings_json": canonical(SETTINGS), "direction": "self",
            }), None)
            self.assertIs(type(result), CapabilityProviderFailure)

    def test_receive_requires_host_context_before_native_io(self):
        with patch.object(provider.REGISTRY, "open", side_effect=AssertionError("native I/O")):
            for context in (SimpleNamespace(), SimpleNamespace(channel_receive=SimpleNamespace(
                    context_id="other", active=True))):
                result = provider.receive_text(request({"schema_version": 1, "route": route()}), context)
                self.assertIs(type(result), CapabilityProviderFailure)

    def test_receive_offers_validated_fresh_requests_only(self):
        now = int(time.time()) + 3  # whole seconds, strictly after the session went live
        messages = [
            {"id": "NOPREFIX0001", "chat": ACCOUNT, "chat_alt": "", "from_me": True, "timestamp": now,
             "text": "Hello"},
            {"id": "NOTFROMME001", "chat": ACCOUNT, "chat_alt": "", "from_me": False, "timestamp": now,
             "text": "!brane Hello"},
            {"id": "ACCEPTED0001", "chat": LID, "chat_alt": ACCOUNT, "from_me": True, "timestamp": now,
             "text": "!brane  Book a table"},
        ]
        receiver = Receiver(stop_after=1)
        first, second = self.native({"messages": messages})
        with first, second:
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           SimpleNamespace(channel_receive=receiver))
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [offered] = receiver.offered
        self.assertEqual((offered.external_id, offered.account_id, offered.chat_id,
                          offered.participant_id, offered.direction, offered.text),
                         ("ACCEPTED0001", ACCOUNT, ACCOUNT, ACCOUNT, "self", "Book a table"))
        self.assertEqual(REGISTRY.busy(), frozenset())

    def test_receive_fails_closed_on_device_drift(self):
        drifted = LinkedDevice(DEVICE_ID, self.device.path, "420700000002@s.whatsapp.net", LID)
        with patch.object(provider.devices, "linked_device", return_value=drifted), \
                patch.object(provider.REGISTRY, "open", side_effect=AssertionError("native I/O")):
            result = provider.receive_text(request({"schema_version": 1, "route": route()}),
                                           SimpleNamespace(channel_receive=Receiver()))
        self.assertIs(type(result), CapabilityProviderFailure)

    def test_send_uses_the_listeners_live_session_once(self):
        receiver = Receiver(stop_after=1)
        first, second = self.native({"messages": [], "send": "ok"})
        with first, second:
            listener = threading.Thread(target=provider.receive_text, args=(
                request({"schema_version": 1, "route": route()}),
                SimpleNamespace(channel_receive=receiver)))
            listener.start()
            try:
                result = provider.send_text(request({
                    "schema_version": 1, "route": route(), "text": "[Branespace] Hello",
                }), None)
                validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
                self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
            finally:
                receiver.offered.append(None)
                listener.join(10)
        self.assertFalse(listener.is_alive())

    def test_send_without_a_live_session_dispatches_nothing(self):
        with patch.object(provider, "_SEND_WAIT_SECONDS", 0.2):
            for payload in (
                {"schema_version": 1, "route": route(), "text": "[Branespace] Hello"},
                {"schema_version": 1, "route": route(), "text": "No prefix"},
                {"schema_version": 1, "route": route(direction="incoming"), "text": "[Branespace] x"},
            ):
                with self.subTest(payload=payload):
                    result = provider.send_text(request(payload), None)
                    self.assertIs(type(result), CapabilityProviderFailure)

    def test_uncertain_send_is_reported_without_retry(self):
        receiver = Receiver(stop_after=1)
        first, second = self.native({"messages": [], "send": "send_unknown"})
        with first, second:
            listener = threading.Thread(target=provider.receive_text, args=(
                request({"schema_version": 1, "route": route()}),
                SimpleNamespace(channel_receive=receiver)))
            listener.start()
            try:
                result = provider.send_text(request({
                    "schema_version": 1, "route": route(), "text": "[Branespace] Hello",
                }), None)
                self.assertEqual(result, {"schema_version": 1, "state": "outcome_unknown"})
            finally:
                receiver.offered.append(None)
                listener.join(10)

    def test_setup_capabilities_use_closed_schemas(self):
        with patch.object(provider, "inspect_setup", side_effect=AssertionError("native I/O")), \
                patch.object(provider, "perform_setup_action", side_effect=AssertionError("native I/O")):
            self.assertIs(type(provider.setup_inspect(request({"schema_version": 1, "command": "x"}), None)),
                          CapabilityProviderFailure)
            self.assertIs(type(provider.setup_action(request({
                "schema_version": 1, "action_id": "link_device", "settings_json": "", "argv": ["x"],
            }), None)), CapabilityProviderFailure)
        outcome = {"schema_version": 1, "state": "completed", "reason_code": "opened", "message": "Done."}
        with patch.object(provider, "perform_setup_action", return_value=outcome) as action:
            self.assertEqual(provider.setup_action(request({
                "schema_version": 1, "action_id": "link_device", "settings_json": "",
            }), None), outcome)
            action.assert_called_once_with("link_device", "")

    def test_route_contract_rejects_non_self_routes(self):
        for changes in ({"direction": "incoming"}, {"chat_id": "420700000002@s.whatsapp.net"}):
            with self.subTest(changes=changes), self.assertRaises(Exception):
                provider._route(validate_channel_payload(
                    CHANNEL_RECEIVE_CAPABILITY, {"schema_version": 1, "route": route(**changes)},
                )["route"])


if __name__ == "__main__":
    unittest.main()
