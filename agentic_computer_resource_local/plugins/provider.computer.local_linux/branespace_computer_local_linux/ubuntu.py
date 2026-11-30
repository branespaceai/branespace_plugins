"""Admission for the packaged CPython builds on the examined Ubuntu kernel series."""

from __future__ import annotations

import errno
import hashlib
import os
import re
import stat
from functools import lru_cache

# Exact binaries extracted from the application's independently SHA-256-pinned
# CPython 3.14.8 archives. /proc/self/exe names the running executable even
# when invoked through a venv or launcher. The private Popen body is checked
# separately at registration and launch.
_EXECUTABLES = {
    "x86_64": "1fd534136499c05c3031d9453d279b257e225072341c68a1d0c4b30b96dc5d17",
    "aarch64": "0e473f6ddc7f9a99b4197c8c051452f6c483f96f18e847e674378048b580c42d",
}
_RELEASE = re.compile(r"7\.0\.0-([1-9][0-9]{0,5})-azure", re.ASCII)
_BUILD = re.compile(r"#[1-9][0-9]{0,5}~24\.04(?:\.[0-9]{1,2})?-Ubuntu ", re.ASCII)
_OS_RELEASE = "/usr/lib/os-release"
_RUNNING_EXECUTABLE = "/proc/self/exe"


def _packaged_executable() -> str:
    return _executable_digest(_executable_identity(os.stat(_RUNNING_EXECUTABLE)))


def _executable_identity(info) -> tuple[int, ...]:
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 160 * 1024 * 1024:
        raise ValueError
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@lru_cache(maxsize=1)
def _executable_digest(identity: tuple[int, ...]) -> str:
    # The process reads its own static executable once. Revalidate its kernel
    # identity at each admission; exec replaces this process's entire cache.
    with open(_RUNNING_EXECUTABLE, "rb") as stream:
        if _executable_identity(os.fstat(stream.fileno())) != identity:
            raise ValueError
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if _executable_identity(os.fstat(stream.fileno())) != identity:
            raise ValueError
        return digest


def _vendor_release() -> bool:
    # Ubuntu's vendor file is in a fixed root-owned directory. No environment,
    # caller-supplied file or general shell syntax participates in admission.
    for name in ("/", "/usr", "/usr/lib"):
        info = os.stat(name, follow_symlinks=False)
        if not (stat.S_ISDIR(info.st_mode) and info.st_uid == info.st_gid == 0):
            return False
        if info.st_mode & 0o022:
            return False
    fd = os.open(_OS_RELEASE, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not (
            stat.S_ISREG(info.st_mode)
            and info.st_uid == info.st_gid == 0
            and not info.st_mode & 0o022
            and 0 < info.st_size <= 8192
        ):
            return False
        content = stream.read(8193)
        after = os.stat(_OS_RELEASE, follow_symlinks=False)
        if (
            len(content) != info.st_size
            or b"\0" in content
            or (info.st_dev, info.st_ino, info.st_ctime_ns)
            != (after.st_dev, after.st_ino, after.st_ctime_ns)
        ):
            return False
    return _ubuntu_version(content)


def _ubuntu_version(content: bytes) -> bool:
    identities = [
        line for line in content.splitlines() if line.startswith((b"ID=", b"VERSION_ID="))
    ]
    return sorted(identities) == [b"ID=ubuntu", b'VERSION_ID="24.04"']


def _wait_primitives_available() -> bool:
    # The calling process is never its own child. ECHILD proves these exact
    # kernel wait operations/flags are available without observing or reaping
    # another process, spawning a subject, or dispatching a computer effect.
    pid = os.getpid()
    try:
        os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError as error:
        if error.errno != errno.ECHILD:
            return False
    else:
        return False
    try:
        os.waitpid(pid, os.WNOHANG)
    except ChildProcessError as error:
        return error.errno == errno.ECHILD
    return False


def matches(interpreter: tuple, kernel: tuple) -> bool:
    system, release, build, machine = kernel
    if system != "Linux" or machine not in _EXECUTABLES:
        return False
    if (
        interpreter[0] != "cpython"
        or interpreter[1] != (3, 14, 8, "final", 0)
        or interpreter[3:] != (f"cpython-314-{machine}-linux-gnu", 0, 0)
    ):
        return False
    series = _RELEASE.fullmatch(release)
    if not series or int(series[1]) < 1020 or not _BUILD.match(build):
        return False
    return (
        _vendor_release()
        and _packaged_executable() == _EXECUTABLES[machine]
        and _wait_primitives_available()
    )
