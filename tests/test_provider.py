"""Registered handlers over Core's public contracts with the fake signal-cli."""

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

from signal_channel import provider, signal_cli
from signal_channel.session import REGISTRY
from tests.doubles import (
    ACI,
    NUMBER,
    Context,
    Receiver,
    canonical,
    isolated_state,
    link_device,
    route,
    script,
    sent,
)

ROOT = Path(__file__).parents[1]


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
        self.assertNotIn("connection_types", manifest)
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
        shipped = {
            f"signal_channel/{path.name}"
            for path in (ROOT / "signal_channel").iterdir()
            if path.suffix == ".py"
        }
        self.assertEqual(set(manifest["runtime_artifacts"]), shipped)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        state = isolated_state()
        state.__enter__()
        self.addCleanup(state.__exit__, None, None, None)
        self.cli, _ = signal_cli.find()
        self.device = link_device()
        self.route = route(self.device.device_id, self.cli)

    def test_inspection_offers_only_note_to_self(self):
        settings = json.loads(self.route["settings_json"])
        result = provider.inspect_destinations(
            request(
                {
                    "schema_version": 1,
                    "settings_json": canonical(settings),
                    "direction": "self",
                }
            ),
            Context(),
        )
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        self.assertEqual(
            result["destinations"],
            [
                {
                    "account_id": ACI,
                    "chat_id": ACI,
                    "participant_id": ACI,
                    "direction": "self",
                    "settings_json": canonical(settings),
                    "label": "Note to Self (+420123456789)",
                }
            ],
        )
        empty = provider.inspect_destinations(
            request(
                {
                    "schema_version": 1,
                    "settings_json": canonical(settings),
                    "direction": "incoming",
                }
            ),
            Context(),
        )
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        for changed in (
            {**settings, "device_id": "0" * 32},
            {**settings, "cli_digest": "sha256:0"},
        ):
            with self.subTest(changed=changed):
                failed = provider.inspect_destinations(
                    request(
                        {
                            "schema_version": 1,
                            "settings_json": canonical(changed),
                            "direction": "self",
                        }
                    ),
                    Context(),
                )
                self.assertIs(type(failed), CapabilityProviderFailure)

    def receive(self, notifications, *, stop_after=1, deadline=8.0, **behavior):
        script(self.device.path, notifications=notifications, **behavior)
        receiver = Receiver(stop_after=stop_after, deadline=deadline)
        result = provider.receive_text(
            request({"schema_version": 1, "route": self.route}), Context(receiver)
        )
        return result, receiver

    def test_receive_offers_only_fresh_prefixed_note_to_self_text(self):
        result, receiver = self.receive(
            [
                {"text": "Buy milk"},
                {"text": "!brane Plan", "to": "00000000-0000-4000-8000-000000000000"},
                {"text": "!brane Plan", "at": -60_000},
                {"text": "[Branespace] !brane loop"},
                {"text": "!brane Plan my afternoon", "fields": {"attachments": [{"id": "a"}]}},
                {"text": "!brane  Plan my afternoon "},
            ]
        )
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [offered] = receiver.offered
        self.assertEqual(
            (
                offered.account_id,
                offered.chat_id,
                offered.participant_id,
                offered.direction,
                offered.text,
            ),
            (ACI, ACI, ACI, "self", "Plan my afternoon"),
        )
        argv = json.loads((self.device.path / "argv.json").read_text())
        self.assertEqual(argv[argv.index("-a") + 1], NUMBER)
        self.assertEqual(REGISTRY.busy(), frozenset())

    def test_signal_cli_loss_ends_intake_without_restart(self):
        result, receiver = self.receive(["EXIT"], deadline=5.0)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(receiver.offered, [])
        self.assertEqual(REGISTRY.busy(), frozenset())

    def test_identity_drift_fails_before_starting_signal_cli(self):
        for changes in (
            {
                "account_id": "00000000-0000-4000-8000-000000000000",
                "chat_id": "00000000-0000-4000-8000-000000000000",
                "participant_id": "00000000-0000-4000-8000-000000000000",
            },
            {
                "settings_json": canonical(
                    {
                        "cli_digest": "sha256:0",
                        "cli_path": self.cli.path,
                        "device_id": self.device.device_id,
                    }
                )
            },
        ):
            with self.subTest(changes=list(changes)):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": {**self.route, **changes}}),
                    Context(Receiver()),
                )
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertFalse((self.device.path / "argv.json").exists())

    def test_send_uses_the_live_listener_once(self):
        script(self.device.path, notifications=[])
        receiver = Receiver(stop_after=1, deadline=6.0)
        listener = threading.Thread(
            target=provider.receive_text,
            args=(request({"schema_version": 1, "route": self.route}), Context(receiver)),
        )
        listener.start()
        try:
            result = provider.send_text(
                request(
                    {
                        "schema_version": 1,
                        "route": self.route,
                        "text": "[Branespace] Done",
                    }
                ),
                Context(),
            )
            validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
            self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
            self.assertEqual(
                sent(self.device.path), [{"noteToSelf": True, "message": "[Branespace] Done"}]
            )
        finally:
            receiver.stop_after = 0
            listener.join(10)

    def test_without_a_listener_a_send_dispatches_nothing(self):
        with patch.object(provider, "_SEND_WAIT_SECONDS", 0.2):
            started = time.monotonic()
            result = provider.send_text(
                request(
                    {
                        "schema_version": 1,
                        "route": self.route,
                        "text": "[Branespace] Done",
                    }
                ),
                Context(),
            )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(sent(self.device.path), [])


if __name__ == "__main__":
    unittest.main()
