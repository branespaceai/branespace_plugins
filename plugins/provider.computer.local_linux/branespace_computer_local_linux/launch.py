from __future__ import annotations

import errno
import hashlib
import inspect
import os
import selectors
import subprocess
import time
import types
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from .custody import _is_echild, _mark_custody_lost, _ProcessCustody
from .errors import (
    LocalLinuxExecutionOutcomeUnknownError,
    _CustodyAdoptionFailure,
    _DefinitiveLaunchFailure,
    _UncertainLaunchFailure,
)
from .types import _LaunchOperations, _LaunchSpec, _LinuxExecutionPolicy, _sample_cancellation

_EXECUTION_UMASK = 0o077


_QUALIFIED_EXECUTE_CHILD_SOURCE_SHA256 = (
    "24f9a8b9d50920707c5443e82a29a2dc2731c2bc819bcb2eed21aaadfb4226a2"
)


_QUALIFIED_EXECUTE_CHILD_SIGNATURE = (
    "(self, args, executable, preexec_fn, close_fds, pass_fds, cwd, env, "
    "startupinfo, creationflags, shell, p2cread, p2cwrite, c2pread, c2pwrite, "
    "errread, errwrite, restore_signals, gid, gids, uid, umask, "
    "start_new_session, process_group)"
)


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
        policy: _LinuxExecutionPolicy,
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
            and str(inspect.signature(implementation)) == _QUALIFIED_EXECUTE_CHILD_SIGNATURE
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
    policy: _LinuxExecutionPolicy,
    cancellation_requested: Callable[[], bool],
    *,
    _launch_operations: _LaunchOperations | None = None,
) -> subprocess.Popen[bytes]:
    launch_operations = (
        _REAL_LAUNCH_OPERATIONS if _launch_operations is None else _launch_operations
    )
    if type(launch_operations) is not _LaunchOperations:
        raise TypeError("local Linux launch operations are invalid")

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
        with suppress(_LaunchCustodyLost):
            evidence.adopt_exact_pid()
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
        except LocalLinuxExecutionOutcomeUnknownError:
            evidence.state = "LOST"
        if custody is not None and custody.pid != evidence.exact_pid:
            _mark_custody_lost(custody)
            evidence.state = "LOST"
            custody = None
    if custody is None:
        with suppress(BaseException):
            evidence.process._child_created = False
    raise _UncertainLaunchFailure(custody, evidence) from None
