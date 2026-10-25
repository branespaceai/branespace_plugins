"""Stubs for the helper's tests: a keyring, Intuit's endpoints, hidden prompts and a home folder.

Nothing here touches the network, a real keyring or the user's home folder. Standard library
only and Python 3.9 syntax, like the helper itself.
"""

import contextlib
import email.message
import importlib.util
import io
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest
import unittest.mock
import urllib.error
from pathlib import Path

HELPER = Path(__file__).resolve().parents[1] / "tools" / "qbo_session.py"

# Fake values with the shapes the helper checks, built so that the repository's secret scan
# matches none of them.
CLIENT_ID = "ABfakeClientId0123456789"
CLIENT_SECRET = "fakeClientSecret0123456789"
REFRESH = "RTfake" + "0123456789" * 4
NEW_REFRESH = "RTnew" + "9876543210" * 4
ACCESS = "ATfake." + "abcdefghij" * 10 + "-_"
NEW_ACCESS = "ATnew." + "klmnopqrst" * 10 + "-_"
CODE = "AB11fakeAuthCode0123456789"
REALM = "9130355047398462"
SECRETS = (CLIENT_SECRET, CLIENT_ID + ":" + CLIENT_SECRET, REFRESH, NEW_REFRESH, ACCESS,
           NEW_ACCESS, CODE)


def load_helper():
    """The helper as a fresh module, loaded by its path, never run as a program."""
    name = f"qbo_session_under_test_{id(object())}"
    spec = importlib.util.spec_from_file_location(name, str(HELPER))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_helper_tests_under_python_3_9():
    """Run the helper's tests under a Python 3.9, or return None when there is none: python3.9 on
    the PATH or the macOS Command Line Tools' copy, never the /usr/bin/python3 stub, which offers
    to install those tools when they are missing."""
    for path in (shutil.which("python3.9"),
                 "/Library/Developer/CommandLineTools/usr/bin/python3.9"):
        if path and os.access(path, os.X_OK):
            environment = {key: value for key, value in os.environ.items()
                           if key != "PYTHONPATH"}
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            return subprocess.run([path, "-B", "-m", "unittest", "tests.test_helper_session",
                                   "tests.test_setup.HelperPromiseTests"],
                                  cwd=str(HELPER.parents[1]), env=environment,
                                  capture_output=True, text=True, timeout=300, check=False)
    return None


class FakeKeyring:
    """The macOS security tool or Linux's secret-tool, as the helper calls them."""

    def __init__(self, module, keep_writes=True):
        self.module = module
        self.items = {}
        self.calls = []
        self.keep_writes = keep_writes
        # An exception to raise on a write, as when the process is killed during it.
        self.raise_on_write = None

    def __call__(self, command, stdin):
        self.calls.append((list(command), stdin))
        if self.raise_on_write is not None and command[1:2] in (["-i"], ["store"]):
            raise self.raise_on_write
        if command[0] == self.module.SECURITY:
            return self._security(command, stdin)
        if command[0] == self.module.SECRET_TOOL:
            return self._secret_tool(command, stdin)
        raise AssertionError(f"unexpected program: {command!r}")

    def _done(self, command, code=0, out=""):
        return subprocess.CompletedProcess(command, code, out, "")

    def _security(self, command, stdin):
        if command[1:2] == ["-i"]:
            words = shlex.split(stdin)
            assert words[0] == "add-generic-password", words
            account, value = words[words.index("-a") + 1], words[words.index("-w") + 1]
            assert words[words.index("-T") + 1] == "", words
            if self.keep_writes:
                self.items[(words[words.index("-s") + 1], account)] = value
            return self._done(command)
        key = (command[command.index("-s") + 1], command[command.index("-a") + 1])
        if command[1] == "find-generic-password":
            if key not in self.items:
                return self._done(command, 44)
            return self._done(command, 0, self.items[key] + "\n")
        if command[1] == "delete-generic-password":
            return self._done(command, 0 if self.items.pop(key, None) else 44)
        raise AssertionError(f"unexpected security command: {command!r}")

    def _secret_tool(self, command, stdin):
        key = (command[command.index("service") + 1], command[command.index("account") + 1])
        if command[1] == "store":
            if self.keep_writes:
                self.items[key] = stdin
            return self._done(command)
        if command[1] == "lookup":
            return self._done(command, 0, self.items[key]) if key in self.items else \
                self._done(command, 1)
        if command[1] == "clear":
            self.items.pop(key, None)
            return self._done(command)
        raise AssertionError(f"unexpected secret-tool command: {command!r}")


