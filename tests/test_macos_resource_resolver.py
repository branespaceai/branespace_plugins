from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORE_REPO = "/Users/ivansivak/dev/projects/branespace"
CORE_REPO = Path(os.environ.get("BRANESPACE_REPO", DEFAULT_CORE_REPO)).resolve()
PLUGIN_IMPORT_ROOT = PROJECT_ROOT / "plugins" / "provider.computer.local_macos"


def import_resources():
    for path in (CORE_REPO, PLUGIN_IMPORT_ROOT):
        value = str(path)
        if value not in sys.path:
            sys.path.insert(0, value)
    from branespace_computer_local_macos import resources

    return resources


def stat_snapshot(value: object, **overrides: int) -> SimpleNamespace:
    fields = {
        name: getattr(value, name)
        for name in (
            "st_dev",
            "st_ino",
            "st_mode",
            "st_nlink",
            "st_uid",
            "st_gid",
            "st_size",
            "st_mtime_ns",
            "st_ctime_ns",
        )
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


class MacOSResourceResolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.resources = import_resources()

    @unittest.skipUnless(
        sys.platform == "darwin" and os.name == "posix" and os.geteuid() != 0,
        "requires an eligible native macOS current-user host",
    )
    def test_real_provider_owned_resource_is_stable(self) -> None:
        first = self.resources.resolve_local_macos_current_user_resource()
        second = self.resources.resolve_local_macos_current_user_resource()

        self.assertEqual(first, second)
        self.assertEqual("local_macos.current_user", first.provider_resource_id)
        self.assertRegex(first.provider_principal_revision, r"^sha256:[0-9a-f]{64}$")
        self.assertTrue(first.platform_release)
        self.assertTrue(first.platform_build)
        self.assertTrue(first.architecture)
        self.assertEqual("macos", first.platform_family)
        self.assertEqual("current_user", first.principal_class)
        self.assertEqual("trusted_host", first.trust_class)
        self.assertEqual("none", first.containment)
        self.assertEqual("/bin/sh", first.shell_profiles[0].executable)
        self.assertRegex(
            first.shell_profiles[0].executable_revision, r"^sha256:[0-9a-f]{64}$"
        )
        self.assertEqual(120_000, first.limits.deadline_milliseconds)
        self.assertEqual(786_432, first.limits.stdout_bytes)
        self.assertEqual(786_432, first.limits.stderr_bytes)
        self.assertEqual(1, first.limits.concurrency)

    def test_resource_failure_is_fixed_and_does_not_retain_private_detail(self) -> None:
        secret = "private supplementary group failure"
        with (
            patch.object(self.resources.sys, "platform", "darwin"),
            patch.object(self.resources.os, "name", "posix"),
            patch.object(
                self.resources,
                "_principal_authority_tuple",
                side_effect=OSError(secret),
            ),
            self.assertRaises(
                self.resources.LocalMacOSComputerResourceUnavailableError
            ) as raised,
        ):
            self.resources.resolve_local_macos_current_user_resource()

        self.assertEqual(
            "local macOS computer resource is unavailable", str(raised.exception)
        )
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_principal_drift_rejects_the_complete_resource(self) -> None:
        before = (501, 501, 20, 20, (20, 80))
        after = (501, 501, 20, 20, (20, 80, 81))
        with (
            patch.object(self.resources.sys, "platform", "darwin"),
            patch.object(self.resources.os, "name", "posix"),
            patch.object(
                self.resources.os,
                "uname",
                return_value=SimpleNamespace(sysname="Darwin", machine="arm64"),
            ),
            patch.object(
                self.resources,
                "_principal_authority_tuple",
                side_effect=(before, after),
            ),
            patch.object(
                self.resources,
                "_read_system_version",
                return_value={"ProductVersion": "15.5", "ProductBuildVersion": "24F74"},
            ),
            patch.object(
                self.resources,
                "_shell_executable_revision",
                return_value="sha256:" + ("1" * 64),
            ),
            self.assertRaises(
                self.resources.LocalMacOSComputerResourceUnavailableError
            ),
        ):
            self.resources.resolve_local_macos_current_user_resource()

    def test_principal_revision_is_provider_owned_stable_and_domain_separated(
        self,
    ) -> None:
        authority = (501, 501, 20, 20, (20, 80))
        first = self.resources._principal_revision(authority)
        second = self.resources._principal_revision(authority)
        changed = self.resources._principal_revision((501, 501, 20, 20, (20, 80, 81)))

        self.assertEqual(first, second)
        self.assertNotEqual(first, changed)
        with patch.object(
            self.resources,
            "_PRINCIPAL_REVISION_PROTOCOL",
            "ai.branespace.provider.computer.local_macos.principal_revision.v2",
        ):
            migrated_domain = self.resources._principal_revision(authority)
        self.assertNotEqual(first, migrated_domain)

    def test_shell_revision_is_content_bound_stable_and_rejects_writable_code(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "shell"
            executable.write_bytes(b"first-shell-bytes")
            executable.chmod(0o755)
            real_fstat = self.resources.os.fstat

            def root_owned_fstat(descriptor: int) -> SimpleNamespace:
                return stat_snapshot(real_fstat(descriptor), st_uid=0, st_gid=0)

            with patch.object(
                self.resources.os,
                "fstat",
                side_effect=root_owned_fstat,
            ):
                first = self.resources._shell_executable_revision(str(executable))
                second = self.resources._shell_executable_revision(str(executable))
                self.assertEqual(first, second)

                executable.write_bytes(b"other-shell-bytes")
                executable.chmod(0o755)
                changed = self.resources._shell_executable_revision(str(executable))
                self.assertNotEqual(first, changed)

                executable.chmod(0o775)
                with self.assertRaises(
                    self.resources.LocalMacOSComputerResourceUnavailableError
                ):
                    self.resources._shell_executable_revision(str(executable))

                executable.chmod(0o644)
                with self.assertRaises(
                    self.resources.LocalMacOSComputerResourceUnavailableError
                ):
                    self.resources._shell_executable_revision(str(executable))

    def test_shell_revision_rejects_unsafe_or_unusable_system_shell_profile(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "shell"
            executable.write_bytes(b"shell-bytes")
            executable.chmod(0o755)
            observed = executable.stat()
            file_type = observed.st_mode & ~0o7777
            cases = (
                ("user_owned", {"st_uid": 501, "st_gid": 0}),
                (
                    "owner_only_execute",
                    {"st_uid": 0, "st_gid": 0, "st_mode": file_type | 0o700},
                ),
                (
                    "set_user_id",
                    {"st_uid": 0, "st_gid": 0, "st_mode": file_type | 0o4755},
                ),
                (
                    "set_group_id",
                    {"st_uid": 0, "st_gid": 0, "st_mode": file_type | 0o2755},
                ),
            )
            for name, overrides in cases:
                snapshot = stat_snapshot(observed, **overrides)
                with (
                    self.subTest(name=name),
                    patch.object(
                        self.resources.os,
                        "fstat",
                        side_effect=(snapshot, snapshot),
                    ),
                    self.assertRaises(
                        self.resources.LocalMacOSComputerResourceUnavailableError
                    ),
                ):
                    self.resources._shell_executable_revision(str(executable))

    def test_shell_revision_rejects_symlink_and_missing_open_safety_flags(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target"
            target.write_bytes(b"shell-bytes")
            target.chmod(0o755)
            link = Path(directory) / "link"
            link.symlink_to(target)

            with self.assertRaises(
                self.resources.LocalMacOSComputerResourceUnavailableError
            ):
                self.resources._shell_executable_revision(str(link))

            for flag_name in ("O_CLOEXEC", "O_NONBLOCK", "O_NOFOLLOW"):
                with (
                    self.subTest(flag=flag_name),
                    patch.object(self.resources.os, flag_name, 0, create=True),
                    self.assertRaises(
                        self.resources.LocalMacOSComputerResourceUnavailableError
                    ),
                ):
                    self.resources._shell_executable_revision(str(target))

    def test_shell_revision_rejects_empty_and_oversized_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "shell"
            real_fstat = self.resources.os.fstat

            def root_owned_fstat(descriptor: int) -> SimpleNamespace:
                return stat_snapshot(real_fstat(descriptor), st_uid=0, st_gid=0)

            executable.touch()
            executable.chmod(0o755)
            with patch.object(
                self.resources.os,
                "fstat",
                side_effect=root_owned_fstat,
            ):
                with self.assertRaises(
                    self.resources.LocalMacOSComputerResourceUnavailableError
                ):
                    self.resources._shell_executable_revision(str(executable))

                executable.write_bytes(b"x")
                executable.chmod(0o755)
                with executable.open("r+b") as stream:
                    stream.truncate(self.resources._SHELL_EXECUTABLE_MAX_BYTES + 1)
                with self.assertRaises(
                    self.resources.LocalMacOSComputerResourceUnavailableError
                ):
                    self.resources._shell_executable_revision(str(executable))

    def test_shell_revision_rejects_identity_races_and_closes_descriptor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "shell"
            executable.write_bytes(b"shell-bytes")
            executable.chmod(0o755)
            observed = executable.stat()

            before = stat_snapshot(observed, st_uid=0, st_gid=0)
            drifts = (
                ("st_ino", observed.st_ino + 1),
                ("st_nlink", observed.st_nlink + 1),
                ("st_uid", 1),
                ("st_gid", 1),
            )
            for field, changed_value in drifts:
                after_values = vars(before).copy()
                after_values[field] = changed_value
                after = SimpleNamespace(**after_values)
                with (
                    self.subTest(field=field),
                    patch.object(
                        self.resources.os,
                        "fstat",
                        side_effect=(before, after),
                    ),
                    patch.object(
                        self.resources.os,
                        "close",
                        wraps=self.resources.os.close,
                    ) as close,
                    self.assertRaises(
                        self.resources.LocalMacOSComputerResourceUnavailableError
                    ) as raised,
                ):
                    self.resources._shell_executable_revision(str(executable))

                close.assert_called_once()
                self.assertEqual(
                    "local macOS computer resource is unavailable",
                    str(raised.exception),
                )
                self.assertIsNone(raised.exception.__cause__)
                self.assertIsNone(raised.exception.__context__)


if __name__ == "__main__":
    unittest.main()
