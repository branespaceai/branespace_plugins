from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_PATH = PROJECT_ROOT / "agentic_engine_runtime" / "runtime.py"
PLUGIN_ID = "ai.branespace.core.agentic_engine"
PROVIDER_ID = f"{PLUGIN_ID}.default"
AGENT_PROVIDER_ID = f"{PLUGIN_ID}.agent_run"
MEMORY_AWARE_AGENT_PROVIDER_ID = f"{AGENT_PROVIDER_ID}.memory_aware"
SEQUENTIAL_AGENT_PROVIDER_ID = f"{AGENT_PROVIDER_ID}.sequential_trusted_host"


class ProductionCompositeRuntimeTests(unittest.TestCase):
    def test_success_returns_only_the_bound_downstream_response_data(self) -> None:
        from agentic_engine_runtime.runtime import handle

        response_data = {
            "schema_version": 1,
            "output": [{"type": "text", "text": "bound response"}],
            "stop_reason": "complete",
        }
        payloads: list[dict[str, Any]] = []

        def invoke_bound(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return SimpleNamespace(
                invocation_state="succeeded",
                response_envelope=SimpleNamespace(data=response_data),
            )

        request_payload = {"schema_version": 1, "metadata": {}}
        result = handle(
            SimpleNamespace(payload=request_payload),
            SimpleNamespace(invoke_bound_model_inference=invoke_bound),
        )

        self.assertIs(result, response_data)
        self.assertEqual(payloads, [request_payload])

    def test_non_successful_downstream_result_fails_with_fixed_message(self) -> None:
        from agentic_engine_runtime.runtime import (
            AgenticCompositeInvocationError,
            handle,
        )

        leaked_detail = "private-host-path secret-token-123"
        context = SimpleNamespace(
            invoke_bound_model_inference=lambda payload: SimpleNamespace(
                invocation_state="provider_failed",
                invocation_reason=leaked_detail,
                provider_error_reason=leaked_detail,
                response_envelope=None,
            )
        )

        with self.assertRaises(AgenticCompositeInvocationError) as raised:
            handle(SimpleNamespace(payload={"schema_version": 1}), context)

        self.assertEqual(
            str(raised.exception), "bound downstream model inference failed"
        )
        self.assertNotIn(leaked_detail, str(raised.exception))

    def test_handler_uses_public_context_once_without_retention_or_routing_inputs(
        self,
    ) -> None:
        source = RUNTIME_PATH.read_text(encoding="utf-8")
        module = ast.parse(source)
        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle"
        )
        context_names = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Name) and node.id == "context"
        ]
        bound_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]

        self.assertEqual(len(context_names), 1)
        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(bound_calls[0].keywords, [])
        handler_source = ast.get_source_segment(source, handler)
        assert handler_source is not None
        for forbidden in (
            "provider_id",
            "plugin_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden, handler_source)
        self.assertNotIn("branespace.app.services", source)

    def test_registration_preserves_existing_providers_and_adds_worker_only_agent(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import (
            handle,
            handle_agent_run,
            handle_memory_aware_agent_run,
            register,
        )

        registration = RecordingRegistration()

        register(registration)

        self.assertEqual(
            registration.providers,
            [
                {
                    "provider_id": PROVIDER_ID,
                    "capability_name": "model.infer",
                    "risk_class": "high",
                    "handler": handle,
                },
                {
                    "provider_id": AGENT_PROVIDER_ID,
                    "capability_name": "agent.run",
                    "risk_class": "high",
                    "handler": handle_agent_run,
                },
                {
                    "provider_id": MEMORY_AWARE_AGENT_PROVIDER_ID,
                    "capability_name": "agent.run",
                    "risk_class": "high",
                    "handler": handle_memory_aware_agent_run,
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "capability_name": "agent.run",
                    "risk_class": "high",
                },
            ],
        )
        self.assertEqual(
            registration.authorities,
            [
                {
                    "provider_id": PROVIDER_ID,
                    "provider_class": "composite_model",
                    "data_egress_class": "delegated",
                    "connection_type_id": None,
                }
            ],
        )
        self.assertEqual(
            registration.provider_contracts,
            [
                {
                    "provider_id": PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.models",
                    "contract_id": "model.infer.v1",
                    "contract_digest": (
                        "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
                    ),
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.trusted_host.v1",
                    "contract_digest": (
                        "sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"
                    ),
                },
            ],
        )
        self.assertNotEqual(
            registration.provider_contracts[0]["provider_id"],
            AGENT_PROVIDER_ID,
        )
        self.assertEqual(
            registration.downstream_requirements,
            [
                {
                    "provider_id": PROVIDER_ID,
                    "execution_profile": "model.infer.composite.single_hop.v1",
                }
            ],
        )
        self.assertEqual(
            registration.agent_run_requirements,
            [
                {
                    "provider_id": AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.single_move.model_only.v1",
                }
            ],
        )
        self.assertEqual(
            registration.memory_aware_agent_run_requirements,
            [
                {
                    "provider_id": MEMORY_AWARE_AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.single_move.memory_aware.v1",
                }
            ],
        )
        self.assertEqual(
            registration.sequential_agent_run_workers,
            [
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.sequential.trusted_host.v1",
                    "staged_module_name": "agentic_engine_runtime.sequential",
                    "handler_name": "handle",
                }
            ],
        )

    def test_agent_run_calls_bound_model_once_with_narrowed_goal(self) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        output = [{"type": "text", "text": "single move result"}]
        payloads: list[dict[str, Any]] = []

        def invoke_bound(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return SimpleNamespace(
                invocation_state="succeeded",
                response_envelope=SimpleNamespace(
                    data={"schema_version": 1, "output": output}
                ),
            )

        result = handle_agent_run(
            SimpleNamespace(
                payload={
                    "schema_version": 1,
                    "goal": [{"type": "text", "text": "bounded goal"}],
                    "metadata": {},
                }
            ),
            SimpleNamespace(invoke_bound_model_inference=invoke_bound),
        )

        self.assertEqual(
            payloads,
            [
                {
                    "schema_version": 1,
                    "input": [{"type": "text", "text": "bounded goal"}],
                    "generation": {},
                    "metadata": {},
                }
            ],
        )
        self.assertEqual(result, {"schema_version": 1, "output": output})
        self.assertNotIn("model", payloads[0])
        self.assertNotIn("provider_id", payloads[0])
        self.assertNotIn("route", payloads[0])

    def test_agent_run_non_success_fails_with_fixed_message(self) -> None:
        from agentic_engine_runtime.runtime import (
            AgentRunInvocationError,
            handle_agent_run,
        )

        leaked_detail = "private-child-failure secret-token-456"
        context = SimpleNamespace(
            invoke_bound_model_inference=lambda payload: SimpleNamespace(
                invocation_state="provider_failed",
                invocation_reason=leaked_detail,
                response_envelope=None,
            )
        )

        with self.assertRaises(AgentRunInvocationError) as raised:
            handle_agent_run(
                SimpleNamespace(
                    payload={
                        "schema_version": 1,
                        "goal": [{"type": "text", "text": "bounded goal"}],
                    }
                ),
                context,
            )

        self.assertEqual(str(raised.exception), "bound model inference failed")
        self.assertNotIn(leaked_detail, str(raised.exception))

    def test_agent_run_handler_uses_public_context_once_without_retention_or_overrides(
        self,
    ) -> None:
        source = RUNTIME_PATH.read_text(encoding="utf-8")
        module = ast.parse(source)
        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle_agent_run"
        )
        context_names = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Name) and node.id == "context"
        ]
        bound_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]

        self.assertEqual(len(context_names), 1)
        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(bound_calls[0].keywords, [])
        handler_source = ast.get_source_segment(source, handler)
        assert handler_source is not None
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "operation_binding_context",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden, handler_source)

    def test_memory_aware_agent_selects_unique_memory_before_the_original_goal(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import handle_memory_aware_agent_run

        goal = (
            {"type": "text", "text": "original goal one"},
            {"type": "text", "text": "original goal two"},
        )
        base = (object(), object())
        memory_one = object()
        memory_one_duplicate = object()
        memory_two = object()
        recalled = SimpleNamespace(
            items=(
                SimpleNamespace(text="memory one", handle=memory_one),
                SimpleNamespace(text="memory one", handle=memory_one_duplicate),
                SimpleNamespace(text="memory two", handle=memory_two),
            )
        )
        calls: list[tuple[str, Any]] = []
        output = [{"type": "text", "text": "memory-aware result"}]

        class Context:
            def seal_base_blocks(
                self, blocks: tuple[dict[str, str], ...]
            ) -> tuple[Any, ...]:
                calls.append(("seal", blocks))
                return base

            def recall_bound_memory(self) -> Any:
                calls.append(("recall", None))
                return recalled

            def invoke_bound_model_inference(
                self, *, layout: tuple[Any, ...], generation: Any
            ):
                calls.append(("model", (layout, generation)))
                return SimpleNamespace(
                    invocation_state="succeeded",
                    response_envelope=SimpleNamespace(
                        data={"schema_version": 1, "output": output}
                    ),
                )

        result = handle_memory_aware_agent_run(
            SimpleNamespace(payload={"schema_version": 1, "goal": list(goal)}),
            Context(),
        )

        self.assertEqual(
            calls,
            [
                ("seal", goal),
                ("recall", None),
                ("model", ((memory_one, memory_two, *base), {})),
            ],
        )
        self.assertEqual(result, {"schema_version": 1, "output": output})

    def test_memory_aware_agent_accepts_valid_empty_recall(self) -> None:
        from agentic_engine_runtime.runtime import handle_memory_aware_agent_run

        base = (object(),)
        captured: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        context = SimpleNamespace(
            seal_base_blocks=lambda blocks: base,
            recall_bound_memory=lambda: SimpleNamespace(items=()),
            invoke_bound_model_inference=lambda *, layout, generation: (
                captured.append((layout, generation))
                or SimpleNamespace(
                    invocation_state="succeeded",
                    response_envelope=SimpleNamespace(
                        data={
                            "schema_version": 1,
                            "output": [{"type": "text", "text": "base-only result"}],
                        }
                    ),
                )
            ),
        )

        result = handle_memory_aware_agent_run(
            SimpleNamespace(
                payload={
                    "schema_version": 1,
                    "goal": [{"type": "text", "text": "base-only goal"}],
                }
            ),
            context,
        )

        self.assertEqual(captured, [(base, {})])
        self.assertEqual(
            result,
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": "base-only result"}],
            },
        )

    def test_memory_aware_agent_non_success_fails_with_fixed_message(self) -> None:
        from agentic_engine_runtime.runtime import (
            AgentRunInvocationError,
            handle_memory_aware_agent_run,
        )

        leaked_detail = "private-memory-aware-child-failure secret-token-789"
        context = SimpleNamespace(
            seal_base_blocks=lambda blocks: (object(),),
            recall_bound_memory=lambda: SimpleNamespace(items=()),
            invoke_bound_model_inference=lambda **kwargs: SimpleNamespace(
                invocation_state="provider_failed",
                invocation_reason=leaked_detail,
                response_envelope=None,
            ),
        )

        with self.assertRaises(AgentRunInvocationError) as raised:
            handle_memory_aware_agent_run(
                SimpleNamespace(
                    payload={
                        "schema_version": 1,
                        "goal": [{"type": "text", "text": "bounded goal"}],
                    }
                ),
                context,
            )

        self.assertEqual(str(raised.exception), "bound model inference failed")
        self.assertNotIn(leaked_detail, str(raised.exception))

    def test_memory_aware_agent_uses_each_narrow_callback_once_without_overrides(
        self,
    ) -> None:
        source = RUNTIME_PATH.read_text(encoding="utf-8")
        module = ast.parse(source)
        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "handle_memory_aware_agent_run"
        )
        callback_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
        ]

        self.assertEqual(
            [call.func.attr for call in callback_calls],
            [
                "seal_base_blocks",
                "recall_bound_memory",
                "invoke_bound_model_inference",
            ],
        )
        model_call = callback_calls[2]
        self.assertEqual(model_call.args, [])
        self.assertEqual(
            [keyword.arg for keyword in model_call.keywords],
            ["layout", "generation"],
        )
        handler_source = ast.get_source_segment(source, handler)
        assert handler_source is not None
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "operation_binding_context",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden, handler_source)


