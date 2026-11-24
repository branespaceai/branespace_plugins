#!/usr/bin/env python3
"""Verify one clean OpenAI provider candidate against one explicit Core source."""

from __future__ import annotations

import argparse
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Isolated Python omits the script directory. Admit only this fixed tooling path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import openai_sources as sources  # noqa: E402

EXPECTED_TEST_COUNT = 191
PROVIDER_ROOT = Path(__file__).resolve().parents[1]
TEST_TIMEOUT_SECONDS = 900
RUFF_TIMEOUT_SECONDS = 60
PROCESS_CLEANUP_TIMEOUT_SECONDS = 5
OUTER_GATE_TIMEOUT_SECONDS = 1800
SOURCE_GIT_CALL_BUDGET = 46
SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS = (
    SOURCE_GIT_CALL_BUDGET * sources.GIT_TIMEOUT_SECONDS
    + TEST_TIMEOUT_SECONDS
    + 2 * RUFF_TIMEOUT_SECONDS
    + 3 * PROCESS_CLEANUP_TIMEOUT_SECONDS
)
INSTALLED_CORE_ENV_FORBIDDEN = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "PYTHONHOME",
    "PYTHONPATH",
)


TEST_RESULT_FENCE = r"""
failure_counts = {
    key: value for key, value in counts.items() if key not in ("core_modules", "tests_run")
}
if result.testsRun != expected_test_count or any(failure_counts.values()):
    raise SystemExit(1)
if not result.wasSuccessful():
    raise SystemExit(1)
"""


RUNTIME_MODULE_ORIGIN_FENCE = r"""
provider_origin = pathlib.Path(openai_provider.__file__).resolve(strict=True)
native_tools_origin = pathlib.Path(openai_responses_tools.__file__).resolve(strict=True)
structured_origin = pathlib.Path(openai_structured_outputs.__file__).resolve(strict=True)
transport_origin = pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True)
if provider_origin != provider_root / "openai_provider" / "__init__.py":
    raise AssertionError(f"OpenAI provider import origin drifted: {provider_origin}")
if native_tools_origin != provider_root / "openai_responses_tools.py":
    raise AssertionError(f"OpenAI native tools import origin drifted: {native_tools_origin}")
if structured_origin != provider_root / "openai_structured_outputs.py":
    raise AssertionError(f"OpenAI structured output import origin drifted: {structured_origin}")
if transport_origin != provider_root / "branespace_openai_http_transport.py":
    raise AssertionError(f"OpenAI transport import origin drifted: {transport_origin}")
"""


