"""Exercise the worker's shell-specific strategy through its actual model interfaces."""

import importlib
import sys
import unittest

from tests.test_function_tool_runtime_provider import FunctionContext
from tests.test_sequential_runtime_provider import (
    RecordingSequentialContext,
    _computer_action_document,
    _final_action_document,
    _model_result,
    _request,
)
from tests.unified_tools.test_adapter import UnifiedContext, proposal

EXE = r"D:\QA System\WindowsPowerShell\v1.0\powershell.exe"
CWD = r"E:\QA workspace\Žluťoučký"
FLAGS = ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command"]
SCRIPT = """Write-Output 'Čaj "ano"'; Write-Output ''"""
SHELL = {
    "shell_profile_id": "shell.windows.powershell.desktop.v1",
    "dialect_id": "shell.powershell.desktop.v1",
    "executable": EXE,
    "executable_revision": "sha256:" + "f" * 64,
}


def plan():
    return {
        "approved_cwd": CWD,
        "safe_resource_descriptor": {"platform_family": "windows", "shell_profiles": [dict(SHELL)]},
        "approved_predicates": [
            {
                **SHELL,
                "predicate_kind": "advertised_shell",
                "arbitrary_shell_script": True,
                "approval_requirement": "per_operation",
            }
        ],
    }


def command(**changes):
    return {
        "schema_version": 1,
        "executable": EXE,
        "cwd": CWD,
        "arguments": [*FLAGS, SCRIPT],
        **changes,
    }


