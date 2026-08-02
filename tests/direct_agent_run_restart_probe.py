from __future__ import annotations

import json
import os
import sys
from contextlib import closing
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: direct_agent_run_restart_probe.py APP_HOME SOURCE_ROOT JOB_ID"
        )

    app_home = Path(sys.argv[1])
    source_root = Path(sys.argv[2])
    job_id = sys.argv[3]
    branespace_repo = Path(
        os.environ.get("BRANESPACE_REPO", "/Users/ivansivak/dev/projects/branespace")
    ).resolve()
    sys.path.insert(0, str(branespace_repo))

    from branespace.app.services.agent_runs.core import inspect_agent_run
    from branespace.app.services.plugin_runtime import load_plugin_runtime_providers
    from branespace.data_layer.sqlite.database.manager import (
        connect_readonly_database,
        database_path,
    )
    from branespace.data_layer.sqlite.events.store import SQLiteEventStore
    from branespace.data_layer.sqlite.relations.store import SQLiteRelationStore
    from branespace.data_layer.sqlite.runtime.store import (
        read_jobs,
        read_moves_for_run,
        read_runs_for_job,
    )
    from branespace.kernel.domain.agents.agent_run_primitives import (
        AGENT_RUN_MODEL_INFERENCE_INTENT_EVENT_TYPE,
        AGENT_RUN_MODEL_INFERENCE_RELATION_TYPE,
    )
    from branespace.kernel.domain.agents.capability_invocation_traces import (
        CAPABILITY_INVOCATION_TRACED_EVENT_TYPE,
    )
    from branespace.kernel.domain.models.model_invocations import (
        MODEL_INVOCATION_STARTED_EVENT_TYPE,
    )

    runtime = load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    plugin_result = next(
        result for result in runtime.plugin_results if result.plugin_id == PLUGIN_ID
    )
    inspection = inspect_agent_run(home=app_home, job_id=job_id)
    if inspection.inspection_state != "completed":
        raise AssertionError(f"agent run inspection did not complete: {inspection!r}")
    if inspection.run_id is None or inspection.move_id is None:
        raise AssertionError("completed inspection is missing Run or Move identity")
    if inspection.child_model_invocation_id is None:
        raise AssertionError("completed inspection is missing child model identity")
    if inspection.outer_trace_event_id is None:
        raise AssertionError("completed inspection is missing outer trace identity")

    jobs = tuple(
        job for job in read_jobs(database_path(app_home), limit=20) if job.id == job_id
    )
    runs = read_runs_for_job(database_path(app_home), job_id=job_id, limit=20)
    moves = read_moves_for_run(
        database_path(app_home),
        run_id=inspection.run_id,
        limit=20,
    )
    if len(jobs) != 1 or len(runs) != 1 or len(moves) != 1:
        raise AssertionError("agent run lifecycle cardinality is not exactly one")

    with closing(connect_readonly_database(database_path(app_home))) as connection:
        events = SQLiteEventStore(connection).list_events()
        relations = SQLiteRelationStore(connection).list_relations_for_target_by_types(
            target_type="move",
            target_id=inspection.move_id,
            relation_types=(AGENT_RUN_MODEL_INFERENCE_RELATION_TYPE,),
            limit=10,
        )

    intents = tuple(
        event
        for event in events
        if event.event_type == AGENT_RUN_MODEL_INFERENCE_INTENT_EVENT_TYPE
        and event.payload.get("child_model_invocation_id")
        == inspection.child_model_invocation_id
    )
    child_starts = tuple(
        event
        for event in events
        if event.event_type == MODEL_INVOCATION_STARTED_EVENT_TYPE
        and event.payload.get("invocation_id") == inspection.child_model_invocation_id
    )
    outer_traces = tuple(
        event
        for event in events
        if event.event_type == CAPABILITY_INVOCATION_TRACED_EVENT_TYPE
        and event.payload.get("invocation_id") == inspection.agent_run_invocation_id
    )
    if len(intents) != 1 or len(child_starts) != 1 or len(outer_traces) != 1:
        raise AssertionError(
            "agent run durable provenance cardinality is not exactly one"
        )
    if len(relations) != 1:
        raise AssertionError("agent run child relation cardinality is not exactly one")
    if outer_traces[0].id != inspection.outer_trace_event_id:
        raise AssertionError("agent run outer trace identity does not match inspection")

    job = jobs[0]
    run = runs[0]
    move = moves[0]
    intent = intents[0]
    child_start = child_starts[0]
    outer_trace = outer_traces[0]

    print(
        json.dumps(
            {
                "runtime_state": plugin_result.state.value,
                "active_capabilities": runtime.active_capabilities.provided_by_plugin(
                    PLUGIN_ID
                ),
                "inspection_state": inspection.inspection_state,
                "inspection_errors": inspection.errors,
                "agent_run_invocation_id": inspection.agent_run_invocation_id,
                "job_id": job.id,
                "run_id": run.id,
                "move_id": move.id,
                "child_model_invocation_id": inspection.child_model_invocation_id,
                "job_state": job.state.value,
                "run_state": run.state.value,
                "move_state": move.state.value,
                "job_schema_id": job.payload["schema_id"],
                "job_schema_version": job.payload["schema_version"],
                "job_initiator": dict(job.payload["initiator"]),
                "move_schema_id": move.payload["schema_id"],
                "move_schema_version": move.payload["schema_version"],
                "intent_schema_id": intent.payload["schema_id"],
                "intent_schema_version": intent.payload["schema_version"],
                "intent_initiator": dict(intent.payload["initiator"]),
                "intent_agent_provider_id": intent.payload["agent_provider_id"],
                "intent_model_provider_id": intent.payload["model_provider_id"],
                "intent_model_provider_plugin_id": intent.payload[
                    "model_provider_plugin_id"
                ],
                "intent_selected_model_id": intent.payload["selected_model_id"],
                "child_caller_plugin_id": child_start.payload["caller_plugin_id"],
                "child_provider_id": child_start.payload["selected_provider_id"],
                "child_provider_plugin_id": child_start.payload[
                    "selected_provider_plugin_id"
                ],
                "child_model_id": child_start.payload["selected_model_id"],
                "child_command_origin": child_start.payload["command_origin"],
                "outer_trace_schema_version": outer_trace.payload["schema_version"],
                "outer_trace_initiator": dict(outer_trace.payload["initiator"]),
                "outer_trace_command_origin": outer_trace.payload["command_origin"],
                "relation_id": relations[0].id,
                "relation_roles": tuple(
                    participant.role for participant in relations[0].participants
                ),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
