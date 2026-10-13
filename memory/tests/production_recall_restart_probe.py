from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from branespace.app.services.memory.operation_contracts.active_generation_pin_values import (
    _MemoryRecallPrebindingPlan,
    _MemoryRecallPrebindingSelection,
)
from branespace.app.services.memory.operation_invocations.coordinator import (
    _coordinate_memory_recall_plan,
)
from branespace.app.services.memory.operation_contracts.dtos import (
    MemoryDownstreamFlowProfile,
    MemoryLimitsProfile,
    MemoryPolicyProfile,
    MemoryRecipientProfile,
    MemoryScopeProfile,
)
from branespace.app.services.plugin_runtime import (
    load_plugin_runtime_providers,
    mount_plugin_runtime,
)
from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN


def _required_text(payload: dict[str, object], name: str) -> str:
    value = payload.get(name)
    if type(value) is not str or not value or value != value.strip():
        raise RuntimeError("restart probe configuration is invalid")
    return value


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read())
    if type(payload) is not dict:
        raise RuntimeError("restart probe configuration is invalid")
    app_home = Path(_required_text(payload, "app_home")).resolve(strict=True)
    source_root = Path(_required_text(payload, "source_root")).expanduser()
    if not source_root.is_absolute() or not source_root.is_dir():
        raise RuntimeError("restart probe configuration is invalid")
    caller_plugin_id = _required_text(payload, "caller_plugin_id")
    provider_id = _required_text(payload, "provider_id")
    scope_id = _required_text(payload, "scope_id")
    prompt = _required_text(payload, "prompt")

    runtime = load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    mounted = mount_plugin_runtime(
        home=app_home,
        loading_result=runtime,
        source_roots=(source_root,),
    )
    try:
        selection = _MemoryRecallPrebindingSelection(
            provider_id=provider_id,
            participant_ordinal=0,
            participant_required=True,
            memory_scope=MemoryScopeProfile(scope_id),
            recipient=MemoryRecipientProfile("fixture.memory.recipient.agent.v1"),
            downstream_flow=MemoryDownstreamFlowProfile(
                "fixture.memory.flow.agent_model.v1"
            ),
            policy=MemoryPolicyProfile("agent.memory_policy.persistence_admitted.v1"),
            limits=MemoryLimitsProfile("agent.memory_limits.bounded.v1"),
            dependency_id="fixture.memory.dependencies.production_recall.v1",
        )
        prebinding = _MemoryRecallPrebindingPlan(
            caller_plugin_id=caller_plugin_id,
            selections=(selection,),
        )
        result = _coordinate_memory_recall_plan(
            app_home=app_home,
            plugin_source_roots=(source_root,),
            mounted_runtime=mounted,
            prebinding_plan=prebinding,
            text_inputs=(prompt,),
            parent_operation_id=str(uuid4()),
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            vault=None,
            revalidate_outer_flow=lambda: None,
        )
        output = {
            "state": result.fanout_state,
            "items": [item.text for item in result.items],
        }
        sys.stdout.write(json.dumps(output, separators=(",", ":")) + "\n")
        return 0 if result.fanout_state == "succeeded" else 2
    finally:
        asyncio.run(mounted.stop())


if __name__ == "__main__":
    raise SystemExit(main())
