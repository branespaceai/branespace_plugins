"""Ubuntu native admission remains independent of per-operation binding and consent."""

from __future__ import annotations

import errno
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace_computer_local_linux import runtime, ubuntu
from test_runtime import Registration


def identity(machine):
    return (
        "cpython",
        (3, 14, 8, "final", 0),
        ("main", "build"),
        f"cpython-314-{machine}-linux-gnu",
        0,
        0,
    )


def kernel(machine, release="7.0.0-1020-azure", build="#21~24.04.2-Ubuntu SMP PREEMPT"):
    return ("Linux", release, build, machine)


class UbuntuAdmissionTests(unittest.TestCase):
    def test_large_executable_is_measured_once_and_its_identity_change_rechecks_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            subject = Path(temporary) / "fixture"
            with subject.open("wb") as stream:
                stream.truncate(9 * 1024 * 1024)
            with (
                patch.object(ubuntu, "_RUNNING_EXECUTABLE", subject),
                patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as measurement,
            ):
                first = ubuntu._packaged_executable()
                self.assertEqual(ubuntu._packaged_executable(), first)
                measurement.assert_called_once()
                before = subject.stat()
                with subject.open("r+b") as stream:
                    stream.write(b"changed")
                os.utime(subject, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
                self.assertNotEqual(ubuntu._packaged_executable(), first)
                self.assertEqual(measurement.call_count, 2)

    def test_packaged_binaries_recognize_examined_kernel_and_same_series_security_update(self):
        for machine, executable in (
            ("x86_64", "1fd534136499c05c3031d9453d279b257e225072341c68a1d0c4b30b96dc5d17"),
            ("aarch64", "0e473f6ddc7f9a99b4197c8c051452f6c483f96f18e847e674378048b580c42d"),
        ):
            for release, build in (
                ("7.0.0-1020-azure", "#21~24.04.2-Ubuntu SMP PREEMPT"),
                ("7.0.0-1021-azure", "#22~24.04.3-Ubuntu SMP PREEMPT"),
            ):
                with (
                    self.subTest(machine=machine, release=release),
                    patch.object(ubuntu, "_packaged_executable", return_value=executable),
                    patch.object(ubuntu, "_vendor_release", return_value=True),
                    patch.object(ubuntu, "_wait_primitives_available", return_value=True),
                ):
                    self.assertTrue(
                        ubuntu.matches(identity(machine), kernel(machine, release, build))
                    )

    def test_unexamined_abi_series_flavour_and_ubuntu_release_are_refused(self):
        base = identity("x86_64")
        os_kernel = kernel("x86_64")
        observations = [
            (("pypy", *base[1:]), os_kernel),
            ((base[0], (3, 14, 9, "final", 0), *base[2:]), os_kernel),
            ((*base[:3], "cpython-314-aarch64-linux-gnu", *base[4:]), os_kernel),
            ((*base[:4], 1, 0), os_kernel),
            ((*base[:4], 0, 1), os_kernel),
            (base, kernel("riscv64")),
            (base, kernel("x86_64", "7.0.0-1019-azure")),
            (base, kernel("x86_64", "7.0.0-1021-generic")),
            (base, kernel("x86_64", "7.1.0-1021-azure")),
            (base, kernel("x86_64", build="#27~26.04.1-Ubuntu SMP")),
            (base, kernel("x86_64", build="#21 SMP PREEMPT")),
        ]
        with patch.object(ubuntu, "_vendor_release") as vendor:
            for python, coordinates in observations:
                with self.subTest(python=python, coordinates=coordinates):
                    self.assertFalse(ubuntu.matches(python, coordinates))
            vendor.assert_not_called()

    def test_failed_host_facts_contribute_no_callback(self):
        machine = "x86_64"
        _, release, version, _ = kernel(machine)
        for vendor, binary, waits, ordinary, launcher in (
            (False, ubuntu._EXECUTABLES[machine], True, True, True),
            (True, ubuntu._EXECUTABLES["aarch64"], True, True, True),
            (True, ubuntu._EXECUTABLES[machine], False, True, True),
            (True, ubuntu._EXECUTABLES[machine], True, False, True),
            (True, ubuntu._EXECUTABLES[machine], True, True, False),
        ):
            registration = Registration()
            with (
                self.subTest(
                    vendor=vendor, binary=binary, waits=waits, ordinary=ordinary, launcher=launcher
                ),
                patch.object(runtime.sys, "platform", "linux"),
                patch.object(runtime.os, "name", "posix"),
                patch.object(
                    runtime.os,
                    "uname",
                    return_value=SimpleNamespace(
                        sysname="Linux", release=release, version=version, machine=machine
                    ),
                ),
                patch.object(
                    runtime, "_observe_interpreter_identity", return_value=identity(machine)
                ),
                patch.object(
                    runtime, "observe_principal", side_effect=None if ordinary else ValueError
                ),
                patch.object(ubuntu, "_vendor_release", return_value=vendor),
                patch.object(ubuntu, "_packaged_executable", return_value=binary),
                patch.object(ubuntu, "_wait_primitives_available", return_value=waits),
                patch(
                    "branespace_computer_local_linux.launch._qualified_popen_launch_implementation",
                    return_value=launcher,
                ),
                self.assertRaises(runtime.LocalLinuxProviderUnavailableError),
            ):
                runtime.register(registration)
            self.assertEqual(registration.calls, [])

    def test_vendor_identity_requires_single_literal_id_and_version_and_system_path(self):
        content = b'NAME="Ubuntu"\nID=ubuntu\nVERSION_ID="24.04"\n'
        self.assertTrue(ubuntu._ubuntu_version(content))
        for value in (
            content + b"ID=ubuntu\n",
            content.replace(b"ID=ubuntu", b"ID=debian"),
            content.replace(b"24.04", b"26.04"),
            content.replace(b"ID=ubuntu", b"ID=$ENV"),
        ):
            self.assertFalse(ubuntu._ubuntu_version(value))
        for mode, owner in ((0o40777, 0), (0o40755, 1000), (0o120777, 0)):
            with patch.object(
                ubuntu.os,
                "stat",
                return_value=SimpleNamespace(st_mode=mode, st_uid=owner, st_gid=0),
            ):
                self.assertFalse(ubuntu._vendor_release())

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
        with patch.object(ubuntu, "os", target):
            self.assertTrue(ubuntu._wait_primitives_available())
            target.waitid.assert_called_once_with(
                target.P_PID, 17, target.WEXITED | target.WNOHANG | target.WNOWAIT
            )
            target.waitpid.assert_called_once_with(17, target.WNOHANG)
            target.waitid.side_effect = None
            target.waitid.return_value = None
            self.assertFalse(ubuntu._wait_primitives_available())
            target.waitpid.assert_called_once()
