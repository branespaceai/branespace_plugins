"""Fake network, listener, clock, Zoom fixtures and temporary homes for the script tests.

Every ScriptTestCase blocks real sockets, so an accidental network call fails the test; child
processes get the same block from tests.test_script_args. Every secret here is an obviously fake
placeholder with a distinctive tail, never a real credential and never in a Zoom token shape.
Every fixture is invented: no real Zoom content is used anywhere. Python 3.9 or later.
"""

from __future__ import annotations

import contextlib
import fnmatch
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
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl

from tests.support import SCRIPT_FILES, SKILL_DIR, fresh, load

# Distinctive tails, so that even a few leaked characters of a secret are detectable.
TAILS = ("QzXvKpWmRjNy", "HbTsLqWcVnMd", "PkGzRfXyJuWe", "ZrBnQmTkVyXc", "JwLtFsHqDgCb")
TAILS += ("MvNxBqZrTkWp",)
FAKE_CLIENT_ID = "fake-public-client-id-for-tests-" + TAILS[3]
FAKE_SECRET = "fake-client-secret-for-tests-only-" + TAILS[0]
FAKE_REFRESH = "fake-refresh-token-for-tests-only-" + TAILS[1]
FAKE_ROTATED = "fake-rotated-refresh-for-tests-" + TAILS[2]
FAKE_ACCESS = "fake-access-token-for-tests-only-" + TAILS[4]
FAKE_WRITE_REFRESH = "fake-write-refresh-for-tests-" + TAILS[5]
FAKE_KEY = "a5" * 28 + "0f1e2d3c"
ACCOUNT, HOST, OTHER = "FakeAcct-0001", "FakeHost-0001", "OtherHost-0002"
EMAIL, MEETING, OTHER_MEETING = "user@example.com", "81234567890", "81234567891"
SESSION, FILE_ID = "/ajXp112QmuoKj4854875==", "file-transcript-0001"
WALL = 1790000000  # 2026-09-21T14:13:20Z
TURNS = ("11111111-2222-4333-8444-555555555555", "66666666-7777-4888-8999-aaaaaaaaaaaa")
SKILL_FOLDER = "skill-" + "0123456789abcdef" * 2
READ_A = {"account_id": ACCOUNT, "client_id": FAKE_CLIENT_ID, "refresh_token": FAKE_REFRESH}
READ_A["user_id"] = HOST
READ_B = {"account_id": ACCOUNT, "client_id": FAKE_CLIENT_ID, "client_secret": FAKE_SECRET}
READ_B["host_user"] = HOST
WRITE_A = dict(READ_A, refresh_token=FAKE_WRITE_REFRESH)
READ_SCOPES = " ".join(
    ("user:read:user", "meeting:read:list_meetings", "meeting:read:meeting")
    + ("meeting:read:list_past_instances", "cloud_recording:read:list_user_recordings")
    + ("cloud_recording:read:list_recording_files",)
)
WRITE_SCOPES = "user:read:user meeting:read:meeting meeting:write:meeting meeting:update:meeting"
# The only keys an error may add to code and message, per error code (commands.md, Output).
_REPLY = {"http_status", "zoom_code"}
ERROR_EXTRAS = {"bad_arguments": {"option", "rule"}, "unexpected_environment": {"variable"}}
ERROR_EXTRAS.update(scope_missing={"scope"}, scope_excess={"scopes"}, not_writable={"reasons"})
for _code in ("hosting_not_allowed", "user_not_found", "request_refused", "unauthorized"):
    ERROR_EXTRAS[_code] = set(_REPLY)
for _code in ("forbidden", "meeting_not_found", "recording_not_found", "transcript_not_found"):
    ERROR_EXTRAS[_code] = set(_REPLY)
for _code in ("not_found", "zoom_unavailable"):
    ERROR_EXTRAS[_code] = set(_REPLY)
for _code in ("credentials_refused", "refresh_refused", "signin_refused"):
    ERROR_EXTRAS[_code] = _REPLY | {"oauth_error"}
