from __future__ import annotations

import re
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from branespace.plugin_api.contracts.relevance.query_v1 import (
    RELEVANCE_QUERY_CONTRACT_DIGEST,
    RELEVANCE_QUERY_CONTRACT_ID,
    RelevanceQueryAuthorityScope,
    RelevanceQueryContractValidationError,
    RelevanceQueryRequest,
    RelevanceQueryResponse,
    relevance_query_authority_scope_digest,
    validate_relevance_query_response_for_request,
)

from crm_relevance_constants import (
    CRM_SEMANTIC_FACET_DIGESTS,
    CRM_SEMANTIC_FACETS,
    CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
    CRM_SUPABASE_RELEVANCE_ALGORITHM_ID,
    CRM_SUPABASE_RELEVANCE_AUTHORITY_ID,
    CRM_SUPABASE_RELEVANCE_CORPUS_ID,
    CRM_SUPABASE_RELEVANCE_FUNCTION,
    CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    CRM_SUPABASE_RELEVANCE_INDEX_GENERATION,
    CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
    CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
    CRM_SUPABASE_RELEVANCE_RANKING_SPACE_ID,
    CRM_SUPABASE_RELEVANCE_READINESS_FUNCTION,
    CRM_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID,
    CRM_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID,
    CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
)
from crm_supabase_adapter import (
    CRM_PLUGIN_ID,
    CRM_SUPABASE_CONNECTION_TYPE_ID,
    CRM_SUPABASE_SECRET_REQUIREMENT,
)
from crm_supabase_transport import SupabaseRpcTransport

_EXPECTED_FACETS = {
    facet_id: (stable_brane_type, version_brane_type)
    for facet_id, stable_brane_type, version_brane_type, _ in CRM_SEMANTIC_FACETS
}
_EXPECTED_RANKING = {
    "algorithm_id": CRM_SUPABASE_RELEVANCE_ALGORITHM_ID,
    "algorithm_digest": CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
    "index_generation": CRM_SUPABASE_RELEVANCE_INDEX_GENERATION,
    "ranking_space_id": CRM_SUPABASE_RELEVANCE_RANKING_SPACE_ID,
    "ranking_space_digest": CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
    "rerank_rule_digest": CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
}
_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_READINESS_REQUEST_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "operation_id",
        "operation_nonce",
        "operation_route_digest",
        "authority_scope",
        "authority_scope_digest",
        "deadline_unix_ms",
    }
)
_READINESS_RESPONSE_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "operation_id",
        "operation_route_digest",
        "authority_scope_digest",
        "authority_id",
        "corpus_id",
        "provider_id",
        "provider_runtime_artifact_digest",
        "state",
        "coverage",
        "freshness",
        "corpus_revision",
        "indexed_through_revision",
        "generation_digest",
        "ranking",
    }
)


class CrmSupabaseRelevanceError(RuntimeError):
    """Content-free failure at the CRM authority-local relevance boundary."""


class CrmSupabaseRelevanceRejected(CrmSupabaseRelevanceError, ValueError):
    pass


class CrmSupabaseRelevanceUnavailable(CrmSupabaseRelevanceError):
    pass


class CrmSupabaseRelevanceAdapter:
    def __init__(
        self,
        *,
        transport_factory: Callable[..., SupabaseRpcTransport] = SupabaseRpcTransport,
    ) -> None:
        self._transport_factory = transport_factory

    def execute(self, *, request_payload: Mapping[str, Any], context: Any) -> Mapping[str, Any]:
        try:
            request = RelevanceQueryRequest.from_payload(request_payload)
        except RelevanceQueryContractValidationError:
            raise CrmSupabaseRelevanceRejected("The CRM relevance request is invalid.") from None
        _validate_crm_route(request)
        connection = _connection(context)
        secret_key = _secret_value(connection)
        transport = self._transport_factory(
            project_url=connection.settings["project_url"],
            secret_key=secret_key,
        )
        response_payload = transport.post_edge_function(
            CRM_SUPABASE_RELEVANCE_FUNCTION,
            request.payload,
        )
        try:
            response = RelevanceQueryResponse.from_payload(response_payload)
            validate_relevance_query_response_for_request(request, response)
        except RelevanceQueryContractValidationError:
            raise CrmSupabaseRelevanceUnavailable(
                "The CRM relevance authority returned an invalid response."
            ) from None
        return response.payload


