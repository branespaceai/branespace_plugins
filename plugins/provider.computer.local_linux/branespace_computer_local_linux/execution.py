from __future__ import annotations

import os
import pwd
import selectors
import signal
import subprocess
import threading
import time
from collections.abc import Callable

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_RESPONSE_SCHEMA_VERSION,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
    ComputerExecutionRequest,
    ComputerExecutionResponse,
)
from branespace.plugin_api.runtime.computer.execution_v1 import (
    ComputerExecutionProviderContext,
)

from .custody import (
    _attempt_supervised_group_signal,
    _emergency_cleanup,
    _observe_direct_termination,
    _ProcessCustody,
    _reap_direct_process,
)
from .errors import (
    LocalLinuxExecutionBusyError,
    LocalLinuxExecutionOutcomeUnknownError,
    _CustodyAdoptionFailure,
    _DefinitiveLaunchFailure,
    _UncertainLaunchFailure,
)
from .launch import _qualified_popen_launch_implementation, _spawn_process
from .runtime import _require_supported_host
from .streams import _close_stream, _open_streams, _read_ready_streams, _select_ready
from .types import (
    _LaunchSpec,
    _LinuxExecutionPolicy,
    _monotonic_ns,
    _ProcessOperations,
    _sample_cancellation,
    _StreamState,
)

_FIXED_PATH = b"/usr/bin:/bin:/usr/sbin:/sbin"


_FIXED_LOCALE = b"C"


_FIXED_TMPDIR = b"/tmp"


_CONCURRENCY_SLOT = threading.BoundedSemaphore(value=1)


def handle(
    request: ComputerExecutionRequest,
    context: ComputerExecutionProviderContext,
) -> ComputerExecutionResponse:
    """Adapt one host-sealed callback context to provider-private mechanics."""

    if type(request) is not ComputerExecutionRequest:
        raise TypeError("local Linux execution requires a computer execution request")
    if type(context) is not ComputerExecutionProviderContext:
        raise TypeError("local Linux execution requires a provider context")
    limits = context.limits
    policy = _LinuxExecutionPolicy(
        deadline_monotonic_ns=context.deadline_monotonic_ns,
        stdout_limit_bytes=limits.stdout_bytes,
        stderr_limit_bytes=limits.stderr_bytes,
    )
    return execute(
        request,
        policy=policy,
        cancellation_requested=context.cancellation_requested,
    )


_REAL_OPERATIONS = _ProcessOperations(
    spawn=_spawn_process,
    monotonic_ns=time.monotonic_ns,
    selector_factory=selectors.DefaultSelector,
    waitid=os.waitid,
    waitpid=os.waitpid,
    waitstatus_to_exitcode=os.waitstatus_to_exitcode,
    read=os.read,
    set_blocking=os.set_blocking,
    kill=os.kill,
    killpg=os.killpg,
)


def execute(
    request: ComputerExecutionRequest,
    *,
    policy: _LinuxExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    _operations: _ProcessOperations | None = None,
) -> ComputerExecutionResponse:
    """Execute the provider-private Linux mechanics behind the public adapter.

    The registered two-argument ``handle`` callback snapshots Core's sealed
    context and delegates here. This private function receives no authority,
    resource-binding service, persistence port, or generic capability invoker.
    """

    if type(request) is not ComputerExecutionRequest:
        raise TypeError("local Linux execution requires a computer execution request")
    if request.contract_id != COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID:
        raise ValueError("local Linux execution requires the POSIX argv contract")
    if type(policy) is not _LinuxExecutionPolicy:
        raise TypeError("local Linux execution requires sealed private policy")
    if not callable(cancellation_requested):
        raise TypeError("local Linux execution requires a cancellation probe")

    operations = _REAL_OPERATIONS if _operations is None else _operations
    if type(operations) is not _ProcessOperations:
        raise TypeError("local Linux execution operations are invalid")
    try:
        return _execute_guarded(
            request,
            policy=policy,
            cancellation_requested=cancellation_requested,
            operations=operations,
        )
    except LocalLinuxExecutionOutcomeUnknownError as exc:
        unknown_code = exc.code

    # Raising after the except scope discards the caught exception and its raw
    # context. ``from None`` alone would suppress display but retain the object.
    raise LocalLinuxExecutionOutcomeUnknownError(unknown_code) from None


def _execute_guarded(
    request: ComputerExecutionRequest,
    *,
    policy: _LinuxExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    operations: _ProcessOperations,
) -> ComputerExecutionResponse:
    _require_execution_host()

    if not _CONCURRENCY_SLOT.acquire(blocking=False):
        raise LocalLinuxExecutionBusyError("local Linux execution provider is busy")
    try:
        return _execute_with_slot(
            request,
            policy=policy,
            cancellation_requested=cancellation_requested,
            operations=operations,
        )
    finally:
        _CONCURRENCY_SLOT.release()


