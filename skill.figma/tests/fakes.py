"""Fake transport, fixtures and temporary folders for the script tests (Python 3.9+).

Every ScriptTestCase blocks real sockets, so an accidental network call fails the test; child
processes get the same block from tests.test_script_args. The token value here is an obviously
fake placeholder, never a real credential.
"""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import stat
import struct
import tempfile
import unittest
import urllib.error
import zlib
from pathlib import Path
from unittest import mock

from tests.support import SCRIPT, load_script

# A distinctive tail, so that even a few leaked characters of the token are detectable.
TOKEN_TAIL = "QzXvKpWmRjNy"
FAKE_TOKEN = "fake-figma-token-for-tests-only-" + TOKEN_TAIL
KEY = "AbCdEf123456"
BRANCH_KEY = "BrAnCh654321"
VERSION = "2345678901"
OLDER_VERSION = "2345678900"
TURN_ID = "0b6f4d1e-3c2a-4f5e-9a7b-1c2d3e4f5a6b"
SKILL_FOLDER = "skill-" + "0123456789abcdef" * 2
API = "https://api.figma.com"
RENDER_URL = "https://figma-alpha-api.s3.us-west-2.amazonaws.com/images/placeholder-render-id"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# The only keys an error may add to code and message, per error code (commands.md, Output).
ERROR_EXTRAS = {
    "bad_arguments": {"option"},
    "bad_link": {"option"},
    "figma_bad_request": {"http_status"},
    "figma_forbidden": {"http_status"},
    "figma_not_found": {"http_status"},
    "figma_unavailable": {"http_status"},
    "render_failed": {"http_status"},
    "rate_limited": {"http_status", "retry_after_seconds", "plan_tier", "rate_limit_type"},
    "render_host_refused": {"host"},
    "internal_error": {"type"},
}
_EXTRA_VALUE = re.compile(r"[A-Za-z0-9_.-]{1,253}")


class FakeResponse:
    """A response that hands out its body only through read1, optionally in small chunks."""

    def __init__(self, body=b"", headers=None, chunk=None, on_read=None):
        self.body, self.chunk, self.on_read = body, chunk, on_read
        self.position, self.read1_calls, self.closed = 0, 0, False
        self.headers = http.client.HTTPMessage()
        for name, value in (headers or {}).items():
            self.headers[name] = value

    def read1(self, size=-1):
        self.read1_calls += 1
        if self.on_read is not None:
            self.on_read(self)
        count = len(self.body) if size is None or size < 0 else size
        if self.chunk:
            count = min(count, self.chunk)
        data = self.body[self.position : self.position + count]
        self.position += len(data)
        return data

    def read(self, *arguments):
        raise AssertionError("the script must read bodies with read1 chunks")

    def close(self):
        self.closed = True


