"""Deadline and output bounded subprocesses for fixed, local setup operations."""

from __future__ import annotations

import os
import selectors
import signal
import subprocess
import time
from dataclasses import dataclass


class ProcessUnavailable(RuntimeError):
    def __init__(self, code: str, *, started: bool):
        super().__init__(code)
        self.code = code
        self.started = started


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    stdout: bytes


def _terminate(process):
    # Descendants must not retain pipe handles or continue a cancelled installer.
    # Stopping a process cannot undo any package/native effect it already performed.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=2)


def run_bounded(argv: tuple[str, ...], *, timeout: float = 10, limit: int = 65_536,
                environment: dict[str, str] | None = None) -> ProcessResult:
    if (
        not argv or not os.path.isabs(argv[0])
        or any(type(value) is not str or not value or "\0" in value for value in argv)
        or type(timeout) not in (int, float) or not 0 < timeout <= 240
        or type(limit) is not int or not 1 <= limit <= 65_536
    ):
        raise ValueError("invalid_setup_process")
    try:
        process = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, close_fds=True, env=environment,
        )
    except OSError:
        raise ProcessUnavailable("process_unavailable", started=False) from None
    deadline = time.monotonic() + timeout
    output = bytearray()
    size = 0
    try:
        with selectors.DefaultSelector() as selector:
            for stream in (process.stdout, process.stderr):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ProcessUnavailable("process_timeout", started=True)
                for key, _ in selector.select(min(remaining, 0.25)):
                    try:
                        value = os.read(key.fd, 8192)
                    except BlockingIOError:
                        continue
                    if not value:
                        selector.unregister(key.fileobj)
                        continue
                    size += len(value)
                    if size > limit:
                        raise ProcessUnavailable("process_output_limit", started=True)
                    if key.fileobj is process.stdout:
                        output.extend(value)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProcessUnavailable("process_timeout", started=True)
            try:
                return ProcessResult(process.wait(timeout=remaining), bytes(output))
            except subprocess.TimeoutExpired:
                raise ProcessUnavailable("process_timeout", started=True) from None
    except (OSError, ValueError):
        raise ProcessUnavailable("process_io_unavailable", started=True) from None
    finally:
        try:
            _terminate(process)
        finally:
            process.stdout.close()
            process.stderr.close()
