"""Private device folders, the identity record and exclusive locks."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from signal_channel import devices, local_state
from signal_channel.devices import DeviceLock, DeviceUnavailable
from tests.doubles import ACI, NUMBER, isolated_state, link_device


class DeviceTests(unittest.TestCase):
    def test_the_state_folder_is_private_and_outside_every_home(self):
        with isolated_state() as root:
            device = link_device()
            self.assertEqual(device.path.parent, root / "Signal" / "devices")
            for path in (root / "Signal" / "devices", device.path):
                self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o700)
            record = device.path / devices.IDENTITY_FILE
            self.assertEqual(stat.S_IMODE(os.lstat(record).st_mode), 0o600)
            self.assertEqual((device.aci, device.number, device.selector), (ACI, NUMBER, NUMBER))
        if sys.platform == "darwin":  # unchanged, so existing installs keep their keys
            self.assertEqual(
                devices.state_root(),
                Path.home() / "Library" / "Application Support" / "Branespace" / "Signal",
            )
        else:
            self.assertEqual(devices.state_root(), local_state.state_root("Signal"))

    def test_each_os_keeps_keys_in_its_own_per_user_state_folder(self):
        home = str(Path.home())
        for system, environ, expected in (
            (
                "darwin",
                {"XDG_DATA_HOME": "/data/ada"},
                os.path.join(home, "Library", "Application Support", "Branespace", "Signal"),
            ),
            ("linux", {"XDG_DATA_HOME": "/data/ada"}, "/data/ada/branespace/signal"),
            ("linux", {"XDG_DATA_HOME": "data"}, home + "/.local/share/branespace/signal"),
            ("linux", {}, home + "/.local/share/branespace/signal"),
            (
                "win32",
                {"LOCALAPPDATA": "C:\\Users\\ada\\AppData\\Local"},
                "C:\\Users\\ada\\AppData\\Local\\Branespace\\Signal",
            ),
            ("win32", {"LOCALAPPDATA": "AppData"}, home + "\\AppData\\Local\\Branespace\\Signal"),
        ):
            with (
                self.subTest(system=system, environ=environ),
                patch.object(local_state, "_system", return_value=system),
                patch.dict(os.environ, environ),
            ):
                for name in {"XDG_DATA_HOME", "LOCALAPPDATA"} - set(environ):
                    os.environ.pop(name, None)
                self.assertEqual(str(devices.state_root()), expected)
                self.assertEqual(devices.devices_root(), devices.state_root() / "devices")

    def test_posix_folders_are_tightened_and_windows_relies_on_the_profile_acl(self):
        with tempfile.TemporaryDirectory() as folder:
            for system, mode in (("linux", 0o700), ("win32", 0o755)):
                with self.subTest(system=system):
                    path = Path(folder) / system
                    path.mkdir(mode=0o755)
                    path.chmod(0o755)
                    with patch.object(local_state, "_system", return_value=system):
                        self.assertEqual(devices.private_directory(path), path)
                        link = Path(folder) / (system + "-link")
                        link.symlink_to(path)
                        with self.assertRaises(DeviceUnavailable):
                            devices.private_directory(link)
                    self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), mode)

    def test_numberless_accounts_are_selected_by_aci(self):
        with isolated_state():
            self.assertEqual(link_device(number=None).selector, ACI)

    def test_incomplete_and_unexpected_folders(self):
        with isolated_state() as root:
            incomplete = devices.create_device()
            self.assertEqual(devices.scan(), ((), (incomplete,)))
            self.assertIsNone(devices.linked_device())
            (incomplete / devices.IDENTITY_FILE).write_text('{"aci":"x"}')
            with self.assertRaises(DeviceUnavailable):
                devices.scan()
            (incomplete / devices.IDENTITY_FILE).unlink()
            (root / "Signal" / "devices" / "stray").mkdir()
            with self.assertRaises(DeviceUnavailable):
                devices.scan()

    def test_exactly_one_linked_device_with_the_expected_id(self):
        with isolated_state():
            device = link_device()
            self.assertEqual(devices.linked_device(device.device_id).path, device.path)
            with self.assertRaises(DeviceUnavailable):
                devices.linked_device("0" * 32)
            devices.write_identity(devices.create_device(), ACI, NUMBER)
            with self.assertRaises(DeviceUnavailable):
                devices.linked_device()

    def test_locks_are_exclusive_and_forget_removes_everything(self):
        with isolated_state() as root:
            device = link_device()
            with DeviceLock(device.path).acquire(timeout=0):
                with self.assertRaises(DeviceUnavailable):
                    DeviceLock(device.path).acquire(timeout=0.2)
                with self.assertRaises(DeviceUnavailable):
                    devices.remove_all()
            devices.remove_all()
            self.assertEqual(list((root / "Signal" / "devices").iterdir()), [])
            with self.assertRaises(DeviceUnavailable):
                devices.remove_device(root)

    def test_clearing_keeps_only_the_held_lock_file(self):
        with isolated_state() as root:
            path = link_device().path
            (path / "data").mkdir()
            (path / "data" / "account.db").write_text("keys")
            outside = root / "outside.txt"
            outside.write_text("keep")
            (path / "alias").symlink_to(outside)
            with DeviceLock(path).acquire(timeout=0):
                devices.clear_device(path)
                self.assertEqual([entry.name for entry in path.iterdir()], [".lock"])
            self.assertEqual(outside.read_text(), "keep")
            devices.remove_device(path)
            self.assertFalse(path.exists())
            for target in (root, root / "Signal" / "devices"):
                with self.subTest(target=target), self.assertRaises(DeviceUnavailable):
                    devices.clear_device(target)

    def test_windows_junctions_are_never_device_folders(self):
        # A junction is not a symlink to Python, yet it leads elsewhere; POSIX has none.
        with isolated_state():
            path = link_device().path
            with patch.object(Path, "is_junction", lambda self: self == path):
                with self.assertRaises(DeviceUnavailable):
                    devices.scan()
                with self.assertRaises(DeviceUnavailable):
                    devices.linked_device()
                for operation in (devices.clear_device, devices.remove_device):
                    with self.subTest(operation=operation), self.assertRaises(DeviceUnavailable):
                        operation(path)
                with self.assertRaises(DeviceUnavailable):
                    DeviceLock(path).acquire(timeout=0)
            # Nothing was deleted behind it, and no lock file was created through it.
            self.assertEqual([entry.name for entry in path.iterdir()], [devices.IDENTITY_FILE])

    def test_forgetting_removes_a_junction_without_entering_it(self):
        with isolated_state():
            path = link_device().path
            unlinked = []
            with (
                patch.object(Path, "is_junction", lambda self: self == path),
                patch.object(Path, "unlink", lambda self, missing_ok=False: unlinked.append(self)),
            ):
                devices.remove_all()
            self.assertEqual(unlinked, [path])
            self.assertEqual([entry.name for entry in path.iterdir()], [devices.IDENTITY_FILE])

    def test_clearing_removes_a_nested_junction_without_entering_it(self):
        with isolated_state():
            path = link_device().path
            nested = path / "data"
            nested.mkdir()
            (nested / "elsewhere.db").write_text("keep")
            unlinked, unlink = [], Path.unlink

            def removing(self, missing_ok=False):
                # The double records the junction itself and deletes ordinary files.
                if self == nested:
                    unlinked.append(self)
                else:
                    unlink(self, missing_ok=missing_ok)

            with (
                patch.object(Path, "is_junction", lambda self: self == nested),
                patch.object(Path, "unlink", removing),
                DeviceLock(path).acquire(timeout=0),
            ):
                devices.clear_device(path)
            self.assertEqual(unlinked, [nested])
            self.assertEqual((nested / "elsewhere.db").read_text(), "keep")
            self.assertFalse((path / devices.IDENTITY_FILE).exists())

    def test_identity_records_are_validated_before_writing(self):
        with isolated_state():
            path = devices.create_device()
            for aci, number in (("not-an-aci", NUMBER), (ACI, "12345")):
                with self.subTest(aci=aci, number=number), self.assertRaises(ValueError):
                    devices.write_identity(path, aci, number)
            self.assertIsNone(devices.read_identity(path))


if __name__ == "__main__":
    unittest.main()
