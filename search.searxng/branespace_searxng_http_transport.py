"""Absolute-deadline HTTP custody for the first-party SearXNG search provider."""

from __future__ import annotations

import base64
import ipaddress
import json
import math
import os
import struct
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
from contextlib import suppress
from time import monotonic

HTTP_MAX_RESPONSE_BYTES = 1024 * 1024
_FRAME_HEADER = struct.Struct(">cQ")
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
# Parent and child admit the same destinations: plain HTTP only to literal
# loopback, HTTPS elsewhere, and always the instance's /search endpoint.
_LOOPBACK_HOSTS = ("127.0.0.1", "::1")
_HOST_CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789.-"
_PATH_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~-/"
_REJECTED_URL_CHARACTERS = "?#%@\\"
_SEARCH_PATH_SUFFIX = "/search"
_MAX_URL_CHARACTERS = 4096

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
}


class SearxngHttpTransportError(RuntimeError):
    """A fixed, content-safe SearXNG transport failure."""

    __slots__ = ("failure_code",)

    def __init__(self, value: object) -> None:
        failure_code = (
            value if type(value) is str and value in _FAILURE_MESSAGES else "provider_failed"
        )
        self.failure_code = failure_code
        super().__init__(_FAILURE_MESSAGES[failure_code])


class _TransportSpawnTimeout(Exception):
    pass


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
            name="branespace-searxng-http-process-acquisition",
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


def run_searxng_http_transport_process(
    request: urllib.request.Request,
    *,
    timeout: int | float,
    max_response_bytes: int = HTTP_MAX_RESPONSE_BYTES,
) -> bytes:
    """Run one admitted SearXNG request under one parent-owned absolute deadline."""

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
        raise SearxngHttpTransportError("transport_failed") from exc
    acquisition = _TransportProcessAcquisition(custody_read_fd=custody_read_fd)
    try:
        try:
            acquisition.start()
            process = acquisition.acquire_until(deadline=deadline)
        except _TransportSpawnTimeout as exc:
            raise SearxngHttpTransportError("timeout") from exc
        except (OSError, _TransportSpawnFailure, RuntimeError) as exc:
            raise SearxngHttpTransportError("transport_failed") from exc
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
            raise SearxngHttpTransportError("timeout") from exc
        except BaseException:
            _kill_and_reap(process)
            raise

        if process.returncode != 0:
            raise SearxngHttpTransportError("transport_failed")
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
        raise SearxngHttpTransportError("timeout")
    return float(value)


def _require_searxng_url(value: object) -> None:
    if (
        type(value) is not str
        or not 1 <= len(value) <= _MAX_URL_CHARACTERS
        or any(not 33 <= ord(character) <= 126 for character in value)
        or any(character in _REJECTED_URL_CHARACTERS for character in value)
    ):
        raise SearxngHttpTransportError("transport_failed")
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
        host = parsed.hostname or ""
        if ":" in host:
            ipaddress.IPv6Address(host)
    except ValueError:
        raise SearxngHttpTransportError("transport_failed") from None
    if (
        parsed.scheme not in ("http", "https")
        or not host
        or ("[" in parsed.netloc) != (":" in host)
        or (parsed.scheme == "http" and host not in _LOOPBACK_HOSTS)
        or (":" not in host and (not set(host) <= set(_HOST_CHARACTERS) or "" in host.split(".")))
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (port is not None and not 1 <= port <= 65535)
        or not parsed.path.endswith(_SEARCH_PATH_SUFFIX)
        or not set(parsed.path) <= set(_PATH_CHARACTERS)
        or any(segment in ("", ".", "..") for segment in parsed.path.split("/")[1:])
    ):
        raise SearxngHttpTransportError("transport_failed")


def _input_frame(
    request: urllib.request.Request,
    *,
    timeout_seconds: float,
    max_response_bytes: int,
) -> bytes:
    _require_searxng_url(request.full_url)
    if request.get_method() != "POST":
        raise SearxngHttpTransportError("transport_failed")
    body = request.data
    if type(body) is not bytes:
        raise SearxngHttpTransportError("transport_failed")
    if (
        type(max_response_bytes) is not int
        or not 1 <= max_response_bytes <= HTTP_MAX_RESPONSE_BYTES
    ):
        raise SearxngHttpTransportError("transport_failed")
    headers = dict(request.header_items())
    if any(type(name) is not str or type(value) is not str for name, value in headers.items()):
        raise SearxngHttpTransportError("transport_failed")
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
        raise SearxngHttpTransportError("transport_failed")
    return _INPUT_LENGTH.pack(len(payload)) + payload


def _parse_output(output: object, *, max_response_bytes: int) -> bytes:
    if type(output) is not bytes or len(output) < _FRAME_HEADER.size:
        raise SearxngHttpTransportError("provider_failed")
    status, body_length = _FRAME_HEADER.unpack_from(output)
    body = output[_FRAME_HEADER.size :]
    if body_length != len(body) or body_length > max_response_bytes:
        raise SearxngHttpTransportError("provider_failed")
    if status == _SUCCESS:
        return body
    if body:
        raise SearxngHttpTransportError("provider_failed")
    try:
        failure_code = _TRANSPORT_ERRORS[status]
    except KeyError:
        raise SearxngHttpTransportError("provider_failed") from None
    raise SearxngHttpTransportError(failure_code)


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


