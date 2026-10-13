"""The strict parser, the value rules, the self-check and sealed child processes."""

from __future__ import annotations

import contextlib
import errno
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.fakes import (
    OAUTH_CREDENTIAL,
    PROJECT,
    TASK,
    WORKSPACE,
    FakeClock,
    FakeOpener,
    ScriptTestCase,
    digests,
    disk_state,
    make_home,
    secret_fragments,
    tree_state,
    working_folder,
)
from tests.support import FETCH, MODEL, SCRIPT, SIGNIN, load_script, sample_next

# File-system calls that a refusal before any file access must never make.
FILE_CALLS = ("open", "listdir", "scandir", "stat", "lstat", "fstat", "getcwd", "read")
COMMANDS = ["check", "whoami", "workspaces", "projects", "project", "sections", "tasks", "task"]
COMMANDS += ["subtasks", "stories", "attachments", "attachment-text", "sign-in"]


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.asana = load_script()

    def refused(self, argv, option=None):
        with self.assertRaises(self.asana.Failure) as caught:
            self.asana.parse(argv)
        self.assertEqual(caught.exception.code, "bad_arguments", argv)
        if option is not None:
            self.assertEqual(caught.exception.extra, {"option": option}, argv)
        return caught.exception

    def test_the_form_table_is_the_documented_set(self):
        self.assertEqual(list(self.asana.FORMS), COMMANDS)
        self.assertEqual(
            self.asana.PAGING,
            ("workspaces", "projects", "sections", "tasks", "subtasks", "stories", "attachments"),
        )
        self.assertEqual(self.asana.USER_ONLY, ("sign-in",))

    def test_valid_forms_parse(self):
        parse = self.asana.parse
        self.assertEqual(parse(["check"]), ("check", {}))
        self.assertEqual(
            parse(["projects", "--workspace=" + WORKSPACE])[1], {"workspace": WORKSPACE}
        )
        self.assertEqual(
            parse(["tasks", "--project=" + PROJECT, "--filter=incomplete"])[0], "tasks"
        )
        options = parse(["stories", "--task=" + TASK, "--kind=comments", "--order=newest"])[1]
        self.assertEqual(options, {"task": TASK, "kind": "comments", "order": "newest"})
        self.assertEqual(parse(["workspaces", "--pages=4"])[1]["pages"], "4")
        nxt = sample_next("stories")
        self.assertEqual(parse(["stories", "--next=" + nxt, "--pages=2"])[1]["next"], nxt)
        attachment = ["attachment-text", "--task=" + TASK, "--attachment=" + TASK]
        self.assertEqual(parse(attachment)[1], {"task": TASK, "attachment": TASK})

    def test_unknown_or_missing_command_is_refused(self):
        for argv in (
            [],
            ["Check"],
            ["help"],
            ["--task=" + TASK],
            ["edit"],
            ["comment"],
            ["search"],
        ):
            self.refused(argv)
        for argv in (["create"], ["review"], ["resolve"], ["signin"], ["sign_in"], ["me"]):
            self.refused(argv)

    def test_repeated_option_is_refused_not_last_wins(self):
        self.refused(["task", "--task=" + TASK, "--task=" + TASK], option="task")
        self.refused(["workspaces", "--pages=2", "--pages=3"], option="pages")

    def test_split_form_abbreviation_and_positionals_are_refused(self):
        self.refused(["task", "--task", TASK], option="task")
        self.refused(["task", "--tas=" + TASK], option="tas")
        self.refused(["task", TASK])
        self.refused(["task", "--TASK=" + TASK])
        self.refused(["task", "-t=" + TASK])
        self.refused(["stories", "--task=" + TASK, "--kind", "comments"], option="kind")

    def test_options_follow_the_documented_order(self):
        self.refused(
            ["stories", "--task=" + TASK, "--order=newest", "--kind=comments"], option="kind"
        )
        self.refused(["stories", "--kind=comments", "--task=" + TASK], option="kind")
        self.refused(["workspaces", "--pages=2", "--next=" + sample_next("workspaces")])
        self.refused(["tasks", "--project=" + PROJECT, "--next=" + sample_next("tasks")])
        self.refused(["tasks", "--next=" + sample_next("tasks"), "--filter=incomplete"])
        self.refused(["check", "--pages=2"], option="pages")
        self.refused(["task", "--task=" + TASK, "--pages=2"], option="pages")
        self.refused(["projects"], option="workspace")
        self.refused(["attachment-text", "--task=" + TASK], option="attachment")
        self.refused(["sign-in", "--pages=2"], option="pages")

    def test_no_option_names_a_token_path_url_field_or_write(self):
        for option in ("token", "path", "url", "host", "fields", "query", "name", "notes", "text"):
            self.refused(["task", "--task=" + TASK, f"--{option}=x"], option=option)
        for option in ("confirm", "expect", "completed", "assignee", "due"):
            self.refused(["task", "--task=" + TASK, f"--{option}=x"], option=option)

    def test_gids_are_opaque_and_path_safe(self):
        for value in ("1", "a" * 128, "1200000000000002", "a-b_C9", "-", "_"):
            self.asana.parse(["task", "--task=" + value])
        for value in (
            "",
            "a" * 129,
            "1/2",
            "1.2",
            "..",
            "1 2",
            "1%2F2",
            "12?x",
            "12#",
            "\u0661\u0662",
            "caf\u00e9",
            "1\n",
            "https://app.asana.com/0/1/2",
        ):
            for command, option in (("task", "task"), ("project", "project")):
                self.refused([command, f"--{option}={value}"], option=option)
            self.refused(["projects", "--workspace=" + value], option="workspace")

    def test_fixed_values_take_only_their_one_word(self):
        self.asana.parse(["tasks", "--project=" + PROJECT, "--filter=incomplete"])
        for value in ("all", "completed", "Incomplete", "incomplete ", ""):
            self.refused(["tasks", "--project=" + PROJECT, "--filter=" + value], option="filter")
        for value in ("all", "activity", "comment", "COMMENTS"):
            self.refused(["stories", "--task=" + TASK, "--kind=" + value], option="kind")
        for value in ("oldest", "new", "asc", "false"):
            self.refused(["stories", "--task=" + TASK, "--order=" + value], option="order")

    def test_pages_is_two_to_four(self):
        for value in ("2", "3", "4"):
            self.asana.parse(["workspaces", "--pages=" + value])
        for value in ("1", "5", "0", "02", "10", "", "2 ", "\u0663"):
            self.refused(["workspaces", "--pages=" + value], option="pages")

    def test_next_has_the_signed_shape_of_its_own_command(self):
        for command in self.asana.PAGING:
            self.asana.parse([command, "--next=" + sample_next(command)])
        good = sample_next("tasks")
        for value in (
            sample_next("subtasks"),
            good.replace("-2.", "-1.", 1),
            good.replace("-2.", "-11.", 1),
            good.replace("-2.", "-01.", 1),
            good[:-1],
            good + "B",
            good.replace(".e30", ".e3=", 1),
            "tasks-2." + "A" * 7601 + "." + "B" * 22,
        ):
            self.refused(["tasks", "--next=" + value], option="next")
        self.asana.parse(["tasks", "--next=" + good.replace("-2.", "-10.", 1)])

    def test_every_argument_is_at_most_8192_bytes(self):
        self.asana.parse(["task", "--task=" + "a" * 128])
        with mock.patch.object(self.asana, "MAX_ARGUMENT", 20):
            self.refused(["task", "--task=" + "a" * 14], option="task")
            self.asana.parse(["task", "--task=" + "a" * 13])
        self.assertEqual(self.asana.MAX_ARGUMENT, 8192)


