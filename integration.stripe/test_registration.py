"""Entry-point and manifest conformance through public registration methods only."""

import importlib
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

MANIFEST = json.loads(Path(__file__).with_name("plugin.json").read_text())


class RegistrationTests(unittest.TestCase):
    def test_import_and_registration_declare_only_the_metadata_adapter_without_io(self):
        module, function = MANIFEST["entrypoints"]["python"].split(":")
        recorded = []

        def record(**values):
            recorded.append(values)

        context = SimpleNamespace(declare_oauth_public_metadata_adapter=record)
        sys.modules.pop(module, None)  # Import afresh so import time is observed too.
        with (
            patch("socket.getaddrinfo", side_effect=AssertionError("registration did DNS")),
            patch("socket.create_connection", side_effect=AssertionError("registration connected")),
            patch("subprocess.Popen", side_effect=AssertionError("registration ran a process")),
        ):
            getattr(importlib.import_module(module), function)(context)
        [declaration] = recorded
        self.assertEqual(set(declaration), {"descriptor", "normalizer"})
        self.assertTrue(callable(declaration["normalizer"]))
        descriptor = declaration["descriptor"].payload
        self.assertEqual(
            descriptor["adapter_id"], "ai.branespace.integration.stripe.oauth.public_metadata"
        )
        # The adapter is this plugin's own, for MCP Connections' generic OAuth type.
        self.assertEqual(descriptor["adapter_plugin_id"], MANIFEST["id"])
        self.assertEqual(
            descriptor["connection_type_owner_plugin_id"], "ai.branespace.integration.mcp"
        )
        self.assertEqual(descriptor["connection_type_id"], "ai.branespace.integration.mcp.oauth")

    def test_the_manifest_declares_no_connection_type_or_capability(self):
        self.assertEqual(MANIFEST["id"], "ai.branespace.integration.stripe")
        self.assertEqual(MANIFEST["name"], "Stripe")
        self.assertEqual(MANIFEST["version"], "0.1.1")
        self.assertEqual(MANIFEST["type"], "integration")
        self.assertEqual(MANIFEST["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(MANIFEST["runtime_artifacts"], ["stripe_mcp.py"])
        for empty in (
            "connection_types",
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            self.assertEqual(MANIFEST[empty], [])
        self.assertEqual(MANIFEST["settings_schema"], {})


if __name__ == "__main__":
    unittest.main()
