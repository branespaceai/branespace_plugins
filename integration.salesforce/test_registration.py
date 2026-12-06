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
        self.assertEqual(
            declaration["descriptor"].payload["adapter_id"],
            "ai.branespace.integration.salesforce.oauth.public_metadata",
        )

    def test_the_manifest_is_one_oauth_connection_type_with_a_vaulted_client_secret(self):
        self.assertEqual(MANIFEST["id"], "ai.branespace.integration.salesforce")
        self.assertEqual(MANIFEST["version"], "0.2.0")
        self.assertEqual(MANIFEST["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(MANIFEST["runtime_artifacts"], ["salesforce_mcp.py"])
        [connection] = MANIFEST["connection_types"]
        self.assertEqual(connection["id"], "ai.branespace.integration.salesforce.mcp")
        self.assertEqual(connection["display_name"], "Salesforce MCP")
        self.assertEqual(connection["aliases"], ["salesforce"])
        self.assertEqual(connection["advertised_roles"], ["agent.tool.remote_source"])
        self.assertEqual(connection["settings_schema"]["required"], ["endpoint"])
        self.assertEqual(
            connection["secret_requirements"],
            {
                "client_secret": {
                    "kind": "client_secret",
                    "required": True,
                    "display_name": "External Client App consumer secret",
                }
            },
        )
        self.assertFalse(connection["default_recommended"])
        for empty in (
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            self.assertEqual(MANIFEST[empty], [])


if __name__ == "__main__":
    unittest.main()
