"""Linux distribution admission remains independent of per-operation binding and consent."""

from __future__ import annotations

import errno
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace_computer_local_linux import distributions, runtime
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


class LinuxDistributionAdmissionTests(unittest.TestCase):
    def test_large_executable_is_measured_once_and_its_identity_change_rechecks_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            subject = Path(temporary) / "fixture"
            with subject.open("wb") as stream:
                stream.truncate(9 * 1024 * 1024)
            with (
                patch.object(distributions, "_RUNNING_EXECUTABLE", subject),
                patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as measurement,
            ):
                first = distributions._packaged_executable()
                self.assertEqual(distributions._packaged_executable(), first)
                measurement.assert_called_once()
                before = subject.stat()
                with subject.open("r+b") as stream:
                    stream.write(b"changed")
                os.utime(subject, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
                self.assertNotEqual(distributions._packaged_executable(), first)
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
                    patch.object(distributions, "_packaged_executable", return_value=executable),
                    patch.object(
                        distributions, "_vendor_release", return_value=("ubuntu", "24.04")
                    ),
                    patch.object(distributions, "_wait_primitives_available", return_value=True),
                ):
                    self.assertTrue(
                        distributions.matches(identity(machine), kernel(machine, release, build))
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
            (base, kernel("x86_64", "7.0.0-30-generic")),
            (identity("aarch64"), kernel("aarch64", "7.0.0-31-generic")),
            (base, kernel("x86_64", "7.0.0-31-virtual")),
            (base, kernel("x86_64", "7.1.0-1021-azure")),
            (base, kernel("x86_64", build="#27~26.04.1-Ubuntu SMP")),
            (base, kernel("x86_64", build="#21 SMP PREEMPT")),
        ]
        with patch.object(distributions, "_vendor_release") as vendor:
            for python, coordinates in observations:
                with self.subTest(python=python, coordinates=coordinates):
                    self.assertFalse(distributions.matches(python, coordinates))
            vendor.assert_not_called()

    def test_failed_host_facts_contribute_no_callback(self):
        machine = "x86_64"
        _, release, version, _ = kernel(machine)
        for vendor, binary, waits, ordinary, launcher in (
            (False, distributions._EXECUTABLES[machine], True, True, True),
            (True, distributions._EXECUTABLES["aarch64"], True, True, True),
            (True, distributions._EXECUTABLES[machine], False, True, True),
            (True, distributions._EXECUTABLES[machine], True, False, True),
            (True, distributions._EXECUTABLES[machine], True, True, False),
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
                patch.object(
                    distributions,
                    "_vendor_release",
                    return_value=("ubuntu", "24.04") if vendor else None,
                ),
                patch.object(distributions, "_packaged_executable", return_value=binary),
                patch.object(distributions, "_wait_primitives_available", return_value=waits),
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
        self.assertEqual(distributions._distribution(content), ("ubuntu", "24.04"))
        for value in (
            content + b"ID=ubuntu\n",
            content.replace(b"ID=ubuntu", b"ID=debian"),
            content.replace(b"24.04", b"26.04"),
            content.replace(b"ID=ubuntu", b"ID=$ENV"),
        ):
            self.assertIsNone(distributions._distribution(value))
        for mode, owner in ((0o40777, 0), (0o40755, 1000), (0o120777, 0)):
            with patch.object(
                distributions.os,
                "stat",
                return_value=SimpleNamespace(st_mode=mode, st_uid=owner, st_gid=0),
            ):
                self.assertFalse(distributions._vendor_release())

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
        with patch.object(distributions, "os", target):
            self.assertTrue(distributions._wait_primitives_available())
            target.waitid.assert_called_once_with(
                target.P_PID, 17, target.WEXITED | target.WNOHANG | target.WNOWAIT
            )
            target.waitpid.assert_called_once_with(17, target.WNOHANG)
            target.waitid.side_effect = None
            target.waitid.return_value = None
            self.assertFalse(distributions._wait_primitives_available())
            target.waitpid.assert_called_once()

    def test_enterprise_kernel_requires_the_examined_stream_vendor_and_architecture(self):
        distro = (
            b'NAME="CentOS Stream"\nID="centos"\nPLATFORM_ID="platform:el10"\nVERSION_ID="10"\n'
        )
        self.assertEqual(distributions._distribution(distro), ("centos", "10"))
        for alternative in (
            distro.replace(b'"centos"', b'"rhel"'),
            distro.replace(b"CentOS Stream", b"CentOS Linux"),
            distro.replace(b"platform:el10", b"platform:el9"),
            distro.replace(b'"10"', b'"11"'),
        ):
            self.assertIsNone(distributions._distribution(alternative))
        version = "#1 SMP PREEMPT_DYNAMIC Thu Nov 12 10:17:40 UTC 2026"
        for machine, release, os_release, eligible in (
            ("aarch64", "6.12.0-284.el10.aarch64", ("centos", "10"), True),
            ("aarch64", "6.12.0-285.el10.aarch64", ("centos", "10"), True),
            ("aarch64", "6.12.0-283.el10.aarch64", ("centos", "10"), False),
            ("aarch64", "6.12.0-284.el10.aarch64", ("ubuntu", "24.04"), False),
            ("aarch64", "6.12.0-284.el9.aarch64", ("centos", "10"), False),
            ("aarch64", "6.12.0-284.el10.x86_64", ("centos", "10"), False),
            ("x86_64", "6.12.0-284.el10.x86_64", ("centos", "10"), True),
            ("x86_64", "6.12.0-284.el10.aarch64", ("centos", "10"), False),
        ):
            with (
                self.subTest(machine=machine, release=release, distro=os_release),
                patch.object(distributions, "_vendor_release", return_value=os_release),
                patch.object(
                    distributions,
                    "_packaged_executable",
                    return_value=distributions._EXECUTABLES[machine],
                ),
                patch.object(distributions, "_wait_primitives_available", return_value=True),
            ):
                self.assertIs(
                    distributions.matches(identity(machine), kernel(machine, release, version)),
                    eligible,
                )

    def test_red_hat_enterprise_linux_requires_its_exact_vendor_kernel_and_architecture(self):
        vendor = b'ID="rhel"\nVERSION_ID="10.3"\nNAME="Red Hat Enterprise Linux"\nPLATFORM_ID="platform:el10"\n'
        self.assertEqual(distributions._distribution(vendor), ("rhel", "10.3"))
        for changed in (
            vendor.replace(b'"rhel"', b'"centos"'),
            vendor.replace(b'"10.3"', b'"10.2"'),
            vendor.replace(b"Red Hat Enterprise Linux", b"CentOS Stream"),
            vendor.replace(b"platform:el10", b"platform:el9"),
            vendor + b"ID=rhel\n",
        ):
            self.assertIsNone(distributions._distribution(changed))
        release = "6.12.0-264.14.1.el10_3.x86_64"
        build = "#1 SMP PREEMPT_DYNAMIC Sun Nov  1 20:26:12 EST 2026"
        for machine, reported, signature, distro, executable, waits, eligible in (
            ("x86_64", release, build, ("rhel", "10.3"), "x86_64", True, True),
            ("aarch64", release, build, ("rhel", "10.3"), "aarch64", True, False),
            (
                "x86_64",
                release.replace(".14.1.", ".14.2."),
                build,
                ("rhel", "10.3"),
                "x86_64",
                True,
                False,
            ),
            ("x86_64", release, build + " modified", ("rhel", "10.3"), "x86_64", True, False),
            ("x86_64", release, build, ("centos", "10"), "x86_64", True, False),
            ("x86_64", release, build, ("rhel", "10.3"), "aarch64", True, False),
            ("x86_64", release, build, ("rhel", "10.3"), "x86_64", False, False),
        ):
            with (
                self.subTest(
                    machine=machine,
                    release=reported,
                    build=signature,
                    distro=distro,
                    executable=executable,
                    waits=waits,
                ),
                patch.object(distributions, "_vendor_release", return_value=distro),
                patch.object(
                    distributions,
                    "_packaged_executable",
                    return_value=distributions._EXECUTABLES[executable],
                ),
                patch.object(distributions, "_wait_primitives_available", return_value=waits),
            ):
                self.assertIs(
                    distributions.matches(identity(machine), kernel(machine, reported, signature)),
                    eligible,
                )

    def test_ubuntu_desktop_generic_uses_the_real_shortened_build_and_separate_abi_floor(self):
        build = "#31~24.04.1-Ubuntu SMP PREEMPT_DYNAMIC Mon Aug 10 09:38:02 UTC 2"
        machine = "x86_64"
        with (
            patch.object(distributions, "_vendor_release", return_value=("ubuntu", "24.04")),
            patch.object(
                distributions,
                "_packaged_executable",
                return_value=distributions._EXECUTABLES[machine],
            ),
            patch.object(distributions, "_wait_primitives_available", return_value=True),
        ):
            for release in ("7.0.0-31-generic", "7.0.0-32-generic"):
                with self.subTest(release=release):
                    self.assertTrue(
                        distributions.matches(identity(machine), kernel(machine, release, build))
                    )