# The child executes only this already-loaded source constant. Request data
# travels exclusively through the framed stdin pipe, never in arguments.
_HTTP_TRANSPORT_CHILD_PROGRAM = r"""
import base64
import http.client
import ipaddress
import json
import math
import os
import struct
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

FRAME_HEADER = struct.Struct(">cQ")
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
LOOPBACK_HOSTS = __LOOPBACK_HOSTS__
HOST_CHARACTERS = __HOST_CHARACTERS__
PATH_CHARACTERS = __PATH_CHARACTERS__
REJECTED_URL_CHARACTERS = __REJECTED_URL_CHARACTERS__
SEARCH_PATH_SUFFIX = __SEARCH_PATH_SUFFIX__
MAX_URL_CHARACTERS = __MAX_URL_CHARACTERS__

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

def require_url(value):
    if (
        type(value) is not str
        or not 1 <= len(value) <= MAX_URL_CHARACTERS
        or any(not 33 <= ord(character) <= 126 for character in value)
        or any(character in REJECTED_URL_CHARACTERS for character in value)
    ):
        raise ValueError
    parsed = urllib.parse.urlsplit(value)
    port = parsed.port
    host = parsed.hostname or ""
    if ":" in host:
        ipaddress.IPv6Address(host)
    if (
        parsed.scheme not in ("http", "https")
        or not host
        or ("[" in parsed.netloc) != (":" in host)
        or (parsed.scheme == "http" and host not in LOOPBACK_HOSTS)
        or (":" not in host and (not set(host) <= set(HOST_CHARACTERS) or "" in host.split(".")))
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (port is not None and not 1 <= port <= 65535)
        or not parsed.path.endswith(SEARCH_PATH_SUFFIX)
        or not set(parsed.path) <= set(PATH_CHARACTERS)
        or any(segment in ("", ".", "..") for segment in parsed.path.split("/")[1:])
    ):
        raise ValueError

def http_failure_status(value):
    if type(value) is not int:
        return NETWORK_FAILURE
    if value in (400, 409, 422):
        return REQUEST_REJECTED
    if value == 401:
        return AUTHENTICATION_FAILED
    if value == 403:
        return ACCESS_DENIED
    if value == 404:
        return RESOURCE_UNAVAILABLE
    if value == 429:
        return RATE_OR_QUOTA_LIMITED
    if value in (408, 504):
        return TIMEOUT
    if 500 <= value <= 599:
        return PROVIDER_UNAVAILABLE
    return NETWORK_FAILURE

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
    if payload["method"] != "POST":
        raise ValueError
    require_url(payload["url"])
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

def write_frame(status, body):
    sys.stdout.buffer.write(FRAME_HEADER.pack(status, len(body)) + body)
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
            return b"".join(chunks)
        total_bytes += len(chunk)
        if total_bytes > max_response_bytes:
            raise BodyOversized
        chunks.append(chunk)

def perform(payload):
    try:
        body = base64.b64decode(payload["body_base64"], validate=True)
        request = urllib.request.Request(
            payload["url"],
            data=body,
            headers=payload["headers"],
            method="POST",
        )
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            RejectRedirects(),
        )
        with opener.open(request, timeout=payload["timeout_seconds"]) as response:
            return SUCCESS, read_body(response, payload["max_response_bytes"])
    except TimeoutError:
        return TIMEOUT, b""
    except urllib.error.HTTPError as error:
        status = http_failure_status(error.code)
        error.close()
        return status, b""
    except urllib.error.URLError as error:
        return (TIMEOUT if isinstance(error.reason, TimeoutError) else NETWORK_FAILURE), b""
    except RedirectRejected:
        return NETWORK_FAILURE, b""
    except BodyInvalid:
        return BODY_INVALID, b""
    except BodyOversized:
        return BODY_OVERSIZED, b""
    except (http.client.HTTPException, OSError, ValueError):
        return NETWORK_FAILURE, b""

def main():
    if len(sys.argv) != 2:
        return 2
    try:
        custody_fd = custody_descriptor(sys.argv[1])
        threading.Thread(target=custody_monitor, args=(custody_fd,), daemon=True).start()
        status, body = perform(read_input())
    except BaseException:
        status, body = NETWORK_FAILURE, b""
    try:
        write_frame(status, body)
    except BaseException:
        return 1
    return 0

raise SystemExit(main())
"""
for _placeholder, _value in (
    ("__LOOPBACK_HOSTS__", _LOOPBACK_HOSTS),
    ("__HOST_CHARACTERS__", _HOST_CHARACTERS),
    ("__PATH_CHARACTERS__", _PATH_CHARACTERS),
    ("__REJECTED_URL_CHARACTERS__", _REJECTED_URL_CHARACTERS),
    ("__SEARCH_PATH_SUFFIX__", _SEARCH_PATH_SUFFIX),
    ("__MAX_URL_CHARACTERS__", _MAX_URL_CHARACTERS),
):
    _HTTP_TRANSPORT_CHILD_PROGRAM = _HTTP_TRANSPORT_CHILD_PROGRAM.replace(
        _placeholder, repr(_value)
    )
del _placeholder, _value


__all__ = (
    "HTTP_MAX_RESPONSE_BYTES",
    "SearxngHttpTransportError",
    "run_searxng_http_transport_process",
)
