from __future__ import annotations

from collections.abc import Mapping
from typing import Any

COMPOSITE_PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
AGENT_RUN_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
MEMORY_AWARE_AGENT_RUN_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run.memory_aware"
SEQUENTIAL_AGENT_RUN_PROVIDER_ID = (
    "ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host"
)
MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE = "model.infer.composite.single_hop.v1"
AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE = "agent.run.single_move.model_only.v1"
AGENT_RUN_SINGLE_MOVE_CONTEXTUAL_EXECUTION_PROFILE = "agent.run.single_move.contextual.v1"
AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE = (
    "agent.run.single_move.conversation_history.model_only.v1"
)
AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE = (
    "agent.run.single_move.conversation_history.contextual.v1"
)
AGENT_RUN_MEMORY_AWARE_EXECUTION_PROFILE = "agent.run.single_move.memory_aware.v1"
AGENT_RUN_SEQUENTIAL_EXECUTION_PROFILE = "agent.run.sequential.trusted_host.v1"
AGENT_RUN_SEQUENTIAL_CONTEXTUAL_EXECUTION_PROFILE = (
    "agent.run.sequential.contextual_trusted_host.v1"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_EXECUTION_PROFILE = (
    "agent.run.sequential.conversation_tools_trusted_host.v4"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_EXECUTION_PROFILE = (
    "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
)
MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.models"
MODEL_INFER_CONTRACT_ID = "model.infer.v1"
MODEL_INFER_CONTRACT_DIGEST = (
    "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
)
AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.agent_runtime"
AGENT_RUN_SEQUENTIAL_CONTRACT_ID = "agent.run.sequential.trusted_host.v1"
AGENT_RUN_SEQUENTIAL_CONTRACT_DIGEST = (
    "sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"
)
AGENT_RUN_SEQUENTIAL_CONTEXTUAL_CONTRACT_ID = "agent.run.sequential.contextual_trusted_host.v1"
AGENT_RUN_SEQUENTIAL_CONTEXTUAL_CONTRACT_DIGEST = (
    "sha256:b8880b2dc5ca8fd8638157dc7bab088c15cd0f673428f470394b7efb0e92a279"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_CONTRACT_ID = (
    "agent.run.sequential.conversation_tools_trusted_host.v4"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_CONTRACT_DIGEST = (
    "sha256:d96b15136d82933a62cfe00199e876d365210e0ddbef7ceb85844f5a5b483454"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_ID = (
    "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
)
AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_DIGEST = (
    "sha256:129bdadad499982b74261eb470129c54bba1efc1dc6b3951ea5f8aab32492443"
)
_FUNCTION_TOOL_CONTRACTS = (
    (
        "agent.run.sequential.conversation_function_tools_trusted_host.v1",
        "sha256:81b0c6e90edbe69a63e44b3d820a97cf18eae6e99182112fdba76c4d940e0808",
    ),
    (
        "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1",
        "sha256:487aa5124ea0788e7cdfddb28004660504105dd9e279ec2a08ccc3e4c1726ee5",
    ),
    (
        "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v2",
        "sha256:395fd434d5c424215d0e9daaae357e3b0ac41998ae9e9d3f6d34084b93c9ad73",
    ),
    (
        "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v3",
        "sha256:7eac9a53e3374088857ca1dd4617cc1828268f74a060af6020e529ce4fc47961",
    ),
    (
        "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4",
        "sha256:fd56dd67b141da6ef5db2d3e92a3de10f1e157f7b029d7cdaca355fc46b100d7",
    ),
)
_CONTEXTUAL_AGENT_RUN_EXECUTION_PROFILES = frozenset(
    (
        AGENT_RUN_SINGLE_MOVE_CONTEXTUAL_EXECUTION_PROFILE,
        AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE,
    )
)
_CONVERSATION_HISTORY_AGENT_RUN_EXECUTION_PROFILES = frozenset(
    (
        AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE,
        AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE,
    )
)
_SUPPORTED_AGENT_RUN_EXECUTION_PROFILES = frozenset(
    (
        AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE,
        AGENT_RUN_SINGLE_MOVE_CONTEXTUAL_EXECUTION_PROFILE,
        AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE,
        AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE,
    )
)


class AgenticCompositeInvocationError(RuntimeError):
    """Raised when host-bound downstream model inference cannot complete."""


class AgentRunInvocationError(RuntimeError):
    """Raised when the single bound model attempt cannot complete."""


def handle(request: Any, context: Any) -> Any:
    delegated = context.invoke_bound_model_inference(request.payload)
    response_envelope = getattr(delegated, "response_envelope", None)
    if getattr(delegated, "invocation_state", None) != "succeeded":
        raise AgenticCompositeInvocationError("bound downstream model inference failed")
    if response_envelope is None or getattr(response_envelope, "data", None) is None:
        raise AgenticCompositeInvocationError("bound downstream model inference failed")
    return response_envelope.data


def handle_agent_run(request: Any, context: Any) -> Any:
    execution_profile = context.operation_binding_context.execution_profile
    if execution_profile not in _SUPPORTED_AGENT_RUN_EXECUTION_PROFILES:
        raise AgentRunInvocationError("agent run execution profile unavailable")

    goal = request.payload["goal"]
    attachments = request.payload.get("attachments", ())
    history_handles: tuple[str, ...] = ()
    if execution_profile in _CONVERSATION_HISTORY_AGENT_RUN_EXECUTION_PROFILES:
        history = context.read_bounded_conversation_history()
        history_handles = tuple(message.handle for message in history.messages)
        model_input = _conversation_history_model_input(
            history_messages=history.messages,
            current_goal=goal,
            current_attachments=(
                attachments if execution_profile in _CONTEXTUAL_AGENT_RUN_EXECUTION_PROFILES else ()
            ),
        )
    elif execution_profile in _CONTEXTUAL_AGENT_RUN_EXECUTION_PROFILES:
        model_input = [*goal, *attachments]
    else:
        model_input = goal

    _emit_reasoning_summary(
        context,
        "Prepared the exact bounded model request for this turn.",
    )
    narrowed = {
        "schema_version": 1,
        "input": model_input,
        "generation": {},
        "metadata": {},
    }
    invocation_kwargs = (
        {"conversation_history_handles": history_handles}
        if execution_profile in _CONVERSATION_HISTORY_AGENT_RUN_EXECUTION_PROFILES
        else {}
    )
    if execution_profile in _CONVERSATION_HISTORY_AGENT_RUN_EXECUTION_PROFILES and getattr(
        history, "context_preparation_available", False
    ):
        cursor, groups = 0, []
        for message in history.messages:
            end = cursor + 1 + len(message.content)
            groups.append((cursor, end))
            cursor = end
        invocation_kwargs["conversation_history_groups"] = tuple(groups)
    delegated = context.invoke_bound_model_inference(narrowed, **invocation_kwargs)
    _emit_status(context, "Processing the model response.")
    response_envelope = getattr(delegated, "response_envelope", None)
    response_data = getattr(response_envelope, "data", None)
    if getattr(delegated, "invocation_state", None) != "succeeded":
        raise AgentRunInvocationError("bound model inference failed")
    if response_data is None or "output" not in response_data:
        raise AgentRunInvocationError("bound model inference failed")
    return {"schema_version": 1, "output": response_data["output"]}


def _conversation_history_model_input(
    *,
    history_messages: tuple[Any, ...],
    current_goal: tuple[Mapping[str, Any], ...] | list[Mapping[str, Any]],
    current_attachments: tuple[Mapping[str, Any], ...] | list[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    protected_blocks = (
        tuple(block for message in history_messages for block in message.content)
        + tuple(current_goal)
        + tuple(current_attachments)
    )
    role_markers = {
        role: _collision_safe_role_marker(role, protected_blocks) for role in ("user", "assistant")
    }
    model_input: list[Mapping[str, Any]] = []
    for message in history_messages:
        marker_text = role_markers.get(message.role)
        if marker_text is None:
            raise AgentRunInvocationError("conversation history unavailable")
        model_input.append({"type": "text", "text": marker_text})
        model_input.extend(message.content)
    model_input.append({"type": "text", "text": role_markers["user"]})
    model_input.extend(current_goal)
    model_input.extend(current_attachments)
    return model_input


def _collision_safe_role_marker(
    role: str,
    protected_blocks: tuple[Mapping[str, Any], ...],
) -> str:
    base = f"[Branespace conversation role: {role}]"
    for discriminator in range(len(protected_blocks) + 1):
        marker = base if discriminator == 0 else f"{base} ({discriminator})"
        if all(
            block.get("type") != "text" or block.get("text") != marker for block in protected_blocks
        ):
            return marker
    raise AgentRunInvocationError("conversation history unavailable")


def handle_memory_aware_agent_run(request: Any, context: Any) -> Any:
    _emit_status(context, "Preparing session context.")
    base = context.seal_base_blocks(tuple(request.payload["goal"]))
    recalled = context.recall_bound_memory()
    _emit_reasoning_summary(
        context,
        "Prepared the bounded model context from the selected session memory.",
    )

    seen_texts: set[str] = set()
    selected_handles = []
    for item in recalled.items:
        if item.text in seen_texts:
            continue
        seen_texts.add(item.text)
        selected_handles.append(item.handle)

    delegated = context.invoke_bound_model_inference(
        layout=tuple(selected_handles) + base,
        generation={},
    )
    _emit_status(context, "Processing the model response.")
    response_envelope = getattr(delegated, "response_envelope", None)
    response_data = getattr(response_envelope, "data", None)
    if getattr(delegated, "invocation_state", None) != "succeeded":
        raise AgentRunInvocationError("bound model inference failed")
    if response_data is None or "output" not in response_data:
        raise AgentRunInvocationError("bound model inference failed")
    return {
        "schema_version": 1,
        "output": response_data["output"],
    }


def _emit_status(context: Any, message: str) -> None:
    if getattr(context, "activity_available", False) is True:
        try:
            context.emit_activity("status", {"message": message})
        except Exception:
            # Activity is transient and cannot change the durable operation.
            return


def _emit_reasoning_summary(context: Any, summary: str) -> None:
    if getattr(context, "activity_available", False) is True:
        try:
            context.emit_activity("reasoning_summary", {"summary": summary})
        except Exception:
            # Activity is transient and cannot change the durable operation.
            return


def register(registration: Any) -> None:
    registration.provide_capability(
        provider_id=COMPOSITE_PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle,
    )
    registration.declare_provider_contract(
        provider_id=COMPOSITE_PROVIDER_ID,
        steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_INFER_CONTRACT_ID,
        contract_digest=MODEL_INFER_CONTRACT_DIGEST,
    )
    registration.declare_model_inference_authority(
        provider_id=COMPOSITE_PROVIDER_ID,
        provider_class="composite_model",
        data_egress_class="delegated",
        connection_type_id=None,
    )
    registration.declare_model_inference_downstream_requirement(
        provider_id=COMPOSITE_PROVIDER_ID,
        execution_profile=MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE,
    )
    registration.provide_capability(
        provider_id=AGENT_RUN_PROVIDER_ID,
        capability_name="agent.run",
        risk_class="high",
        handler=handle_agent_run,
    )
    registration.declare_agent_run_model_requirement(
        provider_id=AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE,
    )
    registration.declare_agent_run_model_requirement(
        provider_id=AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SINGLE_MOVE_CONTEXTUAL_EXECUTION_PROFILE,
    )
    registration.declare_agent_run_model_requirement(
        provider_id=AGENT_RUN_PROVIDER_ID,
        execution_profile=(AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE),
    )
    registration.declare_agent_run_model_requirement(
        provider_id=AGENT_RUN_PROVIDER_ID,
        execution_profile=(AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE),
    )
    registration.provide_capability(
        provider_id=MEMORY_AWARE_AGENT_RUN_PROVIDER_ID,
        capability_name="agent.run",
        risk_class="high",
        handler=handle_memory_aware_agent_run,
    )
    registration.declare_agent_run_memory_aware_requirement(
        provider_id=MEMORY_AWARE_AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_MEMORY_AWARE_EXECUTION_PROFILE,
    )
    registration.provide_capability(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        capability_name="agent.run",
        risk_class="high",
    )
    registration.declare_agent_run_worker_handler(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SEQUENTIAL_EXECUTION_PROFILE,
        staged_module_name="agentic_engine_runtime.sequential",
        handler_name="handle",
    )
    registration.declare_agent_run_worker_handler(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SEQUENTIAL_CONTEXTUAL_EXECUTION_PROFILE,
        staged_module_name="agentic_engine_runtime.sequential",
        handler_name="handle",
    )
    registration.declare_agent_run_worker_handler(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_EXECUTION_PROFILE,
        staged_module_name="agentic_engine_runtime.sequential",
        handler_name="handle",
    )
    registration.declare_agent_run_worker_handler(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        execution_profile=AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_EXECUTION_PROFILE,
        staged_module_name="agentic_engine_runtime.sequential",
        handler_name="handle",
    )
    registration.declare_provider_contract(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=AGENT_RUN_SEQUENTIAL_CONTRACT_ID,
        contract_digest=AGENT_RUN_SEQUENTIAL_CONTRACT_DIGEST,
    )
    registration.declare_provider_contract(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=AGENT_RUN_SEQUENTIAL_CONTEXTUAL_CONTRACT_ID,
        contract_digest=AGENT_RUN_SEQUENTIAL_CONTEXTUAL_CONTRACT_DIGEST,
    )
    registration.declare_provider_contract(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_CONTRACT_ID,
        contract_digest=AGENT_RUN_SEQUENTIAL_CONVERSATION_TOOLS_CONTRACT_DIGEST,
    )
    registration.declare_provider_contract(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_ID,
        contract_digest=AGENT_RUN_SEQUENTIAL_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
    )
    for contract_id, contract_digest in _FUNCTION_TOOL_CONTRACTS:
        registration.declare_agent_run_worker_handler(
            provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
            execution_profile=contract_id,
            staged_module_name=(
                "agentic_engine_runtime.unified_tools"
                if contract_id
                == "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4"
                else "agentic_engine_runtime.function_tools"
            ),
            handler_name="handle",
            host_derived_tool_leaf_requirements=True,
        )
        registration.declare_provider_contract(
            provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
            steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
