"""Private device folders in a temporary state root; no real keys are read."""

from __future__ import annotations

import json
import os
import stat
import unittest
from pathlib import Path
from unittest import mock

from tests.doubles import FakeMsvcrt, isolated_state, linked_device
from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel import devices, local_state
from whatsapp_channel.devices import DeviceLock, DeviceUnavailable


class DeviceTests(unittest.TestCase):
    def test_private_directories_are_owned_0700_and_never_symlinks(self):
        with isolated_state() as root:
            path = devices.private_directory(root / "devices")
            self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o700)
            path.chmod(0o755)
            devices.private_directory(path)
            self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o700)
            os.symlink(path, root / "alias")
            with self.assertRaises(DeviceUnavailable):
                devices.private_directory(root / "alias")

    def test_identity_is_read_exactly_or_not_at_all(self):
        with isolated_state() as root:
            path = linked_device(root)
            self.assertEqual(devices.read_identity(path), (ACCOUNT, LID))
            path_without_lid = linked_device(root, lid="", device_id="1" * 32)
            self.assertEqual(devices.read_identity(path_without_lid), (ACCOUNT, ""))
            creds = path / "creds.json"
            for text, expected in (
                (json.dumps({"noiseKey": {}}), None),
                (json.dumps({"me": {"name": "x"}}), None),
            ):
                creds.write_text(text)
                self.assertIs(devices.read_identity(path), expected)
            for text in (
                "not json",
                '{"me":{"id":"1"},"me":{}}',
                json.dumps({"me": {"id": "420@g.us"}}),
                json.dumps({"me": {"id": ACCOUNT, "lid": ACCOUNT}}),
            ):
                with self.subTest(text=text), self.assertRaises(DeviceUnavailable):
                    creds.write_text(text)
                    devices.read_identity(path)
            creds.unlink()
            self.assertIsNone(devices.read_identity(path))
            os.symlink("/etc/hosts", creds)
            with self.assertRaises(DeviceUnavailable):
                devices.read_identity(path)

    def test_scan_distinguishes_linked_incomplete_and_unexpected(self):
        with isolated_state() as root:
            self.assertEqual(devices.scan(), ((), ()))
            linked = linked_device(root)
            incomplete = devices.create_device()
            (root / "devices" / ".DS_Store").write_text("")
            found, partial = devices.scan()
            self.assertEqual([item.path for item in found], [linked])
            self.assertEqual(partial, (incomplete,))
            self.assertEqual(devices.linked_device().device_id, linked.name)
            with self.assertRaises(DeviceUnavailable):
                devices.linked_device("f" * 32)
            linked_device(root, device_id="2" * 32)
            with self.assertRaises(DeviceUnavailable):
                devices.linked_device()
            (root / "devices" / "unexpected").mkdir()
            with self.assertRaises(DeviceUnavailable):
                devices.scan()

    def test_removal_is_confined_to_device_folders(self):
        with isolated_state() as root:
            path = linked_device(root)
            for target in (root, root / "devices", root / "devices" / "not-a-device"):
                with self.subTest(target=target), self.assertRaises(DeviceUnavailable):
                    devices.remove_device(target)
            devices.remove_device(path)
            self.assertFalse(path.exists())

    def test_remove_all_refuses_a_device_in_use(self):
        with isolated_state() as root:
            path = linked_device(root)
            (root / "devices" / "stray").write_text("")
            with DeviceLock(path).acquire():
                with self.assertRaises(DeviceUnavailable):
                    devices.remove_all()
            devices.remove_all()
            self.assertEqual(list((root / "devices").iterdir()), [])

    def test_windows_junctions_are_never_device_folders(self):
        # A junction is not a symlink to Python, yet it leads elsewhere; POSIX has none.
        with isolated_state() as root:
            path = linked_device(root)
            with mock.patch.object(Path, "is_junction", lambda self: self == path):
                with self.assertRaises(DeviceUnavailable):
                    devices.scan()
                for operation in (devices.clear_device, devices.remove_device):
                    with self.subTest(operation=operation), self.assertRaises(DeviceUnavailable):
                        operation(path)
            self.assertTrue((path / "creds.json").exists())

    def test_forgetting_removes_a_junction_without_entering_it(self):
        with isolated_state() as root:
            path = linked_device(root)
            unlinked = []
            with (
                mock.patch.object(Path, "is_junction", lambda self: self == path),
                mock.patch.object(
                    Path, "unlink", lambda self, missing_ok=False: unlinked.append(self)
                ),
            ):
                devices.remove_all()
            self.assertEqual(unlinked, [path])
            # No lock file was created through it and nothing behind it was deleted.
            self.assertEqual([entry.name for entry in path.iterdir()], ["creds.json"])

    def test_clearing_keeps_only_the_held_lock_file(self):
        with isolated_state() as root:
            path = linked_device(root)
            (path / "pre-key-1.json").write_text("{}")
            (path / "nested").mkdir()
            outside = root / "outside.json"
            outside.write_text("keep")
            (path / "alias.json").symlink_to(outside)
            with DeviceLock(path).acquire():
                devices.clear_device(path)
                self.assertEqual([entry.name for entry in path.iterdir()], [".lock"])
            self.assertEqual(outside.read_text(), "keep")
            devices.remove_device(path)
            self.assertFalse(path.exists())
            for target in (root, root / "devices"):
                with self.subTest(target=target), self.assertRaises(DeviceUnavailable):
                    devices.clear_device(target)

    def test_clearing_removes_a_nested_junction_without_entering_it(self):
        with isolated_state() as root:
            path = linked_device(root)
            nested = path / "data"
            nested.mkdir()
            (nested / "elsewhere.json").write_text("keep")
            unlinked, unlink = [], Path.unlink

            def removing(self, missing_ok=False):
                # The double records the junction itself and deletes ordinary files.
                if self == nested:
                    unlinked.append(self)
                else:
                    unlink(self, missing_ok=missing_ok)

            with (
                mock.patch.object(Path, "is_junction", lambda self: self == nested),
                mock.patch.object(Path, "unlink", removing),
                DeviceLock(path).acquire(timeout=0),
            ):
                devices.clear_device(path)
            self.assertEqual(unlinked, [nested])
            self.assertEqual((nested / "elsewhere.json").read_text(), "keep")
            self.assertFalse((path / "creds.json").exists())

    def test_windows_lock_branch_is_exclusive_too(self):
        with (
            isolated_state() as root,
            mock.patch.object(local_state, "_system", return_value="win32"),
            mock.patch.object(local_state, "msvcrt", FakeMsvcrt()),
            mock.patch.object(local_state, "fcntl", None),
        ):
            path = linked_device(root)
            first = DeviceLock(path).acquire()
            with self.assertRaises(DeviceUnavailable) as caught:
                DeviceLock(path).acquire(timeout=0)
            self.assertEqual(str(caught.exception), "device_busy")
            first.release()
            DeviceLock(path).acquire().release()

    def test_lock_is_exclusive_until_released(self):
        with isolated_state() as root:
            path = linked_device(root)
            first = DeviceLock(path).acquire()
            with self.assertRaises(DeviceUnavailable):
                DeviceLock(path).acquire(timeout=0.2)
            first.release()
            DeviceLock(path).acquire().release()


