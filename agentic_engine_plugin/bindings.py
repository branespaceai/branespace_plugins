from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_AGENTIC_PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
DEFAULT_AGENT_RUN_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
MODEL_INFER_PRIMARY_PROVIDER_ROLE = "model.infer.primary_provider"
MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE = "model.infer.downstream_provider"
MODEL_INFER_CAPABILITY_NAME = "model.infer"
MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE = (
    "model.infer.composite.single_hop.v1"
)
AGENT_RUN_CAPABILITY_NAME = "agent.run"
AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE = (
    "agent.run.single_move.model_only.v1"
)


class BindingValidationError(ValueError):
    """Raised when an explicit host-supplied binding is invalid."""


@dataclass(frozen=True, slots=True)
class AgenticModelInferBinding:
    downstream_provider_id: str
    requested_model_id: str
    workspace: Path
    downstream_provider_plugin_id: str | None = None
    max_steps: int = 20
    computer_resource: Mapping[str, Any] = field(default_factory=dict)
    primary_provider_id: str = DEFAULT_AGENTIC_PROVIDER_ID

    def __post_init__(self) -> None:
        downstream_provider_id = _non_empty_string(
            "downstream_provider_id",
            self.downstream_provider_id,
        )
        requested_model_id = _non_empty_string(
            "requested_model_id", self.requested_model_id
        )
        primary_provider_id = _non_empty_string(
            "primary_provider_id", self.primary_provider_id
        )
        if downstream_provider_id == primary_provider_id:
            raise BindingValidationError(
                "recursive downstream provider binding is not allowed "
                "for agentic model inference."
            )
        if self.downstream_provider_plugin_id is not None:
            object.__setattr__(
                self,
                "downstream_provider_plugin_id",
                _non_empty_string(
                    "downstream_provider_plugin_id",
                    self.downstream_provider_plugin_id,
                ),
            )
        if self.workspace is None:
            raise BindingValidationError("workspace is required.")
        try:
            workspace = Path(self.workspace).expanduser()
        except TypeError as exc:
            raise BindingValidationError("workspace must be path-like.") from exc
        if not isinstance(self.computer_resource, Mapping):
            raise BindingValidationError("computer_resource must be a mapping.")
        if not isinstance(self.max_steps, int) or isinstance(self.max_steps, bool):
            raise BindingValidationError("max_steps must be an integer.")
        if self.max_steps < 1:
            raise BindingValidationError("max_steps must be positive.")

        object.__setattr__(self, "downstream_provider_id", downstream_provider_id)
        object.__setattr__(self, "requested_model_id", requested_model_id)
        object.__setattr__(self, "workspace", workspace)
        object.__setattr__(self, "computer_resource", dict(self.computer_resource))
        object.__setattr__(self, "primary_provider_id", primary_provider_id)


def agentic_model_infer_binding_from_provider_context(
    *,
    provider_context: Any,
    requested_model_id: str,
    workspace: Path,
    max_steps: int = 20,
    computer_resource: Mapping[str, Any] | None = None,
) -> AgenticModelInferBinding:
    return agentic_model_infer_binding_from_operation_context(
        operation_binding_context=getattr(
            provider_context, "operation_binding_context", None
        ),
        requested_model_id=requested_model_id,
        workspace=workspace,
        max_steps=max_steps,
        computer_resource=computer_resource,
    )


def agentic_model_infer_binding_from_operation_context(
    *,
    operation_binding_context: Any,
    requested_model_id: str,
    workspace: Path,
    max_steps: int = 20,
    computer_resource: Mapping[str, Any] | None = None,
) -> AgenticModelInferBinding:
    """Read host binding data without authorizing delegated model invocation."""
    primary, downstream = require_agentic_model_infer_downstream_binding_context(
        operation_binding_context
    )

    return AgenticModelInferBinding(
        downstream_provider_id=_context_binding_string(downstream, "provider_id"),
        requested_model_id=requested_model_id,
        workspace=workspace,
        downstream_provider_plugin_id=_context_binding_string(
            downstream,
            "provider_plugin_id",
        ),
        max_steps=max_steps,
        computer_resource={} if computer_resource is None else computer_resource,
        primary_provider_id=_context_binding_string(primary, "provider_id"),
    )


def require_agentic_model_infer_downstream_binding_context(
    operation_binding_context: Any,
) -> tuple[Any, Any]:
    if operation_binding_context is None:
        raise BindingValidationError("operation_binding_context is required.")
    if getattr(operation_binding_context, "state", None) != "ready":
        raise BindingValidationError("operation_binding_context must be ready.")
    if getattr(operation_binding_context, "downstream_required", None) is not True:
        raise BindingValidationError("downstream binding context is required.")

    primary = getattr(operation_binding_context, "primary", None)
    downstream = getattr(operation_binding_context, "downstream", None)
    if primary is None:
        raise BindingValidationError("primary binding context is required.")
    if downstream is None:
        raise BindingValidationError("downstream binding context is required.")

    _validate_context_binding(
        binding=primary,
        expected_role=MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        field_name="primary",
    )
    _validate_context_binding(
        binding=downstream,
        expected_role=MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
        field_name="downstream",
    )
    _validate_context_bindings_sequence(operation_binding_context, primary, downstream)
    primary_provider_id = _context_binding_string(primary, "provider_id")
    downstream_provider_id = _context_binding_string(downstream, "provider_id")
    if downstream_provider_id == primary_provider_id:
        raise BindingValidationError(
            "recursive downstream provider binding is not allowed "
            "for agentic model inference."
        )

    return primary, downstream


def _non_empty_string(field_name: str, value: str) -> str:
    if not isinstance(value, str):
        raise BindingValidationError(f"{field_name} must be a string.")
    if not value or value != value.strip():
        raise BindingValidationError(f"{field_name} must not be empty or padded.")
    return value


def _validate_context_binding(
    *,
    binding: Any,
    expected_role: str,
    field_name: str,
) -> None:
    role = _context_binding_string(binding, "role")
    if role != expected_role:
        raise BindingValidationError(f"{field_name} binding role is invalid.")
    capability_name = _context_binding_string(binding, "capability_name")
    if capability_name != MODEL_INFER_CAPABILITY_NAME:
        raise BindingValidationError(f"{field_name} binding capability is invalid.")
    _context_binding_string(binding, "provider_id")
    _context_binding_string(binding, "provider_plugin_id")
    _context_binding_string(binding, "risk_class")


def _validate_context_bindings_sequence(
    operation_binding_context: Any,
    primary: Any,
    downstream: Any,
) -> None:
    bindings = getattr(operation_binding_context, "bindings", None)
    if tuple(bindings or ()) != (primary, downstream):
        raise BindingValidationError(
            "operation_binding_context bindings must contain primary and downstream."
        )


def _context_binding_string(binding: Any, field_name: str) -> str:
    return _non_empty_string(field_name, getattr(binding, field_name, None))
