from __future__ import annotations

import ast
import base64
import importlib
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import MappingProxyType, ModuleType
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_PATH = PROJECT_ROOT / "agentic_engine_runtime" / "runtime.py"
SEQUENTIAL_PATH = PROJECT_ROOT / "agentic_engine_runtime" / "sequential.py"
_TEST_MODULE_NAME = "_agentic_engine_sequential_exact_source_tests"
_DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"


def _core_sequential_runtime_support() -> ModuleType:
    tests_package = importlib.import_module("tests")
    package_paths = getattr(tests_package, "__path__", None)
    if package_paths is None:
        raise AssertionError("tests package has no import path")
    core_repo = Path(
        os.environ.get("BRANESPACE_REPO", _DEFAULT_BRANESPACE_REPO)
    ).resolve()
    core_repo_path = str(core_repo)
    if core_repo_path not in sys.path:
        sys.path.append(core_repo_path)
    core_tests_path = str(core_repo / "tests")
    if core_tests_path not in package_paths:
        package_paths.append(core_tests_path)
    return importlib.import_module("tests.support.agents.sequential_runtime")


def _exact_strategy_source_loaded_in_parent() -> bool:
    expected = SEQUENTIAL_PATH.resolve()
    for module in tuple(sys.modules.values()):
        origin = getattr(module, "__file__", None)
        if not isinstance(origin, str):
            continue
        try:
            if Path(origin).resolve() == expected:
                return True
        except OSError:
            continue
    return False


