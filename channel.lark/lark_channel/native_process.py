"""Deadline and output bounded subprocesses for fixed, local native operations.

One implementation serves macOS, Linux and Windows. Reader threads drain the
pipes on every OS, because Windows select() cannot wait on pipes, so the
Windows path is the same code that runs and is tested on POSIX. Only process
group creation, the process tree kill and the environment block differ.

POSIX: each child leads a new session; the tree kill is killpg(SIGKILL).
Windows: each child gets a new process group and no console window; the tree
kill is %SystemRoot%\\System32\\taskkill.exe /PID n /T /F, falling back to
killing the child alone. Windows can only find descendants through a living
parent, so a descendant orphaned before the kill is out of reach there.
"""

from __future__ import annotations

import ntpath
import os
import posixpath
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

try:
    import msvcrt
except ImportError:
    msvcrt = None

# Windows process creation flags; subprocess defines these names only on Windows.
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
_O_BINARY = 0x8000
_DRIVE_PATH = re.compile(r"[A-Za-z]:[\\/]")
_PATHEXT = re.compile(r"\.[A-Za-z0-9]{1,8}(?:;\.[A-Za-z0-9]{1,8}){0,31};?")
_KILL_SECONDS = 5
_REAP_SECONDS = 2
_JOIN_SECONDS = 1


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


class ProcessUnavailable(RuntimeError):
    def __init__(self, code: str, *, started: bool):
        super().__init__(code)
        self.code = code
        self.started = started


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    stdout: bytes


def _clean(value) -> bool:
    return type(value) is str and bool(value) and not any(c in value for c in "\0\r\n")


def _windows_path(value) -> bool:
    """A drive-qualified absolute Windows path: no UNC, device or stream syntax."""
    return (
        _clean(value)
        and _DRIVE_PATH.match(value) is not None
        and ntpath.isabs(value)
        and ":" not in value[2:]
        and not any(c in value for c in '"<>|?*')
    )


def absolute_executable(path, *, system: str | None = None) -> bool:
    """An absolute executable path. On Windows, drive-qualified and never a batch file."""
    if (system or _system()) == "win32":
        # CreateProcess hands .bat/.cmd files to cmd.exe, which reparses the
        # whole command line: a shell by another name. Windows also ignores
        # trailing dots and spaces in a file name.
        return _windows_path(path) and not path.rstrip(". ").lower().endswith((".bat", ".cmd"))
    return _clean(path) and posixpath.isabs(path)


def absolute_directory(path, *, system: str | None = None) -> bool:
    if (system or _system()) == "win32":
        return _windows_path(path)
    return _clean(path) and posixpath.isabs(path)


def child_process_options(*, system: str | None = None) -> dict:
    """Popen keywords that put the child in its own killable process group."""
    if (system or _system()) == "win32":
        return {"creationflags": CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW, "close_fds": True}
    return {"start_new_session": True, "close_fds": True}


def binary_pipes(*streams, system: str | None = None) -> None:
    """Keep the C runtime from translating bytes on Windows pipe descriptors."""
    if (system or _system()) != "win32" or msvcrt is None:
        return
    for stream in streams:
        if stream is not None:
            msvcrt.setmode(stream.fileno(), getattr(os, "O_BINARY", _O_BINARY))


def _environ(name: str) -> str | None:
    """One inherited value, matched case-insensitively as Windows does."""
    value = os.environ.get(name)
    if value is None:
        value = next((v for k, v in os.environ.items() if k.upper() == name), None)
    return value


def _windows_root() -> str | None:
    root = _environ("SYSTEMROOT")
    return root if _windows_path(root) else None


def _kill_leader(process) -> None:
    try:
        if process.poll() is None:
            process.kill()
    except OSError:
        pass


def _taskkill(pid: int) -> bool:
    root = _windows_root()
    if root is None:
        return False
    command = (ntpath.join(root, "System32", "taskkill.exe"), "/PID", str(pid), "/T", "/F")
    try:
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=closed_environment(system="win32"),
            timeout=_KILL_SECONDS,
            creationflags=CREATE_NO_WINDOW,
            close_fds=True,
        )
    except OSError, ValueError, subprocess.SubprocessError:
        return False
    return result.returncode == 0


