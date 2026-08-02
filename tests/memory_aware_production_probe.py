from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

PLUGIN_ID = "ai.branespace.core.agentic_engine"
MEMORY_AWARE_PROVIDER_ID = f"{PLUGIN_ID}.agent_run.memory_aware"
MEMORY_AWARE_PROFILE = "agent.run.single_move.memory_aware.v1"
PROMPT = "fixture input"
MODEL_OUTPUT = "production Memory-aware model output 4d2ab"
SHARED_MEMORY = "memory-0-shared-4d2ab"
PROVIDER_ONE_MEMORY = "memory-1-provider-one-4d2ab"
PROVIDER_TWO_MEMORY = "memory-2-provider-two-4d2ab"
_CASE_ENV = "BRANESPACE_MEMORY_AWARE_PROBE_CASE"


def main() -> int:
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: memory_aware_production_probe.py "
            "CORE_REPO PLUGIN_REPO RESTART_PROBE EXPECTED_CORE_COMMIT"
        )

    core_repo = Path(sys.argv[1]).resolve()
    plugin_repo = Path(sys.argv[2]).resolve()
    restart_probe = Path(sys.argv[3]).resolve()
    expected_core_commit = sys.argv[4]
    _assert_exact_clean_core(
        core_repo=core_repo,
        expected_commit=expected_core_commit,
    )
    sys.path.insert(0, str(core_repo))
    common = {
        "core_repo": core_repo,
        "plugin_repo": plugin_repo,
        "restart_probe": restart_probe,
    }
    case_arguments = {
        "zero_participants": {
            **common,
            "name": "zero_participants",
            "recall_count": 0,
            "observe_count": 0,
            "seeds": (),
            "expected_layout": (PROMPT,),
            "expected_slot_states": (),
            "expected_recalled_counts": (),
            "expected_selected_counts": (),
        },
        "valid_empty": {
            **common,
            "name": "valid_empty",
            "recall_count": 1,
            "observe_count": 1,
            "seeds": (),
            "expected_layout": (PROMPT,),
            "expected_slot_states": ("valid_empty",),
            "expected_recalled_counts": (0,),
            "expected_selected_counts": (0,),
        },
        "one_contributor": {
            **common,
            "name": "one_contributor",
            "recall_count": 1,
            "observe_count": 1,
            "seeds": ((1, PROVIDER_ONE_MEMORY),),
            "expected_layout": (PROVIDER_ONE_MEMORY, PROMPT),
            "expected_slot_states": ("contributed",),
            "expected_recalled_counts": (1,),
            "expected_selected_counts": (1,),
        },
        "two_contributors_deduplicated": {
            **common,
            "name": "two_contributors_deduplicated",
            "recall_count": 2,
            "observe_count": 2,
            "seeds": (
                (1, SHARED_MEMORY),
                (1, PROVIDER_ONE_MEMORY),
                (2, SHARED_MEMORY),
                (2, PROVIDER_TWO_MEMORY),
            ),
            "expected_layout": (
                SHARED_MEMORY,
                PROVIDER_ONE_MEMORY,
                PROVIDER_TWO_MEMORY,
                PROMPT,
            ),
            "expected_slot_states": ("contributed", "contributed"),
            "expected_recalled_counts": (2, 2),
            "expected_selected_counts": (2, 1),
            "capture_retained_context": True,
            "run_restart": True,
        },
        "optional_failure": {
            **common,
            "name": "optional_failure",
            "recall_count": 2,
            "observe_count": 2,
            "seeds": ((1, PROVIDER_ONE_MEMORY),),
            "recall_behaviors": {2: "raise"},
            "expected_layout": (PROVIDER_ONE_MEMORY, PROMPT),
            "expected_slot_states": ("contributed", "optional_failed"),
            "expected_recalled_counts": (1, 0),
            "expected_selected_counts": (1, 0),
        },
    }
    worker_case = os.environ.get(_CASE_ENV)
    if worker_case:
        _import_core_fixtures()
        if worker_case == "reentrant":
            result = _run_reentrant_case(
                core_repo=core_repo,
                plugin_repo=plugin_repo,
            )
        else:
            arguments = case_arguments.get(worker_case)
            if arguments is None:
                raise AssertionError("production Memory-aware worker case is unknown")
            result = _run_case(**arguments)
        print(json.dumps(result, sort_keys=True))
        return 0

    processes: dict[str, subprocess.Popen[str]] = {}
    for case_name in (*case_arguments, "reentrant"):
        env = os.environ.copy()
        env[_CASE_ENV] = case_name
        processes[case_name] = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                str(core_repo),
                str(plugin_repo),
                str(restart_probe),
                expected_core_commit,
            ],
            cwd=core_repo,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    worker_results: dict[str, dict[str, Any]] = {}
    for case_name, process in processes.items():
        stdout, stderr = process.communicate(timeout=285)
        if process.returncode != 0:
            raise AssertionError(
                f"production Memory-aware {case_name} worker failed: {stderr!r}"
            )
        value = json.loads(stdout)
        if not isinstance(value, dict):
            raise AssertionError("production Memory-aware worker result is invalid")
        worker_results[case_name] = value
    cases = {name: worker_results[name] for name in case_arguments}
    reentrant = worker_results["reentrant"]

    registration = cases["two_contributors_deduplicated"]["registration"]
    print(
        json.dumps(
            {
                "registration": registration,
                "cases": cases,
                "reentrant": reentrant,
            },
            sort_keys=True,
        )
    )
    return 0


