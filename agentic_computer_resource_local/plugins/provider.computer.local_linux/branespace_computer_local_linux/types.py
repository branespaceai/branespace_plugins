from __future__ import annotations

import base64
import selectors
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_MAX_STREAM_BYTES,
)

from .errors import LocalLinuxExecutionOutcomeUnknownError

_READ_CHUNK_BYTES = 65_536


_SELECTOR_QUANTUM_NS = 20_000_000


_MAX_TERMINATION_GRACE_NS = 5_000_000_000


_MAX_CLEANUP_GRACE_NS = 30_000_000_000


_MAX_SELECTOR_QUANTUM_NS = 100_000_000


@dataclass(frozen=True, slots=True)
class _LinuxExecutionPolicy:
    """Operation-affine host context; deliberately not a public request schema."""

    deadline_monotonic_ns: int
    stdout_limit_bytes: int = COMPUTER_EXECUTE_MAX_STREAM_BYTES
    stderr_limit_bytes: int = COMPUTER_EXECUTE_MAX_STREAM_BYTES
    termination_grace_ns: int = 250_000_000
    cleanup_grace_ns: int = 2_000_000_000
    selector_quantum_ns: int = _SELECTOR_QUANTUM_NS
    read_chunk_bytes: int = _READ_CHUNK_BYTES

    def __post_init__(self) -> None:
        bounded_positive = (
            ("deadline", self.deadline_monotonic_ns, None),
            (
                "stdout limit",
                self.stdout_limit_bytes,
                COMPUTER_EXECUTE_MAX_STREAM_BYTES,
            ),
            (
                "stderr limit",
                self.stderr_limit_bytes,
                COMPUTER_EXECUTE_MAX_STREAM_BYTES,
            ),
            (
                "termination grace",
                self.termination_grace_ns,
                _MAX_TERMINATION_GRACE_NS,
            ),
            ("cleanup grace", self.cleanup_grace_ns, _MAX_CLEANUP_GRACE_NS),
            (
                "selector quantum",
                self.selector_quantum_ns,
                _MAX_SELECTOR_QUANTUM_NS,
            ),
            ("read chunk", self.read_chunk_bytes, _READ_CHUNK_BYTES),
        )
        for field_name, value, maximum in bounded_positive:
            if type(value) is not int or value <= 0:
                raise ValueError(f"local Linux execution {field_name} must be positive")
            if maximum is not None and value > maximum:
                raise ValueError(f"local Linux execution {field_name} exceeds its private bound")
        if self.cleanup_grace_ns <= self.termination_grace_ns:
            raise ValueError("local Linux execution cleanup grace must exceed termination grace")


@dataclass(frozen=True, slots=True)
class _LaunchSpec:
    argv: tuple[bytes, ...]
    executable: bytes
    cwd: bytes
    environment: dict[bytes, bytes]


@dataclass(frozen=True, slots=True)
class _ProcessOperations:
    spawn: Callable[
        [
            _LaunchSpec,
            _LinuxExecutionPolicy,
            Callable[[], bool],
        ],
        subprocess.Popen[bytes],
    ]
    monotonic_ns: Callable[[], int]
    selector_factory: Callable[[], selectors.BaseSelector]
    waitid: Callable[[int, int, int], Any]
    waitpid: Callable[[int, int], tuple[int, int]]
    waitstatus_to_exitcode: Callable[[int], int]
    read: Callable[[int, int], bytes]
    set_blocking: Callable[[int, bool], None]
    kill: Callable[[int, int], None]
    killpg: Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class _LaunchOperations:
    monotonic_ns: Callable[[], int]
    selector_factory: Callable[[], selectors.BaseSelector]
    pipe: Callable[[], tuple[int, int]]
    read: Callable[[int, int], bytes]
    set_blocking: Callable[[int, bool], None]
    waitpid: Callable[[int, int], tuple[int, int]]


@dataclass(slots=True)
class _StreamState:
    name: str
    pipe: Any
    fd: int
    limit_bytes: int
    retained: bytearray
    eof_observed: bool = False
    retention_exceeded: bool = False
    forcibly_closed: bool = False

    @property
    def complete(self) -> bool:
        return self.eof_observed and not self.retention_exceeded

    def response_payload(self) -> dict[str, object]:
        retained = bytes(self.retained)
        return {
            "data_base64": base64.b64encode(retained).decode("ascii"),
            "byte_count": len(retained),
            "complete": self.complete,
        }


def _sample_cancellation(cancellation_requested: Callable[[], bool]) -> bool:
    try:
        value = cancellation_requested()
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("cancellation_probe_failed") from None
    if type(value) is not bool:
        raise LocalLinuxExecutionOutcomeUnknownError("cancellation_probe_invalid")
    return value


def _monotonic_ns(operations: _ProcessOperations) -> int:
    try:
        value = operations.monotonic_ns()
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("monotonic_clock_failed") from None
    if type(value) is not int or value < 0:
        raise LocalLinuxExecutionOutcomeUnknownError("monotonic_clock_invalid")
    return value
