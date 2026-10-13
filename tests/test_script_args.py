"""The strict parser, the link and id rules, and the sealed interpreter prefix."""

from __future__ import annotations

import contextlib
import errno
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
    FAKE_TOKEN,
    KEY,
    VERSION,
    FakeClock,
    FakeOpener,
    ScriptTestCase,
    make_home,
    make_turn,
    token_fragments,
    tree_state,
)
from tests.support import load_script

LINK = "https://www.figma.com/design/" + KEY + "/Orbit"
# File-system calls that a refusal before any file access must never make.
FILE_CALLS = ("open", "listdir", "scandir", "stat", "lstat", "fstat", "getcwd")


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.figma = load_script()

    def refused(self, argv, code="bad_arguments"):
        with self.assertRaises(self.figma.Failure) as caught:
            self.figma.parse(argv)
        self.assertEqual(caught.exception.code, code, argv)
        return caught.exception

    def test_the_command_table_is_the_documented_set(self):
        self.assertEqual(
            sorted(self.figma.COMMANDS),
            ["check", "comments", "meta", "node", "render", "tree", "versions", "whoami"],
        )

    def test_valid_forms_parse(self):
        parse = self.figma.parse
        self.assertEqual(parse(["check"]), ("check", {}))
        self.assertEqual(parse(["tree", "--file=" + KEY, "--version=" + VERSION])[1]["file"], KEY)
        _, options = parse(["node", "--version=7", "--node=1-2", "--file=" + KEY])
        self.assertEqual(options["node"], "1:2")
        _, options = parse(["versions", "--file=" + KEY, "--page-size=50", "--after=12"])
        self.assertEqual((options["page-size"], options["after"]), ("50", "12"))
        _, options = parse(["render", "--file=K", "--version=V", "--node=I1:2;3:4", "--scale=2"])
        self.assertEqual((options["node"], options["scale"]), ("I1:2;3:4", "2"))

    def test_unknown_or_missing_command_is_refused(self):
        for argv in ([], ["Check"], ["help"], ["--file=" + KEY], ["publish"], ["delete"]):
            self.refused(argv)

    def test_repeated_option_is_refused_not_last_wins(self):
        self.refused(["meta", "--file=" + KEY, "--file=OtherKey"])
        self.refused(["tree", "--file=" + KEY, "--version=1", "--version=2"])

    def test_split_form_abbreviation_and_positionals_are_refused(self):
        self.refused(["meta", "--file", KEY])
        self.refused(["tree", "--file", KEY, "--version", VERSION])
        self.refused(["meta", "--fi=" + KEY])
        self.refused(["meta", KEY])
        self.refused(["whoami", "extra"])
        self.refused(["meta", "-f=" + KEY])
        self.refused(["meta", "--FILE=" + KEY])

    def test_no_option_names_a_token_path_url_host_header_method_or_format(self):
        for option in ("token", "path", "url", "host", "header", "method", "format", "out"):
            self.refused(["whoami", f"--{option}=x"])
            self.refused(
                ["render", "--file=K", "--version=V", "--node=1:2", "--scale=1"] + [f"--{option}=x"]
            )

    def test_required_options_and_cursor_rules(self):
        self.refused(["meta"])
        self.refused(["tree", "--file=" + KEY])
        self.refused(["node", "--file=" + KEY, "--version=" + VERSION])
        self.refused(["render", "--file=K", "--version=V", "--node=1:2"])
        self.refused(["versions", "--file=K", "--before=1", "--after=2"])

    def test_page_size_is_one_to_fifty(self):
        for value in ("1", "9", "20", "49", "50"):
            self.figma.parse(["versions", "--file=K", "--page-size=" + value])
        for value in ("0", "51", "60", "100", "01", "-1", "1.0", "5 ", "+5", "\u0665"):
            self.refused(["versions", "--file=K", "--page-size=" + value])

    def test_scale_is_one_or_two(self):
        for value in ("0", "3", "0.5", "1x", "2.0", "4", "10"):
            self.refused(["render", "--file=K", "--version=V", "--node=1:2", "--scale=" + value])

    def test_values_are_printable_ascii_without_spaces(self):
        for value in ("", " " + KEY, KEY + " ", "K\u00e9y", "K\tey", "K\ney", "x" * 2049):
            self.refused(["tree", "--file=" + value, "--version=1"])

    def test_keys_versions_and_cursors_are_strict_identifiers(self):
        for value in ("a/b", "a.b", "a:b", "x" * 129, "..", "a%2Fb"):
            self.refused(["tree", "--file=" + value, "--version=1"])
            self.refused(["tree", "--file=K", "--version=" + value])
            self.refused(["versions", "--file=K", "--before=" + value])
        self.figma.parse(["tree", "--file=" + "x" * 128, "--version=a_b-C9"])

    def test_node_ids_are_normalized_and_strict(self):
        for value, expected in (("1:2", "1:2"), ("1-2", "1:2"), ("I12:34;5:6", "I12:34;5:6")):
            options = self.figma.parse(["node", "--file=K", "--version=V", "--node=" + value])[1]
            self.assertEqual(options["node"], expected)
        for value in (
            "1:2:3",
            "a:1",
            "1:2;",
            "1",
            ":",
            "1-2-3",
            "I1:2;3",
            "1:2;x",
            "i1:2",
            "1:-2",
            "\u0661:2",
            "1:" + "2" * 300,
        ):
            self.refused(["node", "--file=K", "--version=V", "--node=" + value])

    def test_meta_accepts_exact_figma_links(self):
        cases = {
            LINK: (KEY, None, None),
            "https://figma.com/file/" + KEY: (KEY, None, None),
            "https://www.figma.com/board/" + KEY + "/Board?node-id=12-34&t=x": (KEY, None, "12:34"),
            "https://www.figma.com:443/design/" + KEY + "/T?node-id=1%3A2#frag": (KEY, None, "1:2"),
            "https://www.figma.com/design/" + KEY + "/branch/Br4nch/T": ("Br4nch", KEY, None),
            "https://WWW.FIGMA.COM/design/" + KEY: (KEY, None, None),
        }
        for link, (key, branch_of, node) in cases.items():
            options = self.figma.parse(["meta", "--file=" + link])[1]
            self.assertEqual(
                options["reference"], {"key": key, "branch_of": branch_of, "link_node": node}
            )
        options = self.figma.parse(["meta", "--file=" + KEY])[1]
        self.assertEqual(options["reference"], {"key": KEY, "branch_of": None, "link_node": None})

    def test_meta_refuses_other_links(self):
        for link in (
            "http://www.figma.com/design/" + KEY,
            "https://figma.com.evil.example/design/" + KEY,
            "https://www.figma.com.evil/design/" + KEY,
            "https://evilfigma.com/design/" + KEY,
            "https://evil.figma.com/design/" + KEY,
            "https://user@www.figma.com/design/" + KEY,
            "https://user:pw@www.figma.com/design/" + KEY,
            "https://www.figma.com:8443/design/" + KEY,
            "https://www.figma.com/proto/" + KEY,
            "https://www.figma.com/design/",
            "https://www.figma.com/design/" + KEY + "/Title/extra",
            "https://www.figma.com/design/a.b/Title",
            "https://www.figma.com/design/" + KEY + "?node-id=1-2&node-id=3-4",
            "https://www.figma.com/design/" + KEY + "?node-id=x",
            "ftp://www.figma.com/design/" + KEY,
            "https://www.figma.com:x/design/" + KEY,
            # Values must be printable ASCII without spaces, links included.
            "https://www.figma.com/design/" + KEY + "/Title with spaces",
            "https://www.figma.com/design/" + KEY + "/T?x=\u202eevil",
            "https://www.figma.com/design/" + KEY + "/T\u200b",
            "https://www.figma.com/design/" + KEY + "/T\tx",
            "https://www.figma.com/design/" + KEY + "/T\u00e9",
        ):
            failure = self.refused(["meta", "--file=" + link], code="bad_link")
            self.assertEqual(failure.extra, {"option": "file"})

    def test_links_are_refused_where_a_key_is_required(self):
        self.refused(["tree", "--file=" + LINK, "--version=1"])
        self.refused(["comments", "--file=" + LINK])


