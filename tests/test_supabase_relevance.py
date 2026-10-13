from __future__ import annotations

import time
import unittest
import uuid
from collections.abc import Mapping
from types import SimpleNamespace

from branespace.plugin_api.contracts.relevance.query_v1 import (
    RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
    RELEVANCE_QUERY_CAPABILITY_NAME,
    RELEVANCE_QUERY_CONTRACT_DIGEST,
    RELEVANCE_QUERY_CONTRACT_ID,
    RELEVANCE_QUERY_REQUEST_SCHEMA_ID,
    RelevanceQueryAuthorityScope,
    relevance_query_request_digest,
    relevance_query_route_digest,
)

from erp_relevance_constants import (
    ERP_SEMANTIC_FACET_DIGESTS,
    ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
    ERP_SUPABASE_RELEVANCE_ALGORITHM_ID,
    ERP_SUPABASE_RELEVANCE_AUTHORITY_ID,
    ERP_SUPABASE_RELEVANCE_CORPUS_ID,
    ERP_SUPABASE_RELEVANCE_FUNCTION,
    ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    ERP_SUPABASE_RELEVANCE_INDEX_GENERATION,
    ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
    ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
    ERP_SUPABASE_RELEVANCE_RANKING_SPACE_ID,
    ERP_SUPABASE_RELEVANCE_READINESS_FUNCTION,
    ERP_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID,
    ERP_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID,
    ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
    ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST,
    ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID,
)
from erp_supabase_adapter import ERP_PLUGIN_ID, ERP_SUPABASE_CONNECTION_TYPE_ID
from erp_supabase_relevance import (
    ErpSupabaseRelevanceAdapter,
    ErpSupabaseRelevanceReadinessAdapter,
    ErpSupabaseRelevanceRejected,
    ErpSupabaseRelevanceUnavailable,
)


def _id(value: int) -> str:
    return str(uuid.UUID(f"00000000-0000-4000-8000-{value:012x}"))


def _sha(character: str) -> str:
    return "sha256:" + character * 64


def _authority_scope(route: Mapping[str, object], query: Mapping[str, object]) -> dict[str, object]:
    return {
        "schema_version": 1,
        "caller": {
            "plugin_id": "ai.branespace.shell.spatial",
            "purpose_id": "spatial.conversation.relevance.v1",
        },
        "authority": {
            "kind": route["authority_kind"],
            "mode_id": route["authority_mode_id"],
            "authority_id": route["authority_id"],
            "binding_digest": route["authority_binding_digest"],
        },
        "source": {
            "plugin_id": route["source_plugin_id"],
            "plugin_version": route["source_plugin_version"],
            "manifest_digest": route["source_manifest_digest"],
            "runtime": dict(route["source_runtime"]),  # type: ignore[arg-type]
        },
        "settings": dict(route["settings"]),  # type: ignore[arg-type]
        "connection": dict(route["connection"]),  # type: ignore[arg-type]
        "provider": {
            "provider_id": route["provider_id"],
            "plugin_id": route["provider_plugin_id"],
            "provider_class": route["provider_class"],
            "plugin_version": route["provider_plugin_version"],
            "manifest_digest": route["provider_manifest_digest"],
            "runtime_artifact_digest": route["provider_runtime_artifact_digest"],
        },
        "contract": {
            "contract_id": route["contract_id"],
            "contract_digest": route["contract_digest"],
        },
        "corpus_id": route["corpus_id"],
        "privacy_scope_digest": route["privacy_scope_digest"],
        "tenant_scope_digest": route["tenant_scope_digest"],
        "route_kind": route["route_kind"],
        "query_mode": route["query_mode"],
        "disclosure": {
            "class": "query_content",
            "modality": query["modality"],
            "material_class": query["material_class"],
        },
        "destination": dict(route["destination"]),  # type: ignore[arg-type]
    }


