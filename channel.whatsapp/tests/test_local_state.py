"""State location, private folders and the cross-process file lock."""

from __future__ import annotations

import contextlib
import os
import stat
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.doubles import PY, ROOT, FakeMsvcrt
from whatsapp_channel import local_state
from whatsapp_channel.local_state import (
    FileLock,
    LockBusy,
    StateUnavailable,
    open_private_file,
    private_directory,
    secure_open_flags,
    state_root,
)

LOCKER = """
import sys
sys.path.insert(0, {root!r})
from whatsapp_channel.local_state import FileLock, LockBusy
try:
    FileLock(__import__("pathlib").Path(sys.argv[1])).acquire(timeout=float(sys.argv[2]))
    print("acquired")
except LockBusy:
    print("busy")
"""


def on(system):
    return mock.patch.object(local_state, "_system", return_value=system)


class StateRootTest(unittest.TestCase):
    def test_macos_location_is_unchanged(self):
        with on("darwin"), mock.patch.object(Path, "home", return_value=Path("/Users/ada")):
            self.assertEqual(
                state_root("WhatsApp"),
                Path("/Users/ada/Library/Application Support/Branespace/WhatsApp"),
            )

    def test_linux_follows_xdg_data_home_only_when_absolute(self):
        with on("linux"), mock.patch.object(Path, "home", return_value=Path("/home/ada")):
            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/data/ada"}):
                self.assertEqual(state_root("Signal"), Path("/data/ada/branespace/signal"))
            for value in ("relative/share", ""):
                with (
                    self.subTest(value=value),
                    mock.patch.dict(os.environ, {"XDG_DATA_HOME": value}),
                ):
                    self.assertEqual(
                        state_root("Signal"), Path("/home/ada/.local/share/branespace/signal")
                    )
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(
                    state_root("WhatsApp"), Path("/home/ada/.local/share/branespace/whatsapp")
                )

    def test_windows_uses_local_app_data_only_when_drive_qualified(self):
        home = mock.patch.object(Path, "home", return_value=Path("C:\\Users\\ada"))
        with on("win32"), home:
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": "D:\\Profiles\\ada\\Local"}):
                self.assertEqual(
                    str(state_root("Signal")), "D:\\Profiles\\ada\\Local\\Branespace\\Signal"
                )
            for value in ("AppData\\Local", "\\\\server\\ada", "/home/ada"):
                with (
                    self.subTest(value=value),
                    mock.patch.dict(os.environ, {"LOCALAPPDATA": value}),
                ):
                    self.assertEqual(
                        str(state_root("WhatsApp")),
                        "C:\\Users\\ada\\AppData\\Local\\Branespace\\WhatsApp",
                    )

    def test_names_are_fixed_identifiers(self):
        for name in ("", "signal", "../Signal", "Sig nal", "S" * 33, None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                state_root(name)


@unittest.skipIf(os.name != "posix", "real POSIX permissions")
class PrivateDirectoryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def mode(self, path):
        return stat.S_IMODE(os.lstat(path).st_mode)

    def test_creates_nested_private_folder(self):
        path = private_directory(self.root / "a" / "b")
        self.assertEqual(self.mode(path), 0o700)

    def test_tightens_an_existing_folder(self):
        path = self.root / "open"
        path.mkdir(mode=0o755)
        os.chmod(path, 0o755)
        private_directory(path)
        self.assertEqual(self.mode(path), 0o700)

    def test_refuses_a_symlink_and_a_file(self):
        target = self.root / "target"
        target.mkdir()
        os.chmod(target, 0o755)
        (self.root / "link").symlink_to(target)
        (self.root / "file").write_text("x")
        for name in ("link", "file"):
            with self.subTest(name=name), self.assertRaises(StateUnavailable):
                private_directory(self.root / name)
        self.assertEqual(self.mode(target), 0o755)  # never tightened through the link

    def test_refuses_a_folder_owned_by_another_user(self):
        with mock.patch.object(local_state.os, "getuid", return_value=os.getuid() + 1):
            with self.assertRaises(StateUnavailable):
                private_directory(self.root / "theirs")

    def test_windows_branch_checks_links_but_never_modes_or_owners(self):
        path = self.root / "win"
        with on("win32"), mock.patch.object(local_state.os, "chmod") as chmod:
            with mock.patch.object(local_state.os, "getuid", side_effect=AssertionError):
                self.assertEqual(private_directory(path), path)
        chmod.assert_not_called()
        real = os.lstat(path)
        junction = mock.Mock(
            st_mode=real.st_mode, st_file_attributes=local_state.FILE_ATTRIBUTE_REPARSE_POINT
        )
        with on("win32"), mock.patch.object(local_state.os, "lstat", return_value=junction):
            with self.assertRaises(StateUnavailable):
                private_directory(path)


class OpenFlagsTest(unittest.TestCase):
    def test_flags_exist_only_where_the_os_has_them(self):
        flags = secure_open_flags(os.O_RDWR)
        for name in ("O_NOFOLLOW", "O_CLOEXEC", "O_NOINHERIT", "O_BINARY"):
            if hasattr(os, name):
                self.assertTrue(flags & getattr(os, name), name)

    def test_missing_flags_are_skipped_not_fatal(self):
        saved = {
            name: getattr(os, name) for name in ("O_NOFOLLOW", "O_CLOEXEC") if hasattr(os, name)
        }
        try:
            for name in saved:
                delattr(os, name)
            self.assertEqual(secure_open_flags(os.O_RDWR), os.O_RDWR | getattr(os, "O_BINARY", 0))
        finally:
            for name, value in saved.items():
                setattr(os, name, value)

    @unittest.skipIf(os.name != "posix", "POSIX symlinks")
    def test_private_file_never_follows_a_link(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "target"
            target.write_text("keep")
            link = Path(folder) / "link"
            link.symlink_to(target)
            for system in ("linux", "win32"):
                with self.subTest(system=system), on(system), self.assertRaises(OSError):
                    open_private_file(link, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
            self.assertEqual(target.read_text(), "keep")
            descriptor = open_private_file(Path(folder) / "new", os.O_WRONLY | os.O_CREAT)
            os.close(descriptor)
            self.assertEqual(stat.S_IMODE(os.stat(Path(folder) / "new").st_mode), 0o600)

    def test_swapped_file_is_refused_after_opening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "record"
            path.write_text("x")
            other = os.stat(folder)
            with on("win32"), mock.patch.object(local_state.os, "fstat", return_value=other):
                with self.assertRaises(OSError):
                    open_private_file(path, os.O_RDONLY)


@unittest.skipIf(os.name != "posix", "real POSIX flock")
class FileLockTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / ".lock"

    def other_process(self, timeout=0.0):
        code = LOCKER.format(root=str(ROOT))
        result = subprocess.run(
            (PY, "-B", "-c", code, str(self.path), str(timeout)),
            capture_output=True,
            timeout=30,
            check=True,
        )
        return result.stdout.decode().strip()

    def test_contention_across_processes(self):
        lock = FileLock(self.path).acquire()
        self.assertEqual(self.other_process(), "busy")
        lock.release()
        self.assertEqual(self.other_process(), "acquired")

    def test_contention_within_one_process(self):
        with FileLock(self.path).acquire():
            with self.assertRaises(LockBusy):
                FileLock(self.path).acquire(timeout=0)
        FileLock(self.path).acquire().release()

    def test_waits_up_to_its_timeout(self):
        lock = FileLock(self.path).acquire()
        timer = threading.Timer(0.4, lock.release)
        timer.start()
        self.addCleanup(timer.cancel)
        started = time.monotonic()
        FileLock(self.path).acquire(timeout=5).release()
        self.assertGreaterEqual(time.monotonic() - started, 0.3)
        held = FileLock(self.path).acquire()
        started = time.monotonic()
        with self.assertRaises(LockBusy):
            FileLock(self.path).acquire(timeout=0.3)
        self.assertLess(time.monotonic() - started, 2)
        held.release()

    def test_lock_file_is_never_a_symlink(self):
        target = self.path.with_name("target")
        target.write_text("")
        self.path.symlink_to(target)
        with self.assertRaises(StateUnavailable) as caught:
            FileLock(self.path).acquire()
        self.assertNotIsInstance(caught.exception, LockBusy)

    def test_release_is_idempotent_and_frees_the_file(self):
        lock = FileLock(self.path).acquire()
        lock.release()
        lock.release()
        self.assertEqual(self.other_process(), "acquired")

    def test_timeout_is_validated(self):
        for timeout in (-1, "1", None, 601):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                FileLock(self.path).acquire(timeout=timeout)


class WindowsFileLockTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / ".lock"
        self.msvcrt = FakeMsvcrt()

    @contextlib.contextmanager
    def windows(self):
        with (
            on("win32"),
            mock.patch.object(local_state, "msvcrt", self.msvcrt),
            mock.patch.object(local_state, "fcntl", None),
        ):
            yield

    def test_locks_byte_zero_without_blocking_and_unlocks_before_closing(self):
        with self.windows():
            lock = FileLock(self.path).acquire()
            with self.assertRaises(LockBusy):
                FileLock(self.path).acquire(timeout=0)
            lock.release()
            FileLock(self.path).acquire().release()
        locks = [call for call in self.msvcrt.calls if call[0] == "locking"]
        self.assertEqual(locks[0], ("locking", FakeMsvcrt.LK_NBLCK, 1, 0))
        self.assertEqual(locks[1], ("locking", FakeMsvcrt.LK_NBLCK, 1, 0))  # refused
        self.assertEqual(locks[2], ("locking", FakeMsvcrt.LK_UNLCK, 1, 0))
        self.assertTrue(all(call[1] != FakeMsvcrt.LK_LOCK for call in locks))

    def test_retries_until_the_deadline(self):
        with self.windows():
            lock = FileLock(self.path).acquire()
            timer = threading.Timer(0.3, lock.release)
            timer.start()
            self.addCleanup(timer.cancel)
            FileLock(self.path).acquire(timeout=5).release()

    def test_unexpected_lock_error_is_busy_immediately(self):
        def broken(fd, mode, nbytes):
            raise OSError(5, "I/O error")

        with self.windows(), mock.patch.object(self.msvcrt, "locking", broken):
            started = time.monotonic()
            with self.assertRaises(LockBusy):
                FileLock(self.path).acquire(timeout=5)
            self.assertLess(time.monotonic() - started, 1)

    def test_missing_lock_module_fails_closed(self):
        with on("win32"), mock.patch.object(local_state, "msvcrt", None):
            with self.assertRaises(StateUnavailable) as caught:
                FileLock(self.path).acquire()
        self.assertNotIsInstance(caught.exception, LockBusy)


if __name__ == "__main__":
    unittest.main()
