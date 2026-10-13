from __future__ import annotations

import json
import unittest
from types import SimpleNamespace

from support import ROOT

from scripts import verify


class VerifyScriptTests(unittest.TestCase):
    def test_runtime_gate_requires_exact_python_isolation(self) -> None:
        self.assertTrue(
            verify._runtime_is_qualified(
                version=(3, 14),
                isolated=True,
                dont_write_bytecode=True,
            )
        )
        for version, isolated, no_bytecode in (
            ((3, 13), True, True),
            ((3, 14), False, True),
            ((3, 14), True, False),
        ):
            with self.subTest(
                version=version,
                isolated=isolated,
                no_bytecode=no_bytecode,
            ):
                self.assertFalse(
                    verify._runtime_is_qualified(
                        version=version,
                        isolated=isolated,
                        dont_write_bytecode=no_bytecode,
                    )
                )

    def test_result_gate_requires_exact_successful_test_count(self) -> None:
        def result(*, count: int = 55, failures: tuple[object, ...] = ()) -> object:
            return SimpleNamespace(
                testsRun=count,
                errors=(),
                failures=failures,
                unexpectedSuccesses=(),
                wasSuccessful=lambda: not failures,
            )

        self.assertTrue(verify._result_is_qualified(result(), expected_tests=55))
        self.assertFalse(verify._result_is_qualified(result(count=54), expected_tests=55))
        self.assertFalse(
            verify._result_is_qualified(
                result(failures=(object(),)),
                expected_tests=55,
            )
        )

    def test_verifier_is_not_part_of_the_runtime_artifact(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        runtime_paths = set(manifest["runtime_artifacts"])
        provider_paths = set(manifest["provider_runtime_artifacts"][0]["artifact_paths"])

        self.assertNotIn("scripts/verify.py", runtime_paths)
        self.assertNotIn("scripts/verify.py", provider_paths)


if __name__ == "__main__":
    unittest.main()
