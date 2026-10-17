from __future__ import annotations

import ast
import json
import os
import sqlite3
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
from branespace.data_layer.sqlite.extensions.plugins.migrations import (  # noqa: E402
    PluginMigration,
    plugin_migration_authorizer,
    split_plugin_sql_statements,
)
from branespace.kernel.domain.extensions.plugins import PluginManifest  # noqa: E402
from branespace.kernel.domain.governance.permissions import RiskClass  # noqa: E402

from memory_runtime import runtime  # noqa: E402

_MANIFEST_PATH = _ROOT / "plugin.json"
_MIGRATION_PATHS = (
    _ROOT / "migrations" / "001_memory.sql",
    _ROOT / "migrations" / "002_revectorization_invariants.sql",
    _ROOT / "migrations" / "003_memory_manager.sql",
)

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


def _seed_legacy_revectorization(
    connection: sqlite3.Connection,
    *,
    memory_scope_id: str,
    action_id: str,
    core_job_id: str,
    checkpoint_mutation_sequence: int = 0,
    last_memory_id: object | None = None,
    proposition_count: int = 1,
) -> tuple[str, str, str]:
    observation_id = f"{memory_scope_id}.observation"
    source_pin = f"{memory_scope_id}.source"
    target_pin = f"{memory_scope_id}.target"
    target_settings_revision = f"{memory_scope_id}.settings.target"
    connection.execute(
        """
        INSERT INTO memory_observations (
            observation_id, memory_scope_id, operation_binding_digest,
            causal_exclusion_id, status, disposition, generation_pin,
            proposition_count
        ) VALUES (?, ?, ?, ?, 'completed', 'retained', ?, ?)
        """,
        (
            observation_id,
            memory_scope_id,
            "sha256:" + ("a" * 64),
            f"{memory_scope_id}.causal",
            source_pin,
            proposition_count,
        ),
    )
    generation_sql = """
        INSERT INTO memory_generations (
            generation_pin, memory_scope_id, state,
            embedding_provider_id, embedding_provider_plugin_id,
            embedding_provider_artifact_digest, embedding_model_id,
            embedding_revision_kind, embedding_revision_id,
            vector_space_schema_id, vector_space_digest, dimensions,
            query_preprocessing_id, document_preprocessing_id,
            encoding, normalization, distance_metric,
            desired_settings_revision, created_observation_id,
            created_action_id
        ) VALUES (?, ?, ?, 'legacy.embed', 'legacy.plugin', ?,
                  'legacy.model', 'immutable', ?,
                  'model.embed.vector_space.v1', ?, 3, 'query.v1',
                  'document.v1', 'base64-f32le', 'none', 'cosine', ?, ?, ?)
    """
    connection.execute(
        generation_sql,
        (
            source_pin,
            memory_scope_id,
            "active",
            "sha256:" + ("b" * 64),
            "weights.source",
            "sha256:" + ("c" * 64),
            f"{memory_scope_id}.settings.source",
            observation_id,
            None,
        ),
    )
    connection.execute(
        generation_sql,
        (
            target_pin,
            memory_scope_id,
            "building",
            "sha256:" + ("d" * 64),
            "weights.target",
            "sha256:" + ("e" * 64),
            target_settings_revision,
            None,
            action_id,
        ),
    )
    connection.execute(
        """
        INSERT INTO memory_revectorizations (
            action_id, core_job_id, memory_scope_id,
            source_generation_pin, target_generation_pin,
            desired_settings_revision, state, source_high_water,
            checkpoint_mutation_sequence, last_memory_id,
            promotion_high_water
        ) VALUES (?, ?, ?, ?, ?, ?, 'building', ?, ?, ?, NULL)
        """,
        (
            action_id,
            core_job_id,
            memory_scope_id,
            source_pin,
            target_pin,
            target_settings_revision,
            checkpoint_mutation_sequence,
            checkpoint_mutation_sequence,
            last_memory_id,
        ),
    )
    return observation_id, source_pin, target_pin