class PrefixTests(unittest.TestCase):
    def setUp(self):
        self.asana = load_script()

    def test_prefix_needs_isolated_no_site_no_bytecode_and_3_9(self):
        ok, good = self.asana.prefix_ok, SimpleNamespace(isolated=1, no_site=1)
        self.assertTrue(ok(good, True, (3, 9, 6)))
        self.assertTrue(ok(good, True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=0, no_site=1), True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=1, no_site=0), True, (3, 14, 5)))
        self.assertFalse(ok(good, False, (3, 14, 5)))
        self.assertFalse(ok(good, True, (3, 8, 18)))
        self.assertFalse(ok(SimpleNamespace(), True, (3, 14, 5)))

    def test_refused_variables(self):
        refused = self.asana.refused_variable
        for name in self.asana.REFUSED_NAMES + ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_X"):
            self.assertEqual(refused(["HOME", "PATH", name]), name)
        for name in ("DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH", "DYLD_X"):
            self.assertEqual(refused(["PATH", name]), name)
        sealed = ["HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "PWD", "TMPDIR"]
        self.assertIsNone(refused(sealed + ["SSLKEYLOGFILE", "XDG_CONFIG_HOME", "OLD_LD_X"]))
        self.assertEqual(
            self.asana.REFUSED_NAMES,
            ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
            + ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR"),
        )
        self.assertEqual(self.asana.REFUSED_PREFIXES, ("LD_", "DYLD_"))

    def test_self_check_order_and_codes(self):
        asana, home = self.asana, os.path.realpath(tempfile.gettempdir())
        account = SimpleNamespace(pw_dir=home)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(asana, "prefix_ok", return_value=True))
            stack.enter_context(mock.patch.object(asana.pwd, "getpwuid", return_value=account))
            stack.enter_context(mock.patch.dict(os.environ, {"HOME": home}, clear=True))
            self.assertIsNone(asana.self_check())
            os.environ["HOME"] = home + "/elsewhere"
            failure = asana.self_check()
            self.assertEqual(
                (failure.code, failure.extra), ("unexpected_environment", {"variable": "HOME"})
            )
            os.environ.update(HOME=home, OPENSSL_CONF="/x")
            self.assertEqual(asana.self_check().extra, {"variable": "OPENSSL_CONF"})
            del os.environ["OPENSSL_CONF"]
            with mock.patch.object(asana, "pwd", None):
                self.assertEqual(asana.self_check().code, "unsupported_platform")
            with mock.patch.object(asana.os, "name", "nt"):
                self.assertEqual(asana.self_check().code, "unsupported_platform")
            self.assertIn("only on a POSIX system", asana.ERRORS["unsupported_platform"][1])
            asana.prefix_ok.return_value = False
            self.assertEqual(asana.self_check().code, "bad_prefix")

    def test_the_terminal_check_needs_both_stdin_and_stdout(self):
        for terminals, expected in (
            ({0, 1}, True),
            ({0, 1, 2}, True),
            ({0, 2}, False),
            ({1, 2}, False),
            ({0}, False),
            ({1}, False),
            (set(), False),
        ):
            isatty = lambda fd, terminals=terminals: fd in terminals  # noqa: E731
            with mock.patch.object(self.asana.os, "isatty", side_effect=isatty):
                self.assertEqual(bool(self.asana.terminal_ok()), expected, terminals)

    def test_sign_in_asks_with_getpass_unless_a_test_injects_the_question(self):
        context = self.asana._Context(None, lambda: 0.0, None, None, "sign-in", 0, {})
        self.assertIs(context.ask, self.asana.getpass.getpass, "typed values are never echoed")
        self.assertIs(context.terminal, self.asana.terminal_ok)