def _request(
    *,
    provider_id: str = ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
    facet_digest: str | None = None,
) -> dict[str, object]:
    query: dict[str, object] = {
        "mode": "authority_query",
        "modality": "text",
        "material_class": "conversation.completed_content",
        "items": [
            {
                "content_brane_id": _id(10),
                "content_version_brane_id": _id(11),
                "text": "Acme renewal risk",
            }
        ],
    }
    route: dict[str, object] = {
        "route_kind": "authority_local_provider",
        "source_plugin_id": ERP_PLUGIN_ID,
        "source_plugin_version": "0.4.0",
        "source_manifest_digest": _sha("a"),
        "source_runtime": {"kind": "artifact", "artifact_digest": _sha("b")},
        "authority_kind": "external_provider",
        "authority_mode_id": "supabase",
        "authority_id": ERP_SUPABASE_RELEVANCE_AUTHORITY_ID,
        "authority_binding_digest": _sha("c"),
        "settings": {"kind": "revision", "revision": "settings-revision-7"},
        "connection": {"kind": "bound", "binding_digest": _sha("d")},
        "query_mode": "authority_query",
        "query_space": {"kind": "provider_private"},
        "provider_id": provider_id,
        "provider_plugin_id": ERP_PLUGIN_ID,
        "provider_class": "cloud_api",
        "provider_plugin_version": "0.4.0",
        "provider_manifest_digest": _sha("a"),
        "provider_runtime_artifact_digest": _sha("e"),
        "contract_id": RELEVANCE_QUERY_CONTRACT_ID,
        "contract_digest": RELEVANCE_QUERY_CONTRACT_DIGEST,
        "privacy_scope_digest": _sha("f"),
        "tenant_scope_digest": _sha("1"),
        "authority_scope_schema_id": RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
        "corpus_id": ERP_SUPABASE_RELEVANCE_CORPUS_ID,
        "corpus_revision": 7,
        "destination": {
            "destination_id": provider_id,
            "egress_class": "user_owned_remote",
        },
        "ranking": {
            "algorithm_id": ERP_SUPABASE_RELEVANCE_ALGORITHM_ID,
            "algorithm_digest": ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
            "index_generation": ERP_SUPABASE_RELEVANCE_INDEX_GENERATION,
            "ranking_space_id": ERP_SUPABASE_RELEVANCE_RANKING_SPACE_ID,
            "ranking_space_digest": ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
            "rerank_rule_digest": ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
        },
    }
    authority_scope = _authority_scope(route, query)
    route["authority_scope_digest"] = RelevanceQueryAuthorityScope.from_payload(
        authority_scope
    ).digest
    route["route_digest"] = relevance_query_route_digest(route)
    operation_id = _id(2)
    deadline_unix_ms = 1_788_489_600_000
    request: dict[str, object] = {
        "schema_id": RELEVANCE_QUERY_REQUEST_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": operation_id,
        "caller": authority_scope["caller"],
        "authority_scope": authority_scope,
        "focus": {
            "authority_id": "ai.branespace.core.conversations/local",
            "conversation_brane_id": _id(3),
            "conversation_version_brane_id": _id(4),
            "completed_content_revision": 9,
            "completed_content_digest": _sha("2"),
        },
        "query": query,
        "target_classes": [
            {
                "source_plugin_id": ERP_PLUGIN_ID,
                "brane_type_id": "erp.business_partner",
                "version_brane_type_id": "erp.business_partner.version",
                "facet_id": "erp.business_partner.name.text.v1",
                "facet_declaration_digest": facet_digest
                or ERP_SEMANTIC_FACET_DIGESTS["erp.business_partner.name.text.v1"],
            }
        ],
        "max_results": 4,
        "route": route,
        "deadline_unix_ms": deadline_unix_ms,
    }
    request["operation_seal"] = {
        "schema_version": 1,
        "operation_nonce": _id(5),
        "operation_id": operation_id,
        "caller_plugin_id": "ai.branespace.shell.spatial",
        "capability_name": RELEVANCE_QUERY_CAPABILITY_NAME,
        "risk_class": "high",
        "deadline_unix_ms": deadline_unix_ms,
        "request_digest": relevance_query_request_digest(request),
        "authority_scope_schema_id": RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
        "authority_scope_digest": route["authority_scope_digest"],
        "route_digest": route["route_digest"],
    }
    return request