ERROR_EXTRAS["rate_limited"] = _REPLY | {"retry_after_seconds", "limit_type"}
ERROR_EXTRAS["cooldown_active"] = {"retry_after_seconds", "limit_type"}
ERROR_EXTRAS.update(download_refused={"host"}, download_html={"host"})
ERROR_EXTRAS["download_failed"] = {"host", "http_status"}
ERROR_EXTRAS.update(duplicate={"receipts"}, writes_blocked={"receipts"})
ERROR_EXTRAS["outcome_unknown"] = {"receipt"} | _REPLY
for _code in ("accepted_unverified", "receipt_not_finalized", "not_sent"):
    ERROR_EXTRAS[_code] = {"receipt"}
ERROR_EXTRAS["daily_cap_reached"] = {"writes_today", "daily_cap"}
ERROR_EXTRAS["internal_error"] = {"type"}
_PLAIN = re.compile(r"[A-Za-z0-9_.:-]{1,253}")
OK_KEYS = sorted(["calls", "command", "coverage", "data", "exit", "next", "next_status", "schema"])
OK_KEYS = sorted(OK_KEYS + ["status", "truncated", "untrusted"])
ERROR_KEYS = sorted(
    ["calls", "command", "error", "exit", "schema", "status", "truncated", "untrusted"]
)


class Phase:
    """A step that fails in one phase: connect, request, getresponse or read."""

    def __init__(self, phase, error):
        self.phase, self.error = phase, error


class FakeResponse:
    """A scripted reply that hands out its body in chunks through read1 or read."""

    def __init__(
        self, status=200, body=b"", headers=None, chunk=None, fail_read=None, on_read=None
    ):
        self.status, self.body, self.chunk, self.fail_read = status, body, chunk, fail_read
        self.on_read, self.position, self.reads, self.closed = on_read, 0, 0, False
        self.headers = http.client.HTTPMessage()
        for name, value in headers.items() if isinstance(headers, dict) else headers or ():
            self.headers[name] = value

    def _take(self, size):
        self.reads += 1
        if self.on_read is not None:
            self.on_read(self)
        if self.fail_read is not None and self.position > 0:
            raise self.fail_read
        count = len(self.body) - self.position if size is None or size < 0 else size
        count = min(count, self.chunk) if self.chunk else count
        data = self.body[self.position : self.position + count]
        self.position += len(data)
        return data

    def read1(self, size=-1):
        return self._take(size)

    def read(self, size=-1):
        return self._take(size)

    def close(self):
        self.closed = True


class FakeConnection:
    """One connection of a FakeNetwork: records every phase it reaches."""

    def __init__(self, network, entry, step):
        self.network, self.entry, self.step = network, entry, step

    def _phase(self, name):
        self.entry["phase"] = name
        hook = self.network.hooks.get(name)
        if hook is not None:
            hook(self.entry)
        if isinstance(self.step, Phase) and self.step.phase == name:
            raise self.step.error

    def connect(self):
        self._phase("connect")

    def request(self, method, target, body=None, headers=None):
        self.entry.update(method=method, target=target, body=body, headers=dict(headers or {}))
        self._phase("request")

    def getresponse(self):
        self._phase("getresponse")
        if callable(self.step) and not isinstance(self.step, (FakeResponse, Phase)):
            self.step = self.step(self.entry)
        if isinstance(self.step, Phase) and self.step.phase == "read":
            response = FakeResponse(200, b'{"partial": ', fail_read=self.step.error)
            response.position = 1
            return response
        return self.step

    def close(self):
        self.entry["closed"] = True


class FakeNetwork:
    """Hands out scripted steps in order, one per connection, and records each request."""

    def __init__(self, *steps, hooks=None):
        self.steps, self.requests, self.hooks = list(steps), [], dict(hooks or {})

    def __call__(self, host, timeout, address=None):
        entry = {"host": host, "timeout": timeout, "address": address, "phase": None}
        self.requests.append(entry)  # an unexpected attempt is recorded too, so counts catch it
        if not self.steps:
            raise AssertionError("unexpected request to " + host)
        return FakeConnection(self, entry, self.steps.pop(0))

    def paths(self):
        return [
            (r["host"], r.get("method"), (r.get("target") or "").split("?")[0])
            for r in self.requests
        ]

    def form(self, index):
        return dict(parse_qsl(self.requests[index]["body"].decode("ascii"), keep_blank_values=True))


