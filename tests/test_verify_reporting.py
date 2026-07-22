from __future__ import annotations

import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = PROJECT_ROOT / "scripts" / "verify.py"


def load_verify_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "local_computer_provider_verify",
        VERIFY_PATH,
    )
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load provider verification module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VerifyReportingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.verify = load_verify_module()

    def eligible(
        self,
        *,
        platform: str = "darwin",
        os_name: str = "posix",
        uid: int = 501,
        euid: int = 501,
        gid: int = 20,
        egid: int = 20,
        disposition=None,
        compiler: str | None = "/usr/bin/cc",
    ) -> bool:
        disposition = self.verify.signal.SIG_DFL if disposition is None else disposition
        with (
            patch.object(self.verify.sys, "platform", platform),
            patch.object(self.verify.os, "name", os_name),
            patch.object(self.verify.os, "getuid", return_value=uid),
            patch.object(self.verify.os, "geteuid", return_value=euid),
            patch.object(self.verify.os, "getgid", return_value=gid),
            patch.object(self.verify.os, "getegid", return_value=egid),
            patch.object(
                self.verify.signal,
                "getsignal",
                return_value=disposition,
            ),
            patch.object(self.verify.shutil, "which", return_value=compiler),
        ):
            return self.verify._native_evidence_eligible()

    def test_native_evidence_eligibility_matches_every_native_gate(self) -> None:
        self.assertTrue(self.eligible())
        rejected = (
            {"platform": "linux"},
            {"os_name": "nt"},
            {"uid": 0, "euid": 0},
            {"euid": 502},
            {"egid": 21},
            {"disposition": object()},
            {"compiler": None},
        )
        for kwargs in rejected:
            with self.subTest(kwargs=kwargs):
                self.assertFalse(self.eligible(**kwargs))

        with (
            patch.object(self.verify.sys, "platform", "darwin"),
            patch.object(self.verify.os, "name", "posix"),
            patch.object(
                self.verify.os,
                "getuid",
                side_effect=AttributeError("unavailable"),
            ),
        ):
            self.assertFalse(self.verify._native_evidence_eligible())

    def test_dedicated_native_suite_rejects_a_missing_test_set(self) -> None:
        stderr = io.StringIO()
        with (
            patch.object(
                self.verify.unittest.defaultTestLoader,
                "discover",
                return_value=unittest.TestSuite(),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            established = self.verify._run_dedicated_native_evidence_suite(PROJECT_ROOT)
        self.assertFalse(established)
        self.assertIn("exact expected test set", stderr.getvalue())

    def test_success_reporting_requires_dedicated_native_pass(self) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")

        outputs: dict[bool, str] = {}
        for eligible in (True, False):
            stdout = io.StringIO()
            with (
                patch.object(
                    self.verify,
                    "_run_git",
                    side_effect=(pin_matches[0], ""),
                ),
                patch.object(
                    self.verify.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0),
                ),
                patch.object(
                    self.verify,
                    "_native_evidence_eligible",
                    return_value=eligible,
                ),
                patch.object(
                    self.verify,
                    "_run_dedicated_native_evidence_suite",
                    return_value=True,
                ) as dedicated,
                contextlib.redirect_stdout(stdout),
            ):
                self.assertEqual(0, self.verify.main())
            outputs[eligible] = stdout.getvalue()
            self.assertEqual(1 if eligible else 0, dedicated.call_count)

        self.assertIn("native mechanics", outputs[True])
        self.assertNotIn("not established", outputs[True])
        self.assertIn("native macOS evidence was not established", outputs[False])
        self.assertNotIn("native mechanics", outputs[False])

    def test_eligible_host_fails_if_dedicated_native_suite_does_not_pass(
        self,
    ) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")
        stdout = io.StringIO()
        with (
            patch.object(
                self.verify,
                "_run_git",
                side_effect=(pin_matches[0], ""),
            ),
            patch.object(
                self.verify.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0),
            ),
            patch.object(
                self.verify,
                "_native_evidence_eligible",
                return_value=True,
            ),
            patch.object(
                self.verify,
                "_run_dedicated_native_evidence_suite",
                return_value=False,
            ),
            contextlib.redirect_stdout(stdout),
        ):
            self.assertEqual(1, self.verify.main())
        self.assertEqual("", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
