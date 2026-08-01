from __future__ import annotations

from typing import Any

COMPOSITE_PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
AGENT_RUN_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
MEMORY_AWARE_AGENT_RUN_PROVIDER_ID = (
    "ai.branespace.core.agentic_engine.agent_run.memory_aware"
)
SEQUENTIAL_AGENT_RUN_PROVIDER_ID = (
    "ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host"
)
MODEL_INFER_COMPOSITE_SINGLE_HOP_EXECUTION_PROFILE = (
    "model.infer.composite.single_hop.v1"
)
AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE = (
    "agent.run.single_move.model_only.v1"
)
AGENT_RUN_MEMORY_AWARE_EXECUTION_PROFILE = "agent.run.single_move.memory_aware.v1"
AGENT_RUN_SEQUENTIAL_EXECUTION_PROFILE = "agent.run.sequential.trusted_host.v1"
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
    narrowed = {
        "schema_version": 1,
        "input": request.payload["goal"],
        "generation": {},
        "metadata": {},
    }
    delegated = context.invoke_bound_model_inference(narrowed)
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


def handle_memory_aware_agent_run(request: Any, context: Any) -> Any:
    base = context.seal_base_blocks(tuple(request.payload["goal"]))
    recalled = context.recall_bound_memory()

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
    registration.declare_provider_contract(
        provider_id=SEQUENTIAL_AGENT_RUN_PROVIDER_ID,
        steward_plugin_id=AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=AGENT_RUN_SEQUENTIAL_CONTRACT_ID,
        contract_digest=AGENT_RUN_SEQUENTIAL_CONTRACT_DIGEST,
    )