def _execute_with_slot(
    request: ComputerExecutionRequest,
    *,
    policy: _LinuxExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    operations: _ProcessOperations,
) -> ComputerExecutionResponse:
    if _sample_cancellation(cancellation_requested):
        return _prelaunch_response("cancelled")
    if _monotonic_ns(operations) >= policy.deadline_monotonic_ns:
        return _prelaunch_response("deadline_exceeded")

    launch_spec = _launch_spec(request)

    # This is the final control sample before the one and only spawn attempt.
    if _sample_cancellation(cancellation_requested):
        return _prelaunch_response("cancelled")
    if _monotonic_ns(operations) >= policy.deadline_monotonic_ns:
        return _prelaunch_response("deadline_exceeded")

    process: subprocess.Popen[bytes] | None = None
    uncertain_custody: _ProcessCustody | None = None
    try:
        process = operations.spawn(
            launch_spec,
            policy,
            cancellation_requested,
        )
    except _DefinitiveLaunchFailure:
        return _prelaunch_response("launch_failed")
    except _UncertainLaunchFailure as exc:
        uncertain_custody = exc.custody
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("spawn_boundary_failed") from None

    if process is None:
        if uncertain_custody is not None:
            _emergency_cleanup(
                uncertain_custody,
                selector=None,
                streams=None,
                policy=policy,
                operations=operations,
            )
        raise LocalLinuxExecutionOutcomeUnknownError("spawn_uncertain")

    try:
        custody = _ProcessCustody(process=process)
    except _CustodyAdoptionFailure as exc:
        _emergency_cleanup(
            exc.custody,
            selector=None,
            streams=None,
            policy=policy,
            operations=operations,
        )
        raise LocalLinuxExecutionOutcomeUnknownError("popen_custody_detach_failed") from None
    streams: tuple[_StreamState, _StreamState] | None = None
    selector: selectors.BaseSelector | None = None
    try:
        selector, streams = _open_streams(
            process,
            stdout_limit_bytes=policy.stdout_limit_bytes,
            stderr_limit_bytes=policy.stderr_limit_bytes,
            operations=operations,
        )
        return _supervise(
            custody,
            selector=selector,
            streams=streams,
            policy=policy,
            cancellation_requested=cancellation_requested,
            operations=operations,
        )
    except LocalLinuxExecutionOutcomeUnknownError as exc:
        _emergency_cleanup(
            custody,
            selector=selector,
            streams=streams,
            policy=policy,
            operations=operations,
        )
        raise exc from None
    except BaseException:
        _emergency_cleanup(
            custody,
            selector=selector,
            streams=streams,
            policy=policy,
            operations=operations,
        )
        raise LocalLinuxExecutionOutcomeUnknownError("supervision_failed") from None


def _require_execution_host() -> None:
    _require_supported_host()
    if not _qualified_popen_launch_implementation():
        raise LocalLinuxExecutionOutcomeUnknownError("launch_implementation_unqualified")
    required_os_members = (
        "waitid",
        "waitpid",
        "waitstatus_to_exitcode",
        "killpg",
        "set_blocking",
        "P_PID",
        "WEXITED",
        "WNOHANG",
        "WNOWAIT",
        "CLD_EXITED",
        "CLD_KILLED",
        "CLD_DUMPED",
    )
    if any(not hasattr(os, name) for name in required_os_members):
        raise LocalLinuxExecutionOutcomeUnknownError("host_primitives_unavailable")
    try:
        disposition = signal.getsignal(signal.SIGCHLD)
    except OSError, ValueError:
        raise LocalLinuxExecutionOutcomeUnknownError("signal_disposition_unavailable") from None
    if disposition is not signal.SIG_DFL:
        raise LocalLinuxExecutionOutcomeUnknownError("signal_disposition_unsupported")


def _launch_spec(request: ComputerExecutionRequest) -> _LaunchSpec:
    executable = request.executable.encode("utf-8")
    cwd = request.cwd.encode("utf-8")
    arguments = tuple(argument.encode("utf-8") for argument in request.arguments)
    try:
        account = pwd.getpwuid(os.getuid())
        username = account.pw_name.encode("utf-8")
        home = account.pw_dir.encode("utf-8")
    except KeyError, OSError, UnicodeError, AttributeError:
        raise LocalLinuxExecutionOutcomeUnknownError("principal_context_unavailable") from None
    environment = {
        b"HOME": home,
        b"LANG": _FIXED_LOCALE,
        b"LC_ALL": _FIXED_LOCALE,
        b"LOGNAME": username,
        b"PATH": _FIXED_PATH,
        b"PWD": cwd,
        b"TMPDIR": _FIXED_TMPDIR,
        b"USER": username,
    }
    if any(b"\0" in key or b"\0" in value for key, value in environment.items()):
        raise LocalLinuxExecutionOutcomeUnknownError("principal_context_invalid")
    return _LaunchSpec(
        argv=(executable, *arguments),
        executable=executable,
        cwd=cwd,
        environment=environment,
    )