def kill_process_tree(process, *, system: str | None = None) -> None:
    """Kill the child and every descendant still reachable. Never raises.

    Stopping a process cannot undo any effect it already performed.
    """
    if (system or _system()) == "win32":
        # A PID stays reserved while Popen holds the process handle, so this
        # never targets a reused PID; an exited child has no findable tree.
        if process.poll() is None:
            _taskkill(process.pid)
        _kill_leader(process)
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        # macOS answers EPERM for a group holding only an unreaped child.
        _kill_leader(process)


def terminate_process_tree(process, *, system: str | None = None) -> None:
    """Ask the tree to end, letting it save state; Windows has no such signal."""
    if (system or _system()) == "win32":
        # A child without a console receives no console control event.
        kill_process_tree(process, system="win32")
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except OSError:
        try:
            if process.poll() is None:
                process.terminate()
        except OSError:
            pass


def _posix_environment(directories: list[str], system: str) -> dict[str, str]:
    path = []
    for item in (*directories, "/usr/bin", "/bin"):
        if item not in path:
            path.append(item)
    environment = {"PATH": ":".join(path)}
    try:
        home = str(Path.home())
    except RuntimeError, KeyError, OSError:
        # No HOME and no passwd entry (some service accounts): omit it, never fail.
        home = None
    if home and os.path.isabs(home):
        environment["HOME"] = home
    environment["TMPDIR"] = tempfile.gettempdir()
    # glibc and musl always have C.UTF-8; en_US.UTF-8 is often absent on Linux.
    environment["LANG"] = "en_US.UTF-8" if system == "darwin" else "C.UTF-8"
    return environment


def _windows_environment(directories: list[str]) -> dict[str, str]:
    root = _windows_root()
    environment = {}
    path = []
    for item in (*directories, *((ntpath.join(root, "System32"), root) if root else ())):
        if item.lower() not in (known.lower() for known in path):
            path.append(item)
    if path:
        environment["PATH"] = ";".join(path)
    if root:
        environment["SYSTEMROOT"] = root
    windir = _environ("WINDIR")
    windir = windir if _windows_path(windir) else root
    if windir:
        environment["WINDIR"] = windir
    for name in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        value = _environ(name)
        if _windows_path(value):
            environment[name] = value
    pathext = _environ("PATHEXT")
    if type(pathext) is str and _PATHEXT.fullmatch(pathext):
        environment["PATHEXT"] = pathext
    comspec = _environ("COMSPEC")
    if _windows_path(comspec):
        environment["COMSPEC"] = comspec
    elif root:
        environment["COMSPEC"] = ntpath.join(root, "System32", "cmd.exe")
    return environment


def closed_environment(
    executable_dirs=(), *, java_home: bool = False, system: str | None = None
) -> dict[str, str]:
    """A fixed child environment: nothing inherited except named, validated values.

    No proxy, locale, loader, JAVA_TOOL_OPTIONS or NODE_OPTIONS injection reaches
    the child. An invalid directory raises ValueError instead of splitting PATH.
    """
    system = system or _system()
    windows = system == "win32"
    separator = ";" if windows else ":"
    directories = []
    for directory in executable_dirs:
        if not absolute_directory(directory, system=system) or separator in directory:
            raise ValueError("invalid_environment")
        directories.append(directory)
    if windows:
        environment = _windows_environment(directories)
    else:
        environment = _posix_environment(directories, system)
    if java_home:
        # POSIX names are case-sensitive; only Windows matches them loosely.
        value = _environ("JAVA_HOME") if windows else os.environ.get("JAVA_HOME")
        if absolute_directory(value, system=system) and separator not in value:
            environment["JAVA_HOME"] = value
    if windows:
        # CreateProcess documents a block sorted case-insensitively by name.
        environment = dict(sorted(environment.items(), key=lambda item: item[0].upper()))
    return environment


class _Drain:
    """What the reader and writer threads of one run report to the caller."""

    def __init__(self, limit: int):
        self.limit = limit
        self.size = 0
        self.stdout = bytearray()
        self.active = 0
        self.overflow = False
        self.failed = False
        self.changed = threading.Condition()

    def finish(self, *, failed: bool = False) -> None:
        with self.changed:
            self.active -= 1
            self.failed = self.failed or failed
            self.changed.notify_all()


