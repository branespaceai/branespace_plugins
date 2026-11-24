"""Exercise the real strategy against Core's revocable context-custody service."""

import unittest
from hashlib import sha256

from compaction_runtime.settings import budget_policy
from compaction_runtime.strategy import compact

from branespace.kernel.domain.model_context.compaction import (
    ContextSourceSpan,
    ContextUnit,
    canonical_coverage,
)
from branespace.kernel.domain.model_context.preparation import ModelRequestMeasurement
from branespace.kernel.services.capabilities.context_compaction import (
    CompactionOperation,
)
from branespace.plugin_api.model_context import (
    ModelContextFacts,
    ModelContextTarget,
    resolve_context_budget,
)


class StrategyTests(unittest.TestCase):
    def run_strategy(
        self,
        sizes,
        *,
        capacity,
        summary_capacity=None,
        grow=False,
        counter_body_limit=None,
        summary_minimum=1,
    ):
        sources = tuple(
            ContextUnit(
                str(index),
                "x" * size,
                "user",
                (ContextSourceSpan(str(index), "r1", 0, size),),
                index != len(sizes) - 1,
                index != len(sizes) - 1,
            )
            for index, size in enumerate(sizes)
        )
        target = ModelContextTarget("provider", "connection", "model", "r1")
        policy = budget_policy(
            {"output_reserve_tokens": 50, "estimation_margin_percent": 0}
        )
        budget = resolve_context_budget(
            target, ModelContextFacts("r1", context_window_tokens=capacity), policy
        )
        calls, published, progress = [], [], []

        def measurement(units):
            native = "|".join(unit.text for unit in units).encode()
            return ModelRequestMeasurement(
                sha256(native).hexdigest(),
                None
                if counter_body_limit and len(native) > counter_body_limit
                else len(native) + 10,
                "unsupported"
                if counter_body_limit and len(native) > counter_body_limit
                else "measured",
                "fixture",
                len(native),
            )

        def summarize(units, instructions, maximum):
            calls.append(units)
            size = sum(len(unit.text) for unit in units)
            return "s" * (
                size + 1 if grow else min(maximum, max(summary_minimum, size // 8))
            )

        operation = CompactionOperation(
            operation_id="operation",
            units=sources,
            budget=budget,
            summary_output_limit=50,
            measure=measurement,
            summary_fits=lambda units, instructions, maximum: (
                sum(len(u.text) for u in units) + maximum
                <= (summary_capacity or capacity)
            ),
            summarize=summarize,
            require_current=lambda: True,
            progress=progress.append,
            publish=lambda *args: published.append(args),
        )
        result = operation.run(compact)
        self.assertEqual(result[-1], sources[-1])
        self.assertEqual(
            canonical_coverage(span for unit in sources for span in unit.sources),
            canonical_coverage(span for unit in result for span in unit.sources),
        )
        self.assertLessEqual(measurement(result).input_tokens, budget.input_token_limit)
        return calls, published, progress

    def test_no_compaction_when_actual_request_fits(self):
        calls, _, _ = self.run_strategy([40, 40], capacity=1000)
        self.assertFalse(calls)

    def test_more_than_ten_turns_and_twelve_thousand_characters_are_kept_when_the_model_fits(
        self,
    ):
        calls, _, _ = self.run_strategy([2000] * 15, capacity=100000)
        self.assertFalse(calls)

    def test_protected_input_above_preferred_target_can_still_fit(self):
        calls, published, _ = self.run_strategy([200, 350], capacity=500)
        self.assertEqual(len(calls), 1)
        self.assertLessEqual(published[0][2].input_tokens, 450)

    def test_small_runtime_allocation_triggers_dynamic_compaction(self):
        calls, _, progress = self.run_strategy([100] * 12, capacity=500)
        self.assertTrue(calls)
        self.assertTrue(any(item.phase == "compacting" for item in progress))

    def test_large_single_text_is_partitioned_without_losing_source_coverage(self):
        calls, _, _ = self.run_strategy([3000, 20], capacity=500)
        self.assertGreater(len(calls), 1)

    def test_tiny_prompt_before_a_large_answer_does_not_get_summarized_alone(self):
        calls, _, _ = self.run_strategy([5, 3000, 20], capacity=500, summary_minimum=20)
        self.assertGreater(len(calls[0]), 1)
        self.assertGreater(sum(len(unit.text) for unit in calls[0]), 50)

    def test_tiny_prefix_can_share_a_split_of_the_next_individually_fitting_unit(self):
        calls, _, _ = self.run_strategy([5, 450, 20], capacity=500, summary_minimum=20)
        self.assertGreater(len(calls[0]), 1)

    def test_large_history_is_reduced_before_the_counter_can_accept_its_body(self):
        calls, _, progress = self.run_strategy(
            [300] * 20 + [20],
            capacity=500,
            summary_capacity=400,
            counter_body_limit=600,
        )
        self.assertGreater(len(calls), 1)
        self.assertIsNone(progress[0].input_tokens)
        self.assertEqual(progress[0].count_kind, "unsupported")
        self.assertEqual(progress[-1].phase, "completed")
        self.assertEqual(progress[-1].count_kind, "measured")

    def test_nonreducing_summary_fails_without_retrying_it(self):
        with self.assertRaisesRegex(RuntimeError, "summary_did_not_reduce_context"):
            self.run_strategy([300, 300, 20], capacity=500, grow=True)

    def test_unknown_alias_uses_qualified_overrides_and_explicit_default(self):
        settings = {
            "model_overrides": [
                {
                    "provider_id": "router",
                    "connection_id": "deployment",
                    "model_id": "auto",
                    "context_window_tokens": 1000000,
                }
            ]
        }
        policy = budget_policy(settings)
        facts = ModelContextFacts("unknown")
        self.assertEqual(
            resolve_context_budget(
                ModelContextTarget("router", "deployment", "auto", "r"), facts, policy
            ).input_token_limit,
            1000000 - 4096,
        )
        self.assertEqual(
            resolve_context_budget(
                ModelContextTarget("router", "other", "auto", "r"), facts, policy
            ).input_token_limit,
            32000 - 4096,
        )


class RecentStrategyTests(unittest.TestCase):
    def test_recent_suffix_is_selected_locally_before_native_counting(self):
        units = tuple(
            ContextUnit(
                str(i),
                text,
                "user",
                (ContextSourceSpan(str(i), "revision", 0, len(text)),),
                True,
                True,
            )
            for i, text in enumerate(("old " * 3000, "latest " * 30))
        )
        policy = budget_policy(
            {"output_reserve_tokens": 50, "estimation_margin_percent": 0}
        )
        budget = resolve_context_budget(
            ModelContextTarget("p", "c", "m", "r"),
            ModelContextFacts("r", context_window_tokens=1000),
            policy,
        )
        measured, progress = [], []

        def measure(selected):
            body = "".join(unit.materialized_text for unit in selected)
            measured.append(len(body))
            return ModelRequestMeasurement(
                sha256(body.encode()).hexdigest(), 70 + len(body), "measured", "fixture"
            )

        def no_summary(*args, **kwargs):
            raise AssertionError("Recent mode must never summarize")

        operation = CompactionOperation(
            operation_id="recent",
            units=units,
            budget=budget,
            summary_output_limit=50,
            measure=measure,
            summary_fits=no_summary,
            summarize=no_summary,
            require_current=lambda: True,
            progress=progress.append,
            publish=lambda *args: None,
            mode="recent",
            recent_token_limit=100,
        )
        result = operation.run(compact)
        self.assertTrue(operation.omitted_sources)
        self.assertLessEqual(max(measured), 100)
        self.assertEqual(
            "".join(unit.materialized_text for unit in result), units[-1].text[-100:]
        )
        self.assertEqual(
            canonical_coverage(
                (*operation.omitted_sources, *(s for u in result for s in u.sources))
            ),
            canonical_coverage(s for u in units for s in u.sources),
        )
        self.assertIn("selecting", [item.phase.value for item in progress])

    def test_recent_mode_cannot_request_summary_authority(self):
        from branespace.kernel.domain.model_context.budgets import ContextBudgetError

        unit = ContextUnit(
            "u", "history", "user", (ContextSourceSpan("s", "r", 0, 7),), True, True
        )
        budget = resolve_context_budget(
            ModelContextTarget("p", "c", "m", "r"),
            ModelContextFacts("r", context_window_tokens=1000),
            budget_policy({"output_reserve_tokens": 50}),
        )
        operation = CompactionOperation(
            operation_id="recent",
            units=(unit,),
            budget=budget,
            summary_output_limit=50,
            measure=lambda _: ModelRequestMeasurement(
                "a" * 64, 70, "measured", "fixture"
            ),
            summary_fits=lambda *args: self.fail("Summary planning was reached"),
            summarize=lambda *args: self.fail("Summary inference was reached"),
            require_current=lambda: True,
            progress=lambda _: None,
            publish=lambda *args: None,
            mode="recent",
            recent_token_limit=100,
        )

        def hostile(payload, context):
            context.started()
            context.summarize(("u",), instructions="Summarize", max_output_tokens=10)

        with self.assertRaises(ContextBudgetError):
            operation.run(hostile)