def _response(request: Mapping[str, object]) -> dict[str, object]:
    route = request["route"]
    ranking = route["ranking"]
    target = {
        "authority_id": route["authority_id"],
        "brane_type_id": "erp.business_partner",
        "brane_id": _id(20),
        "version_brane_type_id": "erp.business_partner.version",
        "version_brane_id": _id(21),
    }
    return {
        "schema_id": "relevance.query.response.v1",
        "schema_version": 1,
        "operation_id": request["operation_id"],
        "route_digest": route["route_digest"],
        "state": "ready",
        "coverage": "complete",
        "freshness": "current",
        "corpus_revision": route["corpus_revision"],
        "indexed_through_revision": route["corpus_revision"],
        "provider_trace": {
            "authority_id": route["authority_id"],
            "provider_id": route["provider_id"],
            "provider_plugin_id": route["provider_plugin_id"],
            "provider_class": route["provider_class"],
            "provider_runtime_artifact_digest": route["provider_runtime_artifact_digest"],
            "contract_id": route["contract_id"],
            "contract_digest": route["contract_digest"],
            "algorithm_id": ranking["algorithm_id"],
            "algorithm_digest": ranking["algorithm_digest"],
            "corpus_id": route["corpus_id"],
            "index_generation": ranking["index_generation"],
            "ranking_space_id": ranking["ranking_space_id"],
            "ranking_space_digest": ranking["ranking_space_digest"],
            "rerank_rule_digest": ranking["rerank_rule_digest"],
        },
        "claims": [
            {
                "rank": 1,
                "target": target,
                "facet": {
                    "source_plugin_id": ERP_PLUGIN_ID,
                    "facet_id": "erp.business_partner.name.text.v1",
                    "facet_declaration_digest": ERP_SEMANTIC_FACET_DIGESTS[
                        "erp.business_partner.name.text.v1"
                    ],
                },
                "presentable_parent": target,
                "source_lineage": [
                    {
                        "relation_type_id": "erp.business_partner.has_version",
                        "source": target,
                    }
                ],
                "evidence": {
                    "evidence_type_id": "erp.semantic.pgvector_hnsw.evidence.v1",
                    "evidence_digest": _sha("3"),
                },
                "basis": {
                    "provider_id": route["provider_id"],
                    "algorithm_digest": ranking["algorithm_digest"],
                    "corpus_id": route["corpus_id"],
                    "index_generation": ranking["index_generation"],
                    "ranking_space_digest": ranking["ranking_space_digest"],
                    "corpus_revision": route["corpus_revision"],
                    "indexed_through_revision": route["corpus_revision"],
                    "coverage": "complete",
                    "freshness": "current",
                },
                "score": {
                    "value": "0.875",
                    "ranking_space_id": ranking["ranking_space_id"],
                    "ranking_space_digest": ranking["ranking_space_digest"],
                    "score_semantics_id": ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID,
                    "score_semantics_digest": ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST,
                },
            }
        ],
    }


def _readiness_request() -> dict[str, object]:
    query_request = _request()
    scope = query_request["authority_scope"]
    operation_id = _id(30)
    return {
        "schema_id": ERP_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": operation_id,
        "operation_nonce": _id(31),
        "operation_route_digest": _sha("4"),
        "authority_scope": scope,
        "authority_scope_digest": RelevanceQueryAuthorityScope.from_payload(scope).digest,
        "deadline_unix_ms": time.time_ns() // 1_000_000 + 60_000,
    }


