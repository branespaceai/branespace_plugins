#!/usr/bin/env python3
"""Run explicitly unpinned Local Vector Memory candidate verification."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import candidate_main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(candidate_main())
