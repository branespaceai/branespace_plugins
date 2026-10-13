from __future__ import annotations

import errno
import selectors
import subprocess
from contextlib import suppress

from .errors import LocalLinuxExecutionOutcomeUnknownError
from .types import _ProcessOperations, _StreamState


def _open_streams(
    process: subprocess.Popen[bytes],
    *,
    stdout_limit_bytes: int,
    stderr_limit_bytes: int,
    operations: _ProcessOperations,
) -> tuple[selectors.BaseSelector, tuple[_StreamState, _StreamState]]:
    if process.stdout is None or process.stderr is None:
        raise LocalLinuxExecutionOutcomeUnknownError("pipe_setup_failed")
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
        raise LocalLinuxExecutionOutcomeUnknownError("pipe_setup_failed") from None
    return selector, (stdout, stderr)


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
            raise LocalLinuxExecutionOutcomeUnknownError("selector_failed") from None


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
                raise LocalLinuxExecutionOutcomeUnknownError("stream_read_failed") from None
            except BaseException:
                raise LocalLinuxExecutionOutcomeUnknownError("stream_read_failed") from None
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
        raise LocalLinuxExecutionOutcomeUnknownError("stream_unregister_failed") from None
    try:
        stream.pipe.close()
    except BaseException:
        raise LocalLinuxExecutionOutcomeUnknownError("stream_close_failed") from None
    if forced:
        stream.forcibly_closed = True
