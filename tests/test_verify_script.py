from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

PROVIDER_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = PROVIDER_ROOT / "scripts" / "verify.py"


def _load_verify_module() -> ModuleType:
    module_name = "provider_openai_verify_test_target"
    spec = importlib.util.spec_from_file_location(module_name, VERIFY_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("could not load provider verifier")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class VerifyScriptTests(unittest.TestCase):
    def test_ruff_resolution_preserves_invoked_virtual_environment_path(self) -> None:
        verify = _load_verify_module()
        original_executable = Path(sys.executable).resolve(strict=True)
        with tempfile.TemporaryDirectory() as temporary_directory:
            prefix = Path(temporary_directory) / "candidate-venv"
            binaries = prefix / "bin"
            binaries.mkdir(parents=True)
            invoked_python = binaries / "python"
            invoked_python.symlink_to(original_executable)
            expected_ruff = binaries / "ruff"
            expected_ruff.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            expected_ruff.chmod(0o755)

            with (
                mock.patch.object(sys, "executable", str(invoked_python)),
                mock.patch.object(sys, "prefix", str(prefix)),
            ):
                selected = verify.ruff_executable()

        self.assertEqual(selected, expected_ruff.resolve(strict=False))
        self.assertTrue(os.path.isabs(selected))


if __name__ == "__main__":
    unittest.main()