class CrmSupabaseRelevanceReadinessAdapter:
    def __init__(
        self,
        *,
        transport_factory: Callable[..., SupabaseRpcTransport] = SupabaseRpcTransport,
    ) -> None:
        self._transport_factory = transport_factory

    def execute(
        self,
        *,
        request_payload: Mapping[str, Any],
        context: Any,
    ) -> Mapping[str, Any]:
        request, scope = _validate_readiness_request(request_payload, context=context)
        connection = _connection(context)
        secret_key = _secret_value(connection)
        transport = self._transport_factory(
            project_url=connection.settings["project_url"],
            secret_key=secret_key,
        )
        response = transport.post_edge_function(
            CRM_SUPABASE_RELEVANCE_READINESS_FUNCTION,
            request,
        )
        _validate_readiness_response(response, request=request, scope=scope)
        return response


def _validate_readiness_request(
    request_payload: Mapping[str, Any],
    *,
    context: Any,
) -> tuple[Mapping[str, Any], RelevanceQueryAuthorityScope]:
    if (
        not isinstance(request_payload, Mapping)
        or frozenset(request_payload) != _READINESS_REQUEST_FIELDS
        or request_payload.get("schema_id") != CRM_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID
        or request_payload.get("schema_version") != 1
        or type(request_payload.get("schema_version")) is not int
    ):
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness request is invalid.")
    _uuid4(request_payload.get("operation_id"))
    _uuid4(request_payload.get("operation_nonce"))
    _digest(request_payload.get("operation_route_digest"))
    authority_scope_digest = _digest(request_payload.get("authority_scope_digest"))
    deadline = request_payload.get("deadline_unix_ms")
    if (
        type(deadline) is not int
        or not 1 <= deadline <= 2**53 - 1
        or deadline <= time.time_ns() // 1_000_000
    ):
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness request is invalid.")
    try:
        scope = RelevanceQueryAuthorityScope.from_payload(request_payload["authority_scope"])
    except KeyError, RelevanceQueryContractValidationError:
        raise CrmSupabaseRelevanceRejected(
            "The CRM relevance readiness request is invalid."
        ) from None
    if relevance_query_authority_scope_digest(scope) != authority_scope_digest:
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness request is invalid.")
    _validate_crm_authority_scope(scope.payload)
    _validate_readiness_context(request_payload, scope=scope, context=context)
    return request_payload, scope


def _validate_crm_authority_scope(scope: Mapping[str, Any]) -> None:
    authority = scope["authority"]
    source = scope["source"]
    provider = scope["provider"]
    expected = (
        authority["kind"] == "external_provider",
        authority["mode_id"] == "supabase",
        authority["authority_id"] == CRM_SUPABASE_RELEVANCE_AUTHORITY_ID,
        source["plugin_id"] == CRM_PLUGIN_ID,
        source["plugin_version"] == "0.7.4",
        source["runtime"]["kind"] == "artifact",
        scope["settings"]["kind"] == "revision",
        scope["connection"]["kind"] == "bound",
        provider["provider_id"] == CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        provider["plugin_id"] == CRM_PLUGIN_ID,
        provider["provider_class"] == "cloud_api",
        provider["plugin_version"] == "0.7.4",
        provider["manifest_digest"] == source["manifest_digest"],
        scope["contract"]
        == {
            "contract_id": RELEVANCE_QUERY_CONTRACT_ID,
            "contract_digest": RELEVANCE_QUERY_CONTRACT_DIGEST,
        },
        scope["corpus_id"] == CRM_SUPABASE_RELEVANCE_CORPUS_ID,
        scope["route_kind"] == "authority_local_provider",
        scope["query_mode"] == "authority_query",
        scope["disclosure"]
        == {
            "class": "query_content",
            "modality": "text",
            "material_class": "conversation.completed_content",
        },
        scope["destination"]
        == {
            "destination_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
            "egress_class": "user_owned_remote",
        },
    )
    if not all(expected):
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness scope is invalid.")


