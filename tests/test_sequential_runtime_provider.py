from __future__ import annotations

import ast
import importlib
import importlib.util
import inspect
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

        runtime_support = _core_sequential_runtime_support()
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
        model_results: tuple[Any, ...] | None = None,
    ) -> None:
        self.memory_mode = memory_mode
        self.plugin_settings = MappingProxyType(
            {
                "schema_id": "agent.run.sequential.worker_settings.v1",
                "schema_version": 1,
                "plugin_id": "ai.branespace.core.agentic_engine",
                "plugin_version": "0.2.0",
                "manifest_digest": "sha256:" + "a" * 64,
                "revision": None,
                "settings": MappingProxyType(dict(settings)),
            }
        )
        self._model_results = model_results
        self.sealed_blocks: list[tuple[Any, ...]] = []
        self.transient_seals: list[tuple[dict[str, str], ...]] = []
        self.recall_count = 0
        self.model_calls: list[dict[str, Any]] = []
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


if __name__ == "__main__":
    unittest.main()
