"""Packaged Linux CPython and passive checks for the provider's process primitives."""

from __future__ import annotations

import errno
import hashlib
import os
import selectors
import stat
from functools import lru_cache

# /proc/self/exe identifies the running binary, including in a venv. The
# qualified private Popen body is checked separately at registration and launch.
_EXECUTABLES = {
    "x86_64": frozenset({"1fd534136499c05c3031d9453d279b257e225072341c68a1d0c4b30b96dc5d17"}),
    "aarch64": frozenset(
        {
            "0e473f6ddc7f9a99b4197c8c051452f6c483f96f18e847e674378048b580c42d",
            # Portable interpreter from the native September LinuxKit rehearsal.
            "8f054f13aeac907126ad34d8f0068e9b952686399f19d7d62e634bf6b28ada9d",
        }
    ),
}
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


def packaged_interpreter_matches(identity: tuple, machine: str) -> bool:
    if machine not in _EXECUTABLES:
        return False
    implementation, version, _, abi, debug, gil_disabled = identity
    return (
        implementation == "cpython"
        and len(version) == 5
        and version[:2] == (3, 14)
        and version[3:] == ("final", 0)
        and abi == f"cpython-314-{machine}-linux-gnu"
        and debug == gil_disabled == 0
        and _packaged_executable() in _EXECUTABLES[machine]
    )


def _signal_primitives_available() -> bool:
    # Each approved child starts a new session and owns the group bearing its
    # PID. The inherited group can be outside this process's PID namespace.
    pid = os.getpid()
    os.kill(pid, 0)
    if pid == 1:
        # killpg(1, ...) maps to kill(-1, ...) on Linux. Avoid that address.
        return callable(os.killpg)
    try:
        # An own-PID group may not exist yet. ESRCH demonstrates group lookup;
        # ownership and termination of the real child are checked at execution.
        os.killpg(pid, 0)
    except ProcessLookupError as error:
        return error.errno == errno.ESRCH
    return True


def process_primitives_available() -> bool:
    if not _wait_primitives_available() or not _signal_primitives_available():
        return False
    # A private, closed pipe gives immediate EOF. Exercise the same nonblocking
    # descriptor and selector operations used during launch without a payload.
    read_fd, write_fd = os.pipe()
    try:
        os.close(write_fd)
        os.set_blocking(read_fd, False)
        with selectors.DefaultSelector() as selector:
            key = selector.register(read_fd, selectors.EVENT_READ)
            return (
                selector.select(0) == [(key, selectors.EVENT_READ)] and os.read(read_fd, 1) == b""
            )
    finally:
        os.close(read_fd)
