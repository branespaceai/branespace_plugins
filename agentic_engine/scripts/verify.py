#!/usr/bin/env python3
"""Verify one Agentic Engine candidate against source or installed Core."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

# Isolated Python omits the script directory. Admit only this fixed tooling path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_sources as sources  # noqa: E402

EXPECTED_INSTALLED_TEST_COUNT = 28
EXPECTED_SOURCE_TEST_COUNT = 251
PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_PHASE_TIMEOUT_SECONDS = 2_700
RUFF_PHASE_TIMEOUT_SECONDS = 120
PROCESS_TERMINATION_GRACE_SECONDS = 2
WRAPPER_PHASE_TIMEOUT_SECONDS = 3_300
CORE_CONTRACT_CATALOG_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_CONTRACT_CATALOG"
CORE_IMPORT_ROOT_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_IMPORT_ROOT"
CORE_MODE_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_MODE"
OPENAI_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OPENAI_PROVIDER_REPOSITORY"
OLLAMA_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OLLAMA_PROVIDER_REPOSITORY"
COMPACTION_REPOSITORY_ENV = "BRANESPACE_CONTEXT_COMPACTION_REPOSITORY"
TEST_TIMEOUT_MULTIPLIER_ENV = "BRANESPACE_AGENTIC_ENGINE_TEST_TIMEOUT_MULTIPLIER"
INSTALLED_CORE_ENV_FORBIDDEN = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    CORE_IMPORT_ROOT_ENV,
    "PYTHONHOME",
    "PYTHONPATH",
)
INSTALLED_TEST_SELECTORS = (
    "tests.test_runtime_provider",
    "tests.test_memory_aware_production_harness",
    "tests.test_production_provider_composition."
    "ProductionProviderCompositionAcceptanceTests."
    "test_real_agentic_openai_and_ollama_compose_without_fallback",
)
RUNTIME_ARTIFACTS = (
    "agentic_engine_runtime/__init__.py",
    "agentic_engine_runtime/runtime.py",
    "agentic_engine_runtime/sequential.py",
    "agentic_engine_runtime/model_context.py",
    "agentic_engine_runtime/function_tools.py",
    "agentic_engine_runtime/skills.py",
    "agentic_engine_runtime/unified_tools.py",
)
CORE_CONTRACT_FILES = (
    ("core.models/plugin.json", "ai.branespace.core.models"),
    ("core.agent_runtime/plugin.json", "ai.branespace.core.agent_runtime"),
    ("core.tools/plugin.json", "ai.branespace.core.tools"),
    ("core.context_assembly/plugin.json", "ai.branespace.core.context_assembly"),
)


@dataclass(frozen=True)
class ContractCatalogState:
    root: Path
    digest: str


TEST_RUNNER = r"""
import hashlib
import json
import pathlib
import stat
import sys
import unittest

if sys.version_info[:2] != (3, 14):
    raise AssertionError(
        f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
    )

payload = json.loads(sys.argv[1])
project_root = pathlib.Path(payload["project_root"]).resolve(strict=True)
tests_root = project_root / "tests"
core_root = pathlib.Path(payload["core_import_root"]).resolve(strict=True)
if payload["core_mode"] == "source":
    sys.path.insert(0, str(core_root))
sys.path.insert(0, str(project_root))

import tests as candidate_tests

tests_origin = pathlib.Path(candidate_tests.__file__).resolve(strict=True)
expected_tests_origin = tests_root / "__init__.py"
if tests_origin != expected_tests_origin:
    raise AssertionError(f"Agentic Engine tests package origin drifted: {tests_origin}")


def require_under(path, root, label):
    resolved = pathlib.Path(path).resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssertionError(f"{label} resolved outside required root: {resolved}") from exc
    return resolved


def require_candidate_file(relative):
    path = project_root / relative
    status_result = path.lstat()
    if not stat.S_ISREG(status_result.st_mode) or status_result.st_nlink != 1:
        raise AssertionError(f"candidate file is not regular single-link data: {relative}")
    if path.resolve(strict=True) != path:
        raise AssertionError(f"candidate file is not canonical: {relative}")
    return path


import branespace
import agentic_engine_runtime.runtime as candidate_runtime

core_origin = require_under(branespace.__file__, core_root, "branespace")
runtime_origin = pathlib.Path(candidate_runtime.__file__).resolve(strict=True)
if runtime_origin != project_root / "agentic_engine_runtime/runtime.py":
    raise AssertionError(f"Agentic Engine runtime import origin drifted: {runtime_origin}")
