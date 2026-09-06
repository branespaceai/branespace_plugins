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
MODEL_ONLY_PROFILE = "agent.run.single_move.model_only.v1"
CONTEXTUAL_PROFILE = "agent.run.single_move.contextual.v1"
HISTORY_MODEL_ONLY_PROFILE = "agent.run.single_move.conversation_history.model_only.v1"
HISTORY_CONTEXTUAL_PROFILE = "agent.run.single_move.conversation_history.contextual.v1"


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
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.contextual_trusted_host.v1",
                    "contract_digest": (
                        "sha256:b8880b2dc5ca8fd8638157dc7bab088c15cd0f673428f470394b7efb0e92a279"
                    ),
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.conversation_tools_trusted_host.v4",
                    "contract_digest": (
                        "sha256:6678deddf8650658e2be8030a6a8eaae9812f374874b96f5930a3d6e084d02eb"
                    ),
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": (
                        "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
                    ),
                    "contract_digest": (
                        "sha256:f2fbd06e444113f12bc998137a10a1236f95dcd9112c4ab84bf3826f32afc0d0"
                    ),
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.conversation_function_tools_trusted_host.v1",
                    "contract_digest": "sha256:42d82807e8dec6946f7c96a89fde15ffd1a3251f959eb8d4b746cda820d896e5",
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1",
                    "contract_digest": "sha256:3aa34dc6ed515e7870efe775f7a64569aa8e96199725a40b498c86f964a090b6",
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
                },
                {
                    "provider_id": AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.single_move.contextual.v1",
                },
                {
                    "provider_id": AGENT_PROVIDER_ID,
                    "execution_profile": (
                        "agent.run.single_move.conversation_history.model_only.v1"
                    ),
                },
                {
                    "provider_id": AGENT_PROVIDER_ID,
                    "execution_profile": (
                        "agent.run.single_move.conversation_history.contextual.v1"
                    ),
                },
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
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.sequential.contextual_trusted_host.v1",
                    "staged_module_name": "agentic_engine_runtime.sequential",
                    "handler_name": "handle",
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": (
                        "agent.run.sequential.conversation_tools_trusted_host.v4"
                    ),
                    "staged_module_name": "agentic_engine_runtime.sequential",
                    "handler_name": "handle",
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": (
                        "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
                    ),
                    "staged_module_name": "agentic_engine_runtime.sequential",
                    "handler_name": "handle",
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.sequential.conversation_function_tools_trusted_host.v1",
                    "staged_module_name": "agentic_engine_runtime.function_tools",
                    "handler_name": "handle",
                    "host_derived_tool_leaf_requirements": True,
                },
                {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "execution_profile": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1",
                    "staged_module_name": "agentic_engine_runtime.function_tools",
                    "handler_name": "handle",
                    "host_derived_tool_leaf_requirements": True,
                },
            ],
        )

    def test_agent_run_calls_bound_model_once_with_narrowed_goal(self) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        output = [{"type": "text", "text": "single move result"}]
        payloads: list[dict[str, Any]] = []
        activity: list[tuple[str, dict[str, str]]] = []

        def invoke_bound(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return SimpleNamespace(
                invocation_state="succeeded",
                response_envelope=SimpleNamespace(data={"schema_version": 1, "output": output}),
            )

        result = handle_agent_run(
            SimpleNamespace(
                payload={
                    "schema_version": 1,
                    "goal": [{"type": "text", "text": "bounded goal"}],
                    "metadata": {},
                }
            ),
            SimpleNamespace(
                activity_available=True,
                emit_activity=lambda kind, payload: activity.append((kind, dict(payload))),
                operation_binding_context=SimpleNamespace(execution_profile=MODEL_ONLY_PROFILE),
                invoke_bound_model_inference=invoke_bound,
            ),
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
        self.assertEqual(
            activity,
            [
                (
                    "reasoning_summary",
                    {"summary": ("Prepared the exact bounded model request for this turn.")},
                ),
                ("status", {"message": "Processing the model response."}),
            ],
        )

    def test_agent_run_non_success_fails_with_fixed_message(self) -> None:
        from agentic_engine_runtime.runtime import (
            AgentRunInvocationError,
            handle_agent_run,
        )

        leaked_detail = "private-child-failure secret-token-456"
        context = SimpleNamespace(
            operation_binding_context=SimpleNamespace(execution_profile=MODEL_ONLY_PROFILE),
            invoke_bound_model_inference=lambda payload: SimpleNamespace(
                invocation_state="provider_failed",
                invocation_reason=leaked_detail,
                response_envelope=None,
            ),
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

    def test_agent_run_activity_failure_does_not_change_successful_model_result(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        model_calls: list[dict[str, Any]] = []
        activity_attempts: list[str] = []
        output = [{"type": "text", "text": "successful model result"}]

        class Context:
            activity_available = True
            operation_binding_context = SimpleNamespace(execution_profile=MODEL_ONLY_PROFILE)

            def emit_activity(self, kind: str, payload: dict[str, str]) -> None:
                activity_attempts.append(kind)
                raise RuntimeError("transient activity sink unavailable")

            def invoke_bound_model_inference(self, payload: dict[str, Any]) -> Any:
                model_calls.append(payload)
                return SimpleNamespace(
                    invocation_state="succeeded",
                    response_envelope=SimpleNamespace(data={"schema_version": 1, "output": output}),
                )

        result = handle_agent_run(
            SimpleNamespace(payload={"goal": [{"type": "text", "text": "bounded goal"}]}),
            Context(),
        )

        self.assertEqual(result, {"schema_version": 1, "output": output})
        self.assertEqual(len(model_calls), 1)
        self.assertEqual(activity_attempts, ["reasoning_summary", "status"])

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
        bound_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]
        history_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "read_bounded_conversation_history"
        ]

        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(len(bound_calls[0].keywords), 1)
        self.assertIsNone(bound_calls[0].keywords[0].arg)
        self.assertEqual(len(history_calls), 1)
        self.assertFalse(any(isinstance(node, (ast.For, ast.While)) for node in ast.walk(handler)))
        handler_source = ast.get_source_segment(source, handler)
        assert handler_source is not None
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden, handler_source)

    def test_contextual_agent_run_adds_only_current_attachments(self) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        goal = {"type": "text", "text": "current goal"}
        attachment = {
            "type": "artifact",
            "artifact_id": "artifact-current",
            "media_type": "image/png",
            "display_name": "current.png",
            "size_bytes": 10,
            "sha256": f"sha256:{'a' * 64}",
            "data": "cGl4ZWxz",
        }
        context = RecordingAgentRunContext(execution_profile=CONTEXTUAL_PROFILE)

        handle_agent_run(
            SimpleNamespace(payload={"goal": [goal], "attachments": [attachment]}),
            context,
        )

        self.assertEqual(context.read_calls, 0)
        self.assertEqual(len(context.invocations), 1)
        payload, kwargs = context.invocations[0]
        self.assertEqual(kwargs, {})
        self.assertIs(payload["input"][0], goal)
        self.assertIs(payload["input"][1], attachment)

    def test_history_agent_run_preserves_complete_order_identity_and_handles(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        prior_user_one = {"type": "text", "text": "prior user one"}
        prior_user_two = {"type": "text", "text": "prior user two"}
        prior_assistant = {"type": "text", "text": "prior assistant"}
        current_goal = {"type": "text", "text": "current goal"}
        history = (
            _history_message(
                "history-user",
                "user",
                prior_user_one,
                prior_user_two,
            ),
            _history_message(
                "history-assistant",
                "assistant",
                prior_assistant,
            ),
        )
        context = RecordingAgentRunContext(
            execution_profile=HISTORY_MODEL_ONLY_PROFILE,
            history_messages=history,
        )

        handle_agent_run(
            SimpleNamespace(payload={"goal": [current_goal]}),
            context,
        )

        self.assertEqual(context.read_calls, 1)
        self.assertEqual(len(context.invocations), 1)
        payload, kwargs = context.invocations[0]
        self.assertEqual(
            kwargs,
            {
                "conversation_history_handles": (
                    "history-user",
                    "history-assistant",
                )
            },
        )
        model_input = payload["input"]
        self.assertEqual(len(model_input), 7)
        self.assertEqual(model_input[0]["type"], "text")
        self.assertEqual(model_input[3]["type"], "text")
        self.assertEqual(model_input[5]["type"], "text")
        self.assertIn("user", model_input[0]["text"])
        self.assertIn("assistant", model_input[3]["text"])
        self.assertIn("user", model_input[5]["text"])
        self.assertIs(model_input[1], prior_user_one)
        self.assertIs(model_input[2], prior_user_two)
        self.assertIs(model_input[4], prior_assistant)
        self.assertIs(model_input[6], current_goal)

    def test_empty_history_is_read_once_and_passed_as_explicit_empty_handles(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        current_goal = {"type": "text", "text": "first turn"}
        context = RecordingAgentRunContext(
            execution_profile=HISTORY_MODEL_ONLY_PROFILE,
            history_messages=(),
        )

        handle_agent_run(
            SimpleNamespace(payload={"goal": [current_goal]}),
            context,
        )

        self.assertEqual(context.read_calls, 1)
        self.assertEqual(len(context.invocations), 1)
        payload, kwargs = context.invocations[0]
        self.assertEqual(kwargs, {"conversation_history_handles": ()})
        self.assertEqual(len(payload["input"]), 2)
        self.assertIs(payload["input"][1], current_goal)

    def test_history_contextual_adds_only_the_current_attachment(self) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        prior_user = {"type": "text", "text": "prior user"}
        prior_assistant = {"type": "text", "text": "prior assistant"}
        current_goal = {"type": "text", "text": "inspect this image"}
        current_attachment = {
            "type": "artifact",
            "artifact_id": "artifact-current",
            "media_type": "image/png",
            "display_name": "current.png",
            "size_bytes": 10,
            "sha256": f"sha256:{'b' * 64}",
            "data": "cGl4ZWxz",
        }
        context = RecordingAgentRunContext(
            execution_profile=HISTORY_CONTEXTUAL_PROFILE,
            history_messages=(
                _history_message("prior-user", "user", prior_user),
                _history_message(
                    "prior-assistant",
                    "assistant",
                    prior_assistant,
                ),
            ),
        )

        handle_agent_run(
            SimpleNamespace(
                payload={
                    "goal": [current_goal],
                    "attachments": [current_attachment],
                }
            ),
            context,
        )

        self.assertEqual(context.read_calls, 1)
        payload, kwargs = context.invocations[0]
        self.assertEqual(
            kwargs,
            {
                "conversation_history_handles": (
                    "prior-user",
                    "prior-assistant",
                )
            },
        )
        protected = [
            block
            for block in payload["input"]
            if block is prior_user
            or block is prior_assistant
            or block is current_goal
            or block is current_attachment
        ]
        self.assertEqual(len(protected), 4)
        self.assertIs(protected[0], prior_user)
        self.assertIs(protected[1], prior_assistant)
        self.assertIs(protected[2], current_goal)
        self.assertIs(protected[3], current_attachment)

    def test_truncated_history_snapshot_does_not_rewrite_selected_messages(
        self,
    ) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        prior = {"type": "text", "text": "newest whole selected pair"}
        current = {"type": "text", "text": "current"}
        context = RecordingAgentRunContext(
            execution_profile=HISTORY_MODEL_ONLY_PROFILE,
            history_messages=(_history_message("selected", "user", prior),),
            history_truncated=True,
        )

        handle_agent_run(
            SimpleNamespace(payload={"goal": [current]}),
            context,
        )

        model_input = context.invocations[0][0]["input"]
        self.assertIs(model_input[1], prior)
        self.assertIs(model_input[3], current)
        self.assertEqual(
            context.invocations[0][1],
            {"conversation_history_handles": ("selected",)},
        )

    def test_role_markers_cannot_collide_with_protected_text_blocks(self) -> None:
        from agentic_engine_runtime.runtime import handle_agent_run

        collision_user = {
            "type": "text",
            "text": "[Branespace conversation role: user]",
        }
        collision_assistant = {
            "type": "text",
            "text": "[Branespace conversation role: assistant]",
        }
        current = {"type": "text", "text": "current"}
        context = RecordingAgentRunContext(
            execution_profile=HISTORY_MODEL_ONLY_PROFILE,
            history_messages=(
                _history_message("user", "user", collision_user),
                _history_message(
                    "assistant",
                    "assistant",
                    collision_assistant,
                ),
            ),
        )

        handle_agent_run(
            SimpleNamespace(payload={"goal": [current]}),
            context,
        )

        model_input = context.invocations[0][0]["input"]
        protected_texts = {
            collision_user["text"],
            collision_assistant["text"],
            current["text"],
        }
        self.assertNotIn(model_input[0]["text"], protected_texts)
        self.assertNotIn(model_input[2]["text"], protected_texts)
        self.assertNotIn(model_input[4]["text"], protected_texts)
        self.assertIs(model_input[1], collision_user)
        self.assertIs(model_input[3], collision_assistant)
        self.assertIs(model_input[5], current)

    def test_unknown_single_move_profile_fails_without_read_or_model_call(self) -> None:
        from agentic_engine_runtime.runtime import (
            AgentRunInvocationError,
            handle_agent_run,
        )

        for execution_profile in (
            "unsupported.profile",
            "agent.run.single_move.conversation_artifacts.model_only.v1",
            "agent.run.single_move.conversation_artifacts.contextual.v1",
        ):
            with self.subTest(execution_profile=execution_profile):
                context = RecordingAgentRunContext(execution_profile=execution_profile)

                with self.assertRaises(AgentRunInvocationError) as raised:
                    handle_agent_run(
                        SimpleNamespace(payload={"goal": [{"type": "text", "text": "goal"}]}),
                        context,
                    )

                self.assertEqual(
                    str(raised.exception),
                    "agent run execution profile unavailable",
                )
                self.assertEqual(context.read_calls, 0)
                self.assertEqual(context.invocations, [])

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
            def seal_base_blocks(self, blocks: tuple[dict[str, str], ...]) -> tuple[Any, ...]:
                calls.append(("seal", blocks))
                return base

            def recall_bound_memory(self) -> Any:
                calls.append(("recall", None))
                return recalled

            def invoke_bound_model_inference(self, *, layout: tuple[Any, ...], generation: Any):
                calls.append(("model", (layout, generation)))
                return SimpleNamespace(
                    invocation_state="succeeded",
                    response_envelope=SimpleNamespace(data={"schema_version": 1, "output": output}),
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
            if isinstance(node, ast.FunctionDef) and node.name == "handle_memory_aware_agent_run"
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


def _history_message(
    handle: str,
    role: str,
    *content: dict[str, Any],
) -> Any:
    return SimpleNamespace(handle=handle, role=role, content=content)


class RecordingAgentRunContext:
    def __init__(
        self,
        *,
        execution_profile: str,
        history_messages: tuple[Any, ...] = (),
        history_truncated: bool = False,
    ) -> None:
        self.operation_binding_context = SimpleNamespace(execution_profile=execution_profile)
        self.activity_available = False
        self.history_messages = history_messages
        self.history_truncated = history_truncated
        self.read_calls = 0
        self.invocations: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def read_bounded_conversation_history(self) -> Any:
        self.read_calls += 1
        return SimpleNamespace(
            messages=self.history_messages,
            truncated=self.history_truncated,
        )

    def invoke_bound_model_inference(
        self,
        payload: dict[str, Any],
        **kwargs: Any,
    ) -> Any:
        self.invocations.append((payload, kwargs))
        return SimpleNamespace(
            invocation_state="succeeded",
            response_envelope=SimpleNamespace(
                data={
                    "schema_version": 1,
                    "output": [{"type": "text", "text": "result"}],
                }
            ),
        )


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
