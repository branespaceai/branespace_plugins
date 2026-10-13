"""Bounded stdio client. Construction is inert; only explicit open starts imsg."""

from __future__ import annotations

import os
import queue
import selectors
import subprocess
import threading
import time
from dataclasses import dataclass, field

from .framing import MAX_FRAME_BYTES, decode_frame, encode_request


class RpcUnavailable(RuntimeError):
    """A content-free transport error; never implies an effect was not sent."""


@dataclass
class _Pending:
    ready: threading.Event = field(default_factory=threading.Event)
    result: object = None
    error: str | None = None


class RpcClient:
    def __init__(self, argv: tuple[str, ...], *, notification_limit: int = 128):
        if not argv or any(type(x) is not str or not x or "\0" in x for x in argv):
            raise ValueError("invalid_helper_command")
        if type(notification_limit) is not int or not 1 <= notification_limit <= 256:
            raise ValueError("invalid_notification_limit")
        self._argv = argv
        self._notifications = queue.Queue(maxsize=notification_limit)
        self._guard = threading.RLock()
        self._writes = threading.Lock()
        self._pending: dict[int, _Pending] = {}
        self._next_id = 1
        self._process = None
        self._reader = None
        self._failure = None
        self._opened = False

    def open(self) -> None:
        with self._guard:
            if self._opened or self._failure:
                raise RpcUnavailable("helper_not_restartable")
            self._opened = True
            try:
                process = subprocess.Popen(
                    self._argv,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                    start_new_session=True,
                    close_fds=True,
                )
                self._process = process
                for stream in (process.stdin, process.stdout, process.stderr):
                    os.set_blocking(stream.fileno(), False)
                self._reader = threading.Thread(
                    target=self._read,
                    name="imessage-rpc",
                    daemon=True,
                )
                self._reader.start()
            except OSError:
                self._fail("helper_start_failed")
                raise RpcUnavailable("helper_start_failed") from None

    def call(self, method: str, params: dict, *, timeout: float = 10.0):
        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            raise ValueError("invalid_deadline")
        deadline = time.monotonic() + timeout
        with self._guard:
            self._require_open()
            if len(self._pending) >= 16:
                raise RpcUnavailable("helper_request_capacity")
            request_id = self._next_id
            raw = encode_request(request_id, method, params)
            self._next_id += 1
            pending = _Pending()
            self._pending[request_id] = pending
        try:
            self._write(raw, deadline)
            if not pending.ready.wait(max(0, deadline - time.monotonic())):
                self._fail("helper_timeout")
            if pending.error:
                raise RpcUnavailable(pending.error)
            if not pending.ready.is_set():
                raise RpcUnavailable("helper_timeout")
            return pending.result
        finally:
            with self._guard:
                self._pending.pop(request_id, None)

    def poll(self, *, timeout: float = 0.0):
        if type(timeout) not in (float, int) or not 0 <= timeout <= 1:
            raise ValueError("invalid_poll_timeout")
        with self._guard:
            self._require_open()
        try:
            packet = self._notifications.get(timeout=timeout)
        except queue.Empty:
            packet = None
        with self._guard:
            self._require_open()
        return packet

    def _write(self, raw: bytes, deadline: float) -> None:
        if not self._writes.acquire(timeout=max(0, deadline - time.monotonic())):
            self._fail("helper_write_timeout")
            raise RpcUnavailable("helper_write_timeout")
        try:
            with self._guard:
                self._require_open()
                fd = self._process.stdin.fileno()
            with selectors.DefaultSelector() as selector:
                selector.register(fd, selectors.EVENT_WRITE)
                view = memoryview(raw)
                while view:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise TimeoutError
                    try:
                        count = os.write(fd, view)
                    except BlockingIOError:
                        continue
                    if count <= 0:
                        raise OSError
                    view = view[count:]
        except OSError, ValueError, TimeoutError:
            self._fail("helper_write_failed")
            raise RpcUnavailable("helper_write_failed") from None
        finally:
            self._writes.release()

    def _read(self) -> None:
        buffer = bytearray()
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(self._process.stdout, selectors.EVENT_READ, "out")
                selector.register(self._process.stderr, selectors.EVENT_READ, "err")
                while True:
                    with self._guard:
                        if self._failure:
                            return
                    for key, _ in selector.select(0.1):
                        try:
                            part = os.read(key.fd, 16_384)
                        except BlockingIOError:
                            continue
                        if not part:
                            if key.data == "out":
                                raise RpcUnavailable("helper_closed")
                            selector.unregister(key.fileobj)
                            continue
                        if key.data == "err":
                            # Drain bytes without logging, decoding, or accumulating them.
                            continue
                        buffer.extend(part)
                        while True:
                            end = buffer.find(b"\n")
                            if end < 0:
                                if len(buffer) >= MAX_FRAME_BYTES:
                                    raise ValueError
                                break
                            if end + 1 > MAX_FRAME_BYTES:
                                raise ValueError
                            raw = bytes(buffer[: end + 1])
                            del buffer[: end + 1]
                            self._accept(decode_frame(raw))
        except OSError, ValueError, UnicodeError, RpcUnavailable:
            self._fail("helper_protocol_lost")

    def _accept(self, packet: dict) -> None:
        with self._guard:
            if self._failure:
                return
            if "id" in packet:
                request_id = packet["id"]
                if type(request_id) is not int or request_id not in self._pending:
                    raise ValueError
                pending = self._pending[request_id]
                if pending.ready.is_set():
                    raise ValueError
                if set(packet) == {"jsonrpc", "id", "result"}:
                    pending.result = packet["result"]
                elif set(packet) == {"jsonrpc", "id", "error"}:
                    pending.error = "helper_request_failed"
                else:
                    raise ValueError
                pending.ready.set()
            elif set(packet) == {"jsonrpc", "method", "params"}:
                if packet["method"] not in ("message", "watch.overflow"):
                    raise ValueError
                if type(packet["params"]) is not dict:
                    raise ValueError
                if packet["method"] == "watch.overflow":
                    self._fail("helper_subscription_overflow")
                    return
                try:
                    self._notifications.put_nowait(packet)
                except queue.Full:
                    self._fail("helper_notification_overflow")
            else:
                raise ValueError

    def _require_open(self):
        if self._failure or self._process is None:
            raise RpcUnavailable(self._failure or "helper_not_started")

    def _fail(self, code: str) -> None:
        with self._guard:
            if self._failure is None:
                self._failure = code
            for pending in self._pending.values():
                if not pending.ready.is_set():
                    pending.error = self._failure
                    pending.ready.set()
            process = self._process
            if process is not None and process.poll() is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass

    def close(self) -> None:
        self._fail("helper_stopped")
        process = self._process
        if process is not None:
            try:
                process.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                process.wait(timeout=0.5)
            if self._reader and self._reader is not threading.current_thread():
                self._reader.join(timeout=0.5)
            for stream in (process.stdin, process.stdout, process.stderr):
                stream.close()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()
