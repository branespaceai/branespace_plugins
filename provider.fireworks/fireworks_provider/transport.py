"""Absolute-deadline HTTPS custody for the Fireworks provider's pinned destinations."""

from __future__ import annotations

import base64
import json
import math
import os
import re
import struct
import subprocess
import sys
import threading
import urllib.request
from contextlib import suppress
from dataclasses import dataclass
from time import monotonic

HTTP_DEFAULT_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
HTTP_MAX_RESPONSE_BYTES = 32 * 1024 * 1024
_HTTP_TRANSPORT_FRAME_HEADER = struct.Struct(">ccQ")
_HTTP_TRANSPORT_INPUT_LENGTH = struct.Struct(">Q")
_HTTP_TRANSPORT_MAX_INPUT_BYTES = 32 * 1024 * 1024
_HTTP_TRANSPORT_SUCCESS = b"S"
_HTTP_TRANSPORT_TIMEOUT = b"T"
_HTTP_TRANSPORT_HTTP_FAILURE = b"H"
_HTTP_TRANSPORT_REQUEST_REJECTED = b"R"
_HTTP_TRANSPORT_AUTHENTICATION_FAILED = b"A"
_HTTP_TRANSPORT_ACCESS_DENIED = b"D"
_HTTP_TRANSPORT_RESOURCE_UNAVAILABLE = b"U"
_HTTP_TRANSPORT_RATE_OR_QUOTA_LIMITED = b"Q"
_HTTP_TRANSPORT_PROVIDER_UNAVAILABLE = b"V"
_HTTP_TRANSPORT_NETWORK_FAILURE = b"N"
_HTTP_TRANSPORT_BODY_INVALID = b"B"
_HTTP_TRANSPORT_BODY_OVERSIZED = b"L"
# A success frame says how its body ended: its length or chunked framing proved
# the end, or only the connection's close ended it, as a cut would. A failure
# frame carries no body.
_HTTP_TRANSPORT_END_PROVEN = b"P"
_HTTP_TRANSPORT_END_AT_CLOSE = b"C"
_HTTP_TRANSPORT_NO_BODY = b"-"
# Exact Fireworks destinations. Chat completions is the only POST. The serverless
# model list and Get Model for one exact model resource are the only GETs. The
# child program holds its own literal copy of every value below.
_POST_URLS = frozenset(("https://api.fireworks.ai/inference/v1/chat/completions",))
_GET_URLS = frozenset(
    (
        "https://api.fireworks.ai/v1/accounts/fireworks/models"
        "?filter=supports_serverless%3Dtrue&pageSize=200",
    )
)
_MODEL_URL_PREFIX = "https://api.fireworks.ai/v1/"
# Fireworks resource IDs are 1 to 63 characters of a-z, 0-9 and hyphen, start
# with a letter and do not end with a hyphen (concepts page, read 2026-12-05).
MODEL_PATH_PATTERN = (
    r"accounts/[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?/models/[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
)
_MODEL_PATH = re.compile(MODEL_PATH_PATTERN)


