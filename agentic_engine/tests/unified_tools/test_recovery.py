"""Bounded no-effect proposal correction and final-only completion policy."""

import importlib
import json
import unittest

from tests import test_function_tool_runtime_provider as function_fixture
from tests.test_operating_preferences import InstructionInputContext
from tests.test_sequential_runtime_provider import (
    _computer_action_document,
    _computer_request,
    _final_action_document,
    _request,
)
from tests.unified_tools import test_adapter as adapter


def rejected(code="proposal_malformed", *, recovery="repair_arguments"):
    value = dict(function_fixture._observation(stage="proposal", recovery=recovery).payload)
    value.update(
        diagnostic_code=code,
        tool_alias="unknown"
        if code.startswith("proposal_") or code == "unknown_tool_alias"
        else "tool_0001",
    )
    return function_fixture.ToolObservation(value)


def document_context(*, names=("app.describe", "app.propose"), **options):
    context = adapter.UnifiedContext(**options)
    context.tool_definitions = tuple(
        function_fixture.BoundToolDefinition(
            item.handle,
            function_fixture.AgentToolDefinition.create(
                tool_alias=item.definition.payload["tool_alias"],
                public_name=name,
                public_description="Fixture operation",
                arguments_schema=function_fixture.AgentToolArgumentsSchema(
                    json.loads(item.definition.payload["arguments_schema_canonical_json"])
                ),
            ),
        )
        for item, name in zip(context.tool_definitions, names, strict=True)
    )
    return context