def _validate_readiness_context(
    request: Mapping[str, Any],
    *,
    scope: RelevanceQueryAuthorityScope,
    context: Any,
) -> None:
    try:
        binding = context.operation_binding_context
        expected = {
            "operation_id": request["operation_id"],
            "operation_nonce": request["operation_nonce"],
            "operation_route_digest": request["operation_route_digest"],
            "authority_scope_digest": request["authority_scope_digest"],
            "deadline_unix_ms": request["deadline_unix_ms"],
            "authority_id": CRM_SUPABASE_RELEVANCE_AUTHORITY_ID,
            "provider_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
            "provider_plugin_id": CRM_PLUGIN_ID,
            "provider_runtime_artifact_digest": scope.payload["provider"][
                "runtime_artifact_digest"
            ],
            "connection_type_id": CRM_SUPABASE_CONNECTION_TYPE_ID,
            "corpus_id": CRM_SUPABASE_RELEVANCE_CORPUS_ID,
        }
        if any(getattr(binding, name) != value for name, value in expected.items()):
            raise ValueError
    except Exception:
        raise CrmSupabaseRelevanceRejected(
            "The CRM relevance readiness context is invalid."
        ) from None


def _validate_readiness_response(
    response: Mapping[str, Any],
    *,
    request: Mapping[str, Any],
    scope: RelevanceQueryAuthorityScope,
) -> None:
    if (
        not isinstance(response, Mapping)
        or frozenset(response) != _READINESS_RESPONSE_FIELDS
        or response.get("schema_id") != CRM_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID
        or response.get("schema_version") != 1
        or type(response.get("schema_version")) is not int
        or response.get("operation_id") != request["operation_id"]
        or response.get("operation_route_digest") != request["operation_route_digest"]
        or response.get("authority_scope_digest") != request["authority_scope_digest"]
        or response.get("authority_id") != CRM_SUPABASE_RELEVANCE_AUTHORITY_ID
        or response.get("corpus_id") != CRM_SUPABASE_RELEVANCE_CORPUS_ID
        or response.get("provider_id") != CRM_SUPABASE_RELEVANCE_PROVIDER_ID
        or response.get("provider_runtime_artifact_digest")
        != scope.payload["provider"]["runtime_artifact_digest"]
        or response.get("generation_digest") != CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST
        or response.get("ranking") != _EXPECTED_RANKING
    ):
        raise CrmSupabaseRelevanceUnavailable(
            "The CRM relevance readiness authority returned an invalid response."
        )
    corpus_revision = response.get("corpus_revision")
    indexed_through = response.get("indexed_through_revision")
    if (
        type(corpus_revision) is not int
        or type(indexed_through) is not int
        or not 1 <= corpus_revision <= 2**53 - 1
        or not 0 <= indexed_through <= corpus_revision
    ):
        raise CrmSupabaseRelevanceUnavailable(
            "The CRM relevance readiness authority returned an invalid response."
        )
    state = response.get("state")
    coverage = response.get("coverage")
    freshness = response.get("freshness")
    if state == "ready":
        valid_state = (
            coverage == "complete" and freshness == "current" and indexed_through == corpus_revision
        )
    elif state == "unavailable":
        valid_state = coverage == "partial" and freshness == "indeterminate"
    elif state in {"indexing", "degraded"} and indexed_through < corpus_revision:
        valid_state = coverage == "lagging" and freshness == "stale"
    else:
        valid_state = state == "degraded" and coverage == "partial" and freshness == "indeterminate"
    if not valid_state:
        raise CrmSupabaseRelevanceUnavailable(
            "The CRM relevance readiness authority returned an invalid response."
        )


def _uuid4(value: object) -> str:
    try:
        parsed = uuid.UUID(value) if type(value) is str else None
    except TypeError, ValueError:
        parsed = None
    if parsed is None or parsed.version != 4 or str(parsed) != value:
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness request is invalid.")
    return value


