"""Fake Asana replies, a fake download host and temporary homes for the script tests (3.9+).

Every ScriptTestCase blocks real sockets, so an accidental network call fails the test; child
processes get the same block from tests.test_script_args. Every credential here is an obviously
fake placeholder with a distinctive tail, never a real one and never in Asana's token shapes.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import stat
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl, urlsplit

from tests.support import FETCH, MODEL, SCRIPT, SIGNIN, SKILL_DIR, load_script

# Distinctive tails, so that even a few leaked characters of a credential are detectable.
TAILS = ("QzXvKpWmRjNy", "HbTsLqWcVnMd", "PkGzRfXyJuWe", "ZrBnQmTkVyXc", "WvLsDqNcRtYp")
FAKE_PAT = "fake-asana-token-for-tests-" + TAILS[0]
FAKE_SECRET = "fake-client-secret-for-tests-" + TAILS[1]
FAKE_REFRESH = "fake-refresh-token-for-tests-" + TAILS[2]
FAKE_CLIENT_ID = "fake-client-id-for-tests-" + TAILS[3]
FAKE_ACCESS = "fake-access-token-for-tests-" + TAILS[4]
FAKE_CODE = "fake-sign-in-code-for-tests"
PAT_CREDENTIAL = {"access_token": FAKE_PAT}
OAUTH_CREDENTIAL = {
    "client_id": FAKE_CLIENT_ID,
    "client_secret": FAKE_SECRET,
    "refresh_token": FAKE_REFRESH,
}
WALL, EXPIRY = 1790000000, 2105000000  # 2026-09-21T14:13:20Z; 2036-09-14T10:13:20Z
WORKSPACE, OTHER_WORKSPACE = "1100000000000001", "1100000000000009"
PROJECT, OTHER_PROJECT, THIRD_PROJECT = "1200000000000002", "1200000000000008", "1200000000000007"
SECTION, TASK, SUBTASK = "1250000000000005", "1300000000000003", "1300000000000006"
ATTACHMENT, USER, STORY = "1400000000000004", "1500000000000001", "1600000000000001"
POLICY = {"workspace_ids": [WORKSPACE], "project_ids": [PROJECT]}
API = "https://app.asana.com/api/1.0"
TOKEN_INFO_URL, OAUTH_TOKEN_URL = (
    "https://app.asana.com/-/token_info",
    "https://app.asana.com/-/oauth_token",
)
READ_SCOPES = "attachments:read custom_fields:read projects:read stories:read tasks:read"
READ_SCOPES += " users:read workspaces:read"
DOWNLOAD_HOST, OTHER_HOST = "files.asana-download.test", "elsewhere.example.test"
DOWNLOAD_URL = "https://" + DOWNLOAD_HOST + "/a/b/notes.txt?sig=fake-signature-for-tests"
GLOBAL_ADDRESS = "93.184.216.34"
EMAIL = "someone" + "@" + "example.invalid"
# The only keys an error may add to code and message, per error code (commands.md, Output).
ERROR_EXTRAS = {
    "bad_arguments": {"option"},
    "unexpected_environment": {"variable"},
    "scope_excess": {"scopes"},
    "request_refused": {"http_status"},
    "unauthorized": {"http_status"},
    "forbidden": {"http_status"},
    "premium_required": {"http_status"},
    "legal_blocked": {"http_status"},
    "sign_in_refused": {"http_status"},
    "not_found": {"http_status"},
    "rate_limited": {"http_status", "retry_after_seconds"},
    "asana_unavailable": {"http_status"},
    "download_refused": {"host"},
    "download_failed": {"host", "http_status"},
    "internal_error": {"type"},
}
_PLAIN = re.compile(r"[A-Za-z0-9_.:-]{1,253}")
# A call names its route template or the download, never a GID (commands.md, Output).
_ENDPOINT = re.compile(r"(GET|POST) (/(-|[a-z_]+|\{[a-z]+\}))+|GET download")
OK_KEYS = ["calls", "command", "coverage", "data", "exit", "next", "next_status", "schema"]
OK_KEYS += ["status", "truncated", "untrusted"]
ERROR_KEYS = ["calls", "command", "error", "exit", "schema", "status", "truncated", "untrusted"]


class FakeResponse:
    """A response that hands out its body only through read1, optionally in small chunks."""

    def __init__(self, body=b"", headers=None, status=200, chunk=None, on_read=None):
        self.body, self.status, self.chunk, self.on_read = body, status, chunk, on_read
        self.position, self.read1_calls, self.closed = 0, 0, False
        self.headers = http.client.HTTPMessage()
        for name, value in (headers or {}).items():
            self.headers[name] = value

    def read1(self, size=-1):
        self.read1_calls += 1
        if self.on_read is not None:
            self.on_read(self)
        count = len(self.body) if size is None or size < 0 else size
        count = min(count, self.chunk) if self.chunk else count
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
        self.steps, self.requests = list(steps), []

    def open(self, request, timeout=None):
        headers = dict(request.header_items())
        entry = {"url": request.full_url, "method": request.get_method(), "headers": headers}
        entry.update(data=request.data, timeout=timeout)
        self.requests.append(entry)
        if not self.steps:
            raise AssertionError(
                "unexpected request " + request.get_method() + " " + request.full_url
            )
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


def sent(opener):
    """The requests an opener saw, as METHOD path."""
    return [request["method"] + " " + urlsplit(request["url"]).path for request in opener.requests]


def query(request):
    """The decoded query of a request, as ordered pairs."""
    return parse_qsl(urlsplit(request["url"]).query, keep_blank_values=True, strict_parsing=True)


def form(request):
    return dict(parse_qsl(request["data"].decode("ascii"), strict_parsing=True))


def respond(value, status=200, headers=None, chunk=None):
    body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
    return FakeResponse(body, headers=headers, status=status, chunk=chunk)


def single(value):
    return respond({"data": value})


def page(rows, offset=None, **extra):
    more = None if offset is None else {"offset": offset, "path": "/x", "uri": "https://x.test/"}
    return respond(dict({"data": list(rows), "next_page": more}, **extra))


def http_error(code, headers=None, body=b"private-error-body-text", url=API + "/x"):
    message = http.client.HTTPMessage()
    for name, value in (headers or {}).items():
        message[name] = value
    return urllib.error.HTTPError(url, code, "reason", message, io.BytesIO(body))


def token_info(active=True, exp=EXPIRY, scope="default", **extra):
    value = {"active": active, "exp": exp, "scope": scope, "token_type": "bearer"}
    value.update(expires_in=315359969, client_id=FAKE_CLIENT_ID)
    value.update(extra)
    return respond({key: item for key, item in value.items() if item is not None})


def oauth_token(lifetime=3600, refresh=None, **extra):
    value = {"access_token": FAKE_ACCESS, "expires_in": lifetime, "token_type": "bearer"}
    value["data"] = {"id": 1, "gid": USER, "name": "Pat Example", "email": EMAIL}
    if refresh is not None:
        value["refresh_token"] = refresh
    value.update(extra)
    return respond(value)


def oauth_steps(scope=READ_SCOPES):
    """The two requests every OAuth network command makes first; the access token's check reports
    Asana's one-hour expiry (AS/docs/oauth.md:425), never the sign-in's."""
    return [oauth_token(), token_info(scope=scope, exp=WALL + 3600, expires_in=3600)]


def user_node(**fields):
    return dict({"gid": USER, "resource_type": "user", "name": "Pat Example"}, **fields)


def workspace_node(gid=WORKSPACE, **fields):
    value = {"gid": gid, "resource_type": "workspace", "name": "Workspace " + gid[-1]}
    value["is_organization"] = True
    return dict(value, **fields)


def project_node(gid=PROJECT, workspace=WORKSPACE, notes=None, **fields):
    value = {
        "gid": gid,
        "resource_type": "project",
        "name": "Project " + gid[-1],
        "archived": False,
    }
    value.update(modified_at="2026-09-20T10:00:00.000Z", default_view="list")
    value["workspace"] = {"gid": workspace, "name": "Workspace " + workspace[-1]}
    if notes is not None:
        value["notes"] = notes
    return dict(value, **fields)


def section_node(gid=SECTION, project=PROJECT, **fields):
    value = {"gid": gid, "resource_type": "section", "name": "Section " + gid[-1]}
    value["project"] = {"gid": project, "name": "Project " + project[-1]}
    return dict(value, **fields)


def membership(project=PROJECT, section=SECTION):
    entry = {"project": {"gid": project, "name": "Project " + project[-1]}}
    entry["section"] = None if section is None else {"gid": section, "name": "Section"}
    return entry


def task_node(gid=TASK, workspace=WORKSPACE, memberships=None, parent=None, full=False, **fields):
    value = {"gid": gid, "resource_type": "task", "name": "Task " + gid[-1], "completed": False}
    value.update(due_on="2026-10-09", due_at=None, modified_at="2026-09-20T10:00:00.000Z")
    value.update(resource_subtype="default_task")
    value["workspace"] = {"gid": workspace, "name": "Workspace " + workspace[-1]}
    value["assignee"] = {"gid": USER, "name": "Pat Example"}
    value["parent"] = None if parent is None else {"gid": parent, "name": "Parent task"}
    value["memberships"] = [membership()] if memberships is None else memberships
    if full:
        value.update(notes="Plain notes.", start_on=None, start_at=None, num_subtasks=0)
        value["custom_fields"] = [
            {"gid": "1700000000000001", "name": "Priority", "resource_subtype": "enum"}
            | {"display_value": "High"}
        ]
    return dict(value, **fields)


def story_node(gid=STORY, target=TASK, subtype="comment_added", **fields):
    value = {"gid": gid, "resource_type": "story", "resource_subtype": subtype}
    value.update(text="A comment.", created_at="2026-09-20T10:00:00.000Z")
    value["created_by"] = {"gid": USER, "name": "Pat Example"}
    value["target"] = {"gid": target, "resource_type": "task"}
    return dict(value, **fields)


def attachment_node(gid=ATTACHMENT, parent=TASK, host="asana", name="notes.txt", **fields):
    value = {"gid": gid, "resource_type": "attachment", "name": name, "resource_subtype": host}
    value.update(host=host, created_at="2026-09-20T10:00:00.000Z", size=24)
    value["parent"] = {"gid": parent, "resource_type": "task"}
    return dict(value, **fields)


def make_home(
    root,
    credential=None,
    policy=None,
    raw_token=None,
    raw_policy=None,
    folder_mode=0o700,
    token_mode=0o600,
    policy_mode=0o600,
    without=(),
):
    """A disposable HOME whose credential and policy files hold obviously fake placeholders;
    names in `without` ("token", "policy") are left out."""
    home = Path(root) / "home"
    folder = home / ".config" / "branespace-asana"
    folder.mkdir(parents=True)
    contents = {
        "token": (raw_token, PAT_CREDENTIAL if credential is None else credential, token_mode),
        "policy": (raw_policy, POLICY if policy is None else policy, policy_mode),
    }
    for name, (raw, value, mode) in contents.items():
        if name in without:
            continue
        path = folder / (name + ".json")
        path.write_bytes((json.dumps(value) + "\n").encode() if raw is None else raw)
        os.chmod(str(path), mode)
    os.chmod(str(folder), folder_mode)
    return home


def secret_fragments(text):
    """Every five-character piece of a fake credential's tail that appears in the text."""
    pieces = {tail[start : start + 5] for tail in TAILS for start in range(len(tail) - 4)}
    return sorted(piece for piece in pieces if piece in text)


