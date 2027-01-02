#!/usr/bin/env python3
"""Canonical clean-checkout verification for the Ollama provider plugin."""

from __future__ import annotations

import argparse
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
import unittest
from pathlib import Path
from types import ModuleType

# Isolated Python omits the script directory. Admit only this fixed tooling path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ollama_sources as sources  # noqa: E402

_SOURCE_ENVIRONMENT_KEYS = ("BRANESPACE_CORE_ROOT", "PYTHONPATH", "PYTHONHOME")
_EXPECTED_TEST_COUNT = 210
_TEST_TIMEOUT_SECONDS = 900
_RUFF_TIMEOUT_SECONDS = 60
_PROCESS_CLEANUP_TIMEOUT_SECONDS = 5
_PROCESS_TERM_GRACE_SECONDS = 0.25
_OUTER_GATE_TIMEOUT_SECONDS = 1800


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify provider.ollama against installed or explicit Branespace Core.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--installed-core",
        action="store_true",
        help="verify against Branespace installed under this interpreter prefix",
    )
    mode.add_argument(
        "--core-root",
        type=Path,
        help="absolute clean Branespace Core checkout root",
    )
    parser.add_argument(
        "--core-commit",
        help="exact 40-hex Core commit required with --core-root",
    )
    parser.add_argument("--_test-child", choices=("installed", "source"), help=argparse.SUPPRESS)
    parser.add_argument("--_provider-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_expected-core-root", type=Path, help=argparse.SUPPRESS)
    return parser


def _process_group_exists(process_group_id: int) -> bool:
    try:
        os.killpg(process_group_id, 0)
    except ProcessLookupError:
        return False
    except OSError as exc:
        raise SystemExit("verification process group custody was lost") from exc
    return True


def _terminate_process_group(
    process: subprocess.Popen[bytes],
    *,
    leader_reaped: bool,
) -> None:
    deadline = time.monotonic() + _PROCESS_CLEANUP_TIMEOUT_SECONDS
    cleanup_failure: BaseException | None = None

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except OSError as exc:
        cleanup_failure = exc

    if not leader_reaped:
        try:
            process.wait(
                timeout=min(
                    _PROCESS_TERM_GRACE_SECONDS,
                    max(0.001, deadline - time.monotonic()),
                )
            )
            leader_reaped = True
        except subprocess.TimeoutExpired:
            pass
        except BaseException as exc:
            cleanup_failure = cleanup_failure or exc

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError as exc:
        cleanup_failure = cleanup_failure or exc

    if not leader_reaped:
        try:
            process.wait(timeout=max(0.001, deadline - time.monotonic()))
            leader_reaped = True
        except BaseException as exc:
            cleanup_failure = cleanup_failure or exc

    try:
        while _process_group_exists(process.pid):
            if time.monotonic() >= deadline:
                cleanup_failure = cleanup_failure or RuntimeError("process group did not drain")
                break
            time.sleep(0.01)
    except BaseException as exc:
        cleanup_failure = cleanup_failure or exc

    if not leader_reaped or cleanup_failure is not None:
        raise SystemExit("verification process cleanup failed") from cleanup_failure