def _assert_exact_clean_core(*, core_repo: Path, expected_commit: str) -> None:
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=core_repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=core_repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if commit != expected_commit or status:
        raise AssertionError(
            "production Memory-aware probe requires the exact clean pinned Core checkout"
        )


def _import_core_fixtures() -> None:
    global agent_run_commands
    global database_path
    global memory_aware_bindings
    global AgentRunMemoryAwareContextUnavailable
    global coordinator_fixtures
    global execution_fixtures
    global fanout_fixtures
    global plan_fixtures
    global profile_fixtures
    global _build_profile_fixture
    global _seed_private_item

    from branespace.app.services.agent_runs.core import commands as imported_commands
    from branespace.app.services.agent_runs.memory_aware import (
        bindings as imported_bindings,
    )
    from branespace.app.services.agent_runs.memory_aware.context import (
        AgentRunMemoryAwareContextUnavailable as ImportedContextUnavailable,
    )
    from branespace.data_layer.sqlite.database.manager import (
        database_path as imported_database_path,
    )
    from tests.integration.agents.memory_aware import (
        test_memory_aware_agent_coordinator as imported_coordinator,
    )
    from tests.integration.agents.memory_aware import (
        test_memory_aware_agent_execution_preparation as imported_execution,
    )
    from tests.integration.memory.operations import (
        test_memory_operation_plans as imported_plans,
    )
    from tests.support.memory import profile_fanout as imported_fanout
    from tests.support.memory import profile_scoped_callers as imported_profiles
    from tests.support.memory.profile_fanout import (
        _build_profile_fixture as imported_build_profile_fixture,
    )
    from tests.support.memory.profile_fanout import (
        _seed_private_item as imported_seed_private_item,
    )

    agent_run_commands = imported_commands
    database_path = imported_database_path
    memory_aware_bindings = imported_bindings
    AgentRunMemoryAwareContextUnavailable = ImportedContextUnavailable
    coordinator_fixtures = imported_coordinator
    execution_fixtures = imported_execution
    fanout_fixtures = imported_fanout
    plan_fixtures = imported_plans
    profile_fixtures = imported_profiles
    _build_profile_fixture = imported_build_profile_fixture
    _seed_private_item = imported_seed_private_item


@contextmanager
def _production_identity():
    with (
        patch.object(profile_fixtures, "_AGENT_PLUGIN_ID", PLUGIN_ID),
        patch.object(
            profile_fixtures,
            "_AGENT_PROVIDER_ID",
            MEMORY_AWARE_PROVIDER_ID,
        ),
    ):
        yield


