"""Shared helpers for the portable runner and opener.

OS simulation for both seams, real POSIX children and Windows doubles, adapted
from the portable reference tests; only what this plugin's copies need.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

from googlechat_channel import native_open, native_process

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


@contextlib.contextmanager
def on(system: str):
    """Simulate ``system`` for the opener and for the runner's closed environment.

    Both copies read their own seam: patching only the opener's would let
    closed_environment() follow the host, so a simulated macOS on a Windows host
    would build a Windows environment.
    """
    with (
        mock.patch.object(native_open, "_system", return_value=system),
        mock.patch.object(native_process, "_system", return_value=system),
    ):
        yield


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
    """msvcrt.setmode, recorded."""

    def __init__(self):
        self.calls = []

    def setmode(self, fd, mode):
        self.calls.append(("setmode", fd, mode))
        return mode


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
