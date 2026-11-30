"""Real SDK value admission through the Engine's unchanged strategy loop; no effects."""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from uuid import uuid4

from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelAssistantOutput
from branespace.plugin_api.runtime.agent_tool_execution_context_v1.unified import (
    UnifiedToolModelCallbackResult,
    ValidatedOperationProposal,
)
from tests import test_function_tool_runtime_provider as function_fixture
from tests.test_operating_preferences import InstructionInputContext
from tests.test_sequential_runtime_provider import (
    _computer_action_document,
    _computer_request,
    _final_action_document,
    _request,
)
from tests.test_skills import IDENTITY
from tests.test_skills import Context as SkillFixture

PROFILE = "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4"


def proposal(operation, arguments):
    return ValidatedOperationProposal(operation, arguments, str(uuid4()))


class UnifiedContext(InstructionInputContext):
    execution_profile = PROFILE
    computer_artifact_acquisition_available = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.memory_mode = "disabled"
        self.native_pending = None
        self.acquisitions = []

    def invoke_bound_instruction_tool_model_inference(
        self, *, instructions, layout, generation, transcript=None
    ):
        if self.native_pending is not None:
            raise AssertionError("a native proposal was not consumed")
        expected = None if not self.model_calls else self.transcript
        if transcript is not expected or set(instructions) & set(layout):
            raise AssertionError("model custody changed")
        self.model_calls.append(
            {
                "instructions": instructions,
                "instruction_text": "\n\n".join(self.values[h] for h in instructions),
                "context_text": "\n\n".join(self.values[h] for h in layout),
                "layout": layout,
                "generation": generation,
                "transcript": transcript,
            }
        )
        self.move_roles.append("model")
        reply = self.script.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if type(reply) is int:
            reply = function_fixture.ValidatedToolProposal(
                function_fixture.ToolProposalHandle(),
                self.tool_definitions[reply - 1].handle,
                {"document_id": "one"},
            )
            self.proposals.append(reply)
        elif type(reply) is str:
            reply = ModelAssistantOutput(reply, "complete")
        elif type(reply) is ValidatedOperationProposal:
            self.native_pending = reply
        return UnifiedToolModelCallbackResult(reply, self.transcript)

    def consume(self, operation, arguments):
        if (
            self.native_pending is None
            or self.native_pending.operation != operation
            or self.native_pending.arguments != arguments
        ):
            raise AssertionError("native proposal changed before callback")
        self.native_pending = None

    def execute_bound_computer(self, *, request):
        self.consume("computer.execute", request)
        return super().execute_bound_computer(request=request)

    def generate_bound_image(self, *, prompt, display_name):
        self.consume("image.generate", {"prompt": prompt, "display_name": display_name})
        return super().generate_bound_image(prompt=prompt, display_name=display_name)

    def search_bound_web(self, *, query):
        self.consume("web.search", {"query": query})
        return super().search_bound_web(query=query)

    def acquire_computer_artifact(self, request):
        self.consume("computer.acquire_artifact", request)
        self.acquisitions.append(dict(request))
        return {
            "schema_version": 1,
            "state": "admitted",
            "artifact": {
                "artifact_id": str(uuid4()),
                "version_id": str(uuid4()),
                "display_name": "selected.png",
                "media_type": "image/png",
                "content_size_bytes": 15,
            },
        }

    def read_skill_resource(self, *, skill_id, path):
        if self.model_calls:
            self.consume("skill.read", {"skill_id": skill_id, "path": path})
        return SkillFixture.read_skill_resource(self, skill_id=skill_id, path=path)


