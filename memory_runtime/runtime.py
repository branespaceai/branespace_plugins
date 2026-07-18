"""Branespace runtime registration for Local Vector Memory."""

from __future__ import annotations

from .strategy import observe, recall, resolve_active_generation

PLUGIN_ID = "ai.branespace.memory.local_vector"
OBSERVE_PROVIDER_ID = f"{PLUGIN_ID}.observe"
RECALL_PROVIDER_ID = f"{PLUGIN_ID}.recall"
REVECTORIZE_PROVIDER_ID = f"{PLUGIN_ID}.revectorize"

MEMORY_STEWARD_PLUGIN_ID = "ai.branespace.core.memory"
MEMORY_OBSERVE_CONTRACT_ID = "memory.observe.v1"
MEMORY_OBSERVE_CONTRACT_DIGEST = (
    "sha256:2f1a14b811a5c8f20643c658260d7e383e6a9bd21eeb0541a28bb0aa0fd741b5"
)
MEMORY_RECALL_CONTRACT_ID = "memory.recall.v1"
MEMORY_RECALL_CONTRACT_DIGEST = (
    "sha256:0d88def57056d52f3c71d3534054882422849303cd2be73d9bfab4299a163ba9"
)
MEMORY_REVECTORIZE_CONTRACT_ID = "memory.revectorize.v1"
MEMORY_REVECTORIZE_CONTRACT_DIGEST = (
    "sha256:10a230850fc18d55f2ffb085134d9ab51ffb21d8e0de3ed01b110a7fa92dbbb9"
)


class LocalVectorMemoryRevectorizationUnavailable(RuntimeError):
    """Fixed failure until the ADR-121 durable worker context is available."""


def handle_observe(request, context):
    return observe(request, context)


def handle_recall(request, context):
    return recall(request, context)


def handle_revectorize(_request, _context):
    # Registration and private schema are production-shaped, but Core does not
    # yet expose the durable revectorization worker/context admitted by ADR-121.
    raise LocalVectorMemoryRevectorizationUnavailable(
        "local vector Memory revectorization is unavailable"
    )


def resolve_observe_active_generation(query, context):
    return resolve_active_generation(query, context)


def resolve_recall_active_generation(query, context):
    return resolve_active_generation(query, context)


def _register_provider(
    context,
    *,
    provider_id: str,
    capability_name: str,
    contract_id: str,
    contract_digest: str,
    handler,
) -> None:
    context.provide_capability(
        provider_id=provider_id,
        capability_name=capability_name,
        risk_class="high",
        handler=handler,
    )
    context.declare_provider_contract(
        provider_id=provider_id,
        steward_plugin_id=MEMORY_STEWARD_PLUGIN_ID,
        contract_id=contract_id,
        contract_digest=contract_digest,
    )


def register(context) -> None:
    _register_provider(
        context,
        provider_id=OBSERVE_PROVIDER_ID,
        capability_name="memory.observe",
        contract_id=MEMORY_OBSERVE_CONTRACT_ID,
        contract_digest=MEMORY_OBSERVE_CONTRACT_DIGEST,
        handler=handle_observe,
    )
    context.declare_memory_active_generation_pin_resolver(
        provider_id=OBSERVE_PROVIDER_ID,
        resolver=resolve_observe_active_generation,
    )
    _register_provider(
        context,
        provider_id=RECALL_PROVIDER_ID,
        capability_name="memory.recall",
        contract_id=MEMORY_RECALL_CONTRACT_ID,
        contract_digest=MEMORY_RECALL_CONTRACT_DIGEST,
        handler=handle_recall,
    )
    context.declare_memory_active_generation_pin_resolver(
        provider_id=RECALL_PROVIDER_ID,
        resolver=resolve_recall_active_generation,
    )
    _register_provider(
        context,
        provider_id=REVECTORIZE_PROVIDER_ID,
        capability_name="memory.revectorize",
        contract_id=MEMORY_REVECTORIZE_CONTRACT_ID,
        contract_digest=MEMORY_REVECTORIZE_CONTRACT_DIGEST,
        handler=handle_revectorize,
    )