class FakeResolver:
    def __init__(self, answers=None):
        self.answers, self.asked = answers or {}, []

    def __call__(self, host, port, type=None):
        self.asked.append(host)
        value = self.answers.get(host, ["8.8.8.8"])  # every name resolves: only the rules refuse
        if isinstance(value, BaseException):
            raise value
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in value]


class FakeClock:
    def __init__(self, start=1000.0, step=0.0):
        self.now, self.step = start, step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


def reply(value, status=200, headers=None, chunk=None):
    body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
    return FakeResponse(
        status, body, dict({"Content-Type": "application/json"}, **(headers or {})), chunk
    )


def error(status, code=None, headers=None, body=None):
    if body is None:
        body = json.dumps({"code": code, "message": "private-zoom-error-text"}).encode("utf-8")
    return FakeResponse(status, body, headers or {})


def token(scope=READ_SCOPES, refresh=None, lifetime=3599, **fields):
    value = {"access_token": FAKE_ACCESS, "token_type": "bearer", "expires_in": lifetime}
    value.update(scope=scope, api_url="https://api.zoom.us")
    if refresh is not None:
        value["refresh_token"] = refresh
    value.update(fields)
    return reply({key: item for key, item in value.items() if item is not None})


def user(identifier=HOST, account=ACCOUNT, **fields):
    value = {"id": identifier, "account_id": account, "display_name": "Example Host", "type": 2}
    value.update(status="active", timezone="Europe/Bratislava", pmi=1234567890, email=EMAIL)
    value.update(phone_number="+421 900 000 000", pic_url="https://example.com/pic.png")
    value.update(personal_meeting_url="https://us06web.zoom.us/j/1234567890?pwd=FAKEPMIPWD")
    value.update(jid="fake-jid@xmpp.example.com", vanity_url="https://example.zoom.us/my/fake")
    value.update(fields)
    return reply(value)


def meeting_raw(number=MEETING, start=WALL + 2 * 86400, **fields):
    """A scheduled, writable meeting of HOST with every field that must never be printed."""
    when = start if isinstance(start, str) else _utc(start)
    value = {"id": int(number), "uuid": "AbCdEfGhIjKlMnOpQrStUv==", "host_id": HOST, "type": 2}
    value.update(topic="Planning review", agenda="Discuss the release plan.", status="waiting")
    value.update(start_time=when, duration=30, timezone="UTC", created_at="2026-09-01T10:00:00Z")
    value.update(pmi="1234567890", password="123456", encrypted_password="FAKEENCRYPTED01")
    value.update(h323_password="123456", pstn_password="123456", host_email=EMAIL)
    value.update(join_url="https://us06web.zoom.us/j/" + number + "?pwd=FAKEJOINPWD")
    value.update(start_url="https://us06web.zoom.us/s/" + number + "?zak=FAKE-ZAK-FOR-TESTS")
    value.update(registration_url="https://us06web.zoom.us/meeting/register/fake")
    value["tracking_fields"] = [{"field": "Team", "value": "Example"}]
    settings = {"waiting_room": True, "join_before_host": False, "auto_recording": "none"}
    settings.update(meeting_authentication=False, host_video=False, participant_video=False)
    settings.update(use_pmi=False, approval_type=2, alternative_hosts="", email_notification=True)
    settings.update(global_dial_in_numbers=[{"number": "+1 000 000 0000"}], audio="both")
    value["settings"] = settings
    value.update(fields)
    return value


def _utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def list_row(number, **fields):
    value = {"id": int(number), "uuid": "Row" + number[-6:] + "uuid==", "host_id": HOST}
    value.update(topic="Meeting " + number[-4:], type=2, start_time="2026-10-01T10:00:00Z")
    value.update(duration=30, timezone="UTC", created_at="2026-09-01T10:00:00Z")
    value.update(join_url="https://us06web.zoom.us/j/" + number, pmi="1234567890")
    value["agenda"] = "Short agenda."
    value.update(fields)
    return value


