"""Bounded native mechanics behind the strict two-argument computer callback."""

from __future__ import annotations

import base64
import threading
import time
from dataclasses import dataclass, field

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_MAX_STREAM_BYTES,
    ComputerExecutionRequest,
    ComputerExecutionResponse,
    render_windows_msvcrt_command_line,
)
from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID as CONTRACT,
)
from branespace.plugin_api.runtime.computer.execution_v1 import ComputerExecutionProviderContext

from .errors import WindowsExecutionOutcomeUnknown, WindowsLaunchFailed, WindowsLaunchStopped
from .native import NativeApi, NativeAttempt

_SLOT = threading.BoundedSemaphore(1)
_QUANTUM = 0.01
_DRAIN_NS = 2_000_000_000


@dataclass(frozen=True, slots=True)
class ExecutionPolicy:
    deadline_monotonic_ns: int
    stdout_bytes: int = COMPUTER_EXECUTE_MAX_STREAM_BYTES
    stderr_bytes: int = COMPUTER_EXECUTE_MAX_STREAM_BYTES
    command_line_limit: int = 32767

    def __post_init__(self):
        if (
            type(self.deadline_monotonic_ns) is not int
            or not 0 < self.deadline_monotonic_ns < 2**63
        ):
            raise ValueError("invalid Windows execution deadline")
        for limit in (self.stdout_bytes, self.stderr_bytes):
            if type(limit) is not int or not 0 < limit <= COMPUTER_EXECUTE_MAX_STREAM_BYTES:
                raise ValueError("invalid Windows execution output limit")
        if type(self.command_line_limit) is not int or self.command_line_limit != 32767:
            raise ValueError("invalid Windows command-line limit")


@dataclass
class Stream:
    handle: int
    limit: int
    retained: bytearray = field(default_factory=bytearray)
    eof: bool = False
    exceeded: bool = False

    def sample(self, api):
        if self.eof:
            return
        data, self.eof = api.read_available(self.handle, 65536)
        remaining = self.limit - len(self.retained)
        self.retained.extend(data[:remaining])
        self.exceeded |= len(data) > remaining

    def payload(self):
        return {
            "data_base64": base64.b64encode(self.retained).decode("ascii"),
            "byte_count": len(self.retained),
            "complete": self.eof and not self.exceeded,
        }


def handle(request: ComputerExecutionRequest, context: ComputerExecutionProviderContext):
    if type(context) is not ComputerExecutionProviderContext:
        raise TypeError("Windows execution requires the host-sealed callback context")
    limits = context.limits
    return execute(
        request,
        policy=ExecutionPolicy(
            context.deadline_monotonic_ns,
            limits.stdout_bytes,
            limits.stderr_bytes,
            limits.command_line_limit,
        ),
        cancellation_requested=context.cancellation_requested,
    )


def _control(policy, cancellation_requested):
    cancelled = cancellation_requested()
    if type(cancelled) is not bool:
        raise WindowsExecutionOutcomeUnknown()
    if cancelled:
        return "cancelled"
    if time.monotonic_ns() >= policy.deadline_monotonic_ns:
        return "deadline_exceeded"
    return None


def _response(outcome, code=None, streams=None):
    value = {"schema_version": 1, "outcome": outcome}
    if streams is not None:
        value.update(
            termination={"kind": "exit_code", "code": code},
            stdout=streams[0].payload(),
            stderr=streams[1].payload(),
        )
    return ComputerExecutionResponse.from_payload(value, contract_id=CONTRACT)


def execute(request, *, policy, cancellation_requested):
    """Private R&D entry point; this function grants no Core effect authority."""
    if type(request) is not ComputerExecutionRequest or request.contract_id != CONTRACT:
        raise TypeError("Windows execution requires the Windows request contract")
    if type(policy) is not ExecutionPolicy or not callable(cancellation_requested):
        raise TypeError("Windows execution requires bounded private policy and cancellation")
    command_line = render_windows_msvcrt_command_line(
        request, maximum_utf16_code_units=policy.command_line_limit
    )
    if not _SLOT.acquire(blocking=False):
        raise RuntimeError("local Windows execution provider is busy")
    try:
        result = _execute(request, command_line, policy, cancellation_requested)
        return result
    except BaseException:
        pass
    finally:
        _SLOT.release()
    # Discard native errors, request text and paths from exception context.
    raise WindowsExecutionOutcomeUnknown() from None


def _execute(request, command_line, policy, cancellation_requested):
    outcome = _control(policy, cancellation_requested)
    if outcome is not None:
        return _response(outcome)
    api = NativeApi()
    attempt = NativeAttempt(api)

    def before_create():
        stopped = _control(policy, cancellation_requested)
        if stopped is not None:
            raise WindowsLaunchStopped(stopped)

    try:
        outcome = _control(policy, cancellation_requested)
        if outcome is not None:
            return _response(outcome)
        try:
            attempt.launch(
                executable=request.executable,
                command_line=command_line,
                cwd=request.cwd,
                before_create=before_create,
            )
        except WindowsLaunchFailed:
            return _response("launch_failed")
        except WindowsLaunchStopped as stopped:
            return _response(stopped.outcome)
        return _supervise(attempt, policy, cancellation_requested)
    finally:
        attempt.close()


def _supervise(attempt, policy, cancellation_requested):
    streams = (
        Stream(attempt.stdout, policy.stdout_bytes),
        Stream(attempt.stderr, policy.stderr_bytes),
    )
    outcome = None
    drain_deadline = None
    code = None
    while True:
        for stream in streams:
            stream.sample(attempt.api)
        if outcome is None:
            outcome = _control(policy, cancellation_requested)
            if outcome is None and any(stream.exceeded for stream in streams):
                outcome = "output_limit_exceeded"
            if outcome is not None:
                attempt.terminate()
                drain_deadline = time.monotonic_ns() + _DRAIN_NS
        if code is None:
            code = attempt.api.poll(attempt.process)
            if code is not None and drain_deadline is None:
                drain_deadline = time.monotonic_ns() + _DRAIN_NS
        if code is not None and all(stream.eof for stream in streams):
            return _response(outcome or "completed", code, streams)
        if drain_deadline is not None and time.monotonic_ns() >= drain_deadline:
            if outcome is not None and code is not None:
                return _response(outcome, code, streams)
            raise WindowsExecutionOutcomeUnknown()
        time.sleep(_QUANTUM)
