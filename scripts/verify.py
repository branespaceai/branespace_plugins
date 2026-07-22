#!/usr/bin/env python3
"""Verify the source-staged macOS provider and historical fixture evidence.

This developer entrypoint verifies source declarations only.  It does not
invoke a computer resource or make the staged provider execution-ready.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path


DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"
PIN_PATTERN = re.compile(r"^commit:\s*([0-9a-f]{40})\s*$", re.MULTILINE)


def _run_git(core_repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=core_repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    pin_text = (project_root / "CORE_PIN").read_text(encoding="utf-8")
    match = PIN_PATTERN.search(pin_text)
    if match is None:
        print("CORE_PIN does not contain one exact commit.", file=sys.stderr)
        return 1

    core_repo = Path(
        os.environ.get("BRANESPACE_REPO", DEFAULT_BRANESPACE_REPO)
    ).resolve()
    try:
        actual_commit = _run_git(core_repo, "rev-parse", "HEAD")
        core_status = _run_git(
            core_repo,
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Unable to verify the read-only Core checkout: {exc}", file=sys.stderr)
        return 1

    expected_commit = match.group(1)
    if actual_commit != expected_commit:
        print(
            f"Core commit mismatch: expected {expected_commit}, got {actual_commit}.",
            file=sys.stderr,
        )
        return 1
    if core_status:
        print("Core checkout is not fully clean:", file=sys.stderr)
        print(core_status, file=sys.stderr)
        return 1

    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=project_root,
        check=False,
    )
    if result.returncode == 0:
        print(
            "Source-stage and historical fixture verification passed; the "
            "macOS provider has no handler, and this is not execution "
            "readiness or a conformance PASS."
        )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
