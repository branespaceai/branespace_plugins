"""Platform doubles: real child processes on POSIX and doubles for Windows APIs.

Shared with the reference tests of the copied native_process and native_open modules.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

PY = sys.executable
REAL_POPEN = subprocess.Popen
WINDOWS_PYTHON = "C:\\Python314\\python.exe"
WINDOWS_ENVIRON = {
    "SystemRoot": "C:\\Windows",
    "WINDIR": "C:\\Windows",
    "USERPROFILE": "C:\\Users\\ada",
    "APPDATA": "C:\\Users\\ada\\AppData\\Roaming",
    "LOCALAPPDATA": "C:\\Users\\ada\\AppData\\Local",
    "TEMP": "C:\\Users\\ada\\AppData\\Local\\Temp",
    "TMP": "C:\\Users\\ada\\AppData\\Local\\Temp",
    "PATHEXT": ".COM;.EXE;.BAT;.CMD",
    "COMSPEC": "C:\\Windows\\System32\\cmd.exe",
    "PATH": "C:\\Users\\ada\\evil;C:\\Windows\\System32",
    "HTTPS_PROXY": "http://proxy.invalid:8080",
    "JAVA_TOOL_OPTIONS": "-javaagent:C:\\evil.jar",
    "NODE_OPTIONS": "--require C:\\evil.js",
    "BRANESPACE_TEST_SECRET": "must-not-leak",
}


def alive(pid: int) -> bool:
    """A live, non-zombie process."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except OSError:
        return True
    return state not in ("Z", "X")


def wait_dead(pid: int, seconds: float = 5.0) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if not alive(pid):
            return True
        time.sleep(0.02)
    return not alive(pid)


def read_pid(path: Path, seconds: float = 10.0) -> int:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        try:
            text = path.read_text()
            if text.endswith("\n"):
                return int(text)
        except OSError, ValueError:
            pass
        time.sleep(0.02)
    raise AssertionError("child never reported its pid")


def kill_quietly(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


class FakeMsvcrt:
    """msvcrt.setmode and msvcrt.locking, with byte-range locks shared per file."""

    LK_UNLCK = 0
    LK_LOCK = 1
    LK_NBLCK = 2

    def __init__(self):
        self.calls = []
        self.held = {}

    def setmode(self, fd, mode):
        self.calls.append(("setmode", fd, mode))
        return mode

    def locking(self, fd, mode, nbytes):
        position = os.lseek(fd, 0, os.SEEK_CUR)
        self.calls.append(("locking", mode, nbytes, position))
        info = os.fstat(fd)
        key = (info.st_dev, info.st_ino, position)
        if mode == self.LK_NBLCK:
            if key in self.held:
                raise OSError(13, "Permission denied")
            self.held[key] = fd
        elif mode == self.LK_UNLCK:
            if self.held.get(key) != fd:
                raise OSError(13, "Permission denied")
            del self.held[key]
        else:
            raise AssertionError("only non-blocking locks are expected")


class WindowsProcesses:
    """Popen and taskkill doubles that record Windows arguments.

    Each Windows child really runs as a POSIX child in its own session, so the
    tested code drives real pipes, deadlines and deaths.
    """

    def __init__(self, *, taskkill_code: int = 0, taskkill_error=None, taskkill_kills=True):
        self.spawned = []
        self.taskkills = []
        self.taskkill_code = taskkill_code
        self.taskkill_error = taskkill_error
        self.taskkill_kills = taskkill_kills

    def popen(self, argv, **kwargs):
        self.spawned.append((tuple(argv), dict(kwargs)))
        if "creationflags" not in kwargs or "start_new_session" in kwargs:
            raise AssertionError("Windows children need creation flags, not sessions")
        options = dict(kwargs)
        del options["creationflags"]
        options["start_new_session"] = True
        argv = list(argv)
        if argv[0] == WINDOWS_PYTHON:
            argv[0] = PY
        return REAL_POPEN(argv, **options)

    def run(self, command, **kwargs):
        self.taskkills.append((tuple(command), dict(kwargs)))
        if self.taskkill_error is not None:
            raise self.taskkill_error
        if self.taskkill_kills:
            try:
                os.killpg(int(command[2]), signal.SIGKILL)
            except OSError:
                pass
        return subprocess.CompletedProcess(command, self.taskkill_code)