def _readiness_response(request: Mapping[str, object]) -> dict[str, object]:
    scope = request["authority_scope"]
    provider = scope["provider"]
    return {
        "schema_id": ERP_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": request["operation_id"],
        "operation_route_digest": request["operation_route_digest"],
        "authority_scope_digest": request["authority_scope_digest"],
        "authority_id": ERP_SUPABASE_RELEVANCE_AUTHORITY_ID,
        "corpus_id": ERP_SUPABASE_RELEVANCE_CORPUS_ID,
        "provider_id": ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
        "provider_runtime_artifact_digest": provider["runtime_artifact_digest"],
        "state": "ready",
        "coverage": "complete",
        "freshness": "current",
        "corpus_revision": 7,
        "indexed_through_revision": 7,
        "generation_digest": ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
        "ranking": {
            "algorithm_id": ERP_SUPABASE_RELEVANCE_ALGORITHM_ID,
            "algorithm_digest": ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
            "index_generation": ERP_SUPABASE_RELEVANCE_INDEX_GENERATION,
            "ranking_space_id": ERP_SUPABASE_RELEVANCE_RANKING_SPACE_ID,
            "ranking_space_digest": ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
            "rerank_rule_digest": ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
        },
    }


class _FakeTransport:
    instances: list[_FakeTransport] = []
    response_factory = staticmethod(_response)

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.calls: list[tuple[str, Mapping[str, object]]] = []
        self.__class__.instances.append(self)

    def post_edge_function(
        self,
        function_name: str,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        self.calls.append((function_name, payload))
        return self.__class__.response_factory(payload)


def _context(
    *,
    settings: Mapping[str, object] | None = None,
    readiness_request: Mapping[str, object] | None = None,
) -> SimpleNamespace:
    captured: list[str] = []
    connection_settings = settings or {"project_url": "https://example.supabase.co"}

    class Secret:
        @staticmethod
        def reveal() -> str:
            return "sb_secret_do-not-log"

    class Connection:
        settings = connection_settings

        @staticmethod
        def require_secret(name: str) -> Secret:
            captured.append(name)
            return Secret()

    def require_default_connection(connection_type_id: str) -> Connection:
        captured.append(connection_type_id)
        return Connection()

    binding = None
    if readiness_request is not None:
        scope = readiness_request["authority_scope"]
        binding = SimpleNamespace(
            operation_id=readiness_request["operation_id"],
            operation_nonce=readiness_request["operation_nonce"],
            operation_route_digest=readiness_request["operation_route_digest"],
            authority_scope_digest=readiness_request["authority_scope_digest"],
            deadline_unix_ms=readiness_request["deadline_unix_ms"],
            authority_id=ERP_SUPABASE_RELEVANCE_AUTHORITY_ID,
            provider_id=ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
            provider_plugin_id=ERP_PLUGIN_ID,
            provider_runtime_artifact_digest=scope["provider"]["runtime_artifact_digest"],
            connection_type_id=ERP_SUPABASE_CONNECTION_TYPE_ID,
            corpus_id=ERP_SUPABASE_RELEVANCE_CORPUS_ID,
        )
    return SimpleNamespace(
        require_default_connection=require_default_connection,
        captured=captured,
        operation_binding_context=binding,
    )


class ErpSupabaseRelevanceTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeTransport.instances.clear()
        _FakeTransport.response_factory = staticmethod(_response)
        self.adapter = ErpSupabaseRelevanceAdapter(transport_factory=_FakeTransport)

    def test_exact_authority_query_calls_one_allowlisted_edge_function(self) -> None:
        context = _context()
        result = self.adapter.execute(request_payload=_request(), context=context)

        self.assertEqual(result["state"], "ready")
        self.assertEqual(
            result["claims"][0]["source_lineage"][0]["relation_type_id"],
            "erp.business_partner.has_version",
        )
        (transport,) = _FakeTransport.instances
        self.assertEqual(
            transport.kwargs,
            {
                "project_url": "https://example.supabase.co",
                "secret_key": "sb_secret_do-not-log",
            },
        )
        self.assertEqual(transport.calls[0][0], ERP_SUPABASE_RELEVANCE_FUNCTION)
        self.assertEqual(
            context.captured,
            [ERP_SUPABASE_CONNECTION_TYPE_ID, "secret_key"],
        )

    def test_route_and_facet_drift_are_rejected_before_transport(self) -> None:
        for payload in (
            _request(provider_id="ai.branespace.erp.simple.other_relevance"),
            _request(facet_digest=_sha("9")),
        ):
            with (
                self.subTest(provider_id=payload["route"]["provider_id"]),
                self.assertRaises(ErpSupabaseRelevanceRejected),
            ):
                self.adapter.execute(request_payload=payload, context=_context())
        self.assertEqual(_FakeTransport.instances, [])

    def test_connection_shape_is_closed_and_response_is_revalidated(self) -> None:
        with self.assertRaises(ErpSupabaseRelevanceRejected):
            self.adapter.execute(
                request_payload=_request(),
                context=_context(
                    settings={
                        "project_url": "https://example.supabase.co",
                        "secret_key": "forbidden",
                    }
                ),
            )
        self.assertEqual(_FakeTransport.instances, [])

        def wrong_response(request: Mapping[str, object]) -> dict[str, object]:
            value = _response(request)
            value["route_digest"] = _sha("9")
            return value

        _FakeTransport.response_factory = staticmethod(wrong_response)
        with self.assertRaisesRegex(ErpSupabaseRelevanceUnavailable, "invalid response"):
            self.adapter.execute(request_payload=_request(), context=_context())


class ErpSupabaseRelevanceReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeTransport.instances.clear()
        _FakeTransport.response_factory = staticmethod(_readiness_response)
        self.adapter = ErpSupabaseRelevanceReadinessAdapter(transport_factory=_FakeTransport)

    def test_content_free_readiness_uses_same_connection_and_dedicated_function(self) -> None:
        request = _readiness_request()
        context = _context(readiness_request=request)

        response = self.adapter.execute(request_payload=request, context=context)

        self.assertEqual(response["state"], "ready")
        (transport,) = _FakeTransport.instances
        self.assertEqual(transport.calls, [(ERP_SUPABASE_RELEVANCE_READINESS_FUNCTION, request)])
        self.assertEqual(
            context.captured,
            [ERP_SUPABASE_CONNECTION_TYPE_ID, "secret_key"],
        )
        self.assertEqual(
            frozenset(request),
            {
                "schema_id",
                "schema_version",
                "operation_id",
                "operation_nonce",
                "operation_route_digest",
                "authority_scope",
                "authority_scope_digest",
                "deadline_unix_ms",
            },
        )
        self.assertNotIn("query", request)
        self.assertNotIn("focus", request)
        self.assertNotIn("vector", request)

    def test_scope_and_operation_binding_drift_fail_before_transport(self) -> None:
        request = _readiness_request()
        escaped = {**request, "query": {"text": "forbidden"}}
        with self.assertRaises(ErpSupabaseRelevanceRejected):
            self.adapter.execute(
                request_payload=escaped,
                context=_context(readiness_request=request),
            )

        context = _context(readiness_request=request)
        context.operation_binding_context.operation_route_digest = _sha("8")
        with self.assertRaises(ErpSupabaseRelevanceRejected):
            self.adapter.execute(request_payload=request, context=context)
        self.assertEqual(_FakeTransport.instances, [])

    def test_readiness_state_and_generation_are_revalidated(self) -> None:
        request = _readiness_request()

        def stale_worker(request_payload: Mapping[str, object]) -> dict[str, object]:
            value = _readiness_response(request_payload)
            value.update(
                state="unavailable",
                coverage="partial",
                freshness="indeterminate",
                indexed_through_revision=6,
            )
            return value

        _FakeTransport.response_factory = staticmethod(stale_worker)
        response = self.adapter.execute(
            request_payload=request,
            context=_context(readiness_request=request),
        )
        self.assertEqual(response["state"], "unavailable")

        def drifted_generation(request_payload: Mapping[str, object]) -> dict[str, object]:
            value = _readiness_response(request_payload)
            value["generation_digest"] = _sha("9")
            return value

        _FakeTransport.response_factory = staticmethod(drifted_generation)
        with self.assertRaisesRegex(ErpSupabaseRelevanceUnavailable, "invalid response"):
            self.adapter.execute(
                request_payload=request,
                context=_context(readiness_request=request),
            )


if __name__ == "__main__":
    unittest.main()