def _run_case(
    *,
    core_repo: Path,
    plugin_repo: Path,
    restart_probe: Path,
    name: str,
    recall_count: int,
    observe_count: int,
    seeds: tuple[tuple[int, str], ...],
    expected_layout: tuple[str, ...],
    expected_slot_states: tuple[str, ...],
    expected_recalled_counts: tuple[int, ...],
    expected_selected_counts: tuple[int, ...],
    recall_behaviors: dict[int, str] | None = None,
    capture_retained_context: bool = False,
    run_restart: bool = False,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix=f"agentic-memory-{name}-") as tmpdir:
        root = Path(tmpdir)
        model_calls = root / "model-calls.log"
        with _production_identity():
            joined = _build_production_fixture(
                root=root,
                core_repo=core_repo,
                plugin_repo=plugin_repo,
                model_calls=model_calls,
                recall_count=recall_count,
                observe_count=observe_count,
                recall_behaviors=recall_behaviors,
            )
            registration = _registration_summary(joined)
            for provider_number, text in seeds:
                plugin_id = (
                    plan_fixtures.PROVIDER_ONE_PLUGIN_ID
                    if provider_number == 1
                    else plan_fixtures.PROVIDER_TWO_PLUGIN_ID
                )
                _seed_private_item(joined, plugin_id, text)

            invocation_id = str(uuid4())
            captured_contexts: list[Any] = []
            with coordinator_fixtures._prepared_execution(joined) as prepared:
                original_invoke = memory_aware_bindings._AgentRunMemoryAwareOuterPrebinding._invoke_agent_handler_for_outer_invocation_custody

                def capture_context(owner: Any, **kwargs: Any) -> Any:
                    captured_contexts.append(kwargs["context"])
                    return original_invoke(owner, **kwargs)

                with patch.object(
                    memory_aware_bindings._AgentRunMemoryAwareOuterPrebinding,
                    "_invoke_agent_handler_for_outer_invocation_custody",
                    new=capture_context,
                ):
                    result, observations = (
                        coordinator_fixtures._coordinate_with_observe_probe(
                            joined=joined,
                            prepared=prepared,
                            invocation_id=invocation_id,
                        )
                    )

            if result.invocation_state != "succeeded":
                raise AssertionError(
                    f"{name} did not succeed: "
                    f"{result.invocation_state} {result.invocation_reason}"
                )
            if result.response_envelope.text_outputs != (MODEL_OUTPUT,):
                raise AssertionError(f"{name} returned an unexpected model output")
            if observations != (("completed", (PROMPT,), invocation_id),):
                raise AssertionError(f"{name} did not Observe only the original prompt")
            if len(captured_contexts) != 1:
                raise AssertionError(
                    f"{name} did not invoke one production handler context"
                )

            layout = _read_model_layout(model_calls)
            if layout != expected_layout:
                raise AssertionError(
                    f"{name} model layout mismatch: {layout!r} != {expected_layout!r}"
                )
            facts = agent_run_commands.read_agent_run_facts(
                app_home=joined.fixture.memory.app_home,
                job_id=result.job_id,
            )
            if facts.validation_state != "completed" or facts.errors:
                raise AssertionError(f"{name} durable facts are invalid: {facts}")
            if facts.memory_selection_event is None:
                raise AssertionError(f"{name} omitted Memory selection facts")
            slots = facts.memory_selection_event.payload["memory_recall_slots"]
            slot_states = tuple(slot["slot_state"] for slot in slots)
            recalled_counts = tuple(slot["recalled_item_count"] for slot in slots)
            selected_counts = tuple(slot["selected_item_count"] for slot in slots)
            if slot_states != expected_slot_states:
                raise AssertionError(f"{name} slot states mismatch: {slot_states!r}")
            if recalled_counts != expected_recalled_counts:
                raise AssertionError(
                    f"{name} recalled counts mismatch: {recalled_counts!r}"
                )
            if selected_counts != expected_selected_counts:
                raise AssertionError(
                    f"{name} selected counts mismatch: {selected_counts!r}"
                )
            if (
                facts.intent_event is None
                or facts.relation is None
                or facts.outer_trace_event is None
                or facts.failure_closure_event is not None
            ):
                raise AssertionError(f"{name} omitted canonical terminal provenance")

            retained_denied = False
            if capture_retained_context:
                retained_denied = _assert_retained_context_denied(captured_contexts[0])

            semantic_values = {PROMPT, MODEL_OUTPUT, *(text for _, text in seeds)}
            durable = database_path(joined.fixture.memory.app_home).read_bytes()
            if any(value.encode() in durable for value in semantic_values):
                raise AssertionError(
                    f"{name} persisted semantic content in the Core database"
                )

            restart = None
            if run_restart:
                restart = _run_restart_probe(
                    core_repo=core_repo,
                    restart_probe=restart_probe,
                    app_home=joined.fixture.memory.app_home,
                    job_id=result.job_id,
                )
                _assert_restart_matches(
                    restart,
                    result=result,
                    expected_slot_states=expected_slot_states,
                    expected_recalled_counts=expected_recalled_counts,
                    expected_selected_counts=expected_selected_counts,
                )

            return {
                "state": result.invocation_state,
                "reason": result.invocation_reason,
                "layout": layout,
                "slot_states": slot_states,
                "recalled_counts": recalled_counts,
                "selected_counts": selected_counts,
                "observe_state": observations[0][0],
                "observe_inputs": observations[0][1],
                "content_non_persistent": True,
                "retained_context_denied": retained_denied,
                "registration": registration,
                "restart": restart,
            }