class CoreSequentialWorkerExecutionProofTests(unittest.TestCase):
    def test_exact_strategy_bytes_complete_one_real_ipc_model_move(self) -> None:
        runtime_support = _core_sequential_runtime_support()
        from branespace.app.services.agent_runs.sequential.coordinator import (
            SequentialAgentRunCoordinator,
        )
        from branespace.app.services.agent_runs.sequential.inspection import (
            SequentialAgentRunInspector,
        )
        from branespace.app.services.agent_runs.sequential.lifecycle_types import (
            SEQUENTIAL_MODEL_INFERENCE_MOVE_TYPE,
        )
        from branespace.app.services.agent_runs.sequential.sqlite_inspection import (
            SQLiteSequentialInspectionSnapshotReader,
        )
        from branespace.data_layer.sqlite.database.manager import (
            connect_existing_database,
            database_path,
        )
        from branespace.data_layer.sqlite.runtime.store import SQLiteRuntimeStore
        from branespace.kernel.domain.extensions.runtime import (
            JobState,
            MoveState,
            RunState,
        )

        source = SEQUENTIAL_PATH.read_text(encoding="utf-8")
        for module_name in ("agentic_engine_runtime.sequential", "sequential"):
            self.assertNotIn(module_name, sys.modules)
        self.assertFalse(_exact_strategy_source_loaded_in_parent())

        with (
            tempfile.TemporaryDirectory() as temporary,
            runtime_support.sequential_runtime_fixture(
                Path(temporary),
                handler_source=source,
                handler_name="handle",
                memory_mode="disabled",
            ) as arranged,
        ):
            staged_source = arranged.source_root / "sequential_agent" / "sequential.py"
            self.assertEqual(staged_source.read_bytes(), SEQUENTIAL_PATH.read_bytes())
            self.assertEqual(arranged.worker_recipe.staged_module_name, "sequential")
            self.assertEqual(arranged.worker_recipe.handler_name, "handle")
            self.assertTrue(arranged.worker.is_ready)
            for module_name in ("agentic_engine_runtime.sequential", "sequential"):
                self.assertNotIn(module_name, sys.modules)
            self.assertFalse(_exact_strategy_source_loaded_in_parent())

            result = SequentialAgentRunCoordinator().execute(arranged.custody)

            self.assertEqual(result.state, "succeeded")
            self.assertEqual(result.response["move_count"], 1)
            self.assertEqual(
                result.response["output"],
                [{"type": "text", "text": "retain"}],
            )
            self.assertEqual(result.observation.coordination_state, "disabled")
            self.assertEqual(
                arranged.model_call_log.read_text(encoding="utf-8").splitlines(),
                ["model.infer called"],
            )
            self.assertTrue(arranged.worker.is_closed)
            for module_name in ("agentic_engine_runtime.sequential", "sequential"):
                self.assertNotIn(module_name, sys.modules)
            self.assertFalse(_exact_strategy_source_loaded_in_parent())

            with closing(
                connect_existing_database(database_path(arranged.app_home))
            ) as connection:
                store = SQLiteRuntimeStore(connection)
                job = store.get_job(result.job_id)
                run = store.get_run(result.run_id)
                moves = store.list_moves_for_run(result.run_id)
            self.assertIsNotNone(job)
            self.assertIsNotNone(run)
            assert job is not None
            assert run is not None
            self.assertIs(job.state, JobState.COMPLETED)
            self.assertIs(run.state, RunState.COMPLETED)
            self.assertEqual(len(moves), 1)
            self.assertEqual(moves[0].sequence, 1)
            self.assertEqual(
                (moves[0].move_type, moves[0].state),
                (SEQUENTIAL_MODEL_INFERENCE_MOVE_TYPE, MoveState.COMPLETED),
            )

            inspection = SequentialAgentRunInspector(
                SQLiteSequentialInspectionSnapshotReader(app_home=arranged.app_home)
            ).inspect(job_id=result.job_id, page_limit=1)
            self.assertEqual(inspection.classification, "completed")
            self.assertIsNone(inspection.reason_code)
            self.assertIsNotNone(inspection.record)
            assert inspection.record is not None
            self.assertEqual(inspection.record["move_count"], 1)
            self.assertEqual(inspection.record["job_state"], "completed")
            self.assertEqual(inspection.record["run_state"], "completed")
            self.assertEqual(
                inspection.record["worker_custody_state"],
                "terminated_proven",
            )
            self.assertEqual(inspection.record["observation_lane_state"], "disabled")
            items = inspection.record["move_page"]["items"]
            self.assertEqual(len(items), 1)
            self.assertEqual(
                (
                    items[0]["sequence"],
                    items[0]["move_type"],
                    items[0]["state"],
                    items[0]["validation_state"],
                ),
                (
                    1,
                    SEQUENTIAL_MODEL_INFERENCE_MOVE_TYPE,
                    "completed",
                    "valid",
                ),
            )

    def test_exact_source_completes_real_computer_model_computer_moves(self) -> None:
        runtime_support = _core_sequential_runtime_support()
        from branespace.app.services.agent_runs.sequential.coordinator import (
            SequentialAgentRunCoordinator,
        )
        from branespace.app.services.agent_runs.sequential.lifecycle_types import (
            SEQUENTIAL_COMPUTER_EXECUTION_MOVE_TYPE,
            SEQUENTIAL_MODEL_INFERENCE_MOVE_TYPE,
        )
        from branespace.data_layer.sqlite.database.manager import (
            connect_existing_database,
            database_path,
        )
        from branespace.kernel.domain.agents.sequential_computer_executions import (
            SEQUENTIAL_RUN_COMPUTER_EXECUTION_RELATION_TYPE,
            SEQUENTIAL_RUN_COMPUTER_TERMINAL_RECORDED_EVENT_TYPE,
        )
        from branespace.kernel.domain.extensions.runtime import MoveState

        first_private_argument = "external-first-command-4c9c64e4"
        second_private_argument = "external-second-command-694dfa25"
        stdout_private = b"external-private-stdout-bc75c83a"
        stderr_private = b"external-private-stderr-761fc394"
        stdout_private_base64 = base64.b64encode(stdout_private).decode("ascii")
        stderr_private_base64 = base64.b64encode(stderr_private).decode("ascii")
        first_request = {
            "schema_version": 1,
            "executable": "/bin/printf",
            "arguments": ["%s", first_private_argument],
            "cwd": "/tmp",
        }
        second_request = {
            "schema_version": 1,
            "executable": "/bin/printf",
            "arguments": ["%s", second_private_argument],
            "cwd": "/tmp",
        }
        goal_text = json.dumps(
            {
                "schema_id": "agentic_engine.strategy.computer_model_computer.v1",
                "schema_version": 1,
                "first_request": first_request,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        model_output_text = json.dumps(
            {
                "schema_id": "agentic_engine.strategy.model_computer_request.v1",
                "schema_version": 1,
                "request": second_request,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        computer_response = {
            "schema_version": 1,
            "outcome": "completed",
            "termination": {"kind": "exit_code", "code": 0},
            "stdout": {
                "data_base64": stdout_private_base64,
                "byte_count": len(stdout_private),
                "complete": True,
            },
            "stderr": {
                "data_base64": stderr_private_base64,
                "byte_count": len(stderr_private),
                "complete": True,
            },
        }
        source = SEQUENTIAL_PATH.read_text(encoding="utf-8")
        for module_name in ("agentic_engine_runtime.sequential", "sequential"):
            self.assertNotIn(module_name, sys.modules)
        self.assertFalse(_exact_strategy_source_loaded_in_parent())

        with (
            tempfile.TemporaryDirectory() as temporary,
            runtime_support.sequential_runtime_fixture(
                Path(temporary),
                handler_source=source,
                handler_name="handle",
                goal_text=goal_text,
                model_output_text=model_output_text,
                computer_allowance=2,
                computer_response_payload=computer_response,
            ) as arranged,
        ):
            staged_source = arranged.source_root / "sequential_agent" / "sequential.py"
            self.assertEqual(staged_source.read_bytes(), SEQUENTIAL_PATH.read_bytes())
            self.assertFalse(_exact_strategy_source_loaded_in_parent())

            result = SequentialAgentRunCoordinator().execute(arranged.custody)

            self.assertEqual(result.state, "succeeded", repr(result))
            self.assertEqual(result.response["move_count"], 3)
            self.assertEqual(len(result.response["output"]), 1)
            delivered = json.loads(result.response["output"][0]["text"])
            self.assertEqual(
                delivered,
                {
                    "schema_id": "agent.run.sequential.computer_callback_result.v1",
                    "schema_version": 1,
                    "allowance_ordinal": 2,
                    "allowance_remaining": 0,
                    "delegation_state": "exhausted",
                    "response": computer_response,
                },
            )
            self.assertEqual(
                arranged.model_call_log.read_text(encoding="utf-8").splitlines(),
                ["model.infer called"],
            )
            self.assertTrue(arranged.worker.is_closed)
            for module_name in ("agentic_engine_runtime.sequential", "sequential"):
                self.assertNotIn(module_name, sys.modules)
            self.assertFalse(_exact_strategy_source_loaded_in_parent())

            core_database = database_path(arranged.app_home)
            with closing(connect_existing_database(core_database)) as connection:
                move_rows = connection.execute(
                    """
                    SELECT sequence, move_type, state, payload_json
                    FROM moves
                    WHERE run_id = ?
                    ORDER BY sequence
                    """,
                    (result.run_id,),
                ).fetchall()
                operation_rows = connection.execute(
                    """
                    SELECT operation_id, allowance_ordinal, state,
                           provider_outcome, terminal_event_id
                    FROM agent_run_sequential_computer_operations
                    WHERE run_id = ?
                    ORDER BY allowance_ordinal
                    """,
                    (result.run_id,),
                ).fetchall()
                terminal_rows = connection.execute(
                    """
                    SELECT id, payload_json
                    FROM events
                    WHERE event_type = ?
                    ORDER BY sequence
                    """,
                    (SEQUENTIAL_RUN_COMPUTER_TERMINAL_RECORDED_EVENT_TYPE,),
                ).fetchall()
                relation_count = connection.execute(
                    "SELECT COUNT(*) FROM relations WHERE relation_type = ?",
                    (SEQUENTIAL_RUN_COMPUTER_EXECUTION_RELATION_TYPE,),
                ).fetchone()[0]
                reservation_count = connection.execute(
                    "SELECT COUNT(*) FROM computer_execution_physical_resource_reservations"
                ).fetchone()[0]

            self.assertEqual(
                [
                    (row["sequence"], row["move_type"], row["state"])
                    for row in move_rows
                ],
                [
                    (
                        1,
                        SEQUENTIAL_COMPUTER_EXECUTION_MOVE_TYPE,
                        MoveState.COMPLETED.value,
                    ),
                    (
                        2,
                        SEQUENTIAL_MODEL_INFERENCE_MOVE_TYPE,
                        MoveState.COMPLETED.value,
                    ),
                    (
                        3,
                        SEQUENTIAL_COMPUTER_EXECUTION_MOVE_TYPE,
                        MoveState.COMPLETED.value,
                    ),
                ],
            )
            move_payloads = [json.loads(row["payload_json"]) for row in move_rows]
            self.assertEqual(
                [
                    payload["delegation_revision_at_admission"]
                    for payload in move_payloads
                ],
                [2, 3, 4],
            )
            self.assertEqual(
                [
                    (
                        row["allowance_ordinal"],
                        row["state"],
                        row["provider_outcome"],
                    )
                    for row in operation_rows
                ],
                [
                    (1, "terminal_recorded", "completed"),
                    (2, "terminal_recorded", "completed"),
                ],
            )
            terminal_payloads = [
                json.loads(row["payload_json"]) for row in terminal_rows
            ]
            self.assertEqual(
                [
                    (
                        payload["allowance_ordinal"],
                        payload["provider_outcome"],
                        payload["request_content_persisted"],
                        payload["response_content_persisted"],
                    )
                    for payload in terminal_payloads
                ],
                [(1, "completed", False, False), (2, "completed", False, False)],
            )
            self.assertEqual(
                [row["terminal_event_id"] for row in operation_rows],
                [row["id"] for row in terminal_rows],
            )
            self.assertEqual((relation_count, reservation_count), (2, 0))
            database_bytes = core_database.read_bytes()
            for private in (
                b"/bin/printf",
                first_private_argument.encode("utf-8"),
                second_private_argument.encode("utf-8"),
                stdout_private,
                stderr_private,
                stdout_private_base64.encode("ascii"),
                stderr_private_base64.encode("ascii"),
            ):
                self.assertNotIn(private, database_bytes)

    def test_exact_source_rejects_insufficient_computer_allowance_without_moves(
        self,
    ) -> None:
        runtime_support = _core_sequential_runtime_support()
        from branespace.app.services.agent_runs.sequential.coordinator import (
            SequentialAgentRunCoordinator,
        )
        from branespace.data_layer.sqlite.database.manager import (
            connect_existing_database,
            database_path,
        )

        first_request = _computer_request("allowance-one-first")
        second_request = _computer_request("allowance-one-second")
        goal_text = json.dumps(
            {
                "schema_id": "agentic_engine.strategy.computer_model_computer.v1",
                "schema_version": 1,
                "first_request": first_request,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        model_output_text = json.dumps(
            {
                "schema_id": "agentic_engine.strategy.model_computer_request.v1",
                "schema_version": 1,
                "request": second_request,
            },
            sort_keys=True,
            separators=(",", ":"),
        )

        with (
            tempfile.TemporaryDirectory() as temporary,
            runtime_support.sequential_runtime_fixture(
                Path(temporary),
                handler_source=SEQUENTIAL_PATH.read_text(encoding="utf-8"),
                handler_name="handle",
                goal_text=goal_text,
                model_output_text=model_output_text,
                computer_allowance=1,
            ) as arranged,
        ):
            result = SequentialAgentRunCoordinator().execute(arranged.custody)

            self.assertEqual(result.state, "failed", repr(result))
            self.assertFalse(arranged.model_call_log.exists())
            with closing(
                connect_existing_database(database_path(arranged.app_home))
            ) as connection:
                move_count = connection.execute(
                    "SELECT COUNT(*) FROM moves WHERE run_id = ?",
                    (result.run_id,),
                ).fetchone()[0]
                operation_count = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM agent_run_sequential_computer_operations
                    WHERE run_id = ?
                    """,
                    (result.run_id,),
                ).fetchone()[0]
                reservation_count = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM computer_execution_physical_resource_reservations
                    """
                ).fetchone()[0]
            self.assertEqual(
                (move_count, operation_count, reservation_count),
                (0, 0, 0),
            )


def _strategy_module() -> ModuleType:
    loaded = sys.modules.get(_TEST_MODULE_NAME)
    if loaded is not None:
        if Path(loaded.__file__).resolve() != SEQUENTIAL_PATH:
            raise AssertionError("sequential strategy test module identity changed")
        return loaded
    spec = importlib.util.spec_from_file_location(_TEST_MODULE_NAME, SEQUENTIAL_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("sequential strategy test module could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[_TEST_MODULE_NAME] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(_TEST_MODULE_NAME, None)
        raise
    return module


class SequentialWorkerStrategyTests(unittest.TestCase):
    def test_parent_runtime_import_never_imports_worker_strategy(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; import agentic_engine_runtime.runtime; "
                    "raise SystemExit("
                    "'agentic_engine_runtime.sequential' in sys.modules)"
                ),
            ],
            cwd=PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_worker_handler_has_the_exact_plain_structural_signature(self) -> None:
        handle = _strategy_module().handle
        signature = inspect.signature(handle)

        self.assertEqual(tuple(signature.parameters), ("request", "context"))
        self.assertTrue(
            all(
                parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
                and parameter.default is inspect.Parameter.empty
                for parameter in signature.parameters.values()
            )
        )
        self.assertFalse(inspect.iscoroutinefunction(handle))
        self.assertFalse(inspect.isgeneratorfunction(handle))
        self.assertFalse(inspect.isasyncgenfunction(handle))

    def test_disabled_memory_defaults_to_exactly_one_model_move(self) -> None:
        context = RecordingSequentialContext(memory_mode="disabled", settings={})

        result = _strategy_module().handle(_request("first", "second"), context)

        self.assertEqual(
            context.sealed_blocks,
            [
                (
                    MappingProxyType({"type": "text", "text": "first"}),
                    MappingProxyType({"type": "text", "text": "second"}),
                )
            ],
        )
        self.assertEqual(context.move_roles, ["model"])
        self.assertEqual(context.transient_seals, [])
        self.assertEqual(
            context.model_calls,
            [{"layout": ("base:0", "base:1"), "generation": {}}],
        )
        self.assertEqual(
            result,
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": "model result 1"}],
            },
        )

    def test_bound_memory_default_recalls_once_then_runs_one_model(self) -> None:
        context = RecordingSequentialContext(memory_mode="bound", settings={})

        result = _strategy_module().handle(_request("goal"), context)

        self.assertEqual(context.move_roles, ["memory", "model"])
        self.assertEqual(
            context.model_calls,
            [
                {
                    "layout": ("memory:0", "memory:2", "base:0"),
                    "generation": {},
                }
            ],
        )
        self.assertEqual(result["output"], [{"type": "text", "text": "model result 1"}])

    def test_bound_limit_one_reserves_the_only_move_for_model(self) -> None:
        context = RecordingSequentialContext(
            memory_mode="bound",
            settings={"max_moves": 1},
        )

        result = _strategy_module().handle(_request("goal"), context)

        self.assertEqual(context.move_roles, ["model"])
        self.assertEqual(context.recall_count, 0)
        self.assertEqual(context.model_calls[0]["layout"], ("base:0",))
        self.assertEqual(result["output"][0]["text"], "model result 1")

    def test_bound_limit_two_counts_recall_and_model(self) -> None:
        context = RecordingSequentialContext(
            memory_mode="bound",
            settings={"max_moves": 2},
        )

        _strategy_module().handle(_request("goal"), context)

        self.assertEqual(context.move_roles, ["memory", "model"])
        self.assertEqual(len(context.model_calls), 1)
        self.assertEqual(context.transient_seals, [])

    def test_disabled_finite_limit_reseals_each_prior_model_output(self) -> None:
        context = RecordingSequentialContext(
            memory_mode="disabled",
            settings={"max_moves": 2},
        )

        result = _strategy_module().handle(_request("goal"), context)

        self.assertEqual(context.move_roles, ["model", "model"])
        self.assertEqual(
            context.model_calls,
            [
                {"layout": ("base:0",), "generation": {}},
                {
                    "layout": ("base:0", "transient:0:0"),
                    "generation": {},
                },
            ],
        )
        self.assertEqual(
            context.transient_seals,
            [({"type": "text", "text": "model result 1"},)],
        )
        self.assertEqual(result["output"][0]["text"], "model result 2")

    def test_computer_model_computer_strategy_uses_only_bound_callbacks(self) -> None:
        first_request = _computer_request("first")
        second_request = _computer_request("second")
        context = RecordingSequentialContext(
            memory_mode="disabled",
            settings={},
            model_results=(
                MappingProxyType(
                    {
                        "schema_id": "agent.run.sequential.model_callback_result.v1",
                        "schema_version": 1,
                        "output": (
                            MappingProxyType(
                                {
                                    "type": "text",
                                    "text": json.dumps(
                                        {
                                            "schema_id": (
                                                "agentic_engine.strategy."
                                                "model_computer_request.v1"
                                            ),
                                            "schema_version": 1,
                                            "request": second_request,
                                        },
                                        sort_keys=True,
                                        separators=(",", ":"),
                                    ),
                                }
                            ),
                        ),
                        "stop_reason": "complete",
                    }
                ),
            ),
        )

        result = _strategy_module().handle(_computer_workflow(first_request), context)

        self.assertEqual(context.move_roles, ["computer", "model", "computer"])
        self.assertEqual(context.computer_calls, [first_request, second_request])
        self.assertEqual(len(context.transient_seals), 1)
        sealed = json.loads(context.transient_seals[0][0]["text"])
        self.assertEqual(sealed["allowance_ordinal"], 1)
        self.assertEqual(sealed["response"]["outcome"], "completed")
        self.assertEqual(
            context.model_calls,
            [
                {
                    "layout": ("base:0", "transient:0:0"),
                    "generation": {},
                }
            ],
        )
        final = json.loads(result["output"][0]["text"])
        self.assertEqual(final["allowance_ordinal"], 2)
        self.assertEqual(final["allowance_remaining"], 0)
        self.assertEqual(final["delegation_state"], "exhausted")

    def test_model_computer_request_accepts_raw_or_one_exact_json_fence(self) -> None:
        second_request = _computer_request("second")
        document = _model_computer_request_document(second_request)
        for text in (
            document,
            f"```json\n{document}\n```",
            f"```json\r\n{document}\r\n```",
        ):
            with self.subTest(text=text[:12]):
                context = RecordingSequentialContext(
                    memory_mode="disabled",
                    settings={},
                    model_results=(_model_result(text),),
                )

                _strategy_module().handle(
                    _computer_workflow(_computer_request("first")), context
                )

                self.assertEqual(context.move_roles, ["computer", "model", "computer"])
                self.assertEqual(
                    context.computer_calls,
                    [_computer_request("first"), second_request],
                )

    def test_computer_workflow_move_limit_fails_before_any_host_operation(self) -> None:
        context = RecordingSequentialContext(
            memory_mode="disabled",
            settings={"max_moves": 2},
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "^agent strategy move limit is insufficient\\.$",
        ):
            _strategy_module().handle(
                _computer_workflow(_computer_request("first")), context
            )

        self.assertEqual(context.events, [])

    def test_computer_workflow_allowance_fails_before_base_sealing_or_effects(
        self,
    ) -> None:
        context = RecordingSequentialContext(
            memory_mode="disabled",
            settings={},
            computer_allowance=1,
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "^agent strategy computer allowance is insufficient\\.$",
        ):
            _strategy_module().handle(
                _computer_workflow(_computer_request("first")), context
            )

        self.assertEqual(context.events, [])
        self.assertEqual(context.move_roles, [])
        self.assertEqual(context.sealed_blocks, [])
        self.assertEqual(context.computer_calls, [])
        self.assertEqual(context.model_calls, [])

    def test_invalid_model_computer_request_never_dispatches_second_effect(
        self,
    ) -> None:
        valid = _model_computer_request_document(_computer_request("second"))
        invalid_documents = {
            "not JSON": "not-json",
            "prose prefix": f"result: {valid}",
            "prose suffix": f"{valid} done",
            "unlabelled fence": f"```\n{valid}\n```",
            "uppercase fence": f"```JSON\n{valid}\n```",
            "multiple fences": f"```json\n{valid}\n```\n```json\n{valid}\n```",
            "mixed LF CRLF fence": f"```json\n{valid}\r\n```",
            "mixed CRLF LF fence": f"```json\r\n{valid}\n```",
            "trailing fence newline": f"```json\n{valid}\n```\n",
            "duplicate key": (
                '{"request":{},"request":{},"schema_id":"agentic_engine.strategy.'
                'model_computer_request.v1","schema_version":1}'
            ),
            "non-finite": valid.replace(
                '"schema_version":1', '"schema_version":NaN', 1
            ),
            "boolean envelope version": valid.rsplit('"schema_version":1', 1)[0]
            + '"schema_version":true}',
            "boolean request version": valid.replace(
                '"schema_version":1},"schema_id"',
                '"schema_version":true},"schema_id"',
                1,
            ),
            "extra envelope key": valid[:-1] + ',"extra":null}',
            "extra request key": valid.replace(
                '"cwd":"/tmp"', '"cwd":"/tmp","extra":null'
            ),
        }
        for label, text in invalid_documents.items():
            with self.subTest(label=label):
                context = RecordingSequentialContext(
                    memory_mode="disabled",
                    settings={},
                    model_results=(_model_result(text),),
                )

                with self.assertRaisesRegex(
                    RuntimeError,
                    "^agent strategy (?:model )?computer request is invalid\\.$",
                ):
                    _strategy_module().handle(
                        _computer_workflow(_computer_request("first")), context
                    )

                self.assertEqual(context.move_roles, ["computer", "model"])
                self.assertEqual(context.computer_calls, [_computer_request("first")])

    def test_bound_limit_seventeen_is_exact_and_uses_only_previous_output(self) -> None:
        context = RecordingSequentialContext(
            memory_mode="bound",
            settings={"max_moves": 17},
        )

        result = _strategy_module().handle(_request("goal"), context)

        self.assertEqual(context.recall_count, 1)
        self.assertEqual(len(context.move_roles), 17)
        self.assertEqual(context.move_roles[0], "memory")
        self.assertEqual(context.move_roles[1:], ["model"] * 16)
        self.assertEqual(len(context.transient_seals), 15)
        fixed = ("memory:0", "memory:2", "base:0")
        self.assertEqual(context.model_calls[0]["layout"], fixed)
        for index, call in enumerate(context.model_calls[1:]):
            self.assertEqual(call["layout"], (*fixed, f"transient:{index}:0"))
        self.assertEqual(result["output"][0]["text"], "model result 16")

    def test_absent_and_positive_move_limits_are_plugin_private(self) -> None:
        maximum_moves = _strategy_module()._maximum_moves
        absent = RecordingSequentialContext(memory_mode="disabled", settings={})
        finite = RecordingSequentialContext(
            memory_mode="disabled",
            settings={"max_moves": 7},
        )

        self.assertIsNone(maximum_moves(absent))
        self.assertEqual(maximum_moves(finite), 7)

    def test_null_boolean_non_integer_and_non_positive_limits_fail_before_work(
        self,
    ) -> None:
        for invalid in (None, True, False, 0, -1, 1.0, "2"):
            with self.subTest(invalid=invalid):
                context = RecordingSequentialContext(
                    memory_mode="bound",
                    settings={"max_moves": invalid},
                )
                with self.assertRaisesRegex(
                    RuntimeError,
                    "^agent strategy move limit is invalid\\.$",
                ):
                    _strategy_module().handle(_request("goal"), context)
                self.assertEqual(context.events, [])

    def test_malformed_or_null_model_output_fails_without_resealing(self) -> None:
        malformed = (
            None,
            MappingProxyType({"output": None}),
            MappingProxyType({"output": ()}),
            MappingProxyType({"output": []}),
            MappingProxyType({"output": (MappingProxyType({"type": "text"}),)}),
            MappingProxyType(
                {"output": (MappingProxyType({"type": "text", "text": ""}),)}
            ),
        )
        for result in malformed:
            with self.subTest(result=result):
                context = RecordingSequentialContext(
                    memory_mode="disabled",
                    settings={"max_moves": 2},
                    model_results=(result,),
                )
                with self.assertRaisesRegex(
                    RuntimeError,
                    "^agent strategy model output is invalid\\.$",
                ):
                    _strategy_module().handle(_request("goal"), context)
                self.assertEqual(context.move_roles, ["model"])
                self.assertEqual(context.transient_seals, [])

    def test_worker_module_has_no_core_or_provider_imports(self) -> None:
        tree = ast.parse(
            SEQUENTIAL_PATH.read_text(encoding="utf-8"),
            filename=str(SEQUENTIAL_PATH),
        )
        imported_modules = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        }

        self.assertFalse(
            any(
                module == "branespace"
                or module.startswith("branespace.")
                or module == "plugins"
                or module.startswith("plugins.")
                for module in imported_modules
            )
        )
        parent_tree = ast.parse(
            RUNTIME_PATH.read_text(encoding="utf-8"),
            filename=str(RUNTIME_PATH),
        )
        self.assertFalse(
            any(
                isinstance(node, (ast.Import, ast.ImportFrom))
                and "sequential" in ast.unparse(node)
                for node in ast.walk(parent_tree)
            )
        )


def _request(*texts: str) -> MappingProxyType[str, Any]:
    return MappingProxyType(
        {
            "schema_version": 1,
            "goal": tuple(
                MappingProxyType({"type": "text", "text": text}) for text in texts
            ),
        }
    )


class RecordingSequentialContext:
    def __init__(
        self,
        *,
        memory_mode: str,
        settings: dict[str, Any],
        computer_allowance: int = 2,
        model_results: tuple[Any, ...] | None = None,
        computer_results: tuple[Any, ...] | None = None,
    ) -> None:
        self.memory_mode = memory_mode
        self.computer_plan = MappingProxyType(
            {
                "schema_id": "agent.run.sequential.computer_plan.v1",
                "schema_version": 1,
                "allowance_total": computer_allowance,
            }
        )
        self.plugin_settings = MappingProxyType(
            {
                "schema_id": "agent.run.sequential.worker_settings.v1",
                "schema_version": 1,
                "plugin_id": "ai.branespace.core.agentic_engine",
                "plugin_version": "0.3.0",
                "manifest_digest": "sha256:" + "a" * 64,
                "revision": None,
                "settings": MappingProxyType(dict(settings)),
            }
        )
        self._model_results = model_results
        self._computer_results = computer_results
        self.sealed_blocks: list[tuple[Any, ...]] = []
        self.transient_seals: list[tuple[dict[str, str], ...]] = []
        self.recall_count = 0
        self.model_calls: list[dict[str, Any]] = []
        self.computer_calls: list[dict[str, Any]] = []
        self.move_roles: list[str] = []
        self.events: list[str] = []

    def seal_base_blocks(self, blocks: tuple[Any, ...], /) -> tuple[str, ...]:
        self.events.append("seal_base")
        self.sealed_blocks.append(blocks)
        return tuple(f"base:{index}" for index, _ in enumerate(blocks))

    def seal_transient_blocks(
        self,
        blocks: tuple[dict[str, str], ...],
        /,
    ) -> tuple[str, ...]:
        self.events.append("seal_transient")
        copied = tuple(dict(block) for block in blocks)
        seal_ordinal = len(self.transient_seals)
        self.transient_seals.append(copied)
        return tuple(
            f"transient:{seal_ordinal}:{index}" for index, _ in enumerate(copied)
        )

    def recall_bound_memory(self) -> MappingProxyType[str, Any]:
        self.events.append("memory")
        self.move_roles.append("memory")
        self.recall_count += 1
        return MappingProxyType(
            {
                "schema_id": "agent.run.sequential.memory_recall_result.v1",
                "schema_version": 1,
                "state": "contributed",
                "items": (
                    MappingProxyType(
                        {"item_ordinal": 0, "text": "remember", "handle": "memory:0"}
                    ),
                    MappingProxyType(
                        {"item_ordinal": 1, "text": "remember", "handle": "memory:1"}
                    ),
                    MappingProxyType(
                        {"item_ordinal": 2, "text": "distinct", "handle": "memory:2"}
                    ),
                ),
            }
        )

    def invoke_bound_model_inference(
        self,
        *,
        layout: tuple[Any, ...],
        generation: dict[str, Any],
    ) -> Any:
        self.events.append("model")
        self.move_roles.append("model")
        self.model_calls.append({"layout": layout, "generation": dict(generation)})
        call_ordinal = len(self.model_calls)
        if self._model_results is not None:
            if call_ordinal > len(self._model_results):
                raise AssertionError("scripted model results exhausted")
            return self._model_results[call_ordinal - 1]
        return MappingProxyType(
            {
                "schema_id": "agent.run.sequential.model_callback_result.v1",
                "schema_version": 1,
                "output": (
                    MappingProxyType(
                        {"type": "text", "text": f"model result {call_ordinal}"}
                    ),
                ),
                "stop_reason": "complete",
            }
        )

    def execute_bound_computer(self, *, request: dict[str, Any]) -> Any:
        self.events.append("computer")
        self.move_roles.append("computer")
        self.computer_calls.append(dict(request))
        call_ordinal = len(self.computer_calls)
        if self._computer_results is not None:
            if call_ordinal > len(self._computer_results):
                raise AssertionError("scripted computer results exhausted")
            return self._computer_results[call_ordinal - 1]
        remaining = 2 - call_ordinal
        return MappingProxyType(
            {
                "schema_id": "agent.run.sequential.computer_callback_result.v1",
                "schema_version": 1,
                "allowance_ordinal": call_ordinal,
                "allowance_remaining": remaining,
                "delegation_state": "exhausted" if remaining == 0 else "active",
                "response": MappingProxyType(
                    {
                        "schema_version": 1,
                        "outcome": "completed",
                        "termination": MappingProxyType(
                            {"kind": "exit_code", "code": 0}
                        ),
                        "stdout": MappingProxyType(
                            {
                                "data_base64": "",
                                "byte_count": 0,
                                "complete": True,
                            }
                        ),
                        "stderr": MappingProxyType(
                            {
                                "data_base64": "",
                                "byte_count": 0,
                                "complete": True,
                            }
                        ),
                    }
                ),
            }
        )


def _computer_request(label: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "executable": "/bin/printf",
        "arguments": ["%s", label],
        "cwd": "/tmp",
    }


def _computer_workflow(first_request: dict[str, Any]) -> MappingProxyType[str, Any]:
    return _request(
        json.dumps(
            {
                "schema_id": "agentic_engine.strategy.computer_model_computer.v1",
                "schema_version": 1,
                "first_request": first_request,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def _model_computer_request_document(request: dict[str, Any]) -> str:
    return json.dumps(
        {
            "schema_id": "agentic_engine.strategy.model_computer_request.v1",
            "schema_version": 1,
            "request": request,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _model_result(text: str) -> MappingProxyType[str, Any]:
    return MappingProxyType(
        {
            "schema_id": "agent.run.sequential.model_callback_result.v1",
            "schema_version": 1,
            "output": (MappingProxyType({"type": "text", "text": text}),),
            "stop_reason": "complete",
        }
    )


if __name__ == "__main__":
    unittest.main()