def mac_keys():
    """The continuation keys of the fake credentials, as hex and base64; never printed."""
    keys = []
    for secret in (FAKE_PAT, FAKE_REFRESH):
        key = load_script().next_key(secret)
        keys += [key.hex(), base64.urlsafe_b64encode(key).decode("ascii").rstrip("=")]
    return keys


def tree_state(root):
    """Every path under root with its type, size, mode and modification time."""
    paths = {}
    for folder, folders, files in os.walk(str(root)):
        for name in folders + files:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            paths[path] = (stat.S_IFMT(info.st_mode), info.st_size, info.st_mode, info.st_mtime_ns)
    return paths


@contextlib.contextmanager
def working_folder(path):
    """Run with the working directory set to path, as Core runs a command in the turn's work
    folder, and restore it afterwards."""
    previous = os.getcwd()
    os.chdir(str(path))
    try:
        yield
    finally:
        os.chdir(previous)


def disk_state(*roots):
    """The state of every folder a run could write to: the temporary home, the working folder
    inside it, and the skill folder that holds the scripts."""
    return [tree_state(root) for root in roots + (SKILL_DIR,)]


def _no_network(*arguments, **keywords):
    raise AssertionError("a test tried to use the network")


def digests():
    names = ("sha256", "model_sha256", "fetch_sha256", "signin_sha256")
    values = [
        hashlib.sha256(path.read_bytes()).hexdigest() for path in (SCRIPT, MODEL, FETCH, SIGNIN)
    ]
    return dict({"event": "script", "version": "0.1.0"}, **dict(zip(names, values)))