def page(rows, token_="", key="meetings", **fields):
    value = {"page_size": 30, "total_records": len(rows), "next_page_token": token_, key: rows}
    value.update(fields)
    return reply(value)


def recording_file(identifier=FILE_ID, kind="TRANSCRIPT", extension="VTT", **fields):
    value = {
        "id": identifier,
        "meeting_id": SESSION,
        "file_type": kind,
        "file_extension": extension,
    }
    value.update(recording_type="audio_transcript", status="completed", file_size=4096)
    value.update(recording_start="2026-09-20T10:00:00Z", recording_end="2026-09-20T10:30:00Z")
    value.update(download_url="https://us06web.zoom.us/rec/download/fake-" + identifier)
    value.update(play_url="https://us06web.zoom.us/rec/play/fake", file_path="/fake/path")
    value.update(fields)
    return value


def session_raw(uuid_=SESSION, files=None, **fields):
    value = {"uuid": uuid_, "id": int(MEETING), "host_id": HOST, "account_id": ACCOUNT}
    value.update(topic="Planning review", start_time="2026-09-20T10:00:00Z", duration=30)
    value.update(total_size=123456, recording_count=2, share_url="https://example.com/share")
    value.update(password="FAKE-RECORDING-PASSCODE", recording_play_passcode="FAKEPLAY")
    value["download_access_token"] = "fake-download-access-token-" + TAILS[4]
    value["recording_files"] = [recording_file()] if files is None else files
    value["participant_audio_files"] = [
        {"id": "audio-1", "download_url": "https://x.zoom.us/rec/a"}
    ]
    value.update(fields)
    return value


def vtt(cues=3, text="Speaker {n}: line {n}.", extra=""):
    lines = ["WEBVTT", ""]
    for index in range(1, cues + 1):
        lines += [str(index), f"00:00:{index % 60:02d}.000 --> 00:00:{index % 60:02d}.500"]
        lines += [text.format(n=index), ""]
    return ("\n".join(lines) + extra).encode("utf-8")


def make_home(root, read=READ_A, write=None, key=FAKE_KEY, folder_mode=0o700, raw=None):
    """A disposable HOME with the private credential folder and obviously fake values."""
    home = Path(root) / "home"
    folder = home / ".config" / "branespace-zoom"
    folder.mkdir(parents=True)
    files = {"read.json": raw if raw is not None else read, "write.json": write}
    files["local.key"] = None if key is None else (key + "\n").encode("ascii")
    for name, value in files.items():
        if value is None:
            continue
        path = folder / name
        path.write_bytes(value if isinstance(value, bytes) else (json.dumps(value) + "\n").encode())
        os.chmod(str(path), 0o600)
    os.chmod(str(folder), folder_mode)
    return home


class Turn:
    """<root>/agent-session-workspaces/<turn>/{inputs/skill-<hex>/scripts, work, outputs}."""

    def __init__(self, root, turn_id=TURNS[0]):
        self.root = Path(root) / "base" / "agent-session-workspaces" / turn_id
        self.skill, self.work, self.id = (
            self.root / "inputs" / SKILL_FOLDER,
            self.root / "work",
            turn_id,
        )
        self.skill.mkdir(parents=True)
        (self.root / "outputs").mkdir()
        self.work.mkdir()
        for name in SCRIPT_FILES:
            shutil.copyfile(str(SKILL_DIR / name), str(self.skill / name))
            os.chmod(str(self.skill / name), 0o600)

    def hooks(self, script):
        return {"cwd": str(self.work), "script": str(self.skill / script)}


def tree_state(root):
    """Every path under root with its type, size, mode and modification time."""
    paths = {}
    for folder, folders, files in os.walk(str(root)):
        for name in folders + files:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            paths[path] = (stat.S_IFMT(info.st_mode), info.st_size, info.st_mode, info.st_mtime_ns)
    return paths