class LocalRefusalTests(ScriptTestCase):
    def run_watched(self, argv, refusal=None):
        """Run with every file-system call watched; return (code, envelope, calls)."""
        out, err, opener = io.StringIO(), io.StringIO(), FakeOpener()
        before = disk_state(self.temp)
        with contextlib.ExitStack() as stack:
            stack.enter_context(working_folder(self.work))
            stack.enter_context(contextlib.redirect_stderr(err))
            spies = {
                name: stack.enter_context(
                    mock.patch.object(self.asana.os, name, wraps=getattr(os, name))
                )
                for name in FILE_CALLS
            }
            code = self.asana.run(
                argv,
                out=out,
                opener=opener,
                clock=FakeClock(),
                home=str(self.home),
                refusal=refusal,
            )
        calls = {name: spy.call_args_list for name, spy in spies.items() if spy.called}
        self.assertEqual(opener.requests, [])
        self.assertEqual(disk_state(self.temp), before, "a refusal writes nothing")
        envelope = self.check_output(code, out.getvalue(), err.getvalue(), event=refusal is None)
        return code, envelope, calls

    def test_bad_arguments_stop_before_any_file_or_network_access(self):
        for argv in (
            ["task", "--task=" + TASK, "--token=x"],
            ["task", "--task=1/2"],
            ["workspaces", "--pages=5"],
            ["stories", "--task=" + TASK, "--kind=all"],
        ):
            exit_code, envelope, calls = self.run_watched(argv)
            self.assertEqual((exit_code, envelope["error"]["code"]), (2, "bad_arguments"))
            self.assertEqual(calls, {}, "no file is touched before the arguments parse")
            self.assertEqual(envelope["calls"], [])

    def test_a_refusal_prints_only_its_result_line(self):
        for failure in (
            self.asana.Failure("bad_prefix"),
            self.asana.Failure("unexpected_environment", variable="OPENSSL_CONF"),
            self.asana.Failure("unsupported_platform"),
        ):
            code, envelope, calls = self.run_watched(["check"], refusal=failure)
            self.assertEqual((code, envelope["error"]["code"]), (2, failure.code))
            self.assertEqual(calls, {})


