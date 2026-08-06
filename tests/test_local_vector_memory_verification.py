from __future__ import annotations

import ast
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fnmatch import fnmatch
from pathlib import Path
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
_VERIFY_PATH = _ROOT / "scripts" / "verify.py"
_SPEC = importlib.util.spec_from_file_location(
    "memory_release_verification", _VERIFY_PATH
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("could not load Memory verification module")
verification = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(verification)

_FROZEN_ADR121_SHA256 = (
    "6eae059b22788366052a1d4c0243491ddde6971dc7b870fa8369b24ed15bc0a7"
)
_FROZEN_ADR121_CORE_COMMIT = "aa10c5d3e82f9c416affa5cc2777d14c63511bd7"


class LocalVectorMemoryVerificationTests(unittest.TestCase):
    def test_frozen_adr121_baseline_is_byte_exact(self) -> None:
        path = _ROOT / "acceptance" / "adr121-core-baseline.json"
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(), _FROZEN_ADR121_SHA256
        )
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8"))["core_commit"],
            _FROZEN_ADR121_CORE_COMMIT,
        )

    def test_historical_gate_a_is_outside_production_discovery(self) -> None:
        historical_test = (
            _ROOT / "historical_tests" / "test_memory_gate_a_external_acceptance.py"
        )
        self.assertTrue(historical_test.is_file())
        self.assertFalse((_ROOT / "tests" / historical_test.name).exists())
        tree = ast.parse(historical_test.read_text(encoding="utf-8"))
        historical_methods = tuple(
            node.name
            for item in tree.body
            if isinstance(item, ast.ClassDef)
            and item.name == "MemoryGateAExternalAcceptanceTests"
            for node in item.body
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
        self.assertEqual(len(historical_methods), 4)
        discovered = tuple((_ROOT / "tests").glob("test_*.py"))
        self.assertTrue(discovered)
        self.assertTrue(
            all(
                fnmatch(path.name, verification._PRODUCTION_TEST_PATTERN)
                for path in discovered
            )
        )

    def test_release_verifier_requires_separate_frozen_baseline(self) -> None:
        self.assertNotEqual(
            verification._RELEASE_BASELINE_PATH,
            verification._FROZEN_ADR121_BASELINE_PATH,
        )
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "production-core-baseline.json"
            stderr = io.StringIO()
            with (
                patch.object(verification, "_RELEASE_BASELINE_PATH", missing),
                redirect_stderr(stderr),
            ):
                self.assertEqual(verification.main(), 1)
        self.assertIn("production release baseline is not frozen", stderr.getvalue())
        self.assertIn("cannot substitute", stderr.getvalue())

    def test_candidate_mode_is_unpinned_and_never_reads_release_baseline(self) -> None:
        core_commit = "1" * 40
        artifact_evidence = {
            "plugin_id": "ai.branespace.memory.local_vector",
            "plugin_version": "0.2.1",
            "manifest_contract_digest": "sha256:" + ("2" * 64),
            "runtime_artifact_revision": "sha256:" + ("3" * 64),
            "migration_checksums": {},
            "contract_digests": {},
        }
        stdout = io.StringIO()
        with (
            patch.object(verification, "_core_root", return_value=Path("/candidate")),
            patch.object(
                verification,
                "_core_head",
                side_effect=(core_commit, core_commit),
            ),
            patch.object(
                verification,
                "_artifact_evidence",
                return_value=artifact_evidence,
            ),
            patch.object(verification, "_run_tests"),
            patch.object(verification, "_core_status", return_value=b" M candidate"),
            patch.object(
                verification,
                "_release_baseline",
                side_effect=AssertionError("candidate read release baseline"),
            ),
            redirect_stdout(stdout),
        ):
            self.assertEqual(verification.candidate_main(), 0)
        lines = stdout.getvalue().splitlines()
        self.assertIn("NON-RELEASE", lines[0])
        evidence = json.loads(lines[1])
        self.assertEqual(evidence["verification_tier"], "candidate_unpinned")
        self.assertEqual(evidence["core_status"], "dirty_unpinned")
        self.assertNotIn("adr", evidence)

    def test_candidate_evidence_is_rejected_as_release_baseline(self) -> None:
        candidate = {
            "adr": "ADR-121",
            "verification_tier": "candidate_unpinned",
            "core_commit": "1" * 40,
            "core_status": "clean_including_untracked",
            "plugin_id": "ai.branespace.memory.local_vector",
            "plugin_version": "0.2.1",
            "manifest_contract_digest": "sha256:" + ("2" * 64),
            "runtime_artifact_revision": "sha256:" + ("3" * 64),
            "migration_checksums": {
                "migrations/001_memory.sql": "4" * 64,
                "migrations/002_revectorization_invariants.sql": "5" * 64,
            },
            "contract_digests": {
                contract_id: "sha256:" + ("6" * 64)
                for contract_id in verification._CONTRACT_STEWARDS
            },
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "candidate.json"
            path.write_text(json.dumps(candidate), encoding="utf-8")
            with patch.object(verification, "_RELEASE_BASELINE_PATH", path):
                with self.assertRaisesRegex(
                    verification.VerificationError,
                    "release baseline tier is invalid",
                ):
                    verification._release_baseline()


if __name__ == "__main__":
    unittest.main()