class DownloadResponse:
    def __init__(self, body=b"", status=200, headers=None, chunk=None):
        self.body, self.status, self.headers, self.chunk = body, status, dict(headers or {}), chunk
        self.position = 0

    def getheader(self, name, default=None):
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return default

    def read(self, size):
        size = min(size, self.chunk) if self.chunk else size
        data = self.body[self.position : self.position + size]
        self.position += len(data)
        return data


class DownloadServer:
    """A fake download host: hands out scripted responses and records every connection."""

    def __init__(self, *responses):
        self.responses, self.connections = list(responses), []

    def connection(self, host, address, timeout):
        server = self

        class Connection:
            def __init__(self):
                self.entry = {"host": host, "address": address, "timeout": timeout}
                server.connections.append(self.entry)

            def request(self, method, target, headers=None):
                self.entry.update(method=method, target=target, headers=dict(headers or {}))

            def getresponse(self):
                step = server.responses.pop(0)
                if isinstance(step, BaseException):
                    raise step
                return step

            def close(self):
                self.entry["closed"] = True

        return Connection()


def resolver(*addresses):
    """A fake getaddrinfo that answers with the given addresses and records each lookup."""
    seen = []

    def resolve(host, port, type=None):
        seen.append((host, port, type))
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in addresses
        ]

    resolve.seen = seen
    return resolve