def _apply_second_migration_under_host_authorizer(
    connection: sqlite3.Connection,
) -> None:
    migration = PluginMigration(
        migration_path="migrations/002_revectorization_invariants.sql",
        sql=_MIGRATION_PATHS[1].read_text(encoding="utf-8"),
    )
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.set_authorizer(plugin_migration_authorizer)
        try:
            for statement in split_plugin_sql_statements(migration):
                connection.execute(statement)
        finally:
            connection.set_authorizer(None)
        connection.execute("COMMIT")
    except BaseException:
        connection.set_authorizer(None)
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


def _apply_third_migration_under_host_authorizer(
    connection: sqlite3.Connection,
) -> None:
    migration = PluginMigration(
        migration_path="migrations/003_memory_manager.sql",
        sql=_MIGRATION_PATHS[2].read_text(encoding="utf-8"),
    )
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.set_authorizer(plugin_migration_authorizer)
        try:
            for statement in split_plugin_sql_statements(migration):
                connection.execute(statement)
        finally:
            connection.set_authorizer(None)
        connection.execute("COMMIT")
    except BaseException:
        connection.set_authorizer(None)
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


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

    def test_revectorization_handler_delegates_to_private_strategy(self) -> None:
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

    def test_private_migration_applies_cleanly_to_independent_databases(self) -> None:
        connections = [
            sqlite3.connect(":memory:", isolation_level=None) for _ in range(2)
        ]
        try:
            for connection in connections:
                connection.execute("PRAGMA foreign_keys = ON")
                for migration in _MIGRATION_PATHS:
                    connection.executescript(migration.read_text(encoding="utf-8"))
                self.assertEqual(
                    connection.execute("PRAGMA integrity_check").fetchone(), ("ok",)
                )
                self.assertEqual(
                    connection.execute("PRAGMA foreign_key_check").fetchall(), []
                )
                self.assertEqual(
                    {
                        row[0]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'trigger'"
                        ).fetchall()
                    },
                    set(),
                )
                action_sql = connection.execute(
                    """
                    SELECT sql FROM sqlite_master
                    WHERE type = 'table' AND name = 'memory_revectorizations'
                    """
                ).fetchone()[0]
                self.assertIn("action_id = core_job_id", action_sql)
                self.assertEqual(
                    action_sql.count(
                        "REFERENCES memory_revectorization_invariant_values (accepted)"
                    ),
                    2,
                )
                self.assertIn(
                    "REFERENCES memory_revisions (revectorization_cursor_key)",
                    action_sql,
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
            connections[0].execute("BEGIN IMMEDIATE")
            _seed_legacy_revectorization(
                connections[0],
                memory_scope_id="tests.identity.guard.scope",
                action_id="tests.identity.action",
                core_job_id="tests.identity.job",
            )
            with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
                connections[0].execute("COMMIT")
            connections[0].execute("ROLLBACK")

            connections[0].execute("BEGIN IMMEDIATE")
            _seed_legacy_revectorization(
                connections[0],
                memory_scope_id="tests.cursor.guard.scope",
                action_id="tests.cursor.job",
                core_job_id="tests.cursor.job",
                checkpoint_mutation_sequence=1,
            )
            with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
                connections[0].execute("COMMIT")
            connections[0].execute("ROLLBACK")
        finally:
            for connection in connections:
                connection.close()

    def test_second_migration_normalizes_legacy_action_identity_atomically(
        self,
    ) -> None:
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.executescript(_MIGRATION_PATHS[0].read_text(encoding="utf-8"))
            connection.execute("BEGIN IMMEDIATE")
            _seed_legacy_revectorization(
                connection,
                memory_scope_id="legacy.scope.one",
                action_id="legacy.action",
                core_job_id="legacy.job",
            )
            _seed_legacy_revectorization(
                connection,
                memory_scope_id="legacy.scope.two",
                action_id="legacy.job",
                core_job_id="legacy.job.2",
            )
            connection.execute("COMMIT")

            _apply_second_migration_under_host_authorizer(connection)

            self.assertEqual(
                connection.execute(
                    """
                    SELECT action_id, core_job_id, memory_scope_id
                    FROM memory_revectorizations
                    ORDER BY action_id
                    """
                ).fetchall(),
                [
                    ("legacy.job", "legacy.job", "legacy.scope.one"),
                    ("legacy.job.2", "legacy.job.2", "legacy.scope.two"),
                ],
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT memory_scope_id, created_action_id
                    FROM memory_generations
                    WHERE created_action_id IS NOT NULL
                    ORDER BY memory_scope_id
                    """
                ).fetchall(),
                [
                    ("legacy.scope.one", "legacy.job"),
                    ("legacy.scope.two", "legacy.job.2"),
                ],
            )
            self.assertEqual(
                connection.execute("PRAGMA foreign_key_check").fetchall(), []
            )
            self.assertIsNone(
                connection.execute(
                    """
                    SELECT 1 FROM sqlite_master
                    WHERE type = 'table'
                      AND name = 'memory_revectorization_identity_migration'
                    """
                ).fetchone()
            )
        finally:
            connection.close()

    def test_third_migration_keeps_existing_memories_active_and_is_authorized(
        self,
    ) -> None:
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.executescript(_MIGRATION_PATHS[0].read_text(encoding="utf-8"))
            _apply_second_migration_under_host_authorizer(connection)
            connection.execute("BEGIN IMMEDIATE")
            observation_id, source_pin, _target_pin = _seed_legacy_revectorization(
                connection,
                memory_scope_id="legacy.manager.scope",
                action_id="legacy.manager.job",
                core_job_id="legacy.manager.job",
            )
            mutation_sequence = connection.execute(
                """
                INSERT INTO memory_mutations (
                    memory_scope_id, observation_id, mutation_kind, generation_pin
                ) VALUES (?, ?, 'observation_retained', ?)
                """,
                ("legacy.manager.scope", observation_id, source_pin),
            ).lastrowid
            connection.execute(
                """
                INSERT INTO memories (memory_id, memory_scope_id, current_revision)
                VALUES ('legacy.manager.memory', 'legacy.manager.scope', 1)
                """
            )
            connection.execute(
                """
                INSERT INTO memory_revisions (
                    memory_scope_id, memory_id, revision,
                    created_observation_id, proposition_ordinal,
                    causal_exclusion_id, proposition_text, mutation_sequence
                ) VALUES (
                    'legacy.manager.scope', 'legacy.manager.memory', 1,
                    ?, 0, 'legacy.manager.scope.causal',
                    'Legacy manager proposition.', ?
                )
                """,
                (observation_id, mutation_sequence),
            )
            connection.execute("COMMIT")

            _apply_third_migration_under_host_authorizer(connection)

            self.assertEqual(
                connection.execute(
                    """
                    SELECT revision.memory_id
                    FROM memories AS memory
                    JOIN memory_revisions AS revision
                      ON revision.memory_scope_id = memory.memory_scope_id
                     AND revision.memory_id = memory.memory_id
                     AND revision.revision = memory.current_revision
                    LEFT JOIN memory_item_tombstones AS tombstone
                      ON tombstone.memory_scope_id = revision.memory_scope_id
                     AND tombstone.memory_id = revision.memory_id
                    WHERE tombstone.memory_id IS NULL
                    """
                ).fetchall(),
                [("legacy.manager.memory",)],
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM memory_item_tombstones"
                ).fetchone(),
                (0,),
            )
            self.assertIsNotNone(
                connection.execute(
                    """
                    SELECT 1 FROM sqlite_master
                    WHERE type = 'index'
                      AND name = 'memory_revisions_manager_order'
                    """
                ).fetchone()
            )
            self.assertEqual(
                connection.execute("PRAGMA foreign_key_check").fetchall(), []
            )
        finally:
            connection.close()

    def test_second_migration_preserves_valid_nonzero_legacy_cursor(self) -> None:
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.executescript(_MIGRATION_PATHS[0].read_text(encoding="utf-8"))
            connection.execute("BEGIN IMMEDIATE")
            observation_id, source_pin, target_pin = _seed_legacy_revectorization(
                connection,
                memory_scope_id="legacy.valid.cursor.scope",
                action_id="legacy.valid.cursor.action",
                core_job_id="legacy.valid.cursor.job",
                checkpoint_mutation_sequence=1,
                last_memory_id="legacy.valid.cursor.memory",
            )
            connection.execute(
                """
                INSERT INTO memory_mutations (
                    mutation_sequence, memory_scope_id, observation_id,
                    mutation_kind, generation_pin
                ) VALUES (1, 'legacy.valid.cursor.scope', ?,
                          'observation_retained', ?)
                """,
                (observation_id, source_pin),
            )
            connection.execute(
                """
                INSERT INTO memories (memory_id, memory_scope_id, current_revision)
                VALUES ('legacy.valid.cursor.memory',
                        'legacy.valid.cursor.scope', 1)
                """
            )
            connection.execute(
                """
                INSERT INTO memory_revisions (
                    memory_scope_id, memory_id, revision,
                    created_observation_id, proposition_ordinal,
                    causal_exclusion_id, proposition_text,
                    mutation_sequence
                ) VALUES (
                    'legacy.valid.cursor.scope',
                    'legacy.valid.cursor.memory', 1, ?, 0,
                    'legacy.valid.cursor.scope.causal',
                    'Valid legacy proposition.', 1
                )
                """,
                (observation_id,),
            )
            connection.execute(
                """
                INSERT INTO memory_vectors (
                    memory_scope_id, generation_pin, memory_id,
                    memory_revision, vector_space_digest, dimensions,
                    vector_data
                ) VALUES (
                    'legacy.valid.cursor.scope', ?,
                    'legacy.valid.cursor.memory', 1, ?, 3, ?
                )
                """,
                (target_pin, "sha256:" + ("e" * 64), bytes(12)),
            )
            connection.execute("COMMIT")

            _apply_second_migration_under_host_authorizer(connection)

            self.assertEqual(
                connection.execute(
                    """
                    SELECT action_id, core_job_id,
                           checkpoint_mutation_sequence, last_memory_id
                    FROM memory_revectorizations
                    """
                ).fetchone(),
                (
                    "legacy.valid.cursor.job",
                    "legacy.valid.cursor.job",
                    1,
                    "legacy.valid.cursor.memory",
                ),
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT created_action_id
                    FROM memory_generations
                    WHERE generation_pin = ?
                    """,
                    (target_pin,),
                ).fetchone(),
                ("legacy.valid.cursor.job",),
            )
            self.assertEqual(
                connection.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )
            self.assertEqual(
                connection.execute("PRAGMA integrity_check").fetchone(),
                ("ok",),
            )
        finally:
            connection.close()

    def test_second_migration_rejects_ambiguous_sequence_only_cursor(self) -> None:
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.executescript(_MIGRATION_PATHS[0].read_text(encoding="utf-8"))
            connection.execute("BEGIN IMMEDIATE")
            observation_id, source_pin, target_pin = _seed_legacy_revectorization(
                connection,
                memory_scope_id="legacy.ambiguous.scope",
                action_id="legacy.ambiguous.action",
                core_job_id="legacy.ambiguous.job",
                checkpoint_mutation_sequence=1,
                proposition_count=2,
            )
            connection.execute(
                """
                INSERT INTO memory_mutations (
                    mutation_sequence, memory_scope_id, observation_id,
                    mutation_kind, generation_pin
                ) VALUES (1, 'legacy.ambiguous.scope', ?,
                          'observation_retained', ?)
                """,
                (observation_id, source_pin),
            )
            for ordinal, memory_id in enumerate(
                ("legacy.ambiguous.memory.a", "legacy.ambiguous.memory.b")
            ):
                connection.execute(
                    """
                    INSERT INTO memories (memory_id, memory_scope_id, current_revision)
                    VALUES (?, 'legacy.ambiguous.scope', 1)
                    """,
                    (memory_id,),
                )
                connection.execute(
                    """
                    INSERT INTO memory_revisions (
                        memory_scope_id, memory_id, revision,
                        created_observation_id, proposition_ordinal,
                        causal_exclusion_id, proposition_text,
                        mutation_sequence
                    ) VALUES (
                        'legacy.ambiguous.scope', ?, 1, ?, ?,
                        'legacy.ambiguous.scope.causal', ?, 1
                    )
                    """,
                    (memory_id, observation_id, ordinal, f"Proposition {ordinal}."),
                )
            connection.execute(
                """
                INSERT INTO memory_vectors (
                    memory_scope_id, generation_pin, memory_id,
                    memory_revision, vector_space_digest, dimensions,
                    vector_data
                ) VALUES (
                    'legacy.ambiguous.scope', ?,
                    'legacy.ambiguous.memory.a', 1, ?, 3, ?
                )
                """,
                (target_pin, "sha256:" + ("e" * 64), bytes(12)),
            )
            connection.execute("COMMIT")

            with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
                _apply_second_migration_under_host_authorizer(connection)

            self.assertEqual(
                connection.execute(
                    """
                    SELECT action_id, core_job_id,
                           checkpoint_mutation_sequence, last_memory_id
                    FROM memory_revectorizations
                    """
                ).fetchone(),
                ("legacy.ambiguous.action", "legacy.ambiguous.job", 1, None),
            )
            self.assertNotIn(
                "checkpoint_cursor_guard",
                {
                    row[1]
                    for row in connection.execute(
                        "PRAGMA table_xinfo(memory_revectorizations)"
                    ).fetchall()
                },
            )
        finally:
            connection.close()

    def test_second_migration_rejects_other_invalid_legacy_cursors_atomically(
        self,
    ) -> None:
        cases = (
            ("zero_with_id", 0, "legacy.cursor.memory"),
            ("nonzero_empty", 1, ""),
            ("nonzero_non_text", 1, sqlite3.Binary(b"legacy.cursor.memory")),
            ("nonzero_orphan", 1, "legacy.cursor.missing"),
        )
        for label, checkpoint_sequence, last_memory_id in cases:
            with self.subTest(label=label):
                connection = sqlite3.connect(":memory:", isolation_level=None)
                connection.execute("PRAGMA foreign_keys = ON")
                try:
                    connection.executescript(
                        _MIGRATION_PATHS[0].read_text(encoding="utf-8")
                    )
                    connection.execute("BEGIN IMMEDIATE")
                    _seed_legacy_revectorization(
                        connection,
                        memory_scope_id=f"legacy.cursor.{label}.scope",
                        action_id=f"legacy.cursor.{label}.action",
                        core_job_id=f"legacy.cursor.{label}.job",
                        checkpoint_mutation_sequence=checkpoint_sequence,
                        last_memory_id=last_memory_id,
                    )
                    connection.execute("COMMIT")
                    self.assertEqual(
                        connection.execute("PRAGMA foreign_key_check").fetchall(),
                        [],
                    )

                    with self.assertRaisesRegex(
                        sqlite3.IntegrityError,
                        "FOREIGN KEY",
                    ):
                        _apply_second_migration_under_host_authorizer(connection)

                    self.assertEqual(
                        connection.execute(
                            """
                            SELECT action_id, core_job_id,
                                   checkpoint_mutation_sequence, last_memory_id
                            FROM memory_revectorizations
                            """
                        ).fetchone(),
                        (
                            f"legacy.cursor.{label}.action",
                            f"legacy.cursor.{label}.job",
                            checkpoint_sequence,
                            last_memory_id,
                        ),
                    )
                    self.assertNotIn(
                        "checkpoint_cursor_guard",
                        {
                            row[1]
                            for row in connection.execute(
                                "PRAGMA table_xinfo(memory_revectorizations)"
                            ).fetchall()
                        },
                    )
                    self.assertEqual(
                        connection.execute("PRAGMA foreign_key_check").fetchall(),
                        [],
                    )
                finally:
                    connection.close()


if __name__ == "__main__":
    unittest.main()
