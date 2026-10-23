"""Load the selected local verifier for focused conformance tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VERIFY_PATH = PROJECT_ROOT / "scripts" / "verify.py"


def load_verify_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "local_computer_provider_verify",
        VERIFY_PATH,
    )
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load provider verification module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