class PowerShellStrategyTests(unittest.TestCase):
    modes = ("sequential", "function_tools", "unified_tools")

    def setUp(self):
        names = tuple("agentic_engine_runtime." + name for name in self.modes)
        previous = {name: sys.modules.get(name) for name in names}

        def restore():
            for name, module in previous.items():
                if module is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = module

        self.addCleanup(restore)

    def subject(self, mode, computer_plan, request=None):
        strategy = importlib.import_module("agentic_engine_runtime." + mode)
        final = _final_action_document("Done.")
        if mode == "unified_tools":
            replies = (
                (proposal("computer.execute", request), "Draft.", "Done.")
                if request
                else ("Done.",)
            )
            context = UnifiedContext(replies=replies)
        else:
            replies = (_computer_action_document(request), final, final) if request else (final,)
            if mode == "function_tools":
                context = FunctionContext(replies=replies)
            else:
                context = RecordingSequentialContext(
                    memory_mode="disabled",
                    settings={},
                    model_results=tuple(map(_model_result, replies)),
                )
        context.computer_plan = {**context.computer_plan, **computer_plan}
        return strategy, context

    def test_exact_approved_powershell_forwards_one_unchanged_reviewable_request(self):
        for mode in self.modes:
            with self.subTest(mode=mode):
                request = command()
                strategy, context = self.subject(mode, plan(), request)
                result = strategy.handle(_request("Display the requested example."), context)
                instructions = context.transient_seals[0][0]["text"]
                self.assertIn('"-NoLogo","-NoProfile","-NonInteractive","-Command"', instructions)
                self.assertIn("arbitrary", instructions)
                self.assertIn("per-operation", instructions)
                self.assertNotIn("approved /usr/bin/env executable", instructions)
                self.assertEqual(context.computer_calls, [request])
                self.assertEqual(result["output"][0]["text"], "Done.")

    def test_absent_or_mismatched_advertisement_does_not_teach_powershell(self):
        for mode in self.modes:
            for source, field, value in (
                ("plan", "approved_cwd", ""),
                ("plan", "approved_predicates", []),
                ("descriptor", "shell_profiles", []),
                ("advertised", "executable", EXE.upper()),
                ("advertised", "executable_revision", "sha256:" + "a" * 64),
                ("predicate", "dialect_id", "shell.posix.v1"),
                ("predicate", "dialect_id", None),
                ("predicate", "shell_profile_id", "shell.other.v1"),
                ("predicate", "predicate_kind", "exact_executable"),
                ("predicate", "approval_requirement", "run_delegated"),
                ("predicate", "arbitrary_shell_script", False),
            ):
                with self.subTest(mode=mode, source=source, field=field, value=value):
                    selected = plan()
                    descriptor = selected["safe_resource_descriptor"]
                    target = {
                        "plan": selected,
                        "descriptor": descriptor,
                        "advertised": descriptor["shell_profiles"][0],
                        "predicate": selected["approved_predicates"][0],
                    }[source]
                    if value is None:
                        target.pop(field)
                    else:
                        target[field] = value
                    strategy, context = self.subject(mode, selected)
                    strategy.handle(_request("Answer directly."), context)
                    self.assertNotIn("-NoProfile", context.transient_seals[0][0]["text"])
                    self.assertEqual(context.computer_calls, [])
                    if field == "dialect_id":
                        strategy, context = self.subject(mode, selected, command())
                        with self.assertRaisesRegex(RuntimeError, "PowerShell"):
                            strategy.handle(_request("Display the requested example."), context)
                        self.assertEqual(context.computer_calls, [])

    def test_unreviewable_powershell_requests_stop_before_the_computer_callback(self):
        for mode in self.modes:
            for changes in (
                {"executable": "powershell.exe"},
                {"executable": EXE.upper()},
                {"cwd": CWD.upper()},
                {"arguments": []},
                {"arguments": [*FLAGS[:-1], "-File", "script.ps1"]},
                {"arguments": [*FLAGS[:-1], "-EncodedCommand", "example"]},
                {"arguments": [*FLAGS, ""]},
                {"arguments": [*FLAGS, "  "]},
                {"arguments": [*FLAGS, "-"]},
                {"arguments": [*FLAGS, "unshowable\x00tail"]},
                {"arguments": [*FLAGS, SCRIPT, "extra"]},
            ):
                with self.subTest(mode=mode, changes=changes):
                    strategy, context = self.subject(mode, plan(), command(**changes))
                    with self.assertRaisesRegex(RuntimeError, "PowerShell"):
                        strategy.handle(_request("Display the requested example."), context)
                    self.assertEqual(context.computer_calls, [])

        invalid_unicode = command(arguments=[*FLAGS, "unpaired\ud800"])
        with self.assertRaisesRegex(ValueError, "invalid_unicode"):
            proposal("computer.execute", invalid_unicode)
        for mode in ("sequential", "function_tools"):
            with self.subTest(mode=mode, script="invalid Unicode"):
                strategy, context = self.subject(mode, plan(), invalid_unicode)
                with self.assertRaisesRegex(RuntimeError, "PowerShell"):
                    strategy.handle(_request("Display the requested example."), context)
                self.assertEqual(context.computer_calls, [])

    def test_independent_executables_and_shells_keep_their_own_arguments(self):
        selected = plan()
        other = r"D:\QA System\fixture.exe"
        selected["approved_predicates"].append(
            {
                "predicate_kind": "exact_executable",
                "executable": other,
                "approval_requirement": "per_operation",
            }
        )
        other_shell = r"D:\QA System\other-shell.exe"
        selected["approved_predicates"].append(
            {
                "predicate_kind": "advertised_shell",
                "shell_profile_id": "shell.example.v1",
                "executable": other_shell,
                "approval_requirement": "per_operation",
            }
        )
        for mode in self.modes:
            for executable in (other, other_shell):
                with self.subTest(mode=mode, executable=executable):
                    request = command(executable=executable, arguments=["", "other literal"])
                    strategy, context = self.subject(mode, selected, request)
                    strategy.handle(_request("Display the requested example."), context)
                    self.assertEqual(context.computer_calls, [request])

    def test_computer_plan_projection_and_action_repair_preserve_exact_action_schema(self):
        enriched = {
            **plan(),
            "schema_id": "agent.run.sequential.computer_plan.v1",
            "schema_version": 1,
            "role_alias": "agent.worker",
            "delegation_expires_at": "2026-12-06T10:00:00Z",
            "principal_class": "agent_worker",
            "computer_output_flow_id": "flow-sentinel",
            "mediated_callbacks_only": True,
            "agent_worker_containment": {"network": "none"},
            "display_label": "CUSTOM_PLAN_LABEL",
        }
        enriched["safe_resource_descriptor"] = {
            **enriched["safe_resource_descriptor"],
            "schema_id": "agent.run.sequential.safe_resource.v1",
            "schema_version": 1,
        }
        enriched["approved_predicates"] = [
            {
                **enriched["approved_predicates"][0],
                "schema_id": "agent.run.sequential.computer_predicate.v1",
                "schema_version": 1,
                "predicate_ordinal": 0,
            }
        ]
        drifted = (
            '{"schema_id":"agent_engine.action.v1","schema_version":1,'
            '"action":"final","output":[{"type":"text","text":"Hello!"}]}'
        )
        valid = _final_action_document("Hello!")
        strategy = importlib.import_module("agentic_engine_runtime.sequential")
        context = RecordingSequentialContext(
            memory_mode="disabled",
            settings={},
            model_results=(_model_result(drifted), _model_result(valid)),
        )
        context.computer_plan = {**context.computer_plan, **enriched}
        result = strategy.handle(_request("hi"), context)
        self.assertEqual(result["output"], [{"type": "text", "text": "Hello!"}])

        plan_block = next(
            block["text"]
            for seal in context.transient_seals
            for block in seal
            if block["text"].startswith("[Branespace bound computer plan]\n")
        )
        self.assertIn("CUSTOM_PLAN_LABEL", plan_block)
        self.assertIn(EXE.replace("\\", "\\\\"), plan_block)
        for omitted in (
            "agent.run.sequential.computer_plan.v1",
            "agent.run.sequential.computer_predicate.v1",
            "executable_revision",
            "f" * 64,
            "shell_profiles",
            "computer_output_flow_id",
        ):
            self.assertNotIn(omitted, plan_block)

        goal_block = next(
            seal[0]["text"]
            for seal in context.transient_seals
            if seal[0]["text"].startswith("[Branespace current submitted turn;")
        )
        self.assertIn('"schema_id":"agentic_engine.action.v1"', goal_block)

        repair_block = context.transient_seals[-1][0]["text"]
        quoted_index = repair_block.index("agent_engine.action.v1")
        schema_index = repair_block.index('"schema_id":"agentic_engine.action.v1"')
        self.assertGreater(schema_index, quoted_index)

        unified_strategy, unified_context = self.subject("unified_tools", enriched)
        unified_strategy.handle(_request("hi"), unified_context)
        unified_goal = next(
            seal[0]["text"]
            for seal in unified_context.transient_seals
            if seal[0]["text"].startswith("[Branespace current submitted turn;")
        )
        self.assertNotIn("agentic_engine.action.v1", unified_goal)
