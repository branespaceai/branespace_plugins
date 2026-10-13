from __future__ import annotations

import json
import unittest

from tests.test_sequential_runtime_provider import (
    RecordingSequentialContext,
    _final_action_document,
    _model_result,
    _request,
    _strategy_module,
)

IDENTITY = "local.skills.review:review"
REVISION = "sha256:" + "a" * 64


class Context(RecordingSequentialContext):
    def __init__(self, *, explicit=True, **kwargs):
        super().__init__(memory_mode="disabled", settings={}, **kwargs)
        self.explicit = explicit
        self.reads = []

    def skill_catalog(self):
        return {
            "skills": [
                {
                    "id": IDENTITY,
                    "name": "review",
                    "description": "Review code",
                    "runtime_artifact_revision": REVISION,
                }
            ],
            "explicit": [IDENTITY] if self.explicit else [],
        }

    def read_skill_resource(self, *, skill_id, path):
        self.reads.append((skill_id, path))
        return {
            "skill_id": skill_id,
            "path": path,
            "revision": REVISION,
            "text": "UNIQUE_SKILL_INSTRUCTION",
            "resource_paths": ["SKILL.md", "references/check.md"],
            "workspace_path": "/work/inputs/skill",
        }


class SkillStrategyTests(unittest.TestCase):
    def test_explicit_skill_precedes_current_goal_without_changing_it(self):
        context = Context()
        _strategy_module().handle(
            _request("CURRENT_GOAL", metadata={"branespace.conversation_turn.v1": {}}), context
        )
        self.assertEqual(context.reads, [(IDENTITY, "SKILL.md")])
        self.assertEqual(context.sealed_blocks[0][0]["text"], "CURRENT_GOAL")
        self.assertEqual(context.model_calls[0]["layout"][-1], "base:0")
        self.assertEqual(context.computer_calls, [])
        self.assertIn("UNIQUE_SKILL_INSTRUCTION", str(context.transient_seals))

    def test_automatic_selection_loads_only_after_the_model_selects_it(self):
        action = {
            "schema_id": "agentic_engine.action.v1",
            "schema_version": 1,
            "action": "skill.read",
            "skill_id": IDENTITY,
            "path": "SKILL.md",
        }
        context = Context(
            explicit=False,
            model_results=(
                _model_result(json.dumps(action)),
                _model_result(_final_action_document("Done")),
            ),
        )
        _strategy_module().handle(
            _request("CURRENT_GOAL", metadata={"branespace.conversation_turn.v1": {}}), context
        )
        self.assertEqual(context.reads, [(IDENTITY, "SKILL.md")])
        self.assertEqual(len(context.model_calls), 2)
        for call in context.model_calls:
            self.assertEqual(call["layout"][-1], "base:0")
        self.assertEqual(context.computer_calls, [])

    def test_generic_run_does_not_read_ambient_skills(self):
        context = Context()
        _strategy_module().handle(_request("CURRENT_GOAL"), context)
        self.assertEqual(context.reads, [])

    def test_unknown_skill_cannot_select_a_resource(self):
        action = {
            "schema_id": "agentic_engine.action.v1",
            "schema_version": 1,
            "action": "skill.read",
            "skill_id": "other:missing",
            "path": "SKILL.md",
        }
        context = Context(explicit=False, model_results=(_model_result(json.dumps(action)),))
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            _strategy_module().handle(
                _request("CURRENT_GOAL", metadata={"branespace.conversation_turn.v1": {}}), context
            )
        self.assertEqual(context.reads, [])
