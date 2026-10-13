from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType
from unittest.mock import patch

from branespace.app.services.relevance.maintenance.contracts import (
    RELEVANCE_HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
    RELEVANCE_HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
    RELEVANCE_HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
)
from branespace.app.services.relevance.maintenance.worker_protocol import (
    RelevanceHostProjectionWorkerRequest,
)
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.relevance.host_projection_jobs import (
    RelevanceHostProjectionRankingDescriptor,
)
from support import (
    ROOT,
    ProviderDatabase,
    WorkerContext,
    brane_reference,
    projection_item,
    ranking_descriptor,
    run_worker,
    tombstone_for,
    worker_request,
)

from relevance_local_vector.constants import (
    HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
    HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
    HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
    MAX_MAINTENANCE_ITEMS,
    MAX_MAINTENANCE_TOMBSTONES,
    PLUGIN_ID,
    QUERY_AGGREGATION_DIGEST,
    QUERY_PROVIDER_ID,
    RELEVANCE_QUERY_CONTRACT_DIGEST,
)
from relevance_local_vector.maintenance import maintain_host_projection
from relevance_local_vector.planner import plan_host_projection
from relevance_local_vector.query import query_relevance
from relevance_local_vector.ranking import parse_ranking_descriptor
from relevance_local_vector.runtime import register
from relevance_local_vector.validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    normalize_json_value,
)


class _RegistrationContext:
    def __init__(self) -> None:
        self.providers: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []
        self.routes: list[dict[str, object]] = []
        self.planners: list[dict[str, object]] = []
        self.workers: list[dict[str, object]] = []

    def provide_capability(self, **kwargs) -> None:
        self.providers.append(kwargs)

    def declare_provider_contract(self, **kwargs) -> None:
        self.contracts.append(kwargs)

    def declare_relevance_provider_runtime(self, **kwargs) -> None:
        self.routes.append(kwargs)

    def declare_relevance_host_projection_worker(self, **kwargs) -> None:
        self.workers.append(kwargs)

    def declare_relevance_host_projection_planner(self, **kwargs) -> None:
        self.planners.append(kwargs)


