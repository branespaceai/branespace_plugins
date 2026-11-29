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
            "ai.branespace.integration.zapier.oauth.public_metadata",
        )

    def test_the_manifest_declares_no_connection_type_capability_or_setting(self):
        self.assertEqual(MANIFEST["id"], "ai.branespace.integration.zapier")
        self.assertEqual(MANIFEST["version"], "0.1.0")
        self.assertEqual(MANIFEST["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(MANIFEST["runtime_artifacts"], ["zapier_mcp.py"])
        self.assertEqual(MANIFEST["settings_schema"], {})
        # Owner decision 2026-11-29: the adapter attaches to integration.mcp's generic
        # OAuth type, and this plugin declares no connection type of its own.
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


if __name__ == "__main__":
    unittest.main()
