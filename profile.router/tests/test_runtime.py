import ast
import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from branespace.plugin_api.contracts.profile.routing_v1 import (
    PROFILE_ROUTING_CAPABILITY_NAME,
    PROFILE_ROUTING_CONTRACT_DIGEST,
    PROFILE_ROUTING_CONTRACT_ID,
    PROFILE_ROUTING_CONTRACT_STEWARD_PLUGIN_ID,
)

from router_runtime.classifier import DEFAULT_ROUTING_GUIDANCE, route_profile
from router_runtime.runtime import PLUGIN_ID, PROVIDER_ID, register

ROOT = Path(__file__).resolve().parents[1]


class ProfileRouterRegistrationTests(unittest.TestCase):
    def test_registers_exact_generic_provider_and_contract_without_dispatch(self):
        context = Mock()
        register(context)
        context.provide_capability.assert_called_once_with(
            provider_id=PROVIDER_ID,
            capability_name=PROFILE_ROUTING_CAPABILITY_NAME,
            risk_class="high",
            handler=route_profile,
        )
        context.declare_provider_contract.assert_called_once_with(
            provider_id=PROVIDER_ID,
            steward_plugin_id=PROFILE_ROUTING_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=PROFILE_ROUTING_CONTRACT_ID,
            contract_digest=PROFILE_ROUTING_CONTRACT_DIGEST,
        )
        self.assertEqual(len(context.mock_calls), 2)

    def test_manifest_matches_runtime_contract_and_closed_artifact_set(self):
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["id"], PLUGIN_ID)
        self.assertEqual(manifest["version"], "0.1.1")
        self.assertEqual(manifest["name"], "Branespace Task Router")
        self.assertEqual(manifest["entrypoints"]["python"], "router_runtime.runtime:register")
        self.assertEqual(
            manifest["capabilities"]["provides"],
            [
                {
                    "name": PROFILE_ROUTING_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": PROFILE_ROUTING_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": PROFILE_ROUTING_CONTRACT_ID,
                            "contract_digest": PROFILE_ROUTING_CONTRACT_DIGEST,
                        }
                    ],
                }
            ],
        )
        actual = sorted(
            str(path.relative_to(ROOT)) for path in (ROOT / "router_runtime").glob("*.py")
        )
        self.assertEqual(sorted(manifest["runtime_artifacts"]), actual)
        self.assertEqual(manifest["migrations"], [])
        self.assertEqual(manifest["event_types"], [])
        self.assertEqual(manifest["capabilities"]["requires"], ["model.infer", "context.compact"])

    def test_settings_require_one_explicit_dynamic_model_and_the_same_default_guidance(self):
        settings = json.loads((ROOT / "plugin.json").read_text())["settings_schema"]
        self.assertEqual(
            set(settings["properties"]),
            {"classifier_model", "routing_guidance", "max_output_tokens"},
        )
        self.assertEqual(settings["required"], ["classifier_model"])
        self.assertIs(settings["additionalProperties"], False)
        model = settings["properties"]["classifier_model"]
        self.assertEqual(
            model["x-branespace-options"],
            {
                "kind": "capability-model-selector",
                "capability": "model.infer",
                "cardinality": "one",
            },
        )
        self.assertEqual(model["required"], ["provider_id", "model_id"])
        self.assertNotIn("default", model)
        budget = settings["properties"]["max_output_tokens"]
        self.assertEqual(budget["type"], "integer")
        self.assertEqual(budget["minimum"], 1)
        self.assertNotIn("default", budget)
        self.assertNotIn("maximum", budget)
        guidance = settings["properties"]["routing_guidance"]
        self.assertEqual(guidance["default"], DEFAULT_ROUTING_GUIDANCE)
        self.assertEqual(guidance["x-branespace-ui"], "multiline")

    def test_runtime_dependencies_stay_within_stdlib_and_public_plugin_sdk(self):
        allowed = {"json", "collections.abc", "__future__"}
        for path in (ROOT / "router_runtime").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom) and node.level:
                    continue
                names = (
                    [node.module]
                    if isinstance(node, ast.ImportFrom)
                    else [item.name for item in node.names]
                    if isinstance(node, ast.Import)
                    else []
                )
                for name in names:
                    self.assertTrue(
                        name in allowed or name.startswith("branespace.plugin_api."), name
                    )
