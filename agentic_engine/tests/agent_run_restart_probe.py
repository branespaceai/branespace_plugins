from __future__ import annotations

import json
import sys
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.agent_run_test_storage import on_run_storage  # noqa: E402
from tests.core_runtime_mode import assert_loaded_core_origins, prepare_core_import  # noqa: E402


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit("usage: agent_run_restart_probe.py APP_HOME SOURCE_ROOT JOB_ID")

    app_home = Path(sys.argv[1])
    source_root = Path(sys.argv[2])
    job_id = sys.argv[3]
    prepare_core_import()

    from branespace.app.services.agents.runs.core import inspect_agent_run
    from branespace.app.services.extensions.runtime import load_plugin_runtime_providers

    with load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    ) as runtime:
        plugin_result = next(
            result for result in runtime.plugin_results if result.plugin_id == PLUGIN_ID
        )
        active_capabilities = runtime.active_capabilities.provided_by_plugin(PLUGIN_ID)
    inspection = on_run_storage(inspect_agent_run, home=app_home, job_id=job_id)

    assert_loaded_core_origins()
    print(
        json.dumps(
            {
                "runtime_state": plugin_result.state.value,
                "active_capabilities": active_capabilities,
                "inspection_state": inspection.inspection_state,
                "inspection_reason": inspection.inspection_reason,
                "agent_run_invocation_id": inspection.agent_run_invocation_id,
                "run_id": inspection.run_id,
                "move_id": inspection.move_id,
                "child_model_invocation_id": inspection.child_model_invocation_id,
                "job_state": inspection.job_state,
                "run_state": inspection.run_state,
                "move_state": inspection.move_state,
                "relation_id": inspection.relation_id,
                "outer_trace_event_id": inspection.outer_trace_event_id,
                "failure_closure_event_id": inspection.failure_closure_event_id,
                "errors": inspection.errors,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
