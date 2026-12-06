"""Absolute-deadline HTTP custody for the Branespace Parallel Search provider."""

from __future__ import annotations

import base64
import json
import math
import os
import struct
import subprocess
import sys
import threading
import urllib.request
from contextlib import suppress
from dataclasses import dataclass
from time import monotonic

HTTP_MAX_RESPONSE_BYTES = 1024 * 1024
_FRAME_HEADER = struct.Struct(">ccQ")
_INPUT_LENGTH = struct.Struct(">Q")
_MAX_INPUT_BYTES = 256 * 1024
_SUCCESS = b"S"
_TIMEOUT = b"T"
_REQUEST_REJECTED = b"R"
_AUTHENTICATION_FAILED = b"A"
_ACCESS_DENIED = b"D"
_RESOURCE_UNAVAILABLE = b"U"
_RATE_OR_QUOTA_LIMITED = b"Q"
_PROVIDER_UNAVAILABLE = b"V"
_NETWORK_FAILURE = b"N"
_BODY_INVALID = b"B"
_BODY_OVERSIZED = b"L"
_PROVIDER_FAILED = b"F"
# A success frame says how its body ended: its length or chunked framing
# proved the end, or only the connection's close ended it, as a cut would.
# A failure frame carries no body.
_END_PROVEN = b"P"
_END_AT_CLOSE = b"C"
_NO_BODY = b"-"
_ALLOWED_URL = "https://api.parallel.ai/v1/search"

_FAILURE_MESSAGES = {
    "request_rejected": "provider request was rejected",
    "authentication_failed": "provider authentication failed",
    "access_denied": "provider access was denied",
    "resource_unavailable": "provider resource was unavailable",
    "rate_or_quota_limited": "provider rate or quota limit was reached",
    "provider_unavailable": "provider was unavailable",
    "timeout": "provider timeout",
    "transport_failed": "provider network failure",
    "provider_failed": "provider failed",
}
# Core reports only `timeout` and `transport_failed` as an unknown outcome. Every
# other code is definite: the service gave a final answer, or the call failed
# before any request byte left this process. A definite failure can still follow
# a search that ran, such as a 5xx or a redirect after the POST.
_TRANSPORT_ERRORS = {
    _TIMEOUT: "timeout",
    _REQUEST_REJECTED: "request_rejected",
    _AUTHENTICATION_FAILED: "authentication_failed",
    _ACCESS_DENIED: "access_denied",
    _RESOURCE_UNAVAILABLE: "resource_unavailable",
    _RATE_OR_QUOTA_LIMITED: "rate_or_quota_limited",
    _PROVIDER_UNAVAILABLE: "provider_unavailable",
    _NETWORK_FAILURE: "transport_failed",
    _BODY_INVALID: "provider_failed",
    _BODY_OVERSIZED: "provider_failed",
    _PROVIDER_FAILED: "provider_failed",
}


class ParallelHttpTransportError(RuntimeError):
    """A fixed, content-safe Parallel transport failure."""

    __slots__ = ("failure_code",)

    def __init__(self, value: object) -> None:
        failure_code = (
            value if type(value) is str and value in _FAILURE_MESSAGES else "provider_failed"
        )
        self.failure_code = failure_code
        super().__init__(_FAILURE_MESSAGES[failure_code])


@dataclass(frozen=True, slots=True)
class ParallelHttpResponse:
    """A 2xx body, and whether its framing proved where the body ended."""

    body: bytes
    # False when only the connection's close ended the body: a cut body looks
    # the same, so the provider reports one that does not decode as unknown.
    end_proven: bool


class _TransportDeadlineBeforeRequest(Exception):
    """The deadline passed before any child received the request frame."""


class _TransportSpawnFailure(Exception):
    pass