class FakeOpener:
    """Returns scripted steps in order and records every request it was asked to open."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append(
            {
                "url": request.full_url,
                "method": request.get_method(),
                "headers": dict(request.header_items()),
                "data": request.data,
                "timeout": timeout,
            }
        )
        if not self.steps:
            raise AssertionError("unexpected request")
        step = self.steps.pop(0)
        if callable(step) and not isinstance(step, FakeResponse):
            step = step(request)
        if isinstance(step, BaseException):
            raise step
        return step


class FakeClock:
    def __init__(self, start=1000.0, step=0.0):
        self.now, self.step = start, step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


def respond(value, headers=None, chunk=None):
    return FakeResponse(json.dumps(value).encode("utf-8"), headers=headers, chunk=chunk)


def http_error(code, headers=None, body=b"private-error-body-text"):
    message = http.client.HTTPMessage()
    for name, value in (headers or {}).items():
        message[name] = value
    return urllib.error.HTTPError(API + "/v1/me", code, "reason", message, io.BytesIO(body))


def png_chunk(kind, data):
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def png_bytes(width=2, height=2, idat=None, extra=b""):
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    if idat is None:
        rows = b"".join(b"\x00" + b"\x7f" * (3 * width) for _ in range(height))
        idat = zlib.compress(rows)
    chunks = png_chunk(b"IHDR", header) + png_chunk(b"IDAT", idat) + png_chunk(b"IEND", b"")
    return PNG_SIGNATURE + chunks + extra


def me_body(user_id="1001", handle="Pat Example"):
    return {
        "id": user_id,
        "handle": handle,
        "email": "pat@example.invalid",
        "img_url": "https://s3-alpha.figma.com/profile/placeholder",
    }


def meta_body(version=VERSION, name="Orbit product interface"):
    return {
        "file": {
            "name": name,
            "version": version,
            "role": "editor",
            "link_access": "view",
            "editorType": "figma",
            "folder_name": "Product team",
            "last_touched_at": "2026-09-29T08:00:00Z",
            "creator": {"id": "1001", "handle": "Pat Example"},
            "thumbnail_url": "https://s3-alpha.figma.com/thumbnails/placeholder",
            "url": "https://www.figma.com/design/" + KEY,
        }
    }


def frame(node_id, name="Overview", children=(), **fields):
    value = {"id": node_id, "name": name, "type": "FRAME", "children": list(children)}
    value.update(fields)
    return value


def file_body(frames, version=VERSION, **extra):
    page = {"id": "1:1", "name": "Page 1", "type": "CANVAS", "children": list(frames)}
    document = {"id": "0:0", "name": "Document", "type": "DOCUMENT", "children": [page]}
    value = {"version": version, "name": "Orbit", "document": document}
    value.update(extra)
    return value


def nodes_body(node_id, document, version=VERSION):
    return {"version": version, "name": "Orbit", "nodes": {node_id: {"document": document}}}


def comment(comment_id, message, parent="", user_id="1001", handle="Maya", **fields):
    value = {
        "id": comment_id,
        "file_key": KEY,
        "parent_id": parent,
        "message": message,
        "created_at": "2026-09-29T08:10:00Z",
        "resolved_at": None,
        "user": {"id": user_id, "handle": handle},
        "client_meta": {"node_id": "2:1", "node_offset": {"x": 20, "y": 20}},
        "order_id": "1",
    }
    value.update(fields)
    return value


def images_body(node_id="2:1", url=RENDER_URL):
    return {"err": None, "images": {node_id: url}}


def make_home(root, content=None, folder_mode=0o700, file_mode=0o600):
    """A disposable HOME whose token file holds the fake placeholder token."""
    home = Path(root) / "home"
    folder = home / ".config" / "branespace-figma"
    folder.mkdir(parents=True)
    token = folder / "read-token"
    token.write_bytes((FAKE_TOKEN + "\n").encode("ascii") if content is None else content)
    os.chmod(token, file_mode)
    os.chmod(folder, folder_mode)
    return home


def make_turn(root):
    """A disposable turn folder: inputs/skill-<hex>/figma_rest.py, work and outputs, all 0700."""
    turn = Path(root) / "agent-session-workspaces" / TURN_ID
    skill = turn / "inputs" / SKILL_FOLDER
    skill.mkdir(parents=True)
    (turn / "work").mkdir()
    (turn / "outputs").mkdir()
    for path in (turn, turn / "inputs", skill, turn / "work", turn / "outputs"):
        os.chmod(path, 0o700)
    script = skill / "figma_rest.py"
    shutil.copyfile(str(SCRIPT), str(script))
    os.chmod(script, 0o600)
    return turn, script


def _no_network(*arguments, **keywords):
    raise AssertionError("a test tried to use the network")


def token_fragments(text):
    """Every four-character piece of the fake token's tail that appears in the text."""
    pieces = {TOKEN_TAIL[start : start + 4] for start in range(len(TOKEN_TAIL) - 3)}
    return sorted(piece for piece in pieces if piece in text)