class ContractAndRegistrationTests(unittest.TestCase):
    def test_host_json_normalization_preserves_plain_payload_digest(self) -> None:
        plain = {"nested": {"items": [{"enabled": True, "score": 0.5}, None]}}
        frozen = MappingProxyType(
            {
                "nested": MappingProxyType(
                    {
                        "items": (
                            MappingProxyType({"enabled": True, "score": 0.5}),
                            None,
                        )
                    }
                )
            }
        )

        normalized = normalize_json_value(frozen)

        self.assertEqual(normalized, plain)
        self.assertIs(type(normalized), dict)
        self.assertIs(type(normalized["nested"]), dict)
        self.assertIs(type(normalized["nested"]["items"]), list)
        self.assertEqual(canonical_digest(normalized), canonical_digest(plain))
        self.assertEqual(
            canonical_digest(normalize_json_value(plain)),
            canonical_digest(plain),
        )

    def test_host_json_normalization_rejects_cycles_size_depth_and_non_json_values(self) -> None:
        cycle: list[object] = []
        cycle.append(cycle)
        too_deep: object = None
        for _ in range(33):
            too_deep = [too_deep]

        for value in (
            cycle,
            too_deep,
            [None] * 65_536,
            {"unsupported": object()},
            {1: "non-string key"},
            {"not_finite": float("inf")},
        ):
            with (
                self.subTest(value_type=type(value).__name__),
                self.assertRaises(LocalVectorRelevanceError),
            ):
                normalize_json_value(value)

    def test_host_json_normalization_accepts_maximum_worker_shape(self) -> None:
        items = [
            projection_item(stable=index + 1, version=index + 1_001, text=f"item {index}")
            for index in range(MAX_MAINTENANCE_ITEMS)
        ]
        for item_index, item in enumerate(items):
            item["source_lineage"] = [
                {
                    "relation_type_id": f"crm.link{link_index}.v1",
                    "source": brane_reference(
                        10_000 + item_index * 8 + link_index,
                        20_000 + item_index * 8 + link_index,
                    ),
                }
                for link_index in range(8)
            ]
        tombstones = [
            tombstone_for(
                projection_item(
                    stable=30_000 + index,
                    version=40_000 + index,
                    text="tombstone",
                )
            )
            for index in range(MAX_MAINTENANCE_TOMBSTONES)
        ]
        plain = worker_request(
            operation=93,
            operation_kind="apply",
            items=items,
            tombstones=tombstones,
        ).payload
        frozen = RelevanceHostProjectionWorkerRequest(plain)

        self.assertEqual(normalize_json_value(frozen.payload), plain)

    def test_actual_core_frozen_worker_request_executes_and_recovers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = ProviderDatabase(Path(directory) / "provider.sqlite3")
            item = projection_item(stable=90, version=91, text="host frozen request")
            context = WorkerContext(
                database,
                document_vectors={"host frozen request": (1.0, 0.0, 0.0)},
            )
            try:
                execute = RelevanceHostProjectionWorkerRequest(
                    worker_request(
                        operation=92,
                        operation_kind="apply",
                        items=[item],
                    ).payload
                )
                self.assertIs(type(execute.payload["ranking_descriptor"]), MappingProxyType)

                receipt = run_worker(execute, context)
                recovery = RelevanceHostProjectionWorkerRequest(
                    worker_request(
                        operation=92,
                        operation_kind="apply",
                        phase="recover_receipt",
                    ).payload
                )

                self.assertEqual(run_worker(recovery, context), receipt)
                self.assertEqual(context.embedding_calls, [("host frozen request",)])
            finally:
                database.close()

    def test_core_worker_and_ranking_protocols_match_exactly(self) -> None:
        self.assertEqual(
            HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
            RELEVANCE_HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
        )
        self.assertEqual(
            HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
            RELEVANCE_HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
        )
        self.assertEqual(
            HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
            RELEVANCE_HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
        )
        request = worker_request(operation=90, operation_kind="apply")
        self.assertEqual(
            RelevanceHostProjectionWorkerRequest(request.payload).payload,
            request.payload,
        )
        ranking_payload = ranking_descriptor(index_generation=1)
        core_ranking = RelevanceHostProjectionRankingDescriptor.from_payload(ranking_payload)
        provider_ranking = parse_ranking_descriptor(ranking_payload)
        self.assertEqual(
            core_ranking.projection_space_digest,
            provider_ranking.projection_space_digest,
        )

    def test_query_aggregation_identity_describes_versioned_hybrid_cosine(self):
        self.assertEqual(
            QUERY_AGGREGATION_DIGEST,
            canonical_digest(
                {
                    "digest_protocol": "branespace.relevance_hybrid_query_digest.v1",
                    "aggregation_id": "relevance.local_vector.whole_focus_hybrid.v1",
                    "lexical_recipe": "unicode_words_bigrams_tfidf_passage_cosine.v1",
                    "semantic": "whole_focus_max_cosine_f32",
                    "weights": {"lexical": 70, "semantic": 30},
                    "idf": "smooth_parent_document_frequency",
                    "tf": "one_plus_log",
                    "bigram_weight": 2,
                    "passages": [[2, 1], [8, 4], [32, 16]],
                    "max_passages_per_message": 4096,
                    "max_document_features": 2048,
                    "stopword_only_focus": "zero_if_informative_focus_exists",
                    "anchor_ties": "ascending_target_key",
                }
            ),
        )

    def test_manifest_is_core_valid_and_has_no_public_maintenance_capability(self) -> None:
        raw = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        manifest = PluginManifest.from_mapping(raw)

        self.assertEqual(manifest.id, PLUGIN_ID)
        self.assertEqual(
            [(item.name, item.risk_class.value) for item in manifest.capabilities.provides],
            [("relevance.query", "high")],
        )
        self.assertNotIn("relevance.projection.maintain", json.dumps(raw))
        self.assertEqual(
            raw["migrations"],
            [
                "migrations/001_local_vector_relevance.sql",
                "migrations/002_operator_retirement.sql",
                "migrations/003_recovery_journal_indexes.sql",
            ],
        )
        self.assertEqual(
            {
                item["contract_id"]
                for item in raw["capabilities"]["contract_requirements"][0]["accepts"]
            },
            {"model.embed.v1", "model.embed.multimodal.v1"},
        )
        self.assertIn("relevance_local_vector/maintenance_protocol.py", raw["runtime_artifacts"])
        self.assertIn(
            "relevance_local_vector/maintenance_protocol.py",
            raw["provider_runtime_artifacts"][0]["artifact_paths"],
        )
        self.assertIn(
            "migrations/001_local_vector_relevance.sql",
            raw["runtime_artifacts"],
        )
        self.assertEqual(raw["version"], "0.1.9")
        for storage_path in (
            "relevance_local_vector/store/__init__.py",
            "relevance_local_vector/store/journal.py",
            "relevance_local_vector/store/records.py",
        ):
            self.assertIn(storage_path, raw["runtime_artifacts"])
            self.assertIn(storage_path, raw["provider_runtime_artifacts"][0]["artifact_paths"])
        self.assertNotIn("relevance_local_vector/store.py", raw["runtime_artifacts"])
        self.assertIn("relevance_local_vector/planner.py", raw["runtime_artifacts"])
        self.assertIn(
            "migrations/001_local_vector_relevance.sql",
            raw["provider_runtime_artifacts"][0]["artifact_paths"],
        )
        self.assertIn(
            "relevance_local_vector/planner.py",
            raw["provider_runtime_artifacts"][0]["artifact_paths"],
        )

    def test_runtime_registers_private_facets_only_for_supported_core_local_feed(self) -> None:
        context = _RegistrationContext()

        with patch("relevance_local_vector.runtime.require_accelerator_runtime"):
            register(context)

        self.assertEqual(
            context.providers,
            [
                {
                    "provider_id": QUERY_PROVIDER_ID,
                    "capability_name": "relevance.query",
                    "risk_class": "high",
                    "handler": query_relevance,
                }
            ],
        )
        self.assertEqual(context.contracts[0]["contract_digest"], RELEVANCE_QUERY_CONTRACT_DIGEST)
        self.assertEqual(
            [route["authority_kind"] for route in context.routes],
            ["core_local"],
        )
        self.assertTrue(all(route["query_mode"] == "authority_query" for route in context.routes))
        self.assertEqual(
            context.planners,
            [{"provider_id": QUERY_PROVIDER_ID, "handler": plan_host_projection}],
        )
        self.assertEqual(
            context.workers,
            [{"provider_id": QUERY_PROVIDER_ID, "handler": maintain_host_projection}],
        )

    def test_runtime_fails_before_registration_when_accelerator_is_unavailable(self) -> None:
        context = _RegistrationContext()

        with (
            patch(
                "relevance_local_vector.runtime.require_accelerator_runtime",
                side_effect=RuntimeError(
                    "Local Vector Relevance requires a compatible usearch==2.26.2 runtime."
                ),
            ),
            self.assertRaisesRegex(RuntimeError, "usearch==2.26.2"),
        ):
            register(context)

        self.assertEqual(context.providers, [])
        self.assertEqual(context.contracts, [])
        self.assertEqual(context.routes, [])
        self.assertEqual(context.planners, [])
        self.assertEqual(context.workers, [])

    def test_newer_sealed_generation_retires_lower_building_generation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = ProviderDatabase(Path(directory) / "provider.sqlite3")
            context = WorkerContext(database, document_vectors={})
            try:
                run_worker(
                    worker_request(operation=20, operation_kind="apply", index_generation=1),
                    context,
                )
                run_worker(
                    worker_request(operation=21, operation_kind="apply", index_generation=2),
                    context,
                )
                states = database.connection.execute(
                    "SELECT index_generation, state FROM relevance_local_vector_generations "
                    "ORDER BY index_generation"
                ).fetchall()
                self.assertEqual(states, [(1, "abandoned"), (2, "building")])
            finally:
                database.close()

    def test_worker_rejects_unregistered_abandon_operation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = ProviderDatabase(Path(directory) / "provider.sqlite3")
            context = WorkerContext(database, document_vectors={})
            try:
                request = worker_request(operation=30, operation_kind="finalize")
                request.payload["operation_kind"] = "abandon"
                with self.assertRaises(LocalVectorRelevanceError):
                    run_worker(request, context)
            finally:
                database.close()


if __name__ == "__main__":
    unittest.main()
