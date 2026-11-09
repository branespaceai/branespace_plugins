from __future__ import annotations

import unittest
from dataclasses import replace
from types import SimpleNamespace

from branespace.app.services.relevance.maintenance.planner_protocol import (
    RelevanceHostProjectionEmbeddingTarget,
    RelevanceHostProjectionPlannerPhase,
    RelevanceHostProjectionPlannerRequest,
    RelevanceHostProjectionPlannerResponse,
    RelevanceHostProjectionPlannerValidationError,
    RelevanceHostProjectionRankingIncompatible,
)
from support import SOURCE_AUTHORITY_ID, SOURCE_PLUGIN_ID, digest, vector_space

from relevance_local_vector.constants import (
    EXACT_ALGORITHM_ID,
    EXACT_SCAN_LIMIT,
    HOST_PROJECTION_PLANNER_FACET_ID,
    MAX_INDEX_ITEMS,
    NATIVE_IVF_ALGORITHM_ID,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
)
from relevance_local_vector.planner import plan_host_projection
from relevance_local_vector.validation import LocalVectorRelevanceError, canonical_digest


def _target(
    *,
    manifest: str = "1",
    runtime: str = "2",
    artifact: str = "a",
    model_id: str = "tests.embedding.model",
) -> RelevanceHostProjectionEmbeddingTarget:
    return RelevanceHostProjectionEmbeddingTarget(
        provider_id="tests.embedding.provider",
        provider_plugin_id="tests.embedding.plugin",
        provider_plugin_version="1.0.0",
        provider_manifest_digest=digest(manifest),
        provider_runtime_artifact_revision=digest(runtime),
        provider_artifact_digest=digest(artifact),
        model_id=model_id,
    )


def _common(*, generation: int = 7) -> dict[str, object]:
    settings = {
        "embedding_target": {
            "provider_id": "tests.embedding.provider",
            "model_id": "tests.embedding.model",
        }
    }
    return {
        "operation_route_digest": digest("3"),
        "maintenance_route_digest": digest("4"),
        "generation": generation,
        "source_plugin_id": SOURCE_PLUGIN_ID,
        "source_authority_id": SOURCE_AUTHORITY_ID,
        "source_corpus_id": "kernel.domain_records",
        "semantic_facet_set_digest": digest("5"),
        "provider_id": QUERY_PROVIDER_ID,
        "provider_plugin_id": PLUGIN_ID,
        "provider_plugin_version": "0.1.0",
        "activated_manifest_digest": digest("6"),
        "runtime_artifact_revision": digest("7"),
        "provider_artifact_digest": digest("8"),
        "route_support_digest": digest("9"),
        "settings_revision": "settings-v1",
        "settings_digest": canonical_digest(settings),
        "validated_settings": settings,
    }


def _select_request(
    *targets: RelevanceHostProjectionEmbeddingTarget,
) -> RelevanceHostProjectionPlannerRequest:
    eligible = tuple(sorted(targets or (_target(),), key=lambda target: target.digest))
    return RelevanceHostProjectionPlannerRequest(
        phase=RelevanceHostProjectionPlannerPhase.SELECT_EMBEDDING_TARGET,
        eligible_embedding_targets=eligible,
        **_common(),
    )


def _ranking_request(
    *,
    phase: RelevanceHostProjectionPlannerPhase,
    upper_bound: int | None,
    expected=None,
) -> RelevanceHostProjectionPlannerRequest:
    return RelevanceHostProjectionPlannerRequest(
        phase=phase,
        selection_digest=digest("b"),
        selected_embedding_target=_target(),
        embedding_binding_digest=digest("c"),
        vector_space=vector_space(),
        source_item_upper_bound=upper_bound,
        expected_ranking_descriptor=expected,
        **_common(),
    )


def _context(request: RelevanceHostProjectionPlannerRequest, *, authority="core_local"):
    return SimpleNamespace(
        facet_id=HOST_PROJECTION_PLANNER_FACET_ID,
        phase=request.phase.value,
        request_digest=request.digest,
        planning_key_digest=request.planning_key_digest,
        provider_id=request.provider_id,
        provider_plugin_id=request.provider_plugin_id,
        provider_plugin_version=request.provider_plugin_version,
        activated_manifest_digest=request.activated_manifest_digest,
        runtime_artifact_revision=request.runtime_artifact_revision,
        provider_artifact_digest=request.provider_artifact_digest,
        route_support_digest=request.route_support_digest,
        retained_vector_space_digest=getattr(request, "retained_vector_space_digest", None),
        route_support={
            "authority_kind": authority,
            "route_kind": "host_local_projection",
            "query_mode": "authority_query",
            "provider_class": "local_runtime",
            "connection_type_id": None,
            "destination_id": QUERY_PROVIDER_ID,
            "data_egress_class": "local_process",
            "host_vector_space_digests": [],
        },
    )


