from __future__ import annotations

from dataclasses import dataclass

from agentic_engine_plugin.bindings import (
    DEFAULT_AGENTIC_PROVIDER_ID,
    MODEL_INFER_CAPABILITY_NAME,
    MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE,
    MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
)

AGENTIC_ENGINE_PLUGIN_ID = "ai.branespace.core.agentic_engine"


class ProviderContractError(ValueError):
    """Raised when the inert composite provider contract is unsafe."""


@dataclass(frozen=True, slots=True)
class DownstreamRequirementContract:
    capability_name: str
    primary_provider_id: str
    role: str
    execution_profile: str


@dataclass(frozen=True, slots=True)
class AgenticCompositeModelInferProviderContract:
    provider_id: str
    plugin_id: str
    capability_name: str
    provider_class: str
    data_egress_class: str
    connection_type_id: str | None
    context_aware: bool
    active_runtime_registration: bool
    verified_host_guarantees: tuple[str, ...]
    deployment_fixture_proof: str
    activation_blockers: tuple[str, ...]
    downstream_requirements: tuple[DownstreamRequirementContract, ...]


def agentic_composite_model_infer_provider_contract() -> (
    AgenticCompositeModelInferProviderContract
):
    return AgenticCompositeModelInferProviderContract(
        provider_id=DEFAULT_AGENTIC_PROVIDER_ID,
        plugin_id=AGENTIC_ENGINE_PLUGIN_ID,
        capability_name=MODEL_INFER_CAPABILITY_NAME,
        provider_class="composite_model",
        data_egress_class="delegated",
        connection_type_id=None,
        context_aware=True,
        active_runtime_registration=True,
        verified_host_guarantees=(
            "shared_operation_lifetime_revocation",
            "sanitized_callback_failures",
            "host_enforced_single_hop_cardinality",
            "dual_subject_downstream_authority",
            "mandatory_intent_trace_terminal_provenance",
        ),
        deployment_fixture_proof="tests/fixtures/deployment_plugin",
        activation_blockers=(),
        downstream_requirements=(
            DownstreamRequirementContract(
                capability_name=MODEL_INFER_CAPABILITY_NAME,
                primary_provider_id=DEFAULT_AGENTIC_PROVIDER_ID,
                role=MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
                execution_profile=MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE,
            ),
        ),
    )


def assert_bound_downstream_route_targets_non_self_provider(
    *,
    primary_provider_id: str,
    downstream_provider_id: str,
) -> None:
    primary_provider_id = _non_empty_provider_id(
        "primary_provider_id", primary_provider_id
    )
    downstream_provider_id = _non_empty_provider_id(
        "downstream_provider_id",
        downstream_provider_id,
    )
    if downstream_provider_id == primary_provider_id:
        raise ProviderContractError(
            "self-recursive downstream route is not allowed for "
            "agentic composite model inference."
        )


def _non_empty_provider_id(field_name: str, value: str) -> str:
    if not isinstance(value, str):
        raise ProviderContractError(f"{field_name} must be a string.")
    if not value or value != value.strip():
        raise ProviderContractError(f"{field_name} must not be empty or padded.")
    return value
