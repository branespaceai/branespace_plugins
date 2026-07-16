from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol


class BoundModelCallbackContext(Protocol):
    def invoke_bound_model_inference(self, payload: object) -> Mapping[str, Any]: ...


class DynamicAgentCallbackFixtureError(RuntimeError):
    """Raised when the private test engine cannot continue safely."""


class DynamicAgentCallbackFixture:
    """Test-only engine loop whose continuation policy remains plugin-local."""

    __slots__ = ("max_moves",)

    def __init__(self, *, max_moves: int | None = None) -> None:
        if max_moves is not None and (type(max_moves) is not int or max_moves < 0):
            raise ValueError("max_moves must be a non-negative integer or None.")
        self.max_moves = max_moves

    def __call__(
        self,
        request: object,
        context: BoundModelCallbackContext,
    ) -> Mapping[str, str]:
        if not isinstance(request, Mapping) or set(request) != {"prompt"}:
            raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")
        prompt = request["prompt"]
        if not isinstance(prompt, str) or not prompt or prompt != prompt.strip():
            raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")

        move_count = 0
        while True:
            if self.max_moves is not None and move_count >= self.max_moves:
                raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")
            result = context.invoke_bound_model_inference(
                {
                    "schema_version": 1,
                    "input": [{"type": "text", "text": prompt}],
                }
            )
            move_count += 1
            decision = _decision_from_result(result)
            if decision == "complete":
                return {"status": "completed"}
            if decision != "continue":
                raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")


def _decision_from_result(result: object) -> str:
    if not isinstance(result, Mapping) or result.get("status") != "succeeded":
        raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")
    output = result.get("output")
    if (
        not isinstance(output, Sequence)
        or isinstance(output, (str, bytes, bytearray))
        or len(output) != 1
        or not isinstance(output[0], str)
    ):
        raise DynamicAgentCallbackFixtureError("dynamic agent fixture stopped.")
    return output[0]