def _run(
    command: list[str],
    *,
    cwd: Path,
    environment: dict[str, str],
    timeout: int,
    label: str,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise SystemExit("verification phase timeout is invalid")
    rendered = " ".join(command)
    print(f"verify: {rendered}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise SystemExit(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _terminate_process_group(process, leader_reaped=False)
        raise SystemExit(f"{label} timed out") from None
    except BaseException:
        _terminate_process_group(process, leader_reaped=False)
        raise
    if _process_group_exists(process.pid):
        _terminate_process_group(process, leader_reaped=True)
        raise SystemExit(f"{label} left a descendant process")
    if returncode != 0:
        raise SystemExit(f"{label} failed")


def _clean_environment(temp_directory: Path) -> dict[str, str]:
    try:
        status = temp_directory.lstat()
        resolved = temp_directory.resolve(strict=True)
    except OSError as exc:
        raise SystemExit("private verification temp is unavailable") from exc
    if (
        resolved != temp_directory
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
        or getattr(status, "st_flags", 0) != 0
    ):
        raise SystemExit("private verification temp has an unsafe identity")
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": sources._TRUSTED_SYSTEM_PATH,
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(temp_directory),
    }


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def _module_origin(module: ModuleType) -> Path | None:
    filename = getattr(module, "__file__", None)
    return Path(filename).resolve() if isinstance(filename, str) else None


def _assert_branespace_origin(expected_root: Path) -> None:
    spec = importlib.util.find_spec("branespace")
    if spec is None or spec.origin is None:
        raise SystemExit("branespace is not importable")
    origin = Path(spec.origin).resolve()
    if not _is_within(origin, expected_root):
        raise SystemExit(
            f"branespace resolved outside the expected root: {origin} not under {expected_root}"
        )


def _assert_loaded_branespace_origins(expected_root: Path) -> None:
    violations: list[str] = []
    for name, module in sorted(sys.modules.items()):
        if name != "branespace" and not name.startswith("branespace."):
            continue
        if module is None:
            continue
        origin = _module_origin(module)
        if origin is not None and not _is_within(origin, expected_root):
            violations.append(f"{name}: {origin}")
    if violations:
        raise SystemExit(
            "branespace modules escaped the expected import root:\n" + "\n".join(violations)
        )


def _unittest_result_passes(result: unittest.TestResult) -> bool:
    return (
        result.testsRun == _EXPECTED_TEST_COUNT
        and not result.errors
        and not result.failures
        and not result.skipped
        and not result.expectedFailures
        and not result.unexpectedSuccesses
        and result.wasSuccessful()
    )


def _source_dependencies(core: Path) -> str:
    # -S skips .pth hooks. Admit only the selected Core venv's dependency directory.
    prefix = core / ".venv"
    library = Path(sysconfig.get_path("purelib"))
    if Path(sys.prefix) != prefix or not library.is_dir():
        raise SystemExit("source dependencies require the selected Core virtual environment")
    if not library.resolve().is_relative_to(prefix):
        raise SystemExit("source dependencies escaped the Core virtual environment")
    return str(library)


def _run_unittest_child(
    *,
    mode: str,
    provider_root: Path,
    expected_core_root: Path,
) -> int:
    if sys.version_info[:2] != (3, 14):
        raise SystemExit(f"Python 3.14 is required, got {sys.version.split()[0]}")
    if mode == "source":
        sys.path[:] = [
            str(provider_root),
            str(expected_core_root),
            *[
                item
                for item in sys.path
                if item
                and "site-packages" not in item
                and not _is_within(Path(item), provider_root)
            ],
            _source_dependencies(expected_core_root),
        ]
    else:
        sys.path.insert(0, str(provider_root))
    _assert_branespace_origin(expected_core_root)

    suite = unittest.defaultTestLoader.discover(
        start_dir=str(provider_root / "tests"),
        top_level_dir=str(provider_root),
    )
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    exceptional_counts = {
        "errors": len(result.errors),
        "failures": len(result.failures),
        "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
    }
    summary = {"tests_run": result.testsRun, **exceptional_counts}
    print("verify-unittest-summary=" + json.dumps(summary, sort_keys=True), flush=True)
    if not _unittest_result_passes(result):
        return 1
    _assert_loaded_branespace_origins(expected_core_root)
    return 0


def _require_installed_mode_environment() -> None:
    populated = [key for key in _SOURCE_ENVIRONMENT_KEYS if os.environ.get(key)]
    if populated:
        raise SystemExit(
            "--installed-core forbids Core source-path environment: " + ", ".join(populated)
        )


def _tool_path(interpreter: Path, name: str) -> Path:
    candidate = (interpreter.parent / name).absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise SystemExit(f"required tool is unavailable beside the interpreter: {candidate}")
    return candidate


def _selected_interpreter_path(executable: Path, *, prefix: Path) -> Path:
    candidate = executable.absolute()
    selected_prefix = prefix.absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise SystemExit(f"selected Python is unavailable: {candidate}")
    try:
        candidate.relative_to(selected_prefix)
    except ValueError as exc:
        raise SystemExit(f"selected Python is outside its interpreter prefix: {candidate}") from exc
    return candidate


def _verify_parent(arguments: argparse.Namespace) -> int:
    provider_root = Path(__file__).resolve().parents[1]
    repository_root = sources.provider_repository_root(provider_root)
    provider_commit = sources._require_clean_checkout(repository_root)

    if arguments.installed_core:
        if arguments.core_commit is not None:
            raise SystemExit("--core-commit is valid only with --core-root")
        _require_installed_mode_environment()
        selected_prefix = Path(sys.prefix).absolute()
        interpreter = _selected_interpreter_path(
            Path(sys.executable),
            prefix=selected_prefix,
        )
        expected_core_root = selected_prefix.resolve()
        child_mode = "installed"
        isolation_flags = ["-I", "-B"]
    elif arguments.core_root is not None:
        if (
            arguments.core_commit is None
            or sources._COMMIT_PATTERN.fullmatch(arguments.core_commit) is None
        ):
            raise SystemExit("--core-root requires an exact lowercase 40-hex --core-commit")
        expected_core_root = arguments.core_root.expanduser()
        if not expected_core_root.is_absolute():
            raise SystemExit("--core-root must be absolute")
        expected_core_root = expected_core_root.resolve()
        sources._require_clean_checkout(
            expected_core_root,
            expected_commit=arguments.core_commit,
            allow_source_venv=True,
        )
        source_prefix = expected_core_root / ".venv"
        interpreter = _selected_interpreter_path(
            source_prefix / "bin" / "python",
            prefix=source_prefix,
        )
        child_mode = "source"
        isolation_flags = ["-I", "-S", "-B"]
    else:
        raise SystemExit("choose exactly one of --installed-core or --core-root")

    ruff = _tool_path(interpreter, "ruff")
    child_command = [
        str(interpreter),
        *isolation_flags,
        str(Path(__file__).resolve()),
        "--_test-child",
        child_mode,
        "--_provider-root",
        str(provider_root),
        "--_expected-core-root",
        str(expected_core_root),
    ]
    if (
        _TEST_TIMEOUT_SECONDS + 2 * _RUFF_TIMEOUT_SECONDS + 3 * _PROCESS_CLEANUP_TIMEOUT_SECONDS
        >= _OUTER_GATE_TIMEOUT_SECONDS
    ):
        raise SystemExit("internal verifier budgets exceed the release gate")
    with tempfile.TemporaryDirectory(
        prefix="branespace-ollama-verifier-",
        dir="/tmp",
    ) as raw_temp_directory:
        temp_directory = Path(raw_temp_directory).resolve(strict=True)
        environment = _clean_environment(temp_directory)
        _run(
            child_command,
            cwd=provider_root,
            environment=environment,
            timeout=_TEST_TIMEOUT_SECONDS,
            label="provider test phase",
        )
        _run(
            [str(ruff), "check", "--no-cache", "."],
            cwd=provider_root,
            environment=environment,
            timeout=_RUFF_TIMEOUT_SECONDS,
            label="Ruff lint phase",
        )
        _run(
            [str(ruff), "format", "--check", "--no-cache", "."],
            cwd=provider_root,
            environment=environment,
            timeout=_RUFF_TIMEOUT_SECONDS,
            label="Ruff format phase",
        )

    if (
        sources._require_clean_checkout(repository_root, expected_commit=provider_commit)
        != provider_commit
    ):
        raise AssertionError("provider checkout changed during verification")
    if arguments.core_root is not None:
        sources._require_clean_checkout(
            expected_core_root,
            expected_commit=arguments.core_commit,
            allow_source_venv=True,
        )
    print(
        "verify-result="
        + json.dumps(
            {
                "core_mode": child_mode,
                "provider_subdirectory": provider_root.relative_to(repository_root).as_posix(),
                "provider_commit": provider_commit,
                "status": "passed",
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return 0


def main() -> int:
    arguments = _parser().parse_args()
    if arguments._test_child is not None:
        if arguments._provider_root is None or arguments._expected_core_root is None:
            raise SystemExit("internal test-child arguments are incomplete")
        return _run_unittest_child(
            mode=arguments._test_child,
            provider_root=arguments._provider_root.resolve(),
            expected_core_root=arguments._expected_core_root.resolve(),
        )
    return _verify_parent(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
