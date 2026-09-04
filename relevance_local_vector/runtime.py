"""Branespace runtime registration for Local Vector Relevance."""

from __future__ import annotations

from .accelerator import require_accelerator_runtime
from .constants import (
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
    RELEVANCE_QUERY_CAPABILITY_NAME,
    RELEVANCE_QUERY_CONTRACT_DIGEST,
    RELEVANCE_QUERY_CONTRACT_ID,
    RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID,
)
from .maintenance import maintain_host_projection
from .planner import plan_host_projection
from .query import query_relevance


def register(context) -> None:
    # Fail activation before publishing any partial registration. Exact scan is
    # a bounded ranking profile, not a substitute for a missing runtime
    # dependency that would make provider readiness corpus-size dependent.
    require_accelerator_runtime()
    context.provide_capability(
        provider_id=QUERY_PROVIDER_ID,
        capability_name=RELEVANCE_QUERY_CAPABILITY_NAME,
        risk_class="high",
        handler=query_relevance,
    )
    context.declare_provider_contract(
        provider_id=QUERY_PROVIDER_ID,
        steward_plugin_id=RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=RELEVANCE_QUERY_CONTRACT_ID,
        contract_digest=RELEVANCE_QUERY_CONTRACT_DIGEST,
    )
    context.declare_relevance_provider_runtime(
        provider_id=QUERY_PROVIDER_ID,
        authority_kind="core_local",
        provider_class="local_runtime",
        route_kind="host_local_projection",
        query_mode="authority_query",
        connection_type_id=None,
        destination_id=QUERY_PROVIDER_ID,
        data_egress_class="local_process",
        host_vector_space_digests=(),
    )
    # Ranking construction is provider-owned but content-free. Core supplies
    # only sealed settings, target identities, vector-space facts, and a
    # bounded source count; this pure facet never sees canonical data.
    context.declare_relevance_host_projection_planner(
        provider_id=QUERY_PROVIDER_ID,
        handler=plan_host_projection,
    )
    # ADR-161 keeps projection maintenance app-private. This is a callable
    # facet of the exact query provider/runtime, not a public capability.
    context.declare_relevance_host_projection_worker(
        provider_id=QUERY_PROVIDER_ID,
        handler=maintain_host_projection,
    )


__all__ = (
    "PLUGIN_ID",
    "QUERY_PROVIDER_ID",
    "maintain_host_projection",
    "plan_host_projection",
    "query_relevance",
    "register",
)