class RecordingRegistration:
    def __init__(self) -> None:
        self.providers: list[dict[str, Any]] = []
        self.provider_contracts: list[dict[str, Any]] = []
        self.authorities: list[dict[str, Any]] = []
        self.downstream_requirements: list[dict[str, Any]] = []
        self.agent_run_requirements: list[dict[str, Any]] = []
        self.memory_aware_agent_run_requirements: list[dict[str, Any]] = []
        self.sequential_agent_run_workers: list[dict[str, Any]] = []

    def provide_capability(self, **kwargs: Any) -> None:
        self.providers.append(kwargs)

    def declare_provider_contract(self, **kwargs: Any) -> None:
        self.provider_contracts.append(kwargs)

    def declare_model_inference_authority(self, **kwargs: Any) -> None:
        self.authorities.append(kwargs)

    def declare_model_inference_downstream_requirement(self, **kwargs: Any) -> None:
        self.downstream_requirements.append(kwargs)

    def declare_agent_run_model_requirement(self, **kwargs: Any) -> None:
        self.agent_run_requirements.append(kwargs)

    def declare_agent_run_memory_aware_requirement(self, **kwargs: Any) -> None:
        self.memory_aware_agent_run_requirements.append(kwargs)

    def declare_agent_run_worker_handler(self, **kwargs: Any) -> None:
        self.sequential_agent_run_workers.append(kwargs)


if __name__ == "__main__":
    unittest.main()
