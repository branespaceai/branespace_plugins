from __future__ import annotations

import os
import select
import socket
import ssl
import struct
import threading
from contextlib import suppress
from pathlib import Path

# SO_LINGER on with a zero timeout: closing the socket sends RST, not FIN.
_LINGER_RESET = struct.pack("HH" if os.name == "nt" else "ii", 1, 0)


class RawHTTPStallServer:
    """One-request loopback peer that stalls, resets or sends raw replies after the request.

    With a certificate it speaks TLS, and after its replies it drops the TCP
    connection without TLS's close_notify alert: a ragged close.
    """

    def __init__(
        self,
        *,
        reset_after_request: bool = False,
        replies: tuple[bytes, ...] = (),
        certificate: tuple[Path, Path] | None = None,
    ) -> None:
        self._reset_after_request = reset_after_request
        self._replies = replies
        self._tls: ssl.SSLContext | None = None
        if certificate is not None:
            self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self._tls.load_cert_chain(*certificate)
        self.request_received = threading.Event()
        self.peer_disconnected = threading.Event()
        self._completed = threading.Event()
        self._stop = threading.Event()
        self._errors: list[BaseException] = []
        self._listener: socket.socket | None = None
        self._connection: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._port: int | None = None

    def __enter__(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(0.1)
        except BaseException:
            listener.close()
            raise
        self._listener = listener
        self._port = int(listener.getsockname()[1])
        self._thread = threading.Thread(
            target=self._serve_one,
            name="raw-perplexity-http-stall",
            daemon=True,
        )
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        self.close()
        return False

    def url(self, path: str = "/search") -> str:
        if self._port is None or not path.startswith("/"):
            raise AssertionError("raw HTTP stall server is not running")
        scheme = "http" if self._tls is None else "https"
        return f"{scheme}://127.0.0.1:{self._port}{path}"

    def wait_for_request(self, timeout_seconds: float = 2.0) -> bool:
        return self.request_received.wait(timeout_seconds)

    def wait_for_peer_disconnect(self, timeout_seconds: float = 2.0) -> bool:
        return self.peer_disconnected.wait(timeout_seconds)

    def assert_clean(self) -> None:
        if self._errors:
            raise AssertionError("raw HTTP stall peer failed") from self._errors[0]
        if not self._completed.is_set():
            raise AssertionError("raw HTTP stall peer did not stop")

    def close(self) -> None:
        self._stop.set()
        connection = self._connection
        if connection is not None:
            with suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)
            with suppress(OSError):
                connection.close()
        listener = self._listener
        if listener is not None:
            with suppress(OSError):
                listener.close()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=2.0)

    def _serve_one(self) -> None:
        try:
            connection = self._accept()
            if connection is None:
                return
            if self._tls is not None:
                connection = self._tls.wrap_socket(connection, server_side=True)
            self._connection = connection
            with connection:
                self._read_request(connection)
                self.request_received.set()
                if self._reset_after_request:
                    connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, _LINGER_RESET)
                    return
                if self._replies:
                    self._send_replies(connection)
                    return
                self._monitor_disconnect(connection)
        except BaseException as exc:
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                self.peer_disconnected.set()
            elif not self._stop.is_set():
                self._errors.append(exc)
        finally:
            self._connection = None
            self._completed.set()

    def _send_replies(self, connection: socket.socket) -> None:
        try:
            for index, reply in enumerate(self._replies):
                if index and self._stop.wait(0.1):
                    return
                connection.sendall(reply)
        except OSError:
            # The client may stop reading early, as after an interim answer.
            self.peer_disconnected.set()
            return
        # A TCP shutdown ends the stream with FIN; over TLS it also skips the
        # close_notify alert.
        with suppress(OSError):
            connection.shutdown(socket.SHUT_RDWR)

    def _accept(self) -> socket.socket | None:
        listener = self._listener
        if listener is None:
            return None
        while not self._stop.is_set():
            try:
                connection, _address = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                if self._stop.is_set():
                    return None
                raise
            connection.setblocking(True)
            return connection
        return None

    def _read_request(self, connection: socket.socket) -> None:
        request = bytearray()
        while b"\r\n\r\n" not in request:
            chunk = self._receive_when_readable(connection)
            if not chunk:
                raise ConnectionResetError("peer closed before request headers")
            request.extend(chunk)
            if len(request) > 1024 * 1024:
                raise AssertionError("test request headers exceeded fixture limit")
        raw_headers, raw_body = bytes(request).split(b"\r\n\r\n", 1)
        content_length = 0
        for raw_line in raw_headers.split(b"\r\n")[1:]:
            name, separator, value = raw_line.partition(b":")
            if separator and name.strip().lower() == b"content-length":
                content_length = int(value.strip())
        remaining = content_length - len(raw_body)
        while remaining > 0:
            chunk = self._receive_when_readable(connection)
            if not chunk:
                raise ConnectionResetError("peer closed before request body")
            remaining -= len(chunk)

    def _receive_when_readable(self, connection: socket.socket) -> bytes:
        while not self._stop.is_set():
            # TLS may already hold decrypted bytes that select() cannot see.
            pending = getattr(connection, "pending", None)
            if pending is not None and pending():
                return connection.recv(65536)
            readable, _, _ = select.select((connection,), (), (), 0.05)
            if readable:
                return connection.recv(65536)
        return b""

    def _monitor_disconnect(self, connection: socket.socket) -> None:
        while not self._stop.is_set():
            readable, _, _ = select.select((connection,), (), (), 0.02)
            if readable:
                try:
                    disconnected = connection.recv(1, socket.MSG_PEEK) == b""
                except ConnectionResetError, OSError:
                    disconnected = True
                if disconnected:
                    self.peer_disconnected.set()
                    return


__all__ = ("RawHTTPStallServer",)
