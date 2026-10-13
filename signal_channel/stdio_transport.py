"""Portable stdio transport for one long-lived, newline-framed helper process.

Reader threads block on the pipes on every OS; every write goes through one
writer thread, so a caller's deadline holds even where a Windows pipe write
would block. The protocol client above keeps requests, results and
notifications; this module owns only the process, its pipes and loss.

Loss semantics match the selector clients it replaces: stdout EOF, a read
error, a line longer than ``max_line`` or a callback exception ends delivery
and reports loss once. A write that fails or misses its deadline breaks the
transport, because a partial frame may already be in the pipe; it is never
retried or followed by another frame.
"""

from __future__ import annotations

import collections
import os
import subprocess
import threading
import time

from .native_process import (
    absolute_directory,
    absolute_executable,
    binary_pipes,
    child_process_options,
    kill_process_tree,
    terminate_process_tree,
)

_CHUNK = 16_384
_JOIN_SECONDS = 1.0
_ESCALATION_SECONDS = 1.0


class _Write:
    __slots__ = ("data", "done", "ok")

    def __init__(self, data: bytes):
        self.data = data
        self.done = threading.Event()
        self.ok = False


class LineTransport:
    """Spawn once, deliver whole lines, write under deadlines, stop the whole tree."""

    def __init__(
        self,
        argv: tuple[str, ...],
        *,
        cwd: str,
        env: dict[str, str],
        max_line: int,
        on_line,
        on_lost,
        name: str = "helper",
    ):
        if (
            not argv
            or any(type(x) is not str or not x or "\0" in x for x in argv)
            or not absolute_executable(argv[0])
        ):
            raise ValueError("invalid_helper_command")
        if not absolute_directory(cwd):
            raise ValueError("invalid_helper_directory")
        if type(env) is not dict or any(
            type(k) is not str or type(v) is not str or "\0" in k + v for k, v in env.items()
        ):
            raise ValueError("invalid_helper_environment")
        if type(max_line) is not int or not 2 <= max_line <= 16 * 1_048_576:
            raise ValueError("invalid_line_limit")
        if not callable(on_line) or not callable(on_lost) or type(name) is not str:
            raise ValueError("invalid_transport_callbacks")
        self._argv = tuple(argv)
        self._cwd = cwd
        self._env = dict(env)
        self._max_line = max_line
        self._on_line = on_line
        self._on_lost = on_lost
        self._name = name
        self._lock = threading.Condition()
        self._outbox: collections.deque[_Write] = collections.deque()
        self._process = None
        self._threads: list[threading.Thread] = []
        self._started = False
        self._stopping = False  # no more deliveries or writes
        self._closing = False  # EOF once any in-flight write ends
        self._broken = False  # a write failed or timed out
        self._lost = False

    def start(self) -> None:
        """Start the helper. Raises OSError when it cannot run; never restarts."""
        with self._lock:
            if self._started:
                raise OSError("helper_not_restartable")
            self._started = True
        process = subprocess.Popen(
            self._argv,
            cwd=self._cwd,
            env=self._env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            **child_process_options(),
        )
        with self._lock:
            self._process = process
        try:
            binary_pipes(process.stdin, process.stdout, process.stderr)
            for target, stream, role in (
                (self._read, process.stdout, "out"),
                (self._drain, process.stderr, "err"),
                (self._write_loop, process.stdin, "in"),
            ):
                thread = threading.Thread(
                    target=target, args=(stream,), name=f"{self._name}-{role}", daemon=True
                )
                thread.start()
                self._threads.append(thread)
        except BaseException as error:
            with self._lock:
                self._stopping = True
                self._lock.notify_all()
            kill_process_tree(process)
            # Streams whose thread never started have no other owner to close them.
            for stream in (process.stdout, process.stderr, process.stdin)[len(self._threads) :]:
                try:
                    stream.close()
                except OSError:
                    pass
            try:
                process.wait(timeout=_ESCALATION_SECONDS)
            except subprocess.TimeoutExpired:
                pass
            if isinstance(error, OSError | RuntimeError):
                raise OSError("helper_start_failed") from None
            raise

    def send(self, raw: bytes, deadline: float) -> None:
        """Write one whole frame before ``deadline`` (time.monotonic()).

        Raises TimeoutError or OSError; after either, the transport accepts no
        further frame, since the helper may have received part of this one.
        """
        if type(raw) is not bytes or not raw:
            raise ValueError("invalid_frame")
        job = _Write(raw)
        with self._lock:
            if self._process is None or self._stopping or self._closing or self._broken:
                raise OSError("helper_write_unavailable")
            self._outbox.append(job)
            self._lock.notify_all()
        if not job.done.wait(max(0.0, deadline - time.monotonic())):
            with self._lock:
                self._broken = True
                if job in self._outbox:
                    self._outbox.remove(job)
            raise TimeoutError
        if not job.ok:
            raise OSError("helper_write_failed")

    def terminate(self) -> None:
        """Stop now: no more deliveries or writes; ask the whole tree to end."""
        with self._lock:
            self._stopping = True
            self._cancel_queued()
            process = self._process
        if process is not None and process.poll() is None:
            terminate_process_tree(process)

    def close(self, *, grace: float) -> None:
        """EOF first so the helper can save its state, then escalate to a tree kill."""
        if type(grace) not in (int, float) or not 0 <= grace <= 30:
            raise ValueError("invalid_grace")
        with self._lock:
            self._closing = True
            self._cancel_queued()
            process = self._process
        if process is None:
            return
        try:
            process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            terminate_process_tree(process)
            try:
                process.wait(timeout=_ESCALATION_SECONDS)
            except subprocess.TimeoutExpired:
                kill_process_tree(process)
                try:
                    process.wait(timeout=_ESCALATION_SECONDS)
                except subprocess.TimeoutExpired:
                    pass
        # Descendants still in the helper's process group (POSIX) end with it.
        kill_process_tree(process)
        with self._lock:
            self._stopping = True
            self._lock.notify_all()
        until = time.monotonic() + _JOIN_SECONDS
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(max(0.0, until - time.monotonic()))

    def _cancel_queued(self) -> None:
        while self._outbox:
            self._outbox.popleft().done.set()
        self._lock.notify_all()

    def _lose(self) -> None:
        with self._lock:
            if self._lost or self._stopping or self._closing:
                self._lost = True
                return
            self._lost = True
        self._on_lost()

    def _read(self, stream) -> None:
        # Each thread alone owns and closes its pipe, so no descriptor is closed
        # while a blocking read or write still uses it.
        buffer = bytearray()
        try:
            descriptor = stream.fileno()
            while True:
                part = os.read(descriptor, _CHUNK)
                if not part:
                    return
                buffer.extend(part)
                while True:
                    end = buffer.find(b"\n")
                    if end < 0:
                        if len(buffer) >= self._max_line:
                            return
                        break
                    if end + 1 > self._max_line:
                        return
                    raw = bytes(buffer[: end + 1])
                    del buffer[: end + 1]
                    with self._lock:
                        if self._stopping:
                            return
                    self._on_line(raw)
        except Exception:
            # Loss is content-free: nothing read is logged or kept.
            return
        finally:
            try:
                stream.close()
            except OSError:
                pass
            self._lose()

    def _drain(self, stream) -> None:
        # Drain bytes without logging, decoding, or accumulating them.
        try:
            descriptor = stream.fileno()
            while os.read(descriptor, _CHUNK):
                pass
        except OSError, ValueError:
            self._lose()
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _write_loop(self, stream) -> None:
        try:
            descriptor = stream.fileno()
            while True:
                with self._lock:
                    while not self._outbox and not (self._closing or self._stopping):
                        self._lock.wait()
                    if not self._outbox:
                        return
                    job = self._outbox.popleft()
                try:
                    view = memoryview(job.data)
                    while view:
                        view = view[os.write(descriptor, view) :]
                    job.ok = True
                except OSError, ValueError:
                    with self._lock:
                        self._broken = True
                        self._cancel_queued()
                    return
                finally:
                    job.done.set()
        finally:
            with self._lock:
                self._broken = True
                self._cancel_queued()
            try:
                stream.close()  # EOF: the helper saves its state and exits.
            except OSError:
                pass
