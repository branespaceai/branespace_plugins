from __future__ import annotations


class FixtureCompositeInvocationError(RuntimeError):
    pass


def handle(request, context):
    delegated = context.invoke_bound_model_inference(request.payload)
    if delegated.invocation_state != "succeeded":
        raise FixtureCompositeInvocationError("bound downstream model inference failed")
    if delegated.response_envelope is None:
        raise FixtureCompositeInvocationError("bound downstream model inference failed")
    downstream_text = delegated.response_envelope.data["output"][0]["text"]
    output_text = f"agentic fixture: {downstream_text}"
    return {
        "schema_version": 1,
        "output": [{"type": "text", "text": output_text}],
        "stop_reason": "complete",
    }


def handle_agent_run(request, context):
    narrowed = {
        "schema_version": 1,
        "input": request.payload["goal"],
        "generation": {},
        "metadata": {},
    }
    delegated = context.invoke_bound_model_inference(narrowed)
    if delegated.invocation_state != "succeeded":
        raise FixtureCompositeInvocationError("bound model inference failed")
    if delegated.response_envelope is None:
        raise FixtureCompositeInvocationError("bound model inference failed")
    return {
        "schema_version": 1,
        "output": delegated.response_envelope.data["output"],
    }


def register(registration):
    registration.provide_capability(
        provider_id="ai.branespace.core.agentic_engine.default",
        capability_name="model.infer",
        risk_class="high",
        handler=handle,
    )
    registration.declare_model_inference_authority(
        provider_id="ai.branespace.core.agentic_engine.default",
        provider_class="composite_model",
        data_egress_class="delegated",
        connection_type_id=None,
    )
    registration.declare_model_inference_downstream_requirement(
        provider_id="ai.branespace.core.agentic_engine.default",
        execution_profile="model.infer.composite.single_hop.v1",
    )
    registration.provide_capability(
        provider_id="ai.branespace.core.agentic_engine.agent_run",
        capability_name="agent.run",
        risk_class="high",
        handler=handle_agent_run,
    )
    registration.declare_agent_run_model_requirement(
        provider_id="ai.branespace.core.agentic_engine.agent_run",
        execution_profile="agent.run.single_move.model_only.v1",
    )
