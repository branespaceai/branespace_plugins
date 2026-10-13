"""The pinned signal-cli executable: discovery, identity and its fixed command lines.

macOS and Linux run signal-cli's own executable: Homebrew's native build, the
native Linux build, or the JVM build's POSIX start script. Windows has only the
JVM build, whose signal-cli.bat would hand every argument to cmd.exe to parse
again. There, java.exe runs signal-cli's main class directly with the options
and classpath of that start script, and the .bat is only the pinned identity.
"""

from __future__ import annotations

import hashlib
import ntpath
import os
import posixpath
import re
import shutil
import stat
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from .native_process import (
    ProcessUnavailable,
    absolute_directory,
    absolute_executable,
    closed_environment,
    run_bounded,
)

MINIMUM = (0, 14, 0)
# signal-cli 0.14.0 and later need Java 25 or later (its README and CHANGELOG).
JAVA_MINIMUM = 25
DEVICE_NAME = "Branespace"
RELEASES = "https://github.com/AsamK/signal-cli/releases"
# What signal-cli's Gradle start scripts run (build.gradle.kts: mainClass and
# applicationDefaultJvmArgs); JAVA_OPTS and SIGNAL_CLI_OPTS never reach the child.
MAIN_CLASS = "org.asamk.signal.Main"
JVM_OPTIONS = ("--enable-native-access=ALL-UNNAMED",)
_MAX_BYTES = 1024 * 1024 * 1024
_MAX_PATH_ENTRIES = 64
_MAX_LIBRARY_ENTRIES = 4096
# Each release's own jar; Windows file names ignore case.
_RELEASE_JAR = re.compile(r"signal-cli-.*\.jar", re.IGNORECASE)
# Homebrew first (Linuxbrew on Linux), then PATH, then the Linux native build's
# documented locations (/opt/signal-cli, linked from /usr/local/bin).
_FIRST = {
    "darwin": ("/opt/homebrew/bin/signal-cli", "/usr/local/bin/signal-cli"),
    "linux": ("/home/linuxbrew/.linuxbrew/bin/signal-cli",),
}
_LAST = {"linux": ("/usr/local/bin/signal-cli", "/opt/signal-cli")}
# Java prints --version with the platform line separator, \r\n on Windows.
_VERSION = re.compile(
    r"signal-cli ([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,4})(?:[-+][0-9A-Za-z.-]{1,32})?(?:\r?\n)?"
)
_digests: dict[tuple, str] = {}
_versions: dict[tuple, tuple[int, int, int]] = {}
_guard = threading.Lock()


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


class SignalCliUnavailable(RuntimeError):
    """A content-free executable identity failure."""


@dataclass(frozen=True, repr=False)
class SignalCli:
    path: str  # the pinned file: the executable, or signal-cli.bat on Windows
    digest: str
    version: tuple[int, int, int]
    launcher: tuple[str, ...] = ()  # Windows: java.exe, JVM options, classpath, main class

    @property
    def label(self) -> str:
        return ".".join(map(str, self.version))

    @property
    def command(self) -> tuple[str, ...]:
        return self.launcher or (self.path,)

    @property
    def executable(self) -> str:
        return self.command[0]


