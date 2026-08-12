"""Trusted-host sequential agent strategy loaded only inside the Run worker."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any


_COMPUTER_MODEL_COMPUTER_SCHEMA_ID = (
    "agentic_engine.strategy.computer_model_computer.v1"
)
_MODEL_COMPUTER_REQUEST_SCHEMA_ID = "agentic_engine.strategy.model_computer_request.v1"


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, nested in pairs:
        if key in value:
            raise ValueError("duplicate JSON object key")
        value[key] = nested
    return value


def _reject_json_constant(value: str) -> None:
    del value
    raise ValueError("non-finite JSON number")


def _decode_json(value: str) -> Any:
    return json.loads(
        value,
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant,
    )


def _maximum_moves(context: Any) -> int | None:
    settings = context.plugin_settings["settings"]
    if "max_moves" not in settings:
        return None
    maximum = settings["max_moves"]
    if type(maximum) is not int or maximum < 1:
        raise RuntimeError("agent strategy move limit is invalid.")
    return maximum


def _computer_allowance(context: Any) -> int:
    plan = context.computer_plan
    if not isinstance(plan, Mapping):
        raise RuntimeError("agent strategy computer plan is invalid.")
    allowance = plan.get("allowance_total")
    if type(allowance) is not int or allowance < 1:
        raise RuntimeError("agent strategy computer plan is invalid.")
    return allowance


def _validated_output(result: Any) -> tuple[dict[str, str], ...]:
    if not isinstance(result, Mapping) or "output" not in result:
        raise RuntimeError("agent strategy model output is invalid.")
    output = result["output"]
    if type(output) is not tuple or not output:
        raise RuntimeError("agent strategy model output is invalid.")
    copied: list[dict[str, str]] = []
    for block in output:
        if (
            not isinstance(block, Mapping)
            or set(block) != {"type", "text"}
            or block["type"] != "text"
            or type(block["text"]) is not str
            or not block["text"]
        ):
            raise RuntimeError("agent strategy model output is invalid.")
        copied.append({"type": "text", "text": block["text"]})
    return tuple(copied)


def _plain_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _plain_json(nested) for key, nested in value.items()}
    if type(value) in {tuple, list}:
        return [_plain_json(item) for item in value]
    if value is None or type(value) in {bool, int, float, str}:
        return value
    raise RuntimeError("agent strategy value is not JSON-compatible.")


def _canonical_text(value: Any) -> str:
    try:
        return json.dumps(
            _plain_json(value),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise RuntimeError("agent strategy value is not JSON-compatible.") from None


def _computer_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {
        "schema_version",
        "executable",
        "arguments",
        "cwd",
    }:
        raise RuntimeError("agent strategy computer request is invalid.")
    executable = value["executable"]
    cwd = value["cwd"]
    arguments = value["arguments"]
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or type(executable) is not str
        or not executable
        or type(cwd) is not str
        or not cwd
        or type(arguments) not in {list, tuple}
        or len(arguments) > 128
        or any(type(argument) is not str for argument in arguments)
    ):
        raise RuntimeError("agent strategy computer request is invalid.")
    return {
        "schema_version": 1,
        "executable": executable,
        "arguments": list(arguments),
        "cwd": cwd,
    }


def _computer_model_computer_workflow(request: Any) -> dict[str, Any] | None:
    goal = request["goal"]
    if type(goal) is not tuple or len(goal) != 1:
        return None
    block = goal[0]
    if (
        not isinstance(block, Mapping)
        or set(block) != {"type", "text"}
        or block["type"] != "text"
        or type(block["text"]) is not str
    ):
        return None
    try:
        decoded = _decode_json(block["text"])
    except (TypeError, ValueError, RecursionError):
        return None
    if not isinstance(decoded, Mapping) or decoded.get("schema_id") != (
        _COMPUTER_MODEL_COMPUTER_SCHEMA_ID
    ):
        return None
    if (
        set(decoded) != {"schema_id", "schema_version", "first_request"}
        or type(decoded["schema_version"]) is not int
        or decoded["schema_version"] != 1
    ):
        raise RuntimeError("agent strategy computer workflow is invalid.")
    return _computer_request(decoded["first_request"])


def _validated_computer_result(result: Any) -> Mapping[str, Any]:
    if (
        not isinstance(result, Mapping)
        or set(result)
        != {
            "schema_id",
            "schema_version",
            "allowance_ordinal",
            "allowance_remaining",
            "delegation_state",
            "response",
        }
        or result["schema_id"] != "agent.run.sequential.computer_callback_result.v1"
        or type(result["schema_version"]) is not int
        or result["schema_version"] != 1
        or not isinstance(result["response"], Mapping)
        or result["response"].get("outcome") != "completed"
    ):
        raise RuntimeError("agent strategy computer result is invalid.")
    return result


def _second_request_from_model(result: Any) -> dict[str, Any]:
    output = _validated_output(result)
    if len(output) != 1:
        raise RuntimeError("agent strategy model computer request is invalid.")
    try:
        decoded = _decode_json(_model_json_document(output[0]["text"]))
    except (TypeError, ValueError, RecursionError):
        raise RuntimeError(
            "agent strategy model computer request is invalid."
        ) from None
    if (
        not isinstance(decoded, Mapping)
        or set(decoded) != {"schema_id", "schema_version", "request"}
        or decoded["schema_id"] != _MODEL_COMPUTER_REQUEST_SCHEMA_ID
        or type(decoded["schema_version"]) is not int
        or decoded["schema_version"] != 1
    ):
        raise RuntimeError("agent strategy model computer request is invalid.")
    return _computer_request(decoded["request"])


def _model_json_document(value: str) -> str:
    if value.startswith("```json\r\n"):
        line_endings = ("\r\n",)
    elif value.startswith("```json\n"):
        line_endings = ("\n",)
    else:
        line_endings = ()
    for line_ending in line_endings:
        prefix = f"```json{line_ending}"
        suffix = f"{line_ending}```"
        if value.startswith(prefix) and value.endswith(suffix):
            document = value[len(prefix) : -len(suffix)]
            if document and not document.endswith("\r") and "```" not in document:
                return document
            raise ValueError("invalid model JSON fence")
    if "```" in value:
        raise ValueError("invalid model JSON fence")
    return value


def _execute_computer_model_computer(
    *,
    first_request: dict[str, Any],
    base_handles: tuple[Any, ...],
    fixed_layout: list[Any],
    context: Any,
) -> dict[str, Any]:
    first_result = _validated_computer_result(
        context.execute_bound_computer(request=first_request)
    )
    first_result_handles = context.seal_transient_blocks(
        (
            {
                "type": "text",
                "text": _canonical_text(first_result),
            },
        )
    )
    model_result = context.invoke_bound_model_inference(
        layout=tuple((*fixed_layout, *base_handles, *first_result_handles)),
        generation={},
    )
    second_request = _second_request_from_model(model_result)
    second_result = _validated_computer_result(
        context.execute_bound_computer(request=second_request)
    )
    return {
        "schema_version": 1,
        "output": [
            {
                "type": "text",
                "text": _canonical_text(second_result),
            }
        ],
    }


def handle(request: dict[str, Any], context: Any) -> dict[str, Any]:
    """Execute the plugin-owned sequential policy through bound host callbacks."""
    maximum_moves = _maximum_moves(context)
    computer_workflow = _computer_model_computer_workflow(request)
    required_workflow_moves = 3 + (1 if context.memory_mode == "bound" else 0)
    if (
        computer_workflow is not None
        and maximum_moves is not None
        and maximum_moves < required_workflow_moves
    ):
        raise RuntimeError("agent strategy move limit is insufficient.")
    if computer_workflow is not None and _computer_allowance(context) < 2:
        raise RuntimeError("agent strategy computer allowance is insufficient.")
    base_handles = context.seal_base_blocks(tuple(request["goal"]))
    fixed_layout: list[Any] = []
    completed_moves = 0

    if context.memory_mode == "bound" and (maximum_moves is None or maximum_moves >= 2):
        recalled = context.recall_bound_memory()
        completed_moves += 1
        seen_texts: set[str] = set()
        for item in recalled["items"]:
            if item["text"] in seen_texts:
                continue
            seen_texts.add(item["text"])
            fixed_layout.append(item["handle"])

    if computer_workflow is not None:
        return _execute_computer_model_computer(
            first_request=computer_workflow,
            base_handles=base_handles,
            fixed_layout=fixed_layout,
            context=context,
        )

    fixed_layout.extend(base_handles)
    model_moves = 1 if maximum_moves is None else maximum_moves - completed_moves
    layout = tuple(fixed_layout)
    final_output: tuple[dict[str, str], ...] | None = None

    for model_ordinal in range(model_moves):
        result = context.invoke_bound_model_inference(
            layout=layout,
            generation={},
        )
        final_output = _validated_output(result)
        if model_ordinal + 1 < model_moves:
            prior_output = context.seal_transient_blocks(final_output)
            layout = (*fixed_layout, *prior_output)

    if final_output is None:
        raise RuntimeError("agent strategy produced no model output.")
    return {
        "schema_version": 1,
        "output": list(final_output),
    }
