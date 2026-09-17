"""R&D strategy and real v2 IPC checks against an explicit development Core."""

from __future__ import annotations

import importlib
import sys
import unittest
from types import SimpleNamespace
from uuid import uuid4

from tests.core_runtime_mode import prepare_core_import
from tests.test_sequential_runtime_provider import (
    RecordingSequentialContext,
    _computer_action_document,
    _conversation_turn_metadata,
    _final_action_document,
    _request,
)
from tests.test_skills import Context as SkillContext

prepare_core_import()

from branespace.plugin_api.contracts.agent_tools_v1 import (  # noqa: E402
    AgentToolArgumentsSchema,
    AgentToolDefinition,
)
from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelAssistantOutput  # noqa: E402
from branespace.plugin_api.runtime.agent_run_provider_context_v2 import (  # noqa: E402
    BoundToolDefinition,
    ToolHandle,
    ToolInvocationResult,
    ToolModelCallbackResult,
    ToolObservation,
    ToolProposalHandle,
    ToolResultHandle,
    ToolTranscriptHandle,
    ValidatedToolProposal,
)

PROFILE = "agent.run.sequential.conversation_function_tools_trusted_host.v1"
CONTEXTUAL_PROFILE = "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1"
OPTIONAL_CONTEXTUAL_PROFILE = (
    "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v2"
)


def _observation(
    *,
    succeeded=False,
    recovery="engine_may_replan",
    confirmed=False,
    stage="response",
    alias="tool_0001",
):
    return ToolObservation(
        {
            "schema_id": "agent.run.sequential.tool_observation.v1",
            "schema_version": 1,
            "model_call_id": str(uuid4()),
            "tool_alias": alias,
            "settlement": "succeeded" if succeeded else "failed",
            "failure_kind": None
            if succeeded
            else "rejected"
            if stage == "proposal"
            else "provider_failed",
            "effect_certainty": "confirmed" if confirmed else "no_effect",
            "stage": stage,
            "recovery": recovery,
            "diagnostic_code": None
            if succeeded
            else "arguments_schema_invalid"
            if stage == "proposal"
            else "provider_failed",
        }
    )


class FunctionContext(RecordingSequentialContext):
    schema_id = "agent.run.sequential.provider_context.v2"
    schema_version = 2
    execution_profile = PROFILE

    def __init__(self, *, replies, observations=(), **kwargs):
        super().__init__(
            memory_mode=kwargs.pop("memory_mode", "disabled"),
            settings=kwargs.pop("settings", {}),
            **kwargs,
        )
        self.script = list(replies)
        self.observations = list(observations)
        self.transcript = ToolTranscriptHandle()
        self.tool_definitions = tuple(
            BoundToolDefinition(
                ToolHandle(),
                AgentToolDefinition.create(
                    tool_alias=f"tool_{ordinal:04}",
                    public_name="Fixture document read",
                    public_description="Read one fixture record.",
                    arguments_schema=AgentToolArgumentsSchema(
                        {
                            "type": "object",
                            "properties": {"document_id": {"type": "string", "maxLength": 64}},
                            "required": ["document_id"],
                            "additionalProperties": False,
                        }
                    ),
                ),
            )
            for ordinal in (1, 2)
        )
        self.function_calls = []
        self.proposals = []

    def invoke_bound_model_inference(self, **kwargs):
        raise AssertionError("v1 model callback must not execute")

    def invoke_bound_tool_model_inference(self, **kwargs):
        raise AssertionError("flat tool-model callback must not execute")

    def invoke_bound_composed_tool_model_inference(self, *, layout, generation, transcript=None):
        expected = None if not self.model_calls else self.transcript
        if transcript is not expected:
            raise AssertionError("transcript custody was substituted")
        self.model_calls.append(
            {"layout": layout, "generation": generation, "transcript": transcript}
        )
        self.move_roles.append("model")
        reply = self.script.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if type(reply) is int:
            proposal = ValidatedToolProposal(
                ToolProposalHandle(),
                self.tool_definitions[reply - 1].handle,
                {"document_id": "one"},
            )
            self.proposals.append(proposal)
            reply = proposal
        elif type(reply) is str:
            reply = ModelAssistantOutput(reply, "complete")
        return ToolModelCallbackResult(reply, self.transcript)

    def invoke_bound_tool(self, *, proposal, tool, arguments):
        expected = self.proposals[-1]
        if (
            proposal is not expected.handle
            or tool is not expected.tool
            or arguments is not expected.arguments
        ):
            raise AssertionError("proposal changed before invocation")
        self.function_calls.append((proposal, tool, arguments))
        self.move_roles.append("function_tool")
        observation = self.observations.pop(0)
        if isinstance(observation, BaseException):
            raise observation
        return ToolInvocationResult(
            observation,
            ToolResultHandle() if observation.payload["settlement"] == "succeeded" else None,
            self.transcript,
        )


