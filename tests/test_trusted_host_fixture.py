from __future__ import annotations

import concurrent.futures
import hashlib
import importlib.util
import os
import platform
import sys
import tempfile
import threading
import time
import unittest
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "trusted_host"


def load_fixture_module():
    spec = importlib.util.spec_from_file_location(
        "trusted_host_fixture_private", FIXTURE_DIR / "fixture.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


fixture = load_fixture_module()


def _binding(authority_kind="supervised_once", launcher=None):
    authority_scope = (
        "fixture.invalid/supervised-once"
        if authority_kind == "supervised_once"
        else "fixture.invalid/run-session-delegation"
    )
    if launcher is None:
        runtime_path = "/usr/local/libexec/fixture-trusted-host-launcher"
        runtime_sha256 = "0" * 64
        runtime_device = 1
        runtime_inode = 1
    else:
        runtime_path = os.fspath(launcher)
        runtime_sha256 = hashlib.sha256(Path(launcher).read_bytes()).hexdigest()
        runtime_stat = os.lstat(launcher)
        runtime_device = runtime_stat.st_dev
        runtime_inode = runtime_stat.st_ino
    return fixture.FixtureBinding(
        provider="fixture.invalid/trusted-host-provider-a",
        resource="fixture.invalid/ordinary-user-resource",
        contract="fixture.invalid/trusted-host-argv-unfrozen",
        policy="fixture.invalid/ordinary-user-policy-v1",
        authority_scope=authority_scope,
        authority_kind=authority_kind,
        runtime_artifact_path=runtime_path,
        runtime_artifact_sha256=runtime_sha256,
        runtime_artifact_device=runtime_device,
        runtime_artifact_inode=runtime_inode,
    )


def _consume_delegation(delegation, plan, binding) -> str:
    try:
        delegation.consume(plan, binding)
        return "admitted"
    except fixture.AdmissionDenied:
        return "denied"


class TrustedHostFixtureUnitTests(unittest.TestCase):
    def plan(self, **changes):
        values = {
            "executable": "/usr/local/libexec/fixture-observer",
            "argv": ("observe", "literal;$(touch nope)", "", "-option"),
            "cwd": "/srv/fixture/input",
            "origin": "local.cli",
        }
        values.update(changes)
        return fixture.ExecutionPlan(**values)

    def test_exact_platform_guard_fails_closed_on_non_target_host(self) -> None:
        if platform.system() == "Linux" and platform.machine() == "x86_64":
            self.skipTest("This assertion is specific to the non-target dev host")
        with self.assertRaisesRegex(fixture.FixtureUnavailable, "unsupported_platform"):
            fixture.exact_platform_preflight()

    def test_argv_is_canonicalized_as_literal_vector_with_exact_bounds(self) -> None:
        plan = self.plan()
        plan.validate()
        self.assertEqual(
            ("observe", "literal;$(touch nope)", "", "-option"), plan.argv
        )
        with self.assertRaisesRegex(ValueError, "argv_count_exceeded"):
            self.plan(argv=tuple("x" for _ in range(fixture.MAX_ARGV))).validate()
        with self.assertRaisesRegex(ValueError, "argv_bytes_exceeded"):
            self.plan(argv=("x" * fixture.MAX_ARG_BYTES,)).validate()
        with self.assertRaisesRegex(ValueError, "argv_contains_nul"):
            self.plan(argv=("bad\x00arg",)).validate()

    def test_paths_are_absolute_canonical_and_do_not_normalize_authority(self) -> None:
        for path in ("relative", "/tmp/../bin/x", "/tmp//x", "/tmp/x/"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    self.plan(executable=path).validate()
        self.assertTrue(fixture.canonical_path("/", allow_root=True))
        self.assertFalse(fixture.canonical_path("/", allow_root=False))

    def test_host_binding_rejects_request_identity_substitution(self) -> None:
        with self.assertRaisesRegex(fixture.AdmissionDenied, "host_binding_mismatch"):
            _binding().validate(self.plan(provider="fixture.invalid/forged-provider"))

    def test_supervised_approval_is_exact_single_use_and_origin_scoped(self) -> None:
        plan = self.plan()
        binding = _binding()
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 1_000_000_000,
            binding=binding,
        )
        approval.consume(plan, binding)
        with self.assertRaisesRegex(fixture.AdmissionDenied, "already_consumed"):
            approval.consume(plan, binding)

        wrong_origin = self.plan(origin="local.http")
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin="local.cli",
            expires_at_ns=time.time_ns() + 1_000_000_000,
            binding=binding,
        )
        with self.assertRaisesRegex(fixture.AdmissionDenied, "scope_mismatch"):
            approval.consume(wrong_origin, binding)

    def test_concurrent_approval_consumption_has_one_winner(self) -> None:
        plan = self.plan()
        binding = _binding()
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 1_000_000_000,
            binding=binding,
        )

        def attempt() -> str:
            try:
                approval.consume(plan, binding)
                return "admitted"
            except fixture.AdmissionDenied:
                return "denied"

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: attempt(), range(16)))
        self.assertEqual(1, results.count("admitted"))
        self.assertEqual(15, results.count("denied"))

    def test_bounded_delegation_stores_complete_scope_and_consumes_atomically(self) -> None:
        plan = self.plan(authority_scope="fixture.invalid/run-session-delegation")
        binding = _binding("bounded_delegation")
        delegation = fixture.BoundedDelegationAdmission(
            subject="fixture-run-7",
            plan=plan,
            binding=binding,
            expires_at_ns=time.time_ns() + 1_000_000_000,
            operation_limit=3,
        )
        scope = json.loads(delegation.complete_scope_json())
        self.assertEqual("fixture-run-7", scope["subject"])
        self.assertEqual(plan.provider, scope["provider"])
        self.assertEqual(plan.resource, scope["resource"])
        self.assertEqual(plan.digest(), scope["plan_sha256"])
        self.assertEqual(plan.executable, scope["execution_plan"]["executable"])
        self.assertEqual(plan.cwd, scope["execution_plan"]["cwd"])
        self.assertEqual(list(plan.argv), scope["execution_plan"]["argv"])
        self.assertEqual(binding.contract, scope["binding"]["contract"])
        self.assertEqual(
            binding.runtime_artifact_sha256,
            scope["binding"]["runtime_artifact_sha256"],
        )
        self.assertNotIn("concurrency_limit", scope)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            outcomes = list(
                executor.map(
                    lambda _: _consume_delegation(delegation, plan, binding), range(12)
                )
            )
        self.assertEqual(3, outcomes.count("admitted"))
        self.assertEqual(9, outcomes.count("denied"))
        self.assertEqual(0, delegation.remaining)

    def test_delegation_revocation_and_subject_terminalization_fail_closed(self) -> None:
        plan = self.plan(authority_scope="fixture.invalid/run-session-delegation")
        binding = _binding("bounded_delegation")
        revoked = fixture.BoundedDelegationAdmission(
            subject="fixture-run-revoked",
            plan=plan,
            binding=binding,
            expires_at_ns=time.time_ns() + 1_000_000_000,
            operation_limit=1,
        )
        revoked.revoke()
        with self.assertRaisesRegex(fixture.AdmissionDenied, "delegation_revoked"):
            revoked.consume(plan, binding)

        terminal = fixture.BoundedDelegationAdmission(
            subject="fixture-run-terminal",
            plan=plan,
            binding=binding,
            expires_at_ns=time.time_ns() + 1_000_000_000,
            operation_limit=1,
        )
        terminal.terminalize_subject()
        with self.assertRaisesRegex(
            fixture.AdmissionDenied, "delegation_subject_terminal"
        ):
            terminal.consume(plan, binding)

    def test_expired_approval_fails_before_consumption(self) -> None:
        plan = self.plan()
        binding = _binding()
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=100,
            binding=binding,
        )
        with self.assertRaisesRegex(fixture.AdmissionDenied, "approval_expired"):
            approval.consume(plan, binding, now_ns=100)

    def test_contract_claim_is_always_no_containment(self) -> None:
        fields = {
            field.name: field.default
            for field in fixture.dataclasses.fields(fixture.FixtureExecutionResult)
        }
        self.assertNotIn("isolation", fields)
        source = (FIXTURE_DIR / "fixture.py").read_text(encoding="utf-8")
        self.assertIn('containment="none"', source)
        self.assertIn("cleanup_guarantee=False", source)

    def test_durable_fixture_evidence_is_intent_then_terminal_and_byte_free(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = fixture.FixtureEvidenceLedger(Path(directory) / "evidence.sqlite3")
            plan = self.plan()
            binding = _binding()
            operation_id = ledger.record_intent(plan, binding, "a" * 64)
            intent = ledger.read(operation_id)
            self.assertEqual("intent", intent["state"])
            self.assertEqual(plan.digest(), intent["plan_sha256"])
            self.assertNotIn("argv", intent)
            self.assertNotIn("stdout", intent)
            ledger.record_terminal(
                operation_id,
                outcome="completed",
                exit_code=0,
                stdout_observed_bytes=13,
                stderr_observed_bytes=0,
                stdout_complete=True,
                stderr_complete=True,
            )
            terminal = ledger.read(operation_id)
            self.assertEqual("terminal", terminal["state"])
            self.assertEqual("completed", terminal["outcome"])
            with self.assertRaisesRegex(
                RuntimeError, "terminal_identity_or_state_mismatch"
            ):
                ledger.record_terminal(
                    operation_id,
                    outcome="completed",
                    exit_code=0,
                    stdout_observed_bytes=0,
                    stderr_observed_bytes=0,
                    stdout_complete=True,
                    stderr_complete=True,
                )

    def test_launcher_source_has_no_shell_or_path_search_fallback(self) -> None:
        source = (FIXTURE_DIR / "launcher.c").read_text(encoding="utf-8")
        forbidden_calls = ("system(", "popen(", "execvp(", "execvpe(", "execlp(")
        for call in forbidden_calls:
            self.assertNotIn(call, source)
        self.assertIn("SYS_execveat", source)
        self.assertIn("SYS_openat2", source)
        self.assertIn("RESOLVE_NO_SYMLINKS", source)
        self.assertIn("path_revalidation_failed", source)
        self.assertIn("entry_bytes_immutable=0", source)
        self.assertNotIn("entry_bytes=pinned", source)
        fixture_source = (FIXTURE_DIR / "fixture.py").read_text(encoding="utf-8")
        self.assertIn("os.memfd_create", fixture_source)
        self.assertIn("fcntl.F_ADD_SEALS", fixture_source)
        self.assertIn("runtime_artifact_sha256", fixture_source)

    def test_executable_fixture_status_is_no_go_until_target_suite_runs(self) -> None:
        completed = __import__("subprocess").run(
            [sys.executable, str(FIXTURE_DIR / "evidence_status.py")],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, completed.returncode)
        evidence = json.loads(completed.stdout)
        self.assertEqual("NO_GO", evidence["overall"])
        self.assertFalse(evidence["ordinary_user_harness_authorized"])
        self.assertFalse(evidence["administrator_harness_present"])


@unittest.skipUnless(
    platform.system() == "Linux"
    and platform.machine() == "x86_64"
    and Path("/etc/debian_version").exists()
    and Path("/etc/debian_version").read_text(encoding="utf-8").strip() == "13.6"
    and fixture.SENTINEL_PATH.exists(),
    "qualifying Debian 13.6 amd64 disposable VM required; NOT conformance PASS",
)
class TrustedHostDebianIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        fixture.exact_platform_preflight()
        cls.temporary = tempfile.TemporaryDirectory()
        build = Path(cls.temporary.name)
        cls.launcher = build / "launcher"
        cls.observer = build / "observer"
        compiler = os.environ.get("CC", "/usr/bin/cc")
        for source, output in (
            (FIXTURE_DIR / "launcher.c", cls.launcher),
            (FIXTURE_DIR / "observer.c", cls.observer),
        ):
            completed = __import__("subprocess").run(
                [
                    compiler,
                    "-std=c17",
                    "-O2",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-o",
                    os.fspath(output),
                    os.fspath(source),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            if completed.returncode != 0:
                raise AssertionError(completed.stderr)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def execute(self, *argv: str, **changes):
        plan = fixture.ExecutionPlan(
            executable=changes.pop("executable", os.fspath(self.observer)),
            argv=tuple(argv),
            cwd=changes.pop("cwd", self.temporary.name),
            origin=changes.pop("origin", "local.cli"),
            **changes,
        )
        binding = _binding(launcher=self.launcher)
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 5_000_000_000,
            binding=binding,
        )
        ledger = fixture.FixtureEvidenceLedger(
            Path(self.temporary.name) / "evidence.sqlite3"
        )
        return fixture.TrustedHostFixtureHarness(
            self.launcher, ledger, binding
        ).execute(
            plan, approval
        )

    def test_exact_argv_environment_cwd_fds_stdin_and_no_tty(self) -> None:
        result = self.execute("observe", "a;b", "$(false)", "", "-x")
        self.assertEqual("completed", result.outcome)
        text = result.stdout.decode("ascii")
        self.assertIn(f"arg0_hex={os.fspath(self.observer).encode().hex()}", text)
        self.assertIn("arg2_hex=613b62", text)
        self.assertIn("arg3_hex=242866616c736529", text)
        self.assertIn("arg4_hex=", text)
        self.assertIn("env_count=5", text)
        self.assertIn("tty=0,0,0", text)
        self.assertIn("stdin_eof=1", text)
        self.assertIn("open_fd_count=3", text)
        self.assertEqual("none", result.containment)
        self.assertFalse(result.cleanup_guarantee)

    def test_output_limit_and_deadline_are_bounded(self) -> None:
        result = self.execute(
            "flood", "4097", "4097", stdout_limit=4096, stderr_limit=4096
        )
        self.assertEqual("output_limit_exceeded", result.outcome)
        self.assertEqual(4096, len(result.stdout))
        self.assertEqual(4096, len(result.stderr))
        self.assertFalse(result.stdout_complete)
        self.assertFalse(result.stderr_complete)

        result = self.execute(
            "flood",
            "4096",
            "4096",
            stdout_limit=4096,
            stderr_limit=4096,
            response_limit=4096,
        )
        self.assertEqual("response_limit_exceeded", result.outcome)
        self.assertLessEqual(len(result.stdout) + len(result.stderr), 4096)

        result = self.execute("ignore-term", "10000", deadline_seconds=0.1)
        self.assertEqual("deadline_exceeded", result.outcome)
        self.assertTrue(result.direct_child_signal_attempted)

        result = self.execute(
            "close-output-then-sleep", "10000", deadline_seconds=0.1
        )
        self.assertEqual("deadline_exceeded", result.outcome)
        self.assertTrue(result.direct_child_signal_attempted)

    def test_operation_affine_cancellation_is_bounded(self) -> None:
        plan = fixture.ExecutionPlan(
            executable=os.fspath(self.observer),
            argv=("sleep-ms", "10000"),
            cwd=self.temporary.name,
            origin="local.cli",
            deadline_seconds=5.0,
        )
        binding = _binding(launcher=self.launcher)
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 5_000_000_000,
            binding=binding,
        )
        cancel = threading.Event()
        timer = threading.Timer(0.05, cancel.set)
        timer.start()
        try:
            ledger = fixture.FixtureEvidenceLedger(
                Path(self.temporary.name) / "evidence.sqlite3"
            )
            result = fixture.TrustedHostFixtureHarness(
                self.launcher, ledger, binding
            ).execute(plan, approval, cancel=cancel)
        finally:
            timer.cancel()
        self.assertEqual("cancelled", result.outcome)
        self.assertTrue(result.direct_child_signal_attempted)
        self.assertFalse(result.cleanup_guarantee)

    def test_preexisting_cancellation_blocks_authority_consumption_and_spawn(self) -> None:
        plan = fixture.ExecutionPlan(
            executable=os.fspath(self.observer),
            argv=("observe",),
            cwd=self.temporary.name,
            origin="local.cli",
        )
        binding = _binding(launcher=self.launcher)
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 5_000_000_000,
            binding=binding,
        )
        cancel = threading.Event()
        cancel.set()
        ledger = fixture.FixtureEvidenceLedger(
            Path(self.temporary.name) / "evidence.sqlite3"
        )
        with self.assertRaisesRegex(
            fixture.AdmissionDenied, "cancelled_before_admission"
        ):
            fixture.TrustedHostFixtureHarness(
                self.launcher, ledger, binding
            ).execute(plan, approval, cancel=cancel)
        approval.consume(plan, binding)

    def test_execveat_failure_after_acceptance_is_provider_rejection(self) -> None:
        non_executable = Path(self.temporary.name) / "non-executable-elf"
        non_executable.write_bytes(self.observer.read_bytes())
        non_executable.chmod(0o644)
        result = self.execute(
            "observe", executable=os.fspath(non_executable)
        )
        self.assertEqual("provider_rejected", result.outcome)
        self.assertIn("ERROR code=execveat_failed", result.provenance["launcher_receipt"])

    def test_pre_exec_path_replacement_is_rejected(self) -> None:
        replacement = Path(self.temporary.name) / "replacement-target"
        replacement_stage = Path(self.temporary.name) / "replacement-stage"
        for path in (replacement, replacement_stage):
            path.write_bytes(self.observer.read_bytes())
            path.chmod(0o755)

        plan = fixture.ExecutionPlan(
            executable=os.fspath(replacement),
            argv=("observe",),
            cwd=self.temporary.name,
            origin="local.cli",
        )
        binding = _binding(launcher=self.launcher)
        approval = fixture.SupervisedOnceAdmission(
            plan_digest=plan.digest(),
            origin=plan.origin,
            expires_at_ns=time.time_ns() + 5_000_000_000,
            binding=binding,
        )

        ledger = fixture.FixtureEvidenceLedger(
            Path(self.temporary.name) / "evidence.sqlite3"
        )
        result = fixture.TrustedHostFixtureHarness(
            self.launcher, ledger, binding
        ).execute(
            plan, approval, pre_exec_replace_with=replacement_stage
        )
        self.assertEqual("provider_rejected", result.outcome)
        self.assertNotEqual(0, result.exit_code)
        self.assertEqual(b"", result.stdout)

    def test_cwd_is_not_a_containment_boundary(self) -> None:
        with tempfile.TemporaryDirectory(
            prefix="trusted-host-outside-", dir=Path(self.temporary.name).parent
        ) as outside_directory:
            outside = Path(outside_directory) / "marker"
            outside.write_bytes(b"ambient-access-observed")
            result = self.execute("read-path", os.fspath(outside))
        self.assertEqual(b"ambient-access-observed", result.stdout)
        self.assertEqual("none", result.provenance["containment"])


if __name__ == "__main__":
    unittest.main()
