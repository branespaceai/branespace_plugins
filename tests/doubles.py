"""Shared synthetic doubles. Tests never start Node, contact WhatsApp or read real keys.

The process helpers drive real POSIX children; the Windows doubles record the
Windows arguments while those children still run as real POSIX processes.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel import devices, helper
from whatsapp_channel.helper import HelperIdentity
from whatsapp_channel.routing import Route

FAKE = str(Path(__file__).with_name("fake_helper.py"))
ROUTE = Route(ACCOUNT, LID)
# Stands in for Signal/noise key material that must never leave the device folder.
KEY_SENTINEL = "SENTINEL-PRIVATE-KEY-MATERIAL"
DIGEST = "sha256:" + "a" * 64
IDENTITY = HelperIdentity("/fixture/node", DIGEST, "sha256:" + "b" * 64, "/fixture/helper")


def command(mode: str, device) -> tuple[str, ...]:
    return (sys.executable, "-B", FAKE, mode, str(device))


def environment(scenario: dict | None = None) -> dict[str, str]:
    return {"FAKE_WHATSAPP": json.dumps(scenario or {}), "PATH": "/usr/bin:/bin"}


@contextmanager
def isolated_state():
    """A private temporary state root in place of ~/Library/Application Support."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "WhatsApp"
        with (
            patch.object(devices, "state_root", return_value=root),
            patch.object(helper, "state_root", return_value=root),
        ):
            yield root


def linked_device(root: Path, *, account=ACCOUNT, lid=LID, device_id="0" * 32) -> Path:
    path = devices.private_directory(root / "devices") / device_id
    path.mkdir(mode=0o700)
    me = {"id": account.replace("@", ":3@")}
    if lid:
        me["lid"] = lid.replace("@", ":3@")
    creds = {"me": me, "noiseKey": {"private": {"type": "Buffer", "data": KEY_SENTINEL}}}
    (path / "creds.json").write_text(json.dumps(creds))
    return path


class Receiver:
    """A revocable receive context that records offered evidence."""

    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after: int = 1, active_checks: int | None = None):
        self.offered = []
        self._stop_after = stop_after
        self._checks = active_checks
        self._guard = threading.Lock()

    @property
    def active(self) -> bool:
        with self._guard:
            if self._checks is not None:
                self._checks -= 1
                if self._checks < 0:
                    return False
            return len(self.offered) < self._stop_after

    def offer(self, message) -> None:
        self.offered.append(message)


PY = sys.executable
ROOT = Path(__file__).resolve().parents[1]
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

# A newline-framed stdio helper for transport tests, run as ``python -c``: mode is argv[1].
LINE_HELPER = """
import os, signal, subprocess, sys, time

out = sys.stdout.buffer
mode = sys.argv[1]
arg = sys.argv[2] if len(sys.argv) > 2 else ""


def echo():
    for line in sys.stdin.buffer:
        out.write(line)
        out.flush()


if mode == "echo":
    echo()
    if arg:
        with open(arg, "w") as marker:
            marker.write("saved\\n")
elif mode == "burst":
    out.write(b"one\\ntwo\\nthr")
    out.flush()
    time.sleep(0.2)
    out.write(b"ee\\n")
    out.flush()
    echo()
elif mode == "exact":
    size = int(arg)
    out.write(b"a" * (size - 1) + b"\\n")
    out.write(b"b" * size + b"\\n")
    out.flush()
    echo()
elif mode == "partial":
    out.write(b"c" * int(arg))
    out.flush()
    time.sleep(30)
elif mode == "stderr_flood":
    for _ in range(128):
        sys.stderr.buffer.write(b"e" * 65_536)
    sys.stderr.flush()
    echo()
elif mode == "deaf":
    time.sleep(60)
elif mode == "stubborn":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    sys.stdin.buffer.read()
    time.sleep(60)
elif mode == "spawn":
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with open(arg + ".tmp", "w") as record:
        record.write(f"{child.pid}\\n")
    os.replace(arg + ".tmp", arg)
    echo()
elif mode == "exit":
    sys.exit(3)
"""


def line_helper(mode: str, *args: str, python: str = PY) -> tuple[str, ...]:
    return (python, "-B", "-c", LINE_HELPER, mode, *args)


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
