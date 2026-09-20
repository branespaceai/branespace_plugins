"""Entry-point conformance through public registration methods only."""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class RegistrationTests(unittest.TestCase):
    def test_registration_matches_manifest_without_network_or_host_internals(self):
        manifest = json.loads(Path(__file__).with_name("plugin.json").read_text())
        module, function = manifest["entrypoints"]["python"].split(":")
        expected = {
            "provide_capability": 2,
            "declare_provider_contract": 2,
            "declare_agent_tool_policy": 2,
            "declare_agent_tool_remote_client": 1,
        }
        recorded = {name: [] for name in expected}

        def recorder(name):
            def record(**values):
                recorded[name].append(values)

            return record

        context = SimpleNamespace(**{name: recorder(name) for name in expected})
        with patch("socket.getaddrinfo", side_effect=AssertionError("registration did DNS")):
            entrypoint = getattr(importlib.import_module(module), function)
            entrypoint(context)
        self.assertEqual({name: len(values) for name, values in recorded.items()}, expected)
        providers = recorded.get("provide_capability", [])
        contracts = {
            item["provider_id"]: item for item in recorded.get("declare_provider_contract", [])
        }
        declared = {item["name"]: item for item in manifest["capabilities"]["provides"]}
        self.assertEqual({item["capability_name"] for item in providers}, set(declared))
        for provider in providers:
            declaration = declared[provider["capability_name"]]
            self.assertEqual(provider["risk_class"], declaration["risk_class"])
            self.assertTrue(callable(provider["handler"]))
            sidecar = dict(contracts[provider["provider_id"]])
            sidecar.pop("provider_id")
            self.assertIn(sidecar, declaration["contract_references"])
