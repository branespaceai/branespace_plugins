"""Generic registration for the independently installed first-party profile router."""

from branespace.plugin_api.contracts.profile.routing_v1 import (
    PROFILE_ROUTING_CAPABILITY_NAME,
    PROFILE_ROUTING_CONTRACT_DIGEST,
    PROFILE_ROUTING_CONTRACT_ID,
    PROFILE_ROUTING_CONTRACT_STEWARD_PLUGIN_ID,
)

from .classifier import route_profile

PLUGIN_ID = "ai.branespace.profile.router"
PROVIDER_ID = PLUGIN_ID + ".default"


def register(context) -> None:
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=PROFILE_ROUTING_CAPABILITY_NAME,
        risk_class="high",
        handler=route_profile,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=PROFILE_ROUTING_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=PROFILE_ROUTING_CONTRACT_ID,
        contract_digest=PROFILE_ROUTING_CONTRACT_DIGEST,
    )
