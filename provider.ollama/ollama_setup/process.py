"""Keep installer child custody when Core exits or cancellation is requested."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from .network import SetupUnavailable


def setup_environment():
    """Native setup needs the user's OS session, never Core's cloud credentials."""
    environment = {
        name: os.environ[name]
        for name in (
            "HOME",
            "USER",
            "LOGNAME",
            "PATH",
            "USERPROFILE",
            "USERNAME",
            "USERDOMAIN",
            "LOCALAPPDATA",
            "APPDATA",
            "SYSTEMROOT",
            "SYSTEMDRIVE",
            "WINDIR",
            "COMSPEC",
            "OS",
            "PROCESSOR_ARCHITECTURE",
            "PROGRAMDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "TEMP",
            "TMP",
            "TMPDIR",
            "OLLAMA_MODELS",
        )
        if name in os.environ
    }
    if os.name == "nt" and "APPDATA" not in environment and "USERPROFILE" in environment:
        environment["APPDATA"] = str(Path(environment["USERPROFILE"]) / "AppData" / "Roaming")
    environment.update({"OLLAMA_HOST": "127.0.0.1:11434", "OLLAMA_NO_CLOUD": "1"})
    return environment


# stdin remains open only while the invoking host owns the effect. Its EOF
# survives abrupt parent death, unlike a watchdog thread in that parent.
# Read raw fd 0 rather than sys.stdin.buffer so Windows CPython finalization
# never blocks or aborts on a BufferedReader lock held by the daemon thread.
_WATCHDOG = r"""
import json, os, signal, subprocess, threading
buf = bytearray()
while b"\n" not in buf and len(buf) < 65537:
    chunk = os.read(0, 65537 - len(buf))
    if not chunk:
        break
    buf.extend(chunk)
line, sep, extra = bytes(buf).partition(b"\n")
args = json.loads(line) if sep else None
if type(args) is not list or not args or not all(type(x) is str for x in args):
    raise SystemExit(2)
flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL, close_fds=True, start_new_session=os.name != "nt",
    creationflags=flags)
def stop():
    if not extra:
        os.read(0, 1)
    if child.poll() is None:
        try:
            if os.name == "nt": child.kill()
            else: os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError: pass
threading.Thread(target=stop, daemon=True).start()
raise SystemExit(0 if child.wait() == 0 else 1)
"""


def run_owned(args, progress, *, timeout=180, env=None):
    progress("installing")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    process = subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", _WATCHDOG],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=setup_environment() if env is None else env,
        creationflags=creationflags,
    )
    deadline = time.monotonic() + timeout
    try:
        process.stdin.write(json.dumps(args).encode() + b"\n")
        process.stdin.flush()
        while process.poll() is None:
            progress("installing")
            if time.monotonic() >= deadline:
                raise SetupUnavailable()
            time.sleep(0.2)
        if process.returncode:
            raise SetupUnavailable()
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            # Uncertain custody remains a failed invocation, never success or a
            # retry. Native installer services can outlive the child on Windows.
            process.kill()
            process.wait(timeout=10)
            raise SetupUnavailable() from None
