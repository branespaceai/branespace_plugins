from __future__ import annotations

import json
import sys
from contextlib import closing
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"
MEMORY_AWARE_PROVIDER_ID = f"{PLUGIN_ID}.agent_run.memory_aware"
SEMANTIC_SENTINELS = (
    "fixture input",
    "production Memory-aware model output 4d2ab",
    "memory-0-shared-4d2ab",
    "memory-1-provider-one-4d2ab",
    "memory-2-provider-two-4d2ab",
)


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: memory_aware_restart_probe.py CORE_REPO APP_HOME JOB_ID"
        )

    core_repo = Path(sys.argv[1]).resolve()
    app_home = Path(sys.argv[2]).resolve()
    job_id = sys.argv[3]
    sys.path.insert(0, str(core_repo))

    from branespace.app.services.agent_runs.core import inspect_agent_run
    from branespace.data_layer.sqlite.database.manager import (
        connect_readonly_database,
        database_path,
    )
    from branespace.data_layer.sqlite.events.store import SQLiteEventStore
    from branespace.data_layer.sqlite.relations.store import SQLiteRelationStore
    from branespace.data_layer.sqlite.runtime.store import SQLiteRuntimeStore
    from branespace.kernel.domain.agents.memory_aware_facts import (
        parse_agent_run_memory_aware_job_metadata_payload,
    )
    from branespace.kernel.services.agent_runs import validate_agent_run_facts

    inspection = inspect_agent_run(home=app_home, job_id=job_id)
    durable_path = database_path(app_home)
    durable_before = durable_path.read_bytes()
    with closing(connect_readonly_database(durable_path)) as connection:
        facts = validate_agent_run_facts(
            runtime=SQLiteRuntimeStore(connection),
            events=SQLiteEventStore(connection),
            relations=SQLiteRelationStore(connection),
            job_id=job_id,
        )
    durable_after = durable_path.read_bytes()
    if durable_after != durable_before:
        raise AssertionError("fresh read-only inspection changed the Core database")
    selection = facts.memory_selection_event
    slots = () if selection is None else selection.payload["memory_recall_slots"]
    if facts.job is None:
        raise AssertionError("fresh process could not read Memory-aware Job metadata")
    job_metadata = parse_agent_run_memory_aware_job_metadata_payload(facts.job.payload)
    if (
        job_metadata["agent_provider_id"] != MEMORY_AWARE_PROVIDER_ID
        or job_metadata["agent_provider_plugin_id"] != PLUGIN_ID
    ):
        raise AssertionError("fresh process read the wrong durable agent provider")
    content_non_persistent = all(
        sentinel.encode() not in durable_after for sentinel in SEMANTIC_SENTINELS
    )

    print(
        json.dumps(
            {
                "process_state": "fresh_read_only",
                "provider_id": job_metadata["agent_provider_id"],
                "provider_plugin_id": job_metadata["agent_provider_plugin_id"],
                "execution_profile": job_metadata["execution_profile"],
                "content_non_persistent": content_non_persistent,
                "inspection_state": inspection.inspection_state,
                "inspection_reason": inspection.inspection_reason,
                "agent_run_invocation_id": inspection.agent_run_invocation_id,
                "job_id": inspection.job_id,
                "run_id": inspection.run_id,
                "move_id": inspection.move_id,
                "child_model_invocation_id": inspection.child_model_invocation_id,
                "job_state": inspection.job_state,
                "run_state": inspection.run_state,
                "move_state": inspection.move_state,
                "relation_id": inspection.relation_id,
                "outer_trace_event_id": inspection.outer_trace_event_id,
                "failure_closure_event_id": inspection.failure_closure_event_id,
                "inspection_errors": inspection.errors,
                "facts_state": facts.validation_state,
                "facts_reason": facts.reason_code,
                "facts_errors": facts.errors,
                "recall_event_count": len(facts.memory_recall_events),
                "selection_present": selection is not None,
                "selection_slot_states": [slot["slot_state"] for slot in slots],
                "selection_recalled_counts": [
                    slot["recalled_item_count"] for slot in slots
                ],
                "selection_selected_counts": [
                    slot["selected_item_count"] for slot in slots
                ],
                "intent_present": facts.intent_event is not None,
                "relation_present": facts.relation is not None,
                "outer_trace_present": facts.outer_trace_event is not None,
                "failure_closure_present": facts.failure_closure_event is not None,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
