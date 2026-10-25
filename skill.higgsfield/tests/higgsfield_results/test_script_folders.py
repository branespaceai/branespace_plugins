"""Folders (design 6.1-6.3, D17): STORE.root per platform from the account home or the Windows
Known Folder, never from XDG_* or LOCALAPPDATA; STORE.known_folder with FOLDERID_LocalAppData,
a signed HRESULT, the argtypes, and CoTaskMemFree on success and on every failure; the POSIX
private-object checks (folders the user's with mode 0700, files the user's with only owner read
and write bits and one link, no symlinks, at most 64 KiB) as state_unsafe and
receipt_unreadable; the Windows reparse-point refusal and the path-based code on a real folder;
and the creation modes 0700 and 0600.
"""

import ctypes
import functools
import os
import stat
import sys
from unittest import mock

from higgsfield_harness import fakes_store as stores, support as S

FOLDER_ID = (0xF1B32785, 0x6FBA, 0x4FCF, bytes((0x9D, 0x55, 0x7B, 0x8E, 0x7F, 0x15, 0x70, 0x91)))
LOCAL = "C:\\Users\\Tester\\AppData\\Local"
NOW = "2026-10-15T12:00:00Z"
DARWIN = ("Library", "Application Support", "Branespace", "Higgsfield")
OTHER = (".local", "share", "branespace", "higgsfield")


def mode(path):
    return stat.S_IMODE(os.lstat(str(path)).st_mode)


