from __future__ import annotations

import base64
import errno
import hashlib
import inspect
import os
import pwd
import selectors
import signal
import subprocess
import threading
import time
import types
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_MAX_STREAM_BYTES,
    COMPUTER_EXECUTE_RESPONSE_SCHEMA_VERSION,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
    ComputerExecutionRequest,
    ComputerExecutionResponse,
)
from branespace.plugin_api.runtime.computer.execution_v1 import (
    ComputerExecutionProviderContext,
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
_REAPED_POPEN_RETURN_CODE_SENTINEL = (1 << 63) - 1
_CONCURRENCY_SLOT = threading.BoundedSemaphore(value=1)
_QUALIFIED_EXECUTE_CHILD_SOURCE_SHA256 = (
    "24f9a8b9d50920707c5443e82a29a2dc2731c2bc819bcb2eed21aaadfb4226a2"
)
_QUALIFIED_EXECUTE_CHILD_SIGNATURE = (
    "(self, args, executable, preexec_fn, close_fds, pass_fds, cwd, env, "
    "startupinfo, creationflags, shell, p2cread, p2cwrite, c2pread, c2pwrite, "
    "errread, errwrite, restore_signals, gid, gids, uid, umask, "
    "start_new_session, process_group)"
)


class LocalMacOSExecutionBusyError(RuntimeError):
    """Raised when the provider-private single execution slot is occupied."""


class LocalMacOSExecutionOutcomeUnknownError(RuntimeError):
    """A sanitized host result for post-dispatch or custody uncertainty."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__("local macOS execution outcome is unknown")


def handle(
    request: ComputerExecutionRequest,
    context: ComputerExecutionProviderContext,
) -> ComputerExecutionResponse:
    """Adapt one host-sealed callback context to provider-private mechanics."""

    if type(request) is not ComputerExecutionRequest:
        raise TypeError("local macOS execution requires a computer execution request")
    if type(context) is not ComputerExecutionProviderContext:
        raise TypeError("local macOS execution requires a provider context")
    limits = context.limits
    policy = _MacOSExecutionPolicy(
        deadline_monotonic_ns=context.deadline_monotonic_ns,
        stdout_limit_bytes=limits.stdout_bytes,
        stderr_limit_bytes=limits.stderr_bytes,
    )
    return execute(
        request,
        policy=policy,
        cancellation_requested=context.cancellation_requested,
    )


class _DefinitiveLaunchFailure(Exception):
    def __init__(self, evidence: Any | None = None) -> None:
        self.evidence = evidence
        super().__init__()


class _UncertainLaunchFailure(Exception):
    def __init__(self, custody: Any | None, evidence: Any | None = None) -> None:
        self.custody = custody
        self.evidence = evidence
        super().__init__()

    @property
    def process(self) -> subprocess.Popen[bytes] | None:
        return None if self.custody is None else self.custody.process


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
    spawn: Callable[
        [
            _LaunchSpec,
            _MacOSExecutionPolicy,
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


class _CustodyAdoptionFailure(Exception):
    def __init__(self, custody: _ProcessCustody) -> None:
        self.custody = custody
        super().__init__()


@dataclass(slots=True)
class _ProcessCustody:
    process: subprocess.Popen[bytes]
    session_established: bool = True
    termination: dict[str, object] | None = None
    raw_wait_status: int | None = None
    group_signalling_closed: bool = False
    _exact_pid: int = field(init=False, repr=False)
    _state: str = field(init=False, default="OWNED_RUNNING")

    def __post_init__(self) -> None:
        pid = getattr(self.process, "pid", None)
        if type(pid) is not int or pid <= 0:
            raise LocalMacOSExecutionOutcomeUnknownError("child_identity_invalid")
        self._exact_pid = pid
        if self.termination is not None:
            self._state = "TERMINATION_OBSERVED"
        # The qualified provider owns every exact-PID wait.  Prevent Popen's
        # destructor or subprocess._cleanup from becoming another reaper.
        try:
            self.process._child_created = False
            if self.process._child_created is not False:
                raise RuntimeError("Popen custody detachment was not retained")
        except BaseException:
            raise _CustodyAdoptionFailure(self) from None

    @property
    def pid(self) -> int:
        return self._exact_pid

    @property
    def custody_lost(self) -> bool:
        return self._state == "LOST"

    @property
    def reaped(self) -> bool:
        return self._state == "REAPED"


class _LaunchControlInterrupted(Exception):
    pass


class _LaunchCustodyLost(Exception):
    pass


@dataclass(slots=True)
class _LaunchEvidence:
    process: subprocess.Popen[bytes]
    exact_pid: int | None = None
    raw_wait_status: int | None = None
    wait_requested_pid: int | None = None
    wait_returned_pid: int | None = None
    error_pipe_read_fd: int | None = None
    error_pipe_write_fd: int | None = None
    error_pipe_eof: bool = False
    selector_closed: bool = False
    interruption: str | None = None
    state: str = "NO_CHILD"
    closed_fds: set[int] = field(default_factory=set)

    def adopt_exact_pid(self) -> int:
        if self.exact_pid is not None:
            return self.exact_pid
        pid = getattr(self.process, "pid", None)
        if type(pid) is not int or pid <= 0:
            self.state = "LOST"
            raise _LaunchCustodyLost
        self.exact_pid = pid
        self.state = "OWNED_RUNNING"
        return pid

    def taint(self, cause: str) -> None:
        if self.interruption is None:
            self.interruption = cause


class _BoundedLaunchOS:
    """Per-attempt OS facade used only by a cloned qualified launcher."""

    def __init__(
        self,
        *,
        evidence: _LaunchEvidence,
        policy: _MacOSExecutionPolicy,
        cancellation_requested: Callable[[], bool],
        operations: _LaunchOperations,
    ) -> None:
        self._evidence = evidence
        self._policy = policy
        self._cancellation_requested = cancellation_requested
        self._operations = operations
        self._selector: selectors.BaseSelector | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(os, name)

    def pipe(self) -> tuple[int, int]:
        if self._evidence.error_pipe_read_fd is not None:
            raise RuntimeError("qualified launcher created multiple error pipes")
        read_fd, write_fd = self._operations.pipe()
        selector: selectors.BaseSelector | None = None
        try:
            self._operations.set_blocking(read_fd, False)
            selector = self._operations.selector_factory()
            selector.register(read_fd, selectors.EVENT_READ)
        except BaseException:
            if selector is not None:
                with suppress(BaseException):
                    selector.close()
            with suppress(BaseException):
                os.close(read_fd)
            with suppress(BaseException):
                os.close(write_fd)
            raise
        self._selector = selector
        self._evidence.error_pipe_read_fd = read_fd
        self._evidence.error_pipe_write_fd = write_fd
        return read_fd, write_fd

    def close(self, fd: int) -> None:
        os.close(fd)
        self._evidence.closed_fds.add(fd)

    def read(self, fd: int, count: int) -> bytes:
        if fd != self._evidence.error_pipe_read_fd:
            return self._operations.read(fd, count)
        self._evidence.adopt_exact_pid()
        while True:
            self._raise_if_interrupted()
            try:
                part = self._operations.read(fd, count)
            except InterruptedError:
                continue
            except BlockingIOError:
                self._wait_until_readable()
                continue
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                    raise
                self._wait_until_readable()
                continue
            if type(part) is not bytes:
                raise TypeError("qualified launcher error-pipe read was not bytes")
            if part == b"":
                self._evidence.error_pipe_eof = True
            return part

    def waitpid(self, pid: int, options: int) -> tuple[int, int]:
        exact_pid = self._evidence.adopt_exact_pid()
        self._evidence.wait_requested_pid = pid
        if type(pid) is not int or pid != exact_pid or options != 0:
            self._evidence.state = "LOST"
            raise _LaunchCustodyLost
        try:
            result = self._operations.waitpid(pid, options)
        except BaseException as exc:
            if _is_echild(exc):
                self._evidence.state = "LOST"
            raise
        try:
            waited_pid, raw_status = result
        except BaseException:
            self._evidence.state = "LOST"
            raise _LaunchCustodyLost from None
        self._evidence.wait_returned_pid = waited_pid
        if type(waited_pid) is not int or waited_pid != exact_pid:
            self._evidence.state = "LOST"
            return result
        self._evidence.state = "REAPED"
        if type(raw_status) is int and raw_status >= 0:
            self._evidence.raw_wait_status = raw_status
        return result

    def close_selector(self) -> None:
        if self._selector is None:
            return
        self._selector.close()
        self._evidence.selector_closed = True

    def _raise_if_interrupted(self) -> None:
        try:
            cancelled = _sample_cancellation(self._cancellation_requested)
            now_ns = self._operations.monotonic_ns()
            if type(now_ns) is not int or now_ns < 0:
                raise ValueError
        except BaseException:
            self._evidence.taint("launch_control_failed")
            raise _LaunchControlInterrupted from None
        if cancelled:
            self._evidence.taint("cancelled")
            raise _LaunchControlInterrupted
        if now_ns >= self._policy.deadline_monotonic_ns:
            self._evidence.taint("deadline_exceeded")
            raise _LaunchControlInterrupted

    def _wait_until_readable(self) -> None:
        if self._selector is None:
            raise RuntimeError("qualified launcher error-pipe selector is absent")
        self._raise_if_interrupted()
        now_ns = self._operations.monotonic_ns()
        if type(now_ns) is not int or now_ns < 0:
            self._evidence.taint("launch_control_failed")
            raise _LaunchControlInterrupted
        timeout_ns = min(
            self._policy.selector_quantum_ns,
            max(0, self._policy.deadline_monotonic_ns - now_ns),
        )
        try:
            self._selector.select(timeout_ns / 1_000_000_000)
        except InterruptedError:
            return


_REAL_LAUNCH_OPERATIONS = _LaunchOperations(
    monotonic_ns=time.monotonic_ns,
    selector_factory=selectors.DefaultSelector,
    pipe=os.pipe,
    read=os.read,
    set_blocking=os.set_blocking,
    waitpid=os.waitpid,
)


def _qualified_popen_launch_implementation() -> bool:
    """Recognize the one private CPython launcher this provider clones."""

    try:
        implementation = subprocess.Popen._execute_child
        probe = subprocess.Popen.__new__(subprocess.Popen)
        probe._child_created = False
        detach_supported = probe._child_created is False
        del probe._child_created
        return detach_supported and _qualified_execute_child(implementation)
    except BaseException:
        return False


def _qualified_execute_child(implementation: object) -> bool:
    try:
        source = inspect.getsource(implementation)
        return (
            type(implementation) is types.FunctionType
            and str(inspect.signature(implementation))
            == _QUALIFIED_EXECUTE_CHILD_SIGNATURE
            and implementation.__code__.co_freevars == ()
            and hashlib.sha256(source.encode("utf-8")).hexdigest()
            == _QUALIFIED_EXECUTE_CHILD_SOURCE_SHA256
        )
    except BaseException:
        return False


def _clone_qualified_execute_child(
    launch_os: _BoundedLaunchOS,
) -> types.FunctionType:
    implementation = subprocess.Popen._execute_child
    if not _qualified_execute_child(implementation):
        raise RuntimeError("qualified launcher implementation drifted")
    globals_copy = dict(implementation.__globals__)
    globals_copy["os"] = launch_os
    clone = types.FunctionType(
        implementation.__code__,
        globals_copy,
        implementation.__name__,
        implementation.__defaults__,
        implementation.__closure__,
    )
    clone.__kwdefaults__ = implementation.__kwdefaults__
    return clone


def _spawn_process(
    spec: _LaunchSpec,
    policy: _MacOSExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    *,
    _launch_operations: _LaunchOperations | None = None,
) -> subprocess.Popen[bytes]:
    launch_operations = (
        _REAL_LAUNCH_OPERATIONS if _launch_operations is None else _launch_operations
    )
    if type(launch_operations) is not _LaunchOperations:
        raise TypeError("local macOS launch operations are invalid")

    process = subprocess.Popen.__new__(subprocess.Popen)
    evidence = _LaunchEvidence(process=process)
    launch_os = _BoundedLaunchOS(
        evidence=evidence,
        policy=policy,
        cancellation_requested=cancellation_requested,
        operations=launch_operations,
    )
    failure: BaseException | None = None
    override_installed = False
    try:
        cloned = _clone_qualified_execute_child(launch_os)
        process._execute_child = types.MethodType(cloned, process)
        override_installed = True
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
    except BaseException as exc:
        failure = exc
    finally:
        if override_installed:
            try:
                del process._execute_child
            except BaseException as exc:
                evidence.taint("launch_override_restore_failed")
                if failure is None:
                    failure = exc
        try:
            launch_os.close_selector()
        except BaseException as exc:
            evidence.taint("launch_selector_close_failed")
            if failure is None:
                failure = exc

    if failure is not None:
        _raise_classified_launch_failure(failure, evidence=evidence)
    if (
        evidence.interruption is not None
        or evidence.state != "OWNED_RUNNING"
        or not evidence.error_pipe_eof
    ):
        _raise_uncertain_launch(evidence)
    return process


def _raise_classified_launch_failure(
    failure: BaseException,
    *,
    evidence: _LaunchEvidence,
) -> None:
    pid = getattr(evidence.process, "pid", None)
    child_created = bool(getattr(evidence.process, "_child_created", False))
    if evidence.exact_pid is None and type(pid) is int and pid > 0:
        try:
            evidence.adopt_exact_pid()
        except _LaunchCustodyLost:
            pass
    elif evidence.exact_pid is None and child_created:
        evidence.state = "LOST"

    if (
        evidence.interruption is None
        and isinstance(failure, OSError)
        and evidence.state == "REAPED"
        and evidence.exact_pid is not None
        and evidence.wait_requested_pid == evidence.exact_pid
        and evidence.wait_returned_pid == evidence.exact_pid
        and type(evidence.raw_wait_status) is int
        and evidence.raw_wait_status >= 0
    ):
        with suppress(BaseException):
            evidence.process._child_created = False
        raise _DefinitiveLaunchFailure(evidence) from None
    if (
        evidence.interruption is None
        and evidence.state == "NO_CHILD"
        and isinstance(failure, OSError)
    ):
        raise _DefinitiveLaunchFailure(evidence) from None
    _raise_uncertain_launch(evidence)


def _raise_uncertain_launch(evidence: _LaunchEvidence) -> None:
    custody: _ProcessCustody | None = None
    if evidence.state == "OWNED_RUNNING" and evidence.exact_pid is not None:
        try:
            custody = _ProcessCustody(
                process=evidence.process,
                session_established=False,
            )
        except _CustodyAdoptionFailure as exc:
            custody = exc.custody
        except LocalMacOSExecutionOutcomeUnknownError:
            evidence.state = "LOST"
        if custody is not None:
            if custody.pid != evidence.exact_pid:
                _mark_custody_lost(custody)
                evidence.state = "LOST"
                custody = None
    if custody is None:
        with suppress(BaseException):
            evidence.process._child_created = False
    raise _UncertainLaunchFailure(custody, evidence) from None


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
    """Execute the provider-private Darwin mechanics behind the public adapter.

    The registered two-argument ``handle`` callback snapshots Core's sealed
    context and delegates here. This private function receives no authority,
    resource-binding service, persistence port, or generic capability invoker.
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
        raise LocalMacOSExecutionOutcomeUnknownError("spawn_boundary_failed") from None

    if process is None:
        if uncertain_custody is not None:
            _emergency_cleanup(
                uncertain_custody,
                selector=None,
                streams=None,
                policy=policy,
                operations=operations,
            )
        raise LocalMacOSExecutionOutcomeUnknownError("spawn_uncertain")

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
        raise LocalMacOSExecutionOutcomeUnknownError(
            "popen_custody_detach_failed"
        ) from None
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
    if not _qualified_popen_launch_implementation():
        raise LocalMacOSExecutionOutcomeUnknownError(
            "launch_implementation_unqualified"
        )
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

            if (
                kill_sent or custody.group_signalling_closed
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
    if custody.reaped or custody.termination is not None:
        return
    if custody.custody_lost:
        raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost")
    flags = os.WEXITED | os.WNOHANG | os.WNOWAIT
    while True:
        try:
            result = operations.waitid(os.P_PID, custody.pid, flags)
            break
        except InterruptedError:
            return
        except BaseException as exc:
            if _is_echild(exc):
                _mark_custody_lost(custody)
                raise LocalMacOSExecutionOutcomeUnknownError(
                    "child_custody_lost"
                ) from None
            raise LocalMacOSExecutionOutcomeUnknownError(
                "child_status_failed"
            ) from None
    if result is None:
        return
    try:
        observed_pid = result.si_pid
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_failed") from None
    if type(observed_pid) is not int:
        _mark_custody_lost(custody)
        raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost")
    if observed_pid == 0:
        return
    if observed_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost")
    try:
        status_code = result.si_code
        status_value = result.si_status
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_failed") from None
    if status_code == os.CLD_EXITED:
        termination = {"kind": "exit_code", "code": status_value}
    elif status_code in (os.CLD_KILLED, os.CLD_DUMPED):
        termination = {"kind": "signal", "code": status_value}
    else:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_unsupported")
    code = termination["code"]
    if type(code) is not int or code < 0:
        raise LocalMacOSExecutionOutcomeUnknownError("child_status_invalid")
    custody.termination = termination
    custody._state = "TERMINATION_OBSERVED"


def _signal_group(
    custody: _ProcessCustody,
    signal_number: int,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.group_signalling_closed or custody.custody_lost:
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
        custody.group_signalling_closed = True


def _reap_direct_process(
    custody: _ProcessCustody,
    *,
    operations: _ProcessOperations,
) -> None:
    if not custody.group_signalling_closed or custody.reaped or custody.custody_lost:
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
        except BaseException as exc:
            if _is_echild(exc):
                _mark_custody_lost(custody)
                raise LocalMacOSExecutionOutcomeUnknownError(
                    "child_custody_lost"
                ) from None
            raise LocalMacOSExecutionOutcomeUnknownError("reap_failed") from None
    if type(waited_pid) is not int or waited_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost")
    _record_exact_reap(custody, raw_status)
    try:
        normalized = operations.waitstatus_to_exitcode(raw_status)
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid") from None
    if type(normalized) is not int:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid")
    observed = (
        {"kind": "exit_code", "code": normalized}
        if normalized >= 0
        else {"kind": "signal", "code": -normalized}
    )
    if observed != custody.termination:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_mismatch")
    custody.process.returncode = normalized


def _emergency_cleanup(
    custody: _ProcessCustody,
    *,
    selector: selectors.BaseSelector | None,
    streams: tuple[_StreamState, _StreamState] | None,
    policy: _MacOSExecutionPolicy,
    operations: _ProcessOperations,
) -> None:
    _close_emergency_streams(selector, streams, process=custody.process)
    if custody.reaped or custody.custody_lost:
        return
    exact_kill_sent = False
    retry_seconds = min(0.005, policy.selector_quantum_ns / 1_000_000_000)
    # The Core worker is deliberately one-shot.  Once this callback adopts an
    # exact child PID, returning with unresolved custody would forget a
    # potentially live child when that worker exits.  The nominal cleanup
    # grace bounds escalation policy, not a voluntary custody handoff:
    # non-ECHILD primitive failures remain synchronously retryable for this
    # live callback until exact reap or proven loss.  Core separately owns the
    # accepted bounded parent-channel-loss teardown of the whole worker.
    while not custody.reaped and not custody.custody_lost:
        try:
            _poll_exact_reap(custody, operations=operations)
        except BaseException:
            pass
        if custody.reaped or custody.custody_lost:
            break
        if not custody.group_signalling_closed:
            if custody.session_established:
                with suppress(BaseException):
                    operations.killpg(custody.pid, signal.SIGKILL)
            custody.group_signalling_closed = True
        if not exact_kill_sent:
            try:
                operations.kill(custody.pid, signal.SIGKILL)
            except BaseException:
                pass
            else:
                exact_kill_sent = True
        try:
            time.sleep(retry_seconds)
        except BaseException:
            pass


def _poll_exact_reap(
    custody: _ProcessCustody,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.custody_lost:
        return
    try:
        waited_pid, raw_status = operations.waitpid(custody.pid, os.WNOHANG)
    except InterruptedError:
        return
    except BaseException as exc:
        if _is_echild(exc):
            _mark_custody_lost(custody)
            raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost") from None
        raise LocalMacOSExecutionOutcomeUnknownError("cleanup_wait_failed") from None
    if waited_pid == 0:
        if type(raw_status) is not int or raw_status != 0:
            _mark_custody_lost(custody)
            raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost") from None
        return
    if type(waited_pid) is not int or waited_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalMacOSExecutionOutcomeUnknownError("child_custody_lost")
    _record_exact_reap(custody, raw_status)
    try:
        normalized = operations.waitstatus_to_exitcode(raw_status)
    except BaseException:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid") from None
    if type(normalized) is not int:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid")
    observed = (
        {"kind": "exit_code", "code": normalized}
        if normalized >= 0
        else {"kind": "signal", "code": -normalized}
    )
    if custody.termination is not None and observed != custody.termination:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_mismatch")
    custody.termination = observed
    custody.process.returncode = normalized


def _record_exact_reap(custody: _ProcessCustody, raw_status: object) -> None:
    # Exact waitpid has irreversibly consumed this child even if status decoding
    # or comparison fails afterward.  No later signal or wait is safe.
    custody.group_signalling_closed = True
    custody._state = "REAPED"
    # Keep Popen's destructor from attempting a redundant convenience wait if
    # actual custody detachment failed and any later status step raises.  This
    # lifecycle sentinel is never execution evidence and is replaced by the
    # normalized exact raw status on the successful path.
    with suppress(BaseException):
        custody.process._child_created = False
    with suppress(BaseException):
        custody.process.returncode = _REAPED_POPEN_RETURN_CODE_SENTINEL
    if type(raw_status) is not int or raw_status < 0:
        raise LocalMacOSExecutionOutcomeUnknownError("reap_status_invalid")
    custody.raw_wait_status = raw_status


def _mark_custody_lost(custody: _ProcessCustody) -> None:
    custody.group_signalling_closed = True
    custody._state = "LOST"


def _is_echild(exc: BaseException) -> bool:
    return isinstance(exc, ChildProcessError) or (
        isinstance(exc, OSError) and exc.errno == errno.ECHILD
    )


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
        for pipe in (
            getattr(process, "stdout", None),
            getattr(process, "stderr", None),
        ):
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