if "agentic_engine_runtime.sequential" in sys.modules:
    raise AssertionError("parent verifier imported the worker-only sequential module")

identity = payload["candidate_identity"]
manifest_path = require_candidate_file("plugin.json")
manifest_bytes = manifest_path.read_bytes()
if hashlib.sha256(manifest_bytes).hexdigest() != identity["plugin.json"]:
    raise AssertionError("Agentic Engine manifest identity changed before tests")
manifest = json.loads(manifest_bytes)
if manifest.get("id") != "ai.branespace.core.agentic_engine":
    raise AssertionError("Agentic Engine manifest plugin identity drifted")
if manifest.get("entrypoints") != {"python": "agentic_engine_runtime.runtime:register"}:
    raise AssertionError("Agentic Engine runtime entrypoint drifted")
if tuple(manifest.get("runtime_artifacts", ())) != tuple(payload["runtime_artifacts"]):
    raise AssertionError("Agentic Engine runtime artifact inventory drifted")
for relative in payload["runtime_artifacts"]:
    artifact = require_candidate_file(relative)
    if hashlib.sha256(artifact.read_bytes()).hexdigest() != identity[relative]:
        raise AssertionError(f"Agentic Engine runtime artifact identity changed: {relative}")

loader = unittest.TestLoader()
if payload["core_mode"] == "installed":
    suite = loader.loadTestsFromNames(payload["test_selectors"])
else:
    suite = loader.discover(
        start_dir=str(tests_root),
        pattern="test_*.py",
        top_level_dir=str(project_root),
    )
result = unittest.TextTestRunner(verbosity=2).run(suite)

from tests.core_runtime_mode import _require_module_under

loaded_core_modules = 0
for module_name, module in tuple(sys.modules.items()):
    if module_name != "branespace" and not module_name.startswith("branespace."):
        continue
    _require_module_under(module, core_origin.parent, label=module_name)
    loaded_core_modules += 1
if loaded_core_modules == 0:
    raise AssertionError("no Core modules were loaded")
if pathlib.Path(candidate_runtime.__file__).resolve(strict=True) != runtime_origin:
    raise AssertionError("Agentic Engine runtime import origin changed during tests")

counts = {
    "core_modules": loaded_core_modules,
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "failures": len(result.failures),
    "skipped": len(result.skipped),
    "tests_run": result.testsRun,
    "unexpected_successes": len(result.unexpectedSuccesses),
}
print(
    "agentic-engine-unittest-summary="
    + json.dumps(
        {
            "core_origin": str(core_origin),
            "core_mode": payload["core_mode"],
            "runtime_origin": str(runtime_origin),
            **counts,
        },
        sort_keys=True,
    ),
    flush=True,
)
exceptional = {
    key: value for key, value in counts.items() if key not in ("core_modules", "tests_run")
}
if result.testsRun != payload["expected_test_count"] or any(exceptional.values()):
    raise SystemExit(1)
if not result.wasSuccessful():
    raise SystemExit(1)
