from __future__ import annotations

import dataclasses
import errno
import fcntl
import os
import pwd
import selectors
import shutil
import signal
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORE_REPO = "/Users/ivansivak/dev/projects/branespace"
CORE_REPO = Path(os.environ.get("BRANESPACE_REPO", DEFAULT_CORE_REPO)).resolve()
PLUGIN_IMPORT_ROOT = PROJECT_ROOT / "plugins" / "provider.computer.local_macos"
PROBE_SOURCE = PROJECT_ROOT / "tests" / "fixtures" / "macos_native" / "darwin_probe.c"
STREAM_LIMIT = 786_432


def import_private_executor():
    for path in (CORE_REPO, PLUGIN_IMPORT_ROOT):
        resolved = os.fspath(path)
        if resolved not in sys.path:
            sys.path.insert(0, resolved)
    from branespace_computer_local_macos import execution

    return execution


def native_host_is_eligible() -> bool:
    try:
        execution = import_private_executor()
        execution._require_supported_host()
        return (
            execution._qualified_popen_launch_implementation()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
        )
    except (AttributeError, ImportError, OSError, RuntimeError, ValueError):
        return False


def pattern(length: int, salt: int) -> bytes:
    return bytes(((offset * 131) + salt) & 0xFF for offset in range(length))


def wait_for_path(path: Path, *, timeout_seconds: float) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.01)
    return path.exists()


def marker_pid(path: Path) -> int:
    value = int(path.read_text(encoding="ascii").strip())
    if value <= 1:
        raise AssertionError("native probe marker contains an invalid PID")
    return value


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_for_process_exit(pid: int, *, timeout_seconds: float) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if not process_exists(pid):
            return True
        time.sleep(0.01)
    return not process_exists(pid)