# Runs in the child before the script, which then sees the same flags and sealed environment but
# cannot open a connection or look up a name: any attempt ends the child with exit code 99. With
# "home" the account home is reported as HOME, so a disposable home can stand in for the account.
GUARD = """\
import os, socket, sys
def _blocked(*arguments, **keywords):
    sys.stderr.write("a script test tried to use the network\\n")
    raise SystemExit(99)
class _BlockedSocket(socket.socket):
    def __init__(self, *arguments, **keywords):
        _blocked()
socket.socket = _BlockedSocket
for _name in ("create_connection", "getaddrinfo", "gethostbyname"):
    setattr(socket, _name, _blocked)
if sys.argv[1] == "home":
    import pwd
    class _Account:
        pw_dir = os.environ.get("HOME")
    pwd.getpwuid = lambda uid: _Account
_path = sys.argv[2]
sys.argv = sys.argv[2:]
with open(_path, encoding="ascii") as _source:
    _code = compile(_source.read(), _path, "exec")
exec(_code, {"__name__": "__main__", "__file__": _path})
"""


class SealedProcessTests(unittest.TestCase):
    """Run 0600 copies of the scripts as Core would: env -i style, -I -S -B, cwd=<turn>/work,
    stdin empty and no terminal. By default the child runs behind GUARD; exact=True runs the
    exact command line instead, only on paths that refuse before any network module loads."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="asana-skill-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        skill = self.temp / "turn" / "inputs" / ("skill-" + "0123456789abcdef" * 2)
        skill.mkdir(parents=True)
        self.work = self.temp / "turn" / "work"
        self.work.mkdir()
        for source in (SCRIPT, MODEL, FETCH, SIGNIN):
            shutil.copyfile(str(source), str(skill / source.name))
            os.chmod(str(skill / source.name), 0o600)
        self.script = skill / SCRIPT.name

    def start(self, arguments, home, flags=("-I", "-S", "-B"), extra=None, exact=False):
        environment = {"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C"}
        environment.update(LC_ALL="C", TMPDIR=str(self.temp))
        environment.update(extra or {})
        entry = [str(self.script)] if exact else ["-c", GUARD, "home", str(self.script)]
        return subprocess.Popen(
            [sys.executable, *flags, *entry, *arguments],
            cwd=str(self.work),
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def finish(self, process, before):
        stdout, stderr = process.communicate(timeout=60)
        self.assertEqual(stderr, b"", "stderr stays empty")
        self.assertEqual(tree_state(self.temp), before, "no state is kept")
        text = stdout.decode("ascii")
        self.assertEqual(secret_fragments(text), [])
        lines = [json.loads(line) for line in text.splitlines()]
        return process.returncode, lines

    def launch(self, arguments, home, **keywords):
        before = tree_state(self.temp)
        return self.finish(self.start(arguments, home, **keywords), before)

    def test_the_guard_blocks_the_network_in_the_child(self):
        probe = self.temp / "probe.py"
        for program in ("socket.getaddrinfo('localhost', 9)", "socket.socket()"):
            probe.write_text(f"import socket\n{program}\n", encoding="ascii")
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", GUARD, "real", str(probe)],
                env={"PATH": "/usr/bin:/bin"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 99, program)
            self.assertIn(b"tried to use the network", result.stderr, program)

    def test_check_passes_with_private_files(self):
        home = make_home(self.temp / "private")
        code, lines = self.launch(["check"], home)
        self.assertEqual(code, 0, lines)
        copies = [self.script.parent / path.name for path in (SCRIPT, MODEL, FETCH, SIGNIN)]
        values = [hashlib.sha256(path.read_bytes()).hexdigest() for path in copies]
        expected = dict(digests())
        expected.update(sha256=values[0], model_sha256=values[1], fetch_sha256=values[2])
        expected["signin_sha256"] = values[3]
        self.assertEqual(lines[0], expected)
        data = lines[-1]["data"]
        self.assertTrue(data["isolated"] and data["no_site"] and data["dont_write_bytecode"])
        self.assertEqual((data["credential"], data["policy"]), ("ok", "ok"))
        self.assertEqual(data["credential_kind"], "personal_access_token")
        self.assertEqual(data["tls_minimum"], "TLSv1_2")
        self.assertEqual(
            sorted(p.name for p in self.script.parent.iterdir()), sorted(p.name for p in copies)
        )

    def test_check_reports_unsafe_missing_and_oauth_files(self):
        cases = (
            (make_home(self.temp / "shared", token_mode=0o644), 3, "credential_unsafe"),
            (self.temp / "nobody", 3, "credential_missing"),
            (make_home(self.temp / "nopolicy", without=("policy",)), 3, "policy_missing"),
            (make_home(self.temp / "oauth", credential=OAUTH_CREDENTIAL), 0, None),
        )
        for home, exit_code, error in cases:
            (self.temp / "nobody").mkdir(exist_ok=True)
            code, lines = self.launch(["check"], home)
            self.assertEqual(code, exit_code, lines)
            self.assertEqual(lines[-1].get("error", {}).get("code"), error)

    def test_sign_in_without_a_terminal_refuses_and_writes_nothing(self):
        home = make_home(self.temp / "no-terminal", without=("token",))
        code, lines = self.launch(["sign-in"], home)
        self.assertEqual((code, lines[-1]["error"]["code"]), (2, "terminal_required"))
        self.assertEqual(lines[-1]["calls"], [])

    def test_the_setup_listing_without_a_policy_refuses_without_a_terminal(self):
        home = make_home(self.temp / "setup", without=("policy",))
        for arguments in (["workspaces"], ["projects", "--workspace=" + WORKSPACE]):
            code, lines = self.launch(arguments, home)
            self.assertEqual((code, lines[-1]["error"]["code"]), (3, "policy_missing"))
            self.assertEqual(lines[-1]["calls"], [])

    def test_missing_prefix_flags_are_refused(self):
        home = make_home(self.temp / "flags")
        # Without -B the interpreter itself writes bytecode, so its cache lives elsewhere.
        outside = Path(tempfile.mkdtemp(prefix="asana-skill-pycache-")).resolve()
        self.addCleanup(shutil.rmtree, str(outside), True)
        cache = "pycache_prefix=" + str(outside / "pycache")
        for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache), ("-B",)):
            code, lines = self.launch(["check"], home, flags=flags, exact=True)
            self.assertEqual(len(lines), 1, "no script line before the refusal")
            self.assertEqual((code, lines[0]["error"]["code"]), (2, "bad_prefix"), flags)

    def test_refused_variables_are_named_without_their_values(self):
        home = make_home(self.temp / "variables")
        names = load_script().REFUSED_NAMES + ("LD_LIBRARY_PATH", "LD_BRANESPACE_TEST")
        names += ("DYLD_BRANESPACE_TEST",)
        for name in names:
            value = str(self.temp / ("value-" + name.lower()))
            code, lines = self.launch(["check"], home, extra={name: value}, exact=True)
            self.assertEqual(len(lines), 1, name)
            error = lines[0]["error"]
            self.assertEqual(
                (code, error["code"], error["variable"]), (2, "unexpected_environment", name)
            )
            self.assertNotIn("value-", json.dumps(lines))

    def test_openssl_conf_is_not_read_before_the_refusal(self):
        """OpenSSL 3 reads OPENSSL_CONF as soon as ssl or hashlib loads. Here the variable names
        a FIFO: if anything opened it for reading, a writer could open it too."""
        home = make_home(self.temp / "fifo")
        fifo = self.temp / "openssl.cnf"
        os.mkfifo(str(fifo), 0o600)
        before = tree_state(self.temp)
        process = self.start(["check"], home, extra={"OPENSSL_CONF": str(fifo)}, exact=True)
        opened, deadline = False, time.monotonic() + 30
        while process.poll() is None and time.monotonic() < deadline:
            try:
                handle = os.open(str(fifo), os.O_WRONLY | os.O_NONBLOCK)
            except OSError as error:
                if error.errno != errno.ENXIO:
                    raise
                time.sleep(0.01)
                continue
            opened = True
            os.write(handle, b"\n")
            os.close(handle)
        code, lines = self.finish(process, before)
        self.assertFalse(opened, "OpenSSL read OPENSSL_CONF before the script refused")
        self.assertEqual((code, lines[-1]["error"]["code"]), (2, "unexpected_environment"))

    def test_home_must_be_the_account_home(self):
        home = make_home(self.temp / "not-the-account")
        code, lines = self.launch(["check"], home, exact=True)
        self.assertEqual(len(lines), 1)
        error = lines[0]["error"]
        self.assertEqual(
            (code, error["code"], error["variable"]), (2, "unexpected_environment", "HOME")
        )

    def test_local_refusals_never_reach_the_network(self):
        home = make_home(self.temp / "local")
        for arguments, exit_code, error in (
            (["task", "--task=1/2"], 2, "bad_arguments"),
            (["workspaces", "--pages=9"], 2, "bad_arguments"),
            (["project", "--project=1200000000000099"], 5, "outside_allowlist"),
            (["projects", "--workspace=1100000000000099"], 5, "outside_allowlist"),
        ):
            code, lines = self.launch(arguments, home)
            self.assertEqual((code, lines[-1]["error"]["code"]), (exit_code, error))
            self.assertEqual(lines[-1]["calls"], [])

    def test_a_network_command_reaches_the_guard_and_prints_nothing_else(self):
        home = make_home(self.temp / "network")
        process = self.start(["whoami"], home)
        stdout, stderr = process.communicate(timeout=60)
        self.assertEqual(process.returncode, 99)
        self.assertIn(b"tried to use the network", stderr)
        self.assertEqual(len(stdout.decode("ascii").splitlines()), 1, "only the script line")
        self.assertEqual(secret_fragments(stdout.decode("ascii") + stderr.decode("ascii")), [])


if __name__ == "__main__":
    unittest.main()
