from __future__ import annotations

import errno
import os
import selectors
import signal
import subprocess
import time
from contextlib import suppress
from dataclasses import dataclass, field

from .errors import LocalLinuxExecutionOutcomeUnknownError, _CustodyAdoptionFailure
from .types import _LinuxExecutionPolicy, _ProcessOperations, _StreamState

_MAX_WAITPID_INTERRUPTS = 128


_REAPED_POPEN_RETURN_CODE_SENTINEL = (1 << 63) - 1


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
            raise LocalLinuxExecutionOutcomeUnknownError("child_identity_invalid")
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


def _observe_direct_termination(
    custody: _ProcessCustody,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.termination is not None:
        return
    if custody.custody_lost:
        raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost")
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
                raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost") from None
            raise LocalLinuxExecutionOutcomeUnknownError("child_status_failed") from None
    if result is None:
        return
    try:
        observed_pid = result.si_pid
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("child_status_failed") from None
    if type(observed_pid) is not int:
        _mark_custody_lost(custody)
        raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost")
    if observed_pid == 0:
        return
    if observed_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost")
    try:
        status_code = result.si_code
        status_value = result.si_status
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("child_status_failed") from None
    if status_code == os.CLD_EXITED:
        termination = {"kind": "exit_code", "code": status_value}
    elif status_code in (os.CLD_KILLED, os.CLD_DUMPED):
        termination = {"kind": "signal", "code": status_value}
    else:
        raise LocalLinuxExecutionOutcomeUnknownError("child_status_unsupported")
    code = termination["code"]
    if type(code) is not int or code < 0:
        raise LocalLinuxExecutionOutcomeUnknownError("child_status_invalid")
    custody.termination = termination
    custody._state = "TERMINATION_OBSERVED"


def _signal_group(
    custody: _ProcessCustody,
    signal_number: int,
    *,
    operations: _ProcessOperations,
) -> None:
    if custody.reaped or custody.group_signalling_closed or custody.custody_lost:
        raise LocalLinuxExecutionOutcomeUnknownError("signal_custody_invalid")
    try:
        operations.killpg(custody.pid, signal_number)
    except ProcessLookupError, PermissionError:
        _observe_direct_termination(custody, operations=operations)
        if custody.termination is None:
            raise LocalLinuxExecutionOutcomeUnknownError("group_signal_uncertain") from None
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("group_signal_failed") from None


def _attempt_supervised_group_signal(
    custody: _ProcessCustody,
    signal_number: int,
    *,
    operations: _ProcessOperations,
) -> None:
    try:
        _signal_group(custody, signal_number, operations=operations)
    except LocalLinuxExecutionOutcomeUnknownError as exc:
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
        raise LocalLinuxExecutionOutcomeUnknownError("reap_custody_invalid")
    if custody.termination is None:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_before_termination")
    interrupted = 0
    while True:
        try:
            waited_pid, raw_status = operations.waitpid(custody.pid, 0)
            break
        except InterruptedError:
            interrupted += 1
            if interrupted >= _MAX_WAITPID_INTERRUPTS:
                raise LocalLinuxExecutionOutcomeUnknownError("reap_interrupted") from None
        except BaseException as exc:
            if _is_echild(exc):
                _mark_custody_lost(custody)
                raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost") from None
            raise LocalLinuxExecutionOutcomeUnknownError("reap_failed") from None
    if type(waited_pid) is not int or waited_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost")
    _record_exact_reap(custody, raw_status)
    try:
        normalized = operations.waitstatus_to_exitcode(raw_status)
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_invalid") from None
    if type(normalized) is not int:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_invalid")
    observed = (
        {"kind": "exit_code", "code": normalized}
        if normalized >= 0
        else {"kind": "signal", "code": -normalized}
    )
    if observed != custody.termination:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_mismatch")
    custody.process.returncode = normalized


def _emergency_cleanup(
    custody: _ProcessCustody,
    *,
    selector: selectors.BaseSelector | None,
    streams: tuple[_StreamState, _StreamState] | None,
    policy: _LinuxExecutionPolicy,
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
        with suppress(BaseException):
            _poll_exact_reap(custody, operations=operations)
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
        with suppress(BaseException):
            time.sleep(retry_seconds)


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
            raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost") from None
        raise LocalLinuxExecutionOutcomeUnknownError("cleanup_wait_failed") from None
    if waited_pid == 0:
        if type(raw_status) is not int or raw_status != 0:
            _mark_custody_lost(custody)
            raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost") from None
        return
    if type(waited_pid) is not int or waited_pid != custody.pid:
        _mark_custody_lost(custody)
        raise LocalLinuxExecutionOutcomeUnknownError("child_custody_lost")
    _record_exact_reap(custody, raw_status)
    try:
        normalized = operations.waitstatus_to_exitcode(raw_status)
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_invalid") from None
    if type(normalized) is not int:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_invalid")
    observed = (
        {"kind": "exit_code", "code": normalized}
        if normalized >= 0
        else {"kind": "signal", "code": -normalized}
    )
    if custody.termination is not None and observed != custody.termination:
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_mismatch")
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
        raise LocalLinuxExecutionOutcomeUnknownError("reap_status_invalid")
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