TEST_RUNNER = (
    r"""
import json
import pathlib
import sys
import unittest

if sys.version_info[:2] != (3, 14):
    raise AssertionError(f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}")

payload = json.loads(sys.argv[1])
expected_test_count = payload["expected_test_count"]
provider_root = pathlib.Path(payload["provider_root"]).resolve(strict=True)
tests_root = provider_root / "tests"
core_root_value = payload["core_root"]
sys.path.insert(0, str(provider_root))
sys.path.insert(0, str(tests_root))
if core_root_value is not None:
    core_root = pathlib.Path(core_root_value).resolve(strict=True)
    sys.path.insert(0, str(core_root))
else:
    core_root = None

import branespace
import branespace_openai_http_transport
import openai_provider
import openai_responses_tools
import openai_structured_outputs

def require_under(path, root, label):
    resolved = pathlib.Path(path).resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssertionError(f"{label} resolved outside required root: {resolved}") from exc
    return resolved

core_origin = require_under(
    branespace.__file__,
    pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root,
    "branespace",
)
"""
    + RUNTIME_MODULE_ORIGIN_FENCE
    + r"""
suite = unittest.TestLoader().discover(
    start_dir=str(tests_root),
    pattern="test_*.py",
    top_level_dir=str(tests_root),
)
result = unittest.TextTestRunner(verbosity=2).run(suite)
core_module_count = 0
required_core_root = pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root
for module_name, module in tuple(sys.modules.items()):
    if module_name != "branespace" and not module_name.startswith("branespace."):
        continue
    origin = getattr(module, "__file__", None)
    if not isinstance(origin, str):
        raise AssertionError(f"loaded Core module has no file origin: {module_name}")
    require_under(origin, required_core_root, module_name)
    core_module_count += 1
if core_module_count <= 0:
    raise AssertionError("no Core modules were loaded")
if pathlib.Path(openai_provider.__file__).resolve(strict=True) != provider_origin:
    raise AssertionError("OpenAI provider import origin changed during tests")
if pathlib.Path(openai_responses_tools.__file__).resolve(strict=True) != native_tools_origin:
    raise AssertionError("OpenAI native tools import origin changed during tests")
if pathlib.Path(openai_structured_outputs.__file__).resolve(strict=True) != structured_origin:
    raise AssertionError("OpenAI structured output import origin changed during tests")
if pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True) != transport_origin:
    raise AssertionError("OpenAI transport import origin changed during tests")
counts = {
    "core_modules": core_module_count,
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "failures": len(result.failures),
    "skipped": len(result.skipped),
    "tests_run": result.testsRun,
    "unexpected_successes": len(result.unexpectedSuccesses),
}
print(json.dumps({"core_origin": str(core_origin), **counts}, sort_keys=True))
"""
    + TEST_RESULT_FENCE
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run provider-owned unittest and Ruff gates against either an installed "
            "Core or one explicit clean Core source commit."
        )
    )
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="Require branespace to resolve under this Python's sys.prefix.",
    )
    parser.add_argument(
        "--core-root",
        type=Path,
        help="Absolute path to one clean Core checkout.",
    )
    parser.add_argument(
        "--core-commit",
        help="Exact lowercase 40-hex commit required at --core-root.",
    )
    args = parser.parse_args(argv)
    source_mode = args.core_root is not None or args.core_commit is not None
    if args.installed_core == source_mode:
        parser.error("choose exactly --installed-core or both --core-root and --core-commit")
    if source_mode and (args.core_root is None or args.core_commit is None):
        parser.error("--core-root and --core-commit must be supplied together")
    return args


def controlled_environment(temp_directory: Path) -> dict[str, str]:
    try:
        status = temp_directory.lstat()
        resolved = temp_directory.resolve(strict=True)
    except OSError as exc:
        raise sources.VerificationError("private verification temp is unavailable") from exc
    if (
        resolved != temp_directory
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
    ):
        raise sources.VerificationError("private verification temp has an unsafe identity")
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": sources.TRUSTED_SYSTEM_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(temp_directory),
    }


