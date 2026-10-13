"""Registration only; Core owns clock ticks and all execution admission."""

from branespace.plugin_api.contracts.profile.schedule_v1 import (
    CAPABILITY,
    CONTRACT_DIGEST,
    CONTRACT_ID,
    STEWARD,
)

from .calendar import next_occurrence

PLUGIN_ID = "ai.branespace.scheduler.local"
PROVIDER_ID = PLUGIN_ID + ".default"


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID, capability_name=CAPABILITY,
        risk_class="low", handler=next_occurrence,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID, steward_plugin_id=STEWARD,
        contract_id=CONTRACT_ID, contract_digest=CONTRACT_DIGEST,
    )
