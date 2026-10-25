#!/usr/bin/env python3
"""Run the focused, source-level Shumbark Studio 3D verification gate."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TESTS = 18


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ruff", default="ruff", help="Ruff executable to use (default: ruff from PATH)."
    )
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 14):
        print("Shumbark Studio 3D verification requires Python 3.14.", file=sys.stderr)
        return 2
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        print("Run the verifier with Python -I -B.", file=sys.stderr)
        return 2
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    generated = subprocess.run(
        (sys.executable, "-I", "-B", "scripts/build_manifest.py", "--check"),
        cwd=ROOT,
        check=False,
        timeout=30,
    )
    if generated.returncode != 0:
        print("plugin.json differs from scripts/build_manifest.py output.", file=sys.stderr)
        return 1
    suite = unittest.defaultTestLoader.discover(
        "tests", pattern="test_*.py", top_level_dir=str(ROOT)
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.testsRun != EXPECTED_TESTS:
        print(f"Expected {EXPECTED_TESTS} tests, discovered {result.testsRun}.", file=sys.stderr)
        return 1
    if not result.wasSuccessful():
        return 1
    if result.skipped:
        print(
            "Note: the Core validator test was skipped (no Core checkout found).", file=sys.stderr
        )
    for command in (
        (args.ruff, "check", "--no-cache", "."),
        (args.ruff, "format", "--check", "--no-cache", "."),
    ):
        completed = subprocess.run(command, cwd=ROOT, check=False, timeout=60)
        if completed.returncode != 0:
            return completed.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