class FolderCase(S.ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.path = str(self.root)

    def refused(self, code, function, *arguments):
        with self.assertRaises(self.store.Refused) as caught:
            function(*arguments)
        self.assertEqual(caught.exception.code, code)

    def made(self):
        """The state root as an estimate and a generate leave it: state.key and one receipt."""
        receipt = self.submitted_receipt()
        self.receipt_path = self.root / "receipts" / (receipt["receipt"] + ".json")
        self.assertEqual(len(self.store.receipts(self.opened())), 1)
        return self.root / "state.key"

    def opened(self):
        state = self.store.open_state(self.path, False)
        self.addCleanup(state.close)
        return state

    def variables(self):
        values = {
            "XDG_DATA_HOME": str(self.temp / "xdg-data"),
            "XDG_STATE_HOME": str(self.temp / "xdg"),
        }
        values.update(
            XDG_CONFIG_HOME=str(self.temp / "xdg-config"), LOCALAPPDATA=str(self.temp / "lad")
        )
        values["APPDATA"] = str(self.temp / "appdata")
        return mock.patch.dict(os.environ, values)

    def local(self, shell32=None, ole32=None):
        shell32 = shell32 or stores.FakeShell32(LOCAL)
        return functools.partial(
            self.store.known_folder, shell32=shell32, ole32=ole32 or stores.FakeOle32()
        )


class RootTests(FolderCase):
    def test_the_macos_root(self):
        self.assertEqual(
            self.store.root("/Users/tester", "darwin"), os.path.join("/Users/tester", *DARWIN)
        )

    def test_linux_and_other_posix_roots(self):
        for platform in ("linux", "freebsd14", "openbsd7", "sunos5", "aix", "cygwin"):
            with self.subTest(platform=platform):
                self.assertEqual(
                    self.store.root("/home/tester", platform), os.path.join("/home/tester", *OTHER)
                )

    def test_the_default_platform_is_sys_platform(self):
        home = str(self.home)
        self.assertEqual(self.store.root(home), self.store.root(home, sys.platform))
        self.assertEqual(
            self.store.root(home),
            os.path.join(home, *(DARWIN if sys.platform == "darwin" else OTHER)),
        )

    def test_the_windows_root_comes_from_the_known_folder(self):
        found = self.store.root(None, "win32", self.local())
        self.assertEqual(found, os.path.join(LOCAL, "Branespace", "Higgsfield"))

    def test_no_environment_variable_moves_the_root(self):
        with self.variables():
            self.assertEqual(self.store.root("/home/t", "linux"), os.path.join("/home/t", *OTHER))
            self.assertEqual(
                self.store.root("/Users/t", "darwin"), os.path.join("/Users/t", *DARWIN)
            )
            windows = self.store.root(None, "win32", self.local())
            data = self.run_script("rest", ["check"], platform="linux")[1]["data"]
        self.assertEqual(windows, os.path.join(LOCAL, "Branespace", "Higgsfield"))
        shown = "~/.local/share/branespace/higgsfield/results"
        self.assertEqual((data["results_root"], data["state_folder"]), (shown, "missing"))
        for name in ("xdg-data", "xdg", "xdg-config", "lad", "appdata"):
            self.assertFalse((self.temp / name).exists(), name)

    def test_the_home_must_be_an_absolute_path(self):
        for home in (None, "", "relative/home", b"/bytes/home", 7):
            for platform in ("darwin", "linux"):
                self.refused("state_unsafe", self.store.root, home, platform)


class KnownFolderTests(FolderCase):
    def test_folderid_localappdata_is_passed_exactly(self):
        shell32, ole32 = stores.FakeShell32(LOCAL), stores.FakeOle32()
        self.assertEqual(self.store.known_folder(shell32=shell32, ole32=ole32), LOCAL)
        self.assertEqual(shell32.calls, [FOLDER_ID + (0,)])
        guid = self.store.FOLDERID_LocalAppData
        self.assertEqual((guid.Data1, guid.Data2, guid.Data3, bytes(guid.Data4)), FOLDER_ID)

    def test_the_signatures_use_a_signed_hresult(self):
        shell32, ole32 = stores.FakeShell32(LOCAL), stores.FakeOle32()
        self.store.known_folder(shell32=shell32, ole32=ole32)
        function = shell32.SHGetKnownFolderPath
        self.assertIs(function.restype, ctypes.c_int32)
        pointer = ctypes.POINTER(ctypes.c_void_p)
        guid = ctypes.POINTER(self.store.GUID)
        self.assertEqual(function.argtypes, [guid, ctypes.c_uint32, ctypes.c_void_p, pointer])
        self.assertEqual(
            (ole32.CoTaskMemFree.argtypes, ole32.CoTaskMemFree.restype), ([ctypes.c_void_p], None)
        )

    def test_the_guid_layout(self):
        fields = [(name, kind) for name, kind in self.store.GUID._fields_]
        self.assertEqual([name for name, _ in fields], ["Data1", "Data2", "Data3", "Data4"])
        self.assertEqual(
            [kind for _, kind in fields[:3]], [ctypes.c_uint32, ctypes.c_uint16, ctypes.c_uint16]
        )
        self.assertEqual((fields[3][1]._type_, fields[3][1]._length_), (ctypes.c_ubyte, 8))
        self.assertEqual(ctypes.sizeof(self.store.GUID), 16)

    def test_the_buffer_is_freed_after_success(self):
        shell32, ole32 = stores.FakeShell32(LOCAL), stores.FakeOle32()
        self.assertEqual(self.store.known_folder(shell32=shell32, ole32=ole32), LOCAL)
        self.assertEqual(ole32.freed, [ctypes.addressof(shell32.buffer)])

    def test_a_failing_hresult_is_state_unsafe_and_the_buffer_is_freed(self):
        for result in (-2147024894, -2147467259, -1, 1):
            with self.subTest(result=result):
                shell32, ole32 = stores.FakeShell32(LOCAL, result=result), stores.FakeOle32()
                self.refused(
                    "state_unsafe", functools.partial(self.store.known_folder, shell32, ole32)
                )
                self.assertEqual(ole32.freed, [ctypes.addressof(shell32.buffer)])

    def test_a_null_buffer_is_state_unsafe_and_freed(self):
        shell32, ole32 = stores.FakeShell32(LOCAL, null=True), stores.FakeOle32()
        self.refused("state_unsafe", functools.partial(self.store.known_folder, shell32, ole32))
        self.assertEqual(ole32.freed, [None])
        self.refused(
            "state_unsafe",
            self.store.root,
            None,
            "win32",
            self.local(stores.FakeShell32(null=True)),
        )

    def test_the_buffer_is_freed_when_the_call_itself_fails(self):
        shell32, ole32 = stores.FakeShell32(LOCAL), stores.FakeOle32()
        shell32.SHGetKnownFolderPath = mock.Mock(side_effect=OSError("access violation"))
        with self.assertRaises(OSError):
            self.store.known_folder(shell32=shell32, ole32=ole32)
        self.assertEqual(ole32.freed, [None])


class PosixFolderTests(FolderCase):
    """A folder is a directory, the user's, with mode exactly 0700, never a link."""

    def test_the_state_folders_must_be_exactly_0700(self):
        self.made()
        for name in ("", "reviews", "receipts"):
            path = self.root / name if name else self.root
            for bits in (0o750, 0o740, 0o710, 0o701, 0o705, 0o755, 0o770, 0o500, 0o1700):
                with self.subTest(folder=name or "root", bits=oct(bits)):
                    os.chmod(str(path), bits)
                    self.refused("state_unsafe", self.store.open_state, self.path, False)
                    self.refused("state_unsafe", self.store.open_state, self.path, True)
                    os.chmod(str(path), 0o700)
        self.opened()

    def test_a_folder_of_another_user_is_refused(self):
        self.made()
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.refused("state_unsafe", self.store.open_state, self.path, False)

    def test_a_linked_folder_is_refused(self):
        self.made()
        for name in ("receipts", ""):
            path = self.root / name if name else self.root
            with self.subTest(folder=name or "root"):
                moved = self.temp / ("moved-" + (name or "root"))
                os.rename(str(path), str(moved))
                os.symlink(str(moved), str(path))
                self.refused("state_unsafe", self.store.open_state, self.path, False)
                os.unlink(str(path))
                os.rename(str(moved), str(path))
        self.opened()

    def test_an_unsafe_state_folder_is_reported_by_the_commands(self):
        self.made()
        os.chmod(self.path, 0o750)
        self.assertError(self.run_script("rest", ["receipts"]), "state_unsafe", 3)
        result = self.run_script("rest", ["check"])
        self.assertError(result, "state_unsafe", 3)
        self.assertEqual(result[1]["data"]["state_folder"], "unsafe")


class PosixFileTests(FolderCase):
    """A file is a regular file, the user's, no group, other, set-ID or execute bit, one link."""

    def chmod(self, path, bits):
        """chmod, or None when this file system keeps the bits from a non-root user."""
        os.chmod(str(path), bits)
        return mode(path) == bits or None

    def test_only_owner_read_and_write_bits(self):
        key = self.made()
        for bits in (0o640, 0o620, 0o610, 0o604, 0o602, 0o601, 0o700, 0o4600, 0o2600):
            with self.subTest(bits=oct(bits)):
                if self.chmod(key, bits) and self.chmod(self.receipt_path, bits):
                    self.refused("state_unsafe", self.store.state_key, self.opened())
                    self.refused("receipt_unreadable", self.store.receipts, self.opened())
        for bits in (0o640, 0o604, 0o700, 0o4600):
            self.assertTrue(self.chmod(key, bits), oct(bits))
        for bits in (0o600, 0o400):
            self.chmod(key, bits)
            self.assertEqual(len(self.store.state_key(self.opened())), 32)

    def test_a_hard_linked_file_is_refused(self):
        key = self.made()
        os.link(str(key), str(self.temp / "key-elsewhere"))
        self.refused("state_unsafe", self.store.state_key, self.opened())
        os.unlink(str(self.temp / "key-elsewhere"))
        self.assertEqual(len(self.store.state_key(self.opened())), 32)
        os.link(str(self.receipt_path), str(self.temp / "receipt-elsewhere"))
        self.refused("receipt_unreadable", self.store.receipts, self.opened())
        self.assertError(self.run_script("rest", ["receipts"]), "receipt_unreadable", 3)

    def test_a_linked_file_is_refused(self):
        key = self.made()
        os.rename(str(key), str(self.temp / "key"))
        os.symlink(str(self.temp / "key"), str(key))
        self.refused("state_unsafe", self.store.state_key, self.opened())
        os.rename(str(self.receipt_path), str(self.temp / "receipt"))
        os.symlink(str(self.temp / "receipt"), str(self.receipt_path))
        self.refused("receipt_unreadable", self.store.receipts, self.opened())

    def test_a_file_of_another_user_is_refused(self):
        self.made()
        state = self.opened()
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.refused("state_unsafe", self.store.state_key, state)
            self.refused("receipt_unreadable", self.store.receipts, state)

    def test_a_file_over_64_kib_is_refused(self):
        self.made()
        caps = self.root / "caps.json"
        caps.write_bytes(b" " * 65537)
        os.chmod(str(caps), 0o600)
        self.refused("state_unsafe", self.store.caps, self.opened())
        self.receipt_path.write_bytes(b" " * 65537)
        self.refused("receipt_unreadable", self.store.receipts, self.opened())

    def test_new_folders_are_0700_and_files_0600(self):
        old = os.umask(0)
        self.addCleanup(os.umask, old)
        state = self.store.open_state(self.path, True)
        self.addCleanup(state.close)
        self.store.lock_state(state, NOW)
        self.store.state_key(state)
        self.store.save_caps(state, 5, 1, NOW)
        for path in (self.root, self.root.parent, self.root / "reviews", self.root / "receipts"):
            self.assertEqual(mode(path), 0o700, path)
        for name in ("state.lock", "state.key", "caps.json"):
            self.assertEqual(mode(self.root / name), 0o600, name)
            self.assertEqual(os.lstat(str(self.root / name)).st_nlink, 1)

    def test_nothing_is_made_without_need(self):
        self.refused("state_missing", self.store.open_state, self.path, False)
        for argv in (["check"], ["receipts"], ["status", "--receipt=0123456789abcdef"]):
            self.run_script("rest", argv)
        self.assertFalse(self.root.exists())
        self.assertFalse(self.root.parent.exists())


class WindowsTests(FolderCase):
    """NT: lstat must show no reparse point; ownership and modes are not checked (D17)."""

    def nt(self, table=None, locking=None):
        self.locking = locking or stores.FakeLocking()
        for name, value in (("NT", True), ("msvcrt", self.locking)):
            patcher = mock.patch.object(self.store, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        if table is not None:
            patcher = mock.patch.object(self.store, "LSTAT", stores.fake_lstat(table))
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_reparse_point_folder_is_state_unsafe(self):
        self.made()
        for path in (
            self.path,
            os.path.join(self.path, "reviews"),
            os.path.join(self.path, "receipts"),
        ):
            with self.subTest(path=os.path.basename(path)):
                lstat = stores.fake_lstat({path: stores.directory_stat(0x400)})
                with (
                    mock.patch.object(self.store, "LSTAT", lstat),
                    mock.patch.object(self.store, "NT", True),
                ):
                    self.refused("state_unsafe", self.store.open_state, self.path, False)
                    self.refused("state_unsafe", self.store.open_state, self.path, True)

    def test_a_reparse_point_file_is_refused(self):
        key = self.made()
        point = stores.FakeStat(stat.S_IFREG | 0o600, 0x400)
        self.nt({str(key): point, str(self.receipt_path): point})
        state = self.store.open_state(self.path, False)
        self.addCleanup(state.close)
        self.refused("state_unsafe", self.store.state_key, state)
        self.refused("receipt_unreadable", self.store.receipts, state)

    def test_the_path_based_code_works_on_a_real_folder(self):
        self.nt()
        state = self.store.open_state(self.path, True)
        self.assertEqual(
            (state.folder, state.receipts), (self.path, os.path.join(self.path, "receipts"))
        )
        self.store.lock_state(state, NOW)
        self.assertEqual(len(self.store.state_key(state)), 32)
        self.store.save_caps(state, 5, 1, NOW)
        self.assertEqual(
            (self.store.caps(state), self.store.receipts(state)), ({"images": 5, "videos": 1}, [])
        )
        state.close()
        locks = [(call[0], call[1], call[2]) for call in self.locking.calls]
        self.assertEqual(
            locks, [(stores.FakeLocking.LK_NBLCK, 1, 0), (stores.FakeLocking.LK_UNLCK, 1, 0)]
        )
        self.assertEqual(
            sorted(os.listdir(self.path)),
            ["caps.json", "receipts", "reviews", "state.key", "state.lock"],
        )

    def test_modes_and_owners_are_not_checked_on_windows(self):
        key = self.made()
        os.chmod(self.path, 0o755)
        os.chmod(str(key), 0o644)
        self.nt()
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            state = self.store.open_state(self.path, False)
            self.addCleanup(state.close)
            self.assertEqual(len(self.store.state_key(state)), 32)

    def test_a_held_windows_lock_is_busy(self):
        self.nt(locking=stores.FakeLocking(busy=True))
        state = self.store.open_state(self.path, True)
        self.addCleanup(state.close)
        self.refused("busy", self.store.lock_state, state, NOW)
