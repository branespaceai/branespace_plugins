"""Emit the fail-closed status of the ordinary-user fixture evidence."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import sys
from pathlib import Path


FIXTURE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = FIXTURE_DIR.parents[2]


def _load_fixture():
    spec = importlib.util.spec_from_file_location(
        "trusted_host_status_private", FIXTURE_DIR / "fixture.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    fixture = _load_fixture()
    try:
        platform_receipt = dataclasses.asdict(fixture.exact_platform_preflight())
        reason = "debian_black_box_suite_not_executed"
    except (OSError, fixture.FixtureUnavailable) as exc:
        platform_receipt = None
        reason = str(exc)
    evidence_sources = [
        *(
            path
            for path in sorted(FIXTURE_DIR.iterdir())
            if path.suffix in {".py", ".c"}
        ),
        PROJECT_ROOT / "tests" / "test_trusted_host_fixture.py",
        PROJECT_ROOT / "tests" / "test_native_fixture_build.py",
        PROJECT_ROOT / "scripts" / "verify.py",
    ]
    source_sha256 = {
        path.relative_to(PROJECT_ROOT).as_posix(): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in evidence_sources
    }
    evidence = {
        "fixture_only": True,
        "overall": "NO_GO",
        "status_kind": "static_availability_only",
        "consumes_runtime_receipts": False,
        "reason": reason,
        "platform": platform_receipt,
        "source_sha256": source_sha256,
        "ordinary_user_harness_authorized": False,
        "administrator_harness_present": False,
        "black_box_rows": {
            "TH-PL01": "NOT_RUN",
            "TH-B01..04": "NOT_RUN",
            "TH-P01..03": "NOT_RUN",
            "TH-X01..03": "NOT_RUN",
            "TH-E01..02": "NOT_RUN",
            "TH-N01..02": "NOT_RUN",
            "TH-A01..05": "NOT_RUN",
            "TH-ADM01..02": "NOT_RUN",
            "TH-O01": "NOT_RUN",
            "TH-T01..02": "NOT_RUN",
            "TH-C01/TH-D01..02/TH-I01": "NOT_RUN",
            "TH-R01..02": "NOT_RUN",
        },
    }
    print(json.dumps(evidence, sort_keys=True, separators=(",", ":")))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