"""


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the Agentic Engine candidate against either the exact pinned Core source "
            "or Core installed under this Python prefix."
        )
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--core-commit",
        help="the exact Core source revision supplied by the release lock",
    )
    mode.add_argument(
        "--installed-core",
        action="store_true",
        help="require every loaded branespace module under this Python's sys.prefix",
    )
    parser.add_argument(
        "--core-contract-catalog",
        type=Path,
        help=(
            "canonical closed catalog containing only core.models/plugin.json, "
            "core.agent_runtime/plugin.json, core.tools/plugin.json, and core.context_assembly/plugin.json"
        ),
    )
    parser.add_argument(
        "--openai-provider-repository",
        type=Path,
        help="canonical provider.openai project in a clean standalone or shared repository",
    )
    parser.add_argument(
        "--ollama-provider-repository",
        type=Path,
        help="canonical provider.ollama project in a clean standalone or shared repository",
    )
    parser.add_argument(
        "--compaction-provider-repository",
        type=Path,
        help="exact Context Compaction project for a standalone Engine checkout",
    )
    args = parser.parse_args(argv)
    if args.core_commit is not None and sources.COMMIT_PATTERN.fullmatch(args.core_commit) is None:
        parser.error("--core-commit requires a full lowercase Git commit ID")
    return args


def resolve_contract_catalog_root(value: Path) -> Path:
    if not value.is_absolute():
        raise sources.VerificationError("Core contract catalog must be an absolute path")
    try:
        status_result = value.lstat()
        root = value.resolve(strict=True)
    except OSError as exc:
        raise sources.VerificationError("Core contract catalog is unavailable") from exc
    if root != value or not stat.S_ISDIR(status_result.st_mode):
        raise sources.VerificationError(
            "Core contract catalog must be one canonical nonsymlink directory"
        )
    directories = {Path(relative).parent.as_posix() for relative, _ in CORE_CONTRACT_FILES}
    expected_inventory = directories | {relative for relative, _ in CORE_CONTRACT_FILES}
    inventory = {path.relative_to(root).as_posix() for path in root.rglob("*")}
    if inventory != expected_inventory:
        raise sources.VerificationError("Core contract catalog recursive inventory is not exact")
    for relative in sorted(directories):
        directory = root / relative
        if (
            not stat.S_ISDIR(directory.lstat().st_mode)
            or directory.resolve(strict=True) != directory
        ):
            raise sources.VerificationError(
                f"Core contract catalog directory is not canonical: {relative}"
            )
    return root


def installed_core_package_root() -> Path:
    prefix = Path(sys.prefix).resolve(strict=True)
    purelib_value = sysconfig.get_path("purelib")
    if type(purelib_value) is not str:
        raise sources.VerificationError("selected Python has no purelib path")
    purelib_path = Path(purelib_value)
    try:
        purelib_status = purelib_path.lstat()
        purelib = purelib_path.resolve(strict=True)
        purelib.relative_to(prefix)
    except (OSError, ValueError) as exc:
        raise sources.VerificationError("selected Python purelib is outside its prefix") from exc
    if purelib != purelib_path or not stat.S_ISDIR(purelib_status.st_mode):
        raise sources.VerificationError("selected Python purelib is not one canonical directory")
    package = purelib / "branespace"
    try:
        package_status = package.lstat()
    except OSError as exc:
        raise sources.VerificationError(
            "branespace is not installed in selected Python purelib"
        ) from exc
    if not stat.S_ISDIR(package_status.st_mode) or package.resolve(strict=True) != package:
        raise sources.VerificationError("installed branespace package root is not canonical")
    package_init = sources.require_regular_single_link(
        package,
        "__init__.py",
        label="installed branespace package",
    )
    spec = importlib.util.find_spec("branespace")
    if spec is None or spec.origin is None:
        raise sources.VerificationError("installed branespace package is not importable")
    if Path(spec.origin).resolve(strict=True) != package_init:
        raise sources.VerificationError(
            "branespace import does not resolve to selected Python purelib"
        )
    return package


def contract_catalog_state(root: Path, *, closed: bool = True) -> ContractCatalogState:
    if closed:
        root = resolve_contract_catalog_root(root)
    validate_core_contract_data(root)
    digest = hashlib.sha256()
    for relative, _plugin_id in CORE_CONTRACT_FILES:
        raw_relative = relative.encode("utf-8")
        content = (root / relative).read_bytes()
        digest.update(len(raw_relative).to_bytes(8, "big"))
        digest.update(raw_relative)
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return ContractCatalogState(root=root, digest=digest.hexdigest())


def required_repository_path(
    argument: Path | None,
    *,
    environment_name: str,
    label: str,
) -> Path:
    if argument is not None:
        value = argument
    else:
        configured = os.environ.get(environment_name)
        if configured is None or not configured or configured != configured.strip():
            raise sources.VerificationError(
                f"{label} must be supplied by argument or {environment_name}"
            )
        value = Path(configured)
    return value


def required_contract_catalog_path(argument: Path | None) -> Path:
    if argument is not None:
        value = argument
    else:
        configured = os.environ.get(CORE_CONTRACT_CATALOG_ENV)
        if configured is None or not configured or configured != configured.strip():
            raise sources.VerificationError(
                "Core contract catalog must be supplied by --core-contract-catalog or "
                f"{CORE_CONTRACT_CATALOG_ENV}"
            )
        value = Path(configured)
    return resolve_contract_catalog_root(value)


def paths_overlap(left: Path, right: Path) -> bool:
    try:
        left.relative_to(right)
    except ValueError:
        try:
            right.relative_to(left)
        except ValueError:
            return False
    return True


def validate_core_contract_data(repository: Path) -> None:
    for relative, plugin_id in CORE_CONTRACT_FILES:
        path = sources.require_regular_single_link(
            repository,
            relative,
            label="Core contract-steward data",
        )
        sources.validate_manifest_identity(
            path,
            expected_plugin_id=plugin_id,
            label=f"Core contract-steward data {relative}",
        )


def candidate_identity(project_root: Path) -> dict[str, str]:
    manifest = sources.require_regular_single_link(
        project_root, "plugin.json", label="candidate manifest"
    )
    sources.validate_manifest_identity(
        manifest,
        expected_plugin_id="ai.branespace.core.agentic_engine",
        label="candidate manifest",
    )
    try:
        manifest_value = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise sources.VerificationError("candidate manifest is not readable JSON") from exc
    if tuple(manifest_value.get("runtime_artifacts", ())) != RUNTIME_ARTIFACTS:
        raise sources.VerificationError("candidate runtime artifact inventory drifted")
    paths = ("plugin.json", *RUNTIME_ARTIFACTS)
    return {
        relative: hashlib.sha256(
            sources.require_regular_single_link(
                project_root,
                relative,
                label="candidate runtime identity",
            ).read_bytes()
        ).hexdigest()
        for relative in paths
    }


def controlled_environment(
    *,
    core_mode: str,
    core_import_root: Path,
    core_contract_catalog: Path,
    openai_provider_repository: Path,
    ollama_provider_repository: Path,
    compaction_provider_repository: Path,
    temporary_directory: Path,
) -> dict[str, str]:
    temporary_directory = require_private_temp_directory(temporary_directory)
    environment: dict[str, str] = {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": sources.TRUSTED_SYSTEM_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(temporary_directory),
        CORE_MODE_ENV: core_mode,
        CORE_IMPORT_ROOT_ENV: str(core_import_root),
        CORE_CONTRACT_CATALOG_ENV: str(core_contract_catalog),
        OPENAI_PROVIDER_REPOSITORY_ENV: str(openai_provider_repository),
        OLLAMA_PROVIDER_REPOSITORY_ENV: str(ollama_provider_repository),
        COMPACTION_REPOSITORY_ENV: str(compaction_provider_repository),
    }
    multiplier = os.environ.get(TEST_TIMEOUT_MULTIPLIER_ENV)
    if multiplier is not None:
        if multiplier not in ("1", "5"):
            raise sources.VerificationError(f"{TEST_TIMEOUT_MULTIPLIER_ENV} must be exactly 1 or 5")
        environment[TEST_TIMEOUT_MULTIPLIER_ENV] = multiplier
    if core_mode == "source":
        environment["BRANESPACE_REPO"] = str(core_import_root)
    return environment


def require_private_temp_directory(value: Path) -> Path:
    try:
        status_result = value.lstat()
        resolved = value.resolve(strict=True)
    except OSError as exc:
        raise sources.VerificationError(
            "private verification temp directory is unavailable"
        ) from exc
    if (
        resolved != value
        or not stat.S_ISDIR(status_result.st_mode)
        or status_result.st_uid != os.geteuid()
        or stat.S_IMODE(status_result.st_mode) != 0o700
    ):
        raise sources.VerificationError("private verification temp directory is unsafe")
    return resolved


def terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    try:
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise sources.VerificationError("verification process group could not be reaped") from exc
    deadline = time.monotonic() + PROCESS_TERMINATION_GRACE_SECONDS
    while process_group_exists(process.pid) and time.monotonic() < deadline:
        time.sleep(0.01)
    if process_group_exists(process.pid):
        raise sources.VerificationError("verification descendant process group survived cleanup")


def process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError as exc:
        raise sources.VerificationError(
            "verification process group custody is unavailable"
        ) from exc
    return True


def run_checked(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    timeout_seconds: float,
    label: str,
) -> None:
    try:
        process = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise sources.VerificationError(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        terminate_process_group(process)
        raise sources.VerificationError(f"{label} timed out") from exc
    except BaseException as original:
        try:
            terminate_process_group(process)
        except BaseException as cleanup_error:
            raise original from cleanup_error
        raise
    if returncode != 0:
        terminate_process_group(process)
        raise sources.VerificationError(f"{label} exited {returncode}")
    if process_group_exists(process.pid):
        terminate_process_group(process)
        raise sources.VerificationError(f"{label} left descendant processes")


def ruff_executable() -> Path:
    candidate = (Path(sys.executable).parent / "ruff").absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise sources.VerificationError(
            f"Ruff is unavailable beside the selected Python: {candidate}"
        )
    try:
        candidate.relative_to(Path(sys.prefix).absolute())
    except ValueError as exc:
        raise sources.VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def verify(args: argparse.Namespace) -> dict[str, object]:
    if sys.version_info[:2] != (3, 14):
        raise sources.VerificationError(
            f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
        )
    if TEST_PHASE_TIMEOUT_SECONDS + 2 * RUFF_PHASE_TIMEOUT_SECONDS >= WRAPPER_PHASE_TIMEOUT_SECONDS:
        raise sources.VerificationError("verification phase timeouts exceed the wrapper allocation")
    engine = sources.project_source(
        PROJECT_ROOT, project_name="agentic_engine", label="Agentic Engine"
    )
    project_root = engine.project_root
    identity = candidate_identity(project_root)

    openai = sources.project_source(
        required_repository_path(
            args.openai_provider_repository,
            environment_name=OPENAI_PROVIDER_REPOSITORY_ENV,
            label="OpenAI provider",
        ),
        project_name="provider.openai",
        label="OpenAI provider",
    )
    ollama = sources.project_source(
        required_repository_path(
            args.ollama_provider_repository,
            environment_name=OLLAMA_PROVIDER_REPOSITORY_ENV,
            label="Ollama provider",
        ),
        project_name="provider.ollama",
        label="Ollama provider",
    )
    compaction_path = args.compaction_provider_repository
    if engine.repository_root != engine.project_root:
        sibling = engine.repository_root / "context.compaction"
        if compaction_path is not None and compaction_path != sibling:
            raise sources.VerificationError(
                "Context Compaction must come from the Engine's shared checkout"
            )
        compaction_path = sibling
    compaction = sources.project_source(
        required_repository_path(
            compaction_path, environment_name=COMPACTION_REPOSITORY_ENV, label="Context Compaction"
        ),
        project_name="context.compaction",
        label="Context Compaction",
    )
    projects = (engine, openai, ollama, compaction)
    for index, project in enumerate(projects):
        if any(
            paths_overlap(project.project_root, other.project_root)
            for other in projects[index + 1 :]
        ):
            raise sources.VerificationError("candidate and provider projects must not overlap")
    repositories = {project.repository_root for project in projects}
    before = {root: sources.repository_state(root) for root in repositories}
    sources.provider_runtime_files(
        compaction.project_root, plugin_id="ai.branespace.context.compaction"
    )
    sources.provider_runtime_files(openai.project_root, plugin_id="ai.branespace.provider.openai")
    sources.provider_runtime_files(ollama.project_root, plugin_id="ai.branespace.provider.ollama")

    if args.installed_core:
        configured = tuple(name for name in INSTALLED_CORE_ENV_FORBIDDEN if name in os.environ)
        if configured:
            raise sources.VerificationError(
                "installed Core mode forbids source-path environment: " + ", ".join(configured)
            )
        contract_catalog = required_contract_catalog_path(args.core_contract_catalog)
        core_import_root = installed_core_package_root()
        core_mode = "installed"
        expected_test_count = EXPECTED_INSTALLED_TEST_COUNT
        core_commit = "installed"
        core_repository = None
        core_before = None
    else:
        if args.core_contract_catalog is not None:
            raise sources.VerificationError(
                "--core-contract-catalog is valid only with --installed-core"
            )
        configured_core = os.environ.get("BRANESPACE_REPO")
        if (
            configured_core is None
            or not configured_core
            or configured_core != configured_core.strip()
        ):
            raise sources.VerificationError("source mode requires an explicit BRANESPACE_REPO")
        core_repository = sources.resolve_repository_root(
            Path(configured_core),
            label="Core source repository",
        )
        if any(paths_overlap(core_repository, root) for root in repositories):
            raise sources.VerificationError("Core source must be outside plugin repositories")
        core_import_root = core_repository
        baseline_path = project_root / "acceptance" / "adr123-core-baseline.json"
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            baseline_commit = args.core_commit or baseline["core_commit"]
        except (OSError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
            raise sources.VerificationError("Core acceptance baseline is invalid") from exc
        if (
            type(baseline_commit) is not str
            or sources.COMMIT_PATTERN.fullmatch(baseline_commit) is None
        ):
            raise sources.VerificationError("Core acceptance baseline commit is invalid")
        core_before = sources.repository_state(core_repository, expected_commit=baseline_commit)
        contract_catalog = core_repository / "plugins"
        core_mode = "source"
        expected_test_count = EXPECTED_SOURCE_TEST_COUNT
        core_commit = baseline_commit

    catalog_before = contract_catalog_state(
        contract_catalog,
        closed=core_repository is None,
    )
    if core_repository is None and any(
        paths_overlap(contract_catalog, repository) for repository in repositories
    ):
        raise sources.VerificationError(
            "Core contract catalog must be outside candidate repositories"
        )

    payload = json.dumps(
        {
            "candidate_identity": identity,
            "compaction_provider_commit": before[compaction.repository_root].commit,
            "compaction_provider_subdirectory": compaction.project_root.relative_to(
                compaction.repository_root
            ).as_posix(),
            "core_import_root": str(core_import_root),
            "core_mode": core_mode,
            "expected_test_count": expected_test_count,
            "project_root": str(project_root),
            "runtime_artifacts": RUNTIME_ARTIFACTS,
            "test_selectors": INSTALLED_TEST_SELECTORS,
        },
        sort_keys=True,
    )
    try:
        with tempfile.TemporaryDirectory(
            prefix="branespace-agentic-verifier-",
            dir="/tmp",
        ) as tempdir:
            private_temp = require_private_temp_directory(Path(tempdir).resolve(strict=True))
            environment = controlled_environment(
                core_mode=core_mode,
                core_import_root=core_import_root,
                core_contract_catalog=contract_catalog,
                openai_provider_repository=openai.project_root,
                ollama_provider_repository=ollama.project_root,
                compaction_provider_repository=compaction.project_root,
                temporary_directory=private_temp,
            )
            if core_mode == "source":
                environment["BRANESPACE_CORE_COMMIT"] = core_commit
            run_checked(
                (sys.executable, "-I", "-B", "-c", TEST_RUNNER, payload),
                environment=environment,
                timeout_seconds=TEST_PHASE_TIMEOUT_SECONDS,
                label="Agentic Engine test phase",
            )
            ruff = str(ruff_executable())
            run_checked(
                (ruff, "check", "--no-cache", "."),
                environment=environment,
                timeout_seconds=RUFF_PHASE_TIMEOUT_SECONDS,
                label="Ruff check phase",
            )
            run_checked(
                (ruff, "format", "--check", "--no-cache", "."),
                environment=environment,
                timeout_seconds=RUFF_PHASE_TIMEOUT_SECONDS,
                label="Ruff format phase",
            )
    except OSError as exc:
        raise sources.VerificationError("private verification temp lifecycle failed") from exc

    for root, state in before.items():
        if sources.repository_state(root, expected_commit=state.commit) != state:
            raise sources.VerificationError("plugin repository changed during verification")
    catalog_after = contract_catalog_state(
        contract_catalog,
        closed=core_repository is None,
    )
    core_after = (
        None
        if core_before is None or core_repository is None
        else sources.repository_state(core_repository, expected_commit=core_before.commit)
    )
    if catalog_after != catalog_before:
        raise sources.VerificationError("Core contract catalog changed during verification")
    if core_after != core_before:
        raise sources.VerificationError("Core source repository changed during verification")

    return {
        "agentic_engine_commit": before[engine.repository_root].commit,
        "agentic_engine_tracked_digest": before[engine.repository_root].tracked_digest,
        "agentic_engine_subdirectory": project_root.relative_to(engine.repository_root).as_posix(),
        "candidate_identity": identity,
        "core_commit": core_commit,
        "core_contract_catalog_digest": catalog_before.digest,
        "core_source_commit": None if core_before is None else core_before.commit,
        "core_mode": core_mode,
        "expected_test_count": expected_test_count,
        "compaction_provider_commit": before[compaction.repository_root].commit,
        "compaction_provider_subdirectory": compaction.project_root.relative_to(
            compaction.repository_root
        ).as_posix(),
        "ollama_provider_commit": before[ollama.repository_root].commit,
        "ollama_provider_subdirectory": ollama.project_root.relative_to(
            ollama.repository_root
        ).as_posix(),
        "openai_provider_commit": before[openai.repository_root].commit,
        "openai_provider_subdirectory": openai.project_root.relative_to(
            openai.repository_root
        ).as_posix(),
        "result": "passed",
    }


def main(argv: list[str] | None = None) -> int:
    try:
        summary = verify(parse_args(sys.argv[1:] if argv is None else argv))
    except sources.VerificationError as exc:
        print(f"verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