def _digest(value: object) -> str:
    if type(value) is not str or _DIGEST_PATTERN.fullmatch(value) is None:
        raise CrmSupabaseRelevanceRejected("The CRM relevance readiness request is invalid.")
    return value


def _validate_crm_route(request: RelevanceQueryRequest) -> None:
    payload = request.payload
    route = payload["route"]
    query = payload["query"]
    expected_route = {
        "route_kind": "authority_local_provider",
        "source_plugin_id": CRM_PLUGIN_ID,
        "authority_kind": "external_provider",
        "authority_mode_id": "supabase",
        "authority_id": CRM_SUPABASE_RELEVANCE_AUTHORITY_ID,
        "query_mode": "authority_query",
        "query_space": {"kind": "provider_private"},
        "provider_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        "provider_plugin_id": CRM_PLUGIN_ID,
        "provider_class": "cloud_api",
        "contract_id": RELEVANCE_QUERY_CONTRACT_ID,
        "contract_digest": RELEVANCE_QUERY_CONTRACT_DIGEST,
        "corpus_id": CRM_SUPABASE_RELEVANCE_CORPUS_ID,
        "destination": {
            "destination_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
            "egress_class": "user_owned_remote",
        },
        "ranking": _EXPECTED_RANKING,
    }
    if any(route.get(name) != value for name, value in expected_route.items()):
        raise CrmSupabaseRelevanceRejected("The CRM relevance route is invalid.")
    if (
        query.get("mode") != "authority_query"
        or query.get("modality") != "text"
        or query.get("material_class") != "conversation.completed_content"
    ):
        raise CrmSupabaseRelevanceRejected("The CRM relevance query material is invalid.")
    target_classes = payload["target_classes"]
    if not isinstance(target_classes, Sequence) or isinstance(
        target_classes, str | bytes | bytearray
    ):
        raise CrmSupabaseRelevanceRejected("The CRM relevance target classes are invalid.")
    seen: set[str] = set()
    for target in target_classes:
        if not isinstance(target, Mapping):
            raise CrmSupabaseRelevanceRejected("The CRM relevance target classes are invalid.")
        facet_id = target.get("facet_id")
        expected_types = _EXPECTED_FACETS.get(facet_id)
        if (
            expected_types is None
            or facet_id in seen
            or target.get("source_plugin_id") != CRM_PLUGIN_ID
            or target.get("brane_type_id") != expected_types[0]
            or target.get("version_brane_type_id") != expected_types[1]
            or target.get("facet_declaration_digest") != CRM_SEMANTIC_FACET_DIGESTS[facet_id]
        ):
            raise CrmSupabaseRelevanceRejected("The CRM relevance target classes are invalid.")
        seen.add(facet_id)


def _connection(context: Any) -> Any:
    try:
        connection = context.require_default_connection(CRM_SUPABASE_CONNECTION_TYPE_ID)
        settings = connection.settings
    except Exception:
        raise CrmSupabaseRelevanceRejected("The CRM Supabase connection is unavailable.") from None
    if not isinstance(settings, Mapping) or frozenset(settings) != {"project_url"}:
        raise CrmSupabaseRelevanceRejected("The CRM Supabase connection is invalid.")
    project_url = settings["project_url"]
    if type(project_url) is not str:
        raise CrmSupabaseRelevanceRejected("The CRM Supabase connection is invalid.")
    return connection


def _secret_value(connection: Any) -> str:
    try:
        secret = connection.require_secret(CRM_SUPABASE_SECRET_REQUIREMENT)
        value = secret.reveal()
    except Exception:
        raise CrmSupabaseRelevanceRejected("The CRM Supabase credential is unavailable.") from None
    if type(value) is not str:
        raise CrmSupabaseRelevanceRejected("The CRM Supabase credential is invalid.")
    return value


__all__ = (
    "CrmSupabaseRelevanceAdapter",
    "CrmSupabaseRelevanceError",
    "CrmSupabaseRelevanceReadinessAdapter",
    "CrmSupabaseRelevanceRejected",
    "CrmSupabaseRelevanceUnavailable",
)
