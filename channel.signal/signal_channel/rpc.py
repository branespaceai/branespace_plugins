"""Bounded stdio JSON-RPC client for signal-cli. Construction is inert; open starts it."""

from __future__ import annotations

import os
import queue
import threading
import time
from dataclasses import dataclass, field

from .framing import MAX_FRAME_BYTES, decode_frame, encode_request
from .stdio_transport import LineTransport

# JSON-RPC's own refusals: the request was never executed.
PROTOCOL_REFUSALS = frozenset((-32700, -32600, -32601, -32602))


class RpcUnavailable(RuntimeError):
    """A content-free transport error; never implies an effect was not sent."""


class RpcError(RuntimeError):
    """signal-cli's numeric error code for one request; its message is never kept."""

    def __init__(self, code: int):
        super().__init__(f"signal_cli_error_{code}")
        self.code = code


@dataclass
class _Pending:
    ready: threading.Event = field(default_factory=threading.Event)
    result: object = None
    error: str | None = None
    refusal: int | None = None


class RpcClient:
    def __init__(
        self,
        argv: tuple[str, ...],
        *,
        cwd: str,
        env: dict[str, str],
        notifications: frozenset[str],
        keep=None,
        notification_limit: int = 128,
    ):
        if not argv or any(type(x) is not str or not x or "\0" in x for x in argv):
            raise ValueError("invalid_helper_command")
        if type(cwd) is not str or not os.path.isabs(cwd):
            raise ValueError("invalid_helper_directory")
        if type(env) is not dict or any(
            type(k) is not str or type(v) is not str or "\0" in k + v for k, v in env.items()
        ):
            raise ValueError("invalid_helper_environment")
        if type(notification_limit) is not int or not 1 <= notification_limit <= 256:
            raise ValueError("invalid_notification_limit")
        if keep is not None and not callable(keep):
            raise ValueError("invalid_notification_filter")
        self._transport = LineTransport(
            argv,
            cwd=cwd,
            env=env,
            max_line=MAX_FRAME_BYTES,
            on_line=self._on_line,
            on_lost=self._lost,
            name="signal-rpc",
        )
        self._methods = frozenset(notifications)
        self._keep = keep
        self._notifications = queue.Queue(maxsize=notification_limit)
        self._guard = threading.RLock()
        self._writes = threading.Lock()
        self._pending: dict[int, _Pending] = {}
        self._next_id = 1
        self._started = False
        self._failure = None
        self._opened = False

    def open(self) -> None:
        with self._guard:
            if self._opened or self._failure:
                raise RpcUnavailable("helper_not_restartable")
            self._opened = True
            try:
                self._transport.start()
                self._started = True
            except OSError:
                self._fail("helper_start_failed")
                raise RpcUnavailable("helper_start_failed") from None

    def call(self, method: str, params: dict, *, timeout: float = 10.0):
        # finishLink waits for the phone to scan, so a call may take minutes.
        if type(timeout) not in (int, float) or not 0 < timeout <= 240:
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
            if pending.refusal is not None:
                raise RpcError(pending.refusal)
            if pending.error:
                raise RpcUnavailable(pending.error)
            if not pending.ready.is_set():
                raise RpcUnavailable("helper_timeout")
            return pending.result
        finally:
            with self._guard:
                self._pending.pop(request_id, None)

    def poll(self, *, timeout: float = 0.0):
        """Return one queued (method, params) notification, draining before failure."""
        if type(timeout) not in (float, int) or not 0 <= timeout <= 1:
            raise ValueError("invalid_poll_timeout")
        try:
            return self._notifications.get_nowait()
        except queue.Empty:
            pass
        with self._guard:
            self._require_open()
        try:
            return self._notifications.get(timeout=timeout)
        except queue.Empty:
            pass
        with self._guard:
            self._require_open()
        return None

    def _write(self, raw: bytes, deadline: float) -> None:
        if not self._writes.acquire(timeout=max(0, deadline - time.monotonic())):
            self._fail("helper_write_timeout")
            raise RpcUnavailable("helper_write_timeout")
        try:
            with self._guard:
                self._require_open()
            self._transport.send(raw, deadline)
        except OSError, ValueError, TimeoutError:
            self._fail("helper_write_failed")
            raise RpcUnavailable("helper_write_failed") from None
        finally:
            self._writes.release()

    def _on_line(self, raw: bytes) -> None:
        with self._guard:
            if self._failure:
                return
        # ValueError, UnicodeError or RecursionError here is protocol loss.
        self._accept(decode_frame(raw))

    def _lost(self) -> None:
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
                    error = packet["error"]
                    code = error.get("code") if type(error) is dict else None
                    if type(code) is int and -(2**31) <= code < 2**31:
                        pending.refusal = code
                    else:
                        pending.error = "helper_request_failed"
                else:
                    raise ValueError
                pending.ready.set()
            elif set(packet) == {"jsonrpc", "method", "params"}:
                if type(packet["method"]) is not str or type(packet["params"]) is not dict:
                    raise ValueError
                if packet["method"] not in self._methods:
                    return  # signal-cli's other notifications carry nothing admissible.
                if self._keep is not None and self._keep(packet["params"]) is not True:
                    return  # Dropped before the bounded queue, so it cannot fill it.
                try:
                    self._notifications.put_nowait((packet["method"], packet["params"]))
                except queue.Full:
                    self._fail("helper_notification_overflow")
            else:
                raise ValueError

    def _require_open(self):
        if self._failure or not self._started:
            raise RpcUnavailable(self._failure or "helper_not_started")

    def _fail(self, code: str) -> None:
        with self._guard:
            if self._failure is None:
                self._failure = code
            for pending in self._pending.values():
                if not pending.ready.is_set():
                    pending.error = self._failure
                    pending.ready.set()
            self._transport.terminate()

    def close(self, *, grace: float = 5.0) -> None:
        """End signal-cli, first letting it save its account state after EOF."""
        with self._guard:
            if self._failure is None:
                self._failure = "helper_stopped"
            for pending in self._pending.values():
                if not pending.ready.is_set():
                    pending.error = self._failure
                    pending.ready.set()
        self._transport.close(grace=grace)