class UnifiedStrategyTests(unittest.TestCase):
    def setUp(self):
        names = (
            "agentic_engine_runtime.unified_tools",
            "agentic_engine_runtime.function_tools",
            "agentic_engine_runtime.sequential",
        )
        self.previous = {name: sys.modules.get(name) for name in names}
        self.strategy = importlib.import_module(names[0])

    def tearDown(self):
        for name, previous in self.previous.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous

    def run_context(self, context, *, skills=False):
        metadata = {"branespace.conversation_turn.v1": {}} if skills else {}
        return self.strategy.handle(_request("CURRENT_GOAL", metadata=metadata), context)

    def test_json_looking_assistant_output_is_never_an_effect(self):
        for operation, arguments in (
            ("computer.execute", _computer_request("literal")),
            ("image.generate", {"prompt": "sky", "display_name": "sky.webp"}),
            ("web.search", {"query": "sky"}),
            ("computer.acquire_artifact", {"schema_version": 1, "path": "/fixture/selected.png"}),
            ("skill.read", {"skill_id": IDENTITY, "path": "SKILL.md"}),
        ):
            with self.subTest(operation=operation):
                text = json.dumps(
                    {
                        "schema_id": "agentic_engine.action.v1",
                        "schema_version": 1,
                        "action": operation,
                        "request": arguments,
                    }
                )
                context = UnifiedContext(replies=(text,))
                self.assertEqual(
                    self.run_context(context)["output"], [{"type": "text", "text": text}]
                )
                self.assertEqual(context.move_roles, ["model"])
                self.assertEqual(context.computer_calls + context.acquisitions, [])
                self.assertEqual(context.image_generation_calls + context.web_search_calls, [])
                self.assertEqual(context.function_calls + context.reads, [])

    def test_all_five_typed_operations_use_the_existing_callbacks(self):
        cases = (
            ("computer.execute", _computer_request("literal"), "computer_calls"),
            (
                "image.generate",
                {"prompt": "sky", "display_name": "sky.webp"},
                "image_generation_calls",
            ),
            ("web.search", {"query": "sky"}, "web_search_calls"),
            (
                "computer.acquire_artifact",
                {"schema_version": 1, "path": "/fixture/selected.png"},
                "acquisitions",
            ),
            ("skill.read", {"skill_id": IDENTITY, "path": "SKILL.md"}, "reads"),
        )
        for operation, arguments, recorder in cases:
            with self.subTest(operation=operation):
                skill = operation == "skill.read"
                context = UnifiedContext(
                    replies=(proposal(operation, arguments), "Draft.", "Reviewed."), skills=skill
                )
                result = self.run_context(context, skills=skill)
                direct = skill or operation == "computer.acquire_artifact"
                self.assertEqual(result["output"][0]["text"], "Draft." if direct else "Reviewed.")
                self.assertEqual(len(getattr(context, recorder)), 2 if skill else 1)
                self.assertIsNone(context.native_pending)
                self.assertTrue(
                    all(
                        call["transcript"] is context.transcript for call in context.model_calls[1:]
                    )
                )
                # Host transcript owns native observations; no second JSON action/result layout.
                self.assertNotIn("[Branespace assistant action]", str(context.transient_seals))
                self.assertNotIn("agentic_engine.action.v1", str(context.transient_seals))
                if skill:
                    self.assertEqual(
                        str(context.transient_seals).count("UNIQUE_SKILL_INSTRUCTION"), 1
                    )

    def test_visual_recognition_finishes_on_the_call_with_the_image(self):
        take_image = proposal(
            "computer.acquire_artifact", {"schema_version": 1, "path": "/fixture/selected.png"}
        )
        answer = "A red tram at a station. I cannot reliably identify the game."
        context = UnifiedContext(replies=(take_image, answer))
        result = self.strategy.handle(_request("Can you recognize this screenshot?"), context)
        self.assertEqual(result["output"][0]["text"], answer)
        self.assertEqual(len(context.model_calls), 2)
        self.assertEqual(context.web_search_calls, [])
        self.assertEqual(len(context.acquisitions), 1)
        visual_review = "Review the whole current request against the image"
        self.assertNotIn(visual_review, context.model_calls[0]["instruction_text"])
        self.assertIn(visual_review, context.model_calls[1]["instruction_text"])
        self.assertNotIn(visual_review, context.model_calls[1]["context_text"])

    def test_corrected_proposals_do_not_reopen_completed_visual_work(self):
        take_image = proposal(
            "computer.acquire_artifact", {"schema_version": 1, "path": "/fixture/selected.png"}
        )
        context = UnifiedContext(
            replies=(
                self.rejected("proposal_mixed_output"),
                take_image,
                self.rejected("proposal_mixed_output"),
                "The screenshot shows a red tram.",
            )
        )
        result = self.strategy.handle(_request("Describe the screenshot."), context)
        self.assertEqual(result["output"][0]["text"], "The screenshot shows a red tram.")
        self.assertEqual(len(context.model_calls), 4)
        self.assertEqual(len(context.acquisitions), 1)
        self.assertEqual(context.web_search_calls, [])
        self.assertIn(
            "Review the whole current request against the image",
            context.model_calls[-1]["instruction_text"],
        )

    def test_image_admission_after_other_tool_work_preserves_completion_review(self):
        context = UnifiedContext(
            replies=(
                proposal("computer.execute", _computer_request("inspect")),
                proposal(
                    "computer.acquire_artifact",
                    {"schema_version": 1, "path": "/fixture/selected.png"},
                ),
                "A red tram.",
                "The folder contains one image showing a red tram.",
            ),
        )
        result = self.strategy.handle(
            _request("List the files and describe the selected image."), context
        )
        self.assertEqual(
            result["output"][0]["text"], "The folder contains one image showing a red tram."
        )
        self.assertEqual(len(context.model_calls), 4)
        self.assertEqual(len(context.computer_calls), 1)
        self.assertEqual(len(context.acquisitions), 1)
        visual_review = "Review the whole current request against the image"
        self.assertNotIn(visual_review, context.model_calls[2]["instruction_text"])
        self.assertIn("Branespace completion review", context.model_calls[-1]["instruction_text"])

    def test_visual_research_requested_by_user_can_continue_and_reviews_sources_once(self):
        context = UnifiedContext(
            replies=(
                proposal(
                    "computer.acquire_artifact",
                    {"schema_version": 1, "path": "/fixture/selected.png"},
                ),
                proposal("web.search", {"query": "publisher of the game shown"}),
                proposal("web.search", {"query": "the original release date"}),
                "Both findings with sources.",
            )
        )
        result = self.strategy.handle(
            _request("Inspect the screenshot, then research its publisher and release date."),
            context,
        )
        self.assertEqual(result["output"][0]["text"], "Both findings with sources.")
        self.assertEqual(len(context.web_search_calls), 2)
        self.assertEqual(len(context.model_calls), 4)
        for call in context.model_calls[2:]:
            self.assertEqual(
                call["instruction_text"].count("Review the current request against the Web answer"),
                1,
            )
            self.assertNotIn("Bound public-web evidence.", call["context_text"])
            self.assertIs(call["transcript"], context.transcript)

    def test_catalogue_and_pagination_guidance_reaches_planning_and_review(self):
        context = UnifiedContext(
            replies=(1, "Found the requested entries.", "Found the requested entries."),
            observations=(function_fixture._observation(succeeded=True),),
        )
        self.assertEqual(
            self.run_context(context)["output"][0]["text"], "Found the requested entries."
        )
        self.assertEqual(len(context.model_calls), 3)
        for call in context.model_calls:
            self.assertIn("If it is missing, explain", call["instruction_text"])
            self.assertIn(
                "Do not search the computer for the missing integration", call["instruction_text"]
            )
            self.assertIn("Once the list covers the requested scope", call["instruction_text"])
            self.assertIn("remaining page", call["instruction_text"])
            self.assertIn("An empty collection is a valid result", call["instruction_text"])
        self.assertEqual(len(context.function_calls), 1)

    def test_completion_review_can_continue_then_reviews_actual_results(self):
        command = _computer_request("inspect")
        context = UnifiedContext(
            replies=(
                proposal("computer.execute", command),
                "Only inspected.",
                proposal("web.search", {"query": "remaining work"}),
                "Draft after both.",
                "Completed with evidence.",
            )
        )
        result = self.run_context(context)
        self.assertEqual(result["output"][0]["text"], "Completed with evidence.")
        self.assertEqual(len(context.model_calls), 5)
        self.assertEqual(context.computer_calls, [command])
        self.assertEqual(context.web_search_calls, [{"query": "remaining work"}])
        self.assertIn("completion review", context.model_calls[2]["instruction_text"])
        self.assertNotIn("completion review", context.model_calls[3]["instruction_text"])
        self.assertIn('"computer_operations":[{', context.model_calls[-1]["context_text"])
        final_review = context.model_calls[-1]
        self.assertIn(
            '"web_search_operations":[{"operation_ordinal":1,"source_count":1}',
            final_review["context_text"],
        )
        self.assertNotIn("Bound public-web evidence.", final_review["context_text"])
        self.assertNotIn("https://example.test/source", final_review["context_text"])
        self.assertIs(final_review["transcript"], context.transcript)
        self.assertNotIn("Only inspected.", context.model_calls[3]["context_text"])

    def test_generic_function_and_recovery_share_the_same_transcript(self):
        context = UnifiedContext(
            replies=(
                function_fixture._observation(stage="proposal", recovery="repair_arguments"),
                1,
                "Draft.",
                "Reviewed.",
            ),
            observations=(function_fixture._observation(succeeded=True),),
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
        self.assertEqual(len(context.function_calls), 1)
        self.assertIn("arguments_schema_invalid", context.model_calls[1]["instruction_text"])
        for call in context.model_calls:
            self.assertNotIn("action JSON", call["instruction_text"])
            self.assertNotIn("agentic_engine.action.v1", call["instruction_text"])

    def test_native_effect_keeps_the_captured_model_continuation_budget(self):
        context = UnifiedContext(
            replies=(proposal("computer.execute", _computer_request("inspect")),),
            maximum_model_rounds=2,
        )
        with self.assertRaisesRegex(RuntimeError, "continuation is unavailable"):
            self.run_context(context)
        self.assertEqual(context.computer_calls, [])
        self.assertEqual(len(context.model_calls), 1)

    def test_budget_final_only_review_cannot_dispatch_a_native_proposal(self):
        context = UnifiedContext(
            replies=(
                proposal("computer.execute", _computer_request("inspect")),
                "Draft.",
                proposal("web.search", {"query": "too late"}),
            ),
            maximum_model_rounds=3,
        )
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(len(context.computer_calls), 1)
        self.assertEqual(context.web_search_calls, [])
        self.assertIn("final response only", context.model_calls[-1]["instruction_text"])
        self.assertNotIn("agentic_engine.action.v1", context.model_calls[-1]["instruction_text"])

    def test_recovery_stop_cannot_dispatch_a_native_proposal(self):
        context = UnifiedContext(
            replies=(
                function_fixture._observation(recovery="stop", stage="proposal"),
                proposal("computer.execute", _computer_request("too late")),
            )
        )
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(context.computer_calls, [])

    def test_unknown_callback_failure_stops_without_retry_or_fabricated_final(self):
        def fail(*, request):
            raise RuntimeError("synthetic unknown operation")

        context = UnifiedContext(
            replies=(
                proposal("computer.execute", _computer_request("inspect")),
                "Must not run.",
            )
        )
        context.execute_bound_computer = fail
        with self.assertRaisesRegex(RuntimeError, "synthetic unknown"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 1)

    @staticmethod
    def rejected(code="proposal_malformed"):
        value = dict(
            function_fixture._observation(stage="proposal", recovery="repair_arguments").payload
        )
        value.update(
            diagnostic_code=code,
            tool_alias="unknown" if code == "proposal_malformed" else "tool_0001",
        )
        return function_fixture.ToolObservation(value)

    def test_no_effect_rejections_reserve_the_last_two_model_rounds(self):
        context = UnifiedContext(
            replies=(
                *(self.rejected("arguments_schema_invalid") for _ in range(3)),
                "Limited draft.",
                "Limited final.",
            ),
            maximum_model_rounds=5,
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Limited final.")
        self.assertEqual(len(context.model_calls), 5)
        for call in context.model_calls[3:]:
            self.assertIn("final response only", call["instruction_text"])

    def test_rejection_on_last_permitted_planning_attempt_does_not_exceed_budget(self):
        context = UnifiedContext(
            replies=(
                self.rejected("arguments_schema_invalid"),
                self.rejected("arguments_schema_invalid"),
            ),
            maximum_model_rounds=3,
        )
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 2)

    def test_exhausted_allowance_is_rejected_before_the_model_callback(self):
        context = UnifiedContext(replies=("First.",), maximum_model_rounds=1)
        state = self.strategy._UnifiedFunctionTools(
            context.tool_definitions, maximum_model_rounds=1, instruction_aware=True
        )
        try:
            state.admit_model(state.invoke_model(context, layout=(), generation={}))
            with self.assertRaisesRegex(RuntimeError, "model allowance is exhausted"):
                state.invoke_model(context, layout=(), generation={})
            self.assertEqual(len(context.model_calls), 1)
        finally:
            state.close()

    def test_v3_two_round_no_tool_format_repair_keeps_direct_answer(self):
        legacy = importlib.import_module("agentic_engine_runtime.function_tools")
        context = InstructionInputContext(
            replies=("not valid JSON", _final_action_document("Done.")),
            maximum_model_rounds=2,
        )
        result = legacy.handle(_request("CURRENT_GOAL"), context)
        self.assertEqual(result["output"][0]["text"], "Done.")
        self.assertEqual(len(context.model_calls), 2)
        self.assertEqual(context.function_calls + context.computer_calls, [])

    def test_two_round_skill_read_keeps_direct_answer_without_completion_review(self):
        context = UnifiedContext(
            replies=(
                proposal("skill.read", {"skill_id": IDENTITY, "path": "SKILL.md"}),
                "Direct after skill.",
            ),
            maximum_model_rounds=2,
            skills=True,
        )
        result = self.run_context(context, skills=True)
        self.assertEqual(result["output"][0]["text"], "Direct after skill.")
        self.assertEqual(len(context.model_calls), 2)
        self.assertIsNone(context.native_pending)

    def test_single_round_rejection_stops_before_a_second_model_callback(self):
        context = UnifiedContext(replies=(self.rejected(),), maximum_model_rounds=1)
        with self.assertRaisesRegex(RuntimeError, "cannot reserve completion review"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 1)

    def test_v3_retains_its_action_parser_and_rejects_new_callback_wrapper(self):
        legacy = importlib.import_module("agentic_engine_runtime.function_tools")
        command = _computer_request("legacy")
        context = InstructionInputContext(
            replies=(
                _computer_action_document(command),
                _final_action_document("Draft."),
                _final_action_document("Reviewed."),
            )
        )
        result = legacy.handle(_request("CURRENT_GOAL"), context)
        self.assertEqual(result["output"][0]["text"], "Reviewed.")
        self.assertEqual(context.computer_calls, [command])
        unified = UnifiedContext(replies=("Must not run.",))
        unified.execution_profile = context.execution_profile
        with self.assertRaisesRegex(RuntimeError, "function-tool callback is invalid"):
            legacy.handle(_request("CURRENT_GOAL"), unified)
        self.assertEqual(unified.computer_calls, [])

    def test_v4_rejects_legacy_profile_or_missing_instruction_callback_before_work(self):
        for field, value in (
            ("execution_profile", function_fixture.OPTIONAL_CONTEXTUAL_PROFILE),
            ("invoke_bound_instruction_tool_model_inference", None),
        ):
            context = UnifiedContext(replies=())
            setattr(context, field, value)
            with self.assertRaisesRegex(RuntimeError, "profile is unavailable"):
                self.run_context(context)
            self.assertEqual(context.events, [])
