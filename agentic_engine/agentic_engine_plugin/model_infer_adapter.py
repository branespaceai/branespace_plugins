from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from agentic_engine_plugin.bindings import AgenticModelInferBinding
from agentic_engine_plugin.engine_contracts import (
    AgenticRunInput,
    ComputerResourceConfig,
    InferenceToolCapability,
    RunConfig,
)


class ModelInferAdapterError(ValueError):
    """Raised when a Branespace model.infer request cannot become agentic input."""


def agentic_run_input_from_model_infer_request(
    *,
    request_payload: Mapping[str, Any],
    binding: AgenticModelInferBinding,
    context_items: tuple[dict[str, Any], ...] = (),
    memory_items: tuple[str, ...] = (),
    inference_tool_capabilities: tuple[InferenceToolCapability, ...] = (),
) -> AgenticRunInput:
    request = _validated_model_infer_request(request_payload)
    requested_model_id = request.payload.get("model", {}).get("requested_model_id")
    if requested_model_id != binding.requested_model_id:
        raise ModelInferAdapterError(
            "request requested model id must match the explicit downstream binding."
        )

    return AgenticRunInput(
        goal="\n\n".join(request.text_inputs),
        config=RunConfig(
            workspace=binding.workspace,
            model=binding.requested_model_id,
            max_steps=binding.max_steps,
            computer_resource=_computer_resource_from_binding(binding),
        ),
        context_items=tuple(context_items),
        memory_items=tuple(memory_items),
        inference_tool_capabilities=tuple(inference_tool_capabilities),
    )


def _validated_model_infer_request(request_payload: Mapping[str, Any]) -> Any:
    try:
        from branespace.kernel.domain.models.model_inference import (
            ModelInferenceRequest,
        )

        return ModelInferenceRequest.from_payload(request_payload)
    except Exception as exc:
        raise ModelInferAdapterError(str(exc)) from exc


def _computer_resource_from_binding(
    binding: AgenticModelInferBinding,
) -> ComputerResourceConfig:
    data = dict(binding.computer_resource)
    return ComputerResourceConfig(
        backend=str(data.get("backend", "auto")),
        allow_network=bool(data.get("allow_network", False)),
        container_image=str(data.get("container_image", "python:3.14-slim")),
        extra_reads=tuple(data.get("extra_reads", ())),
        extra_writes=tuple(data.get("extra_writes", ())),
        dangerously_allow_full_host_access=bool(
            data.get("dangerously_allow_full_host_access", False)
        ),
    )
