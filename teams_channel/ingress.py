"""The parent side of the isolated push listener: start, feed keys, read events, stop.

The child holds no Core authority and no connection secret; it only verifies
Microsoft's signature and relays verified activities, which are still
untrusted evidence here (ADR-170, 2026-09-28 amendment).

The child gets a closed environment, the filesystem root as its directory and
its own process group. A child that ignores EOF is killed with its process
tree: killpg on POSIX, taskkill /T on Windows, which cannot reach a descendant
whose parent has already exited. The listener starts no process of its own; a
Windows venv python.exe is a launcher whose child is reached while it lives.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .native_process import (
    absolute_executable,
    child_process_options,
    closed_environment,
    kill_process_tree,
)

PORT = 3978
MAX_EVENT_BYTES = 524_288
_CHILD = Path(__file__).with_name("ingress_child.py")
_claims: set[int] = set()
_claims_guard = threading.Lock()


class IngressUnavailable(RuntimeError):
    """Content-free: the listener is not (or no longer) receiving."""


@contextmanager
def claim(port: int):
    """One listener per port in this process; a second could never bind anyway."""
    with _claims_guard:
        if port in _claims:
            raise IngressUnavailable("ingress_busy")
        _claims.add(port)
    try:
        yield
    finally:
        with _claims_guard:
            _claims.discard(port)


class Ingress:
    def __init__(self, *, port: int, audience: str, keys: dict, python: str = sys.executable):
        self._command = (python, "-I", "-S", "-B", str(_CHILD))
        self._config = {"port": port, "audience": audience, "keys": keys}
        self._events = queue.Queue(maxsize=64)
        self._failed = threading.Event()
        self._ready = threading.Event()
        self._unknown_key = threading.Event()
        self._writes = threading.Lock()
        self._process = None
        self._reader = None

    def start(self, *, timeout: float = 10.0) -> None:
        if not absolute_executable(self._command[0]):
            raise IngressUnavailable("ingress_start_failed")
        try:
            self._process = subprocess.Popen(
                self._command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=closed_environment(),
                cwd=os.path.abspath(os.sep),
                **child_process_options(),
            )
        except OSError:
            raise IngressUnavailable("ingress_start_failed") from None
        reader = threading.Thread(target=self._read, name="teams-ingress-reader", daemon=True)
        reader.start()
        self._reader = reader
        self._write(self._config)
        deadline = time.monotonic() + timeout
        while not self._ready.wait(0.1):
            if self._failed.is_set() or time.monotonic() > deadline:
                self.close()
                raise IngressUnavailable("ingress_start_failed")

    def _read(self) -> None:
        try:
            for raw in iter(lambda: self._process.stdout.readline(MAX_EVENT_BYTES + 1), b""):
                if len(raw) > MAX_EVENT_BYTES or not raw.endswith(b"\n"):
                    raise ValueError
                event = json.loads(raw)
                kind = event.get("event") if type(event) is dict else None
                if kind == "ready":
                    self._ready.set()
                elif kind == "unknown_key":
                    self._unknown_key.set()
                elif kind == "activity" and type(event.get("activity")) is dict:
                    self._events.put_nowait(event["activity"])
                else:
                    raise ValueError
        except ValueError, OSError, queue.Full, RecursionError:
            pass
        finally:
            self._failed.set()

    def _write(self, value: dict) -> None:
        raw = (json.dumps(value, separators=(",", ":")) + "\n").encode("utf-8")
        with self._writes:
            try:
                self._process.stdin.write(raw)
                self._process.stdin.flush()
            except OSError, ValueError:
                self._failed.set()

    def take(self, timeout: float):
        """The next verified activity or None; raises once the listener has ended."""
        try:
            return self._events.get(timeout=timeout)
        except queue.Empty:
            if self._failed.is_set():
                raise IngressUnavailable("ingress_ended") from None
            return None

    def key_refresh_wanted(self) -> bool:
        wanted = self._unknown_key.is_set()
        self._unknown_key.clear()
        return wanted

    def update_keys(self, keys: dict) -> None:
        self._write({"keys": keys})

    def close(self) -> None:
        process = self._process
        if process is None:
            return
        try:
            process.stdin.close()
        except OSError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            kill_process_tree(process)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass  # The kill was sent; closing never blocks on an unreaped child.
        # Closing stdout waits for a blocked read, so it is left to the reader while a
        # process out of the kill's reach (or unreaped) still holds the pipe open.
        reader = self._reader
        if reader is not None:
            reader.join(timeout=1)
            if reader.is_alive():
                return
        try:
            process.stdout.close()
        except OSError:
            pass
