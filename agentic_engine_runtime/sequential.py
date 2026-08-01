"""Trusted-host sequential agent strategy loaded only inside the Run worker."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _maximum_moves(context: Any) -> int | None:
    settings = context.plugin_settings["settings"]
    if "max_moves" not in settings:
        return None
    maximum = settings["max_moves"]
    if type(maximum) is not int or maximum < 1:
        raise RuntimeError("agent strategy move limit is invalid.")
    return maximum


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


def handle(request: dict[str, Any], context: Any) -> dict[str, Any]:
    """Execute the plugin-owned sequential policy through bound host callbacks."""
    maximum_moves = _maximum_moves(context)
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