def _stat_key(path: str):
    info = os.stat(path)
    return (path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _digest(path: str) -> str:
    """SHA-256 of the pinned file, memoized by its exact stat identity."""
    key = _stat_key(path)
    with _guard:
        cached = _digests.get(key)
    if cached is not None:
        return cached
    with open(path, "rb") as stream:
        digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
    with _guard:
        if len(_digests) > 64:
            _digests.clear()
        _digests[key] = digest
    return digest


def _regular_file(path: str) -> str | None:
    """The resolved path of an existing regular file within the size bound, else None."""
    try:
        resolved = os.path.realpath(path, strict=True)
        info = os.stat(resolved)
    except OSError, ValueError:
        return None
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= _MAX_BYTES:
        return None
    return resolved


def _is_directory(path: str) -> bool:
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except OSError, ValueError:
        return False


def _library_names(library: str) -> tuple[str, ...] | None:
    """The entry names of a release's lib folder; None when unreadable or implausibly large."""
    try:
        with os.scandir(library) as entries:
            names = tuple(entry.name for _, entry in zip(range(_MAX_LIBRARY_ENTRIES + 1), entries))
    except OSError, ValueError:
        return None
    return names if len(names) <= _MAX_LIBRARY_ENTRIES else None


def environment(executable: str) -> dict[str, str]:
    """A closed environment: no JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS, proxy or locale injection.

    Off macOS an absolute JAVA_HOME passes through, since the JVM build's start
    script uses it to find Java; Homebrew's signal-cli on macOS is a native build.
    """
    system = _system()
    folder = (ntpath if system == "win32" else posixpath).dirname(executable)
    return closed_environment((folder,), java_home=system != "darwin", system=system)


def version(path: str, command: tuple[str, ...] = ()) -> tuple[int, int, int] | None:
    """signal-cli's own --version, memoized by the pinned file and the exact command."""
    command = command or (path,)
    try:
        key = (_stat_key(path), command)
    except OSError:
        return None
    with _guard:
        if key in _versions:
            return _versions[key]
    try:
        # A JVM may warn on stderr, which counts toward the output limit.
        result = run_bounded(
            command + ("--version",),
            timeout=20,
            limit=4096,
            environment=environment(command[0]),
        )
        match = _VERSION.fullmatch(result.stdout.decode("ascii"))
    except ProcessUnavailable, UnicodeError, ValueError:
        return None
    if result.returncode or match is None:
        return None
    found = tuple(map(int, match.groups()))
    with _guard:
        _versions[key] = found
    return found


def _candidates():
    """POSIX executables to try, in order; a relative PATH entry is never used."""
    system = _system()
    yield from _FIRST.get(system, ())
    found = shutil.which("signal-cli")
    if found and os.path.isabs(found):
        yield found
    yield from _LAST.get(system, ())


def _path_entries() -> list[str]:
    """Windows PATH folders in order: drive-qualified only, never the current folder."""
    entries, seen = [], set()
    for item in (os.environ.get("PATH") or "").split(";")[:_MAX_PATH_ENTRIES]:
        item = item.strip()
        if len(item) > 2 and item[0] == item[-1] == '"':
            item = item[1:-1]
        if absolute_directory(item, system="win32") and item.lower() not in seen:
            seen.add(item.lower())
            entries.append(item)
    return entries


def find_java() -> str | None:
    """Windows: JAVA_HOME's java.exe when JAVA_HOME is absolute, else the first on PATH."""
    candidates = []
    home = os.environ.get("JAVA_HOME")
    if absolute_directory(home, system="win32"):
        candidates.append(ntpath.join(home, "bin", "java.exe"))
    candidates.extend(ntpath.join(entry, "java.exe") for entry in _path_entries())
    for candidate in candidates:
        resolved = _regular_file(candidate)
        if (
            resolved is not None
            and absolute_executable(resolved, system="win32")
            and ntpath.basename(resolved).lower() == "java.exe"
        ):
            return resolved
    return None


def _windows_installs():
    """(signal-cli.bat, lib folder) for each <release>\\bin\\signal-cli.bat on PATH.

    Raises SignalCliUnavailable for a release whose lib folder holds more than one
    signal-cli jar: releases extracted over each other, which lib\\* would load in
    an unspecified order.
    """
    for entry in _path_entries():
        script = _regular_file(ntpath.join(entry, "signal-cli.bat"))
        # A path check only: the .bat is pinned and hashed, never run.
        if script is None or not absolute_directory(script, system="win32"):
            continue
        folder = ntpath.dirname(script)
        library = ntpath.join(ntpath.dirname(folder), "lib")
        if ntpath.basename(folder).lower() != "bin" or not _is_directory(library):
            continue
        names = _library_names(library)
        if names is None:
            continue
        if sum(1 for name in names if _RELEASE_JAR.fullmatch(name)) > 1:
            raise SignalCliUnavailable("mixed_signal_cli_releases")
        yield script, library


def _launcher(java: str, library: str) -> tuple[str, ...]:
    # The Java launcher itself expands the lib\* classpath wildcard to every jar there.
    return (java, *JVM_OPTIONS, "-classpath", ntpath.join(library, "*"), MAIN_CLASS)


def _posix():
    for candidate in _candidates():
        resolved = _regular_file(candidate)
        if resolved is not None and os.access(resolved, os.X_OK):
            yield resolved, resolved, ()


def _windows():
    java = find_java()
    if java is None:
        return
    for script, library in _windows_installs():
        yield ntpath.normcase(script), script, _launcher(java, library)


def find() -> tuple[SignalCli | None, tuple[int, int, int] | None]:
    """The first supported signal-cli, or the version of an unsupported one found.

    On Windows, a mixed release reached before a supported one raises SignalCliUnavailable.
    """
    seen, too_old = set(), None
    for key, path, launcher in _windows() if _system() == "win32" else _posix():
        if key in seen:
            continue
        seen.add(key)
        found = version(path, launcher)
        if found is None:
            continue
        if found < MINIMUM:
            too_old = too_old or found
            continue
        return SignalCli(path, _digest(path), found, launcher), too_old
    return None, too_old


def require_identity(settings) -> SignalCli:
    """Re-derive the exact pinned executable; any drift fails closed."""
    current, _ = find()
    if current is None or (settings["cli_path"], settings["cli_digest"]) != (
        current.path,
        current.digest,
    ):
        raise SignalCliUnavailable("signal_cli_identity_changed")
    return current


def _command(cli: SignalCli, *arguments: str) -> tuple[str, ...]:
    # java.exe on Windows expands unquoted wildcards in the arguments after the main class.
    if cli.launcher and any("*" in item or "?" in item for item in arguments):
        raise SignalCliUnavailable("invalid_signal_cli_argument")
    return cli.command + arguments


def _base(data: Path) -> tuple[str, ...]:
    # Identity changes are never trusted automatically; logs are scrubbed and discarded.
    return ("--data-dir", str(data), "--scrub-log", "--trust-new-identities", "on-first-use")


def link_command(cli: SignalCli, data: Path) -> tuple[str, ...]:
    """Multi-account JSON-RPC for startLink/finishLink only; it receives nothing."""
    return _command(cli, *_base(data), "jsonRpc", "--receive-mode", "manual")


def session_command(cli: SignalCli, data: Path, account: str) -> tuple[str, ...]:
    """One account's JSON-RPC session; downloads and stories are never fetched."""
    return _command(
        cli,
        *_base(data),
        "-a",
        account,
        "jsonRpc",
        "--receive-mode",
        "manual",
        "--ignore-attachments",
        "--ignore-stories",
        "--ignore-avatars",
        "--ignore-stickers",
    )
