#!/usr/bin/env python3
"""Run the focused, source-level verification of the Home Assistant plugin.

R&D evidence only, not release qualification. It checks that plugin.json is
the generator's output, runs every unit test against the fake Home Assistant
on loopback (never a real instance) and runs Ruff. The tile has its own
Node checks: cd ui && npm ci && npm test && npm run build:check.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TESTS = 78


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ruff", default="ruff", help="Ruff executable (default: ruff from PATH).")
    arguments = parser.parse_args()
    if sys.version_info[:2] != (3, 14):
        print("This verification requires Python 3.14 (Core's .venv).", file=sys.stderr)
        return 2
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        print("Run the verifier with python -I -B.", file=sys.stderr)
        return 2
    core = os.environ.get("BRANESPACE_CORE_ROOT") or os.environ.get("BRANESPACE_CORE")
    if not core or not (Path(core) / ".venv" / "bin" / "python").is_file():
        print("Set BRANESPACE_CORE to a Core checkout with a .venv.", file=sys.stderr)
        return 2
    os.environ.setdefault("BRANESPACE_CORE_ROOT", core)
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    generated = subprocess.run(
        (sys.executable, "-I", "-B", "scripts/build_manifest.py", "--check"),
        cwd=ROOT,
        check=False,
        timeout=60,
    )
    if generated.returncode != 0:
        print("plugin.json differs from scripts/build_manifest.py output.", file=sys.stderr)
        return 1
    suite = unittest.defaultTestLoader.discover(
        "tests", pattern="test_*.py", top_level_dir=str(ROOT)
    )
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    for test, reason in result.skipped:
        print(f"skipped: {test.id()}: {reason}", file=sys.stderr)
    if result.testsRun != EXPECTED_TESTS:
        print(f"Expected {EXPECTED_TESTS} tests, discovered {result.testsRun}.", file=sys.stderr)
        return 1
    if not result.wasSuccessful():
        return 1
    for command in (
        (arguments.ruff, "check", "--no-cache", "."),
        (arguments.ruff, "format", "--check", "--no-cache", "."),
    ):
        completed = subprocess.run(command, cwd=ROOT, check=False, timeout=60)
        if completed.returncode != 0:
            return completed.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