class ComposedInputContext(FunctionContext):
    """Actual Core request construction; no invocation, provider or durable custody."""

    def __init__(self, *, memory_count, skills, **kwargs):
        super().__init__(
            memory_mode="bound",
            image_generation_available=True,
            web_search_available=True,
            memory_items=tuple(
                {"item_ordinal": i, "text": f"MEMORY_{i}", "handle": f"memory:{i}"}
                for i in range(memory_count)
            ),
            **kwargs,
        )
        self.values = {}
        self.requests = []
        self.explicit = skills
        self.reads = []

    def skill_catalog(self):
        return SkillContext.skill_catalog(self) if self.explicit else {"skills": [], "explicit": []}

    read_skill_resource = SkillContext.read_skill_resource

    def seal_base_blocks(self, blocks):
        handles = super().seal_base_blocks(blocks)
        self.values.update(
            (handle, block["text"]) for handle, block in zip(handles, blocks, strict=True)
        )
        return handles

    def seal_transient_blocks(self, blocks):
        handles = super().seal_transient_blocks(blocks)
        self.values.update(
            (handle, block["text"]) for handle, block in zip(handles, blocks, strict=True)
        )
        return handles

    def recall_bound_memory(self):
        recalled = super().recall_bound_memory()
        self.values.update((item["handle"], item["text"]) for item in recalled["items"])
        return recalled

    def invoke_bound_composed_tool_model_inference(self, *, layout, generation, transcript=None):
        from branespace.app.services.agent_tools.function_tool_model_execution import (
            _BoundFunctionToolModel,
        )
        from branespace.kernel.domain.agent_tools.definitions import tool_definition_set_digest

        model = object.__new__(_BoundFunctionToolModel)
        model.contextual = False
        model.identity = SimpleNamespace(model_id="synthetic-model")
        model.document = SimpleNamespace(
            function_tool_bindings=SimpleNamespace(
                bindings=tuple(
                    SimpleNamespace(definition=item.definition) for item in self.tool_definitions
                )
            )
        )
        digest = tool_definition_set_digest(
            "sha256:" + "1" * 64, [item.definition.payload for item in self.tool_definitions]
        )
        model.admission = SimpleNamespace(
            model_scope=SimpleNamespace(
                payload={"tool_context": {"tool_definition_set_digest": digest}}
            )
        )
        texts = tuple(self.values[handle] for handle in layout)
        self.requests.append(
            model.request(texts, (), generation, (), text_composition="ordered_text.v1")
        )
        return super().invoke_bound_composed_tool_model_inference(
            layout=layout, generation=generation, transcript=transcript
        )