class FakeReply:
    def __init__(self, status, body, headers):
        self.status, self.body, self.headers, self.closed = status, body, headers, False

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]

    def close(self):
        self.closed = True


def headers(**values):
    message = email.message.Message()
    for name, value in values.items():
        message[name] = value
    return message


def reply(status=200, body=b"", tid="1-abc-def"):
    """A reply, or for a status of 300 or more the HTTPError that urllib raises."""
    if isinstance(body, dict):
        body = json.dumps(body).encode("ascii")
    if status >= 300:
        return urllib.error.HTTPError("https://example.invalid/", status, "error",
                                      headers(intuit_tid=tid), io.BytesIO(body))
    return FakeReply(status, body, headers(intuit_tid=tid))


def tokens(access=NEW_ACCESS, refresh=NEW_REFRESH, **extra):
    answer = {"access_token": access, "refresh_token": refresh, "token_type": "bearer",
              "expires_in": 3600, "x_refresh_token_expires_in": 8640000,
              "x_refresh_token_hard_expires_in": 157680000}
    answer.update(extra)
    return answer


class FakeOpener:
    """Intuit's endpoints: each request takes the next queued reply or raises the next error."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        # Called before each request is answered, to look at the folder at that moment.
        self.before_each = None

    def open(self, request, timeout=None):
        if self.before_each is not None:
            self.before_each()
        self.requests.append({"url": request.full_url, "method": request.get_method(),
                              "headers": dict(request.header_items()), "data": request.data,
                              "timeout": timeout})
        if not self.replies:
            raise AssertionError(f"no reply queued for {request.full_url}")
        answer = self.replies.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


class HelperTestCase(unittest.TestCase):
    """A fresh helper per test, a temporary home folder, stubs for everything outside."""

    platform = "darwin"

    def setUp(self):
        self.module = load_helper()
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.folder = self.home / ".config" / "brane-quickbooks"
        patcher = unittest.mock.patch.dict(os.environ, {"HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        # The helper refuses to contact Intuit while these are set; patch.dict restores them.
        for name in ("SSL_CERT_FILE", "SSL_CERT_DIR", "SSLKEYLOGFILE"):
            os.environ.pop(name, None)
        self.keyring = FakeKeyring(self.module)
        self.opener = FakeOpener()
        self.answers = []
        self.prompts = []
        self.terminal = True
        self.module._run = self.keyring
        self.module.OPENER = self.opener
        self.module._ask = self._ask
        self.module._interactive = lambda: self.terminal
        self.module.PLATFORM = self.platform
        self.now = int(time.time())
        self.module._now = lambda: self.now

    def _ask(self, prompt):
        self.prompts.append(prompt)
        if not self.answers:
            raise AssertionError(f"no answer queued for {prompt!r}")
        return self.answers.pop(0)

    def run_helper(self, *argv, answers=(), replies=()):
        """Run main() once; return (exit code, everything it printed)."""
        self.answers[:] = list(answers)
        self.opener.replies.extend(replies)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.module.main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def store(self, account, value):
        self.keyring.items[(self.module.SERVICE, account)] = value

    def saved(self, account):
        return self.keyring.items.get((self.module.SERVICE, account))

    def with_client(self, env="sandbox"):
        self.store(env + "-client", CLIENT_ID + ":" + CLIENT_SECRET)

    def connected(self, env="sandbox"):
        """Client credentials and a saved refresh token for REALM."""
        self.with_client(env)
        self.store(env + "-" + REALM, REFRESH)

    def assert_no_secret(self, text):
        for secret in SECRETS:
            self.assertNotIn(secret, text)

    def assert_no_secret_in_argv(self):
        for command, _ in self.keyring.calls:
            for argument in command:
                for secret in SECRETS:
                    self.assertNotIn(secret, argument, command)