def tree_state(root, outputs):
    """Return every path under root outside the outputs folder, with its type, size, mode and
    modification time, and the names in the outputs folder. It uses os.walk and os.scandir,
    which no test patches."""
    paths, skip = {}, str(outputs)
    for folder, folders, files in os.walk(str(root)):
        folders[:] = [name for name in folders if os.path.join(folder, name) != skip]
        for name in folders + files:
            path = os.path.join(folder, name)
            if path != skip:
                info = os.lstat(path)
                paths[path] = (stat.S_IFMT(info.st_mode), info.st_size, info.st_mode)
                paths[path] += (info.st_mtime_ns,)
    names = sorted(entry.name for entry in os.scandir(skip)) if os.path.isdir(skip) else None
    return paths, names


class ScriptTestCase(unittest.TestCase):
    """Base class: no sockets, a temporary HOME with the fake token and a turn folder."""

    def setUp(self):
        super().setUp()
        for name in ("socket", "create_connection", "getaddrinfo"):
            patcher = mock.patch.object(socket, name, _no_network)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.figma = load_script()
        self.temp = Path(tempfile.mkdtemp(prefix="figma-skill-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = make_home(self.temp)
        self.turn, self.script = make_turn(self.temp)
        self.outputs = self.turn / "outputs"

    def execute(self, argv, *steps, opener=None, clock=None, home=None, cwd=None, script=None):
        """Run one command in-process and check the output contract on every path; return
        (exit code, envelope, opener, stdout text)."""
        opener = FakeOpener(*steps) if opener is None else opener
        out, err = io.StringIO(), io.StringIO()
        before = tree_state(self.temp, self.outputs)
        with contextlib.redirect_stderr(err):
            code = self.figma.run(
                list(argv),
                out=out,
                opener=opener,
                clock=FakeClock() if clock is None else clock,
                home=str(self.home if home is None else home),
                cwd=str(self.turn / "work" if cwd is None else cwd),
                script=str(self.script if script is None else script),
            )
        after = tree_state(self.temp, self.outputs)
        text = out.getvalue()
        envelope = self.check_output(code, text, err.getvalue())
        self.check_state(envelope, before, after)
        return code, envelope, opener, text

    def check_output(self, code, text, err):
        """The output contract of every in-process run; return the parsed envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertEqual(text.count("\n"), 1, "exactly one line of output")
        self.assertTrue(text.endswith("\n"))
        self.assertTrue(all(32 <= ord(c) <= 126 for c in text[:-1]), "output is printable ASCII")
        self.assertNotIn(FAKE_TOKEN, text)
        self.assertEqual(token_fragments(text), [], "no piece of the token is printed")
        self.assertLess(len(text) - 1, 65536, "the output stays within 64 KiB")
        envelope = json.loads(text)
        self.assertEqual(envelope["schema"], "branespace.skill.figma.result.v1")
        expected = (
            0 if envelope["status"] == "ok" else self.figma.ERRORS[envelope["error"]["code"]][0]
        )
        self.assertEqual(code, expected)
        if envelope["status"] == "error":
            self.check_error(envelope["error"])
        return envelope

    def check_error(self, error):
        """One fixed message per code, only the documented extras, and no URL, path or text."""
        code = error["code"]
        self.assertEqual(error["message"], self.figma.ERRORS[code][1], error)
        extras = set(error) - {"code", "message"}
        self.assertLessEqual(extras, ERROR_EXTRAS.get(code, set()), error)
        for name in extras:
            value = error[name]
            plain = value is None or type(value) is int or _EXTRA_VALUE.fullmatch(value)
            self.assertTrue(plain, error)

    def check_state(self, envelope, before, after):
        """The script keeps no state: only a successful render adds its one file to outputs."""
        self.assertEqual(after[0], before[0], "nothing outside the outputs folder changed")
        if envelope["command"] == "render" and envelope["status"] == "ok":
            artifact = envelope["data"]["render"]["artifact"]
            self.assertEqual(after[1], sorted(before[1] + [artifact]))
        elif envelope["command"] != "render":
            self.assertEqual(after[1], before[1], "only render writes into the outputs folder")

    def assertError(self, result, code, exit_code):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        self.assertEqual(result[0], exit_code)

    def outputs_listing(self):
        return sorted(os.listdir(str(self.outputs)))
