from __future__ import annotations

import base64
import errno
import os
import pwd
import selectors
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from branespace.kernel.domain.computer_resources import (
    COMPUTER_EXECUTE_MAX_STREAM_BYTES,
    COMPUTER_EXECUTE_RESPONSE_SCHEMA_VERSION,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
    ComputerExecutionRequest,
    ComputerExecutionResponse,
)

from .runtime import _require_supported_host

_READ_CHUNK_BYTES = 65_536
_SELECTOR_QUANTUM_NS = 20_000_000
_EXECUTION_UMASK = 0o077
_FIXED_PATH = b"/usr/bin:/bin:/usr/sbin:/sbin"
_FIXED_LOCALE = b"C"
_FIXED_TMPDIR = b"/tmp"
_MAX_TERMINATION_GRACE_NS = 5_000_000_000
_MAX_CLEANUP_GRACE_NS = 30_000_000_000
_MAX_SELECTOR_QUANTUM_NS = 100_000_000
_MAX_WAITPID_INTERRUPTS = 128
_CONCURRENCY_SLOT = threading.BoundedSemaphore(value=1)


class LocalMacOSExecutionBusyError(RuntimeError):
    """Raised when the provider-private single execution slot is occupied."""


class LocalMacOSExecutionOutcomeUnknownError(RuntimeError):
    """A sanitized host result for post-dispatch or custody uncertainty."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__("local macOS execution outcome is unknown")


class _DefinitiveLaunchFailure(Exception):
    pass


class _UncertainLaunchFailure(Exception):
    def __init__(self, process: subprocess.Popen[bytes] | None) -> None:
        self.process = process
        super().__init__()


@dataclass(frozen=True, slots=True)
class _MacOSExecutionPolicy:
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
                raise ValueError(f"local macOS execution {field_name} must be positive")
            if maximum is not None and value > maximum:
                raise ValueError(
                    f"local macOS execution {field_name} exceeds its private bound"
                )
        if self.cleanup_grace_ns <= self.termination_grace_ns:
            raise ValueError(
                "local macOS execution cleanup grace must exceed termination grace"
            )


@dataclass(frozen=True, slots=True)
class _LaunchSpec:
    argv: tuple[bytes, ...]
    executable: bytes
    cwd: bytes
    environment: dict[bytes, bytes]


@dataclass(frozen=True, slots=True)
class _ProcessOperations:
    spawn: Callable[[_LaunchSpec], subprocess.Popen[bytes]]
    monotonic_ns: Callable[[], int]
    selector_factory: Callable[[], selectors.BaseSelector]
    waitid: Callable[[int, int, int], Any]
    waitpid: Callable[[int, int], tuple[int, int]]
    waitstatus_to_exitcode: Callable[[int], int]
    read: Callable[[int, int], bytes]
    set_blocking: Callable[[int, bool], None]
    kill: Callable[[int, int], None]
    killpg: Callable[[int, int], None]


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


@dataclass(slots=True)
class _ProcessCustody:
    process: subprocess.Popen[bytes]
    session_established: bool = True
    termination: dict[str, object] | None = None
    custody_lost: bool = False
    signalling_closed: bool = False
    reaped: bool = False

    @property
    def pid(self) -> int:
        return self.process.pid


def _spawn_process(spec: _LaunchSpec) -> subprocess.Popen[bytes]:
    # CPython 3.14 sets ``_child_created`` immediately after ``_fork_exec``.
    # On an OSError caused by child-reported pre-exec failure, it also performs
    # the exact wait and sets ``returncode`` before raising. A parent-side
    # failure after fork instead leaves a created child with no return code.
    # The current local native test observation exercises this private
    # stdlib-state invariant; registration and later Python releases require a
    # fresh source-bound qualification gate.
    process: subprocess.Popen[bytes] | None = None
    try:
        process = subprocess.Popen.__new__(subprocess.Popen)
        subprocess.Popen.__init__(
            process,
            spec.argv,
            executable=spec.executable,
            cwd=spec.cwd,
            env=spec.environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            close_fds=True,
            pass_fds=(),
            start_new_session=True,
            restore_signals=True,
            text=False,
            bufsize=0,
            umask=_EXECUTION_UMASK,
        )
    except OSError as exc:
        child_created = bool(
            process is not None and getattr(process, "_child_created", False)
        )
        if not child_created or getattr(process, "returncode", None) is not None:
            raise _DefinitiveLaunchFailure from exc
        raise _UncertainLaunchFailure(process) from exc
    except BaseException as exc:
        child_created = bool(
            process is not None and getattr(process, "_child_created", False)
        )
        raise _UncertainLaunchFailure(process if child_created else None) from exc
    return process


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
    policy: _MacOSExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    _operations: _ProcessOperations | None = None,
) -> ComputerExecutionResponse:
    """Exercise the provider-private Darwin mechanics without Core registration.

    This function is intentionally absent from ``runtime.register``. It does not
    receive authority, bind a resource, persist intent, or constitute a public
    provider handler.
    """

    if type(request) is not ComputerExecutionRequest:
        raise TypeError("local macOS execution requires a computer execution request")
    if request.contract_id != COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID:
        raise ValueError("local macOS execution requires the POSIX argv contract")
    if type(policy) is not _MacOSExecutionPolicy:
        raise TypeError("local macOS execution requires sealed private policy")
    if not callable(cancellation_requested):
        raise TypeError("local macOS execution requires a cancellation probe")

    operations = _REAL_OPERATIONS if _operations is None else _operations
    if type(operations) is not _ProcessOperations:
        raise TypeError("local macOS execution operations are invalid")
    try:
        return _execute_guarded(
            request,
            policy=policy,
            cancellation_requested=cancellation_requested,
            operations=operations,
        )
    except LocalMacOSExecutionOutcomeUnknownError as exc:
        unknown_code = exc.code

    # Raising after the except scope discards the caught exception and its raw
    # context. ``from None`` alone would suppress display but retain the object.
    raise LocalMacOSExecutionOutcomeUnknownError(unknown_code) from None


def _execute_guarded(
    request: ComputerExecutionRequest,
    *,
    policy: _MacOSExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    operations: _ProcessOperations,
) -> ComputerExecutionResponse:
    _require_execution_host()

    if not _CONCURRENCY_SLOT.acquire(blocking=False):
        raise LocalMacOSExecutionBusyError("local macOS execution provider is busy")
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
    policy: _MacOSExecutionPolicy,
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
    uncertain_process: subprocess.Popen[bytes] | None = None
    try:
        process = operations.spawn(launch_spec)
    except _DefinitiveLaunchFailure:
        return _prelaunch_response("launch_failed")
    except _UncertainLaunchFailure as exc:
        uncertain_process = exc.process
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("spawn_boundary_failed") from None

    if process is None:
        if uncertain_process is not None:
            _emergency_cleanup(
                _ProcessCustody(
                    process=uncertain_process,
                    session_established=False,
                ),
                selector=None,
                streams=None,
                policy=policy,
                operations=operations,
            )
        raise LocalMacOSExecutionOutcomeUnknownError("spawn_uncertain")

    custody = _ProcessCustody(process=process)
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
    except LocalMacOSExecutionOutcomeUnknownError as exc:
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
        raise LocalMacOSExecutionOutcomeUnknownError("supervision_failed") from None


def _require_execution_host() -> None:
    _require_supported_host()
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
        raise LocalMacOSExecutionOutcomeUnknownError("host_primitives_unavailable")
    try:
        disposition = signal.getsignal(signal.SIGCHLD)
    except (OSError, ValueError):
        raise LocalMacOSExecutionOutcomeUnknownError(
            "signal_disposition_unavailable"
        ) from None
    if disposition is not signal.SIG_DFL:
        raise LocalMacOSExecutionOutcomeUnknownError("signal_disposition_unsupported")


def _launch_spec(request: ComputerExecutionRequest) -> _LaunchSpec:
    executable = request.executable.encode("utf-8")
    cwd = request.cwd.encode("utf-8")
    arguments = tuple(argument.encode("utf-8") for argument in request.arguments)
    try:
        account = pwd.getpwuid(os.getuid())
        username = account.pw_name.encode("utf-8")
        home = account.pw_dir.encode("utf-8")
    except (KeyError, OSError, UnicodeError, AttributeError):
        raise LocalMacOSExecutionOutcomeUnknownError(
            "principal_context_unavailable"
        ) from None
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
        raise LocalMacOSExecutionOutcomeUnknownError("principal_context_invalid")
    return _LaunchSpec(
        argv=(executable, *arguments),
        executable=executable,
        cwd=cwd,
        environment=environment,
    )


def _open_streams(
    process: subprocess.Popen[bytes],
    *,
    stdout_limit_bytes: int,
    stderr_limit_bytes: int,
    operations: _ProcessOperations,
) -> tuple[selectors.BaseSelector, tuple[_StreamState, _StreamState]]:
    if process.stdout is None or process.stderr is None:
        raise LocalMacOSExecutionOutcomeUnknownError("pipe_setup_failed")
    selector = operations.selector_factory()
    stdout = _StreamState(
        name="stdout",
        pipe=process.stdout,
        fd=process.stdout.fileno(),
        limit_bytes=stdout_limit_bytes,
        retained=bytearray(),
    )
    stderr = _StreamState(
        name="stderr",
        pipe=process.stderr,
        fd=process.stderr.fileno(),
        limit_bytes=stderr_limit_bytes,
        retained=bytearray(),
    )
    try:
        for stream in (stdout, stderr):
            operations.set_blocking(stream.fd, False)
            selector.register(stream.fd, selectors.EVENT_READ, stream)
    except BaseException:
        with suppress(BaseException):
            selector.close()
        with suppress(BaseException):
            process.stdout.close()
        with suppress(BaseException):
            process.stderr.close()
        raise LocalMacOSExecutionOutcomeUnknownError("pipe_setup_failed") from None
    return selector, (stdout, stderr)


def _supervise(
    custody: _ProcessCustody,
    *,
    selector: selectors.BaseSelector,
    streams: tuple[_StreamState, _StreamState],
    policy: _MacOSExecutionPolicy,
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
                raise LocalMacOSExecutionOutcomeUnknownError("stop_state_invalid")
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
                and not custody.signalling_closed
                and now_ns >= stop_started_ns + policy.termination_grace_ns
            ):
                _attempt_supervised_group_signal(
                    custody,
                    signal.SIGKILL,
                    operations=operations,
                )
                kill_sent = True
            _observe_direct_termination(custody, operations=operations)

            if (
                kill_sent or custody.signalling_closed
            ) and custody.termination is not None:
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
                raise LocalMacOSExecutionOutcomeUnknownError("termination_unobserved")

        timeout_ns = policy.selector_quantum_ns
        now_ns = _monotonic_ns(operations)
        if stop_cause is None:
            timeout_ns = min(
                timeout_ns,
                max(0, policy.deadline_monotonic_ns - now_ns),
            )
        else:
            if stop_started_ns is None or cleanup_deadline_ns is None:
                raise LocalMacOSExecutionOutcomeUnknownError("stop_state_invalid")
            if not kill_sent and not custody.signalling_closed:
                timeout_ns = min(
                    timeout_ns,
                    max(0, stop_started_ns + policy.termination_grace_ns - now_ns),
                )
            timeout_ns = min(timeout_ns, max(0, cleanup_deadline_ns - now_ns))
        ready_events = _select_ready(selector, timeout_ns=timeout_ns)

    # Once this bit flips, the strict executor path cannot signal this PGID again.
    custody.signalling_closed = True
    for stream in streams:
        if not stream.eof_observed and not stream.forcibly_closed:
            _close_stream(selector, stream, forced=True)
    try:
        selector.close()
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("selector_close_failed") from None
    _reap_direct_process(custody, operations=operations)

    if custody.termination is None:
        raise LocalMacOSExecutionOutcomeUnknownError("termination_missing")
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
        raise LocalMacOSExecutionOutcomeUnknownError(
            "response_validation_failed"
        ) from None


def _select_ready(
    selector: selectors.BaseSelector,
    *,
    timeout_ns: int,
) -> list[tuple[selectors.SelectorKey, int]]:
    timeout_seconds = timeout_ns / 1_000_000_000
    while True:
        try:
            return list(selector.select(timeout_seconds))
        except InterruptedError:
            return []
        except BaseException:
            raise LocalMacOSExecutionOutcomeUnknownError("selector_failed") from None


def _read_ready_streams(
    selector: selectors.BaseSelector,
    events: list[tuple[selectors.SelectorKey, int]],
    *,
    reverse_order: bool,
    operations: _ProcessOperations,
    read_chunk_bytes: int,
) -> None:
    ordered = sorted(
        events,
        key=lambda event: event[0].data.name,
        reverse=reverse_order,
    )
    for key, _mask in ordered:
        stream = key.data
        if not isinstance(stream, _StreamState) or stream.eof_observed:
            continue
        while True:
            try:
                chunk = operations.read(stream.fd, read_chunk_bytes)
                break
            except InterruptedError:
                chunk = None
                break
            except BlockingIOError:
                chunk = None
                break
            except OSError as exc:
                if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    chunk = None
                    break
                raise LocalMacOSExecutionOutcomeUnknownError(
                    "stream_read_failed"
                ) from None
            except BaseException:
                raise LocalMacOSExecutionOutcomeUnknownError(
                    "stream_read_failed"
                ) from None
        if chunk is None:
            continue
        if chunk == b"":
            stream.eof_observed = True
            _close_stream(selector, stream, forced=False)
            continue
        remaining = max(0, stream.limit_bytes - len(stream.retained))
        if remaining:
            stream.retained.extend(chunk[:remaining])
        if len(chunk) > remaining:
            stream.retention_exceeded = True


def _close_stream(
    selector: selectors.BaseSelector,
    stream: _StreamState,
    *,
    forced: bool,
) -> None:
    if stream.forcibly_closed or (stream.eof_observed and stream.pipe.closed):
        return
    try:
        selector.unregister(stream.fd)
    except KeyError:
        pass
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError(
            "stream_unregister_failed"
        ) from None
    try:
        stream.pipe.close()
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("stream_close_failed") from None
    if forced:
        stream.forcibly_closed = True


def _observe_direct_termination(
    custody: _ProcessCustody,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.termination is not None:
        return
    flags = os.WEXITED | os.WNOHANG | os.WNOWAIT
    while True:
        try:
            result = operations.waitid(os.P_PID, custody.pid, flags)
            break
        except InterruptedError:
            return
        except ChildProcessError:
            custody.custody_lost = True
            custody.signalling_closed = True
            raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost") from None
        except BaseException:
            raise LocalMacOSExecutionOutcomeUnknownError(
                "child_status_failed"
            ) from None
    if result is None or getattr(result, "si_pid", 0) == 0:
        return
    if result.si_pid != custody.pid:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_mismatch")
    if result.si_code == os.CLD_EXITED:
        termination = {"kind": "exit_code", "code": result.si_status}
    elif result.si_code in (os.CLD_KILLED, os.CLD_DUMPED):
        termination = {"kind": "signal", "code": result.si_status}
    else:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_unsupported")
    code = termination["code"]
    if type(code) is not int or code < 0:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_invalid")
    custody.termination = termination


def _signal_group(
    custody: _ProcessCustody,
    signal_number: int,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.signalling_closed or custody.custody_lost:
        raise LocalMacOSExecutionOutcomeUnknownError("signal_custody_invalid")
    try:
        operations.killpg(custody.pid, signal_number)
    except (ProcessLookupError, PermissionError):
        _observe_direct_termination(custody, operations=operations)
        if custody.termination is None:
            raise LocalMacOSExecutionOutcomeUnknownError("group_signal_uncertain")
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("group_signal_failed") from None


def _attempt_supervised_group_signal(
    custody: _ProcessCustody,
    signal_number: int,
    *,
    operations: _ProcessOperations,
) -> None:
    try:
        _signal_group(custody, signal_number, operations=operations)
    except LocalMacOSExecutionOutcomeUnknownError as exc:
        if exc.code != "group_signal_uncertain":
            raise
        # A missing or inaccessible group is not treated as a successful
        # signal. Close all future PGID signalling and require the exact direct
        # child to become observable before any provider response is possible.
        custody.signalling_closed = True


def _reap_direct_process(
    custody: _ProcessCustody,
    *,
    operations: _ProcessOperations,
) -> None:
    if not custody.signalling_closed or custody.reaped or custody.custody_lost:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_custody_invalid")
    if custody.termination is None:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_before_termination")
    interrupted = 0
    while True:
        try:
            waited_pid, raw_status = operations.waitpid(custody.pid, 0)
            break
        except InterruptedError:
            interrupted += 1
            if interrupted >= _MAX_WAITPID_INTERRUPTS:
                raise LocalMacOSExecutionOutcomeUnknownError(
                    "reap_interrupted"
                ) from None
        except BaseException:
            raise LocalMacOSExecutionOutcomeUnknownError("reap_failed") from None
    if waited_pid != custody.pid:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_pid_mismatch")
    try:
        normalized = operations.waitstatus_to_exitcode(raw_status)
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid") from None
    observed = (
        {"kind": "exit_code", "code": normalized}
        if normalized >= 0
        else {"kind": "signal", "code": -normalized}
    )
    if observed != custody.termination:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_mismatch")
    custody.reaped = True
    custody.process.returncode = normalized


def _emergency_cleanup(
    custody: _ProcessCustody,
    *,
    selector: selectors.BaseSelector | None,
    streams: tuple[_StreamState, _StreamState] | None,
    policy: _MacOSExecutionPolicy,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.custody_lost:
        _close_emergency_streams(selector, streams, process=custody.process)
        return
    try:
        try:
            _observe_direct_termination(custody, operations=operations)
        except BaseException:
            _close_emergency_streams(selector, streams, process=custody.process)
            return
        if custody.custody_lost:
            _close_emergency_streams(selector, streams, process=custody.process)
            return
        if not custody.signalling_closed:
            if not custody.session_established:
                # A parent-side Popen failure may occur after fork but before
                # the child completed start_new_session. The exact unreaped PID
                # is still owned under the private exclusive-reaper invariant,
                # so stop it before attempting best-effort group cleanup.
                with suppress(BaseException):
                    operations.kill(custody.pid, signal.SIGKILL)
            with suppress(BaseException):
                operations.killpg(custody.pid, signal.SIGKILL)
        _close_emergency_streams(selector, streams, process=custody.process)
        cleanup_deadline = time.monotonic_ns() + policy.cleanup_grace_ns
        while custody.termination is None and time.monotonic_ns() < cleanup_deadline:
            try:
                _observe_direct_termination(custody, operations=operations)
            except BaseException:
                return
            if custody.termination is None:
                time.sleep(0.005)
        if custody.termination is None:
            return
        custody.signalling_closed = True
        try:
            _reap_direct_process(custody, operations=operations)
        except BaseException:
            return
    except BaseException:
        return


def _close_emergency_streams(
    selector: selectors.BaseSelector | None,
    streams: tuple[_StreamState, _StreamState] | None,
    *,
    process: subprocess.Popen[bytes] | None = None,
) -> None:
    if streams is not None:
        for stream in streams:
            with suppress(BaseException):
                if selector is not None:
                    selector.unregister(stream.fd)
            with suppress(BaseException):
                stream.pipe.close()
            stream.forcibly_closed = True
    elif process is not None:
        for pipe in (process.stdout, process.stderr):
            if pipe is not None:
                with suppress(BaseException):
                    pipe.close()
    if selector is not None:
        with suppress(BaseException):
            selector.close()


def _sample_cancellation(cancellation_requested: Callable[[], bool]) -> bool:
    try:
        value = cancellation_requested()
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError(
            "cancellation_probe_failed"
        ) from None
    if type(value) is not bool:
        raise LocalMacOSExecutionOutcomeUnknownError("cancellation_probe_invalid")
    return value


def _monotonic_ns(operations: _ProcessOperations) -> int:
    try:
        value = operations.monotonic_ns()
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("monotonic_clock_failed") from None
    if type(value) is not int or value < 0:
        raise LocalMacOSExecutionOutcomeUnknownError("monotonic_clock_invalid")
    return value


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
        raise LocalMacOSExecutionOutcomeUnknownError(
            "response_validation_failed"
        ) from None