def _process_group_exists(process_group_id: int) -> bool:
    try:
        os.killpg(process_group_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError as exc:
        raise sources.VerificationError("verification process group custody was lost") from exc
    return True


def _terminate_process_group(
    process: subprocess.Popen[bytes],
    *,
    leader_reaped: bool,
) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
        signalled = True
    except ProcessLookupError:
        signalled = False
    except OSError as exc:
        raise sources.VerificationError("verification process cleanup failed") from exc
    if not leader_reaped:
        try:
            process.wait(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise sources.VerificationError("verification process cleanup failed") from exc
    if not signalled:
        return
    deadline = time.monotonic() + PROCESS_CLEANUP_TIMEOUT_SECONDS
    while _process_group_exists(process.pid):
        if time.monotonic() >= deadline:
            raise sources.VerificationError("verification process cleanup failed")
        time.sleep(0.01)


def run_checked(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    timeout: int,
    label: str,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise sources.VerificationError("verification phase timeout is invalid")
    try:
        process = subprocess.Popen(
            command,
            cwd=PROVIDER_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise sources.VerificationError(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process, leader_reaped=False)
        raise sources.VerificationError(f"{label} timed out") from exc
    except BaseException:
        if process.poll() is None:
            _terminate_process_group(process, leader_reaped=False)
        elif _process_group_exists(process.pid):
            _terminate_process_group(process, leader_reaped=True)
        raise
    if _process_group_exists(process.pid):
        _terminate_process_group(process, leader_reaped=True)
        raise sources.VerificationError(f"{label} left a descendant process")
    if returncode != 0:
        raise sources.VerificationError(f"{label} failed")


def ruff_executable() -> Path:
    candidate = (Path(sys.executable).parent / "ruff").resolve(strict=True)
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise sources.VerificationError(
            f"Ruff is unavailable beside the selected Python: {candidate}"
        )
    try:
        candidate.resolve(strict=True).relative_to(Path(sys.prefix).resolve(strict=True))
    except ValueError as exc:
        raise sources.VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def verify(args: argparse.Namespace) -> dict[str, str]:
    if sys.version_info[:2] != (3, 14):
        raise sources.VerificationError(
            f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
        )
    provider_root = PROVIDER_ROOT
    repository_root = sources.resolve_repository_root(
        sources.provider_repository_root(provider_root), label="provider repository"
    )
    provider_before = sources.repository_state(repository_root)
    core_root: Path | None = None
    core_before: sources.RepositoryState | None = None
    if args.installed_core:
        configured = tuple(name for name in INSTALLED_CORE_ENV_FORBIDDEN if name in os.environ)
        if configured:
            raise sources.VerificationError(
                "installed Core mode forbids source-path environment: " + ", ".join(configured)
            )
        core_mode = "installed"
        core_commit = "installed"
    else:
        if sources.COMMIT_PATTERN.fullmatch(args.core_commit) is None:
            raise sources.VerificationError("--core-commit must be exact lowercase 40-hex")
        core_root = sources.resolve_repository_root(args.core_root, label="Core root")
        if core_root == repository_root:
            raise sources.VerificationError("Core and provider roots must be distinct")
        if not (core_root / "branespace" / "plugin_api").is_dir():
            raise sources.VerificationError("Core root does not expose branespace/plugin_api")
        core_before = sources.repository_state(
            core_root,
            expected_commit=args.core_commit,
            allow_source_core_venv=True,
        )
        core_mode = "source"
        core_commit = core_before.commit

    payload = json.dumps(
        {
            "core_root": None if core_root is None else str(core_root),
            "expected_test_count": EXPECTED_TEST_COUNT,
            "provider_root": str(provider_root),
        },
        sort_keys=True,
    )
    if SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS >= OUTER_GATE_TIMEOUT_SECONDS:
        raise sources.VerificationError("internal verifier budgets exceed the release gate")
    with tempfile.TemporaryDirectory(
        prefix="branespace-openai-verifier-",
        dir="/tmp",
    ) as raw_temp_directory:
        temp_directory = Path(raw_temp_directory).resolve(strict=True)
        environment = controlled_environment(temp_directory)
        run_checked(
            (sys.executable, "-I", "-B", "-c", TEST_RUNNER, payload),
            environment=environment,
            timeout=TEST_TIMEOUT_SECONDS,
            label="provider test phase",
        )
        ruff = str(ruff_executable())
        run_checked(
            (ruff, "check", "--no-cache", "."),
            environment=environment,
            timeout=RUFF_TIMEOUT_SECONDS,
            label="Ruff lint phase",
        )
        run_checked(
            (ruff, "format", "--check", "--no-cache", "."),
            environment=environment,
            timeout=RUFF_TIMEOUT_SECONDS,
            label="Ruff format phase",
        )

    provider_after = sources.repository_state(
        repository_root, expected_commit=provider_before.commit
    )
    if provider_after != provider_before:
        raise sources.VerificationError("provider checkout changed during verification")
    if core_before is not None:
        core_after = sources.repository_state(
            core_root,
            expected_commit=core_before.commit,
            allow_source_core_venv=True,
        )
        if core_after != core_before:
            raise sources.VerificationError("Core checkout changed during verification")
    return {
        "core_commit": core_commit,
        "core_mode": core_mode,
        "provider_subdirectory": provider_root.relative_to(repository_root).as_posix(),
        "provider_commit": provider_before.commit,
        "provider_tracked_digest": provider_before.tracked_digest,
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
