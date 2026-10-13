#!/usr/bin/env python3
"""Run the focused source-level local-vector provider verification gate."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TESTS = 158


class VerificationError(RuntimeError):
    """Content-free source-verification failure."""


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--core-root",
        required=True,
        type=Path,
        help="Absolute path to the Branespace Core source checkout.",
    )
    parser.add_argument(
        "--ruff",
        type=Path,
        help="Ruff executable (default: sibling of the selected Python executable).",
    )
    arguments = parser.parse_args(argv)
    if not arguments.core_root.is_absolute():
        parser.error("--core-root must be absolute")
    if arguments.ruff is not None and not arguments.ruff.is_absolute():
        parser.error("--ruff must be absolute")
    return arguments


def _runtime_is_qualified(
    *,
    version: tuple[int, int],
    isolated: bool,
    dont_write_bytecode: bool,
) -> bool:
    return version == (3, 14) and isolated and dont_write_bytecode


def _require_runtime() -> None:
    if not _runtime_is_qualified(
        version=sys.version_info[:2],
        isolated=bool(sys.flags.isolated),
        dont_write_bytecode=bool(sys.dont_write_bytecode),
    ):
        raise VerificationError("verification requires Python 3.14 with -I -B")


def _resolve_core_root(value: Path) -> Path:
    try:
        resolved = value.resolve(strict=True)
        package = (resolved / "branespace" / "__init__.py").resolve(strict=True)
    except OSError as error:
        raise VerificationError("Core source checkout is unavailable") from error
    if not resolved.is_dir() or package.parent.parent != resolved:
        raise VerificationError("Core source checkout is invalid")
    return resolved


def _resolve_ruff(value: Path | None) -> Path:
    candidate = Path(sys.executable).with_name("ruff") if value is None else value
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as error:
        raise VerificationError("Ruff executable is unavailable") from error
    if not resolved.is_file() or not os.access(resolved, os.X_OK):
        raise VerificationError("Ruff executable is invalid")
    return resolved


def _result_is_qualified(result: Any, *, expected_tests: int) -> bool:
    return (
        type(result.testsRun) is int
        and result.testsRun == expected_tests
        and not result.errors
        and not result.failures
        and not result.unexpectedSuccesses
        and result.wasSuccessful()
    )


def _require_import_origins(core_root: Path) -> None:
    import branespace

    import relevance_local_vector

    try:
        core_origin = Path(branespace.__file__).resolve(strict=True)
        provider_origin = Path(relevance_local_vector.__file__).resolve(strict=True)
    except (OSError, TypeError) as error:
        raise VerificationError("module origin is unavailable") from error
    if core_origin != core_root / "branespace" / "__init__.py":
        raise VerificationError("Core module origin drifted")
    if provider_origin != ROOT / "relevance_local_vector" / "__init__.py":
        raise VerificationError("provider module origin drifted")


def _run_tests(core_root: Path) -> None:
    sys.path[:0] = [str(core_root), str(ROOT), str(ROOT / "tests")]
    _require_import_origins(core_root)
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"),
        pattern="test_*.py",
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not _result_is_qualified(result, expected_tests=EXPECTED_TESTS):
        raise VerificationError("focused test gate failed")


def _run_ruff(ruff: Path) -> None:
    for arguments in (
        ("check", "--no-cache", "."),
        ("format", "--check", "--no-cache", "."),
    ):
        try:
            completed = subprocess.run(
                (str(ruff), *arguments),
                cwd=ROOT,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise VerificationError("Ruff gate could not run") from error
        if completed.returncode != 0:
            raise VerificationError("Ruff gate failed")


def main(argv: list[str] | None = None) -> int:
    try:
        arguments = _parse_args(argv)
        _require_runtime()
        core_root = _resolve_core_root(arguments.core_root)
        ruff = _resolve_ruff(arguments.ruff)
        os.chdir(ROOT)
        _run_tests(core_root)
        _run_ruff(ruff)
    except VerificationError as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