def _run_reentrant_case(*, core_repo: Path, plugin_repo: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="agentic-memory-reentrant-") as tmpdir:
        root = Path(tmpdir)
        model_calls = root / "model-calls.log"
        with _production_identity():
            joined = _build_production_fixture(
                root=root,
                core_repo=core_repo,
                plugin_repo=plugin_repo,
                model_calls=model_calls,
                recall_count=1,
                observe_count=1,
                recall_behaviors=None,
            )
            _seed_private_item(
                joined,
                plan_fixtures.PROVIDER_ONE_PLUGIN_ID,
                PROVIDER_ONE_MEMORY,
            )
            invocation_id = str(uuid4())
            reentrant_denials = 0
            with coordinator_fixtures._prepared_execution(joined) as prepared:
                original_invoke = memory_aware_bindings._AgentRunMemoryAwareOuterPrebinding._invoke_agent_handler_for_outer_invocation_custody

                def install_reentrant_callback(owner: Any, **kwargs: Any) -> Any:
                    nonlocal reentrant_denials
                    context = kwargs["context"]
                    controller = object.__getattribute__(context, "_controller")
                    host_recall = object.__getattribute__(
                        controller,
                        "_host_recall_callback",
                    )

                    def reentrant_host_recall() -> Any:
                        nonlocal reentrant_denials
                        try:
                            context.recall_bound_memory()
                        except AgentRunMemoryAwareContextUnavailable:
                            reentrant_denials += 1
                        else:
                            raise AssertionError("reentrant Recall was not denied")
                        return host_recall()

                    object.__setattr__(
                        controller,
                        "_host_recall_callback",
                        reentrant_host_recall,
                    )
                    return original_invoke(owner, **kwargs)

                with patch.object(
                    memory_aware_bindings._AgentRunMemoryAwareOuterPrebinding,
                    "_invoke_agent_handler_for_outer_invocation_custody",
                    new=install_reentrant_callback,
                ):
                    result, observations = (
                        coordinator_fixtures._coordinate_with_observe_probe(
                            joined=joined,
                            prepared=prepared,
                            invocation_id=invocation_id,
                        )
                    )

            if result.invocation_state != "failed":
                raise AssertionError(
                    "reentrant production invocation did not fail closed"
                )
            if result.invocation_reason != "memory_aware_context_invalid":
                raise AssertionError(
                    f"unexpected reentrant failure reason: {result.invocation_reason}"
                )
            if reentrant_denials != 1:
                raise AssertionError("reentrant Recall was not denied exactly once")
            if model_calls.exists():
                raise AssertionError("reentrant Recall reached the model provider")
            if observations != (("failed", (PROMPT,), invocation_id),):
                raise AssertionError(
                    "reentrant failure did not Observe the original prompt"
                )
            facts = agent_run_commands.read_agent_run_facts(
                app_home=joined.fixture.memory.app_home,
                job_id=result.job_id,
            )
            if (
                facts.validation_state != "failed"
                or facts.reason_code != "memory_aware_context_invalid"
                or facts.failure_closure_event is None
                or facts.intent_event is not None
            ):
                raise AssertionError(f"reentrant durable facts are invalid: {facts}")
            durable = database_path(joined.fixture.memory.app_home).read_bytes()
            for semantic in (PROMPT, PROVIDER_ONE_MEMORY, MODEL_OUTPUT):
                if semantic.encode() in durable:
                    raise AssertionError(
                        "reentrant invocation persisted semantic content in Core"
                    )
            return {
                "state": result.invocation_state,
                "reason": result.invocation_reason,
                "reentrant_denials": reentrant_denials,
                "model_called": model_calls.exists(),
                "observe_state": observations[0][0],
                "observe_inputs": observations[0][1],
                "content_non_persistent": True,
            }


