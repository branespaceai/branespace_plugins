"""Run exact v4 Engine bytes over the real child/parent IPC boundary."""

from __future__ import annotations

import importlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from tests.core_runtime_mode import prepare_core_import, source_core_repository

prepare_core_import()
tests_package = importlib.import_module("tests")
core_tests = str(source_core_repository() / "tests")
if core_tests not in tests_package.__path__:
    tests_package.__path__.append(core_tests)

from branespace.app.runtime.agent_worker.semantic_protocol import (  # noqa: E402
    AgentRunSequentialWorkerSemanticInput,
)
from branespace.app.runtime.agent_worker.session import (  # noqa: E402
    launch_agent_run_sequential_worker,
)
from branespace.kernel.domain.substrate.json_values import to_json_compatible  # noqa: E402
from branespace.kernel.domain.tools.agent.declarations.definitions import (  # noqa: E402
    tool_definition_set_digest,
)
from tests.integration.agents.function_tools.execution.test_worker_custody_protocol import (  # noqa: E402
    CustodyHost,
)
from tests.integration.extensions.runtime_agents.worker_protocol_fixtures import (  # noqa: E402
    _semantic_input,
)
from tests.support.agents.sequential.worker import stage_sequential_worker_recipe  # noqa: E402
from tests.unit.app.runtime.test_agent_run_worker_context import _web_result  # noqa: E402
from tests.unit.app.services.agent_tools.test_function_tool_worker_context import (  # noqa: E402
    model_response,
)

PROFILE = "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4"


def assistant(text):
    return model_response(response_kind="assistant", assistant_text=text, stop_reason="complete")


def proposal(operation, arguments):
    return model_response(
        response_kind="operation_proposal",
        model_call_id=str(uuid4()),
        operation=operation,
        arguments_canonical_json=json.dumps(arguments, sort_keys=True, separators=(",", ":")),
    )


class ScriptedHost(CustodyHost):
    def __init__(self, script):
        super().__init__()
        self.script = list(script)

    def invoke_bound_instruction_tool_model_inference(self, *, operation_ordinal, payload):
        self._record("tool_model_instruction_inference", operation_ordinal, payload)
        self.model_count += 1
        return self.script.pop(0)

    def search_bound_web(self, *, operation_ordinal, payload):
        self._record("web_search", operation_ordinal, payload)
        return _web_result()


class UnifiedEngineWorkerTests(unittest.TestCase):
    def execute(self, script, *, maximum_model_rounds=42):
        project = Path(__file__).resolve().parents[2]
        sources = {
            str(path.relative_to(project)): path.read_text()
            for path in (project / "agentic_engine_runtime").glob("*.py")
        }
        with TemporaryDirectory() as temporary:
            home, recipe = stage_sequential_worker_recipe(
                Path(temporary), sources, module_name="agentic_engine_runtime.unified_tools"
            )
            recipe = type(recipe)(
                provider_id=recipe.provider_id,
                provider_plugin_id=recipe.provider_plugin_id,
                activated_manifest_digest=recipe.activated_manifest_digest,
                runtime_artifact_revision=recipe.runtime_artifact_revision,
                runtime_artifact_paths=recipe.runtime_artifact_paths,
                staged_module_name=recipe.staged_module_name,
                handler_name=recipe.handler_name,
                execution_profile=PROFILE,
            )
            host = ScriptedHost(script)
            definitions = [item.definition.payload for item in host.custody.worker_definitions()]
            digest = host.scope.payload["tool_context"]["saved_profile_tool_binding_set_digest"]
            original = _semantic_input()
            semantic = AgentRunSequentialWorkerSemanticInput(
                request=original.request,
                provider_context=to_json_compatible(original.provider_context)
                | {
                    "schema_id": "agent.run.sequential.provider_context.v2",
                    "schema_version": 2,
                    "execution_profile": PROFILE,
                    "tool_definitions": definitions,
                    "tool_binding_set_digest": digest,
                    "tool_definition_set_digest": tool_definition_set_digest(digest, definitions),
                    "maximum_model_rounds": maximum_model_rounds,
                    "image_generation_available": False,
                    "web_search_available": True,
                    "computer_artifact_acquisition_available": False,
                },
                run_id=original.run_id,
                session_id=original.session_id,
            )
            session = launch_agent_run_sequential_worker(app_home=home, recipe=recipe)
            try:
                result = session.execute(semantic_input=semantic, host_callbacks=host)
                session.close()
                self.assertIsNotNone(session.clean_termination_evidence)
                self.assertEqual(host.script, [])
                return result, host
            finally:
                session.terminate()
                host.custody.close()

    def test_native_proposals_cross_ipc_and_completion_review_can_continue(self):
        computer = {
            "schema_version": 1,
            "executable": "/bin/printf",
            "arguments": ["literal"],
            "cwd": "/tmp",
        }
        result, host = self.execute(
            (
                proposal("web.search", {"query": "current evidence"}),
                assistant("Draft after search."),
                proposal("computer.execute", computer),
                assistant("Draft after computer."),
                assistant("Reviewed exact observations."),
            )
        )
        self.assertEqual(result.text_outputs, ("Reviewed exact observations.",))
        self.assertEqual(host.model_count, 5)
        self.assertEqual(
            [payload for name, _, payload in host.operations if name == "web_search"],
            [{"query": "current evidence"}],
        )
        self.assertEqual(
            [payload for name, _, payload in host.operations if name == "computer_execution"],
            [{"request": computer}],
        )
        self.assertNotIn("tool_use", [name for name, _, _ in host.operations])
        self.assertNotIn("agentic_engine.action.v1", str(host.operations))

    def test_rejections_reserve_final_draft_and_review_inside_real_worker_budget(self):
        for code, count, maximum in (
            ("arguments_schema_invalid", 3, 5),
            ("proposal_malformed", 3, 33),
        ):
            with self.subTest(code=code):
                rejected = [
                    model_response(
                        response_kind="rejected",
                        proposal_ordinal=ordinal,
                        observation={
                            "schema_id": "agent.run.sequential.tool_observation.v1",
                            "schema_version": 1,
                            "model_call_id": str(uuid4()),
                            "tool_alias": "unknown"
                            if code == "proposal_malformed"
                            else "tool_0001",
                            "settlement": "failed",
                            "failure_kind": "rejected",
                            "effect_certainty": "no_effect",
                            "stage": "proposal",
                            "recovery": "repair_arguments",
                            "diagnostic_code": code,
                        },
                    )
                    for ordinal in range(1, count + 1)
                ]
                result, host = self.execute(
                    (*rejected, assistant("Limited draft."), assistant("Limited final.")),
                    maximum_model_rounds=maximum,
                )
                self.assertEqual(result.text_outputs, ("Limited final.",))
                self.assertEqual(host.model_count, count + 2)
                self.assertLessEqual(host.model_count, maximum)
                if maximum == 33:
                    self.assertIn("two correction attempts", str(host.operations))
                self.assertFalse(
                    {"computer_execution", "web_search", "tool_use"}
                    & {name for name, _, _ in host.operations}
                )

    def test_json_looking_assistant_is_returned_unchanged_without_native_ipc(self):
        text = json.dumps(
            {
                "schema_id": "agentic_engine.action.v1",
                "schema_version": 1,
                "action": "web.search",
                "request": {"schema_version": 1, "query": "no"},
            }
        )
        result, host = self.execute((assistant(text),))
        self.assertEqual(result.text_outputs, (text,))
        self.assertEqual(host.model_count, 1)
        self.assertFalse(
            {"computer_execution", "web_search", "tool_use"}
            & {name for name, _, _ in host.operations}
        )
