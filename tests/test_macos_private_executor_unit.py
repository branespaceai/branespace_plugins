from __future__ import annotations

import dataclasses
import errno
import os
import signal
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, sentinel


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
        from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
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

    def test_exact_handler_adapts_only_the_host_sealed_context(self) -> None:
        from branespace.kernel.domain.computer.resources.computer_execution_provider_context import (
            ComputerExecutionProviderContextUnavailableError,
            seal_computer_execution_provider_context,
        )
        from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
            COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
            ComputerExecutionLimits,
        )

        limits = ComputerExecutionLimits(
            schema_id=COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
            deadline_milliseconds=120_000,
            stdout_bytes=123_456,
            stderr_bytes=234_567,
            argument_count=128,
            argument_bytes=8_192,
            aggregate_argument_bytes=65_536,
            command_line_limit=None,
            command_line_unit="none",
            concurrency=1,
        )
        control = seal_computer_execution_provider_context(
            operation_id="00000000-0000-4000-8000-000000000001",
            observed_monotonic_ns=1_000,
            deadline_monotonic_ns=5_000_000,
            limits=limits,
        )
        request = self.request()

        with (
            control as context,
            patch.object(
                self.execution,
                "execute",
                return_value=sentinel.response,
            ) as invoke,
        ):
            result = self.execution.handle(request, context)
            cancellation_probe = invoke.call_args.kwargs["cancellation_requested"]
            self.assertFalse(cancellation_probe())

        self.assertIs(sentinel.response, result)
        invoke.assert_called_once()
        self.assertIs(request, invoke.call_args.args[0])
        policy = invoke.call_args.kwargs["policy"]
        self.assertEqual(5_000_000, policy.deadline_monotonic_ns)
        self.assertEqual(123_456, policy.stdout_limit_bytes)
        self.assertEqual(234_567, policy.stderr_limit_bytes)
        with self.assertRaises(ComputerExecutionProviderContextUnavailableError):
            cancellation_probe()

        with patch.object(self.execution, "execute") as forbidden:
            with self.assertRaises(TypeError):
                self.execution.handle(object(), object())
        forbidden.assert_not_called()

    def test_prelaunch_cancellation_and_deadline_never_call_spawn(self) -> None:
        calls: list[object] = []

        def forbidden_spawn(spec, _policy, _cancellation_requested):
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

    def test_execution_rechecks_exact_popen_launcher_before_spawn(self) -> None:
        calls: list[object] = []
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=lambda spec, _policy, _cancel: calls.append(spec),
        )
        with (
            patch.object(self.execution, "_require_supported_host"),
            patch.object(
                self.execution,
                "_qualified_popen_launch_implementation",
                return_value=False,
            ),
            self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as raised,
        ):
            self.execution.execute(
                self.request(),
                policy=self.policy(),
                cancellation_requested=lambda: False,
                _operations=operations,
            )

        self.assertEqual("launch_implementation_unqualified", raised.exception.code)
        self.assertEqual([], calls)

    def test_one_definitive_spawn_failure_maps_to_streamless_launch_failed(
        self,
    ) -> None:
        calls: list[object] = []

        def fail_once(spec, _policy, _cancellation_requested):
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

        def uncertain_spawn(_spec, _policy, _cancellation_requested):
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

    def test_echild_and_impossible_wait_identity_mark_exact_custody_lost(
        self,
    ) -> None:
        process = SimpleNamespace(pid=12345, returncode=None)

        class RawEchild(OSError):
            pass

        def child_process_error(_idtype: int, _pid: int, _flags: int):
            raise ChildProcessError(errno.ECHILD, "private custody detail")

        def raw_echild(_idtype: int, _pid: int, _flags: int):
            raise RawEchild(errno.ECHILD, "private raw custody detail")

        cases = (
            child_process_error,
            raw_echild,
            lambda _idtype, _pid, _flags: SimpleNamespace(
                si_pid=54321,
                si_code=os.CLD_EXITED,
                si_status=0,
            ),
        )
        for waitid in cases:
            custody = self.execution._ProcessCustody(process=process)
            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                waitid=waitid,
            )
            with (
                self.subTest(waitid=waitid),
                self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised,
            ):
                self.execution._observe_direct_termination(
                    custody,
                    operations=operations,
                )
            self.assertEqual("child_custody_lost", raised.exception.code)
            self.assertTrue(custody.custody_lost)
            self.assertTrue(custody.group_signalling_closed)
            self.assertIsNone(raised.exception.__cause__)

    def test_exact_waitpid_irreversibly_reaps_before_status_decoding(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None)
        custody = self.execution._ProcessCustody(
            process=process,
            termination={"kind": "exit_code", "code": 0},
            group_signalling_closed=True,
        )
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitpid=lambda _pid, _options: (process.pid, 0),
            waitstatus_to_exitcode=lambda _status: (_ for _ in ()).throw(
                ValueError("private status detail")
            ),
        )
        with self.assertRaises(
            self.execution.LocalMacOSExecutionOutcomeUnknownError
        ) as raised:
            self.execution._reap_direct_process(custody, operations=operations)
        self.assertEqual("reap_status_invalid", raised.exception.code)
        self.assertTrue(custody.reaped)
        self.assertEqual(0, custody.raw_wait_status)
        self.assertEqual(
            self.execution._REAPED_POPEN_RETURN_CODE_SENTINEL,
            process.returncode,
        )
        self.assertIsNone(raised.exception.__cause__)
        self.assertTrue(raised.exception.__suppress_context__)

    def test_launch_wait_evidence_is_exact_and_returncode_is_never_authority(
        self,
    ) -> None:
        class RawEchild(OSError):
            pass

        cases = (
            ("exact", lambda pid, _options: (pid, 65_280), "REAPED"),
            (
                "child_process_error",
                lambda _pid, _options: (_ for _ in ()).throw(
                    ChildProcessError(errno.ECHILD, "private wait detail")
                ),
                "LOST",
            ),
            (
                "raw_echild",
                lambda _pid, _options: (_ for _ in ()).throw(
                    RawEchild(errno.ECHILD, "private raw wait detail")
                ),
                "LOST",
            ),
            ("wrong_pid", lambda _pid, _options: (54321, 65_280), "LOST"),
        )
        for name, waitpid, expected_state in cases:
            process = SimpleNamespace(
                pid=12345,
                returncode=sys.maxsize,
                _child_created=True,
            )
            evidence = self.execution._LaunchEvidence(process=process)
            launch_operations = dataclasses.replace(
                self.execution._REAL_LAUNCH_OPERATIONS,
                waitpid=waitpid,
            )
            proxy = self.execution._BoundedLaunchOS(
                evidence=evidence,
                policy=self.policy(),
                cancellation_requested=lambda: False,
                operations=launch_operations,
            )
            try:
                proxy.waitpid(process.pid, 0)
            except (ChildProcessError, RawEchild):
                pass

            with self.subTest(name=name):
                self.assertEqual(expected_state, evidence.state)
                self.assertEqual(process.pid, evidence.exact_pid)
                self.assertEqual(process.pid, evidence.wait_requested_pid)
                if name == "exact":
                    self.assertEqual(process.pid, evidence.wait_returned_pid)
                    self.assertEqual(65_280, evidence.raw_wait_status)
                    with self.assertRaises(
                        self.execution._DefinitiveLaunchFailure
                    ) as raised:
                        self.execution._raise_classified_launch_failure(
                            FileNotFoundError(),
                            evidence=evidence,
                        )
                    self.assertIs(evidence, raised.exception.evidence)
                else:
                    with self.assertRaises(
                        self.execution._UncertainLaunchFailure
                    ) as raised:
                        self.execution._raise_classified_launch_failure(
                            FileNotFoundError(),
                            evidence=evidence,
                        )
                    self.assertIsNone(raised.exception.custody)
                self.assertEqual(sys.maxsize, process.returncode)

    def test_launch_finalization_taint_prevents_definitive_classification(
        self,
    ) -> None:
        cases = (
            (
                "reaped",
                self.execution._LaunchEvidence(
                    process=SimpleNamespace(
                        pid=12345,
                        returncode=None,
                        _child_created=False,
                    ),
                    exact_pid=12345,
                    raw_wait_status=65_280,
                    wait_requested_pid=12345,
                    wait_returned_pid=12345,
                    interruption="launch_selector_close_failed",
                    state="REAPED",
                ),
            ),
            (
                "no_child",
                self.execution._LaunchEvidence(
                    process=SimpleNamespace(
                        returncode=None,
                        _child_created=False,
                    ),
                    interruption="launch_override_restore_failed",
                    state="NO_CHILD",
                ),
            ),
        )
        for name, evidence in cases:
            with (
                self.subTest(name=name),
                self.assertRaises(self.execution._UncertainLaunchFailure) as raised,
            ):
                self.execution._raise_classified_launch_failure(
                    FileNotFoundError(),
                    evidence=evidence,
                )
            self.assertIs(evidence, raised.exception.evidence)
            self.assertIsNone(raised.exception.custody)

    def test_selector_close_evidence_is_true_only_after_success(self) -> None:
        class FailedSelector:
            def close(self) -> None:
                raise OSError(errno.EIO, "private selector close detail")

        evidence = self.execution._LaunchEvidence(process=SimpleNamespace())
        proxy = self.execution._BoundedLaunchOS(
            evidence=evidence,
            policy=self.policy(),
            cancellation_requested=lambda: False,
            operations=self.execution._REAL_LAUNCH_OPERATIONS,
        )
        proxy._selector = FailedSelector()

        with self.assertRaises(OSError):
            proxy.close_selector()

        self.assertFalse(evidence.selector_closed)

    def test_impossible_waitpid_identity_marks_exact_custody_lost(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None)
        custody = self.execution._ProcessCustody(
            process=process,
            termination={"kind": "exit_code", "code": 0},
            group_signalling_closed=True,
        )
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitpid=lambda _pid, _options: (54321, 0),
        )
        with self.assertRaises(
            self.execution.LocalMacOSExecutionOutcomeUnknownError
        ) as raised:
            self.execution._reap_direct_process(custody, operations=operations)
        self.assertEqual("child_custody_lost", raised.exception.code)
        self.assertTrue(custody.custody_lost)
        self.assertTrue(custody.group_signalling_closed)
        self.assertFalse(custody.reaped)
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_custody_uses_immutable_adopted_pid(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None)
        custody = self.execution._ProcessCustody(process=process)
        process.pid = 54321
        observed: list[int] = []
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitid=lambda _idtype, pid, _flags: observed.append(pid),
        )

        self.execution._observe_direct_termination(
            custody,
            operations=operations,
        )

        self.assertEqual(12345, custody.pid)
        self.assertEqual([12345], observed)

    def test_cleanup_retries_transient_wait_and_exact_signal_failures(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None, stdout=None, stderr=None)
        custody = self.execution._ProcessCustody(
            process=process,
            session_established=False,
        )
        wait_calls = 0
        kill_calls = 0
        sleep_calls = 0
        real_sleep = time.sleep

        def flaky_waitpid(pid: int, _options: int):
            nonlocal wait_calls
            wait_calls += 1
            if wait_calls == 1:
                raise OSError(errno.EIO, "private transient wait detail")
            if wait_calls == 2:
                return 0, 0
            return pid, int(signal.SIGKILL)

        def flaky_kill(_pid: int, _signal_number: int) -> None:
            nonlocal kill_calls
            kill_calls += 1
            if kill_calls == 1:
                raise OSError(errno.EIO, "private transient signal detail")

        def flaky_sleep(seconds: float) -> None:
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 1:
                raise RuntimeError("private interrupted sleep detail")
            real_sleep(seconds)

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitpid=flaky_waitpid,
            kill=flaky_kill,
        )
        policy = self.execution._MacOSExecutionPolicy(
            deadline_monotonic_ns=time.monotonic_ns() + 1_000_000_000,
            termination_grace_ns=1_000_000,
            cleanup_grace_ns=100_000_000,
        )

        with patch.object(self.execution.time, "sleep", side_effect=flaky_sleep):
            self.execution._emergency_cleanup(
                custody,
                selector=None,
                streams=None,
                policy=policy,
                operations=operations,
            )

        self.assertTrue(custody.reaped)
        self.assertEqual(signal.SIGKILL, custody.raw_wait_status)
        self.assertGreaterEqual(wait_calls, 3)
        self.assertGreaterEqual(kill_calls, 2)
        self.assertGreaterEqual(sleep_calls, 2)

    def test_cleanup_keeps_synchronous_custody_beyond_nominal_grace_until_reap(
        self,
    ) -> None:
        process = SimpleNamespace(pid=12345, returncode=None, stdout=None, stderr=None)
        custody = self.execution._ProcessCustody(
            process=process,
            session_established=False,
        )
        wait_calls = 0
        kill_calls = 0
        recovery_at = time.monotonic() + 0.06

        def failed_waitpid(pid: int, _options: int):
            nonlocal wait_calls
            wait_calls += 1
            if time.monotonic() < recovery_at:
                raise OSError(errno.EIO, "private persistent wait detail")
            return pid, int(signal.SIGKILL)

        def failed_kill(_pid: int, _signal_number: int) -> None:
            nonlocal kill_calls
            kill_calls += 1
            raise OSError(errno.EIO, "private persistent signal detail")

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitpid=failed_waitpid,
            kill=failed_kill,
        )
        policy = self.execution._MacOSExecutionPolicy(
            deadline_monotonic_ns=time.monotonic_ns() + 1_000_000_000,
            termination_grace_ns=1_000_000,
            cleanup_grace_ns=20_000_000,
            selector_quantum_ns=1_000_000,
        )

        started_at = time.monotonic()
        self.execution._emergency_cleanup(
            custody,
            selector=None,
            streams=None,
            policy=policy,
            operations=operations,
        )

        self.assertGreaterEqual(time.monotonic() - started_at, 0.05)
        self.assertTrue(custody.reaped)
        self.assertEqual(int(signal.SIGKILL), custody.raw_wait_status)
        self.assertGreater(wait_calls, 20)
        self.assertGreater(kill_calls, 20)

    def test_unsupported_waitid_status_still_gets_exact_cleanup(self) -> None:
        process = SimpleNamespace(pid=12345, returncode=None, stdout=None, stderr=None)
        custody = self.execution._ProcessCustody(
            process=process,
            session_established=False,
        )
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitid=lambda _idtype, pid, _flags: SimpleNamespace(
                si_pid=pid,
                si_code=999,
                si_status=0,
            ),
            waitpid=lambda pid, _options: (pid, 0),
            kill=lambda _pid, _signal_number: (_ for _ in ()).throw(
                AssertionError("a reaped child must not be signalled")
            ),
        )
        with self.assertRaises(
            self.execution.LocalMacOSExecutionOutcomeUnknownError
        ) as raised:
            self.execution._observe_direct_termination(
                custody,
                operations=operations,
            )
        self.assertEqual("child_status_unsupported", raised.exception.code)

        self.execution._emergency_cleanup(
            custody,
            selector=None,
            streams=None,
            policy=self.policy(),
            operations=operations,
        )
        self.assertTrue(custody.reaped)
        self.assertEqual(0, custody.raw_wait_status)

    def test_cleanup_never_signals_after_reap_or_custody_loss(self) -> None:
        for terminal_state in ("reaped", "lost"):
            process = SimpleNamespace(
                pid=12345,
                returncode=None,
                stdout=None,
                stderr=None,
            )
            custody = self.execution._ProcessCustody(process=process)
            if terminal_state == "reaped":
                self.execution._record_exact_reap(custody, 0)
            else:
                self.execution._mark_custody_lost(custody)
            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                waitpid=lambda _pid, _options: (_ for _ in ()).throw(
                    AssertionError("terminal custody must not be waited")
                ),
                kill=lambda _pid, _signal_number: (_ for _ in ()).throw(
                    AssertionError("terminal custody must not be signalled")
                ),
                killpg=lambda _pid, _signal_number: (_ for _ in ()).throw(
                    AssertionError("terminal custody must not be group-signalled")
                ),
            )
            with self.subTest(terminal_state=terminal_state):
                self.execution._emergency_cleanup(
                    custody,
                    selector=None,
                    streams=None,
                    policy=self.policy(),
                    operations=operations,
                )

    def test_cleanup_echild_and_wrong_identity_close_before_any_signal(self) -> None:
        class RawEchild(OSError):
            pass

        cases = (
            (
                "child_process_error",
                lambda _pid, _options: (_ for _ in ()).throw(
                    ChildProcessError(errno.ECHILD, "private cleanup detail")
                ),
            ),
            (
                "raw_echild",
                lambda _pid, _options: (_ for _ in ()).throw(
                    RawEchild(errno.ECHILD, "private raw cleanup detail")
                ),
            ),
            ("wrong_pid", lambda _pid, _options: (54321, 0)),
        )
        for name, waitpid in cases:
            process = SimpleNamespace(
                pid=12345,
                returncode=None,
                stdout=None,
                stderr=None,
            )
            custody = self.execution._ProcessCustody(
                process=process,
                session_established=False,
            )
            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                waitpid=waitpid,
                kill=lambda _pid, _signal_number: (_ for _ in ()).throw(
                    AssertionError("lost cleanup custody must not signal")
                ),
            )

            with self.subTest(name=name):
                self.execution._emergency_cleanup(
                    custody,
                    selector=None,
                    streams=None,
                    policy=self.policy(),
                    operations=operations,
                )

            self.assertTrue(custody.custody_lost)
            self.assertTrue(custody.group_signalling_closed)
            self.assertFalse(custody.reaped)

    def test_detachment_and_status_double_fault_still_disarms_popen_reap(self) -> None:
        class RefusesCustodyDetachment:
            pid = 12345
            returncode = None
            stdout = None
            stderr = None

            @property
            def _child_created(self) -> bool:
                return True

            @_child_created.setter
            def _child_created(self, _value: bool) -> None:
                raise OSError(errno.EIO, "private detachment detail")

        process = RefusesCustodyDetachment()
        with self.assertRaises(self.execution._CustodyAdoptionFailure) as adopted:
            self.execution._ProcessCustody(process=process)
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            waitpid=lambda pid, _options: (pid, 0),
            waitstatus_to_exitcode=lambda _status: (_ for _ in ()).throw(
                ValueError("private status detail")
            ),
        )

        with self.assertRaises(
            self.execution.LocalMacOSExecutionOutcomeUnknownError
        ) as raised:
            self.execution._poll_exact_reap(
                adopted.exception.custody,
                operations=operations,
            )

        self.assertEqual("reap_status_invalid", raised.exception.code)
        self.assertTrue(adopted.exception.custody.reaped)
        self.assertEqual(0, adopted.exception.custody.raw_wait_status)
        self.assertEqual(
            self.execution._REAPED_POPEN_RETURN_CODE_SENTINEL,
            process.returncode,
        )
        self.assertIsNone(raised.exception.__cause__)
        self.assertTrue(raised.exception.__suppress_context__)

    def test_actual_popen_custody_detachment_failure_is_cleaned_before_return(
        self,
    ) -> None:
        class RefusesCustodyDetachment:
            pid = 12345
            returncode = None
            stdout = None
            stderr = None

            @property
            def _child_created(self) -> bool:
                return True

            @_child_created.setter
            def _child_created(self, _value: bool) -> None:
                raise OSError(errno.EIO, "private detachment detail")

        process = RefusesCustodyDetachment()
        wait_calls: list[tuple[int, int]] = []

        def exact_waitpid(pid: int, options: int):
            wait_calls.append((pid, options))
            return pid, int(signal.SIGKILL)

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=lambda _spec, _policy, _cancel: process,
            waitpid=exact_waitpid,
            kill=lambda _pid, _signal_number: None,
        )

        with (
            patch.object(self.execution, "_require_execution_host"),
            self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as raised,
        ):
            self.execution.execute(
                self.request(),
                policy=self.policy(),
                cancellation_requested=lambda: False,
                _operations=operations,
            )

        self.assertEqual("popen_custody_detach_failed", raised.exception.code)
        self.assertEqual([(12345, os.WNOHANG)], wait_calls)
        self.assertEqual(-int(signal.SIGKILL), process.returncode)
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_busy_slot_is_a_fixed_host_failure_and_does_not_spawn(self) -> None:
        calls: list[object] = []
        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=lambda spec, _policy, _cancellation: calls.append(spec),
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
        spawn_source = self.execution.inspect.getsource(self.execution._spawn_process)
        self.assertEqual(1, spawn_source.count("subprocess.Popen.__new__("))
        self.assertEqual(1, spawn_source.count("subprocess.Popen.__init__("))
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

    def test_runtime_registers_only_the_exact_private_executor_callback(self) -> None:
        package_root = PLUGIN_IMPORT_ROOT / "branespace_computer_local_macos"
        init_source = (package_root / "__init__.py").read_text(encoding="utf-8")
        runtime_source = (package_root / "runtime.py").read_text(encoding="utf-8")
        self.assertNotIn("execution", init_source)
        self.assertIn(
            "from .execution import _qualified_popen_launch_implementation, handle",
            runtime_source,
        )
        self.assertEqual(1, runtime_source.count("handler=handle"))
        for forbidden in ("subprocess", "Popen(", "os.system(", "shell=True"):
            self.assertNotIn(forbidden, runtime_source)


if __name__ == "__main__":
    unittest.main()
