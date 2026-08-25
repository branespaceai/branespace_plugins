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
    def test_verifier_custody_and_exact_owned_suite_fence(self) -> None:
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
        self.assertEqual(verify.EXPECTED_TEST_COUNT, 58)

        def execute_test_result_fence(tests_run: int) -> None:
            result = mock.Mock(testsRun=tests_run)
            result.wasSuccessful.return_value = True
            counts = {
                "core_modules": 1,
                "errors": 0,
                "expected_failures": 0,
                "failures": 0,
                "skipped": 0,
                "tests_run": tests_run,
                "unexpected_successes": 0,
            }
            exec(
                verify.TEST_RESULT_FENCE,
                {
                    "counts": counts,
                    "expected_test_count": verify.EXPECTED_TEST_COUNT,
                    "result": result,
                },
            )

        execute_test_result_fence(58)
        for drifted_count in (57, 59):
            with (
                self.subTest(drifted_count=drifted_count),
                self.assertRaises(SystemExit),
            ):
                execute_test_result_fence(drifted_count)


if __name__ == "__main__":
    unittest.main()
