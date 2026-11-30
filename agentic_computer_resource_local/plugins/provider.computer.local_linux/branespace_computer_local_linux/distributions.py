"""Admission for packaged CPython on the independently examined Linux kernel series."""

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
_UBUNTU_RELEASE = re.compile(r"7\.0\.0-([1-9][0-9]{0,5})-(azure|generic)", re.ASCII)
_UBUNTU_BUILD = re.compile(r"#[1-9][0-9]{0,5}~24\.04(?:\.[0-9]{1,2})?-Ubuntu ", re.ASCII)
_CENTOS_RELEASE = re.compile(r"6\.12\.0-([1-9][0-9]{0,5})\.el10\.(aarch64|x86_64)", re.ASCII)
_RHEL_10_3_KERNEL = (
    "6.12.0-264.14.1.el10_3.x86_64",
    "#1 SMP PREEMPT_DYNAMIC Sun Nov  1 20:26:12 EST 2026",
)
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


def _vendor_release() -> tuple[str, str] | None:
    # The vendor file is in a fixed root-owned directory. No environment,
    # caller-supplied file or general shell syntax participates in admission.
    for name in ("/", "/usr", "/usr/lib"):
        info = os.stat(name, follow_symlinks=False)
        if not (stat.S_ISDIR(info.st_mode) and info.st_uid == info.st_gid == 0):
            return None
        if info.st_mode & 0o022:
            return None
    fd = os.open(_OS_RELEASE, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not (
            stat.S_ISREG(info.st_mode)
            and info.st_uid == info.st_gid == 0
            and not info.st_mode & 0o022
            and 0 < info.st_size <= 8192
        ):
            return None
        content = stream.read(8193)
        after = os.stat(_OS_RELEASE, follow_symlinks=False)
        if (
            len(content) != info.st_size
            or b"\0" in content
            or (info.st_dev, info.st_ino, info.st_ctime_ns)
            != (after.st_dev, after.st_ino, after.st_ctime_ns)
        ):
            return None
    return _distribution(content)


def _distribution(content: bytes) -> tuple[str, str] | None:
    fields = {}
    for line in content.splitlines():
        key, separator, value = line.partition(b"=")
        if key in {b"ID", b"VERSION_ID", b"NAME", b"PLATFORM_ID"}:
            if not separator or key in fields:
                return None
            if value.startswith(b'"') and value.endswith(b'"'):
                value = value[1:-1]
            fields[key] = value
    if fields.get(b"ID") == b"ubuntu" and fields.get(b"VERSION_ID") == b"24.04":
        return "ubuntu", "24.04"
    if fields.get(b"PLATFORM_ID") == b"platform:el10":
        vendor = fields.get(b"ID"), fields.get(b"VERSION_ID"), fields.get(b"NAME")
        if vendor == (b"centos", b"10", b"CentOS Stream"):
            return "centos", "10"
        if vendor == (b"rhel", b"10.3", b"Red Hat Enterprise Linux"):
            return "rhel", "10.3"
    return None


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
    ubuntu = _UBUNTU_RELEASE.fullmatch(release)
    centos = _CENTOS_RELEASE.fullmatch(release)
    if (
        ubuntu
        and _UBUNTU_BUILD.match(build)
        and (
            (ubuntu[2] == "azure" and int(ubuntu[1]) >= 1020)
            or (ubuntu[2] == "generic" and machine == "x86_64" and int(ubuntu[1]) >= 31)
        )
    ):
        expected_distribution = ("ubuntu", "24.04")
    elif (
        centos
        and centos[2] == machine
        and int(centos[1]) >= 284
        and build.startswith("#1 SMP PREEMPT_DYNAMIC ")
    ):
        expected_distribution = ("centos", "10")
    elif machine == "x86_64" and (release, build) == _RHEL_10_3_KERNEL:
        expected_distribution = ("rhel", "10.3")
    else:
        return False
    return (
        _vendor_release() == expected_distribution
        and _packaged_executable() == _EXECUTABLES[machine]
        and _wait_primitives_available()
    )
