from __future__ import annotations

import ast
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
_CORE_ROOT_VALUE = os.environ.get("BRANESPACE_CORE_ROOT")
if _CORE_ROOT_VALUE is not None:
    _CORE_ROOT = Path(_CORE_ROOT_VALUE).expanduser().resolve(strict=True)
    if str(_CORE_ROOT) not in sys.path:
        sys.path.insert(0, str(_CORE_ROOT))

from branespace.app.services.extensions.runtime.loading.registration import (  # noqa: E402
    RuntimeRegistrationContext,
)
from branespace.kernel.domain.extensions.plugins import PluginManifest  # noqa: E402
from branespace.kernel.domain.governance.permissions import RiskClass  # noqa: E402

from memory_runtime import runtime  # noqa: E402

_MANIFEST_PATH = _ROOT / "plugin.json"

_OBSERVE_DIGEST = (
    "sha256:2f1a14b811a5c8f20643c658260d7e383e6a9bd21eeb0541a28bb0aa0fd741b5"
)
_RECALL_DIGEST = (
    "sha256:0d88def57056d52f3c71d3534054882422849303cd2be73d9bfab4299a163ba9"
)
_REVECTORIZE_DIGEST = (
    "sha256:10a230850fc18d55f2ffb085134d9ab51ffb21d8e0de3ed01b110a7fa92dbbb9"
)
_ITEMS_QUERY_DIGEST = (
    "sha256:9500ce73effefa0c0189a49e807a33385eb7590ec630b0432184398eedb6d09e"
)
_ITEM_FORGET_DIGEST = (
    "sha256:bc10f9fbff875ecbf0bd5f0a0c6e20139a9a8120d1e7cf713ada172fae7d2f41"
)
_MODEL_INFER_DIGEST = (
    "sha256:2c5d1b99ef9d226fbaeb719efacbc54fdc8b8e38b7f28b095417c531cd8b854d"
)
_MODEL_EMBED_DIGEST = (
    "sha256:1d47e3947e2c1b0e077af3d49fd68eb038c8cfccf9ec02b948c89a9776a1cc33"
)


class LocalVectorMemoryContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.manifest = PluginManifest.from_source_mapping(self.source)

    def test_manager_view_owns_its_assets_and_exact_memory_contracts(self):
        (view,) = self.manifest.view_types
        self.assertEqual((view.bridge_version, view.placement), (2, "system.module"))
        self.assertEqual(view.record_access, ())
        self.assertEqual(view.script_path, "memory_runtime/manager.js")
        self.assertEqual(view.style_path, "memory_runtime/manager.css")
        self.assertEqual(
            {item.operation_id for item in view.operation_access}, {"query", "forget"}
        )
        for item in view.operation_access:
            self.assertTrue(item.provider_id.startswith(runtime.PLUGIN_ID + "."))
        script = (_ROOT / view.script_path).read_text(encoding="utf-8")
        for forbidden in (
            "fetch(",
            "XMLHttpRequest",
            "localStorage",
            "action_id:",
            "innerHTML",
            "/api/",
        ):
            self.assertNotIn(forbidden, script)
        self.assertIn('"branespace.sandbox_view.bridge.v2"', script)

    def test_manifest_declares_exact_memory_and_model_contracts(self) -> None:
        self.assertEqual(self.manifest.id, runtime.PLUGIN_ID)
        self.assertEqual(self.manifest.version, "0.2.4")
        self.assertEqual(
            self.manifest.entrypoints["python"], "memory_runtime.runtime:register"
        )
        self.assertEqual(
            self.manifest.runtime_artifacts,
            (
                "memory_runtime/__init__.py",
                "memory_runtime/management.py",
                "memory_runtime/manager.css",
                "memory_runtime/manager.js",
                "memory_runtime/retention.py",
                "memory_runtime/revectorization.py",
                "memory_runtime/runtime.py",
                "memory_runtime/selected_corpus.py",
                "memory_runtime/strategy.py",
            ),
        )
        self.assertEqual(self.manifest.migrations, ())

        provisions = {
            provision.name: (
                provision.risk_class,
                provision.contract_references[0].contract_digest,
            )
            for provision in self.manifest.capabilities.provides
        }
        self.assertEqual(
            provisions,
            {
                "memory.observe": (RiskClass.HIGH, _OBSERVE_DIGEST),
                "memory.recall": (RiskClass.HIGH, _RECALL_DIGEST),
                "memory.revectorize": (RiskClass.HIGH, _REVECTORIZE_DIGEST),
                "memory.items.query": (RiskClass.HIGH, _ITEMS_QUERY_DIGEST),
                "memory.item.forget": (RiskClass.HIGH, _ITEM_FORGET_DIGEST),
            },
        )
        self.assertEqual(
            self.manifest.capabilities.requires,
            ("model.infer", "model.embed"),
        )
        requirements = {
            requirement.name: tuple(
                (item.contract_id, item.contract_digest) for item in requirement.accepts
            )
            for requirement in self.manifest.capabilities.contract_requirements
        }
        self.assertEqual(
            requirements,
            {
                "model.infer": (("model.infer.structured.v1", _MODEL_INFER_DIGEST),),
                "model.embed": (("model.embed.v1", _MODEL_EMBED_DIGEST),),
            },
        )

    def test_settings_are_closed_model_selectors_and_action_is_inert(self) -> None:
        schema = self.source["settings_schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(
            schema["required"],
            ["retention_target", "embedding_target"],
        )
        for name, capability in (
            ("retention_target", "model.infer"),
            ("embedding_target", "model.embed"),
        ):
            selector = schema["properties"][name]
            self.assertFalse(selector["additionalProperties"])
            self.assertEqual(selector["required"], ["provider_id", "model_id"])
            self.assertEqual(
                selector["x-branespace-options"],
                {
                    "kind": "capability-model-selector",
                    "capability": capability,
                    "cardinality": "one",
                },
            )
        action = self.source["settings_actions"]
        self.assertEqual(len(action), 1)
        self.assertEqual(action[0]["id"], "revectorize")
        self.assertEqual(
            action[0]["operation_contract_reference"]["contract_digest"],
            _REVECTORIZE_DIGEST,
        )
        self.assertTrue(
            {"callable", "url", "route", "script", "command", "provider_id"}.isdisjoint(
                action[0]
            )
        )

    def test_runtime_registers_five_exact_handlers_and_three_pin_resolvers(
        self,
    ) -> None:
        context = RuntimeRegistrationContext(plugin_id=runtime.PLUGIN_ID)

        runtime.register(context)

        descriptors = {
            descriptor.provider_id: (descriptor.capability_name, descriptor.risk_class)
            for descriptor in context.provider_descriptors
        }
        self.assertEqual(
            descriptors,
            {
                runtime.OBSERVE_PROVIDER_ID: ("memory.observe", RiskClass.HIGH),
                runtime.RECALL_PROVIDER_ID: ("memory.recall", RiskClass.HIGH),
                runtime.REVECTORIZE_PROVIDER_ID: ("memory.revectorize", RiskClass.HIGH),
                runtime.ITEMS_QUERY_PROVIDER_ID: ("memory.items.query", RiskClass.HIGH),
                runtime.ITEM_FORGET_PROVIDER_ID: ("memory.item.forget", RiskClass.HIGH),
            },
        )
        self.assertEqual(len(context.provider_handlers), 5)
        self.assertTrue(
            all(reference.accepts_context for reference in context.provider_handlers)
        )
        claims = {
            claim.provider_id: (claim.contract_id, claim.contract_digest)
            for claim in context.provider_contract_claims
        }
        self.assertEqual(
            claims,
            {
                runtime.OBSERVE_PROVIDER_ID: ("memory.observe.v1", _OBSERVE_DIGEST),
                runtime.RECALL_PROVIDER_ID: ("memory.recall.v1", _RECALL_DIGEST),
                runtime.REVECTORIZE_PROVIDER_ID: (
                    "memory.revectorize.v1",
                    _REVECTORIZE_DIGEST,
                ),
                runtime.ITEMS_QUERY_PROVIDER_ID: (
                    "memory.items.query.v1",
                    _ITEMS_QUERY_DIGEST,
                ),
                runtime.ITEM_FORGET_PROVIDER_ID: (
                    "memory.item.forget.v1",
                    _ITEM_FORGET_DIGEST,
                ),
            },
        )
        self.assertEqual(
            tuple(
                (resolver.provider_id, resolver.capability_name)
                for resolver in context.memory_active_generation_pin_resolvers
            ),
            (
                (runtime.OBSERVE_PROVIDER_ID, "memory.observe"),
                (runtime.RECALL_PROVIDER_ID, "memory.recall"),
                (runtime.REVECTORIZE_PROVIDER_ID, "memory.revectorize"),
            ),
        )

    def test_revectorization_handler_delegates_to_plugin_strategy(self) -> None:
        request = object()
        context = object()
        expected = {"schema_version": 1, "outcome": "activated"}
        with patch.object(runtime, "revectorize", return_value=expected) as delegated:
            self.assertEqual(runtime.handle_revectorize(request, context), expected)
        delegated.assert_called_once_with(request, context)

    def test_runtime_has_no_core_provider_storage_network_or_hashing_imports(
        self,
    ) -> None:
        allowed_roots = {
            "__future__",
            "base64",
            "binascii",
            "collections",
            "dataclasses",
            "json",
            "math",
            "struct",
            "typing",
            "uuid",
        }
        selected_storage_interfaces = {
            "branespace.plugin_api.memory.corpus_v1",
            "branespace.plugin_api.memory.management_v1",
            "branespace.plugin_api.memory.rebuild_v1",
        }
        imported_roots: set[str] = set()
        for relative_path in self.manifest.runtime_artifacts:
            path = _ROOT / relative_path
            if path.suffix != ".py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported_roots.update(
                        alias.name.partition(".")[0] for alias in node.names
                    )
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    if (node.module or "").startswith("branespace."):
                        self.assertIn(node.module, selected_storage_interfaces)
                    else:
                        imported_roots.add((node.module or "").partition(".")[0])
        self.assertTrue(imported_roots <= allowed_roots, imported_roots - allowed_roots)

    def test_runtime_has_no_private_schema_or_raw_storage_calls(self):
        self.assertEqual(list(_ROOT.glob("migrations/*.sql")), [])
        for relative_path in self.manifest.runtime_artifacts:
            path = _ROOT / relative_path
            if path.suffix != ".py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    self.assertNotIn(
                        node.func.attr,
                        {"execute", "executemany", "executescript", "query", "scalar"},
                        (relative_path, node.lineno),
                    )
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    normalized = " ".join(node.value.upper().split())
                    self.assertFalse(
                        normalized.startswith(
                            (
                                "SELECT ",
                                "INSERT ",
                                "UPDATE ",
                                "DELETE FROM ",
                                "CREATE TABLE ",
                                "ALTER TABLE ",
                            )
                        ),
                        (relative_path, node.lineno),
                    )