class StateRootTests(unittest.TestCase):
    def root(self, system, environ, home):
        with (
            mock.patch.object(local_state, "_system", return_value=system),
            mock.patch.object(local_state.Path, "home", return_value=Path(home)),
            mock.patch.dict(os.environ, environ, clear=True),
        ):
            return devices.state_root(), devices.devices_root()

    def test_macos_keeps_the_existing_folder(self):
        state, folder = self.root("darwin", {}, "/Users/ada")
        self.assertEqual(state, Path("/Users/ada/Library/Application Support/Branespace/WhatsApp"))
        self.assertEqual(folder, state / "devices")

    def test_linux_uses_the_xdg_data_folder(self):
        self.assertEqual(
            self.root("linux", {}, "/home/ada")[0],
            Path("/home/ada/.local/share/branespace/whatsapp"),
        )
        self.assertEqual(
            self.root("linux", {"XDG_DATA_HOME": "/data/ada"}, "/home/ada")[0],
            Path("/data/ada/branespace/whatsapp"),
        )

    def test_windows_uses_local_app_data(self):
        state, _ = self.root(
            "win32", {"LOCALAPPDATA": "C:\\Users\\ada\\AppData\\Local"}, "C:\\Users\\ada"
        )
        self.assertEqual(str(state), "C:\\Users\\ada\\AppData\\Local\\Branespace\\WhatsApp")


if __name__ == "__main__":
    unittest.main()
