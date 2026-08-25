#!/usr/bin/env python3
"""Verify one Agentic Engine candidate against source or installed Core."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
EXPECTED_INSTALLED_TEST_COUNT = 27
EXPECTED_SOURCE_TEST_COUNT = 133
PROJECT_ROOT = Path(__file__).resolve().parents[1]
TRUSTED_GIT = Path("/usr/bin/git")
TRUSTED_SYSTEM_PATH = "/usr/bin:/bin"
TRUSTED_GIT_CONFIG = (
    ("core.attributesFile", os.devnull),
    ("core.autocrlf", "false"),
    ("core.excludesFile", os.devnull),
    ("core.filemode", "true"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", "/dev/null"),
    ("core.untrackedCache", "false"),
    ("core.useReplaceRefs", "false"),
)
GIT_TIMEOUT_SECONDS = 5
MAX_PACKED_REFS_BYTES = 1_048_576
TEST_PHASE_TIMEOUT_SECONDS = 2_700
RUFF_PHASE_TIMEOUT_SECONDS = 120
PROCESS_TERMINATION_GRACE_SECONDS = 2
WRAPPER_PHASE_TIMEOUT_SECONDS = 3_300
CORE_CONTRACT_CATALOG_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_CONTRACT_CATALOG"
CORE_IMPORT_ROOT_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_IMPORT_ROOT"
CORE_MODE_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_MODE"
OPENAI_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OPENAI_PROVIDER_REPOSITORY"
OLLAMA_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OLLAMA_PROVIDER_REPOSITORY"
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
)
CORE_CONTRACT_FILES = (
    ("core.models/plugin.json", "ai.branespace.core.models"),
    ("core.agent_runtime/plugin.json", "ai.branespace.core.agent_runtime"),
)
PROVIDER_FILES = {
    "OpenAI provider": (
        ("plugin.json", "ai.branespace.provider.openai"),
        ("openai_provider.py", None),
        ("branespace_openai_http_transport.py", None),
    ),
    "Ollama provider": (
        ("plugin.json", "ai.branespace.provider.ollama"),
        ("ollama_provider.py", None),
        ("branespace_ollama_http_transport.py", None),
    ),
}


class VerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class RepositoryState:
    root: Path
    commit: str
    tracked_digest: str


@dataclass(frozen=True)
class ContractCatalogState:
    root: Path
    digest: str


@dataclass(frozen=True)
class GitBoundary:
    repository_root: tuple[int, ...]
    authority_directories: tuple[tuple[str, tuple[int, ...] | None], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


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

loaded_core_modules = 0
for module_name, module in tuple(sys.modules.items()):
    if module_name != "branespace" and not module_name.startswith("branespace."):
        continue
    origin = getattr(module, "__file__", None)
    if not isinstance(origin, str):
        raise AssertionError(f"loaded Core module has no file origin: {module_name}")
    require_under(origin, core_root, module_name)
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
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="require every loaded branespace module under this Python's sys.prefix",
    )
    parser.add_argument(
        "--core-contract-catalog",
        type=Path,
        help=(
            "canonical closed catalog containing only core.models/plugin.json and "
            "core.agent_runtime/plugin.json in installed mode"
        ),
    )
    parser.add_argument(
        "--openai-provider-repository",
        type=Path,
        help="canonical clean provider.openai repository",
    )
    parser.add_argument(
        "--ollama-provider-repository",
        type=Path,
        help="canonical clean provider.ollama repository",
    )
    return parser.parse_args(argv)


def stable_file_identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_nlink,
        value.st_uid,
        value.st_gid,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def trusted_git_executable() -> str:
    try:
        status_result = TRUSTED_GIT.lstat()
        resolved = TRUSTED_GIT.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("trusted system Git is unavailable") from exc
    restricted = getattr(stat, "SF_RESTRICTED", 0)
    status_flags = getattr(status_result, "st_flags", 0)
    if (
        resolved != TRUSTED_GIT
        or not stat.S_ISREG(status_result.st_mode)
        or status_result.st_uid != 0
        or stat.S_IMODE(status_result.st_mode) & 0o022
        or not stat.S_IMODE(status_result.st_mode) & 0o111
        or (restricted and not status_flags & restricted)
    ):
        raise VerificationError("trusted system Git has an unsafe filesystem identity")
    return str(TRUSTED_GIT)


def trusted_git_environment() -> dict[str, str]:
    environment = {
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "/usr/bin/cat",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_SYSTEM_PATH,
        "TMPDIR": "/tmp",
    }
    environment["GIT_CONFIG_COUNT"] = str(len(TRUSTED_GIT_CONFIG))
    for index, (key, value) in enumerate(TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def packed_refs_snapshot(git_directory: Path) -> tuple[tuple[int, ...], str] | None:
    path = git_directory / "packed-refs"
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    try:
        content = path.read_bytes()
        after = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or len(content) > MAX_PACKED_REFS_BYTES
        or stable_file_identity(before) != stable_file_identity(after)
        or any(b" refs/replace/" in line for line in content.splitlines())
    ):
        raise VerificationError("Git packed references are unsafe")
    return stable_file_identity(before), hashlib.sha256(content).hexdigest()


def metadata_directory_identity(path: Path, *, required: bool) -> tuple[int, ...] | None:
    try:
        status_result = path.lstat()
        resolved = path.resolve(strict=True)
    except FileNotFoundError:
        if required:
            raise VerificationError("Git metadata boundary is unavailable") from None
        return None
    except OSError as exc:
        raise VerificationError("Git metadata boundary is unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISDIR(status_result.st_mode)
        or status_result.st_uid != os.geteuid()
        or status_result.st_gid != os.getegid()
        or stat.S_IMODE(status_result.st_mode) & 0o022
    ):
        raise VerificationError("Git metadata boundary is not canonical")
    return stable_file_identity(status_result)


def reject_repository_redirection(root: Path) -> GitBoundary:
    repository_root = metadata_directory_identity(root, required=True)
    if repository_root is None:
        raise VerificationError("repository root metadata is unavailable")
    git_directory = root / ".git"
    for relative, label in (
        ("commondir", "common-directory redirection"),
        ("gitdir", "worktree redirection"),
        ("objects/info/alternates", "alternate object store"),
        ("info/grafts", "grafted object substitution"),
        ("refs/replace", "replacement refs"),
    ):
        try:
            (git_directory / relative).lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise VerificationError(f"repository {label} evidence is unavailable: {root}") from exc
        raise VerificationError(f"repository {label} evidence is forbidden: {root}")

    authority_directories = tuple(
        (
            relative,
            metadata_directory_identity(
                git_directory if not relative else git_directory / relative,
                required=required,
            ),
        )
        for relative, required in (
            ("", True),
            ("objects", True),
            ("objects/info", False),
            ("info", False),
            ("refs", False),
        )
    )
    return GitBoundary(
        repository_root=repository_root,
        authority_directories=authority_directories,
        packed_refs=packed_refs_snapshot(git_directory),
    )


def command_bytes(*arguments: str, cwd: Path | None = None) -> bytes:
    if len(arguments) < 3 or arguments[0] != "-C":
        raise VerificationError("trusted Git repository arguments are invalid")
    executable = Path(trusted_git_executable())
    try:
        executable_before = stable_file_identity(executable.lstat())
        boundary_before = reject_repository_redirection(Path(arguments[1]))
        completed = subprocess.run(
            (str(executable), "--literal-pathspecs", *arguments),
            cwd=cwd,
            env=trusted_git_environment(),
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
        executable_after = stable_file_identity(executable.lstat())
        boundary_after = reject_repository_redirection(Path(arguments[1]))
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError("trusted Git inspection could not run") from exc
    if (
        completed.returncode != 0
        or executable_after != executable_before
        or boundary_after != boundary_before
    ):
        raise VerificationError("trusted Git inspection failed")
    return completed.stdout


def command_output(*arguments: str, cwd: Path | None = None) -> str:
    try:
        return command_bytes(*arguments, cwd=cwd).decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise VerificationError("trusted Git returned invalid text") from exc


def resolve_repository_root(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise VerificationError(f"{label} must be an absolute path")
    try:
        root = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} is unavailable") from exc
    if root != value or not root.is_dir():
        raise VerificationError(f"{label} must be one canonical directory path")
    boundary_before = reject_repository_redirection(root)
    top_level = Path(
        command_output("-C", str(root), "rev-parse", "--show-toplevel").strip()
    ).resolve(strict=True)
    if top_level != root:
        raise VerificationError(f"{label} is not the exact Git worktree root")
    boundary_after = reject_repository_redirection(root)
    if boundary_after != boundary_before:
        raise VerificationError(f"{label} Git metadata changed during inspection")
    return root


def resolve_contract_catalog_root(value: Path) -> Path:
    if not value.is_absolute():
        raise VerificationError("Core contract catalog must be an absolute path")
    try:
        status_result = value.lstat()
        root = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("Core contract catalog is unavailable") from exc
    if root != value or not stat.S_ISDIR(status_result.st_mode):
        raise VerificationError("Core contract catalog must be one canonical nonsymlink directory")
    expected_inventory = {
        "core.agent_runtime",
        "core.agent_runtime/plugin.json",
        "core.models",
        "core.models/plugin.json",
    }
    inventory = {path.relative_to(root).as_posix() for path in root.rglob("*")}
    if inventory != expected_inventory:
        raise VerificationError("Core contract catalog recursive inventory is not exact")
    for relative in ("core.agent_runtime", "core.models"):
        directory = root / relative
        if (
            not stat.S_ISDIR(directory.lstat().st_mode)
            or directory.resolve(strict=True) != directory
        ):
            raise VerificationError(f"Core contract catalog directory is not canonical: {relative}")
    return root


def installed_core_package_root() -> Path:
    prefix = Path(sys.prefix).resolve(strict=True)
    purelib_value = sysconfig.get_path("purelib")
    if type(purelib_value) is not str:
        raise VerificationError("selected Python has no purelib path")
    purelib_path = Path(purelib_value)
    try:
        purelib_status = purelib_path.lstat()
        purelib = purelib_path.resolve(strict=True)
        purelib.relative_to(prefix)
    except (OSError, ValueError) as exc:
        raise VerificationError("selected Python purelib is outside its prefix") from exc
    if purelib != purelib_path or not stat.S_ISDIR(purelib_status.st_mode):
        raise VerificationError("selected Python purelib is not one canonical directory")
    package = purelib / "branespace"
    try:
        package_status = package.lstat()
    except OSError as exc:
        raise VerificationError("branespace is not installed in selected Python purelib") from exc
    if not stat.S_ISDIR(package_status.st_mode) or package.resolve(strict=True) != package:
        raise VerificationError("installed branespace package root is not canonical")
    package_init = require_regular_single_link(
        package,
        "__init__.py",
        label="installed branespace package",
    )
    spec = importlib.util.find_spec("branespace")
    if spec is None or spec.origin is None:
        raise VerificationError("installed branespace package is not importable")
    if Path(spec.origin).resolve(strict=True) != package_init:
        raise VerificationError("branespace import does not resolve to selected Python purelib")
    return package


def tracked_repository_digest(root: Path, *, index: bytes, flags: bytes) -> str:
    flag_records = tuple(record for record in flags.split(b"\0") if record)
    if any(not record.startswith(b"H ") for record in flag_records):
        raise VerificationError("repository index flags are unsupported")
    flag_paths = {record[2:] for record in flag_records}
    if len(flag_paths) != len(flag_records):
        raise VerificationError("repository index flags are invalid")

    digest = hashlib.sha256()
    index_paths: set[bytes] = set()
    records = tuple(record for record in index.split(b"\0") if record)
    for record in records:
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            encoded_mode, object_id, stage = metadata.split(b" ", 2)
            relative = encoded_path.decode("utf-8", errors="strict")
        except (UnicodeError, ValueError) as exc:
            raise VerificationError("repository index is invalid") from exc
        pure = PurePosixPath(relative)
        if (
            encoded_mode not in {b"100644", b"100755"}
            or stage != b"0"
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or pure.is_absolute()
            or not pure.parts
            or any(part in {"", ".", ".."} for part in pure.parts)
            or encoded_path in index_paths
        ):
            raise VerificationError("repository index is invalid")
        path = root.joinpath(*pure.parts)
        try:
            before = path.lstat()
            resolved = path.resolve(strict=True)
            content = path.read_bytes()
            after = path.lstat()
        except OSError as exc:
            raise VerificationError("tracked repository material is unavailable") from exc
        blob_digest = hashlib.sha1(usedforsecurity=False)
        blob_digest.update(f"blob {len(content)}\0".encode("ascii"))
        blob_digest.update(content)
        expected_mode = 0o755 if encoded_mode == b"100755" else 0o644
        if (
            resolved != path
            or not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or before.st_nlink != 1
            or stat.S_IMODE(before.st_mode) != expected_mode
            or stable_file_identity(before) != stable_file_identity(after)
            or len(content) != before.st_size
            or blob_digest.hexdigest().encode("ascii") != object_id
        ):
            raise VerificationError("tracked repository material differs from its index")
        index_paths.add(encoded_path)
        for value in (encoded_path, encoded_mode, object_id, content):
            digest.update(len(value).to_bytes(8, "big"))
            digest.update(value)
    if not records or index_paths != flag_paths:
        raise VerificationError("tracked repository inventory is invalid")
    return digest.hexdigest()


def repository_state(root: Path, *, expected_commit: str | None = None) -> RepositoryState:
    boundary_before = reject_repository_redirection(root)
    commit = command_output("-C", str(root), "rev-parse", "--verify", "HEAD^{commit}").strip()
    if COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError(f"repository HEAD is not exact lowercase 40-hex: {root}")
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError(
            f"repository HEAD mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status_output = command_output(
        "-C",
        str(root),
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
        "--ignored=matching",
    )
    if status_output:
        raise VerificationError(
            f"repository is not byte-clean (including ignored material): {root}"
        )

    index = command_bytes("-C", str(root), "ls-files", "--stage", "-z")
    flags = command_bytes("-C", str(root), "ls-files", "-v", "-z")
    digest = tracked_repository_digest(root, index=index, flags=flags)
    boundary_after = reject_repository_redirection(root)
    if boundary_after != boundary_before:
        raise VerificationError("repository Git metadata changed during verification")
    return RepositoryState(root=root, commit=commit, tracked_digest=digest)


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
            raise VerificationError(f"{label} must be supplied by argument or {environment_name}")
        value = Path(configured)
    return resolve_repository_root(value, label=label)


def required_contract_catalog_path(argument: Path | None) -> Path:
    if argument is not None:
        value = argument
    else:
        configured = os.environ.get(CORE_CONTRACT_CATALOG_ENV)
        if configured is None or not configured or configured != configured.strip():
            raise VerificationError(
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


def require_regular_single_link(root: Path, relative: str, *, label: str) -> Path:
    path = root / relative
    try:
        status_result = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} is unavailable: {relative}") from exc
    if not stat.S_ISREG(status_result.st_mode) or status_result.st_nlink != 1 or resolved != path:
        raise VerificationError(f"{label} is not canonical regular single-link data: {relative}")
    return path


def validate_manifest_identity(path: Path, *, expected_plugin_id: str, label: str) -> None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError(f"{label} is not readable JSON") from exc
    if type(value) is not dict or value.get("id") != expected_plugin_id:
        raise VerificationError(f"{label} plugin identity is invalid")


def validate_core_contract_data(repository: Path) -> None:
    for relative, plugin_id in CORE_CONTRACT_FILES:
        path = require_regular_single_link(
            repository,
            relative,
            label="Core contract-steward data",
        )
        validate_manifest_identity(
            path,
            expected_plugin_id=plugin_id,
            label=f"Core contract-steward data {relative}",
        )


def validate_provider_repository(repository: Path, *, label: str) -> None:
    for relative, plugin_id in PROVIDER_FILES[label]:
        path = require_regular_single_link(repository, relative, label=label)
        if plugin_id is not None:
            validate_manifest_identity(
                path,
                expected_plugin_id=plugin_id,
                label=f"{label} manifest",
            )


def candidate_identity(project_root: Path) -> dict[str, str]:
    manifest = require_regular_single_link(project_root, "plugin.json", label="candidate manifest")
    validate_manifest_identity(
        manifest,
        expected_plugin_id="ai.branespace.core.agentic_engine",
        label="candidate manifest",
    )
    try:
        manifest_value = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError("candidate manifest is not readable JSON") from exc
    if tuple(manifest_value.get("runtime_artifacts", ())) != RUNTIME_ARTIFACTS:
        raise VerificationError("candidate runtime artifact inventory drifted")
    paths = ("plugin.json", *RUNTIME_ARTIFACTS)
    return {
        relative: hashlib.sha256(
            require_regular_single_link(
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
    temporary_directory: Path,
) -> dict[str, str]:
    temporary_directory = require_private_temp_directory(temporary_directory)
    environment: dict[str, str] = {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_SYSTEM_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(temporary_directory),
        CORE_MODE_ENV: core_mode,
        CORE_IMPORT_ROOT_ENV: str(core_import_root),
        CORE_CONTRACT_CATALOG_ENV: str(core_contract_catalog),
        OPENAI_PROVIDER_REPOSITORY_ENV: str(openai_provider_repository),
        OLLAMA_PROVIDER_REPOSITORY_ENV: str(ollama_provider_repository),
    }
    multiplier = os.environ.get(TEST_TIMEOUT_MULTIPLIER_ENV)
    if multiplier is not None:
        if multiplier not in ("1", "5"):
            raise VerificationError(f"{TEST_TIMEOUT_MULTIPLIER_ENV} must be exactly 1 or 5")
        environment[TEST_TIMEOUT_MULTIPLIER_ENV] = multiplier
    if core_mode == "source":
        environment["BRANESPACE_REPO"] = str(core_import_root)
    return environment


def require_private_temp_directory(value: Path) -> Path:
    try:
        status_result = value.lstat()
        resolved = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("private verification temp directory is unavailable") from exc
    if (
        resolved != value
        or not stat.S_ISDIR(status_result.st_mode)
        or status_result.st_uid != os.geteuid()
        or stat.S_IMODE(status_result.st_mode) != 0o700
    ):
        raise VerificationError("private verification temp directory is unsafe")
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
        raise VerificationError("verification process group could not be reaped") from exc
    deadline = time.monotonic() + PROCESS_TERMINATION_GRACE_SECONDS
    while process_group_exists(process.pid) and time.monotonic() < deadline:
        time.sleep(0.01)
    if process_group_exists(process.pid):
        raise VerificationError("verification descendant process group survived cleanup")


def process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError as exc:
        raise VerificationError("verification process group custody is unavailable") from exc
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
        raise VerificationError(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        terminate_process_group(process)
        raise VerificationError(f"{label} timed out") from exc
    except BaseException as original:
        try:
            terminate_process_group(process)
        except BaseException as cleanup_error:
            raise original from cleanup_error
        raise
    if returncode != 0:
        terminate_process_group(process)
        raise VerificationError(f"{label} exited {returncode}")
    if process_group_exists(process.pid):
        terminate_process_group(process)
        raise VerificationError(f"{label} left descendant processes")


def ruff_executable() -> Path:
    candidate = (Path(sys.executable).parent / "ruff").absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise VerificationError(f"Ruff is unavailable beside the selected Python: {candidate}")
    try:
        candidate.relative_to(Path(sys.prefix).absolute())
    except ValueError as exc:
        raise VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def verify(args: argparse.Namespace) -> dict[str, object]:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError(
            f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
        )
    if TEST_PHASE_TIMEOUT_SECONDS + 2 * RUFF_PHASE_TIMEOUT_SECONDS >= WRAPPER_PHASE_TIMEOUT_SECONDS:
        raise VerificationError("verification phase timeouts exceed the wrapper allocation")
    project_root = resolve_repository_root(PROJECT_ROOT, label="Agentic Engine repository")
    project_before = repository_state(project_root)
    identity = candidate_identity(project_root)

    openai_repository = required_repository_path(
        args.openai_provider_repository,
        environment_name=OPENAI_PROVIDER_REPOSITORY_ENV,
        label="OpenAI provider",
    )
    ollama_repository = required_repository_path(
        args.ollama_provider_repository,
        environment_name=OLLAMA_PROVIDER_REPOSITORY_ENV,
        label="Ollama provider",
    )
    validate_provider_repository(openai_repository, label="OpenAI provider")
    validate_provider_repository(ollama_repository, label="Ollama provider")
    openai_before = repository_state(openai_repository)
    ollama_before = repository_state(ollama_repository)

    if args.installed_core:
        configured = tuple(name for name in INSTALLED_CORE_ENV_FORBIDDEN if name in os.environ)
        if configured:
            raise VerificationError(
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
            raise VerificationError("--core-contract-catalog is valid only with --installed-core")
        configured_core = os.environ.get("BRANESPACE_REPO")
        if (
            configured_core is None
            or not configured_core
            or configured_core != configured_core.strip()
        ):
            raise VerificationError("source mode requires an explicit BRANESPACE_REPO")
        core_repository = resolve_repository_root(
            Path(configured_core),
            label="Core source repository",
        )
        core_import_root = core_repository
        baseline_path = project_root / "acceptance" / "adr123-core-baseline.json"
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            baseline_commit = baseline["core_commit"]
        except (OSError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
            raise VerificationError("Core acceptance baseline is invalid") from exc
        if type(baseline_commit) is not str or COMMIT_PATTERN.fullmatch(baseline_commit) is None:
            raise VerificationError("Core acceptance baseline commit is invalid")
        core_before = repository_state(core_repository, expected_commit=baseline_commit)
        contract_catalog = core_repository / "plugins"
        core_mode = "source"
        expected_test_count = EXPECTED_SOURCE_TEST_COUNT
        core_commit = baseline_commit

    catalog_before = contract_catalog_state(
        contract_catalog,
        closed=core_repository is None,
    )
    repositories = {project_root, openai_repository, ollama_repository}
    if core_repository is not None:
        repositories.add(core_repository)
    if len(repositories) != (4 if core_repository is not None else 3):
        raise VerificationError(
            "candidate, Core source, and provider repositories must be distinct"
        )
    if core_repository is None and any(
        paths_overlap(contract_catalog, repository) for repository in repositories
    ):
        raise VerificationError("Core contract catalog must be outside candidate repositories")

    payload = json.dumps(
        {
            "candidate_identity": identity,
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
                openai_provider_repository=openai_repository,
                ollama_provider_repository=ollama_repository,
                temporary_directory=private_temp,
            )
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
        raise VerificationError("private verification temp lifecycle failed") from exc

    project_after = repository_state(project_root, expected_commit=project_before.commit)
    catalog_after = contract_catalog_state(
        contract_catalog,
        closed=core_repository is None,
    )
    core_after = (
        None
        if core_before is None or core_repository is None
        else repository_state(core_repository, expected_commit=core_before.commit)
    )
    openai_after = repository_state(openai_repository, expected_commit=openai_before.commit)
    ollama_after = repository_state(ollama_repository, expected_commit=ollama_before.commit)
    if project_after != project_before:
        raise VerificationError("Agentic Engine repository changed during verification")
    if catalog_after != catalog_before:
        raise VerificationError("Core contract catalog changed during verification")
    if core_after != core_before:
        raise VerificationError("Core source repository changed during verification")
    if openai_after != openai_before:
        raise VerificationError("OpenAI provider repository changed during verification")
    if ollama_after != ollama_before:
        raise VerificationError("Ollama provider repository changed during verification")

    return {
        "agentic_engine_commit": project_before.commit,
        "agentic_engine_tracked_digest": project_before.tracked_digest,
        "candidate_identity": identity,
        "core_commit": core_commit,
        "core_contract_catalog_digest": catalog_before.digest,
        "core_source_commit": None if core_before is None else core_before.commit,
        "core_mode": core_mode,
        "expected_test_count": expected_test_count,
        "ollama_provider_commit": ollama_before.commit,
        "openai_provider_commit": openai_before.commit,
        "result": "passed",
    }


def main(argv: list[str] | None = None) -> int:
    try:
        summary = verify(parse_args(sys.argv[1:] if argv is None else argv))
    except VerificationError as exc:
        print(f"verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
