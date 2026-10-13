"""Per-user local state for linked-device keys: its location, private folders and locks.

macOS keeps ~/Library/Application Support/Branespace/<Name> unchanged, so existing
installs keep their keys. Linux follows the XDG base directories. Windows uses
%LOCALAPPDATA%, which never roams.

POSIX folders are 0700, owned by this uid and never a symlink. Windows has no
mode bits or uid here: a folder there is protected only by the per-user ACL it
inherits from %LOCALAPPDATA% (the user, SYSTEM and Administrators). That is
weaker than 0700, since this module neither sets nor verifies that ACL.
"""

from __future__ import annotations

import errno
import ntpath
import os
import posixpath
import re
import stat
import sys
import time
from pathlib import Path

from .native_process import absolute_directory

try:
    import fcntl
except ImportError:
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None

FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_APP_NAME = re.compile(r"[A-Z][A-Za-z0-9]{0,31}")
_CONTENDED = frozenset(
    (errno.EAGAIN, errno.EACCES, getattr(errno, "EDEADLOCK", errno.EDEADLK), errno.EDEADLK)
)


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


class StateUnavailable(RuntimeError):
    """A content-free local state failure."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class LockBusy(StateUnavailable):
    """Another thread or process holds the lock."""


def state_root(app_name: str) -> Path:
    """This user's state folder for one channel, e.g. ``state_root("Signal")``."""
    if type(app_name) is not str or _APP_NAME.fullmatch(app_name) is None:
        raise ValueError("invalid_app_name")
    system = _system()
    if system == "darwin":
        return Path.home() / "Library" / "Application Support" / "Branespace" / app_name
    if system == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if not absolute_directory(base, system="win32"):
            base = ntpath.join(str(Path.home()), "AppData", "Local")
        return Path(ntpath.join(base, "Branespace", app_name))
    # XDG: a relative XDG_DATA_HOME is invalid and must be ignored.
    base = os.environ.get("XDG_DATA_HOME")
    if not absolute_directory(base, system=system):
        base = posixpath.join(str(Path.home()), ".local", "share")
    return Path(posixpath.join(base, "branespace", app_name.lower()))


def _linked(info) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
    )


def private_directory(path: Path) -> Path:
    """Create or tighten one private directory; never accept a symlink or junction."""
    try:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = os.lstat(path)
        if not stat.S_ISDIR(info.st_mode) or _linked(info):
            raise StateUnavailable("state_directory_unavailable")
        if _system() == "win32":
            # No uid or mode bits: the inherited %LOCALAPPDATA% ACL is the boundary.
            return path
        if info.st_uid != os.getuid():
            raise StateUnavailable("state_directory_unavailable")
        if stat.S_IMODE(info.st_mode) != 0o700:
            os.chmod(path, 0o700)
        return path
    except OSError:
        raise StateUnavailable("state_directory_unavailable") from None


def secure_open_flags(flags: int) -> int:
    """``flags`` plus no-follow, close-on-exec and binary mode where the OS has them."""
    for name in ("O_NOFOLLOW", "O_CLOEXEC", "O_NOINHERIT", "O_BINARY"):
        flags |= getattr(os, name, 0)
    return flags


def open_private_file(path, flags: int, mode: int = 0o600) -> int:
    """os.open for one regular file that is never reached through a link.

    POSIX refuses a symlink atomically with O_NOFOLLOW. Windows has no such
    flag: a link found before opening is refused, and the opened file must be
    the very file the name denotes. A link swapped in between those checks and
    the open is not caught there. Raises OSError, like os.open.
    """
    if _system() == "win32":
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            pass
        else:
            if _linked(info) or not stat.S_ISREG(info.st_mode):
                raise OSError(errno.ELOOP, "refused_link")
    descriptor = os.open(path, secure_open_flags(flags), mode)
    try:
        opened = os.fstat(descriptor)
        named = os.lstat(path)
        if (
            not stat.S_ISREG(opened.st_mode)
            or _linked(named)
            or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError(errno.ELOOP, "refused_link")
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _lock(descriptor: int) -> None:
    if _system() == "win32":
        # msvcrt.locking starts at the current position; lock exactly byte 0.
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
    else:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)


class FileLock:
    """Exclusive, non-blocking ownership of one lock file across threads and processes.

    POSIX: flock(LOCK_EX | LOCK_NB) on this open file description.
    Windows: msvcrt.locking(LK_NBLCK) on byte 0; byte-range locks conflict
    across handles, so a second holder in the same process is refused too.
    """

    def __init__(self, path: Path):
        self._path = path
        self._fd = None

    def acquire(self, *, timeout: float = 0.0) -> FileLock:
        if type(timeout) not in (int, float) or not 0 <= timeout <= 600:
            raise ValueError("invalid_lock_timeout")
        if (msvcrt if _system() == "win32" else fcntl) is None:
            raise StateUnavailable("lock_unavailable")
        deadline = time.monotonic() + timeout
        try:
            descriptor = open_private_file(self._path, os.O_RDWR | os.O_CREAT)
        except OSError:
            raise StateUnavailable("lock_unavailable") from None
        while True:
            try:
                _lock(descriptor)
                self._fd = descriptor
                return self
            except OSError as error:
                if error.errno not in _CONTENDED or time.monotonic() >= deadline:
                    os.close(descriptor)
                    raise LockBusy("lock_busy") from None
                time.sleep(0.1)

    def release(self) -> None:
        descriptor, self._fd = self._fd, None
        if descriptor is None:
            return
        try:
            if _system() == "win32":
                # Windows frees a closed handle's locks only eventually; unlock first.
                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        finally:
            os.close(descriptor)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.release()
