"""Fixed setup guidance: no helper, no actions, and no mail access."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from email_channel import mail_api, provider
from email_channel.native_setup import (
    ACTION_IDS,
    SETTINGS_JSON,
    inspect_setup,
    perform_setup_action,
)


def request(payload):
    return SimpleNamespace(payload=payload)


class SetupTests(unittest.TestCase):
    def test_setup_is_identified_everywhere_and_offers_no_actions(self):
        result = inspect_setup()
        validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
        self.assertEqual(
            (result["supported"], result["helper_state"], result["settings_json"]),
            (True, "identified", SETTINGS_JSON),
        )
        self.assertEqual(SETTINGS_JSON, '{"transport":"imap_smtp"}')
        self.assertEqual(result["actions"], [])
        self.assertEqual(ACTION_IDS, frozenset())
        self.assertEqual(
            [(check["id"], check["state"]) for check in result["checks"]],
            [
                ("platform", "ready"),
                ("account", "unknown"),
                ("password", "unknown"),
                ("authentication", "unknown"),
                ("conversation", "unknown"),
            ],
        )
        texts = [result["message"]] + [check["detail"] for check in result["checks"]]
        for text in texts:
            self.assertTrue(text.isascii() and text.isprintable())
            self.assertLessEqual(len(text), 2048)
            self.assertNotIn("this Mac", text)
        self.assertIn("authserv-id", result["checks"][3]["detail"])

    def test_every_setup_action_is_refused(self):
        for action_id, settings in (
            ("open_provider", SETTINGS_JSON),
            ("", SETTINGS_JSON),
            (None, SETTINGS_JSON),
            ("open_provider", '{"transport":"pop3"}'),
        ):
            with self.subTest(action_id=action_id, settings=settings):
                result = perform_setup_action(action_id, settings)
                validate_channel_setup_payload(
                    CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True
                )
                self.assertEqual(result["state"], "failed")

    def test_the_handlers_never_touch_mail_or_credentials(self):
        context = mock.Mock()
        with mock.patch.object(mail_api, "tcp_connect", side_effect=AssertionError("network")):
            inspected = provider.setup_inspect(request({"schema_version": 1}), context)
            acted = provider.setup_action(
                request(
                    {"schema_version": 1, "action_id": "open_provider", "settings_json": SETTINGS_JSON}
                ),
                context,
            )
        self.assertEqual(inspected, inspect_setup())
        self.assertEqual(acted["reason_code"], "unsupported_setup_action")
        context.require_default_connection.assert_not_called()
        refused = provider.setup_inspect(request({"schema_version": 2}), context)
        self.assertIs(type(refused), CapabilityProviderFailure)


if __name__ == "__main__":
    unittest.main()
