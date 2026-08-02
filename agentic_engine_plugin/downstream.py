from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agentic_engine_plugin.bindings import (
    BindingValidationError,
    require_agentic_model_infer_downstream_binding_context,
)
from agentic_engine_plugin.engine_contracts import InferenceRequest, ModelTurn


class DownstreamProviderError(ValueError):
    """Raised when the downstream provider adapter is misconfigured."""


@dataclass(frozen=True, slots=True)
class BranespaceDownstreamInferenceProvider:
    provider_context: Any
    redacted_values: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        invoke_bound_model_inference = getattr(
            self.provider_context,
            "invoke_bound_model_inference",
            None,
        )
        if not callable(invoke_bound_model_inference):
            raise DownstreamProviderError(
                "provider_context.invoke_bound_model_inference must be callable."
            )
        try:
            require_agentic_model_infer_downstream_binding_context(
                getattr(self.provider_context, "operation_binding_context", None)
            )
        except BindingValidationError as exc:
            raise DownstreamProviderError(str(exc)) from exc
        object.__setattr__(
            self,
            "redacted_values",
            tuple(
                value
                for value in self.redacted_values
                if isinstance(value, str) and value
            ),
        )

    def infer(self, request: InferenceRequest) -> ModelTurn:
        payload = _model_infer_payload_from_request(request)
        try:
            result = self.provider_context.invoke_bound_model_inference(payload)
        except Exception:
            return ModelTurn(warnings=["downstream model inference callback failed"])
        if getattr(result, "invocation_state", None) != "succeeded":
            state = _safe_token(
                getattr(result, "invocation_state", None),
                fallback="unavailable",
            )
            return ModelTurn(warnings=[f"downstream model inference failed: {state}"])
        response_envelope = getattr(result, "response_envelope", None)
        response_data = getattr(response_envelope, "data", None)
        try:
            text_outputs = _validated_text_outputs(response_data)
        except Exception:
            return ModelTurn(
                warnings=["downstream model inference response was invalid"]
            )
        return ModelTurn(output_text="\n\n".join(text_outputs))


def _model_infer_payload_from_request(request: InferenceRequest) -> dict[str, Any]:
    text_blocks = _text_blocks_from_input_items(request.input_items)
    return {
        "schema_version": 1,
        "input": text_blocks,
        "generation": {},
        "model": {
            "requested_model_id": request.config.model,
        },
        "metadata": {},
    }


def _text_blocks_from_input_items(
    input_items: list[dict[str, Any]],
) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    for item in input_items:
        content = item.get("content")
        if isinstance(content, str) and content:
            blocks.append({"type": "text", "text": content})
            continue
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get("type") not in {"input_text", "text"}:
                continue
            text = part.get("text")
            if isinstance(text, str) and text:
                blocks.append({"type": "text", "text": text})
    if not blocks:
        raise DownstreamProviderError(
            "inference request requires at least one text input."
        )
    return blocks


def _validated_text_outputs(response_data: Any) -> tuple[str, ...]:
    from branespace.kernel.domain.models.model_inference import ModelInferenceResponse

    return ModelInferenceResponse.from_payload(response_data).text_outputs


def _safe_token(value: Any, *, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    if not value or value != value.strip():
        return fallback
    if not all(
        character.isalnum() or character in {"_", "-", "."} for character in value
    ):
        return fallback
    return value
