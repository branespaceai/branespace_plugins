from __future__ import annotations

import ast
import json
import os
import sqlite3
import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_CORE_ROOT_VALUE = os.environ.get("BRANESPACE_CORE_ROOT")
if _CORE_ROOT_VALUE is not None:
    _CORE_ROOT = Path(_CORE_ROOT_VALUE).expanduser().resolve(strict=True)
    if str(_CORE_ROOT) not in sys.path:
        sys.path.insert(0, str(_CORE_ROOT))

from memory_runtime import runtime  # noqa: E402

from branespace.app.services.plugin_runtime.commands import RuntimeRegistrationContext  # noqa: E402
from branespace.kernel.domain.permissions import RiskClass  # noqa: E402
from branespace.kernel.domain.plugins import PluginManifest  # noqa: E402

_MANIFEST_PATH = _ROOT / "plugin.json"
_MIGRATION_PATH = _ROOT / "migrations" / "001_memory.sql"

_OBSERVE_DIGEST = (
    "sha256:2f1a14b811a5c8f20643c658260d7e383e6a9bd21eeb0541a28bb0aa0fd741b5"
)
_RECALL_DIGEST = (
    "sha256:0d88def57056d52f3c71d3534054882422849303cd2be73d9bfab4299a163ba9"
)
_REVECTORIZE_DIGEST = (
    "sha256:10a230850fc18d55f2ffb085134d9ab51ffb21d8e0de3ed01b110a7fa92dbbb9"
)
_MODEL_INFER_DIGEST = (
    "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
)
_MODEL_EMBED_DIGEST = (
    "sha256:1d47e3947e2c1b0e077af3d49fd68eb038c8cfccf9ec02b948c89a9776a1cc33"
)


class LocalVectorMemoryContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.manifest = PluginManifest.from_source_mapping(self.source)

    def test_manifest_declares_exact_memory_and_model_contracts(self) -> None:
        self.assertEqual(self.manifest.id, runtime.PLUGIN_ID)
        self.assertEqual(
            self.manifest.entrypoints["python"], "memory_runtime.runtime:register"
        )
        self.assertEqual(
            self.manifest.runtime_artifacts,
            (
                "memory_runtime/__init__.py",
                "memory_runtime/runtime.py",
                "memory_runtime/strategy.py",
            ),
        )
        self.assertEqual(self.manifest.migrations, ("migrations/001_memory.sql",))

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
            },
        )
        self.assertEqual(
            self.manifest.capabilities.requires,
            ("model.infer", "model.embed"),
        )
        requirements = {
            requirement.name: requirement.accepts[0].contract_digest
            for requirement in self.manifest.capabilities.contract_requirements
        }
        self.assertEqual(
            requirements,
            {
                "model.infer": _MODEL_INFER_DIGEST,
                "model.embed": _MODEL_EMBED_DIGEST,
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

    def test_runtime_registers_three_exact_handlers_and_two_pin_resolvers(self) -> None:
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
            },
        )
        self.assertEqual(len(context.provider_handlers), 3)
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
            ),
        )

    def test_revectorization_placeholder_is_fixed_and_context_blind(self) -> None:
        class Hostile:
            def __getattribute__(self, _name: str) -> object:
                raise AssertionError("placeholder inspected semantic context")

        with self.assertRaisesRegex(
            runtime.LocalVectorMemoryRevectorizationUnavailable,
            "^local vector Memory revectorization is unavailable$",
        ):
            runtime.handle_revectorize(Hostile(), Hostile())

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
        imported_roots: set[str] = set()
        for relative_path in self.manifest.runtime_artifacts:
            path = _ROOT / relative_path
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported_roots.update(
                        alias.name.partition(".")[0] for alias in node.names
                    )
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    imported_roots.add((node.module or "").partition(".")[0])
        self.assertTrue(imported_roots <= allowed_roots, imported_roots - allowed_roots)

    def test_private_migration_applies_cleanly_to_independent_databases(self) -> None:
        migration = _MIGRATION_PATH.read_text(encoding="utf-8")
        connections = [sqlite3.connect(":memory:") for _ in range(2)]
        try:
            for connection in connections:
                connection.execute("PRAGMA foreign_keys = ON")
                connection.executescript(migration)
                self.assertEqual(
                    connection.execute("PRAGMA integrity_check").fetchone(), ("ok",)
                )
                self.assertEqual(
                    connection.execute("PRAGMA foreign_key_check").fetchall(), []
                )
            connections[0].execute(
                """
                INSERT INTO memory_observations (
                    observation_id, memory_scope_id, operation_binding_digest,
                    causal_exclusion_id, status, disposition, generation_pin,
                    proposition_count
                ) VALUES (?, ?, ?, ?, 'reserved', NULL, NULL, 0)
                """,
                (
                    "tests.observation",
                    "tests.scope",
                    "sha256:" + ("a" * 64),
                    "tests.causal",
                ),
            )
            self.assertEqual(
                connections[0]
                .execute("SELECT COUNT(*) FROM memory_observations")
                .fetchone(),
                (1,),
            )
            self.assertEqual(
                connections[1]
                .execute("SELECT COUNT(*) FROM memory_observations")
                .fetchone(),
                (0,),
            )
        finally:
            for connection in connections:
                connection.close()


if __name__ == "__main__":
    unittest.main()
