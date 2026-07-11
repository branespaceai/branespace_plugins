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

        self.assertEqual(str(raised.exception), "bound downstream model inference failed")
        self.assertNotIn(leaked_detail, str(raised.exception))

    def test_handler_uses_public_context_once_without_retention_or_routing_inputs(self) -> None:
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

    def test_registration_preserves_composite_and_adds_bounded_agent_provider(self) -> None:
        from agentic_engine_runtime.runtime import handle, handle_agent_run, register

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
                }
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
        from agentic_engine_runtime.runtime import AgentRunInvocationError, handle_agent_run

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


class RecordingRegistration:
    def __init__(self) -> None:
        self.providers: list[dict[str, Any]] = []
        self.provider_contracts: list[dict[str, Any]] = []
        self.authorities: list[dict[str, Any]] = []
        self.downstream_requirements: list[dict[str, Any]] = []
        self.agent_run_requirements: list[dict[str, Any]] = []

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


if __name__ == "__main__":
    unittest.main()