class _TransportProcessAcquisition:
    """Publish one timely process or reap one abandoned late child."""

    def __init__(self, *, custody_read_fd: int) -> None:
        self._condition = threading.Condition()
        self._custody_read_fd = custody_read_fd
        self._state = "pending"
        self._done = False
        self._process: subprocess.Popen[bytes] | None = None
        self._failure: BaseException | None = None
        self._start_gate = threading.Event()
        self._thread = threading.Thread(
            target=self._spawn,
            name="branespace-parallel-http-process-acquisition",
            daemon=True,
        )

    def start(self) -> None:
        try:
            self._thread.start()
        except BaseException:
            self.abandon()
            self._start_gate.set()
            if self._thread.ident is None:
                _close_fd(self._custody_read_fd)
            raise
        self._start_gate.set()

    def acquire_until(self, *, deadline: float) -> subprocess.Popen[bytes]:
        cleanup_process: subprocess.Popen[bytes] | None = None
        timed_out = False
        failure: BaseException | None = None
        try:
            with self._condition:
                while not self._done:
                    remaining = deadline - monotonic()
                    if remaining <= 0.0:
                        cleanup_process = self._abandon_locked()
                        timed_out = True
                        break
                    self._condition.wait(remaining)
                if not timed_out and monotonic() >= deadline:
                    cleanup_process = self._abandon_locked()
                    timed_out = True
                elif not timed_out:
                    self._state = "claimed"
                    failure = self._failure
                    process = self._process
                    self._process = None
        except BaseException:
            cleanup_process = self.abandon()
            if cleanup_process is not None:
                _kill_and_reap(cleanup_process)
            raise

        if cleanup_process is not None:
            _kill_and_reap(cleanup_process)
        if timed_out:
            raise _TransportDeadlineBeforeRequest
        if failure is not None:
            raise _TransportSpawnFailure from failure
        if process is None:
            raise _TransportSpawnFailure
        return process

    def abandon(self) -> subprocess.Popen[bytes] | None:
        with self._condition:
            return self._abandon_locked()

    def _abandon_locked(self) -> subprocess.Popen[bytes] | None:
        if self._state != "pending":
            return None
        self._state = "abandoned"
        process = self._process
        self._process = None
        return process

    def _spawn(self) -> None:
        self._start_gate.wait()
        with self._condition:
            if self._state != "pending":
                _close_fd(self._custody_read_fd)
                self._condition.notify_all()
                return
        process: subprocess.Popen[bytes] | None = None
        failure: BaseException | None = None
        try:
            process = _spawn_transport_process(self._custody_read_fd)
        except BaseException as error:
            failure = error
        finally:
            _close_fd(self._custody_read_fd)

        with self._condition:
            abandoned = self._state == "abandoned"
            if not abandoned:
                self._process = process
                self._failure = failure
                self._done = True
                self._condition.notify_all()
        if abandoned and process is not None:
            _kill_and_reap(process)


def run_parallel_http_transport_process(
    request: urllib.request.Request,
    *,
    timeout: int | float,
    max_response_bytes: int = HTTP_MAX_RESPONSE_BYTES,
) -> ParallelHttpResponse:
    """Run one exact Parallel request under one parent-owned absolute deadline."""

    timeout_seconds = _validated_timeout(timeout)
    deadline = monotonic() + timeout_seconds
    input_frame = _input_frame(
        request,
        timeout_seconds=timeout_seconds,
        max_response_bytes=max_response_bytes,
    )
    # Until the frame is written to a claimed child, no request byte can leave:
    # the frame is the child's only copy of the request and the key, and a child
    # that starts after the deadline is killed and reaped without ever being sent
    # it. Failures up to that point are definite, never an unknown outcome.
    try:
        custody_read_fd, custody_write_fd = os.pipe()
    except OSError as exc:
        raise ParallelHttpTransportError("provider_failed") from exc
    acquisition = _TransportProcessAcquisition(custody_read_fd=custody_read_fd)
    try:
        try:
            acquisition.start()
            process = acquisition.acquire_until(deadline=deadline)
        except (
            _TransportDeadlineBeforeRequest,
            OSError,
            _TransportSpawnFailure,
            RuntimeError,
        ) as exc:
            raise ParallelHttpTransportError("provider_failed") from exc
        except BaseException:
            cleanup_process = acquisition.abandon()
            if cleanup_process is not None:
                _kill_and_reap(cleanup_process)
            raise

        try:
            remaining = deadline - monotonic()
            if remaining <= 0.0:
                raise _TransportDeadlineBeforeRequest
            output, _ = process.communicate(input=input_frame, timeout=remaining)
            if monotonic() >= deadline:
                raise subprocess.TimeoutExpired(process.args, timeout_seconds)
        except _TransportDeadlineBeforeRequest as exc:
            _kill_and_reap(process)
            raise ParallelHttpTransportError("provider_failed") from exc
        except subprocess.TimeoutExpired as exc:
            _kill_and_reap(process)
            raise ParallelHttpTransportError("timeout") from exc
        except Exception as exc:
            # The frame may already have been written, so the request may have left.
            _kill_and_reap(process)
            raise ParallelHttpTransportError("transport_failed") from exc
        except BaseException:
            _kill_and_reap(process)
            raise

        # The child may have sent the request before it failed.
        if process.returncode != 0:
            raise ParallelHttpTransportError("transport_failed")
        return _parse_output(output, max_response_bytes=max_response_bytes)
    finally:
        _close_fd(custody_write_fd)


