"""Entry-point and manifest conformance through public registration methods only."""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

MANIFEST = json.loads(Path(__file__).with_name("plugin.json").read_text())


class RegistrationTests(unittest.TestCase):
    def test_registration_declares_only_the_metadata_adapter_without_io(self):
        module, function = MANIFEST["entrypoints"]["python"].split(":")
        recorded = []

        def record(**values):
            recorded.append(values)

        context = SimpleNamespace(declare_oauth_public_metadata_adapter=record)
        with (
            patch("socket.getaddrinfo", side_effect=AssertionError("registration did DNS")),
            patch("subprocess.Popen", side_effect=AssertionError("registration ran a process")),
        ):
            getattr(importlib.import_module(module), function)(context)
        [declaration] = recorded
        self.assertEqual(set(declaration), {"descriptor", "normalizer"})
        self.assertTrue(callable(declaration["normalizer"]))

    def test_the_manifest_is_one_oauth_connection_type_with_a_vaulted_client_secret(self):
        self.assertEqual(MANIFEST["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(MANIFEST["runtime_artifacts"], ["hubspot_mcp.py"])
        [connection] = MANIFEST["connection_types"]
        self.assertEqual(connection["advertised_roles"], ["agent.tool.remote_source"])
        self.assertEqual(connection["settings_schema"]["required"], ["endpoint"])
        self.assertEqual(
            connection["secret_requirements"],
            {
                "client_secret": {
                    "kind": "client_secret",
                    "required": True,
                    "display_name": "MCP connector client secret",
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
