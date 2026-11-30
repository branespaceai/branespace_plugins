from __future__ import annotations

import json
import sys
from contextlib import closing
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"
PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
DOWNSTREAM_PROVIDER_ID = "ai.branespace.fixture.bound_downstream.default"
CALLER_PLUGIN_ID = "ai.branespace.fixture.agentic_caller"
MODEL_ID = "deterministic.echo"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.core_runtime_mode import source_core_repository  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: external_restart_probe.py APP_HOME SOURCE_ROOT")
    app_home = Path(sys.argv[1])
    source_root = Path(sys.argv[2])
    branespace_repo = source_core_repository()
    sys.path.insert(0, str(branespace_repo))

    from branespace.app.runtime.storage.selection import conversation_storage_scope
    from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
    from branespace.app.services.models.inference import (
        inspect_model_invocation_delegated_model_inference_links,
        invoke_model_inference_with_trace,
        read_model_invocation_terminal_event_after,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    with conversation_storage_scope(app_home) as storage:
        with closing(
            load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
                storage_provider=storage,
            )
        ) as runtime:
            plugin_result = next(
                result for result in runtime.plugin_results if result.plugin_id == PLUGIN_ID
            )
        traced = invoke_model_inference_with_trace(
            storage_provider=storage,
            home=app_home,
            caller_plugin_id=CALLER_PLUGIN_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            payload={
                "schema_version": 1,
                "input": [{"type": "text", "text": "after restart"}],
                "generation": {},
                "model": {"requested_model_id": MODEL_ID},
                "metadata": {},
            },
            provider_id=PROVIDER_ID,
            downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
            plugin_source_roots=(source_root,),
        )
        request_envelope = traced.invocation_result.request_envelope
        assert request_envelope is not None
        parent_terminal = read_model_invocation_terminal_event_after(
            storage_provider=storage,
            invocation_id=request_envelope.invocation_id,
            after_sequence=0,
        )
        assert parent_terminal is not None
        provenance = inspect_model_invocation_delegated_model_inference_links(
            storage_provider=storage,
            home=app_home,
            model_invocation_event_id=parent_terminal.event_id,
        )
    assert traced.invocation_result.response_envelope is not None
    relation = provenance.relations[0]
    parent_sequence = relation.parent_model_invocation_event.sequence
    child_sequence = relation.child_trace_event.sequence
    intent_sequence = relation.delegation_intent_event.sequence
    assert parent_sequence is not None
    assert child_sequence is not None
    assert intent_sequence is not None
    print(
        json.dumps(
            {
                "runtime_state": plugin_result.state.value,
                "invocation_state": traced.invocation_result.invocation_state,
                "output_text": traced.invocation_result.response_envelope.data["output"][0]["text"],
                "relation_count": provenance.relation_count,
                "relation_error": relation.relation_error,
                "intent_precedes_child": intent_sequence < child_sequence,
                "child_precedes_parent": child_sequence < parent_sequence,
                "intent_original_caller_plugin_id": (
                    relation.delegation_intent_event.original_caller_plugin_id
                ),
                "intent_delegator_plugin_id": (
                    relation.delegation_intent_event.delegator_plugin_id
                ),
                "intent_execution_profile": (relation.delegation_intent_event.execution_profile),
                "intent_binding_digest": relation.delegation_intent_event.binding_digest,
                "intent_payload_persisted": (relation.delegation_intent_event.payload_persisted),
                "intent_response_data_persisted": (
                    relation.delegation_intent_event.response_data_persisted
                ),
                "child_caller_plugin_id": relation.child_trace_event.caller_plugin_id,
                "child_provider_id": relation.child_trace_event.selected_provider_id,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