def _spawn_transport_process(custody_read_fd: int) -> subprocess.Popen[bytes]:
    command = (sys.executable, "-I", "-B", "-c", _HTTP_TRANSPORT_CHILD_PROGRAM)
    options = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
        "shell": False,
        "close_fds": True,
    }
    if os.name != "nt":
        return subprocess.Popen(
            (*command, str(custody_read_fd)), pass_fds=(custody_read_fd,), **options
        )

    import msvcrt

    # CRT descriptors are process-local on Windows. Inherit only the native
    # read handle; the noninheritable writer remains exclusively with the parent.
    custody_handle = msvcrt.get_osfhandle(custody_read_fd)
    startup = subprocess.STARTUPINFO()
    startup.lpAttributeList = {"handle_list": [custody_handle]}
    process = None
    try:
        os.set_handle_inheritable(custody_handle, True)
        process = subprocess.Popen((*command, str(custody_handle)), startupinfo=startup, **options)
    finally:
        try:
            os.set_handle_inheritable(custody_handle, False)
        except BaseException:
            # A cleanup failure must not lose an already-created child's owner.
            if process is not None:
                _kill_and_reap(process)
            raise
    return process


def _validated_timeout(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ParallelHttpTransportError("provider_failed")
    return float(value)


def _input_frame(
    request: urllib.request.Request,
    *,
    timeout_seconds: float,
    max_response_bytes: int,
) -> bytes:
    if request.full_url != _ALLOWED_URL or request.get_method() != "POST":
        raise ParallelHttpTransportError("provider_failed")
    body = request.data
    if type(body) is not bytes:
        raise ParallelHttpTransportError("provider_failed")
    if (
        type(max_response_bytes) is not int
        or not 1 <= max_response_bytes <= HTTP_MAX_RESPONSE_BYTES
    ):
        raise ParallelHttpTransportError("provider_failed")
    headers = dict(request.header_items())
    if any(type(name) is not str or type(value) is not str for name, value in headers.items()):
        raise ParallelHttpTransportError("provider_failed")
    payload = json.dumps(
        {
            "schema_version": 1,
            "method": "POST",
            "url": request.full_url,
            "headers": headers,
            "body_base64": base64.b64encode(body).decode("ascii"),
            "timeout_seconds": timeout_seconds,
            "max_response_bytes": max_response_bytes,
        },
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    if len(payload) > _MAX_INPUT_BYTES:
        raise ParallelHttpTransportError("provider_failed")
    return _INPUT_LENGTH.pack(len(payload)) + payload


def _parse_output(output: object, *, max_response_bytes: int) -> ParallelHttpResponse:
    if type(output) is not bytes or len(output) < _FRAME_HEADER.size:
        raise ParallelHttpTransportError("provider_failed")
    status, end, body_length = _FRAME_HEADER.unpack_from(output)
    body = output[_FRAME_HEADER.size :]
    if body_length != len(body) or body_length > max_response_bytes:
        raise ParallelHttpTransportError("provider_failed")
    if status == _SUCCESS:
        if end not in (_END_PROVEN, _END_AT_CLOSE):
            raise ParallelHttpTransportError("provider_failed")
        return ParallelHttpResponse(body=body, end_proven=end == _END_PROVEN)
    if body or end != _NO_BODY:
        raise ParallelHttpTransportError("provider_failed")
    try:
        failure_code = _TRANSPORT_ERRORS[status]
    except KeyError:
        raise ParallelHttpTransportError("provider_failed") from None
    raise ParallelHttpTransportError(failure_code)


def _kill_and_reap(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        with suppress(ProcessLookupError):
            process.kill()
    with suppress(OSError, ValueError):
        process.communicate()
    if process.poll() is None:
        with suppress(OSError):
            process.wait()


def _close_fd(file_descriptor: int) -> None:
    with suppress(OSError):
        os.close(file_descriptor)


_HTTP_TRANSPORT_CHILD_PROGRAM = r"""
import base64
import http.client
import json
import math
import os
import struct
import sys
import threading
import urllib.error
import urllib.request

FRAME_HEADER = struct.Struct(">ccQ")
INPUT_LENGTH = struct.Struct(">Q")
MAX_INPUT_BYTES = 256 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
READ_CHUNK_BYTES = 64 * 1024
SUCCESS = b"S"
TIMEOUT = b"T"
REQUEST_REJECTED = b"R"
AUTHENTICATION_FAILED = b"A"
ACCESS_DENIED = b"D"
RESOURCE_UNAVAILABLE = b"U"
RATE_OR_QUOTA_LIMITED = b"Q"
PROVIDER_UNAVAILABLE = b"V"
NETWORK_FAILURE = b"N"
BODY_INVALID = b"B"
BODY_OVERSIZED = b"L"
PROVIDER_FAILED = b"F"
END_PROVEN = b"P"
END_AT_CLOSE = b"C"
NO_BODY = b"-"
ALLOWED_URL = "https://api.parallel.ai/v1/search"

class RedirectRejected(Exception):
    pass

class RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        file_pointer.close()
        raise RedirectRejected

class ConnectionState:
    # Set only after the TCP connect and the TLS handshake have finished.
    # http.client sends no request byte before connect() returns.
    established = False

class TrackedHTTPConnection(http.client.HTTPConnection):
    def connect(self):
        super().connect()
        ConnectionState.established = True

class TrackedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        super().connect()
        ConnectionState.established = True

class TrackedHTTPHandler(urllib.request.HTTPHandler):
    # Plain HTTP is reachable only when a loopback test rewrites the URL pin.
    def http_open(self, request):
        return self.do_open(TrackedHTTPConnection, request)

class TrackedHTTPSHandler(urllib.request.HTTPSHandler):
    # Built without arguments, so it keeps urllib's default verifying context
    # and hostname check, exactly as the stock HTTPSHandler would.
    def https_open(self, request):
        return self.do_open(TrackedHTTPSConnection, request, context=self._context)

def build_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        RejectRedirects(),
        TrackedHTTPHandler(),
        TrackedHTTPSHandler(),
    )

class BodyInvalid(Exception):
    pass

class BodyOversized(Exception):
    pass

def http_failure_status(value):
    # A response arrived. A status outside this map is not guessed at.
    if type(value) is not int:
        return PROVIDER_FAILED
    if 100 <= value <= 199:
        # http.client skips only 100 Continue, so another interim answer, such as
        # 102 or 103, ends the read while the service may still run the request.
        return NETWORK_FAILURE
    if value in (400, 409, 422):
        return REQUEST_REJECTED
    if value == 401:
        return AUTHENTICATION_FAILED
    if value == 403:
        return ACCESS_DENIED
    if value == 404:
        return RESOURCE_UNAVAILABLE
    # Parallel: 402 insufficient credit; 429 rate limited or quota exceeded.
    if value in (402, 429):
        return RATE_OR_QUOTA_LIMITED
    if value in (408, 504):
        return TIMEOUT
    if 500 <= value <= 599:
        return PROVIDER_UNAVAILABLE
    return PROVIDER_FAILED

def read_input():
    raw_length = sys.stdin.buffer.read(INPUT_LENGTH.size)
    if len(raw_length) != INPUT_LENGTH.size:
        raise ValueError
    (payload_length,) = INPUT_LENGTH.unpack(raw_length)
    if payload_length > MAX_INPUT_BYTES:
        raise ValueError
    raw_payload = sys.stdin.buffer.read(payload_length)
    if len(raw_payload) != payload_length or sys.stdin.buffer.read(1):
        raise ValueError
    payload = json.loads(raw_payload.decode("ascii"))
    fields = {
        "schema_version", "method", "url", "headers", "body_base64",
        "timeout_seconds", "max_response_bytes",
    }
    if type(payload) is not dict or set(payload) != fields or payload["schema_version"] != 1:
        raise ValueError
    if payload["method"] != "POST" or payload["url"] != ALLOWED_URL:
        raise ValueError
    if type(payload["headers"]) is not dict or any(
        type(name) is not str or type(value) is not str
        for name, value in payload["headers"].items()
    ):
        raise ValueError
    timeout = payload["timeout_seconds"]
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError
    if (
        type(payload["max_response_bytes"]) is not int
        or not 1 <= payload["max_response_bytes"] <= MAX_RESPONSE_BYTES
    ):
        raise ValueError
    return payload

def custody_descriptor(value):
    token = int(value)
    if os.name == "nt":
        import msvcrt
        if token <= 0:
            raise ValueError
        descriptor = msvcrt.open_osfhandle(token, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
        if descriptor < 3:
            os.close(descriptor)
            raise ValueError
        return descriptor
    if token < 3:
        raise ValueError
    return token

def custody_monitor(file_descriptor):
    try:
        while os.read(file_descriptor, 1):
            pass
    except OSError:
        pass
    finally:
        try:
            os.close(file_descriptor)
        except OSError:
            pass
    os._exit(70)

def write_frame(status, end, body):
    sys.stdout.buffer.write(FRAME_HEADER.pack(status, end, len(body)) + body)
    sys.stdout.buffer.flush()

def read_body(response, max_response_bytes):
    read1 = getattr(response, "read1", None)
    if not callable(read1):
        raise BodyInvalid
    chunks = []
    total_bytes = 0
    while True:
        remaining = max_response_bytes + 1 - total_bytes
        chunk = read1(min(READ_CHUNK_BYTES, remaining))
        if type(chunk) is not bytes:
            raise BodyInvalid
        if not chunk:
            # read1 returns b"" at the end of the stream without raising
            # IncompleteRead, so a body cut short of its Content-Length would
            # pass as whole. A cut chunked body raises IncompleteRead itself.
            missing = getattr(response, "length", None)
            if type(missing) is int and missing > 0:
                raise http.client.IncompleteRead(b"", missing)
            # The declared length was reached, or the chunked terminator
            # arrived. Otherwise only the connection's close ended the body,
            # and a body cut by a dropped connection looks the same.
            if type(missing) is int or getattr(response, "chunked", None) is True:
                return END_PROVEN, b"".join(chunks)
            return END_AT_CLOSE, b"".join(chunks)
        total_bytes += len(chunk)
        if total_bytes > max_response_bytes:
            raise BodyOversized
        chunks.append(chunk)

def failure_without_answer(error):
    if not ConnectionState.established:
        # No request byte left. urllib raises a network error, timeouts
        # included, as URLError, an OSError: the service could not be reached.
        return PROVIDER_UNAVAILABLE if isinstance(error, OSError) else PROVIDER_FAILED
    if isinstance(error, TimeoutError) or (
        isinstance(error, urllib.error.URLError) and isinstance(error.reason, TimeoutError)
    ):
        return TIMEOUT
    return NETWORK_FAILURE

def perform(payload):
    try:
        body = base64.b64decode(payload["body_base64"], validate=True)
        request = urllib.request.Request(
            payload["url"],
            data=body,
            headers=payload["headers"],
            method="POST",
        )
        with build_opener().open(request, timeout=payload["timeout_seconds"]) as response:
            end, answer = read_body(response, payload["max_response_bytes"])
            return SUCCESS, end, answer
    except urllib.error.HTTPError as error:
        status = http_failure_status(error.code)
        error.close()
        return status, NO_BODY, b""
    except RedirectRejected:
        return PROVIDER_FAILED, NO_BODY, b""
    except BodyInvalid:
        return BODY_INVALID, NO_BODY, b""
    except BodyOversized:
        return BODY_OVERSIZED, NO_BODY, b""
    except Exception as error:
        return failure_without_answer(error), NO_BODY, b""

def main():
    if len(sys.argv) != 2:
        return 2
    try:
        custody_fd = custody_descriptor(sys.argv[1])
        threading.Thread(target=custody_monitor, args=(custody_fd,), daemon=True).start()
        status, end, body = perform(read_input())
    except BaseException:
        # A refused frame or descriptor fails before any connection exists.
        status = NETWORK_FAILURE if ConnectionState.established else PROVIDER_FAILED
        end, body = NO_BODY, b""
    try:
        write_frame(status, end, body)
    except BaseException:
        return 1
    return 0

raise SystemExit(main())
"""


__all__ = (
    "HTTP_MAX_RESPONSE_BYTES",
    "ParallelHttpResponse",
    "ParallelHttpTransportError",
    "run_parallel_http_transport_process",
)
