from __future__ import annotations

import dataclasses
import os
import signal
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORE_REPO = "/Users/ivansivak/dev/projects/branespace"
CORE_REPO = Path(os.environ.get("BRANESPACE_REPO", DEFAULT_CORE_REPO)).resolve()
PLUGIN_IMPORT_ROOT = PROJECT_ROOT / "plugins" / "provider.computer.local_macos"
EXECUTION_SOURCE = (
    PLUGIN_IMPORT_ROOT / "branespace_computer_local_macos" / "execution.py"
)


def import_private_executor():
    for path in (CORE_REPO, PLUGIN_IMPORT_ROOT):
        resolved = os.fspath(path)
        if resolved not in sys.path:
            sys.path.insert(0, resolved)
    from branespace_computer_local_macos import execution

    return execution


class MacOSPrivateExecutorUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.execution = import_private_executor()
        from branespace.kernel.domain.computer_resources import (
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
            ComputerExecutionRequest,
        )

        cls.contract_id = COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID
        cls.request_type = ComputerExecutionRequest

    def request(self):
        return self.request_type.from_payload(
            {
                "schema_version": 1,
                "executable": "/definitely/missing/private-executor-test",
                "arguments": [],
                "cwd": "/tmp",
            },
            contract_id=self.contract_id,
        )

    def policy(self, *, expired: bool = False):
        deadline = time.monotonic_ns() + (-1 if expired else 5_000_000_000)
        return self.execution._MacOSExecutionPolicy(
            deadline_monotonic_ns=deadline,
        )

    def test_policy_is_closed_bounded_and_requires_a_finite_deadline(self) -> None:
        policy = self.policy()
        self.assertEqual(786_432, policy.stdout_limit_bytes)
        self.assertEqual(786_432, policy.stderr_limit_bytes)
        self.assertGreater(policy.cleanup_grace_ns, policy.termination_grace_ns)

        invalid = (
            {"deadline_monotonic_ns": 0},
            {"deadline_monotonic_ns": True},
            {"deadline_monotonic_ns": 1, "stdout_limit_bytes": 786_433},
            {"deadline_monotonic_ns": 1, "stderr_limit_bytes": 0},
            {
                "deadline_monotonic_ns": 1,
                "termination_grace_ns": 10,
                "cleanup_grace_ns": 10,
            },
            {
                "deadline_monotonic_ns": 1,
                "termination_grace_ns": 5_000_000_001,
                "cleanup_grace_ns": 6_000_000_000,
            },
            {"deadline_monotonic_ns": 1, "cleanup_grace_ns": 30_000_000_001},
            {"deadline_monotonic_ns": 1, "selector_quantum_ns": 100_000_001},
            {"deadline_monotonic_ns": 1, "read_chunk_bytes": 65_537},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.execution._MacOSExecutionPolicy(**kwargs)

    def test_prelaunch_cancellation_and_deadline_never_call_spawn(self) -> None:
        calls: list[object] = []

        def forbidden_spawn(spec):
            calls.append(spec)
            raise AssertionError("spawn must not be called")

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=forbidden_spawn,
        )
        with patch.object(self.execution, "_require_execution_host"):
            cancelled = self.execution.execute(
                self.request(),
                policy=self.policy(),
                cancellation_requested=lambda: True,
                _operations=operations,
            )
            expired = self.execution.execute(
                self.request(),
                policy=self.policy(expired=True),
                cancellation_requested=lambda: False,
                _operations=operations,
            )

        self.assertEqual([], calls)
        self.assertEqual("cancelled", cancelled.outcome)
        self.assertEqual("deadline_exceeded", expired.outcome)
        for response in (cancelled, expired):
            self.assertEqual(
                frozenset(("schema_version", "outcome")),
                frozenset(response.payload),
            )

    def test_one_definitive_spawn_failure_maps_to_streamless_launch_failed(
        self,
    ) -> None:
        calls: list[object] = []

        def fail_once(spec):
            calls.append(spec)
            raise self.execution._DefinitiveLaunchFailure

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=fail_once,
        )
        with patch.object(self.execution, "_require_execution_host"):
            response = self.execution.execute(
                self.request(),
                policy=self.policy(),
                cancellation_requested=lambda: False,
                _operations=operations,
            )

        self.assertEqual(1, len(calls))
        self.assertEqual("launch_failed", response.outcome)
        self.assertEqual(
            frozenset(("schema_version", "outcome")),
            frozenset(response.payload),
        )

    def test_uncertain_spawn_and_invalid_cancellation_are_sanitized(self) -> None:
        secret = "never-expose-this-provider-secret"

        def uncertain_spawn(_spec):
            try:
                raise OSError(secret)
            except OSError as exc:
                raise self.execution._UncertainLaunchFailure(None) from exc

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=uncertain_spawn,
        )
        with patch.object(self.execution, "_require_execution_host"):
            with self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as uncertain:
                self.execution.execute(
                    self.request(),
                    policy=self.policy(),
                    cancellation_requested=lambda: False,
                    _operations=operations,
                )
            with self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as invalid_probe:
                self.execution.execute(
                    self.request(),
                    policy=self.policy(),
                    cancellation_requested=lambda: 1,
                    _operations=operations,
                )

        self.assertEqual("spawn_uncertain", uncertain.exception.code)
        self.assertEqual("cancellation_probe_invalid", invalid_probe.exception.code)
        self.assertEqual(
            "local macOS execution outcome is unknown",
            str(uncertain.exception),
        )
        self.assertNotIn(secret, str(uncertain.exception))
        self.assertIsNone(uncertain.exception.__cause__)
        self.assertIsNone(uncertain.exception.__context__)
        self.assertIsNone(invalid_probe.exception.__cause__)
        self.assertIsNone(invalid_probe.exception.__context__)

    def test_signal_failure_requires_observed_direct_termination(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None)

        def denied_signal(_pid: int, _signal_number: int) -> None:
            raise PermissionError("private signal detail")

        unobserved_operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            killpg=denied_signal,
            waitid=lambda _idtype, _pid, _flags: None,
        )
        unobserved_custody = self.execution._ProcessCustody(process=process)
        with self.assertRaises(
            self.execution.LocalMacOSExecutionOutcomeUnknownError
        ) as raised:
            self.execution._signal_group(
                unobserved_custody,
                signal.SIGTERM,
                operations=unobserved_operations,
            )
        self.assertEqual("group_signal_uncertain", raised.exception.code)

        observed_operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            killpg=denied_signal,
            waitid=lambda _idtype, pid, _flags: SimpleNamespace(
                si_pid=pid,
                si_code=os.CLD_EXITED,
                si_status=0,
            ),
        )
        observed_custody = self.execution._ProcessCustody(process=process)
        self.execution._signal_group(
            observed_custody,
            signal.SIGTERM,
            operations=observed_operations,
        )
        self.assertEqual(
            {"kind": "exit_code", "code": 0},
            observed_custody.termination,
        )

    def test_busy_slot_is_a_fixed_host_failure_and_does_not_spawn(self) -> None:
        calls: list[object] = []
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=lambda spec: calls.append(spec),
        )
        acquired = self.execution._CONCURRENCY_SLOT.acquire(blocking=False)
        self.assertTrue(acquired)
        try:
            with (
                patch.object(self.execution, "_require_execution_host"),
                self.assertRaises(
                    self.execution.LocalMacOSExecutionBusyError
                ) as raised,
            ):
                self.execution.execute(
                    self.request(),
                    policy=self.policy(),
                    cancellation_requested=lambda: False,
                    _operations=operations,
                )
        finally:
            self.execution._CONCURRENCY_SLOT.release()
        self.assertEqual([], calls)
        self.assertEqual(
            "local macOS execution provider is busy", str(raised.exception)
        )

    def test_source_has_one_exact_spawn_and_no_forbidden_execution_shortcuts(
        self,
    ) -> None:
        source = EXECUTION_SOURCE.read_text(encoding="utf-8")
        self.assertEqual(1, source.count("subprocess.Popen.__new__("))
        self.assertEqual(1, source.count("subprocess.Popen.__init__("))
        self.assertNotIn("subprocess.Popen(", source)
        for forbidden in (
            "communicate(",
            ".poll(",
            ".wait(",
            "subprocess.run(",
            "os.system(",
            "shell=True",
            "shlex",
            "execvp",
            "execvpe",
            'outcome_unknown"',
            "handler=",
            "agentic_engine",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_runtime_does_not_import_or_register_the_private_executor(self) -> None:
        package_root = PLUGIN_IMPORT_ROOT / "branespace_computer_local_macos"
        for module_name in ("__init__.py", "runtime.py"):
            with self.subTest(module_name=module_name):
                source = (package_root / module_name).read_text(encoding="utf-8")
                self.assertNotIn("execution", source)
                self.assertNotIn("handler=", source)


if __name__ == "__main__":
    unittest.main()
