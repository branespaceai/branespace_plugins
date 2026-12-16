"""Simple CRM's single general, host-mediated logical-record Agent tool."""

from __future__ import annotations

from .contracts import register as register_contract
from .language import MAX_RESULT_BYTES, DmlRejected, encode
from .operations import execute
from .presentation import selection_presentation

_CONFIRMED = frozenset(("created", "updated", "tombstoned", "duplicate_completed"))
_NO_EFFECT = frozenset(
    (
        "not_found",
        "revision_conflict",
        "already_tombstoned",
        "idempotency_conflict",
        "duplicate_failed",
    )
)


def handle(request, context):
    from branespace.plugin_api.runtime.domain_records.service_v1 import (
        DomainRecordServiceV1,
    )

    certainty = "no_effect"
    try:
        presentation_names = {}
        result = execute(
            request.payload["statement_json"],
            DomainRecordServiceV1(context),
            presentation_names=presentation_names,
        )
        certainty = "no_effect"
        if result["status"] == "mutation_result":
            state = result["result"]["result_state"]
            if state in _CONFIRMED:
                certainty = "confirmed"
            elif state not in _NO_EFFECT:
                # The host retains the child's custody evidence. No completion
                # receipt is emitted for an unknown or unresolved mutation.
                raise RuntimeError("Record mutation needs host reconciliation")
        response = {
            "schema_version": 1,
            "result_json": encode(result),
            "presentation_json": "",
        }
        if "rows" in result:
            wire_budget = MAX_RESULT_BYTES - len(encode(response).encode())
            response["presentation_json"] = selection_presentation(
                result, presentation_names, wire_budget=wire_budget
            )
    except DmlRejected as failure:
        if certainty != "no_effect":
            raise
        response = {
            "schema_version": 1,
            "result_json": encode({"status": "rejected", "reason": str(failure)}),
            "presentation_json": "",
        }
    context.complete(
        {
            "settlement": "succeeded",
            "effect_certainty": certainty,
            "failure_kind": None,
            "recovery": "engine_may_replan",
            "diagnostic_code": None,
        }
    )
    return response


def register(context) -> None:
    register_contract(context, handle)
