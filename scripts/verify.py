#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.setdefault("BRANESPACE_REPO", DEFAULT_BRANESPACE_REPO)
    core_repo = Path(env["BRANESPACE_REPO"]).resolve()
    baseline = json.loads(
        (project_root / "acceptance" / "adr123-core-baseline.json").read_text(
            encoding="utf-8"
        )
    )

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
    if commit != baseline["core_commit"]:
        print(
            f"Core commit mismatch: expected {baseline['core_commit']}, got {commit}.",
            file=sys.stderr,
        )
        return 1
    if status:
        print("Core checkout is not fully clean:", file=sys.stderr)
        print(status, file=sys.stderr)
        return 1

    return subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=project_root,
        env=env,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