class FunctionToolStrategyTests(unittest.TestCase):
    def setUp(self):
        self.previous = {
            name: sys.modules.get(name)
            for name in (
                "agentic_engine_runtime.function_tools",
                "agentic_engine_runtime.sequential",
            )
        }
        self.strategy = importlib.import_module("agentic_engine_runtime.function_tools")

    def tearDown(self):
        for name, previous in self.previous.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous

    def run_context(self, context):
        return self.strategy.handle(_request("Read the requested record."), context)

    def test_both_profiles_preserve_no_tool_turn_and_bound_memory(self):
        for profile in (PROFILE, CONTEXTUAL_PROFILE):
            with self.subTest(profile=profile):
                context = FunctionContext(
                    replies=(_final_action_document("Done."),), memory_mode="bound"
                )
                context.execution_profile = profile
                result = self.run_context(context)
                self.assertEqual(result["output"][0]["text"], "Done.")
                self.assertEqual(context.move_roles, ["memory", "model"])
                self.assertEqual(context.function_calls, [])

    def test_optional_attachment_profile_keeps_no_tool_turn_and_bound_memory(self):
        context = FunctionContext(replies=(_final_action_document("Done."),), memory_mode="bound")
        context.execution_profile = OPTIONAL_CONTEXTUAL_PROFILE
        # Attachments remain Core-private, outside the exact public Agent request.
        request = _request("Complete this exact goal.")
        result = self.strategy.handle(request, context)
        self.assertEqual(result["output"][0]["text"], "Done.")
        self.assertEqual(context.move_roles, ["memory", "model"])
        self.assertEqual(context.function_calls, [])
        self.assertEqual(context.sealed_blocks[0][0]["text"], "Complete this exact goal.")

    def test_optional_attachment_profile_keeps_tool_exchange_and_finalizer(self):
        context = FunctionContext(
            replies=(1, _final_action_document("Draft."), _final_action_document("Verified.")),
            observations=(_observation(succeeded=True),),
        )
        context.execution_profile = OPTIONAL_CONTEXTUAL_PROFILE
        result = self.run_context(context)
        self.assertEqual(result["output"][0]["text"], "Verified.")
        self.assertEqual(context.move_roles, ["model", "function_tool", "model", "model"])
        self.assertEqual(len(context.function_calls), 1)
        self.assertTrue(
            all(call["transcript"] is context.transcript for call in context.model_calls[1:])
        )

    def test_known_failure_can_replan_call_again_and_review_complete_exchange(self):
        context = FunctionContext(
            replies=(
                1,
                1,
                _final_action_document("Draft."),
                _final_action_document("Verified limitation."),
            ),
            observations=(_observation(), _observation(succeeded=True)),
            activity_available=True,
        )
        result = self.run_context(context)
        self.assertEqual(result["output"][0]["text"], "Verified limitation.")
        self.assertEqual(
            context.move_roles,
            ["model", "function_tool", "model", "function_tool", "model", "model"],
        )
        self.assertIsNot(context.function_calls[0][0], context.function_calls[1][0])
        dossier = str(context.transient_seals)
        self.assertIn("provider_failed", dossier)
        self.assertIn("succeeded", dossier)
        self.assertNotIn("document_id", dossier)
        self.assertFalse(any(kind.startswith("tool_") for kind, _ in context.activity))
        self.assertTrue(
            all(call["transcript"] is context.transcript for call in context.model_calls[1:])
        )

    def test_rejected_proposal_creates_no_tool_operation_and_can_be_repaired(self):
        context = FunctionContext(
            replies=(
                _observation(stage="proposal", recovery="repair_arguments"),
                1,
                _final_action_document("Draft."),
                _final_action_document("Done."),
            ),
            observations=(_observation(succeeded=True),),
        )
        self.run_context(context)
        self.assertEqual(len(context.function_calls), 1)
        self.assertEqual(context.move_roles[:3], ["model", "model", "function_tool"])

    def test_disablement_preserves_other_tool_and_rejects_invalid_host_reproposal(self):
        for second_tool in (1, 2):
            with self.subTest(second_tool=second_tool):
                context = FunctionContext(
                    replies=(
                        1,
                        second_tool,
                        _final_action_document("Draft."),
                        _final_action_document("Done."),
                    ),
                    observations=(
                        _observation(recovery="tool_disabled_for_run"),
                        _observation(succeeded=True, alias="tool_0002"),
                    ),
                )
                if second_tool == 1:
                    with self.assertRaisesRegex(RuntimeError, "disabled"):
                        self.run_context(context)
                    self.assertEqual(len(context.function_calls), 1)
                else:
                    self.assertEqual(self.run_context(context)["output"][0]["text"], "Done.")
                    self.assertEqual(len(context.function_calls), 2)

    def test_confirmed_effect_failure_permits_only_final_response_construction(self):
        for next_reply in (
            _final_action_document("Partial."),
            2,
            _computer_action_document(
                {
                    "schema_version": 1,
                    "executable": "/bin/printf",
                    "arguments": ["again"],
                    "cwd": "/tmp",
                }
            ),
        ):
            with self.subTest(next_reply=next_reply):
                context = FunctionContext(
                    replies=(1, next_reply, _final_action_document("Known partial result.")),
                    observations=(_observation(confirmed=True, recovery="stop"),),
                )
                if next_reply == _final_action_document("Partial."):
                    result = self.run_context(context)
                    self.assertEqual(result["output"][0]["text"], "Known partial result.")
                    self.assertIn("recovery: stop", str(context.transient_seals))
                else:
                    with self.assertRaises(RuntimeError):
                        self.run_context(context)
                self.assertEqual(len(context.function_calls), 1)
                self.assertEqual(context.computer_calls, [])

    def test_uncertainty_or_integrity_failure_stops_without_another_model_or_tool(self):
        for error in (RuntimeError("tool outcome unknown"), ValueError("IPC lost")):
            context = FunctionContext(replies=(1,), observations=(error,))
            with self.assertRaises(type(error)) as raised:
                self.run_context(context)
            self.assertIs(raised.exception, error)
            self.assertEqual(context.move_roles, ["model", "function_tool"])
            self.assertEqual(len(context.model_calls), 1)

    def test_finalizer_function_proposal_is_never_dispatched_or_repaired(self):
        context = FunctionContext(
            replies=(1, _final_action_document("Draft."), 2),
            observations=(_observation(succeeded=True),),
        )
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(len(context.function_calls), 1)
        self.assertEqual(len(context.model_calls), 3)

    def test_finalizer_can_repair_assistant_grammar_without_dispatch(self):
        context = FunctionContext(
            replies=(
                1,
                _final_action_document("Draft."),
                "invalid JSON",
                _final_action_document("Reviewed."),
            ),
            observations=(_observation(succeeded=True),),
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
        self.assertEqual(len(context.function_calls), 1)

    def test_native_computer_and_function_tools_keep_separate_callbacks(self):
        command = {
            "schema_version": 1,
            "executable": "/bin/printf",
            "arguments": ["hello"],
            "cwd": "/tmp",
        }
        context = FunctionContext(
            replies=(
                _computer_action_document(command),
                1,
                _final_action_document("Draft."),
                _final_action_document("Done."),
            ),
            observations=(_observation(succeeded=True),),
        )
        self.run_context(context)
        self.assertEqual(context.computer_calls, [command])
        self.assertEqual(len(context.function_calls), 1)
        self.assertEqual(
            context.move_roles, ["model", "computer", "model", "function_tool", "model", "model"]
        )

    def test_move_limit_reserves_both_post_tool_model_calls(self):
        context = FunctionContext(replies=(1,), observations=(), settings={"max_moves": 3})
        with self.assertRaisesRegex(RuntimeError, "move limit is insufficient"):
            self.run_context(context)
        self.assertEqual(context.function_calls, [])

    def test_fixed_model_budget_reserves_completion_review_before_tool_dispatch(self):
        rejections = tuple(
            _observation(stage="proposal", recovery="repair_arguments") for _ in range(31)
        )
        context = FunctionContext(replies=(*rejections, 1))
        with self.assertRaisesRegex(RuntimeError, "continuation is unavailable"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 32)
        self.assertEqual(context.function_calls, [])

    def test_composed_inputs_preserve_memory_goals_skills_and_later_layouts(self):
        for memory_count, goal_count, skills in ((8, 1, False), (17, 32, True), (32, 32, True)):
            with self.subTest(memory_count=memory_count, goals=goal_count, skills=skills):
                context = ComposedInputContext(
                    memory_count=memory_count,
                    skills=skills,
                    replies=(1, _final_action_document("Draft."), _final_action_document("Done.")),
                    observations=(_observation(succeeded=True),),
                )
                metadata = {
                    "branespace.conversation_turn.v1": _conversation_turn_metadata(),
                    "branespace.conversation_context.v1": {
                        "schema_version": 1,
                        "truncated": False,
                        "messages": (
                            {"role": "user", "content": ({"type": "text", "text": "HISTORY"},)},
                        ),
                    },
                    "branespace.operation_workspace.v1": {
                        "schema_version": 1,
                        "working_directory": "/synthetic/work",
                        "input_directory": "/synthetic/inputs",
                        "output_directory": "/synthetic/outputs",
                        "input_files": (),
                        "output_limits": {
                            "max_files": 4,
                            "max_file_bytes": 786432,
                            "max_aggregate_bytes": 2097152,
                        },
                    },
                }
                goals = tuple(f"GOAL_{i}" for i in range(goal_count))
                result = self.strategy.handle(_request(*goals, metadata=metadata), context)
                self.assertEqual(result["output"][0]["text"], "Done.")
                self.assertEqual(len(context.requests), 3)
                first_layout = context.model_calls[0]["layout"]
                if memory_count == 8:
                    self.assertEqual(len(first_layout), 17)
                memories = tuple(f"memory:{i}" for i in range(memory_count))
                bases = tuple(f"base:{i}" for i in range(goal_count))
                self.assertEqual(
                    tuple(h for h in first_layout if h.startswith("memory:")), memories
                )
                self.assertEqual(first_layout[-goal_count:], bases)
                self.assertEqual(tuple(context.values[h] for h in bases), goals)
                self.assertTrue(
                    all(first_layout.index(h) < first_layout.index(bases[0]) for h in memories)
                )
                transient_texts = [
                    block["text"] for blocks in context.transient_seals for block in blocks
                ]
                self.assertFalse(any(context.values[h] in transient_texts for h in memories))
                self.assertEqual(len(context.reads), int(skills))
                if skills:
                    self.assertIn(
                        "UNIQUE_SKILL_INSTRUCTION", context.requests[0].payload["input"][0]["text"]
                    )
                for call, request in zip(context.model_calls, context.requests, strict=True):
                    self.assertEqual(call["layout"][: len(first_layout)], first_layout)
                    self.assertEqual(len(request.payload["input"]), 1)
                    self.assertEqual(
                        request.payload["input"][0]["text"],
                        "\n\n".join(context.values[h] for h in call["layout"]),
                    )
                self.assertIsNone(context.model_calls[0]["transcript"])
                self.assertTrue(
                    all(
                        call["transcript"] is context.transcript for call in context.model_calls[1:]
                    )
                )
                self.assertGreater(len(context.model_calls[-1]["layout"]), len(first_layout))

    def test_composed_callback_unavailable_never_falls_back_to_flat_callback(self):
        context = FunctionContext(replies=(_final_action_document("Must not run."),))
        context.invoke_bound_composed_tool_model_inference = None
        with self.assertRaisesRegex(RuntimeError, "composed model input is unavailable"):
            self.run_context(context)
        self.assertEqual(context.model_calls, [])
        self.assertEqual(context.function_calls, [])

    def test_handler_rejects_legacy_or_forged_context_before_sealing_or_calling(self):
        for field, value in (
            ("schema_version", True),
            ("schema_id", "v1"),
            ("execution_profile", "unknown"),
        ):
            context = FunctionContext(replies=())
            setattr(context, field, value)
            with self.assertRaisesRegex(RuntimeError, "profile is unavailable"):
                self.run_context(context)
            self.assertEqual(context.sealed_blocks, [])
            self.assertEqual(context.model_calls, [])


class CoreFunctionToolsWorkerExecutionTests(unittest.TestCase):
    def test_exact_engine_bytes_use_v2_ipc_private_custody_and_completion_review(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from tests.test_sequential_runtime_provider import _core_sequential_runtime_support

        _core_sequential_runtime_support()
        from branespace.app.runtime.agent_run_worker import launch_agent_run_sequential_worker
        from branespace.app.runtime.agent_run_worker_recipe import (
            AgentRunSequentialWorkerLaunchRecipe,
        )
        from branespace.app.runtime.agent_run_worker_semantic_protocol import (
            AgentRunSequentialWorkerSemanticInput,
        )
        from branespace.kernel.domain.agent_tools.definitions import tool_definition_set_digest
        from branespace.kernel.domain.substrate.json_values import to_json_compatible
        from tests.integration.agents.function_tools.test_worker_custody_protocol import CustodyHost
        from tests.integration.extensions.runtime_agents.test_sequential_agent_worker_protocol import (
            _semantic_input,
        )
        from tests.support.agents.sequential_worker import stage_sequential_worker_recipe
        from tests.unit.app.services.agent_tools.test_function_tool_custody import PRIVATE

        class EngineHost(CustodyHost):
            def invoke_bound_composed_tool_model_inference(self, *, operation_ordinal, payload):
                response = super().invoke_bound_tool_model_inference(
                    operation_ordinal=operation_ordinal, payload=payload
                )
                if response["response_kind"] == "assistant":
                    response["assistant_text"] = _final_action_document(
                        "Draft." if self.model_count == 2 else "Reviewed known tool observation."
                    )
                return response

        project = Path(__file__).resolve().parents[1]
        sources = {
            str(path.relative_to(project)): path.read_text()
            for path in (project / "agentic_engine_runtime").glob("*.py")
        }
        for outcome in ("succeeded", "failed", "interrupt"):
            with self.subTest(outcome=outcome), TemporaryDirectory() as temporary:
                home, recipe = stage_sequential_worker_recipe(
                    Path(temporary), sources, module_name="agentic_engine_runtime.function_tools"
                )
                recipe = AgentRunSequentialWorkerLaunchRecipe(
                    provider_id=recipe.provider_id,
                    provider_plugin_id=recipe.provider_plugin_id,
                    activated_manifest_digest=recipe.activated_manifest_digest,
                    runtime_artifact_revision=recipe.runtime_artifact_revision,
                    runtime_artifact_paths=recipe.runtime_artifact_paths,
                    staged_module_name=recipe.staged_module_name,
                    handler_name=recipe.handler_name,
                    execution_profile=PROFILE,
                )
                host = EngineHost(outcome)
                definitions = [
                    item.definition.payload for item in host.custody.worker_definitions()
                ]
                root = host.scope.payload["tool_context"]["saved_profile_tool_binding_set_digest"]
                old = _semantic_input()
                provider_context = to_json_compatible(old.provider_context) | {
                    "schema_id": "agent.run.sequential.provider_context.v2",
                    "schema_version": 2,
                    "execution_profile": PROFILE,
                    "tool_definitions": definitions,
                    "tool_binding_set_digest": root,
                    "tool_definition_set_digest": tool_definition_set_digest(root, definitions),
                    "image_generation_available": False,
                    "web_search_available": False,
                }
                semantic = AgentRunSequentialWorkerSemanticInput(
                    request=old.request,
                    provider_context=provider_context,
                    run_id=old.run_id,
                    session_id=old.session_id,
                )
                session = launch_agent_run_sequential_worker(app_home=home, recipe=recipe)
                try:
                    if outcome == "interrupt":
                        with self.assertRaises(RuntimeError):
                            session.execute(semantic_input=semantic, host_callbacks=host)
                        self.assertEqual(host.model_count, 1)
                    else:
                        result = session.execute(semantic_input=semantic, host_callbacks=host)
                        self.assertEqual(result.text_outputs, ("Reviewed known tool observation.",))
                        self.assertEqual(host.model_count, 3)
                        session.close()
                        self.assertIsNotNone(session.clean_termination_evidence)
                        for exchange in host.sent_model_exchanges[1:]:
                            self.assertEqual(
                                [item["kind"] for item in exchange],
                                ["proposal", "success" if outcome == "succeeded" else "failure"],
                            )
                        self.assertNotIn(PRIVATE, str(host.operations))
                        if outcome == "succeeded":
                            self.assertIn(PRIVATE, str(host.sent_model_exchanges[2]))
                    self.assertNotIn("model_inference", [item[0] for item in host.operations])
                    self.assertEqual(sum(item[0] == "tool_use" for item in host.operations), 1)
                    self.assertNotIn("agentic_engine_runtime.function_tools", sys.modules)
                    self.assertNotIn("agentic_engine_runtime.sequential", sys.modules)
                finally:
                    session.terminate()
                    host.custody.close()
