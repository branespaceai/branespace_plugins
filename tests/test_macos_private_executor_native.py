from __future__ import annotations

import dataclasses
import os
import pwd
import shutil
import signal
import sys
import tempfile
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
        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
        )
    except (AttributeError, OSError, ValueError):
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
    "an eligible non-root Darwin host is required; a skip is not conformance evidence",
)
class MacOSPrivateExecutorNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.execution = import_private_executor()
        from branespace.kernel.domain.computer_resources import (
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

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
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
        self.assertEqual(1, sum(name == "waitpid" for name, _value in trace))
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

        def denied_signal(_pid: int, signal_number: int) -> None:
            trace.append(("killpg", signal_number))
            raise PermissionError("private signal detail")

        def traced_waitpid(pid: int, options: int):
            trace.append(("waitpid", options))
            return self.execution._REAL_OPERATIONS.waitpid(pid, options)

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
        self.assertEqual([("killpg", signal.SIGTERM), ("waitpid", 0)], trace)

    def test_signal_failure_without_direct_terminal_is_unknown_and_not_retried(
        self,
    ) -> None:
        trace: list[tuple[str, int]] = []
        processes = []

        def captured_spawn(spec):
            process = self.execution._spawn_process(spec)
            processes.append(process)
            return process

        def denied_signal(_pid: int, signal_number: int) -> None:
            trace.append(("killpg", signal_number))
            raise PermissionError("private signal detail")

        def traced_waitpid(pid: int, options: int):
            trace.append(("waitpid", options))
            return self.execution._REAL_OPERATIONS.waitpid(pid, options)

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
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
                            deadline_ms=150,
                            term_grace_ms=50,
                            cleanup_grace_ms=200,
                        ),
                        operations=operations,
                    )
                ready_observed = ready.exists()
            finally:
                if processes and processes[0].returncode is None:
                    process = processes[0]
                    try:
                        self.execution._REAL_OPERATIONS.killpg(
                            process.pid,
                            signal.SIGKILL,
                        )
                    except (ProcessLookupError, PermissionError):
                        pass
                    try:
                        waited_pid, raw_status = os.waitpid(process.pid, 0)
                    except ChildProcessError:
                        pass
                    else:
                        self.assertEqual(process.pid, waited_pid)
                        process.returncode = os.waitstatus_to_exitcode(raw_status)

        self.assertTrue(ready_observed)
        self.assertEqual("termination_unobserved", raised.exception.code)
        self.assertEqual([("killpg", signal.SIGTERM)], trace)
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_parent_side_postfork_spawn_failure_is_unknown_after_effect(self) -> None:
        secret = "private post-fork error-pipe detail"
        real_subprocess_read = self.execution.subprocess.os.read

        def failed_error_pipe_read(_fd: int, _count: int) -> bytes:
            time.sleep(0.1)
            raise OSError(secret)

        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            effect = cwd / "post-fork-effect"
            with (
                patch.object(
                    self.execution.subprocess.os,
                    "read",
                    failed_error_pipe_read,
                ),
                self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised,
            ):
                self.run_probe(
                    ["ready-sleep", os.fspath(effect), "5000", "0", "0"],
                    cwd=cwd,
                    policy=self.policy(
                        deadline_ms=5_000,
                        term_grace_ms=100,
                        cleanup_grace_ms=600,
                    ),
                )
            effect_observed = effect.exists()

        self.assertIs(real_subprocess_read, self.execution._REAL_OPERATIONS.read)
        self.assertTrue(effect_observed)
        self.assertEqual("spawn_uncertain", raised.exception.code)
        self.assertEqual(
            "local macOS execution outcome is unknown",
            str(raised.exception),
        )
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_immediate_postfork_failure_stops_and_reaps_exact_partial_child(
        self,
    ) -> None:
        secret = "private immediate post-fork detail"
        processes = []
        trace: list[tuple[str, int]] = []

        def captured_spawn(spec):
            try:
                return self.execution._spawn_process(spec)
            except self.execution._UncertainLaunchFailure as exc:
                processes.append(exc.process)
                raise

        def traced_kill(pid: int, signal_number: int) -> None:
            trace.append(("kill", signal_number))
            self.execution._REAL_OPERATIONS.kill(pid, signal_number)

        def traced_killpg(pid: int, signal_number: int) -> None:
            trace.append(("killpg", signal_number))
            self.execution._REAL_OPERATIONS.killpg(pid, signal_number)

        def traced_waitpid(pid: int, options: int):
            trace.append(("waitpid", options))
            return self.execution._REAL_OPERATIONS.waitpid(pid, options)

        def failed_error_pipe_read(_fd: int, _count: int) -> bytes:
            raise OSError(secret)

        operations = dataclasses.replace(
            self.execution._REAL_OPERATIONS,
            spawn=captured_spawn,
            kill=traced_kill,
            killpg=traced_killpg,
            waitpid=traced_waitpid,
        )
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            marker = cwd / "possibly-started"
            with (
                patch.object(
                    self.execution.subprocess.os,
                    "read",
                    failed_error_pipe_read,
                ),
                self.assertRaises(
                    self.execution.LocalMacOSExecutionOutcomeUnknownError
                ) as raised,
            ):
                self.run_probe(
                    ["ready-sleep", os.fspath(marker), "5000", "0", "0"],
                    cwd=cwd,
                    policy=self.policy(
                        deadline_ms=5_000,
                        term_grace_ms=100,
                        cleanup_grace_ms=600,
                    ),
                    operations=operations,
                )

        self.assertEqual("spawn_uncertain", raised.exception.code)
        self.assertEqual(1, len(processes))
        self.assertIsNotNone(processes[0])
        self.assertEqual(-signal.SIGKILL, processes[0].returncode)
        self.assertEqual(("kill", signal.SIGKILL), trace[0])
        self.assertEqual(1, sum(name == "kill" for name, _value in trace))
        self.assertEqual(1, sum(name == "waitpid" for name, _value in trace))
        self.assertEqual("waitpid", trace[-1][0])
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)


if __name__ == "__main__":
    unittest.main()
