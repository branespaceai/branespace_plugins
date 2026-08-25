#!/usr/bin/env python3
"""Canonical clean-checkout verification for the Ollama provider plugin."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from types import ModuleType

_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
_SOURCE_ENVIRONMENT_KEYS = ("BRANESPACE_CORE_ROOT", "PYTHONPATH", "PYTHONHOME")
_EXPECTED_TEST_COUNT = 67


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


def _run(command: list[str], *, cwd: Path, environment: dict[str, str]) -> None:
    rendered = " ".join(command)
    print(f"verify: {rendered}", flush=True)
    subprocess.run(command, cwd=cwd, env=environment, check=True)


def _git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def _require_clean_checkout(root: Path, *, expected_commit: str | None = None) -> str:
    if not root.is_absolute() or not root.is_dir():
        raise SystemExit(f"checkout root must be an existing absolute directory: {root}")
    commit = _git(root, "rev-parse", "HEAD")
    if _COMMIT_PATTERN.fullmatch(commit) is None:
        raise SystemExit(f"checkout has no exact commit identity: {root}")
    if expected_commit is not None and commit != expected_commit:
        raise SystemExit(
            f"checkout commit mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status = _git(root, "status", "--porcelain=v1", "--untracked-files=all")
    if status:
        raise SystemExit(f"checkout is not clean: {root}\n{status}")
    return commit


def _clean_environment() -> dict[str, str]:
    environment = dict(os.environ)
    for key in _SOURCE_ENVIRONMENT_KEYS:
        environment.pop(key, None)
    environment["PYTHONNOUSERSITE"] = "1"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return environment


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
    provider_commit = _require_clean_checkout(provider_root)
    environment = _clean_environment()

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
            or _COMMIT_PATTERN.fullmatch(arguments.core_commit) is None
        ):
            raise SystemExit("--core-root requires an exact lowercase 40-hex --core-commit")
        expected_core_root = arguments.core_root.expanduser()
        if not expected_core_root.is_absolute():
            raise SystemExit("--core-root must be absolute")
        expected_core_root = expected_core_root.resolve()
        _require_clean_checkout(expected_core_root, expected_commit=arguments.core_commit)
        source_prefix = expected_core_root / ".venv"
        interpreter = _selected_interpreter_path(
            source_prefix / "bin" / "python",
            prefix=source_prefix,
        )
        child_mode = "source"
        isolation_flags = ["-S", "-B"]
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
    _run(child_command, cwd=provider_root, environment=environment)
    _run(
        [str(ruff), "check", "--no-cache", "."],
        cwd=provider_root,
        environment=environment,
    )
    _run(
        [str(ruff), "format", "--check", "--no-cache", "."],
        cwd=provider_root,
        environment=environment,
    )

    if _require_clean_checkout(provider_root, expected_commit=provider_commit) != provider_commit:
        raise AssertionError("provider checkout changed during verification")
    if arguments.core_root is not None:
        _require_clean_checkout(expected_core_root, expected_commit=arguments.core_commit)
    print(
        "verify-result="
        + json.dumps(
            {
                "core_mode": child_mode,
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
