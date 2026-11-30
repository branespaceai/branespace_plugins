from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.memory_aware_production_harness import (
    load_memory_aware_production_timeouts,
    run_isolated_process_group,
)
from tests.test_agentic_engine_plugin import branespace_repo, load_core_baseline

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_PROBE = PROJECT_ROOT / "tests" / "memory_aware_production_probe.py"
RESTART_PROBE = PROJECT_ROOT / "tests" / "memory_aware_restart_probe.py"
MEMORY_AWARE_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run.memory_aware"
MEMORY_AWARE_PROFILE = "agent.run.single_move.memory_aware.v1"


class ProductionMemoryAwareAcceptanceTests(unittest.TestCase):
    def test_real_staged_provider_matrix_and_fresh_process_facts(self) -> None:
        core_repo = branespace_repo()
        baseline = load_core_baseline()
        self.assertEqual(baseline["adr"], "ADR-123")
        self.assertEqual(baseline["core_status"], "clean_including_untracked")

        timeouts = load_memory_aware_production_timeouts()
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            completed = run_isolated_process_group(
                [
                    sys.executable,
                    str(PRODUCTION_PROBE),
                    str(core_repo),
                    str(PROJECT_ROOT),
                    str(RESTART_PROBE),
                    baseline["core_commit"],
                ],
                cwd=core_repo,
                environ=env,
                timeout_seconds=timeouts.probe_seconds,
            )
        except subprocess.TimeoutExpired:
            self.fail(
                "production Memory-aware probe exceeded its "
                f"{timeouts.probe_seconds}-second timeout"
            )
        if completed.returncode != 0:
            self.fail(
                "production Memory-aware probe failed: "
                f"code={completed.returncode}; stderr={completed.stderr!r}; "
                f"stdout={completed.stdout!r}"
            )
        summary = json.loads(completed.stdout)

        self.assertEqual(
            summary["registration"],
            {
                "provider_id": MEMORY_AWARE_PROVIDER_ID,
                "provider_plugin_id": "ai.branespace.core.agentic_engine",
                "execution_profile": MEMORY_AWARE_PROFILE,
                "base_attempts": 1,
                "recall_attempts": 1,
                "model_attempts": 1,
                "handler_name": "handle_memory_aware_agent_run",
                "handler_accepts_context": True,
            },
        )
        expected_cases = {
            "zero_participants": {
                "layout": ["fixture input"],
                "slot_states": [],
                "recalled_counts": [],
                "selected_counts": [],
            },
            "valid_empty": {
                "layout": ["fixture input"],
                "slot_states": ["valid_empty"],
                "recalled_counts": [0],
                "selected_counts": [0],
            },
            "one_contributor": {
                "layout": ["memory-1-provider-one-4d2ab", "fixture input"],
                "slot_states": ["contributed"],
                "recalled_counts": [1],
                "selected_counts": [1],
            },
            "two_contributors_deduplicated": {
                "layout": [
                    "memory-0-shared-4d2ab",
                    "memory-1-provider-one-4d2ab",
                    "memory-2-provider-two-4d2ab",
                    "fixture input",
                ],
                "slot_states": ["contributed", "contributed"],
                "recalled_counts": [2, 2],
                "selected_counts": [2, 1],
            },
            "optional_failure": {
                "layout": ["memory-1-provider-one-4d2ab", "fixture input"],
                "slot_states": ["contributed", "optional_failed"],
                "recalled_counts": [1, 0],
                "selected_counts": [1, 0],
            },
        }
        self.assertEqual(set(summary["cases"]), set(expected_cases))
        for name, expected in expected_cases.items():
            with self.subTest(case=name):
                actual = summary["cases"][name]
                self.assertEqual(actual["state"], "succeeded")
                self.assertEqual(actual["reason"], "agent run completed.")
                self.assertEqual(actual["layout"], expected["layout"])
                self.assertEqual(actual["slot_states"], expected["slot_states"])
                self.assertEqual(actual["recalled_counts"], expected["recalled_counts"])
                self.assertEqual(actual["selected_counts"], expected["selected_counts"])
                self.assertEqual(actual["observe_state"], "completed")
                self.assertEqual(actual["observe_inputs"], ["fixture input"])
                self.assertTrue(actual["content_confined_to_private_corpus"])

        two = summary["cases"]["two_contributors_deduplicated"]
        self.assertTrue(two["retained_context_denied"])
        self.assertEqual(two["restart"]["process_state"], "fresh_read_only")
        self.assertEqual(two["restart"]["inspection_state"], "completed")
        self.assertEqual(two["restart"]["facts_state"], "completed")
        self.assertEqual(two["restart"]["provider_id"], MEMORY_AWARE_PROVIDER_ID)
        self.assertEqual(two["restart"]["execution_profile"], MEMORY_AWARE_PROFILE)
        self.assertTrue(two["restart"]["content_confined_to_private_corpus"])
        self.assertTrue(two["restart"]["selection_present"])
        self.assertTrue(two["restart"]["relation_present"])

        self.assertEqual(
            summary["reentrant"],
            {
                "state": "failed",
                "reason": "memory_aware_context_invalid",
                "reentrant_denials": 1,
                "model_called": False,
                "observe_state": "failed",
                "observe_inputs": ["fixture input"],
                "content_confined_to_private_corpus": True,
            },
        )


if __name__ == "__main__":
    unittest.main()