def _build_production_fixture(
    *,
    root: Path,
    core_repo: Path,
    plugin_repo: Path,
    model_calls: Path,
    recall_count: int,
    observe_count: int,
    recall_behaviors: dict[int, str] | None,
) -> Any:
    original_writer = fanout_fixtures._ORIGINAL_OUTER_PLUGIN_WRITER

    def write_production_outer_plugins(source_root: Path) -> None:
        original_writer(source_root)
        fixture_agent = source_root / "memory_profile_agent"
        if fixture_agent.is_dir():
            shutil.rmtree(fixture_agent)
        production_agent = source_root / "agentic_engine"
        production_agent.mkdir(parents=True)
        shutil.copy2(plugin_repo / "plugin.json", production_agent / "plugin.json")
        shutil.copytree(
            plugin_repo / "agentic_engine_runtime",
            production_agent / "agentic_engine_runtime",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        shutil.copytree(
            core_repo / "plugins" / "core.agent_runtime",
            source_root / "core.agent_runtime",
        )
        _install_strict_model_handler(
            source_root / "memory_profile_model" / "runtime.py",
            model_calls=model_calls,
        )

    with patch.object(
        fanout_fixtures,
        "_ORIGINAL_OUTER_PLUGIN_WRITER",
        new=write_production_outer_plugins,
    ):
        return _build_profile_fixture(
            root,
            recall_count=recall_count,
            observe_count=observe_count,
            recall_behaviors=recall_behaviors,
        )


def _install_strict_model_handler(runtime_path: Path, *, model_calls: Path) -> None:
    source = runtime_path.read_text(encoding="utf-8")
    original = """async def handle(request, context):
    raise AssertionError("model handler must not be called")"""
    replacement = f"""def handle(request, context):
    if (
        set(request.payload) != {{"schema_version", "input", "generation", "metadata", "model"}}
        or request.payload["schema_version"] != 1
        or request.payload["generation"] != {{}}
        or request.payload["metadata"] != {{}}
        or set(request.payload["model"]) != {{"requested_model_id"}}
        or any(
            set(block) != {{"type", "text"}} or block["type"] != "text"
            for block in request.payload["input"]
        )
    ):
        raise AssertionError("model provider received attributed or non-ordinary input")
    with open({str(model_calls)!r}, "a", encoding="utf-8") as stream:
        stream.write(repr(tuple(block["text"] for block in request.payload["input"])) + "\\n")
    return {{
        "schema_version": 1,
        "output": [{{"type": "text", "text": {MODEL_OUTPUT!r}}}],
    }}"""
    if source.count(original) != 1:
        raise AssertionError("Core strict model fixture source changed")
    runtime_path.write_text(source.replace(original, replacement, 1), encoding="utf-8")


def _registration_summary(joined: Any) -> dict[str, Any]:
    runtime = joined.fixture.runtime
    handlers = tuple(
        handler
        for handler in runtime.provider_handlers
        if handler.provider_id == MEMORY_AWARE_PROVIDER_ID
    )
    requirements = tuple(
        requirement
        for requirement in runtime.agent_run_memory_aware_requirements
        if requirement.provider_id == MEMORY_AWARE_PROVIDER_ID
    )
    if len(handlers) != 1 or len(requirements) != 1:
        raise AssertionError("production Memory-aware registration is not exact")
    handler = handlers[0]
    requirement = requirements[0]
    if (
        handler.provider_plugin_id != PLUGIN_ID
        or handler.capability_name != "agent.run"
        or not handler.accepts_context
        or getattr(handler.handler, "__name__", None) != "handle_memory_aware_agent_run"
        or requirement.execution_profile != MEMORY_AWARE_PROFILE
        or requirement.accepted_base_block_registration_attempts != 1
        or requirement.accepted_bound_recall_callback_attempts != 1
        or requirement.accepted_bound_model_callback_attempts != 1
    ):
        raise AssertionError("production Memory-aware registration is malformed")
    return {
        "provider_id": requirement.provider_id,
        "provider_plugin_id": requirement.provider_plugin_id,
        "execution_profile": requirement.execution_profile,
        "base_attempts": requirement.accepted_base_block_registration_attempts,
        "recall_attempts": requirement.accepted_bound_recall_callback_attempts,
        "model_attempts": requirement.accepted_bound_model_callback_attempts,
        "handler_name": handler.handler.__name__,
        "handler_accepts_context": handler.accepts_context,
    }


def _read_model_layout(model_calls: Path) -> tuple[str, ...]:
    if not model_calls.is_file():
        raise AssertionError("production agent did not invoke the model provider")
    lines = model_calls.read_text(encoding="utf-8").splitlines()
    if len(lines) != 1:
        raise AssertionError(f"expected one model call, got {len(lines)}")
    layout = ast.literal_eval(lines[0])
    if type(layout) is not tuple or any(type(item) is not str for item in layout):
        raise AssertionError("model call log is malformed")
    return layout


def _assert_retained_context_denied(context: Any) -> bool:
    denied = 0
    for operation in (
        context.recall_bound_memory,
        lambda: context.seal_base_blocks(
            tuple(execution_fixtures._request().payload["goal"])
        ),
    ):
        try:
            operation()
        except AgentRunMemoryAwareContextUnavailable:
            denied += 1
        else:
            raise AssertionError("retained Memory-aware context remained usable")
    if denied != 2:
        raise AssertionError("retained Memory-aware context denial was incomplete")
    return True


def _run_restart_probe(
    *,
    core_repo: Path,
    restart_probe: Path,
    app_home: Path,
    job_id: str,
) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [
            sys.executable,
            str(restart_probe),
            str(core_repo),
            str(app_home),
            job_id,
        ],
        cwd=core_repo,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(
            "Memory-aware restart probe failed: "
            f"code={completed.returncode}; stderr={completed.stderr!r}; "
            f"stdout={completed.stdout!r}"
        )
    return json.loads(completed.stdout)


def _assert_restart_matches(
    restart: dict[str, Any],
    *,
    result: Any,
    expected_slot_states: tuple[str, ...],
    expected_recalled_counts: tuple[int, ...],
    expected_selected_counts: tuple[int, ...],
) -> None:
    expected = {
        "provider_id": MEMORY_AWARE_PROVIDER_ID,
        "provider_plugin_id": PLUGIN_ID,
        "execution_profile": MEMORY_AWARE_PROFILE,
        "process_state": "fresh_read_only",
        "content_non_persistent": True,
        "inspection_state": "completed",
        "facts_state": "completed",
        "job_state": "completed",
        "run_state": "completed",
        "move_state": "completed",
        "selection_present": True,
        "intent_present": True,
        "relation_present": True,
        "outer_trace_present": True,
        "failure_closure_present": False,
    }
    for key, value in expected.items():
        if restart.get(key) != value:
            raise AssertionError(f"fresh-process {key} mismatch: {restart.get(key)!r}")
    identities = {
        "agent_run_invocation_id": result.agent_run_invocation_id,
        "job_id": result.job_id,
        "run_id": result.run_id,
        "move_id": result.move_id,
        "child_model_invocation_id": result.child_model_invocation_id,
    }
    for key, value in identities.items():
        if restart.get(key) != value:
            raise AssertionError(f"fresh-process {key} mismatch")
    if tuple(restart["selection_slot_states"]) != expected_slot_states:
        raise AssertionError("fresh-process slot states mismatch")
    if tuple(restart["selection_recalled_counts"]) != expected_recalled_counts:
        raise AssertionError("fresh-process recalled counts mismatch")
    if tuple(restart["selection_selected_counts"]) != expected_selected_counts:
        raise AssertionError("fresh-process selected counts mismatch")
    if restart["inspection_errors"] or restart["facts_errors"]:
        raise AssertionError("fresh-process inspection reported errors")
    if restart["recall_event_count"] < 2:
        raise AssertionError("fresh-process facts omitted Recall provenance")


if __name__ == "__main__":
    raise SystemExit(main())