def changed(before, after, root):
    """The relative paths added, removed or modified between two states."""
    keys = set(before) | set(after)
    return sorted(os.path.relpath(k, str(root)) for k in keys if before.get(k) != after.get(k))


def secret_fragments(text):
    """Every five-character piece of a fake secret's tail that appears in the text."""
    pieces = {tail[start : start + 5] for tail in TAILS for start in range(len(tail) - 4)}
    return sorted(piece for piece in pieces if piece in text)


def digests():
    return {
        name: hashlib.sha256((SKILL_DIR / name).read_bytes()).hexdigest() for name in SCRIPT_FILES
    }


@contextlib.contextmanager
def working_folder(path):
    previous = os.getcwd()
    os.chdir(str(path))
    try:
        yield
    finally:
        os.chdir(previous)


def _no_network(*arguments, **keywords):
    raise AssertionError("a test tried to use the network")


# Paths a read command may change under the home: rotation, its lock and the first local.key.
READ_CHANGES = (".config/branespace-zoom", ".config/branespace-zoom/read.json")
READ_CHANGES += (".config/branespace-zoom/read.lock", ".config/branespace-zoom/local.key")
STATE_CHANGES = (".", "Library*", ".local*", ".config/branespace-zoom")
STATE_CHANGES += (".config/branespace-zoom/write.*",)
REVIEW_CHANGES = READ_CHANGES + STATE_CHANGES
START = _utc(WALL + 7 * 86400)


