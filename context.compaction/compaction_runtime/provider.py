"""Register the shared compaction strategy through its capability contract."""

from branespace.plugin_api.model_context import (
    CONTEXT_COMPACT_CAPABILITY,
    CONTEXT_COMPACT_CONTRACT,
    CONTEXT_COMPACT_DIGEST,
    CONTEXT_COMPACT_STEWARD,
)

from .settings import budget_policy
from .strategy import CompactionUnavailable, compact

PLUGIN_ID = "ai.branespace.context.compaction"
PROVIDER_ID = PLUGIN_ID + ".default"


def handle(request, context):
    operation = context.compaction
    prepared = operation.configure_policy(budget_policy(operation.plugin_settings))
    if tuple(request.payload["units"]) != tuple(prepared["units"]):
        raise ValueError("Compaction input changed before preparation.")
    try:
        return compact(prepared, operation)
    except CompactionUnavailable as error:
        operation.fail(str(error))


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=CONTEXT_COMPACT_CAPABILITY,
        risk_class="high",
        handler=handle,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=CONTEXT_COMPACT_STEWARD,
        contract_id=CONTEXT_COMPACT_CONTRACT,
        contract_digest=CONTEXT_COMPACT_DIGEST,
    )
