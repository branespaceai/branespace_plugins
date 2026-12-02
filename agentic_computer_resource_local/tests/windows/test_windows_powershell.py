"""Optional inbox discovery and the exact reviewed Windows PowerShell command."""

import hashlib
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import patch

from branespace.kernel.domain.computer.resources.resource_sealing import (
    revalidate_mounted_computer_resource,
)
from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID as CONTRACT,
)
from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    ComputerExecutionRequest,
    render_windows_msvcrt_command_line,
)
from branespace_computer_local_windows import resources, shell
from branespace_computer_local_windows.errors import WindowsNativeUnavailable
from branespace_computer_local_windows.execution import ExecutionPolicy, execute


class WindowsPowerShellProfileTests(unittest.TestCase):
    def test_only_canonical_local_system_directory_can_select_the_inbox_path(self):
        self.assertEqual(
            str(shell._shell_path(r"D:\Windows\system32")),
            r"D:\Windows\system32\WindowsPowerShell\v1.0\powershell.exe",
        )
        for unsafe in (
            "",
            "System32",
            r"\Windows\System32",
            r"D:relative",
            r"D:\Windows\..\other",
            r"\\server\share\Windows",
            r"\\?\D:\Windows\System32",
            "D:/Windows/System32",
        ):
            with self.subTest(path=unsafe), self.assertRaises(WindowsNativeUnavailable):
                shell._shell_path(unsafe)

    def test_unavailable_shell_preserves_the_registered_direct_computer_resource(self):
        with (
            patch.object(
                resources,
                "observe_native_host",
                return_value=("10.0.26100", "26100", "x86_64", "user"),
            ),
            patch.object(shell, "NativeApi") as native,
            patch.object(shell, "_executable_revision", side_effect=FileNotFoundError),
            patch.dict(os.environ, {"PATH": r"E:\other", "SystemRoot": r"E:\other"}),
        ):
            native.return_value.directory.return_value = r"D:\Windows\System32"
            declaration = resources.resolve_local_windows_current_user_resource()
            self.assertEqual(declaration.shell_profiles, ())
            self.assertEqual(declaration.provider_resource_id, "local_windows.current_user")
            native.return_value.create_process.assert_not_called()

    def test_reparse_nonregular_oversized_and_unidentified_images_are_refused(self):
        regular = SimpleNamespace(
            st_mode=stat.S_IFREG | 0o555,
            st_dev=1,
            st_ino=17,
            st_size=32,
            st_mtime_ns=1,
            st_file_attributes=0,
        )
        for change in (
            {"st_file_attributes": stat.FILE_ATTRIBUTE_REPARSE_POINT},
            {"st_mode": stat.S_IFDIR | 0o755},
            {"st_size": 0},
            {"st_size": shell._MAX_IMAGE_BYTES + 1},
            {"st_ino": 0},
        ):
            with self.subTest(change=change), self.assertRaises(WindowsNativeUnavailable):
                shell._file_identity(SimpleNamespace(**(vars(regular) | change)))
        reparse = SimpleNamespace(
            st_mode=stat.S_IFDIR | 0o755,
            st_ino=17,
            st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
        )
        with (
            patch.object(Path, "lstat", return_value=reparse),
            self.assertRaises(WindowsNativeUnavailable),
        ):
            shell._route(Path.cwd() / "powershell.exe")


@unittest.skipUnless(sys.platform == "win32", "requires the native Windows API and inbox image")
class NativeWindowsPowerShellTests(unittest.TestCase):
    def test_wrong_pe_at_the_expected_relative_path_is_not_advertised(self):
        # A renamed genuine CPython executable is a PE but is not Windows PowerShell.
        with tempfile.TemporaryDirectory() as root:
            path = Path(shell._shell_path(root))
            path.parent.mkdir(parents=True)
            path.write_bytes(Path(sys.executable).read_bytes())
            with patch.object(shell.NativeApi, "directory", return_value=root):
                self.assertEqual(shell.inbox_powershell_profiles(), ())

    def test_reviewed_script_is_one_argument_and_desktop_interprets_its_exact_contents(self):
        (profile,) = resources.resolve_local_windows_current_user_resource().shell_profiles
        self.assertEqual(profile.shell_profile_id, "shell.windows.powershell.desktop.v1")
        self.assertEqual(profile.dialect_id, "shell.powershell.desktop.v1")
        image = Path(profile.executable)
        self.assertEqual(
            profile.executable_revision, "sha256:" + hashlib.sha256(image.read_bytes()).hexdigest()
        )
        self.assertEqual(
            PureWindowsPath(image).parts[-3:], ("WindowsPowerShell", "v1.0", "powershell.exe")
        )
        with tempfile.TemporaryDirectory() as root:
            script = (
                "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
                "$values = @('', 'two words', 'a\"b', 'x\\', 'Český 雪', 'x;y'); "
                "$r = @{edition=$PSVersionTable.PSEdition; values=$values; "
                "argv=[Environment]::GetCommandLineArgs(); raw=[Environment]::CommandLine}; "
                "[Console]::Write((ConvertTo-Json -Compress -InputObject $r))"
            )
            arguments = ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script]
            request = ComputerExecutionRequest.from_payload(
                {
                    "schema_version": 1,
                    "executable": str(image),
                    "arguments": arguments,
                    "cwd": root,
                },
                contract_id=CONTRACT,
            )
            policy = ExecutionPolicy(time.monotonic_ns() + 15_000_000_000)
            result = execute(request, policy=policy, cancellation_requested=lambda: False)
            self.assertEqual(
                (result.outcome, result.payload["termination"]["code"]), ("completed", 0)
            )
            answer = json.loads(result.stdout_bytes)
            self.assertEqual(answer["edition"], "Desktop")
            self.assertEqual(
                answer["raw"],
                render_windows_msvcrt_command_line(request, maximum_utf16_code_units=32767),
            )
            self.assertEqual(answer["argv"], [str(image), *arguments])
            self.assertEqual(answer["values"], ["", "two words", 'a"b', "x\\", "Český 雪", "x;y"])

    def test_mounted_revision_refuses_changed_shell_bytes_before_execution(self):
        from windows_native_support import NativeSupervisor

        fixture = NativeSupervisor()
        self.addCleanup(fixture.close)
        (profile,) = fixture.declaration.shell_profiles
        self.assertIs(
            revalidate_mounted_computer_resource(fixture.mounted, declaration=fixture.declaration),
            fixture.mounted,
        )
        with tempfile.TemporaryDirectory() as root:
            copy = Path(root) / "powershell.exe"
            original = Path(profile.executable).read_bytes()
            copy.write_bytes(original)
            # The disposable copy has no localized MUI member of its own. Exercise
            # the real Windows file identity/hash and the host's stale seal here.
            with patch.object(shell, "_require_inbox_product"):
                self.assertEqual(shell._executable_revision(copy), profile.executable_revision)
                copy.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                observed = shell._executable_revision(copy)
        self.assertNotEqual(observed, profile.executable_revision)
        drift = replace(
            fixture.declaration, shell_profiles=(replace(profile, executable_revision=observed),)
        )
        with self.assertRaisesRegex(ValueError, "declaration drifted"):
            revalidate_mounted_computer_resource(fixture.mounted, declaration=drift)
