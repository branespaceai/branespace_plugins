from __future__ import annotations

import ast
import hashlib
import importlib
import importlib.util
import inspect
import json
import sqlite3
import sys
import tempfile
import unittest
from collections import deque
from contextlib import closing
from pathlib import Path
from types import ModuleType
from typing import Any

from scripts.verify import command_output
from tests.dynamic_agent_callback_fixture import DynamicAgentCallbackFixture
from tests.test_agentic_engine_plugin import (
    branespace_repo,
    import_branespace_host,
    load_core_baseline,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_PROOF_RELATIVE_DIRECTORY = Path("tests/system/agents/runs")
PRODUCTION_HASHES = {
    "plugin.json": "0a249d73a91cf50074ad92f4705fe95ff2202bbc0dc935457f1c938291f7ebb9",
    "agentic_engine_runtime/__init__.py": (
        "621cb0d5e13e0b1f3eca5193c30d2a0a4ca4ab5d65ba4b2c8d8a73a52e53a84c"
    ),
    "agentic_engine_runtime/runtime.py": (
        "04d091e6f953e04e0f505839bb17fc5416d7a00ce954bf2479685897e9afac0d"
    ),
    "agentic_engine_runtime/sequential.py": (
        "0204fef39cb2927b389d885214f13cd991a9c1763cb121d3b32472463ede4b3e"
    ),
    "agentic_engine_plugin/__init__.py": (
        "f9c09ae9c71e63032d82bf02805fd21d92a6c73427cb49f293f2cc419c7ee29a"
    ),
    "agentic_engine_plugin/bindings.py": (
        "595696dc79c649575ab310131a5c84cfb2f0e85466106770fbcd27c0269066ed"
    ),
    "agentic_engine_plugin/downstream.py": (
        "873cd01da7d3e946f6c9b7cdd7a4323c1c896996e47c2313da83b177e694be33"
    ),
    "agentic_engine_plugin/engine_contracts.py": (
        "878ee782c1525077432f78853a2f8a49f785ac85221fee2c05aaf7cc5300223b"
    ),
    "agentic_engine_plugin/model_infer_adapter.py": (
        "cc80cb1c87fd7931a77b5879a286851eb12d9d7c7554fd9b41f6513ca8e62b99"
    ),
    "agentic_engine_plugin/provider_contract.py": (
        "304f95d38ef0dd57881bf1423389417148ac7b57e8c00324338a8ecda1b6a9d5"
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


def _assert_exact_core_system_test_modules(repo: Path) -> None:
    core_tests = (repo / "tests").resolve()
    for module_name, module in tuple(sys.modules.items()):
        if module_name != "tests.system" and not module_name.startswith("tests.system."):
            continue
        module_file = getattr(module, "__file__", None)
        if not isinstance(module_file, str) or not Path(module_file).resolve().is_relative_to(
            core_tests
        ):
            raise AssertionError("Core proof dependency identity is inconsistent.")


def _mount_exact_core_tests_package(repo: Path) -> None:
    tests_package = sys.modules.get("tests")
    package_path = getattr(tests_package, "__path__", None)
    if not isinstance(tests_package, ModuleType) or package_path is None:
        raise AssertionError("External tests namespace is unavailable.")

    external_tests = (PROJECT_ROOT / "tests").resolve()
    core_tests = (repo / "tests").resolve()
    if (external_tests / "system").exists() or (external_tests / "system.py").exists():
        raise AssertionError("External tests shadow the pinned Core system package.")
    allowed_paths = {external_tests, core_tests}
    mounted_paths = {Path(item).resolve() for item in package_path}
    if external_tests not in mounted_paths or not mounted_paths.issubset(allowed_paths):
        raise AssertionError("Tests namespace contains an unexpected search path.")
    if core_tests not in mounted_paths:
        package_path.append(str(core_tests))
        mounted_paths = {Path(item).resolve() for item in package_path}
    if mounted_paths != allowed_paths:
        raise AssertionError("Exact Core tests namespace could not be mounted.")
    _assert_exact_core_system_test_modules(repo)


def _exact_clean_core_checkout() -> tuple[Path, str]:
    import_branespace_host()
    repo = branespace_repo()
    baseline = load_core_baseline()
    commit = command_output("-C", str(repo), "rev-parse", "--verify", "HEAD^{commit}").strip()
    status = command_output(
        "-C",
        str(repo),
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    ).strip()
    if commit != baseline["core_commit"] or status:
        raise AssertionError("Core checkout does not match the exact clean baseline.")
    return repo, commit


def _load_exact_core_test_module(stem: str) -> ModuleType:
    repo, commit = _exact_clean_core_checkout()

    _mount_exact_core_tests_package(repo)
    path = (repo / CORE_PROOF_RELATIVE_DIRECTORY / f"{stem}.py").resolve()
    module_name = f"_branespace_adr123_{stem}_{commit}"
    loaded = sys.modules.get(module_name)
    if loaded is not None:
        if not isinstance(loaded, ModuleType) or Path(loaded.__file__).resolve() != path:
            raise AssertionError("Core proof module identity is inconsistent.")
        _assert_exact_core_system_test_modules(repo)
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
    _assert_exact_core_system_test_modules(repo)
    return module


def _load_exact_core_support_module(stem: str) -> ModuleType:
    repo, _commit = _exact_clean_core_checkout()
    _mount_exact_core_tests_package(repo)
    module_name = f"tests.system.agents.runs.{stem}"
    module = importlib.import_module(module_name)
    path = (repo / CORE_PROOF_RELATIVE_DIRECTORY / f"{stem}.py").resolve()
    if not isinstance(module, ModuleType) or Path(module.__file__).resolve() != path:
        raise AssertionError("Core support module identity is inconsistent.")
    _assert_exact_core_system_test_modules(repo)
    return module


def _scripted_response(decision: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "output": [{"type": "text", "text": decision}],
        "stop_reason": "complete",
        "usage": {},
    }


def _core_database_path(app_home: Path) -> Path:
    from branespace.data_layer.sqlite.database.manager import database_path

    module = sys.modules.get(database_path.__module__)
    expected = (branespace_repo() / "branespace/data_layer/sqlite/database/manager.py").resolve()
    if not isinstance(module, ModuleType) or Path(module.__file__).resolve() != expected:
        raise AssertionError("Core database manager identity is inconsistent.")
    return database_path(app_home)


def _inspect_result(inspector: ModuleType, result: Any) -> dict[str, Any]:
    if not isinstance(result.job_id, str) or not isinstance(result.run_id, str):
        raise AssertionError("Core proof did not return durable parent ids.")
    return dict(
        inspector.inspect_database(
            _core_database_path(result.app_home),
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
            rows = connection.execute(f"SELECT payload_json FROM {table_name}").fetchall()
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
        cls.inspector = _load_exact_core_test_module("dynamic_agent_callback_restart_probe")
        cls.preparation = _load_exact_core_support_module("dynamic_agent_preparation_fixture")
        cls.operation = _load_exact_core_support_module("dynamic_agent_operation")
        cls.readback = _load_exact_core_support_module("dynamic_agent_proof_readback")

    def test_exact_pinned_loader_keeps_all_module_identities_in_core(self) -> None:
        repo = branespace_repo()
        tests_package = sys.modules["tests"]
        self.assertEqual(
            {Path(item).resolve() for item in tests_package.__path__},
            {(PROJECT_ROOT / "tests").resolve(), (repo / "tests").resolve()},
        )
        for module, stem in (
            (self.proof, "dynamic_agent_callback_proof"),
            (self.inspector, "dynamic_agent_callback_restart_probe"),
        ):
            with self.subTest(stem=stem):
                self.assertEqual(
                    Path(module.__file__).resolve(),
                    (repo / CORE_PROOF_RELATIVE_DIRECTORY / f"{stem}.py").resolve(),
                )
                self.assertFalse(module.__name__.startswith("tests."))
                self.assertIs(sys.modules[module.__name__], module)
        for module, stem in (
            (self.preparation, "dynamic_agent_preparation_fixture"),
            (self.operation, "dynamic_agent_operation"),
            (self.readback, "dynamic_agent_proof_readback"),
        ):
            with self.subTest(stem=stem):
                self.assertEqual(
                    Path(module.__file__).resolve(),
                    (repo / CORE_PROOF_RELATIVE_DIRECTORY / f"{stem}.py").resolve(),
                )
                self.assertEqual(module.__name__, f"tests.system.agents.runs.{stem}")
                self.assertIs(sys.modules[module.__name__], module)
        _assert_exact_core_system_test_modules(repo)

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

            core_fixture = self.preparation.build_dynamic_agent_preparation_fixture(
                Path(tmpdir),
                model_handler=model_handler,
            )
            self.operation.grant_dynamic_agent_operation_authorities(core_fixture)
            prepared = self.operation.prepare_fixture_operation(core_fixture)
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
                    inspection = _inspect_result(self.inspector, result)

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
                            _core_database_path(result.app_home),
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

            core_fixture = self.preparation.build_dynamic_agent_preparation_fixture(
                Path(tmpdir),
                model_handler=model_handler,
            )
            self.operation.grant_dynamic_agent_operation_authorities(core_fixture)
            prepared = self.operation.prepare_fixture_operation(core_fixture)
            engine = DynamicAgentCallbackFixture(max_moves=2)
            result = self.proof.invoke_dynamic_agent_callback_proof(
                core_fixture,
                prepared=prepared,
                agent_handler=engine,
                request={"prompt": "transient plugin-local limit prompt"},
            )
            inspection = _inspect_result(self.inspector, result)
            database = _core_database_path(result.app_home)
            durable_payloads = _durable_payloads(database)
            durable_bytes = database.read_bytes()

            self.assertEqual(engine.max_moves, 2)
            self.assertEqual(len(provider_calls), 2)
            self.assertEqual(tuple(script), ("complete",))
            self.assertEqual(result.invocation_state, "failed")
            self.assertEqual(result.invocation_reason, self.readback.PROOF_FAILED_REASON)
            self.assertEqual(result.completed_move_count, 2)
            self.assertEqual(inspection["job"]["state"], "failed")
            self.assertEqual(inspection["run"]["state"], "failed")
            self.assertEqual(inspection["move_count"], 2)
            self.assertEqual(inspection["completed_move_count"], 2)
            self.assertIsNone(inspection["active_move_state"])
            self.assertEqual(
                inspection["closure"]["event_type"],
                self.readback.PROOF_FAILURE_EVENT_TYPE,
            )
            self.assertTrue(_recursive_keys(durable_payloads).isdisjoint(FORBIDDEN_POLICY_KEYS))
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
                    hashlib.sha256((PROJECT_ROOT / relative_path).read_bytes()).hexdigest(),
                    expected_digest,
                )

    def test_production_runtime_keeps_bounded_one_shot_profiles_and_separates_memory(
        self,
    ) -> None:
        runtime_path = PROJECT_ROOT / "agentic_engine_runtime" / "runtime.py"
        source = runtime_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(runtime_path))
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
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
        self.assertEqual(
            sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "read_bounded_conversation_history"
                for node in ast.walk(handler)
            ),
            1,
        )
        self.assertIn("operation_binding_context", ast.unparse(handler))
        self.assertIn("conversation_history_handles", ast.unparse(handler))
        self.assertFalse(
            any(isinstance(node, (ast.For, ast.While, ast.AsyncFor)) for node in ast.walk(handler))
        )
        self.assertFalse(
            any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(handler))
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
        self.assertEqual(len(requirement_calls), 4)
        self.assertEqual(
            {ast.unparse(_keyword(call, "execution_profile")) for call in requirement_calls},
            {
                "AGENT_RUN_SINGLE_MOVE_MODEL_ONLY_EXECUTION_PROFILE",
                "AGENT_RUN_SINGLE_MOVE_CONTEXTUAL_EXECUTION_PROFILE",
                "AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE",
                "AGENT_RUN_SINGLE_MOVE_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE",
            },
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
                "agent.run.single_move.contextual.v1",
                "agent.run.single_move.conversation_history.model_only.v1",
                "agent.run.single_move.conversation_history.contextual.v1",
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
            any(name == "branespace" or name.startswith("branespace.") for name in imported_modules)
        )
        handler_names = {node.id for node in ast.walk(handler) if isinstance(node, ast.Name)} | {
            node.attr for node in ast.walk(handler) if isinstance(node, ast.Attribute)
        }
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
        } | {node.attr for node in ast.walk(memory_handler) if isinstance(node, ast.Attribute)}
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
            inspect.signature(DynamicAgentCallbackFixture).parameters["max_moves"].default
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
                    for target in (node.targets if isinstance(node, ast.Assign) else (node.target,))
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