@unittest.skipUnless(
    native_host_is_eligible(),
    "the qualified non-root macOS runtime is required; a skip is not evidence",
)
class MacOSPrivateExecutorNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.execution = import_private_executor()
        from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
            ComputerExecutionRequest,
        )

        cls.contract_id = COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID
        cls.request_type = ComputerExecutionRequest
        compiler = shutil.which(os.environ.get("CC", "cc"))
        if compiler is None:
            raise unittest.SkipTest(
                "a C compiler is required; a skip is not conformance evidence"
            )
        cls.build_directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build_directory.cleanup)
        cls.probe = (Path(cls.build_directory.name) / "darwin-probe").resolve()
        import subprocess

        built = subprocess.run(
            [
                compiler,
                "-std=c17",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-o",
                os.fspath(cls.probe),
                os.fspath(PROBE_SOURCE),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if built.returncode != 0:
            raise AssertionError(f"Darwin probe failed to compile:\n{built.stderr}")

    def request(
        self,
        arguments: list[str],
        *,
        cwd: Path,
        executable: Path | None = None,
    ):
        return self.request_type.from_payload(
            {
                "schema_version": 1,
                "executable": os.fspath(
                    self.probe if executable is None else executable
                ),
                "arguments": arguments,
                "cwd": os.fspath(cwd.resolve()),
            },
            contract_id=self.contract_id,
        )

    def policy(
        self,
        *,
        deadline_ms: int = 5_000,
        term_grace_ms: int = 100,
        cleanup_grace_ms: int = 1_000,
    ):
        return self.execution._MacOSExecutionPolicy(
            deadline_monotonic_ns=time.monotonic_ns() + deadline_ms * 1_000_000,
            termination_grace_ns=term_grace_ms * 1_000_000,
            cleanup_grace_ns=cleanup_grace_ms * 1_000_000,
            selector_quantum_ns=10_000_000,
        )

    def run_probe(
        self,
        arguments: list[str],
        *,
        cwd: Path,
        policy=None,
        cancellation_requested=None,
        operations=None,
    ):
        return self.execution.execute(
            self.request(arguments, cwd=cwd),
            policy=self.policy() if policy is None else policy,
            cancellation_requested=(
                (lambda: False)
                if cancellation_requested is None
                else cancellation_requested
            ),
            _operations=operations,
        )

    def test_exact_argv_context_environment_principal_stdio_and_session(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            shell_marker = cwd / "must-not-exist"
            read_fd, write_fd = os.pipe()
            os.set_inheritable(read_fd, True)
            literals = [
                "",
                " padded ",
                "line-one\nline-two",
                "-leading-dash",
                "żółw🙂",
                f"$(touch {shell_marker})",
            ]
            try:
                with patch.dict(
                    os.environ,
                    {"BRANESPACE_PARENT_SECRET_SENTINEL": "must-not-leak"},
                ):
                    response = self.run_probe(
                        ["observe", str(read_fd), *literals],
                        cwd=cwd,
                    )
                shell_marker_observed = shell_marker.exists()
            finally:
                os.close(read_fd)
                os.close(write_fd)

        self.assertEqual("completed", response.outcome)
        self.assertEqual(
            {"kind": "exit_code", "code": 0}, dict(response.payload["termination"])
        )
        self.assertEqual(b"", response.stderr_bytes)
        records: dict[str, list[str]] = {}
        for line in (response.stdout_bytes or b"").decode("ascii").splitlines():
            key, value = line.split("=", 1)
            records.setdefault(key, []).append(value)

        expected_argv = [
            os.fsencode(self.probe),
            b"observe",
            str(read_fd).encode("ascii"),
            *(literal.encode("utf-8") for literal in literals),
        ]
        self.assertEqual(str(len(expected_argv)), records["ARGC"][0])
        self.assertEqual(
            expected_argv,
            [
                bytes.fromhex(records[f"ARGV_{index}"][0])
                for index in range(len(expected_argv))
            ],
        )
        self.assertEqual(os.fsencode(cwd), bytes.fromhex(records["CWD"][0]))
        account = pwd.getpwuid(os.getuid())
        expected_environment = {
            b"HOME=" + account.pw_dir.encode("utf-8"),
            b"LANG=C",
            b"LC_ALL=C",
            b"LOGNAME=" + account.pw_name.encode("utf-8"),
            b"PATH=/usr/bin:/bin:/usr/sbin:/sbin",
            b"PWD=" + os.fsencode(cwd),
            b"TMPDIR=/tmp",
            b"USER=" + account.pw_name.encode("utf-8"),
        }
        observed_environment = {bytes.fromhex(value) for value in records["ENV"]}
        self.assertEqual(expected_environment, observed_environment)
        self.assertFalse(
            any(
                b"BRANESPACE_PARENT_SECRET_SENTINEL" in item
                for item in observed_environment
            )
        )
        self.assertEqual(str(os.getuid()), records["UID"][0])
        self.assertEqual(str(os.geteuid()), records["EUID"][0])
        self.assertEqual(str(os.getgid()), records["GID"][0])
        self.assertEqual(str(os.getegid()), records["EGID"][0])
        self.assertEqual("077", records["UMASK"][0])
        self.assertEqual("0", records["STDIN_READ"][0])
        self.assertEqual("0", records["STDIN_TTY"][0])
        self.assertEqual("0", records["STDOUT_TTY"][0])
        self.assertEqual("0", records["STDERR_TTY"][0])
        self.assertEqual("0", records["SENTINEL_OPEN"][0])
        self.assertEqual(records["PID"], records["PGID"])
        self.assertEqual(records["PID"], records["SID"])
        self.assertFalse(shell_marker_observed)

    def test_unicode_executable_and_working_directory_are_exact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cwd = root / "przestrzeń-🙂"
            cwd.mkdir()
            executable = root / "sonda-żółw-🙂"
            shutil.copy2(self.probe, executable)
            executable.chmod(0o700)
            response = self.execution.execute(
                self.request(
                    ["observe", "999999"],
                    cwd=cwd,
                    executable=executable,
                ),
                policy=self.policy(),
                cancellation_requested=lambda: False,
            )

        self.assertEqual("completed", response.outcome)
        records: dict[str, list[str]] = {}
        for line in (response.stdout_bytes or b"").decode("ascii").splitlines():
            key, value = line.split("=", 1)
            records.setdefault(key, []).append(value)
        self.assertEqual(os.fsencode(executable), bytes.fromhex(records["ARGV_0"][0]))
        self.assertEqual(os.fsencode(cwd), bytes.fromhex(records["CWD"][0]))

    def test_absolute_launch_has_no_path_or_enoexec_fallback_and_native_shebang_works(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            tool_directory = cwd / "path-tools"
            tool_directory.mkdir()
            path_tool = tool_directory / "missing-absolute"
            path_tool.write_text("#!/bin/sh\nprintf path-fallback\n", encoding="utf-8")
            path_tool.chmod(0o700)
            missing = cwd / "missing-absolute"
            with patch.dict(os.environ, {"PATH": os.fspath(tool_directory)}):
                missing_response = self.execution.execute(
                    self.request([], cwd=cwd, executable=missing),
                    policy=self.policy(),
                    cancellation_requested=lambda: False,
                )

            non_executable = cwd / "non-executable"
            non_executable.write_text("#!/bin/sh\nprintf forbidden\n", encoding="utf-8")
            non_executable.chmod(0o600)
            permission_response = self.execution.execute(
                self.request([], cwd=cwd, executable=non_executable),
                policy=self.policy(),
                cancellation_requested=lambda: False,
            )

            fallback_marker = cwd / "enoexec-fallback-marker"
            plain = cwd / "plain-text"
            plain.write_text(f"touch {fallback_marker}\n", encoding="utf-8")
            plain.chmod(0o700)
            plain_response = self.execution.execute(
                self.request([], cwd=cwd, executable=plain),
                policy=self.policy(),
                cancellation_requested=lambda: False,
            )

            shebang = cwd / "native-shebang"
            shebang.write_text("#!/bin/sh\nprintf shebang-ok\n", encoding="utf-8")
            shebang.chmod(0o700)
            shebang_response = self.execution.execute(
                self.request([], cwd=cwd, executable=shebang),
                policy=self.policy(),
                cancellation_requested=lambda: False,
            )
            fallback_marker_observed = fallback_marker.exists()

        for response in (missing_response, permission_response, plain_response):
            self.assertEqual("launch_failed", response.outcome)
            self.assertEqual(
                frozenset(("schema_version", "outcome")),
                frozenset(response.payload),
            )
        self.assertFalse(fallback_marker_observed)
        self.assertEqual("completed", shebang_response.outcome)
        self.assertEqual(b"shebang-ok", shebang_response.stdout_bytes)

    def test_missing_executable_is_launch_failed_only_after_exact_raw_reap(
        self,
    ) -> None:
        evidences = []
        waits: list[tuple[int, int, int, int]] = []

        def captured_spawn(spec, policy, cancellation_requested):
            def traced_waitpid(pid: int, options: int):
                waited_pid, raw_status = os.waitpid(pid, options)
                waits.append((pid, options, waited_pid, raw_status))
                return waited_pid, raw_status

            launch_operations = dataclasses.replace(
                self.execution._REAL_LAUNCH_OPERATIONS,
                waitpid=traced_waitpid,
            )
            try:
                return self.execution._spawn_process(
                    spec,
                    policy,
                    cancellation_requested,
                    _launch_operations=launch_operations,
                )
            except self.execution._DefinitiveLaunchFailure as exc:
                evidences.append(exc.evidence)
                raise

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            response = self.execution.execute(
                self.request([], cwd=cwd, executable=cwd / "missing"),
                policy=self.policy(),
                cancellation_requested=lambda: False,
                _operations=operations,
            )

        self.assertEqual("launch_failed", response.outcome)
        self.assertEqual(
            frozenset(("schema_version", "outcome")),
            frozenset(response.payload),
        )
        self.assertEqual(1, len(evidences))
        evidence = evidences[0]
        self.assertEqual("REAPED", evidence.state)
        self.assertEqual(evidence.exact_pid, evidence.wait_requested_pid)
        self.assertEqual(evidence.exact_pid, evidence.wait_returned_pid)
        self.assertEqual(65_280, evidence.raw_wait_status)
        self.assertEqual(
            [(evidence.exact_pid, 0, evidence.exact_pid, 65_280)],
            waits,
        )
        self.assertTrue(os.WIFEXITED(evidence.raw_wait_status))
        self.assertEqual(255, os.WEXITSTATUS(evidence.raw_wait_status))
        with self.assertRaises(ChildProcessError):
            os.waitpid(evidence.exact_pid, os.WNOHANG)

    def test_malformed_child_error_frame_is_unknown_after_exact_raw_reap(
        self,
    ) -> None:
        captured = []
        waits: list[tuple[int, int, int, int]] = []

        def captured_spawn(spec, policy, cancellation_requested):
            injected = False

            def malformed_then_real_read(fd: int, count: int) -> bytes:
                nonlocal injected
                if not injected:
                    injected = True
                    return b"Malformed"
                return os.read(fd, count)

            def traced_waitpid(pid: int, options: int):
                waited_pid, raw_status = os.waitpid(pid, options)
                waits.append((pid, options, waited_pid, raw_status))
                return waited_pid, raw_status

            launch_operations = dataclasses.replace(
                self.execution._REAL_LAUNCH_OPERATIONS,
                read=malformed_then_real_read,
                waitpid=traced_waitpid,
            )
            try:
                return self.execution._spawn_process(
                    spec,
                    policy,
                    cancellation_requested,
                    _launch_operations=launch_operations,
                )
            except self.execution._UncertainLaunchFailure as exc:
                captured.append((exc.evidence, exc.custody))
                raise

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            with self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as raised:
                self.execution.execute(
                    self.request([], cwd=cwd, executable=cwd / "missing"),
                    policy=self.policy(),
                    cancellation_requested=lambda: False,
                    _operations=operations,
                )

        self.assertEqual("spawn_uncertain", raised.exception.code)
        self.assertEqual(1, len(captured))
        evidence, custody = captured[0]
        self.assertIsNone(custody)
        self.assertEqual("REAPED", evidence.state)
        self.assertEqual(65_280, evidence.raw_wait_status)
        self.assertEqual(
            [(evidence.exact_pid, 0, evidence.exact_pid, 65_280)],
            waits,
        )
        with self.assertRaises(ChildProcessError):
            os.waitpid(evidence.exact_pid, os.WNOHANG)
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_concurrent_binary_stdout_and_stderr_are_exact(self) -> None:
        byte_count = 262_144
        with tempfile.TemporaryDirectory() as directory:
            response = self.run_probe(
                ["duplex", str(byte_count), str(byte_count), "0", "0"],
                cwd=Path(directory),
                policy=self.policy(deadline_ms=10_000),
            )
        self.assertEqual("completed", response.outcome)
        self.assertEqual(pattern(byte_count, 17), response.stdout_bytes)
        self.assertEqual(pattern(byte_count, 83), response.stderr_bytes)
        self.assertTrue(response.payload["stdout"]["complete"])
        self.assertTrue(response.payload["stderr"]["complete"])

    def test_exact_stream_limit_completes_and_cap_plus_one_retains_exact_prefix(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            exact = self.run_probe(
                ["duplex", str(STREAM_LIMIT), str(STREAM_LIMIT), "0", "0"],
                cwd=cwd,
                policy=self.policy(deadline_ms=10_000),
            )
            overflow = self.run_probe(
                ["duplex", str(STREAM_LIMIT + 1), str(STREAM_LIMIT + 1), "0", "0"],
                cwd=cwd,
                policy=self.policy(deadline_ms=10_000),
            )

        self.assertEqual("completed", exact.outcome)
        self.assertEqual(pattern(STREAM_LIMIT, 17), exact.stdout_bytes)
        self.assertEqual(pattern(STREAM_LIMIT, 83), exact.stderr_bytes)
        self.assertTrue(exact.payload["stdout"]["complete"])
        self.assertTrue(exact.payload["stderr"]["complete"])
        self.assertEqual("output_limit_exceeded", overflow.outcome)
        self.assertEqual(pattern(STREAM_LIMIT, 17), overflow.stdout_bytes)
        self.assertEqual(pattern(STREAM_LIMIT, 83), overflow.stderr_bytes)
        self.assertFalse(overflow.payload["stdout"]["complete"])
        self.assertFalse(overflow.payload["stderr"]["complete"])

    def test_cap_plus_one_actively_stops_a_still_live_process(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            started = time.monotonic()
            response = self.run_probe(
                ["duplex", str(STREAM_LIMIT + 1), "0", "5000", "0"],
                cwd=Path(directory),
                policy=self.policy(deadline_ms=10_000),
            )
            elapsed = time.monotonic() - started
        self.assertEqual("output_limit_exceeded", response.outcome)
        self.assertLess(elapsed, 3.0)
        self.assertEqual(STREAM_LIMIT, len(response.stdout_bytes or b""))
        self.assertFalse(response.payload["stdout"]["complete"])

    def test_natural_nonzero_exit_and_signal_are_completed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            nonzero = self.run_probe(
                ["duplex", "3", "5", "0", "23"],
                cwd=cwd,
            )
            signalled = self.run_probe(
                ["signal", str(signal.SIGUSR1)],
                cwd=cwd,
            )
        self.assertEqual("completed", nonzero.outcome)
        self.assertEqual(
            {"kind": "exit_code", "code": 23}, dict(nonzero.payload["termination"])
        )
        self.assertEqual("completed", signalled.outcome)
        self.assertEqual(
            {"kind": "signal", "code": signal.SIGUSR1},
            dict(signalled.payload["termination"]),
        )

    def test_deadline_crossed_before_delayed_observation_cannot_complete(
        self,
    ) -> None:
        real_selector_factory = self.execution._REAL_OPERATIONS.selector_factory
        deadline_ns = 1_000_000
        clock_state = {"crossed": False, "after_deadline_ns": deadline_ns}

        class DelayedSelector:
            def __init__(self) -> None:
                self._selector = real_selector_factory()
                self._ready_fds: set[int] = set()

            def register(self, *args, **kwargs):
                return self._selector.register(*args, **kwargs)

            def unregister(self, *args, **kwargs):
                return self._selector.unregister(*args, **kwargs)

            def select(self, timeout=None):
                events = self._selector.select(timeout)
                self._ready_fds.update(key.fd for key, _mask in events)
                if len(self._ready_fds) >= 2:
                    time.sleep(0.02)
                    clock_state["crossed"] = True
                return events

            def close(self) -> None:
                self._selector.close()

        def monotonic_ns() -> int:
            if not clock_state["crossed"]:
                return 1
            clock_state["after_deadline_ns"] += 100
            return clock_state["after_deadline_ns"]

        def captured_spawn(spec, policy, cancellation_requested):
            launch_operations = dataclasses.replace(
                self.execution._REAL_LAUNCH_OPERATIONS,
                monotonic_ns=monotonic_ns,
            )
            return self.execution._spawn_process(
                spec,
                policy,
                cancellation_requested,
                _launch_operations=launch_operations,
            )

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            monotonic_ns=monotonic_ns,
            selector_factory=DelayedSelector,
        )
        with tempfile.TemporaryDirectory() as directory:
            response = self.run_probe(
                ["duplex", "0", "0", "0", "0"],
                cwd=Path(directory),
                policy=self.execution._MacOSExecutionPolicy(
                    deadline_monotonic_ns=deadline_ns,
                    termination_grace_ns=50,
                    cleanup_grace_ns=500,
                    selector_quantum_ns=1_000_000,
                ),
                operations=operations,
            )

        self.assertEqual("deadline_exceeded", response.outcome)
        self.assertEqual(
            {"kind": "exit_code", "code": 0},
            dict(response.payload["termination"]),
        )
        self.assertTrue(response.payload["stdout"]["complete"])
        self.assertTrue(response.payload["stderr"]["complete"])

    def test_prelaunch_cancellation_and_expired_deadline_prevent_effect(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            cancelled_marker = cwd / "cancelled-marker"
            deadline_marker = cwd / "deadline-marker"
            cancelled = self.run_probe(
                ["touch", os.fspath(cancelled_marker)],
                cwd=cwd,
                cancellation_requested=lambda: True,
            )
            deadline = self.run_probe(
                ["touch", os.fspath(deadline_marker)],
                cwd=cwd,
                policy=self.execution._MacOSExecutionPolicy(
                    deadline_monotonic_ns=time.monotonic_ns() - 1,
                ),
            )
            cancelled_marker_observed = cancelled_marker.exists()
            deadline_marker_observed = deadline_marker.exists()
        self.assertEqual("cancelled", cancelled.outcome)
        self.assertEqual("deadline_exceeded", deadline.outcome)
        self.assertFalse(cancelled_marker_observed)
        self.assertFalse(deadline_marker_observed)
        self.assertNotIn("termination", cancelled.payload)
        self.assertNotIn("stdout", cancelled.payload)
        self.assertNotIn("termination", deadline.payload)
        self.assertNotIn("stdout", deadline.payload)

    def test_live_cancellation_waits_for_ready_marker_and_observes_termination(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            response = self.run_probe(
                ["ready-sleep", os.fspath(ready), "5000", "0", "0"],
                cwd=cwd,
                policy=self.policy(deadline_ms=10_000),
                cancellation_requested=ready.exists,
            )
            ready_observed = ready.exists()
        self.assertTrue(ready_observed)
        self.assertEqual("cancelled", response.outcome)
        self.assertIn("termination", response.payload)
        self.assertIn("stdout", response.payload)
        self.assertIn("stderr", response.payload)

    def test_deadline_escalates_term_to_kill_before_the_single_exact_reap(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            trace: list[tuple[str, int]] = []

            def traced_killpg(pid: int, signal_number: int) -> None:
                trace.append(("killpg", signal_number))
                self.execution._REAL_OPERATIONS.killpg(pid, signal_number)

            def traced_waitpid(pid: int, options: int):
                trace.append(("waitpid", options))
                return self.execution._REAL_OPERATIONS.waitpid(pid, options)

            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                killpg=traced_killpg,
                waitpid=traced_waitpid,
            )
            response = self.run_probe(
                ["ready-sleep", os.fspath(ready), "5000", "1", "0"],
                cwd=cwd,
                policy=self.policy(
                    deadline_ms=150,
                    term_grace_ms=100,
                    cleanup_grace_ms=1_000,
                ),
                operations=operations,
            )
            ready_observed = ready.exists()

        self.assertTrue(ready_observed)
        self.assertEqual("deadline_exceeded", response.outcome)
        self.assertEqual(
            {"kind": "signal", "code": signal.SIGKILL},
            dict(response.payload["termination"]),
        )
        self.assertGreaterEqual(
            sum(name == "waitpid" for name, _value in trace),
            1,
        )
        self.assertEqual(
            [signal.SIGTERM, signal.SIGKILL],
            [value for name, value in trace if name == "killpg"],
        )
        wait_index = next(
            index for index, item in enumerate(trace) if item[0] == "waitpid"
        )
        self.assertTrue(all(item[0] == "killpg" for item in trace[:wait_index]))
        self.assertEqual("waitpid", trace[-1][0])

    def test_stream_eof_alone_never_reports_completed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            response = self.run_probe(
                ["ready-sleep", os.fspath(ready), "5000", "1", "1"],
                cwd=cwd,
                policy=self.policy(
                    deadline_ms=150,
                    term_grace_ms=100,
                    cleanup_grace_ms=1_000,
                ),
            )
            ready_observed = ready.exists()
        self.assertTrue(ready_observed)
        self.assertEqual("deadline_exceeded", response.outcome)
        self.assertTrue(response.payload["stdout"]["complete"])
        self.assertTrue(response.payload["stderr"]["complete"])
        self.assertEqual(
            {"kind": "signal", "code": signal.SIGKILL},
            dict(response.payload["termination"]),
        )

    def test_same_group_descendant_is_stopped_best_effort(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            survival = cwd / "survival"
            response = self.run_probe(
                [
                    "tree",
                    "same-group",
                    os.fspath(ready),
                    os.fspath(survival),
                    "800",
                ],
                cwd=cwd,
                policy=self.policy(
                    deadline_ms=5_000,
                    term_grace_ms=100,
                    cleanup_grace_ms=800,
                ),
                cancellation_requested=ready.exists,
            )
            ready_observed = ready.exists()
            child_pid = marker_pid(ready)
            survived = wait_for_path(survival, timeout_seconds=1.2)
            child_exited = wait_for_process_exit(child_pid, timeout_seconds=1.0)
        self.assertTrue(ready_observed)
        self.assertEqual("cancelled", response.outcome)
        self.assertFalse(survived)
        self.assertTrue(child_exited)

    def test_detached_descendant_truthfully_outlives_non_containing_operation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            survival = cwd / "survival"
            response = self.run_probe(
                [
                    "tree",
                    "detached",
                    os.fspath(ready),
                    os.fspath(survival),
                    "1200",
                ],
                cwd=cwd,
                policy=self.policy(
                    deadline_ms=5_000,
                    term_grace_ms=100,
                    cleanup_grace_ms=600,
                ),
                cancellation_requested=ready.exists,
            )
            ready_observed = ready.exists()
            child_pid = marker_pid(ready)
            survived = wait_for_path(survival, timeout_seconds=2.0)
            survival_pid = marker_pid(survival)
            child_exited = wait_for_process_exit(child_pid, timeout_seconds=1.0)
        self.assertTrue(ready_observed)
        self.assertEqual(child_pid, survival_pid)
        self.assertEqual("cancelled", response.outcome)
        self.assertFalse(response.payload["stdout"]["complete"])
        self.assertFalse(response.payload["stderr"]["complete"])
        self.assertTrue(survived)
        self.assertTrue(child_exited)

    def test_working_directory_is_not_filesystem_containment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cwd = root / "workspace"
            cwd.mkdir()
            outside = root / "outside-workspace"
            response = self.run_probe(
                ["touch", os.fspath(outside)],
                cwd=cwd,
            )
            outside_observed = outside.exists()
        self.assertEqual("completed", response.outcome)
        self.assertTrue(outside_observed)
        self.assertEqual(
            frozenset(("schema_version", "outcome", "termination", "stdout", "stderr")),
            frozenset(response.payload),
        )

    def test_postlaunch_stream_observation_failure_is_never_a_provider_response(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()

            def failed_read(_fd: int, _count: int) -> bytes:
                raise OSError("private sensitive read detail")

            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                read=failed_read,
            )
            with self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as raised:
                self.run_probe(
                    ["duplex", "1", "1", "5000", "0"],
                    cwd=cwd,
                    policy=self.policy(
                        deadline_ms=5_000,
                        term_grace_ms=100,
                        cleanup_grace_ms=600,
                    ),
                    operations=operations,
                )

        self.assertEqual("stream_read_failed", raised.exception.code)
        self.assertEqual(
            "local macOS execution outcome is unknown",
            str(raised.exception),
        )
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_signal_failure_waits_for_exact_later_direct_termination(self) -> None:
        trace: list[tuple[str, int]] = []
        waits: list[tuple[int, int, int, int]] = []

        def denied_signal(_pid: int, signal_number: int) -> None:
            trace.append(("killpg", signal_number))
            raise PermissionError("private signal detail")

        def traced_waitpid(pid: int, options: int):
            waited_pid, raw_status = os.waitpid(pid, options)
            waits.append((pid, options, waited_pid, raw_status))
            return waited_pid, raw_status

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            killpg=denied_signal,
            waitpid=traced_waitpid,
        )
        with tempfile.TemporaryDirectory() as directory:
            response = self.run_probe(
                ["duplex", "1", "1", "400", "0"],
                cwd=Path(directory),
                policy=self.policy(
                    deadline_ms=50,
                    term_grace_ms=50,
                    cleanup_grace_ms=1_000,
                ),
                operations=operations,
            )

        self.assertEqual("deadline_exceeded", response.outcome)
        self.assertEqual(
            {"kind": "exit_code", "code": 0},
            dict(response.payload["termination"]),
        )
        self.assertEqual([("killpg", signal.SIGTERM)], trace)
        self.assertEqual(1, len(waits))
        self.assertEqual(0, waits[0][1])
        self.assertEqual(waits[0][0], waits[0][2])
        self.assertTrue(os.WIFEXITED(waits[0][3]))
        self.assertEqual(0, os.WEXITSTATUS(waits[0][3]))

    def test_signal_failure_keeps_exact_pid_custody_for_bounded_fallback_cleanup(
        self,
    ) -> None:
        trace: list[tuple[str, int]] = []
        waits: list[tuple[int, int, int, int]] = []
        processes = []
        safety_cleanup_used = False

        def captured_spawn(spec, policy, cancellation_requested):
            process = self.execution._spawn_process(
                spec,
                policy,
                cancellation_requested,
            )
            processes.append(process)
            return process

        def denied_signal(_pid: int, signal_number: int) -> None:
            trace.append(("killpg", signal_number))
            raise PermissionError("private signal detail")

        def traced_kill(pid: int, signal_number: int) -> None:
            trace.append(("kill", signal_number))
            self.execution._REAL_OPERATIONS.kill(pid, signal_number)

        def traced_waitpid(pid: int, options: int):
            waited_pid, raw_status = os.waitpid(pid, options)
            waits.append((pid, options, waited_pid, raw_status))
            return waited_pid, raw_status

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            kill=traced_kill,
            killpg=denied_signal,
            waitpid=traced_waitpid,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            try:
                with self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised:
                    self.run_probe(
                        ["ready-sleep", os.fspath(ready), "5000", "0", "0"],
                        cwd=cwd,
                        policy=self.policy(
                            deadline_ms=500,
                            term_grace_ms=50,
                            cleanup_grace_ms=200,
                        ),
                        operations=operations,
                    )
                ready_observed = ready.exists()
            finally:
                if processes:
                    process = processes[0]
                    try:
                        waited_pid, _raw_status = os.waitpid(
                            process.pid,
                            os.WNOHANG,
                        )
                    except ChildProcessError:
                        pass
                    else:
                        safety_cleanup_used = True
                        if waited_pid == 0:
                            os.kill(process.pid, signal.SIGKILL)
                            os.waitpid(process.pid, 0)

        self.assertTrue(ready_observed)
        self.assertEqual("termination_unobserved", raised.exception.code)
        self.assertFalse(safety_cleanup_used)
        self.assertEqual(("killpg", signal.SIGTERM), trace[0])
        self.assertIn(("kill", signal.SIGKILL), trace)
        exact_waits = [item for item in waits if item[2] == processes[0].pid]
        self.assertEqual(1, len(exact_waits))
        self.assertTrue(os.WIFSIGNALED(exact_waits[0][3]))
        self.assertEqual(signal.SIGKILL, os.WTERMSIG(exact_waits[0][3]))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_transient_wait_failure_keeps_cleanup_retryable_until_exact_reap(
        self,
    ) -> None:
        secret = "private transient wait detail"
        trace: list[tuple[str, int]] = []
        waits: list[tuple[int, int, int, int]] = []
        processes = []
        waitid_calls = 0
        waitpid_calls = 0
        safety_cleanup_used = False

        def captured_spawn(spec, policy, cancellation_requested):
            process = self.execution._spawn_process(
                spec,
                policy,
                cancellation_requested,
            )
            processes.append(process)
            return process

        def flaky_waitid(idtype: int, pid: int, flags: int):
            nonlocal waitid_calls
            waitid_calls += 1
            if waitid_calls == 1:
                raise OSError(errno.EIO, secret)
            return self.execution._REAL_OPERATIONS.waitid(idtype, pid, flags)

        def traced_kill(pid: int, signal_number: int) -> None:
            trace.append(("kill", signal_number))
            self.execution._REAL_OPERATIONS.kill(pid, signal_number)

        def traced_waitpid(pid: int, options: int):
            nonlocal waitpid_calls
            waitpid_calls += 1
            if waitpid_calls <= 2:
                raise OSError(errno.EIO, secret)
            waited_pid, raw_status = os.waitpid(pid, options)
            waits.append((pid, options, waited_pid, raw_status))
            return waited_pid, raw_status

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            waitid=flaky_waitid,
            kill=traced_kill,
            waitpid=traced_waitpid,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            try:
                with self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised:
                    self.run_probe(
                        ["ready-sleep", os.fspath(cwd / "ready"), "5000", "0", "0"],
                        cwd=cwd,
                        policy=self.policy(
                            deadline_ms=5_000,
                            term_grace_ms=50,
                            cleanup_grace_ms=300,
                        ),
                        operations=operations,
                    )
            finally:
                if processes:
                    process = processes[0]
                    try:
                        waited_pid, _raw_status = os.waitpid(
                            process.pid,
                            os.WNOHANG,
                        )
                    except ChildProcessError:
                        pass
                    else:
                        safety_cleanup_used = True
                        if waited_pid == 0:
                            os.kill(process.pid, signal.SIGKILL)
                            os.waitpid(process.pid, 0)

        self.assertEqual("child_status_failed", raised.exception.code)
        self.assertFalse(safety_cleanup_used)
        self.assertGreaterEqual(waitid_calls, 1)
        self.assertGreaterEqual(waitpid_calls, 3)
        self.assertIn(("kill", signal.SIGKILL), trace)
        exact_waits = [item for item in waits if item[2] == processes[0].pid]
        self.assertEqual(1, len(exact_waits))
        self.assertTrue(os.WIFSIGNALED(exact_waits[0][3]))
        self.assertEqual(signal.SIGKILL, os.WTERMSIG(exact_waits[0][3]))
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_non_echild_cleanup_failures_keep_callback_owned_until_exact_reap(
        self,
    ) -> None:
        secret = "private delayed cleanup recovery detail"
        processes = []
        waits: list[tuple[int, int, int, int]] = []
        exact_signal_attempts = 0
        group_signal_attempts = 0
        waitid_calls = 0
        waitpid_calls = 0
        safety_cleanup_used = False
        recovery_at: float | None = None
        ready: Path | None = None

        def captured_spawn(spec, policy, cancellation_requested):
            process = self.execution._spawn_process(
                spec,
                policy,
                cancellation_requested,
            )
            processes.append(process)
            return process

        def failed_waitid(_idtype: int, _pid: int, _flags: int):
            nonlocal recovery_at, waitid_calls
            waitid_calls += 1
            ready_observed = ready is not None and wait_for_path(
                ready,
                timeout_seconds=2.0,
            )
            recovery_at = time.monotonic() + 0.15
            if not ready_observed:
                raise AssertionError("real child did not publish its ready marker")
            raise OSError(errno.EIO, secret)

        def delayed_killpg(pid: int, signal_number: int) -> None:
            nonlocal group_signal_attempts
            group_signal_attempts += 1
            if recovery_at is None or time.monotonic() < recovery_at:
                raise OSError(errno.EIO, secret)
            os.killpg(pid, signal_number)

        def delayed_kill(pid: int, signal_number: int) -> None:
            nonlocal exact_signal_attempts
            exact_signal_attempts += 1
            if recovery_at is None or time.monotonic() < recovery_at:
                raise OSError(errno.EIO, secret)
            os.kill(pid, signal_number)

        def delayed_waitpid(pid: int, options: int):
            nonlocal waitpid_calls
            waitpid_calls += 1
            if recovery_at is None or time.monotonic() < recovery_at:
                raise OSError(errno.EIO, secret)
            waited_pid, raw_status = os.waitpid(pid, options)
            waits.append((pid, options, waited_pid, raw_status))
            return waited_pid, raw_status

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            waitid=failed_waitid,
            waitpid=delayed_waitpid,
            kill=delayed_kill,
            killpg=delayed_killpg,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            ready = cwd / "ready"
            started_at = time.monotonic()
            try:
                with self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised:
                    self.run_probe(
                        ["ready-sleep", os.fspath(ready), "5000", "0", "0"],
                        cwd=cwd,
                        policy=self.policy(
                            deadline_ms=5_000,
                            term_grace_ms=10,
                            cleanup_grace_ms=50,
                        ),
                        operations=operations,
                    )
                elapsed = time.monotonic() - started_at
                ready_observed = ready.exists()
            finally:
                if processes:
                    process = processes[0]
                    try:
                        waited_pid, _raw_status = os.waitpid(
                            process.pid,
                            os.WNOHANG,
                        )
                    except ChildProcessError:
                        pass
                    else:
                        safety_cleanup_used = True
                        if waited_pid == 0:
                            os.kill(process.pid, signal.SIGKILL)
                            os.waitpid(process.pid, 0)

        self.assertEqual("child_status_failed", raised.exception.code)
        self.assertTrue(ready_observed)
        self.assertFalse(safety_cleanup_used)
        self.assertGreaterEqual(elapsed, 0.12)
        self.assertLess(elapsed, 1.0)
        self.assertEqual(1, waitid_calls)
        self.assertGreater(waitpid_calls, 10)
        self.assertGreater(exact_signal_attempts, 10)
        self.assertEqual(1, group_signal_attempts)
        exact_waits = [item for item in waits if item[2] == processes[0].pid]
        self.assertEqual(1, len(exact_waits))
        self.assertTrue(os.WIFSIGNALED(exact_waits[0][3]))
        self.assertEqual(signal.SIGKILL, os.WTERMSIG(exact_waits[0][3]))
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_parent_side_postfork_read_failure_is_unknown_and_exactly_reaped(
        self,
    ) -> None:
        secret = "private post-fork error-pipe detail"
        original_os = self.execution.subprocess.os
        original_read = original_os.read
        original_execute_child = self.execution.subprocess.Popen._execute_child
        captured = []
        kills: list[tuple[int, int]] = []
        waits: list[tuple[int, int, int, int]] = []

        def captured_spawn(spec, policy, cancellation_requested):
            def failed_error_pipe_read(_fd: int, _count: int) -> bytes:
                time.sleep(0.05)
                raise OSError(secret)

            launch_operations = dataclasses.replace(
                self.execution._REAL_LAUNCH_OPERATIONS,
                read=failed_error_pipe_read,
            )
            try:
                return self.execution._spawn_process(
                    spec,
                    policy,
                    cancellation_requested,
                    _launch_operations=launch_operations,
                )
            except self.execution._UncertainLaunchFailure as exc:
                captured.append((exc.evidence, exc.custody))
                raise

        def traced_kill(pid: int, signal_number: int) -> None:
            kills.append((pid, signal_number))
            os.kill(pid, signal_number)

        def traced_waitpid(pid: int, options: int):
            waited_pid, raw_status = os.waitpid(pid, options)
            waits.append((pid, options, waited_pid, raw_status))
            return waited_pid, raw_status

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            kill=traced_kill,
            waitpid=traced_waitpid,
        )

        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            with self.assertRaises(
                self.execution.LocalMacOSExecutionOutcomeUnknownError
            ) as raised:
                self.run_probe(
                    ["ready-sleep", os.fspath(cwd / "ready"), "5000", "0", "0"],
                    cwd=cwd,
                    policy=self.policy(
                        deadline_ms=5_000,
                        term_grace_ms=100,
                        cleanup_grace_ms=600,
                    ),
                    operations=operations,
                )

        self.assertEqual("spawn_uncertain", raised.exception.code)
        self.assertEqual(1, len(captured))
        evidence, custody = captured[0]
        self.assertIsNotNone(custody)
        self.assertTrue(custody.reaped)
        self.assertEqual(evidence.exact_pid, custody.pid)
        self.assertIsNotNone(custody.raw_wait_status)
        self.assertTrue(os.WIFSIGNALED(custody.raw_wait_status))
        self.assertEqual(signal.SIGKILL, os.WTERMSIG(custody.raw_wait_status))
        self.assertEqual([(evidence.exact_pid, signal.SIGKILL)], kills)
        exact_waits = [item for item in waits if item[2] == evidence.exact_pid]
        self.assertEqual(1, len(exact_waits))
        self.assertEqual(custody.raw_wait_status, exact_waits[0][3])
        self.assertTrue(evidence.selector_closed)
        self.assertTrue(evidence.process.stdout.closed)
        self.assertTrue(evidence.process.stderr.closed)
        self.assertNotIn("_execute_child", evidence.process.__dict__)
        for fd in (evidence.error_pipe_read_fd, evidence.error_pipe_write_fd):
            self.assertIn(fd, evidence.closed_fds)
            with self.assertRaises(OSError) as closed:
                os.fstat(fd)
            self.assertEqual(errno.EBADF, closed.exception.errno)
        self.assertIs(original_os, self.execution.subprocess.os)
        self.assertIs(original_read, self.execution.subprocess.os.read)
        self.assertIs(
            original_execute_child,
            self.execution.subprocess.Popen._execute_child,
        )
        self.assertEqual(
            "local macOS execution outcome is unknown",
            str(raised.exception),
        )
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_stalled_error_pipe_obeys_sealed_control_without_global_mutation_or_residue(
        self,
    ) -> None:
        from branespace.kernel.domain.computer.resources.computer_execution_provider_context import (
            seal_computer_execution_provider_context,
        )
        from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
            COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
            ComputerExecutionLimits,
        )

        limits = ComputerExecutionLimits(
            schema_id=COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
            deadline_milliseconds=5_000,
            stdout_bytes=786_432,
            stderr_bytes=786_432,
            argument_count=128,
            argument_bytes=8_192,
            aggregate_argument_bytes=65_536,
            command_line_limit=None,
            command_line_unit="none",
            concurrency=1,
        )
        original_os = self.execution.subprocess.os
        original_read = original_os.read
        original_execute_child = self.execution.subprocess.Popen._execute_child

        for case_index, cause in enumerate(("cancelled", "deadline_exceeded"), 1):
            captured = []
            kills: list[tuple[int, int]] = []
            waits: list[tuple[int, int, int, int]] = []
            global_identity_checks: list[bool] = []
            selector_polls: list[float | None] = []
            postfork = threading.Event()
            host_errors: list[BaseException] = []
            safety_cleanup_used = False
            deadline_ns = time.monotonic_ns() + 5_000_000_000
            control = seal_computer_execution_provider_context(
                operation_id=f"00000000-0000-4000-8000-{case_index:012d}",
                observed_monotonic_ns=time.monotonic_ns(),
                deadline_monotonic_ns=deadline_ns,
                limits=limits,
            )
            policy = self.execution._MacOSExecutionPolicy(
                deadline_monotonic_ns=deadline_ns,
                termination_grace_ns=100_000_000,
                cleanup_grace_ns=600_000_000,
                selector_quantum_ns=10_000_000,
            )

            def captured_spawn(spec, sealed_policy, cancellation_requested):
                launch_clock_calls = 0

                class TracedSelector:
                    def __init__(self) -> None:
                        self._delegate = selectors.DefaultSelector()

                    def register(self, fileobj, events):
                        return self._delegate.register(fileobj, events)

                    def select(self, timeout=None):
                        selector_polls.append(timeout)
                        return self._delegate.select(timeout)

                    def close(self) -> None:
                        self._delegate.close()

                def high_error_pipe() -> tuple[int, int]:
                    read_fd, write_fd = os.pipe()
                    high_read: int | None = None
                    try:
                        high_read = fcntl.fcntl(
                            read_fd,
                            fcntl.F_DUPFD_CLOEXEC,
                            2_048,
                        )
                        high_write = fcntl.fcntl(
                            write_fd,
                            fcntl.F_DUPFD_CLOEXEC,
                            high_read + 1,
                        )
                    except BaseException:
                        if high_read is not None:
                            os.close(high_read)
                        raise
                    finally:
                        os.close(read_fd)
                        os.close(write_fd)
                    return high_read, high_write

                def launch_clock() -> int:
                    nonlocal launch_clock_calls
                    launch_clock_calls += 1
                    if cause == "deadline_exceeded":
                        if launch_clock_calls <= 3:
                            return sealed_policy.deadline_monotonic_ns - 1
                        return sealed_policy.deadline_monotonic_ns
                    return time.monotonic_ns()

                def stalled_read(_fd: int, _count: int) -> bytes:
                    global_identity_checks.append(
                        self.execution.subprocess.os is original_os
                        and self.execution.subprocess.os.read is original_read
                        and self.execution.subprocess.Popen._execute_child
                        is original_execute_child
                    )
                    postfork.set()
                    raise BlockingIOError(errno.EAGAIN, "launch remains unresolved")

                launch_operations = dataclasses.replace(
                    self.execution._REAL_LAUNCH_OPERATIONS,
                    monotonic_ns=launch_clock,
                    selector_factory=TracedSelector,
                    pipe=(
                        high_error_pipe
                        if cause == "deadline_exceeded"
                        else self.execution._REAL_LAUNCH_OPERATIONS.pipe
                    ),
                    read=stalled_read,
                )
                try:
                    return self.execution._spawn_process(
                        spec,
                        sealed_policy,
                        cancellation_requested,
                        _launch_operations=launch_operations,
                    )
                except self.execution._UncertainLaunchFailure as exc:
                    captured.append((exc.evidence, exc.custody))
                    raise

            def traced_kill(pid: int, signal_number: int) -> None:
                kills.append((pid, signal_number))
                os.kill(pid, signal_number)

            def traced_waitpid(pid: int, options: int):
                waited_pid, raw_status = os.waitpid(pid, options)
                waits.append((pid, options, waited_pid, raw_status))
                return waited_pid, raw_status

            operations = dataclasses.replace(
                self.execution._REAL_OPERATIONS,
                spawn=captured_spawn,
                kill=traced_kill,
                waitpid=traced_waitpid,
            )

            def request_cancellation_after_fork() -> None:
                if not postfork.wait(timeout=2):
                    host_errors.append(
                        AssertionError("post-fork launch was not reached")
                    )
                    return
                try:
                    control.request_cancellation()
                except BaseException as exc:
                    host_errors.append(exc)

            host_thread = None
            if cause == "cancelled":
                host_thread = threading.Thread(
                    target=request_cancellation_after_fork,
                    name="sealed-provider-cancellation",
                )
                host_thread.start()

            started = time.monotonic()
            try:
                with control as context:
                    with self.assertRaises(
                        self.execution.LocalMacOSExecutionOutcomeUnknownError
                    ) as raised:
                        with tempfile.TemporaryDirectory() as directory:
                            cwd = Path(directory).resolve()
                            self.execution.execute(
                                self.request(
                                    [
                                        "ready-sleep",
                                        os.fspath(cwd / "ready"),
                                        "5000",
                                        "0",
                                        "0",
                                    ],
                                    cwd=cwd,
                                ),
                                policy=policy,
                                cancellation_requested=context.cancellation_requested,
                                _operations=operations,
                            )
            finally:
                if host_thread is not None:
                    host_thread.join(timeout=2)
                if captured:
                    evidence, custody = captured[0]
                    if custody is not None and not custody.reaped:
                        try:
                            waited_pid, _raw_status = os.waitpid(
                                evidence.exact_pid,
                                os.WNOHANG,
                            )
                        except ChildProcessError:
                            pass
                        else:
                            safety_cleanup_used = True
                            if waited_pid == 0:
                                os.kill(evidence.exact_pid, signal.SIGKILL)
                                os.waitpid(evidence.exact_pid, 0)
            elapsed = time.monotonic() - started

            with self.subTest(cause=cause):
                self.assertEqual([], host_errors)
                self.assertFalse(safety_cleanup_used)
                self.assertLess(elapsed, 2.0)
                self.assertEqual("spawn_uncertain", raised.exception.code)
                self.assertEqual(1, len(captured))
                evidence, custody = captured[0]
                self.assertEqual(cause, evidence.interruption)
                self.assertIsNotNone(custody)
                self.assertTrue(custody.reaped)
                self.assertEqual(evidence.exact_pid, custody.pid)
                self.assertIsNotNone(custody.raw_wait_status)
                self.assertTrue(os.WIFSIGNALED(custody.raw_wait_status))
                self.assertEqual(
                    signal.SIGKILL,
                    os.WTERMSIG(custody.raw_wait_status),
                )
                self.assertEqual([(evidence.exact_pid, signal.SIGKILL)], kills)
                self.assertTrue(global_identity_checks)
                self.assertTrue(all(global_identity_checks))
                self.assertTrue(selector_polls)
                self.assertTrue(
                    all(
                        timeout is not None
                        and 0 <= timeout <= policy.selector_quantum_ns / 1_000_000_000
                        for timeout in selector_polls
                    )
                )
                exact_waits = [item for item in waits if item[2] == evidence.exact_pid]
                self.assertEqual(1, len(exact_waits))
                self.assertEqual(custody.raw_wait_status, exact_waits[0][3])
                self.assertTrue(evidence.selector_closed)
                self.assertTrue(evidence.process.stdout.closed)
                self.assertTrue(evidence.process.stderr.closed)
                self.assertNotIn("_execute_child", evidence.process.__dict__)
                for fd in (
                    evidence.error_pipe_read_fd,
                    evidence.error_pipe_write_fd,
                ):
                    self.assertIn(fd, evidence.closed_fds)
                    with self.assertRaises(OSError) as closed:
                        os.fstat(fd)
                    self.assertEqual(errno.EBADF, closed.exception.errno)
                if cause == "deadline_exceeded":
                    self.assertGreaterEqual(evidence.error_pipe_read_fd, 2_048)
                    self.assertGreaterEqual(evidence.error_pipe_write_fd, 2_048)
                self.assertIs(original_os, self.execution.subprocess.os)
                self.assertIs(original_read, self.execution.subprocess.os.read)
                self.assertIs(
                    original_execute_child,
                    self.execution.subprocess.Popen._execute_child,
                )
                self.assertIsNone(raised.exception.__cause__)
                self.assertIsNone(raised.exception.__context__)


if __name__ == "__main__":
    unittest.main()