class ProposalRecoveryTests(unittest.TestCase):
    def setUp(self):
        owner = adapter.UnifiedStrategyTests()
        owner.setUp()
        self.addCleanup(owner.tearDown)
        self.strategy = owner.strategy
        self.legacy = importlib.import_module("agentic_engine_runtime.function_tools")

    def run_context(self, context):
        handler = (
            self.strategy.handle
            if context.execution_profile == adapter.PROFILE
            else self.legacy.handle
        )
        return handler(_request("CURRENT_GOAL"), context)

    def test_live_edit_planning_and_malformed_repair_use_small_complete_previews(self):
        with self.subTest(initial_answer="direct answer or unfinished request"):
            self.check_initial_document_draft()
        with self.subTest(initial_answer="limited or failed review"):
            self.check_initial_review_limits()
        for names in (("app.describe", "app.propose"), ("app.describe", "Other"), ("A", "B")):
            with self.subTest(names=names):
                context = document_context(names=names, replies=(rejected(), "Draft.", "Reviewed."))
                self.run_context(context)
                first, repair, review = context.model_calls
                if names == ("app.describe", "app.propose"):
                    self.assertIn("app.describe first", first["instruction_text"])
                    self.assertIn("blank", first["instruction_text"])
                    self.assertIn("pending preview", first["instruction_text"])
                    for call in (first, review):
                        self.assertIn("exact names on the document items", call["instruction_text"])
                        self.assertIn("follow the next page", call["instruction_text"])
                        self.assertIn("report it as unverified", call["instruction_text"])
                        self.assertIn(
                            "only reads to verify the same preview", call["instruction_text"]
                        )
                else:
                    for call in (first, review):
                        self.assertNotIn("app.describe", call["instruction_text"])
                self.assertIn("smaller complete", repair["instruction_text"])
                self.assertEqual(context.function_calls, [])
                rule = "Limit document verification to the requested fields"
                self.assertNotIn(rule, review["instruction_text"])
                for rounds, tool in ((8, 1), (3, 1), (8, 2)):
                    with self.subTest(rounds=rounds, tool=tool):
                        checked = adapter.UnifiedContext(
                            replies=(tool, "Draft.", "Reviewed."),
                            maximum_model_rounds=rounds,
                            observations=(
                                function_fixture._observation(
                                    succeeded=True, alias=f"tool_{tool:04}"
                                ),
                            ),
                        )
                        checked.tool_definitions = context.tool_definitions
                        self.run_context(checked)
                        first_call, draft_call, review_call = checked.model_calls
                        self.assertNotIn(rule, first_call["instruction_text"])
                        read = names[tool - 1] == "app.describe"
                        self.assertEqual(rule in review_call["instruction_text"], read)
                        self.assertEqual(rule in draft_call["instruction_text"], read)
                        self.assertEqual(len(checked.function_calls), 1)

    def check_initial_document_draft(self):
        for names, allowance, count in (
            (("app.describe", "app.propose"), 8, 2),
            (("app.describe", "app.propose"), 2, 2),
            (("app.describe", "A"), 1, 1),
            (("A", "B"), 1, 1),
        ):
            with self.subTest(names=names, allowance=allowance):
                answer = "A cube has six faces."
                context = document_context(
                    names=names, replies=(answer,) * count, maximum_model_rounds=allowance
                )
                output = self.strategy.handle(_request("How many faces does a cube have?"), context)
                self.assertEqual(output["output"][0]["text"], answer)
                self.assertEqual(context.move_roles, ["model"] * count)
                self.assertEqual(context.function_calls, [])

        draft = "I will stage the preview now. DRAFT_SENTINEL"
        context = document_context(
            replies=(draft, 1, 2, "Work staged.", "Reviewed the staged work."),
            observations=tuple(
                function_fixture._observation(succeeded=True, alias=alias)
                for alias in ("tool_0001", "tool_0002")
            ),
        )
        result = self.strategy.handle(_request("Inspect the document and stage a change."), context)
        self.assertEqual(result["output"][0]["text"], "Reviewed the staged work.")
        self.assertEqual(
            [call[1] for call in context.function_calls],
            [item.handle for item in context.tool_definitions],
        )
        first, review, *following = context.model_calls
        self.assertNotIn("completion review", first["instruction_text"])
        self.assertIn("completion review", review["instruction_text"])
        self.assertIn("No document operation has run", review["instruction_text"])
        self.assertIn("DRAFT_SENTINEL", review["context_text"])
        self.assertTrue(
            all("DRAFT_SENTINEL" not in call["instruction_text"] for call in context.model_calls)
        )
        self.assertTrue(
            all(
                "No document operation has run" not in call["instruction_text"]
                for call in following
            )
        )

    def check_initial_review_limits(self):
        draft = "I will inspect that now."
        for options, error, model_calls in (
            (
                {"replies": (draft,), "maximum_model_rounds": 1},
                "cannot reserve completion review",
                0,
            ),
            ({"replies": (draft,), "settings": {"max_moves": 1}}, "move limit is insufficient", 1),
            ({"replies": (draft, 1), "maximum_model_rounds": 2}, "finalizer output is invalid", 2),
            ({"replies": (draft, RuntimeError("review reply lost"))}, "review reply lost", 2),
        ):
            with self.subTest(error=error):
                context = document_context(**options)
                with self.assertRaisesRegex(RuntimeError, error):
                    self.run_context(context)
                self.assertEqual(len(context.model_calls), model_calls)
                self.assertEqual(context.function_calls, [])
                if options.get("maximum_model_rounds") == 2:
                    self.assertIn(
                        "No document operation has run", context.model_calls[-1]["instruction_text"]
                    )
                    self.assertIn(
                        "final response only", context.model_calls[-1]["instruction_text"]
                    )

        context = document_context(
            replies=(draft, 2), observations=(RuntimeError("outcome unknown"),)
        )
        with self.assertRaisesRegex(RuntimeError, "outcome unknown"):
            self.run_context(context)
        self.assertEqual(len(context.function_calls), 1)
        self.assertEqual(len(context.model_calls), 2)

    def test_closed_recovery_guidance_is_current_bounded_and_allows_native_continuation(self):
        cases = (("tool_unavailable", alias) for alias in ("tool_0001", "tool_0032"))
        for code, alias in (
            *cases,
            ("unknown_tool_alias", "unknown"),
            ("proposal_mixed_output", "unknown"),
            ("proposal_batch_unsupported", "unknown"),
        ):
            with self.subTest(code=code, alias=alias):
                disabled = code == "tool_unavailable" and alias == "tool_0001"
                observation = dict(function_fixture._observation(stage="proposal").payload)
                observation.update(
                    diagnostic_code=code,
                    recovery="tool_disabled_for_run"
                    if code == "tool_unavailable"
                    else "repair_arguments",
                    tool_alias=alias,
                )
                rejected = function_fixture.ToolObservation(observation)
                command = _computer_request("synthetic inspection")
                repeats = 19 if code == "tool_unavailable" else 2
                context = InstructionInputContext(
                    replies=(
                        *(rejected for _ in range(repeats)),
                        2,
                        _computer_action_document(command),
                        _final_action_document("Draft."),
                        _final_action_document("Done."),
                    ),
                    observations=(
                        function_fixture._observation(succeeded=True, alias="tool_0002"),
                    ),
                )
                self.assertEqual(self.run_context(context)["output"][0]["text"], "Done.")
                self.assertEqual(context.computer_calls, [command])
                self.assertEqual(len(context.function_calls), 1)
                calls = context.model_calls
                first, repair, repeat, following = (calls[i] for i in (0, 1, repeats, repeats + 1))
                self.assertNotEqual(first["instruction_text"], repair["instruction_text"])
                self.assertEqual(repair["instructions"], repeat["instructions"])
                self.assertIn(code, repair["instruction_text"])
                self.assertEqual(repair["instructions"][:-1], first["instructions"])
                self.assertNotIn(code, following["instruction_text"])
                self.assertEqual("tool_0001" in following["instruction_text"], disabled)
                self.assertNotIn("tool_0032", repair["instruction_text"])
                self.assertEqual(len(repair["instructions"]), len(first["instructions"]) + 1)

    def test_each_proposal_error_gets_two_corrections_then_final_draft_and_review(self):
        for code in self.legacy._PROPOSAL_REPAIRS:
            with self.subTest(code=code):
                observation = rejected(code)
                context = adapter.UnifiedContext(
                    replies=(
                        observation,
                        observation,
                        observation,
                        "Limited draft.",
                        "Limited final.",
                    ),
                    maximum_model_rounds=33,
                )
                self.assertEqual(self.run_context(context)["output"][0]["text"], "Limited final.")
                self.assertEqual(len(context.model_calls), 5)
                self.assertEqual(
                    context.function_calls + context.computer_calls + context.web_search_calls, []
                )
                for call in context.model_calls[3:]:
                    self.assertIn("two correction attempts", call["instruction_text"])
                    self.assertIn("before tool execution", call["instruction_text"])
                    self.assertIn("final response only", call["instruction_text"])
                    self.assertNotIn("current function-tool recovery", call["instruction_text"])
                    self.assertNotIn("Select exactly one listed function", call["instruction_text"])
                self.assertEqual(observation.payload["recovery"], "repair_arguments")

    def test_valid_saved_or_native_proposal_resets_the_correction_count(self):
        for action in (1, adapter.proposal("web.search", {"query": "public weather"})):
            with self.subTest(action=type(action).__name__):
                context = adapter.UnifiedContext(
                    replies=(
                        rejected(),
                        rejected(),
                        action,
                        rejected(),
                        rejected(),
                        "Draft.",
                        "Reviewed.",
                    ),
                    observations=(function_fixture._observation(succeeded=True),),
                )
                self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
                self.assertEqual(len(context.model_calls), 7)
                self.assertEqual(len(context.function_calls) + len(context.web_search_calls), 1)
                self.assertTrue(
                    all(
                        "two correction attempts" not in call["instruction_text"]
                        for call in context.model_calls
                    )
                )

    def test_valid_draft_resets_count_before_rejection_during_completion_review(self):
        context = adapter.UnifiedContext(
            replies=(
                rejected(),
                rejected(),
                "First draft.",
                rejected(),
                rejected(),
                "Second draft.",
                "Reviewed.",
            ),
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
        self.assertEqual(len(context.model_calls), 7)
        self.assertTrue(
            all(
                "two correction attempts" not in call["instruction_text"]
                for call in context.model_calls
            )
        )

    def test_exhausted_repair_latch_survives_draft_and_blocks_review_tool_dispatch(self):
        context = adapter.UnifiedContext(
            replies=(
                rejected(),
                rejected(),
                rejected(),
                "Limited draft.",
                adapter.proposal("web.search", {"query": "must not run"}),
            ),
        )
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 5)
        self.assertEqual(context.web_search_calls, [])
        self.assertIn("two correction attempts", context.model_calls[-1]["instruction_text"])

    def test_another_rejection_after_exhaustion_fails_without_more_correction(self):
        context = adapter.UnifiedContext(replies=(rejected(),) * 5)
        with self.assertRaisesRegex(RuntimeError, "completion finalizer output is invalid"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 4)
        self.assertEqual(len(context.script), 1)

    def test_unrelated_failure_neither_consumes_nor_resets_proposal_corrections(self):
        failure = rejected("tool_unavailable", recovery="tool_disabled_for_run")
        context = adapter.UnifiedContext(
            replies=(
                rejected(),
                rejected(),
                failure,
                rejected(),
                "Limited draft.",
                "Limited final.",
            ),
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Limited final.")
        self.assertEqual(len(context.model_calls), 6)
        self.assertNotIn("two correction attempts", context.model_calls[3]["instruction_text"])
        self.assertIn("two correction attempts", context.model_calls[4]["instruction_text"])
        context = adapter.UnifiedContext(replies=(failure,) * 4 + ("Draft.", "Reviewed."))
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
        self.assertTrue(
            all(
                "two correction attempts" not in call["instruction_text"]
                for call in context.model_calls
            )
        )

    def test_nonrepair_recovery_and_host_stop_keep_their_existing_meaning(self):
        observation = rejected(recovery="engine_may_replan")
        context = adapter.UnifiedContext(replies=(observation,) * 4 + ("Draft.", "Reviewed."))
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Reviewed.")
        self.assertTrue(
            all(
                "two correction attempts" not in call["instruction_text"]
                for call in context.model_calls
            )
        )
        stopped = function_fixture._observation(confirmed=True, recovery="stop")
        context = adapter.UnifiedContext(
            replies=(1, "Limited draft.", "Limited final."), observations=(stopped,)
        )
        self.assertEqual(self.run_context(context)["output"][0]["text"], "Limited final.")
        self.assertIn("tool recovery has stopped", context.model_calls[1]["instruction_text"])
        self.assertEqual(len(context.function_calls), 1)
        self.assertEqual(context.web_search_calls + context.computer_calls, [])

    def test_unknown_effect_failure_never_becomes_a_proposal_repair_or_retry(self):
        context = adapter.UnifiedContext(
            replies=(1, "Must not run."),
            observations=(RuntimeError("synthetic uncertain effect"),),
        )
        with self.assertRaisesRegex(RuntimeError, "synthetic uncertain effect"):
            self.run_context(context)
        self.assertEqual(len(context.model_calls), 1)
        self.assertEqual(len(context.function_calls), 1)