def downloads(server=None, hosts=(DOWNLOAD_HOST,), addresses=(GLOBAL_ADDRESS,)):
    """The download hooks of a run: an injected host list, resolver and connection factory."""
    server = server or DownloadServer(DownloadResponse(b"plain attachment text\n"))
    return {
        "hosts": frozenset(hosts),
        "resolver": resolver(*addresses),
        "connection": server.connection,
    }


class ScriptTestCase(unittest.TestCase):
    """Base class: no sockets, no sleep, a temporary HOME with the fake PAT and the policy, and an
    empty working folder beside it."""

    def setUp(self):
        super().setUp()
        for name in ("socket", "create_connection", "getaddrinfo"):
            patcher = mock.patch.object(socket, name, _no_network)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.asana = load_script()
        self.model = self.asana.MODEL
        self.temp = Path(tempfile.mkdtemp(prefix="asana-skill-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = make_home(self.temp)
        self.work = self.temp / "work"
        self.work.mkdir()

    def home_with(self, name, **keywords):
        return make_home(self.temp / name, **keywords)

    def execute(
        self, argv, *steps, opener=None, clock=None, wall=None, home=None, writes=0, **hooks
    ):
        """Run one command in-process and check the output contract; return (exit code,
        envelope, opener, stdout text). writes is the number of files the run may create."""
        opener = FakeOpener(*steps) if opener is None else opener
        out, err, before = io.StringIO(), io.StringIO(), disk_state(self.temp)
        hooks.setdefault("terminal", lambda: False)
        hooks.setdefault("ask", _no_ask)
        sleep = mock.patch.object(self.asana.time, "sleep", side_effect=AssertionError("sleep"))
        with contextlib.redirect_stderr(err), sleep, working_folder(self.work):
            code = self.asana.run(
                list(argv),
                out=out,
                opener=opener,
                clock=FakeClock() if clock is None else clock,
                wall=(lambda: WALL) if wall is None else wall,
                home=str(self.home if home is None else home),
                **hooks,
            )
        after = disk_state(self.temp)
        if not writes:
            self.assertEqual(after, before, "the script writes nothing anywhere")
        else:
            self.assertEqual(after[1:], before[1:], "nothing changes in the skill folder")
            self.assertEqual(len(set(after[0]) - set(before[0])), writes)
        text = out.getvalue()
        return code, self.check_output(code, text, err.getvalue()), opener, text

    def check_output(self, code, text, err, event=True):
        """The output contract of every run; return the parsed result envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertTrue(text.endswith("\n"))
        lines = text[:-1].split("\n")
        self.assertEqual(len(lines), 2 if event else 1, "the script line, then one result")
        self.assertTrue(all(32 <= ord(c) <= 126 for c in "".join(lines)), "printable ASCII")
        self.assertLess(len(text), 65536, "stdout stays under 64 KiB")
        self.assertEqual(secret_fragments(text), [], "no piece of a credential is printed")
        self.assertNotIn(EMAIL, text)
        for key in mac_keys():
            self.assertNotIn(key, text)
        if event:
            self.assertEqual(json.loads(lines[0]), digests())
        envelope = json.loads(lines[-1])
        self.assertEqual(envelope["schema"], "branespace.skill.asana.result.v1")
        self.assertEqual(envelope["exit"], code)
        for call in envelope["calls"]:
            self.assertIsNotNone(_ENDPOINT.fullmatch(call["endpoint"]), call)
        if envelope["status"] == "ok":
            self.assertEqual((code, sorted(envelope)), (0, OK_KEYS))
            asana_data = envelope["command"] not in ("check", "sign-in")
            self.assertIs(envelope["untrusted"], asana_data, "untrusted marks Asana data")
        else:
            self.assertEqual(code, self.asana.ERRORS[envelope["error"]["code"]][0])
            self.assertEqual(sorted(set(envelope) - {"data"}), ERROR_KEYS)
            self.assertFalse(envelope["untrusted"])
            self.check_error(envelope["error"])
        return envelope

    def check_error(self, error):
        """One fixed message per code, only the documented extras, and no URL, path or text."""
        code = error["code"]
        self.assertEqual(error["message"], self.asana.ERRORS[code][1], error)
        extras = set(error) - {"code", "message"}
        self.assertLessEqual(extras, ERROR_EXTRAS.get(code, set()), error)
        for name in extras:
            value = error[name]
            if isinstance(value, list):
                self.assertTrue(all(_PLAIN.fullmatch(item) for item in value), error)
            else:
                plain = value is None or type(value) is int or _PLAIN.fullmatch(value)
                self.assertTrue(plain, error)

    def assertError(self, result, code, exit_code):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        self.assertEqual(result[0], exit_code)
        if result[1]["command"] != "check":
            self.assertNotIn("data", result[1], "an error keeps no Asana data")


def _no_ask(prompt):
    raise AssertionError("a command asked for input")
