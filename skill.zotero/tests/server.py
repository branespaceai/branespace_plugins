"""The recording test server on the loopback address that test_setup.py's curl tests send to,
and the system curl they run.

Kept apart from test_setup.py since 2026-12-10, when the tests of the pasted block took that file
near the 900 lines that test_repository_hygiene.py allows.
"""

from __future__ import annotations

import contextlib
import re
import shutil
import subprocess
import threading
import unittest
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

from tests.support import LOCAL_PREFIX


def system_curl() -> tuple[str, tuple[int, ...]]:
    """The system curl and its version, or skip the test."""
    curl = shutil.which("curl", path="/usr/bin:/bin")
    if curl is None:
        raise unittest.SkipTest("curl is not installed here")
    words = subprocess.run([curl, "--version"], capture_output=True, text=True, timeout=30,
                           check=False).stdout.split()
    version = tuple(int(part) for part in re.findall(r"[0-9]+", words[1])[:3])
    if version < (7, 83, 0):
        raise unittest.SkipTest(f"curl {words[1]} is older than the forms need")
    return curl, version


# What the test server answers for each path; every other path gets Zotero's 404 text.
FORBIDDEN_BODY = b"Local API is not enabled\n"
_LARGE = 700_001


class Recorder(BaseHTTPRequestHandler):
    """A stand-in for whatever answers on the loopback address: it records each request."""

    seen: list[tuple[str, list[tuple[str, str]]]] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).seen.append((self.path, list(self.headers.items())))
        path = self.path.split("?")[0]
        if path.endswith("/forbidden"):
            self._answer(403, FORBIDDEN_BODY, length=True)
        elif path.endswith("/large-stated"):
            self._answer(200, b"x" * _LARGE, length=True)
        elif path.endswith("/large-unstated"):
            self._answer(200, b"x" * _LARGE, length=False)
        elif path.endswith("/moved"):
            self.send_response(302)
            self.send_header("Location", "/api/users/0/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._answer(200, b"[]", length=True)

    def _answer(self, status: int, body: bytes, *, length: bool) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        if length:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        # curl hangs up on a reply over its --max-filesize.
        with contextlib.suppress(ConnectionError):
            self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@contextlib.contextmanager
def serve() -> Iterator[int]:
    """A recording test server on the loopback address; yields its port."""
    Recorder.seen = []
    server = HTTPServer(("127.0.0.1", 0), Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def local_prefix_to(curl: str, port: int, path: str, home: str) -> subprocess.CompletedProcess:
    """The LOCAL prefix exactly, aimed at the test server's port instead of 23119."""
    target = f"http://127.0.0.1:{port}/api/{path}"
    return subprocess.run(
        [curl, *LOCAL_PREFIX[1:], target], capture_output=True,
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, cwd=home,
        timeout=60, check=False,
    )
