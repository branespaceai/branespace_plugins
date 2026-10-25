"""Doubles of the credential store, the Windows Known Folder, msvcrt locks and lstat, and the
turn folders, for the higgsfield skill tests.

FakeVault stands in for os_vault's Vault: the scripts' own tests never reach a backend, so no
test can touch a real Keychain, Secret Service or Credential Manager. Python 3.9 or later,
standard library only.
"""

import ctypes
import os
import shutil
import stat
from pathlib import Path


class FakeVault:
    """A Vault double: probe, read, store and delete with scripted outcomes, every call recorded.
    refused is the os_vault.Refused class of the loaded scripts; run_script sets it to the class
    of the script it runs, and a scripted refusal is raised as that class, because each entry
    script loads its own copy of os_vault in-process."""

    def __init__(self, refused, value=None, kind="keychain", probe=None, read=None, store=None,
                 delete=None, after_delete=None):  # fmt: skip
        self.Refused, self.value, self.kind, self.calls = refused, value, kind, []
        self.outcomes = {"probe": probe, "read": read, "store": store, "delete": delete}
        self.after_delete, self.items = after_delete, []

    def __call__(self, item, home, user, uid):
        self.items.append((item, home, user, uid))
        return self

    def _raise(self, error):
        if type(error).__name__ == "Refused" and hasattr(error, "reason"):
            raise self.Refused(error.code, error.reason)
        raise error

    def _scripted(self, name):
        found = self.outcomes[name]
        if isinstance(found, BaseException):
            self._raise(found)
        if isinstance(found, list):
            item = found.pop(0) if found else None
            if isinstance(item, BaseException):
                self._raise(item)
            return item
        return found

    def probe(self):
        self.calls.append("probe")
        found = self._scripted("probe")
        if found is not None:
            return found
        return ("present", None) if self.value is not None else ("missing", None)

    def read(self):
        self.calls.append("read")
        found = self._scripted("read")
        if found is not None:
            return found
        if self.value is None:
            raise self.Refused("missing")
        return self.value

    def store(self, value):
        self.calls.append(("store", value))
        found = self._scripted("store")
        self.value = value if found is None else self.value
        return "saved" if found is None else found

    def delete(self):
        self.calls.append("delete")
        found = self._scripted("delete")
        existed, self.value = self.value is not None, self.after_delete
        return existed if found is None else found


class FakeShell32:
    """SHGetKnownFolderPath: writes a scripted wide-string buffer and returns the HRESULT."""

    def __init__(self, path="C:\\Users\\Tester\\AppData\\Local", result=0, null=False):
        self.buffer = ctypes.create_unicode_buffer(path)
        self.result, self.null, self.calls = result, null, []

        def known(guid, flags, token, pointer):
            found = guid._obj
            self.calls.append((found.Data1, found.Data2, found.Data3, bytes(found.Data4), flags))
            if not self.null:
                pointer._obj.value = ctypes.addressof(self.buffer)
            return self.result

        self.SHGetKnownFolderPath = known


class FakeOle32:
    """CoTaskMemFree, recording the pointer value it was given."""

    def __init__(self):
        self.freed = []
        self.CoTaskMemFree = lambda buffer: self.freed.append(buffer.value)


class FakeLocking:
    """msvcrt.locking: LK_NBLCK fails when busy; every call recorded with its position."""

    LK_NBLCK, LK_UNLCK = 2, 0

    def __init__(self, busy=False):
        self.busy, self.calls = busy, []

    def locking(self, descriptor, mode, size):
        self.calls.append((mode, size, os.lseek(descriptor, 0, os.SEEK_CUR)))
        if mode == self.LK_NBLCK and self.busy:
            raise OSError(13, "locked")


class FakeStat:
    """An lstat result with Windows file attributes."""

    def __init__(self, mode, attributes=0, uid=None):
        self.st_mode, self.st_file_attributes = mode, attributes
        self.st_uid = os.getuid() if uid is None and hasattr(os, "getuid") else uid


def fake_lstat(table, real=os.lstat):
    """An lstat that answers from table (path -> FakeStat or exception) and else from disk."""

    def lstat(path):
        found = table.get(str(path))
        if isinstance(found, BaseException):
            raise found
        return found if found is not None else real(path)

    return lstat


def directory_stat(attributes=0):
    return FakeStat(stat.S_IFDIR | 0o700, attributes)


class Turn:
    """<root>/base/agent-session-workspaces/<turn>/{inputs/skill-<hex>, work, outputs} with
    0600 copies of the scripts, as Core makes it."""

    def __init__(self, root, turn_id, skill_folder, skill_dir, files):
        self.root = Path(root) / "base" / "agent-session-workspaces" / turn_id
        self.id, self.skill = turn_id, self.root / "inputs" / skill_folder
        self.work, self.outputs = self.root / "work", self.root / "outputs"
        self.skill.mkdir(parents=True)
        for path in (self.root, self.root / "inputs", self.skill, self.work, self.outputs):
            path.mkdir(exist_ok=True)
            os.chmod(str(path), 0o700)
        for name in files:
            shutil.copyfile(str(Path(skill_dir) / name), str(self.skill / name))
            os.chmod(str(self.skill / name), 0o600)

    def hooks(self, script):
        return {"cwd": str(self.work), "script": str(self.skill / script)}