_TRANSPORT_FAILURE_MESSAGES = {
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


class FireworksHttpTransportError(RuntimeError):
    """A fixed, content-safe provider transport failure."""

    __slots__ = ("failure_code",)

    def __init__(self, value: object) -> None:
        known = type(value) is str and value in _TRANSPORT_FAILURE_MESSAGES
        failure_code = value if known else "provider_failed"
        self.failure_code = failure_code
        super().__init__(_TRANSPORT_FAILURE_MESSAGES[failure_code])


@dataclass(frozen=True, slots=True)
class FireworksHttpResponse:
    """A 2xx body, and whether its framing proved where the body ended."""

    body: bytes
    # False when only the connection's close ended the body. A cut body looks
    # the same, so one that does not decode is reported as transport_failed.
    end_proven: bool


class _TransportSpawnTimeout(Exception):
    pass


class _TransportSpawnFailure(Exception):
    pass


class _TransportProcessAcquisition:
    """Atomically publish one timely process or reap one abandoned late child."""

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
            name="branespace-fireworks-http-process-acquisition",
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
            raise _TransportSpawnTimeout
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


_TRANSPORT_ERRORS = {
    _HTTP_TRANSPORT_TIMEOUT: "timeout",
    _HTTP_TRANSPORT_HTTP_FAILURE: "provider_failed",
    _HTTP_TRANSPORT_REQUEST_REJECTED: "request_rejected",
    _HTTP_TRANSPORT_AUTHENTICATION_FAILED: "authentication_failed",
    _HTTP_TRANSPORT_ACCESS_DENIED: "access_denied",
    _HTTP_TRANSPORT_RESOURCE_UNAVAILABLE: "resource_unavailable",
    _HTTP_TRANSPORT_RATE_OR_QUOTA_LIMITED: "rate_or_quota_limited",
    _HTTP_TRANSPORT_PROVIDER_UNAVAILABLE: "provider_unavailable",
    _HTTP_TRANSPORT_NETWORK_FAILURE: "transport_failed",
    _HTTP_TRANSPORT_BODY_INVALID: "provider_failed",
    _HTTP_TRANSPORT_BODY_OVERSIZED: "provider_failed",
}


def run_fireworks_http_transport_process(
    request: urllib.request.Request,
    *,
    timeout: int | float,
    max_response_bytes: int = HTTP_DEFAULT_MAX_RESPONSE_BYTES,
) -> FireworksHttpResponse:
    """Run one request in an owned process bounded by one absolute deadline."""

    timeout_seconds = _validated_timeout(timeout)
    deadline = monotonic() + timeout_seconds
    input_frame = _input_frame(
        request,
        timeout_seconds=timeout_seconds,
        max_response_bytes=max_response_bytes,
    )
    try:
        custody_read_fd, custody_write_fd = os.pipe()
    except OSError as exc:
        raise FireworksHttpTransportError("transport_failed") from exc
    acquisition = _TransportProcessAcquisition(custody_read_fd=custody_read_fd)
    try:
        try:
            acquisition.start()
            process = acquisition.acquire_until(deadline=deadline)
        except _TransportSpawnTimeout as exc:
            raise FireworksHttpTransportError("timeout") from exc
        except (OSError, _TransportSpawnFailure, RuntimeError) as exc:
            raise FireworksHttpTransportError("transport_failed") from exc
        except BaseException:
            cleanup_process = acquisition.abandon()
            if cleanup_process is not None:
                _kill_and_reap(cleanup_process)
            raise

        try:
            remaining = deadline - monotonic()
            if remaining <= 0.0:
                raise subprocess.TimeoutExpired(process.args, timeout_seconds)
            output, _ = process.communicate(input=input_frame, timeout=remaining)
            if monotonic() >= deadline:
                raise subprocess.TimeoutExpired(process.args, timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            _kill_and_reap(process)
            raise FireworksHttpTransportError("timeout") from exc
        except BaseException:
            _kill_and_reap(process)
            raise

        if process.returncode != 0:
            raise FireworksHttpTransportError("transport_failed")
        return _parse_output(output, max_response_bytes=max_response_bytes)
    finally:
        _close_fd(custody_write_fd)


def _spawn_transport_process(custody_read_fd: int) -> subprocess.Popen[bytes]:
    custody_token = custody_read_fd
    windows_handle = None
    options = {"pass_fds": (custody_read_fd,)}
    if os.name == "nt":
        import msvcrt

        windows_handle = msvcrt.get_osfhandle(custody_read_fd)
        startup = subprocess.STARTUPINFO()
        startup.lpAttributeList = {"handle_list": [windows_handle]}
        options = {"startupinfo": startup}
        custody_token = windows_handle
    process = None
    try:
        if windows_handle is not None:
            # Only the acquisition thread owns this read end. The parent-only
            # write end stays noninheritable, preserving EOF on parent death.
            os.set_handle_inheritable(windows_handle, True)
        process = subprocess.Popen(
            (
                sys.executable,
                "-I",
                "-B",
                "-c",
                _HTTP_TRANSPORT_CHILD_PROGRAM,
                str(custody_token),
            ),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            shell=False,
            close_fds=True,
            **options,
        )
        return process
    finally:
        if windows_handle is not None:
            try:
                os.set_handle_inheritable(windows_handle, False)
            except BaseException:
                # A failed reset must not lose custody of an already born child.
                if process is not None:
                    _kill_and_reap(process)
                raise


def _validated_timeout(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise FireworksHttpTransportError("timeout")
    return float(value)


def _input_frame(
    request: urllib.request.Request,
    *,
    timeout_seconds: float,
    max_response_bytes: int,
) -> bytes:
    if not isinstance(request, urllib.request.Request):
        raise FireworksHttpTransportError("transport_failed")
    body = request.data
    method = request.get_method()
    _require_fireworks_request(request.full_url, method)
    if method == "POST":
        if type(body) is not bytes:
            raise FireworksHttpTransportError("transport_failed")
    elif body is not None:
        raise FireworksHttpTransportError("transport_failed")
    if (
        type(max_response_bytes) is not int
        or not 1 <= max_response_bytes <= HTTP_MAX_RESPONSE_BYTES
    ):
        raise FireworksHttpTransportError("transport_failed")
    headers = dict(request.header_items())
    if any(type(name) is not str or type(value) is not str for name, value in headers.items()):
        raise FireworksHttpTransportError("transport_failed")
    payload = json.dumps(
        {
            "schema_version": 1,
            "method": method,
            "url": request.full_url,
            "headers": headers,
            "body_present": body is not None,
            "body_base64": base64.b64encode(body or b"").decode("ascii"),
            "timeout_seconds": timeout_seconds,
            "max_response_bytes": max_response_bytes,
        },
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    if len(payload) > _HTTP_TRANSPORT_MAX_INPUT_BYTES:
        raise FireworksHttpTransportError("transport_failed")
    return _HTTP_TRANSPORT_INPUT_LENGTH.pack(len(payload)) + payload


def _require_fireworks_request(url: object, method: object) -> None:
    if type(url) is not str or type(method) is not str:
        raise FireworksHttpTransportError("transport_failed")
    if method == "POST" and url in _POST_URLS:
        return
    if method == "GET" and (
        url in _GET_URLS
        or (
            url.startswith(_MODEL_URL_PREFIX)
            and _MODEL_PATH.fullmatch(url[len(_MODEL_URL_PREFIX) :]) is not None
        )
    ):
        return
    raise FireworksHttpTransportError("transport_failed")


def _parse_output(output: object, *, max_response_bytes: int) -> FireworksHttpResponse:
    if type(output) is not bytes or len(output) < _HTTP_TRANSPORT_FRAME_HEADER.size:
        raise FireworksHttpTransportError("provider_failed")
    status, end, body_length = _HTTP_TRANSPORT_FRAME_HEADER.unpack_from(output)
    body = output[_HTTP_TRANSPORT_FRAME_HEADER.size :]
    if (
        body_length != len(body)
        or body_length > max_response_bytes
        or body_length > HTTP_MAX_RESPONSE_BYTES
    ):
        raise FireworksHttpTransportError("provider_failed")
    if status == _HTTP_TRANSPORT_SUCCESS:
        if end not in (_HTTP_TRANSPORT_END_PROVEN, _HTTP_TRANSPORT_END_AT_CLOSE):
            raise FireworksHttpTransportError("provider_failed")
        return FireworksHttpResponse(body=body, end_proven=end == _HTTP_TRANSPORT_END_PROVEN)
    if body or end != _HTTP_TRANSPORT_NO_BODY:
        raise FireworksHttpTransportError("provider_failed")
    try:
        failure_code = _TRANSPORT_ERRORS[status]
    except KeyError:
        raise FireworksHttpTransportError("provider_failed") from None
    raise FireworksHttpTransportError(failure_code)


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


# The child executes only this already-loaded, verified source constant. Request
# data and credentials travel exclusively through the framed stdin pipe.
_HTTP_TRANSPORT_CHILD_PROGRAM = r"""
import base64
import http.client
import json
import math
import os
import re
import struct
import sys
import threading
import urllib.error
import urllib.request

FRAME_HEADER = struct.Struct(">ccQ")
INPUT_LENGTH = struct.Struct(">Q")
MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
READ_CHUNK_BYTES = 64 * 1024
SUCCESS = b"S"
TIMEOUT = b"T"
HTTP_FAILURE = b"H"
REQUEST_REJECTED = b"R"
AUTHENTICATION_FAILED = b"A"
ACCESS_DENIED = b"D"
RESOURCE_UNAVAILABLE = b"U"
RATE_OR_QUOTA_LIMITED = b"Q"
PROVIDER_UNAVAILABLE = b"V"
NETWORK_FAILURE = b"N"
BODY_INVALID = b"B"
BODY_OVERSIZED = b"L"
END_PROVEN = b"P"
END_AT_CLOSE = b"C"
NO_BODY = b"-"
POST_URLS = frozenset(("https://api.fireworks.ai/inference/v1/chat/completions",))
GET_URLS = frozenset(
    (
        "https://api.fireworks.ai/v1/accounts/fireworks/models"
        "?filter=supports_serverless%3Dtrue&pageSize=200",
    )
)
MODEL_URL_PREFIX = "https://api.fireworks.ai/v1/"
MODEL_PATH = re.compile(
    r"accounts/[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?/models/[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
)

class RedirectRejected(Exception):
    pass

class RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        file_pointer.close()
        raise RedirectRejected

class BodyInvalid(Exception):
    pass

class BodyOversized(Exception):
    pass

def require_request(url, method):
    if type(url) is not str or type(method) is not str:
        raise ValueError
    if method == "POST" and url in POST_URLS:
        return
    if method == "GET" and (
        url in GET_URLS
        or (
            url.startswith(MODEL_URL_PREFIX)
            and MODEL_PATH.fullmatch(url[len(MODEL_URL_PREFIX):]) is not None
        )
    ):
        return
    raise ValueError

def http_failure_status(value):
    # Fireworks' inference error-code page and the chat OpenAPI's 422, read 2026-12-05.
    # 524 is not on that page: it is a CDN origin timeout after which the request
    # may have run, so it is the uncertain timeout, as in the sibling providers.
    if type(value) is not int:
        return HTTP_FAILURE
    if value in (400, 405, 413, 422):
        return REQUEST_REJECTED
    if value == 401:
        return AUTHENTICATION_FAILED
    if value in (403, 412):
        return ACCESS_DENIED
    if value == 404:
        return RESOURCE_UNAVAILABLE
    if value in (402, 429):
        return RATE_OR_QUOTA_LIMITED
    if value in (408, 504, 524):
        return TIMEOUT
    if 500 <= value <= 599:
        return PROVIDER_UNAVAILABLE
    return HTTP_FAILURE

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
        "schema_version", "method", "url", "headers", "body_present",
        "body_base64", "timeout_seconds", "max_response_bytes",
    }
    if type(payload) is not dict or set(payload) != fields or payload["schema_version"] != 1:
        raise ValueError
    require_request(payload["url"], payload["method"])
    if type(payload["headers"]) is not dict or any(
        type(name) is not str or type(value) is not str
        for name, value in payload["headers"].items()
    ):
        raise ValueError
    if type(payload["body_present"]) is not bool or type(payload["body_base64"]) is not str:
        raise ValueError
    if payload["body_present"] != (payload["method"] == "POST"):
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

def perform(payload):
    try:
        body = base64.b64decode(payload["body_base64"], validate=True)
        if not payload["body_present"] and body:
            raise ValueError
        request = urllib.request.Request(
            payload["url"],
            data=body if payload["body_present"] else None,
            headers=payload["headers"],
            method=payload["method"],
        )
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            RejectRedirects(),
        )
        with opener.open(request, timeout=payload["timeout_seconds"]) as response:
            end, answer = read_body(response, payload["max_response_bytes"])
            return SUCCESS, end, answer
    except TimeoutError:
        return TIMEOUT, NO_BODY, b""
    except urllib.error.HTTPError as error:
        try:
            return http_failure_status(error.code), NO_BODY, b""
        finally:
            error.close()
    except urllib.error.URLError as error:
        status = TIMEOUT if isinstance(error.reason, TimeoutError) else NETWORK_FAILURE
        return status, NO_BODY, b""
    except RedirectRejected:
        return NETWORK_FAILURE, NO_BODY, b""
    except BodyInvalid:
        return BODY_INVALID, NO_BODY, b""
    except BodyOversized:
        return BODY_OVERSIZED, NO_BODY, b""
    except (http.client.HTTPException, OSError, ValueError):
        # A body cut short of its declared length or its chunked framing
        # raises IncompleteRead here: the request may have run.
        return NETWORK_FAILURE, NO_BODY, b""

def main():
    if len(sys.argv) != 2:
        return 2
    try:
        custody_fd = custody_descriptor(sys.argv[1])
        threading.Thread(target=custody_monitor, args=(custody_fd,), daemon=True).start()
        status, end, body = perform(read_input())
    except BaseException:
        status, end, body = NETWORK_FAILURE, NO_BODY, b""
    try:
        write_frame(status, end, body)
    except BaseException:
        return 1
    return 0

raise SystemExit(main())
"""


__all__ = (
    "FireworksHttpResponse",
    "FireworksHttpTransportError",
    "HTTP_DEFAULT_MAX_RESPONSE_BYTES",
    "HTTP_MAX_RESPONSE_BYTES",
    "MODEL_PATH_PATTERN",
    "run_fireworks_http_transport_process",
)
