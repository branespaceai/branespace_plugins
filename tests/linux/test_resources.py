from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace_computer_local_linux import principal, resources, shell


def status(**changes):
    fields = {
        "Uid": "1000 1000 1000 1000",
        "Gid": "1000 1000 1000 1000",
        "Groups": "1000 1001",
        "CapInh": "0000000000000000",
        "CapPrm": "0000000000000000",
        "CapEff": "0000000000000000",
        "CapBnd": "00000000000000ff",
        "CapAmb": "0000000000000000",
        "NoNewPrivs": "1",
    }
    fields.update(changes)
    return b"Name:\t\xff\n" + b"\n".join(
        f"{key}:\t{value}".encode("ascii") for key, value in fields.items()
    )


class LinuxPrincipalTests(unittest.TestCase):
    def test_complete_thread_principal_is_bounded_and_preserves_scope(self):
        result = principal.parse_status(status())
        self.assertEqual(result[0], (1000,) * 4)
        self.assertEqual(result[2], (1000, 1001))
        self.assertEqual(result[3], (0, 0, 0, 255, 0))
        self.assertNotEqual(
            principal.principal_revision((*result, (1, 2))),
            principal.principal_revision((*result, (1, 3))),
        )
        self.assertEqual(str(principal._STATUS), "/proc/thread-self/status")
        self.assertEqual(principal._NAMESPACE, "/proc/thread-self/ns/user")

    def test_root_saved_filesystem_ids_active_capabilities_and_bad_fields_fail(self):
        for field, value in [
            ("Uid", "0 0 0 0"),
            ("Uid", "1000 1000 0 1000"),
            ("Uid", "1000 1000 1000 0"),
            ("Gid", "1000 1000 0 1000"),
            ("Groups", "1000 1000"),
            ("NoNewPrivs", "2"),
            ("CapInh", "0000000000000001"),
            ("CapEff", "0000000000000001"),
            ("CapPrm", "0000000000000001"),
            ("CapAmb", "0000000000000001"),
            ("CapBnd", "xyz"),
        ]:
            with (
                self.subTest(field=field, value=value),
                self.assertRaises(principal.LinuxPrincipalUnavailable),
            ):
                principal.parse_status(status(**{field: value}))
        for content in (
            status() + b"\nUid: 1000 1000 1000 1000",
            b"x" * 65537,
            status().replace(b"CapEff:", b"NoCaps:"),
            status() + b"\0",
        ):
            with self.assertRaises(principal.LinuxPrincipalUnavailable):
                principal.parse_status(content)

    def test_core_host_and_provider_domains_are_distinct(self):
        from branespace.app.runtime.computer.linux_host import _id_values

        self.assertEqual(_id_values("1000 1001", count=None), principal.parse_status(status())[2])
        self.assertIn("local_linux", principal.principal_revision.__code__.co_consts[1])

    def test_nonlinux_descriptor_fails_without_observing_principal(self):
        with (
            patch.object(resources.sys, "platform", "darwin"),
            patch.object(resources, "observe_principal") as probe,
            self.assertRaises(resources.LocalLinuxComputerResourceUnavailableError),
        ):
            resources.resolve_local_linux_current_user_resource()
        probe.assert_not_called()

    def test_descriptor_principal_drift_fails(self):
        with (
            patch.object(resources.sys, "platform", "linux"),
            patch.object(resources.os, "name", "posix"),
            patch.object(resources, "observe_principal", side_effect=[("before",), ("after",)]),
            patch.object(
                resources.os,
                "uname",
                return_value=SimpleNamespace(
                    sysname="Linux", release="x", version="y", machine="aarch64"
                ),
            ),
            patch.object(
                resources, "observe_shell", return_value=("/usr/bin/dash", "sha256:" + "1" * 64)
            ),
            self.assertRaises(resources.LocalLinuxComputerResourceUnavailableError),
        ):
            resources.resolve_local_linux_current_user_resource()


class LinuxShellTests(unittest.TestCase):
    def test_changed_route_refuses_and_no_fallback(self):
        with (
            patch.object(
                shell.os,
                "lstat",
                return_value=SimpleNamespace(
                    st_dev=1,
                    st_ino=2,
                    st_mode=3,
                    st_nlink=1,
                    st_uid=0,
                    st_gid=0,
                    st_size=1,
                    st_mtime_ns=1,
                    st_ctime_ns=1,
                ),
            ),
            self.assertRaises(shell.LinuxShellUnavailable),
        ):
            shell._check_route((("/bin/sh", (0,) * 9, None),))

    def test_writable_or_setid_executable_rejected(self):
        for mode in (0o100775, 0o104755):
            with self.assertRaises(shell.LinuxShellUnavailable):
                shell._system_owner(SimpleNamespace(st_uid=0, st_gid=0, st_nlink=1, st_mode=mode))