class PrefixTests(unittest.TestCase):
    def test_prefix_needs_isolated_no_site_no_bytecode_and_3_9(self):
        ok = load_script().prefix_ok
        good = SimpleNamespace(isolated=1, no_site=1)
        self.assertTrue(ok(good, True, (3, 9, 6)))
        self.assertTrue(ok(good, True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=0, no_site=1), True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=1, no_site=0), True, (3, 14, 5)))
        self.assertFalse(ok(good, False, (3, 14, 5)))
        self.assertFalse(ok(good, True, (3, 8, 18)))
        self.assertFalse(ok(SimpleNamespace(), True, (3, 14, 5)))


class LocalRefusalTests(ScriptTestCase):
    def run_watched(self, argv, prefix=True):
        """Run in-process with every file-system call watched; return (code, envelope, calls)."""
        out, err, opener = io.StringIO(), io.StringIO(), FakeOpener()
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stderr(err))
            spies = {
                name: stack.enter_context(
                    mock.patch.object(self.figma.os, name, wraps=getattr(os, name))
                )
                for name in FILE_CALLS
            }
            code = self.figma.run(
                argv,
                out=out,
                opener=opener,
                clock=FakeClock(),
                home=str(self.home),
                cwd=str(self.turn / "work"),
                script=str(self.script),
                prefix=prefix,
            )
        calls = {name: spy.call_args_list for name, spy in spies.items() if spy.called}
        self.assertEqual(opener.requests, [])
        return code, self.check_output(code, out.getvalue(), err.getvalue()), calls

    def test_bad_arguments_stop_before_any_file_or_network_access(self):
        result = self.execute(["render", "--file=" + KEY, "--version=" + VERSION], home="relative")
        self.assertError(result, "bad_arguments", 2)
        self.assertEqual(result[2].requests, [])
        self.assertEqual(result[1]["calls"], [])
        self.assertEqual(self.outputs_listing(), [])
        for argv in (
            ["render", "--file=" + KEY, "--version=" + VERSION],
            ["whoami", "--token=x"],
            ["meta", "--file=http://www.figma.com/design/" + KEY],
        ):
            code, envelope, calls = self.run_watched(argv)
            self.assertEqual(code, 2, envelope)
            self.assertEqual(calls, {}, "no file is touched before the arguments parse")

    def test_bad_prefix_is_refused_first(self):
        for argv in (["whoami"], ["check"], ["render", "--file=" + KEY]):
            code, envelope, calls = self.run_watched(argv, prefix=False)
            self.assertEqual((code, envelope["error"]["code"]), (2, "bad_prefix"))
            self.assertEqual(calls, {}, "no file is touched before the prefix check")