class ScriptTestCase(unittest.TestCase):
    """No sockets, no sleep, a temporary HOME with the fake read credential, and the three entry
    scripts loaded fresh so that a test may patch their modules."""

    def setUp(self):
        super().setUp()
        for name in ("socket", "create_connection", "getaddrinfo"):
            patcher = mock.patch.object(socket, name, _no_network)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.rest, self.review, self.write = load("rest"), load("review"), load("write")
        self.temp = Path(tempfile.mkdtemp(prefix="zoom-skill-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = make_home(self.temp)
        self.folder = self.home / ".config" / "branespace-zoom"

    def script(self, name):
        return {"rest": self.rest, "review": self.review, "write": self.write}[name]

    def run_script(self, name, argv, *steps, allowed=READ_CHANGES, **hooks):
        """Run one command in-process and check the output contract; return (exit code,
        envelope, network, stdout text)."""
        network = hooks.pop("network", None) or FakeNetwork(*steps)
        hooks.setdefault("home", str(self.home))
        hooks.setdefault("clock", FakeClock())
        hooks.setdefault("wall", lambda: WALL)
        hooks.setdefault("resolver", FakeResolver())
        hooks.setdefault("cwd", str(self.temp))
        out, err, before = io.StringIO(), io.StringIO(), tree_state(self.temp)
        sleep = mock.patch("time.sleep", side_effect=AssertionError("sleep"))
        with contextlib.redirect_stderr(err), sleep:
            code = self.script(name).run(list(argv), out=out, connection=network, **hooks)
        moved = changed(before, tree_state(self.temp), self.home)
        stray = [p for p in moved if not any(fnmatch.fnmatch(p, pattern) for pattern in allowed)]
        self.assertEqual(stray, [], "only the documented paths change")
        text = out.getvalue()
        return code, self.check_output(code, text, err.getvalue(), name), network, text

    def run_rest(self, argv, *steps, **hooks):
        return self.run_script("rest", argv, *steps, **hooks)

    def check_output(self, code, text, err, name="rest", event=True):
        """The output contract of every run; return the parsed result envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertTrue(text.endswith("\n"))
        lines = text[:-1].split("\n")
        claimed = [line for line in lines if '"event":"claimed"' in line]
        self.assertEqual(len(lines), (2 if event else 1) + len(claimed), text)
        self.assertTrue(all(32 <= ord(c) <= 126 for c in "".join(lines)), "printable ASCII")
        self.assertLess(len(text), 65536, "stdout stays under 64 KiB")
        self.assertEqual(secret_fragments(text), [], "no piece of a secret is printed")
        self.assertNotIn(FAKE_KEY, text)
        if event:
            first = {"event": "script", "name": "zoom_" + name + ".py", "version": "0.1.0"}
            self.assertEqual(json.loads(lines[0]), dict(first, sha256=digests()))
        envelope = json.loads(lines[-1])
        self.assertEqual(envelope["schema"], "branespace.skill.zoom.result.v1")
        self.assertEqual(envelope["exit"], code)
        if envelope["status"] == "ok":
            self.assertEqual((code, sorted(envelope)), (0, OK_KEYS))
        else:
            self.assertEqual(code, self.rest.ERRORS[envelope["error"]["code"]][0])
            self.assertEqual(sorted(set(envelope) - {"data"}), ERROR_KEYS)
            self.assertFalse(envelope["untrusted"])
            self.check_error(envelope["error"])
        for call in envelope["calls"]:
            self.assertNotRegex(
                json.dumps(call), "[0-9]{8,}|zoom.us/|ajXp", "calls name templates only"
            )
        return envelope

    def check_error(self, failure):
        """One fixed message per code, only the documented extras, no URL, path or Zoom text."""
        code = failure["code"]
        self.assertEqual(failure["message"], self.rest.ERRORS[code][1], failure)
        extras = set(failure) - {"code", "message"}
        self.assertLessEqual(extras, ERROR_EXTRAS.get(code, set()), failure)
        for name in extras:
            value = failure[name]
            items = value if isinstance(value, list) else [value]
            for item in items:
                plain = item is None or type(item) is int or bool(_PLAIN.fullmatch(str(item)))
                self.assertTrue(plain, failure)
        self.assertNotIn("private-zoom-error-text", json.dumps(failure))

    def assertError(self, result, code, exit_code=None):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        if exit_code is not None:
            self.assertEqual(result[0], exit_code)
        if result[1]["command"] != "check":
            self.assertNotIn("data", result[1], "an error keeps no Zoom data")

    def read_flow(self, *steps, scope=READ_SCOPES):
        """T1 (route A refresh, no rotation) and A1, then the given steps."""
        return (token(scope=scope), user()) + steps

    def credential(self, name="read.json"):
        return json.loads((self.folder / name).read_text())

    def write_file(self, name, value, mode=0o600):
        path = self.folder / name
        os.chmod(str(self.folder), 0o700)
        path.write_bytes(value if isinstance(value, bytes) else (json.dumps(value) + "\n").encode())
        os.chmod(str(path), mode)
        return path


class WriteTestCase(ScriptTestCase):
    """Two turn folders, the write app's credential and the state folder of the home."""

    def setUp(self):
        super().setUp()
        self.write_file("write.json", WRITE_A)
        self.turns = (Turn(self.temp, TURNS[0]), Turn(self.temp, TURNS[1]))
        self.state = Path(self.rest.STORE.state_path(str(self.home)))

    def run_review(self, argv, *steps, turn=0, wall=WALL, allowed=REVIEW_CHANGES, **hooks):
        hooks = dict(self.turns[turn].hooks("zoom_review.py"), **hooks)
        return self.run_script("review", argv, *steps, allowed=allowed, wall=lambda: wall, **hooks)

    def run_write(self, argv, *steps, turn=1, wall=WALL + 60, allowed=STATE_CHANGES, **hooks):
        hooks = dict(self.turns[turn].hooks("zoom_write.py"), **hooks)
        return self.run_script("write", argv, *steps, allowed=allowed, wall=lambda: wall, **hooks)

    def records(self, folder="receipts"):
        path = self.state / folder
        found = sorted(path.glob("*.json")) if path.is_dir() else []
        return [json.loads(item.read_text()) for item in found]

    def state_key(self):
        """The 32 bytes of the state folder's state.key."""
        return bytes.fromhex((self.state / "state.key").read_text(encoding="ascii")[:64])


def fresh_scripts():
    """New instances of all three entry scripts, for tests that replace module functions."""
    return fresh("rest"), fresh("review"), fresh("write")


def turn_id():
    return str(uuid.UUID(int=0x1234))
