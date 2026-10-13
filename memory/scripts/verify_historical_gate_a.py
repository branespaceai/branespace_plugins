#!/usr/bin/env python3
"""Run the frozen Memory Gate-A feasibility tier explicitly."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    environment = {
        "BRANESPACE_CORE_ROOT": os.environ.get("BRANESPACE_CORE_ROOT", ""),
        "PATH": os.environ.get("PATH", ""),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    completed = subprocess.run(
        (
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "discover",
            "-s",
            "historical_tests",
            "-p",
            "test_memory_gate_a_external_acceptance.py",
            "-v",
        ),
        cwd=_ROOT,
        env=environment,
        check=False,
        timeout=120,
    )
    if completed.returncode != 0:
        sys.stderr.write("Frozen Memory Gate-A feasibility verification failed.\n")
        return 1
    sys.stdout.write(
        "Frozen Memory Gate-A feasibility verification passed; "
        "this is not production or release evidence.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
