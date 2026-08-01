from __future__ import annotations

import ast
import hashlib
import importlib.util
import inspect
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from collections import deque
from contextlib import closing
from pathlib import Path
from types import ModuleType
from typing import Any

from tests.dynamic_agent_callback_fixture import DynamicAgentCallbackFixture
from tests.test_agentic_engine_plugin import (
    branespace_repo,
    import_branespace_host,
    load_core_baseline,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_HASHES = {
    "plugin.json": "8c9a142d74145fefcdf349207dea9a9b4a61c121fced98bffc5bd6a5ca921d42",
    "agentic_engine_runtime/__init__.py": (
        "ce7398fa4820367dc92bb4ac8a324e2599b0edc3120ba2fdb09a1cc2f05388de"
    ),
    "agentic_engine_runtime/runtime.py": (
        "a8a85bd2aa00a8733dc3c47e2187b747195ae373d67fa09b6ecda8fb5a4b99b1"
    ),
    "agentic_engine_runtime/sequential.py": (
        "ca7fb47180e9266d003ca78a14c5caa974e3f6eaa7e72c5118bdbbe1694ef2bb"
    ),
    "agentic_engine_plugin/__init__.py": (
        "f9c09ae9c71e63032d82bf02805fd21d92a6c73427cb49f293f2cc419c7ee29a"
    ),
    "agentic_engine_plugin/bindings.py": (
        "310be5fb2267bfbb0af6132255ada1c6a9bde4f8b6516db9f8fec716b3d3f40b"
    ),
    "agentic_engine_plugin/downstream.py": (
        "0bc7b9eea53d092bb70a3f4f072558e67008f5756e6da975688be4c3447cdd0c"
    ),
    "agentic_engine_plugin/engine_contracts.py": (
        "76b896ff4bcb42a511d95534b890251a14a9871a96118ee859cd71cada8b0ee3"
    ),
    "agentic_engine_plugin/model_infer_adapter.py": (
        "092c7d2489d3927f6460c6a71621bb7a09dc5ba15ed9918a9277e1e57bcfec57"
    ),
    "agentic_engine_plugin/provider_contract.py": (
        "21b34e8be5fe5d8bb263d35f0609e4fd8267473466d2806a793003508744aa81"
    ),
}
FORBIDDEN_POLICY_KEYS = {
    "max_moves",
    "move_limit",
    "token_budget",
    "cost_budget",
    "time_budget",
    "time_budget_ms",
    "timeout",
    "timeout_ms",
    "deadline",
    "remaining_budget",
    "budget_exhausted",
}


def _load_exact_core_test_module(stem: str) -> ModuleType:
    import_branespace_host()
    repo = branespace_repo()
    baseline = load_core_baseline()
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if commit != baseline["core_commit"] or status:
        raise AssertionError("Core checkout does not match the exact clean baseline.")

    path = (repo / "tests" / f"{stem}.py").resolve()
    module_name = f"_branespace_adr116_{stem}_{baseline['core_commit']}"
    loaded = sys.modules.get(module_name)
    if loaded is not None:
        if (
            not isinstance(loaded, ModuleType)
            or Path(loaded.__file__).resolve() != path
        ):
            raise AssertionError("Core proof module identity is inconsistent.")
        return loaded
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise AssertionError("Core proof module could not be loaded.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    if Path(module.__file__).resolve() != path or module.__name__.startswith("tests."):
        raise AssertionError("Core proof module was loaded through an unsafe identity.")
    return module


def _scripted_response(decision: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "output": [{"type": "text", "text": decision}],
        "stop_reason": "complete",
        "usage": {},
    }


def _inspect_result(
    proof: ModuleType, inspector: ModuleType, result: Any
) -> dict[str, Any]:
    if not isinstance(result.job_id, str) or not isinstance(result.run_id, str):
        raise AssertionError("Core proof did not return durable parent ids.")
    return dict(
        inspector.inspect_database(
            proof.database_path(result.app_home),
            job_id=result.job_id,
            run_id=result.run_id,
        )
    )


def _job_binding_digest(database: Path, job_id: str) -> str:
    with closing(sqlite3.connect(database)) as connection:
        row = connection.execute(
            "SELECT payload_json FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
    if row is None:
        raise AssertionError("proof Job is missing.")
    payload = json.loads(row[0])
    return str(payload["binding_digest"])


def _durable_payloads(database: Path) -> tuple[object, ...]:
    documents: list[object] = []
    with closing(sqlite3.connect(database)) as connection:
        for table_name in ("jobs", "moves", "events"):
            rows = connection.execute(
                f"SELECT payload_json FROM {table_name}"
            ).fetchall()
            documents.extend(json.loads(row[0]) for row in rows)
    return tuple(documents)


def _recursive_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        keys = {str(key) for key in value}
        for nested in value.values():
            keys.update(_recursive_keys(nested))
        return keys
    if isinstance(value, (list, tuple)):
        keys: set[str] = set()
        for nested in value:
            keys.update(_recursive_keys(nested))
        return keys
    return set()


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((item.value for item in call.keywords if item.arg == name), None)


class DynamicAgentCallbackExternalProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.proof = _load_exact_core_test_module("dynamic_agent_callback_proof")
        cls.inspector = _load_exact_core_test_module(
            "dynamic_agent_callback_restart_probe"
        )

    def test_exact_pinned_loader_avoids_the_external_tests_package(self) -> None:
        repo = branespace_repo()
        for module, stem in (
            (self.proof, "dynamic_agent_callback_proof"),
            (self.inspector, "dynamic_agent_callback_restart_probe"),
        ):
            with self.subTest(stem=stem):
                self.assertEqual(
                    Path(module.__file__).resolve(),
                    (repo / "tests" / f"{stem}.py").resolve(),
                )
                self.assertFalse(module.__name__.startswith("tests."))
                self.assertIs(sys.modules[module.__name__], module)

    def test_default_engine_continuation_is_output_driven_under_one_binding(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            script: deque[str] = deque()
            provider_calls: list[object] = []

            def model_handler(payload: object) -> object:
                provider_calls.append(payload)
                if not script:
                    raise RuntimeError("script exhausted")
                return _scripted_response(script.popleft())

            core_fixture = self.proof.build_dynamic_agent_preparation_fixture(
                Path(tmpdir),
                model_handler=model_handler,
            )
            self.proof.grant_dynamic_agent_operation_authorities(core_fixture)
            prepared = self.proof.prepare_fixture_operation(core_fixture)
            engine = DynamicAgentCallbackFixture()
            self.assertIsNone(engine.max_moves)

            for callback_count in (1, 2, 17):
                with self.subTest(callback_count=callback_count):
                    script.extend(["continue"] * (callback_count - 1))
                    script.append("complete")
                    call_offset = len(provider_calls)
                    result = self.proof.invoke_dynamic_agent_callback_proof(
                        core_fixture,
                        prepared=prepared,
                        agent_handler=engine,
                        request={"prompt": f"transient engine prompt {callback_count}"},
                    )
                    inspection = _inspect_result(self.proof, self.inspector, result)

                    self.assertEqual(result.invocation_state, "completed")
                    self.assertEqual(result.completed_move_count, callback_count)
                    self.assertEqual(len(provider_calls) - call_offset, callback_count)
                    self.assertEqual(tuple(script), ())
                    self.assertEqual(inspection["move_count"], callback_count)
                    self.assertEqual(inspection["completed_move_count"], callback_count)
                    self.assertEqual(
                        [move["sequence"] for move in inspection["moves"]],
                        list(range(1, callback_count + 1)),
                    )
                    self.assertEqual(
                        _job_binding_digest(
                            self.proof.database_path(result.app_home),
                            result.job_id,
                        ),
                        prepared.binding_digest,
                    )

    def test_plugin_local_optional_limit_stops_before_third_host_callback(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            script = deque(("continue", "continue", "complete"))
            provider_calls: list[object] = []

            def model_handler(payload: object) -> object:
                provider_calls.append(payload)
                return _scripted_response(script.popleft())

            core_fixture = self.proof.build_dynamic_agent_preparation_fixture(
                Path(tmpdir),
                model_handler=model_handler,
            )
            self.proof.grant_dynamic_agent_operation_authorities(core_fixture)
            prepared = self.proof.prepare_fixture_operation(core_fixture)
            engine = DynamicAgentCallbackFixture(max_moves=2)
            result = self.proof.invoke_dynamic_agent_callback_proof(
                core_fixture,
                prepared=prepared,
                agent_handler=engine,
                request={"prompt": "transient plugin-local limit prompt"},
            )
            inspection = _inspect_result(self.proof, self.inspector, result)
            database = self.proof.database_path(result.app_home)
            durable_payloads = _durable_payloads(database)
            durable_bytes = database.read_bytes()

            self.assertEqual(engine.max_moves, 2)
            self.assertEqual(len(provider_calls), 2)
            self.assertEqual(tuple(script), ("complete",))
            self.assertEqual(result.invocation_state, "failed")
            self.assertEqual(result.invocation_reason, self.proof.PROOF_FAILED_REASON)
            self.assertEqual(result.completed_move_count, 2)
            self.assertEqual(inspection["job"]["state"], "failed")
            self.assertEqual(inspection["run"]["state"], "failed")
            self.assertEqual(inspection["move_count"], 2)
            self.assertEqual(inspection["completed_move_count"], 2)
            self.assertIsNone(inspection["active_move_state"])
            self.assertEqual(
                inspection["closure"]["event_type"],
                self.proof.PROOF_FAILURE_EVENT_TYPE,
            )
            self.assertTrue(
                _recursive_keys(durable_payloads).isdisjoint(FORBIDDEN_POLICY_KEYS)
            )
            serialized = json.dumps(durable_payloads, sort_keys=True)
            self.assertNotIn("budget_exhausted", serialized)
            self.assertNotIn("dynamic agent fixture stopped", serialized)
            for marker in (
                b"max_moves",
                b"move_limit",
                b"budget_exhausted",
                b"dynamic agent fixture stopped",
            ):
                self.assertNotIn(marker, durable_bytes)

    def test_production_agentic_files_are_exactly_byte_frozen(self) -> None:
        production_paths = {"plugin.json"}
        for directory in ("agentic_engine_runtime", "agentic_engine_plugin"):
            production_paths.update(
                path.relative_to(PROJECT_ROOT).as_posix()
                for path in (PROJECT_ROOT / directory).rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            )

        self.assertEqual(production_paths, set(PRODUCTION_HASHES))
        for relative_path, expected_digest in PRODUCTION_HASHES.items():
            with self.subTest(path=relative_path):
                self.assertEqual(
                    hashlib.sha256(
                        (PROJECT_ROOT / relative_path).read_bytes()
                    ).hexdigest(),
                    expected_digest,
                )

    def test_production_runtime_keeps_model_only_one_shot_and_separates_memory_profile(
        self,
    ) -> None:
        runtime_path = PROJECT_ROOT / "agentic_engine_runtime" / "runtime.py"
        source = runtime_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(runtime_path))
        functions = {
            node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
        }
        handler = functions["handle_agent_run"]
        memory_handler = functions["handle_memory_aware_agent_run"]
        register = functions["register"]

        self.assertEqual(
            [argument.arg for argument in handler.args.args],
            ["request", "context"],
        )
        self.assertEqual(
            sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "invoke_bound_model_inference"
                for node in ast.walk(handler)
            ),
            1,
        )
        self.assertFalse(
            any(
                isinstance(node, (ast.For, ast.While, ast.AsyncFor))
                for node in ast.walk(handler)
            )
        )
        self.assertFalse(
            any(
                isinstance(node, (ast.Global, ast.Nonlocal))
                for node in ast.walk(handler)
            )
        )

        agent_provider_calls = tuple(
            node
            for node in ast.walk(register)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "provide_capability"
            and isinstance(_keyword(node, "capability_name"), ast.Constant)
            and _keyword(node, "capability_name").value == "agent.run"
        )
        self.assertEqual(len(agent_provider_calls), 3)
        self.assertEqual(
            {
                ast.unparse(handler_keyword)
                for call in agent_provider_calls
                if (handler_keyword := _keyword(call, "handler")) is not None
            },
            {"handle_agent_run", "handle_memory_aware_agent_run"},
        )
        self.assertEqual(
            sum(_keyword(call, "handler") is None for call in agent_provider_calls),
            1,
        )
        requirement_calls = tuple(
            node
            for node in ast.walk(register)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "declare_agent_run_model_requirement"
        )
        self.assertEqual(len(requirement_calls), 1)
        self.assertEqual(
            ast.unparse(_keyword(requirement_calls[0], "execution_profile")),
            "AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE",
        )
        memory_requirement_calls = tuple(
            node
            for node in ast.walk(register)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "declare_agent_run_memory_aware_requirement"
        )
        self.assertEqual(len(memory_requirement_calls), 1)
        self.assertEqual(
            ast.unparse(_keyword(memory_requirement_calls[0], "execution_profile")),
            "AGENT_RUN_MEMORY_AWARE_EXECUTION_PROFILE",
        )
        worker_handler_calls = tuple(
            node
            for node in ast.walk(register)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "declare_agent_run_worker_handler"
        )
        self.assertEqual(len(worker_handler_calls), 1)
        self.assertEqual(
            ast.unparse(_keyword(worker_handler_calls[0], "execution_profile")),
            "AGENT_RUN_SEQUENTIAL_EXECUTION_PROFILE",
        )
        self.assertEqual(
            ast.unparse(_keyword(worker_handler_calls[0], "staged_module_name")),
            "'agentic_engine_runtime.sequential'",
        )
        profiles = {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.startswith("agent.run.")
        }
        self.assertEqual(
            profiles,
            {
                "agent.run.single_move.model_only.v1",
                "agent.run.single_move.memory_aware.v1",
                "agent.run.sequential.trusted_host.v1",
            },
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
                name == "branespace" or name.startswith("branespace.")
                for name in imported_modules
            )
        )
        handler_names = {
            node.id for node in ast.walk(handler) if isinstance(node, ast.Name)
        } | {node.attr for node in ast.walk(handler) if isinstance(node, ast.Attribute)}
        forbidden_handler_names = {
            "max_moves",
            "move_limit",
            "token_budget",
            "cost_budget",
            "time_budget",
            "timeout",
            "deadline",
            "provider_id",
            "model_id",
            "job_id",
            "run_id",
            "move_id",
            "registry",
            "discover",
            "create_job",
            "create_run",
            "create_move",
            "transition_job",
            "transition_run",
            "transition_move",
        }
        self.assertTrue(handler_names.isdisjoint(forbidden_handler_names))
        self.assertNotIn("feature_flag", source)
        self.assertNotIn("os.environ", source)
        self.assertNotIn("getenv", source)

        memory_callback_names = tuple(
            node.func.attr
            for node in ast.walk(memory_handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
        )
        self.assertEqual(
            memory_callback_names,
            (
                "seal_base_blocks",
                "recall_bound_memory",
                "invoke_bound_model_inference",
            ),
        )
        memory_handler_names = {
            node.id for node in ast.walk(memory_handler) if isinstance(node, ast.Name)
        } | {
            node.attr
            for node in ast.walk(memory_handler)
            if isinstance(node, ast.Attribute)
        }
        self.assertTrue(
            memory_handler_names.isdisjoint(
                {
                    "max_moves",
                    "move_limit",
                    "token_budget",
                    "cost_budget",
                    "time_budget",
                    "timeout",
                    "deadline",
                    "provider_id",
                    "model_id",
                    "registry",
                    "discover",
                    "create_job",
                    "create_run",
                    "create_move",
                }
            )
        )

    def test_fixture_exposes_only_narrow_callback_and_private_move_limit(self) -> None:
        fixture_path = PROJECT_ROOT / "tests" / "dynamic_agent_callback_fixture.py"
        source = fixture_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(fixture_path))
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
        self.assertEqual(imported_modules, {"__future__", "collections.abc", "typing"})
        self.assertEqual(DynamicAgentCallbackFixture.__slots__, ("max_moves",))
        self.assertIsNone(
            inspect.signature(DynamicAgentCallbackFixture)
            .parameters["max_moves"]
            .default
        )
        callback_calls = tuple(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "invoke_bound_model_inference"
        )
        self.assertEqual(len(callback_calls), 1)
        self.assertFalse(
            any(
                isinstance(node, (ast.Assign, ast.AnnAssign))
                and any(
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                    and target.attr != "max_moves"
                    for target in (
                        node.targets if isinstance(node, ast.Assign) else (node.target,)
                    )
                )
                for node in ast.walk(tree)
            )
        )
        forbidden_terms = (
            "branespace",
            "agentic_engine_plugin",
            "importlib",
            "provider_id",
            "plugin_id",
            "model_id",
            "job_id",
            "run_id",
            "move_id",
            "registry",
            "discover",
            "invoke_capability",
            "create_job",
            "create_run",
            "create_move",
            "transition_job",
            "transition_run",
            "transition_move",
            "sqlite",
            "database",
            "token_budget",
            "cost_budget",
            "time_budget",
            "timeout",
            "deadline",
            "persist",
        )
        self.assertFalse(any(term in source for term in forbidden_terms))


if __name__ == "__main__":
    unittest.main()