def _pump(stream, drain: _Drain, keep: bool) -> None:
    # This thread alone owns and closes its pipe, so no descriptor is closed
    # while a blocking read still uses it.
    failed = False
    try:
        descriptor = stream.fileno()
        while True:
            chunk = os.read(descriptor, 8192)
            if not chunk:
                break
            with drain.changed:
                drain.size += len(chunk)
                if drain.size > drain.limit:
                    drain.overflow = True
                    break
                if keep:
                    drain.stdout.extend(chunk)
    except OSError, ValueError:
        failed = True
    finally:
        try:
            stream.close()
        except OSError:
            pass
        drain.finish(failed=failed)


def _feed(stream, data: bytes, drain: _Drain) -> None:
    failed = False
    try:
        descriptor = stream.fileno()
        view = memoryview(data)
        while view:
            view = view[os.write(descriptor, view) :]
    except OSError, ValueError:
        failed = True
    finally:
        try:
            stream.close()
        except OSError:
            failed = True
        drain.finish(failed=failed)


def _cleanup(process, threads) -> None:
    kill_process_tree(process)
    try:
        process.wait(timeout=_REAP_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    # A descendant that escaped the tree kill may still hold a pipe; its reader
    # then ends at that descendant's exit, never blocking this caller.
    until = time.monotonic() + _JOIN_SECONDS
    for thread in threads:
        thread.join(max(0.0, until - time.monotonic()))


def run_bounded(
    argv: tuple[str, ...],
    *,
    timeout: float = 10,
    limit: int = 65_536,
    environment: dict[str, str] | None = None,
    cwd: str | None = None,
    input: bytes | None = None,
) -> ProcessResult:
    """Run one fixed command. Small ``input`` goes to stdin, never into argv.

    stdout and stderr both count toward ``limit``; only stdout is returned.
    The whole process tree is killed when the run ends, however it ends.
    """
    if (
        not argv
        or not absolute_executable(argv[0])
        or any(type(value) is not str or not value or "\0" in value for value in argv)
        or type(timeout) not in (int, float)
        or not 0 < timeout <= 240
        or type(limit) is not int
        or not 1 <= limit <= 65_536
        or (cwd is not None and not absolute_directory(cwd))
        or (input is not None and (type(input) is not bytes or len(input) > 4096))
    ):
        raise ValueError("invalid_setup_process")
    try:
        process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL if input is None else subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
            cwd=cwd,
            **child_process_options(),
        )
    except OSError:
        raise ProcessUnavailable("process_unavailable", started=False) from None
    deadline = time.monotonic() + timeout
    drain = _Drain(limit)
    work = [(_pump, (process.stdout, drain, True)), (_pump, (process.stderr, drain, False))]
    if input is not None:
        # A writer thread keeps the deadline even where a pipe write blocks.
        work.append((_feed, (process.stdin, input, drain)))
    threads = []
    try:
        binary_pipes(process.stdin, process.stdout, process.stderr)
        for target, arguments in work:
            thread = threading.Thread(target=target, args=arguments, daemon=True)
            with drain.changed:
                drain.active += 1
            try:
                thread.start()
            except BaseException:
                with drain.changed:
                    drain.active -= 1
                raise
            threads.append(thread)
    except BaseException as error:
        # Pipes whose thread never started have no other owner to close them.
        for _, arguments in work[len(threads) :]:
            try:
                arguments[0].close()
            except OSError:
                pass
        _cleanup(process, threads)
        if isinstance(error, OSError | RuntimeError):
            raise ProcessUnavailable("process_io_unavailable", started=True) from None
        raise
    try:
        with drain.changed:
            while drain.active and not drain.overflow and not drain.failed:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ProcessUnavailable("process_timeout", started=True)
                drain.changed.wait(remaining)
            if drain.overflow:
                raise ProcessUnavailable("process_output_limit", started=True)
            if drain.failed:
                raise ProcessUnavailable("process_io_unavailable", started=True)
            output = bytes(drain.stdout)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProcessUnavailable("process_timeout", started=True)
        try:
            return ProcessResult(process.wait(timeout=remaining), output)
        except subprocess.TimeoutExpired:
            raise ProcessUnavailable("process_timeout", started=True) from None
    finally:
        _cleanup(process, threads)