# Runs in the child before the script, which then sees the same flags and sealed environment
# but cannot open a connection or look up a name: any attempt ends the child with exit code 99
# and a line on stderr. ssl subclasses socket.socket, so the class is replaced by a subclass.
GUARD = """\
import socket, sys
def _blocked(*arguments, **keywords):
    sys.stderr.write("a script test tried to use the network\\n")
    raise SystemExit(99)
class _BlockedSocket(socket.socket):
    def __init__(self, *arguments, **keywords):
        _blocked()
socket.socket = _BlockedSocket
for _name in ("create_connection", "getaddrinfo", "gethostbyname"):
    setattr(socket, _name, _blocked)
_path = sys.argv[1]
sys.argv = sys.argv[1:]
with open(_path, encoding="ascii") as _source:
    _code = compile(_source.read(), _path, "exec")
exec(_code, {"__name__": "__main__", "__file__": _path})
"""


class SealedProcessTests(unittest.TestCase):
    """Run a 0600 copy of the script as Core would: env -i style, -I -S -B, cwd=<turn>/work.

    By default the child runs the script behind GUARD. exact=True runs the exact command line
    instead; only tests whose path refuses before any network module loads use it."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="figma-skill-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.turn, self.script = make_turn(self.temp)

    def start(self, arguments, home, flags=("-I", "-S", "-B"), extra=None, exact=False):
        environment = {
            "HOME": str(home),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "C",
            "LC_ALL": "C",
            "TMPDIR": str(self.temp),
        }
        environment.update(extra or {})
        entry = [str(self.script)] if exact else ["-c", GUARD, str(self.script)]
        return subprocess.Popen(
            [sys.executable, *flags, *entry, *arguments],
            cwd=str(self.turn / "work"),
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def finish(self, process, before):
        stdout, stderr = process.communicate(timeout=60)
        self.assertEqual(stderr, b"", "stderr stays empty")
        self.assertEqual(tree_state(self.temp, self.turn / "outputs"), before, "no state is kept")
        text = stdout.decode("ascii")
        self.assertNotIn(FAKE_TOKEN, text)
        self.assertEqual(token_fragments(text), [])
        return process.returncode, json.loads(text)

    def launch(self, arguments, home, **keywords):
        before = tree_state(self.temp, self.turn / "outputs")
        return self.finish(self.start(arguments, home, **keywords), before)

    def test_the_guard_blocks_the_network_in_the_child(self):
        probe = self.temp / "probe.py"
        for program in ("socket.getaddrinfo('localhost', 9)", "socket.socket()"):
            probe.write_text(f"import socket\n{program}\n", encoding="ascii")
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", GUARD, str(probe)],
                env={"PATH": "/usr/bin:/bin"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 99, program)
            self.assertIn(b"tried to use the network", result.stderr, program)

    def test_check_reports_a_missing_token(self):
        code, envelope = self.launch(["check"], self.temp / "no-home")
        self.assertEqual((code, envelope["error"]["code"]), (3, "token_missing"))
        self.assertEqual(envelope["data"]["token"], "missing")

    def test_check_refuses_a_shared_token_file(self):
        home = make_home(self.temp / "shared", file_mode=0o644)
        code, envelope = self.launch(["check"], home)
        self.assertEqual((code, envelope["error"]["code"]), (3, "token_unsafe"))

    def test_check_passes_with_a_private_token_in_a_turn_folder(self):
        home = make_home(self.temp / "private")
        code, envelope = self.launch(["check"], home)
        self.assertEqual(code, 0, envelope)
        data = envelope["data"]
        self.assertEqual(
            sorted(data),
            sorted(
                ["python", "isolated", "no_site", "dont_write_bytecode", "utf8_mode"]
                + ["ca_certificates", "token", "turn_folder"]
            ),
        )
        self.assertEqual(data["token"], "ok")
        self.assertTrue(data["turn_folder"])
        self.assertTrue(data["isolated"] and data["no_site"] and data["dont_write_bytecode"])
        self.assertFalse(envelope["untrusted"])

    def test_missing_prefix_flags_are_refused(self):
        home = make_home(self.temp / "flags")
        # Without -B the interpreter itself writes bytecode, so its cache lives outside the
        # folder whose state is compared.
        outside = Path(tempfile.mkdtemp(prefix="figma-skill-pycache-")).resolve()
        self.addCleanup(shutil.rmtree, str(outside), True)
        cache = "pycache_prefix=" + str(outside / "pycache")
        for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache), ("-B",)):
            code, envelope = self.launch(["check"], home, flags=flags, exact=True)
            self.assertEqual((code, envelope["error"]["code"]), (2, "bad_prefix"), flags)
            self.assertEqual(envelope["calls"], [])

    def test_openssl_variables_are_refused_before_anything_else(self):
        home = make_home(self.temp / "openssl")
        for name in load_script()._OPENSSL_ENV:
            extra = {name: str(self.temp / "x")}
            code, envelope = self.launch(["check"], home, extra=extra, exact=True)
            self.assertEqual((code, envelope["error"]["code"]), (2, "bad_prefix"), name)
            self.assertEqual(envelope["calls"], [])
            self.assertNotIn("data", envelope, "the token file is not even checked")

    def test_openssl_conf_is_not_read_before_the_refusal(self):
        """OpenSSL 3 reads OPENSSL_CONF, and loads any module it names, as soon as ssl or
        hashlib loads. Here the variable names a FIFO: if anything opened it for reading, a
        writer could open it too. LibreSSL never reads it, so there the check is weaker."""
        home = make_home(self.temp / "fifo")
        fifo = self.temp / "openssl.cnf"
        os.mkfifo(str(fifo), 0o600)
        before = tree_state(self.temp, self.turn / "outputs")
        extra = {"OPENSSL_CONF": str(fifo)}
        process = self.start(["check"], home, extra=extra, exact=True)
        opened, deadline = False, time.monotonic() + 30
        while process.poll() is None and time.monotonic() < deadline:
            try:
                handle = os.open(str(fifo), os.O_WRONLY | os.O_NONBLOCK)
            except OSError as error:
                if error.errno != errno.ENXIO:
                    raise
                time.sleep(0.01)
                continue
            # A reader is waiting: give it an empty configuration so that it can go on.
            opened = True
            os.write(handle, b"\n")
            os.close(handle)
        code, envelope = self.finish(process, before)
        self.assertFalse(opened, "OpenSSL read OPENSSL_CONF before the script refused")
        self.assertEqual((code, envelope["error"]["code"]), (2, "bad_prefix"))

    def test_render_with_a_missing_option_never_reaches_the_network(self):
        home = make_home(self.temp / "render")
        code, envelope = self.launch(["render", "--file=" + KEY, "--version=1", "--node=1:2"], home)
        self.assertEqual((code, envelope["error"]["code"]), (2, "bad_arguments"))
        self.assertEqual(os.listdir(str(self.turn / "outputs")), [])

    def test_whoami_without_a_token_stops_before_the_network(self):
        code, envelope = self.launch(["whoami"], self.temp / "no-home")
        self.assertEqual((code, envelope["calls"]), (3, []))


if __name__ == "__main__":
    unittest.main()