def _supervise(
    custody: _ProcessCustody,
    *,
    selector: selectors.BaseSelector,
    streams: tuple[_StreamState, _StreamState],
    policy: _LinuxExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    operations: _ProcessOperations,
) -> ComputerExecutionResponse:
    stop_cause: str | None = None
    stop_started_ns: int | None = None
    cleanup_deadline_ns: int | None = None
    term_sent = False
    kill_sent = False
    reverse_read_order = False
    ready_events: list[tuple[selectors.SelectorKey, int]] = []

    while True:
        if ready_events:
            _read_ready_streams(
                selector,
                ready_events,
                reverse_order=reverse_read_order,
                operations=operations,
                read_chunk_bytes=policy.read_chunk_bytes,
            )
            reverse_read_order = not reverse_read_order
        _observe_direct_termination(custody, operations=operations)

        overflow_observed = any(stream.retention_exceeded for stream in streams)
        streams_complete = all(stream.complete for stream in streams)
        now_ns = _monotonic_ns(operations)
        deadline_reached = now_ns >= policy.deadline_monotonic_ns
        if (
            stop_cause is None
            and not deadline_reached
            and custody.termination is not None
            and streams_complete
        ):
            outcome = "completed"
            break

        if stop_cause is None:
            if _sample_cancellation(cancellation_requested):
                stop_cause = "cancelled"
            elif deadline_reached:
                stop_cause = "deadline_exceeded"
            elif overflow_observed:
                stop_cause = "output_limit_exceeded"
            if stop_cause is not None:
                stop_started_ns = now_ns
                cleanup_deadline_ns = now_ns + policy.cleanup_grace_ns

        if stop_cause is not None:
            if stop_started_ns is None or cleanup_deadline_ns is None:
                raise LocalLinuxExecutionOutcomeUnknownError("stop_state_invalid")
            if not term_sent:
                _attempt_supervised_group_signal(
                    custody,
                    signal.SIGTERM,
                    operations=operations,
                )
                term_sent = True
            now_ns = _monotonic_ns(operations)
            if (
                not kill_sent
                and not custody.group_signalling_closed
                and now_ns >= stop_started_ns + policy.termination_grace_ns
            ):
                _attempt_supervised_group_signal(
                    custody,
                    signal.SIGKILL,
                    operations=operations,
                )
                kill_sent = True
            _observe_direct_termination(custody, operations=operations)

            if (kill_sent or custody.group_signalling_closed) and custody.termination is not None:
                if all(stream.eof_observed for stream in streams):
                    outcome = stop_cause
                    break
                if now_ns >= cleanup_deadline_ns:
                    for stream in streams:
                        if not stream.eof_observed:
                            _close_stream(selector, stream, forced=True)
                    outcome = stop_cause
                    break
            if now_ns >= cleanup_deadline_ns:
                raise LocalLinuxExecutionOutcomeUnknownError("termination_unobserved")

        timeout_ns = policy.selector_quantum_ns
        now_ns = _monotonic_ns(operations)
        if stop_cause is None:
            timeout_ns = min(
                timeout_ns,
                max(0, policy.deadline_monotonic_ns - now_ns),
            )
        else:
            if stop_started_ns is None or cleanup_deadline_ns is None:
                raise LocalLinuxExecutionOutcomeUnknownError("stop_state_invalid")
            if not kill_sent and not custody.group_signalling_closed:
                timeout_ns = min(
                    timeout_ns,
                    max(0, stop_started_ns + policy.termination_grace_ns - now_ns),
                )
            timeout_ns = min(timeout_ns, max(0, cleanup_deadline_ns - now_ns))
        ready_events = _select_ready(selector, timeout_ns=timeout_ns)

    # Once this bit flips, the strict executor path cannot signal this PGID again.
    custody.group_signalling_closed = True
    for stream in streams:
        if not stream.eof_observed and not stream.forcibly_closed:
            _close_stream(selector, stream, forced=True)
    try:
        selector.close()
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("selector_close_failed") from None
    _reap_direct_process(custody, operations=operations)

    if custody.termination is None:
        raise LocalLinuxExecutionOutcomeUnknownError("termination_missing")
    payload: dict[str, object] = {
        "schema_version": COMPUTER_EXECUTE_RESPONSE_SCHEMA_VERSION,
        "outcome": outcome,
        "termination": custody.termination,
        "stdout": streams[0].response_payload(),
        "stderr": streams[1].response_payload(),
    }
    try:
        return ComputerExecutionResponse.from_payload(
            payload,
            contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("response_validation_failed") from None


def _prelaunch_response(outcome: str) -> ComputerExecutionResponse:
    try:
        return ComputerExecutionResponse.from_payload(
            {
                "schema_version": COMPUTER_EXECUTE_RESPONSE_SCHEMA_VERSION,
                "outcome": outcome,
            },
            contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("response_validation_failed") from None
