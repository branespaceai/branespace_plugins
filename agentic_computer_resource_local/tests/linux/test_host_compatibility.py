"""Passive checks for the packaged Linux trusted-host provider."""

from __future__ import annotations

import errno
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace_computer_local_linux import host_compatibility as compatibility


def identity(machine):
    return (
        "cpython",
        (3, 14, 8, "final", 0),
        ("main", "date"),
        f"cpython-314-{machine}-linux-gnu",
        0,
        0,
    )


class NativeProcessCompatibilityTests(unittest.TestCase):
    def test_large_executable_is_measured_once_and_its_identity_change_rechecks_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            subject = Path(temporary) / "fixture"
            with subject.open("wb") as stream:
                stream.truncate(9 * 1024 * 1024)
            with (
                patch.object(compatibility, "_RUNNING_EXECUTABLE", subject),
                patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as measurement,
            ):
                first = compatibility._packaged_executable()
                self.assertEqual(compatibility._packaged_executable(), first)
                measurement.assert_called_once()
                before = subject.stat()
                with subject.open("r+b") as stream:
                    stream.write(b"changed")
                os.utime(subject, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
                self.assertNotEqual(compatibility._packaged_executable(), first)
                self.assertEqual(measurement.call_count, 2)

    def test_wait_probe_uses_only_own_pid_and_requires_kernel_echild(self):
        target = SimpleNamespace(
            P_PID=1,
            WEXITED=4,
            WNOHANG=1,
            WNOWAIT=8,
            getpid=lambda: 17,
            waitid=Mock(side_effect=ChildProcessError(errno.ECHILD, "expected")),
            waitpid=Mock(side_effect=ChildProcessError(errno.ECHILD, "expected")),
        )
        with patch.object(compatibility, "os", target):
            self.assertTrue(compatibility._wait_primitives_available())
            target.waitid.assert_called_once_with(
                target.P_PID, 17, target.WEXITED | target.WNOHANG | target.WNOWAIT
            )
            target.waitpid.assert_called_once_with(17, target.WNOHANG)
            target.waitid.side_effect = None
            target.waitid.return_value = None
            self.assertFalse(compatibility._wait_primitives_available())
            target.waitpid.assert_called_once()
            target.waitid.side_effect = ChildProcessError(errno.ECHILD, "expected")
            target.waitpid.side_effect = None
            target.waitpid.return_value = (0, 0)
            self.assertFalse(compatibility._wait_primitives_available())
            target.waitpid.side_effect = ChildProcessError(errno.EPERM, "unexpected")
            self.assertFalse(compatibility._wait_primitives_available())

    def test_native_interpreter_bytes_and_abi_are_bound_to_the_machine(self):
        observed = (
            ("x86_64", "1fd534136499c05c3031d9453d279b257e225072341c68a1d0c4b30b96dc5d17"),
            ("aarch64", "0e473f6ddc7f9a99b4197c8c051452f6c483f96f18e847e674378048b580c42d"),
            ("aarch64", "8f054f13aeac907126ad34d8f0068e9b952686399f19d7d62e634bf6b28ada9d"),
        )
        for machine, digest in observed:
            with (
                self.subTest(machine=machine, digest=digest),
                patch.object(compatibility, "_packaged_executable", return_value=digest),
            ):
                self.assertTrue(
                    compatibility.packaged_interpreter_matches(identity(machine), machine)
                )
                foreign = "x86_64" if machine == "aarch64" else "aarch64"
                self.assertFalse(
                    compatibility.packaged_interpreter_matches(identity(foreign), foreign)
                )
        base = identity("x86_64")
        for drift in (
            ("pypy", *base[1:]),
            (base[0], (3, 13, 8, "final", 0), *base[2:]),
            (base[0], (3, 14, 8, "alpha", 1), *base[2:]),
            (*base[:3], "cpython-314-aarch64-linux-gnu", *base[4:]),
            (*base[:4], 1, 0),
            (*base[:4], 0, 1),
        ):
            with (
                self.subTest(drift=drift),
                patch.object(compatibility, "_packaged_executable") as exe,
            ):
                self.assertFalse(compatibility.packaged_interpreter_matches(drift, "x86_64"))
                exe.assert_not_called()
        with patch.object(compatibility, "_packaged_executable", return_value="0" * 64):
            self.assertFalse(compatibility.packaged_interpreter_matches(base, "x86_64"))
        self.assertFalse(compatibility.packaged_interpreter_matches(base, "riscv64"))

    def test_permission_and_wait_probes_start_no_payload_or_signal_delivery(self):
        with (
            patch.object(compatibility, "_wait_primitives_available", return_value=True),
            patch.object(os, "getpid", return_value=7),
            patch.object(compatibility.os, "kill") as signal_one,
            patch.object(compatibility.os, "killpg") as signal_group,
            patch.object(os, "fork", side_effect=AssertionError),
            patch("subprocess.Popen", side_effect=AssertionError),
        ):
            self.assertTrue(compatibility.process_primitives_available())
            signal_one.assert_called_once_with(os.getpid(), 0)
            signal_group.assert_called_once_with(os.getpid(), 0)

    def test_group_lookup_uses_only_own_pid_and_accepts_a_group_not_yet_created(self):
        for pid, checked_group in ((7, True), (1, False)):
            with (
                self.subTest(pid=pid),
                patch.object(os, "getpid", return_value=pid),
                patch.object(os, "getpgrp", side_effect=AssertionError),
                patch.object(os, "kill") as signal_one,
                patch.object(
                    os, "killpg", side_effect=ProcessLookupError(errno.ESRCH, "absent")
                ) as signal_group,
            ):
                self.assertTrue(compatibility._signal_primitives_available())
                signal_one.assert_called_once_with(pid, 0)
                if checked_group:
                    signal_group.assert_called_once_with(pid, 0)
                else:
                    signal_group.assert_not_called()

    def test_wait_or_signal_permissions_refuse_before_allocating_descriptors(self):
        for waits, signal_error in ((False, None), (True, PermissionError)):
            with (
                self.subTest(waits=waits, signal=signal_error),
                patch.object(compatibility, "_wait_primitives_available", return_value=waits),
                patch.object(os, "getpid", return_value=7),
                patch.object(os, "kill") as signal_one,
                patch.object(os, "killpg", side_effect=signal_error),
                patch.object(os, "pipe") as pipe,
            ):
                if waits:
                    with self.assertRaises(PermissionError):
                        compatibility.process_primitives_available()
                else:
                    self.assertFalse(compatibility.process_primitives_available())
                    signal_one.assert_not_called()
                pipe.assert_not_called()

    def test_selector_refusal_closes_both_private_descriptors(self):
        read_fd, write_fd = os.pipe()
        with (
            patch.object(compatibility, "_wait_primitives_available", return_value=True),
            patch.object(os, "kill"),
            patch.object(os, "killpg"),
            patch.object(os, "pipe", return_value=(read_fd, write_fd)),
            patch.object(compatibility.selectors, "DefaultSelector", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            compatibility.process_primitives_available()
        for fd in (read_fd, write_fd):
            with self.assertRaises(OSError) as raised:
                os.fstat(fd)
            self.assertEqual(raised.exception.errno, errno.EBADF)