def _invoke(
    request: RelevanceHostProjectionPlannerRequest,
) -> RelevanceHostProjectionPlannerResponse:
    raw = plan_host_projection(request.payload, _context(request))
    return RelevanceHostProjectionPlannerResponse.from_payload(raw).validate_for(request)


class LocalVectorPlannerTests(unittest.TestCase):
    def test_empty_construction_seals_exact_then_positive_construction_seals_native(self):
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
            NativeVectorIndexCapability,
        )

        from relevance_local_vector.constants import NATIVE_HNSW_ALGORITHM_ID

        for algorithm, expected in (
            ("ivf", NATIVE_IVF_ALGORITHM_ID),
            ("hnsw", NATIVE_HNSW_ALGORITHM_ID),
        ):
            with self.subTest(algorithm=algorithm):
                capability = NativeVectorIndexCapability(
                    f"synthetic.{algorithm}.v1",
                    digest("a"),
                    algorithm,
                    "float32",
                    "cosine",
                    "unit_l2",
                    1,
                    2000,
                )
                zero = replace(
                    _ranking_request(
                        phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
                        upper_bound=0,
                    ),
                    storage_index_capabilities=(capability,),
                )
                empty = _invoke(zero).ranking_descriptor
                self.assertEqual(empty.algorithm_id, EXACT_ALGORITHM_ID)
                self.assertEqual(
                    empty,
                    _invoke(
                        replace(
                            zero,
                            storage_index_capabilities=(),
                        )
                    ).ranking_descriptor,
                )
                positive = _invoke(replace(zero, source_item_upper_bound=1)).ranking_descriptor
                self.assertEqual(positive.algorithm_id, expected)
                self.assertEqual(positive.index_kind_id, capability.index_kind_id)
                self.assertEqual(positive.index_kind_digest, capability.index_kind_digest)
                self.assertNotEqual(empty.digest, positive.digest)
                self.assertEqual(empty.projection_space_digest, positive.projection_space_digest)
                for descriptor in (empty, positive):
                    revalidate = replace(
                        zero,
                        phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
                        source_item_upper_bound=None,
                        expected_ranking_descriptor=descriptor,
                    )
                    self.assertEqual(_invoke(revalidate).ranking_descriptor, descriptor)
                with self.assertRaises(LocalVectorRelevanceError):
                    _invoke(replace(revalidate, storage_index_capabilities=()))

    def test_selects_exact_configured_embedding_target(self) -> None:
        other = _target(
            manifest="d",
            runtime="e",
            artifact="f",
            model_id="tests.embedding.other",
        )
        selected = _target()
        request = _select_request(other, selected)

        response = _invoke(request)

        self.assertEqual(response.selected_embedding_target, selected)
        self.assertIsNone(response.ranking_descriptor)

    def test_selection_refuses_ambiguous_releases_for_same_configured_target(self) -> None:
        request = _select_request(_target(), _target(manifest="d", runtime="e"))

        with self.assertRaises(LocalVectorRelevanceError):
            plan_host_projection(request.payload, _context(request))

    def test_describe_admits_exact_and_rejects_unavailable_large_index(self) -> None:
        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT,
        )
        descriptor = _invoke(request).ranking_descriptor
        self.assertEqual(descriptor.algorithm_id, EXACT_ALGORITHM_ID)
        self.assertEqual(descriptor.index_generation, request.generation)
        self.assertEqual(descriptor.vector_space_digest, request.vector_space.digest)
        unsupported = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT + 1,
        )
        with self.assertRaises(LocalVectorRelevanceError):
            plan_host_projection(unsupported.payload, _context(unsupported))

    def test_native_hnsw_seals_its_own_recipe_and_refuses_algorithm_or_width_drift(self):
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
            NativeVectorIndexCapability,
        )

        from relevance_local_vector.constants import NATIVE_HNSW_ALGORITHM_ID

        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=32,
        )
        cap = NativeVectorIndexCapability(
            "synthetic.hnsw.v1",
            digest("a"),
            "hnsw",
            "float32",
            "cosine",
            "unit_l2",
            1,
            2000,
        )
        descriptor = _invoke(replace(request, storage_index_capabilities=(cap,))).ranking_descriptor
        self.assertEqual(descriptor.algorithm_id, NATIVE_HNSW_ALGORITHM_ID)
        self.assertEqual(descriptor.index_kind_id, cap.index_kind_id)
        revalidate = replace(
            _ranking_request(
                phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
                upper_bound=None,
                expected=descriptor,
            ),
            storage_index_capabilities=(cap,),
        )
        self.assertEqual(_invoke(revalidate).ranking_descriptor, descriptor)
        with self.assertRaises(LocalVectorRelevanceError):
            _invoke(
                replace(revalidate, storage_index_capabilities=(replace(cap, algorithm="ivf"),))
            )
        with self.assertRaises(RelevanceHostProjectionPlannerValidationError):
            replace(request, storage_index_capabilities=(replace(cap, maximum_dimensions=1),))

    def test_native_facts_seal_distinct_recipe_without_lifting_lexical_read_bound(self):
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
            NativeVectorIndexCapability,
        )

        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT,
        )
        cap = NativeVectorIndexCapability(
            "synthetic.ivf.v1", digest("a"), "ivf", "float32", "cosine", "unit_l2", 1, 8192
        )
        observed = replace(request, storage_index_capabilities=(cap,))
        descriptor = _invoke(observed).ranking_descriptor
        self.assertEqual(descriptor.algorithm_id, NATIVE_IVF_ALGORITHM_ID)
        self.assertEqual(descriptor.index_kind_id, cap.index_kind_id)
        self.assertEqual(descriptor.index_kind_digest, cap.index_kind_digest)
        self.assertNotEqual(descriptor.digest, _invoke(request).ranking_descriptor.digest)
        revalidate = replace(
            _ranking_request(
                phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
                upper_bound=None,
                expected=descriptor,
            ),
            storage_index_capabilities=(cap,),
        )
        self.assertEqual(_invoke(revalidate).ranking_descriptor, descriptor)
        for capabilities in ((), (replace(cap, index_kind_digest=digest("b")),)):
            with self.assertRaises(LocalVectorRelevanceError):
                _invoke(replace(revalidate, storage_index_capabilities=capabilities))
        oversized = replace(observed, source_item_upper_bound=EXACT_SCAN_LIMIT + 1)
        with self.assertRaises(LocalVectorRelevanceError):
            _invoke(oversized)

    def test_untrusted_capability_payload_cannot_supply_authority_or_change_space(self):
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
            NativeVectorIndexCapability,
        )

        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=1,
        )
        cap = NativeVectorIndexCapability(
            "synthetic.ivf.v1", digest("a"), "ivf", "float32", "cosine", "unit_l2", 1, 8192
        )
        for values in (
            [{**cap.payload, "ddl": "CREATE TABLE"}],
            [cap.payload] * 2,
            [{**cap.payload, "minimum_dimensions": 8192}],
            [{**cap.payload, "representation": "float16"}],
            [{**cap.payload, "minimum_dimensions": True}],
        ):
            for count in (0, 1):
                observed = replace(request, source_item_upper_bound=count)
                raw = {**observed.payload, "storage_index_capabilities": values}
                with (
                    self.subTest(bound=count, count=len(values)),
                    self.assertRaises(LocalVectorRelevanceError),
                ):
                    plan_host_projection(raw, _context(observed))

    def test_describe_rejects_too_large_source(self) -> None:
        oversized = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=MAX_INDEX_ITEMS + 1,
        )
        with self.assertRaises(LocalVectorRelevanceError):
            plan_host_projection(oversized.payload, _context(oversized))

    def test_revalidation_admits_identical_recipe_without_a_count(self) -> None:
        described = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT,
        )
        descriptor = _invoke(described).ranking_descriptor
        assert descriptor is not None
        revalidate = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
            upper_bound=None,
            expected=descriptor,
        )

        response = _invoke(revalidate)

        self.assertEqual(response.ranking_descriptor, descriptor)

    def test_hnsw_revalidation_admits_identical_recipe_without_a_count(self) -> None:
        described = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT + 1,
        )
        from branespace.kernel.domain.relevance.host_projection_jobs import (
            RelevanceHostProjectionRankingDescriptor,
        )

        from relevance_local_vector.ranking import ranking_descriptor_for

        descriptor = RelevanceHostProjectionRankingDescriptor.from_payload(
            ranking_descriptor_for(
                index_generation=described.generation,
                vector_space_digest=described.vector_space.digest,
                dimensions=described.vector_space.dimensions,
                use_hnsw=True,
            )
        )
        assert descriptor is not None
        revalidate = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
            upper_bound=None,
            expected=descriptor,
        )

        response = _invoke(revalidate)

        self.assertEqual(response.ranking_descriptor, descriptor)

    def test_revalidation_reports_proved_recipe_change_without_reinterpreting_storage(self) -> None:
        described = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=0,
        )
        descriptor = _invoke(described).ranking_descriptor
        assert descriptor is not None
        drifted = replace(descriptor, algorithm_digest=digest("f"))
        revalidate = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING,
            upper_bound=None,
            expected=drifted,
        )

        raw = plan_host_projection(revalidate.payload, _context(revalidate))
        self.assertEqual(raw["ranking_descriptor"], descriptor.payload)
        with self.assertRaises(RelevanceHostProjectionRankingIncompatible):
            RelevanceHostProjectionPlannerResponse.from_payload(raw).validate_for(revalidate)
        from relevance_local_vector.ranking import parse_ranking_descriptor

        with self.assertRaises(LocalVectorRelevanceError):
            parse_ranking_descriptor(drifted.payload)

    def test_host_proven_historical_space_keeps_exact_vector_provenance(self) -> None:
        described = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING,
            upper_bound=EXACT_SCAN_LIMIT,
        )
        descriptor = _invoke(described).ranking_descriptor
        self.assertIsNotNone(descriptor)
        for phase, upper_bound, expected in (
            (RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING, EXACT_SCAN_LIMIT, None),
            (RelevanceHostProjectionPlannerPhase.REVALIDATE_RANKING, None, descriptor),
        ):
            with self.subTest(phase=phase):
                request = replace(
                    _ranking_request(phase=phase, upper_bound=upper_bound, expected=expected),
                    selected_embedding_target=_target(manifest="d", runtime="e", artifact="f"),
                    retained_vector_space_digest=described.vector_space.digest,
                )
                response = _invoke(request)
                self.assertEqual(response.ranking_descriptor, descriptor)
                self.assertEqual(
                    response.selected_embedding_target, request.selected_embedding_target
                )
                self.assertEqual(
                    request.vector_space.payload["provider_artifact_digest"], digest("a")
                )

    def test_retained_provenance_cannot_be_asserted_by_payload_alone(self) -> None:
        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING, upper_bound=1
        )
        payload = dict(request.payload)
        payload["selected_embedding_target"] = _target(artifact="f").payload
        for supplied, attested in (
            (None, None),
            (request.vector_space.digest, None),
            (request.vector_space.digest, digest("f")),
            (digest("f"), digest("f")),
        ):
            with self.subTest(supplied=supplied, attested=attested):
                payload["retained_vector_space_digest"] = supplied
                context = _context(request)
                context.retained_vector_space_digest = attested
                with self.assertRaises(LocalVectorRelevanceError):
                    plan_host_projection(payload, context)

    def test_retained_provenance_does_not_relax_target_identity(self) -> None:
        request = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING, upper_bound=1
        )
        for field, changed in (
            ("provider_id", "tests.other.provider"),
            ("provider_plugin_id", "tests.other.plugin"),
            ("model_id", "other-model"),
        ):
            with self.subTest(field=field):
                target = dict(_target(artifact="f").payload)
                target[field] = changed
                payload = dict(request.payload)
                payload["selected_embedding_target"] = target
                payload["retained_vector_space_digest"] = request.vector_space.digest
                context = _context(request)
                context.retained_vector_space_digest = request.vector_space.digest
                with self.assertRaises(LocalVectorRelevanceError):
                    plan_host_projection(payload, context)

    def test_selection_forbids_retained_provenance_and_legacy_ranking_still_works(self) -> None:
        selection = _select_request()
        payload = dict(selection.payload)
        payload["retained_vector_space_digest"] = vector_space().digest
        context = _context(selection)
        context.retained_vector_space_digest = payload["retained_vector_space_digest"]
        with self.assertRaises(LocalVectorRelevanceError):
            plan_host_projection(payload, context)
        ranking = _ranking_request(
            phase=RelevanceHostProjectionPlannerPhase.DESCRIBE_RANKING, upper_bound=1
        )
        legacy_context = _context(ranking)
        del legacy_context.retained_vector_space_digest
        raw = plan_host_projection(ranking.payload, legacy_context)
        self.assertEqual(
            raw["ranking_descriptor"]["vector_space_digest"], ranking.vector_space.digest
        )

    def test_context_and_route_support_are_exact_and_host_local_only(self) -> None:
        request = _select_request()
        wrong_context = _context(request)
        wrong_context.provider_artifact_digest = digest("f")
        with self.assertRaises(LocalVectorRelevanceError):
            plan_host_projection(request.payload, wrong_context)

        for unsupported in ("plugin_local_provider", "external_provider"):
            with (
                self.subTest(authority=unsupported),
                self.assertRaises(LocalVectorRelevanceError),
            ):
                plan_host_projection(
                    request.payload,
                    _context(request, authority=unsupported),
                )


if __name__ == "__main__":
    unittest.main()
