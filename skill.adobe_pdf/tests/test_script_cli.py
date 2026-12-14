"""The script's argv grammar, invocation checks, first output line and static shape (3.9-safe)."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import types
import unittest
from unittest import mock

from tests.script_support import SCRIPT, FakeOpener, ScriptTestCase, load_script

SHA = "0" * 64
JOB = "0123456789abcdef"
SAMPLES = {
    "CREDENTIALS": "/Users/alex/.config/branespace-adobe-pdf/pdfservices-api-credentials.json",
    "REGION": "us",
    "PDF": "~/Documents/report.PDF",
    "SHA256": SHA,
    "BYTES": "3456789",
    "PAGE_LEVEL": "false",
    "ELEMENTS": "text,tables",
    "LEVEL": "MEDIUM",
    "JOB_ID": JOB,
    "INDEX": "0",
    "COUNT": "3",
}


def documented(command, **values):
    """The documented argv of a command, with sample values or the given ones."""
    argv = [command]
    for template in load_script().COMMANDS[command]:
        name, _, placeholder = template.partition("=")
        argv.append(
            name + "=" + values.get(placeholder, SAMPLES[placeholder]) if placeholder else name
        )
    return argv


SUBMIT = documented("submit-compress")


def hostile_shapes():
    cred = SAMPLES["CREDENTIALS"]
    check = documented("check")
    shapes = {
        "empty": [],
        "unknown command": ["submit-ocr"] + SUBMIT[1:],
        "abbreviated command": ["sub"],
        "space separated value": ["check", "--credentials", cred, "--region=us"],
        "abbreviated option": ["check", "--cred=" + cred, "--region=us"],
        "reordered": ["check", "--region=us", "--credentials=" + cred],
        "repeated": check + ["--region=us"],
        "missing option": ["check", "--credentials=" + cred],
        "extra argument": check + ["extra"],
        "missing egress flag": SUBMIT[:-1],
        "egress flag moved": SUBMIT[:1] + [SUBMIT[-1]] + SUBMIT[1:-1],
        "egress flag with value": SUBMIT[:-1] + ["--send-whole-pdf-to-adobe=yes"],
        "output option": documented("fetch") + ["--output=/tmp/x.pdf"],
        "state option": ["jobs", "--state=/tmp/state"],
        "url option": documented("status") + ["--url=https://example.com"],
        "insecure flag": check + ["--insecure"],
        "retry flag": SUBMIT + ["--retry"],
        "force flag": SUBMIT + ["--force"],
        "bare repeat-of": SUBMIT + ["--repeat-of"],
        "repeat-of on status": documented("status") + ["--repeat-of=" + JOB],
        "repeat-of twice": SUBMIT + ["--repeat-of=" + JOB, "--repeat-of=" + JOB],
        "single dash": ["check", "-credentials=" + cred, "--region=us"],
        "uppercase option": ["check", "--CREDENTIALS=" + cred, "--region=us"],
        "relative credential": documented("check", CREDENTIALS="creds.json"),
        "dot relative credential": documented("check", CREDENTIALS="./creds.json"),
        "tilde user credential": documented("check", CREDENTIALS="~alex/creds.json"),
        "dotdot segment": documented("check", CREDENTIALS="/Users/alex/../root/creds.json"),
        "dot segment": documented("check", CREDENTIALS="/Users/./alex/creds.json"),
        "empty segment": documented("check", CREDENTIALS="/Users//alex/creds.json"),
        "credential suffix": documented("check", CREDENTIALS="/Users/alex/creds.txt"),
        "credential suffix case": documented("check", CREDENTIALS="/Users/alex/creds.JSON"),
        "pdf suffix": documented("inspect", PDF="/Users/alex/report.docx"),
        "pdf relative": documented("inspect", PDF="report.pdf"),
        "long path": documented("inspect", PDF="/" + "a" * 1021 + ".pdf"),
        "empty region": documented("check", REGION=""),
        "region case": documented("check", REGION="US"),
        "region other": documented("check", REGION="ap"),
        "short sha": SUBMIT[:4] + ["--sha256=" + "0" * 63] + SUBMIT[5:],
        "uppercase sha": SUBMIT[:4] + ["--sha256=" + "A" * 64] + SUBMIT[5:],
        "bytes zero": SUBMIT[:5] + ["--bytes=0"] + SUBMIT[6:],
        "bytes leading zero": SUBMIT[:5] + ["--bytes=0123"] + SUBMIT[6:],
        "bytes plus": SUBMIT[:5] + ["--bytes=+123"] + SUBMIT[6:],
        "bytes over cap": SUBMIT[:5] + ["--bytes=5242881"] + SUBMIT[6:],
        "bytes eight digits": SUBMIT[:5] + ["--bytes=12345678"] + SUBMIT[6:],
        "level lowercase": SUBMIT[:6] + ["--level=medium"] + SUBMIT[7:],
        "level other": SUBMIT[:6] + ["--level=EXTREME"] + SUBMIT[7:],
        "elements reversed": documented("submit-extract", ELEMENTS="tables,text"),
        "elements figures": documented("submit-extract", ELEMENTS="figures"),
        "page level yes": documented("submit-properties", PAGE_LEVEL="yes"),
        "job uppercase": documented("status", JOB_ID=JOB.upper()),
        "job short": documented("status", JOB_ID=JOB[:15]),
        "job unicode digit": documented("status", JOB_ID=JOB[:15] + "\u0661"),
        "index leading zero": documented("show", INDEX="01"),
        "index negative": documented("show", INDEX="-1"),
        "count zero": documented("cleanup", COUNT="0"),
        "count four": documented("cleanup", COUNT="4"),
        "trailing newline value": documented("status", JOB_ID=JOB + "\n"),
        "environment assignment": ["HOME=/tmp"] + documented("jobs"),
    }
    for character in ("\u202e", "\u200b", "\ufeff", "\u2028", "\u00a0", "\t", "\udcff"):
        label = f"U+{ord(character):04X} in path"
        shapes[label] = documented("inspect", PDF="/Users/alex/re" + character + "port.pdf")
    return shapes


class GrammarTests(ScriptTestCase):
    def test_every_documented_form_parses(self):
        for command in self.mod.COMMANDS:
            parsed, args = self.mod._parse(documented(command))
            self.assertEqual(parsed, command)
            self.assertEqual(len(args), len([t for t in self.mod.COMMANDS[command] if "=" in t]))
        parsed, args = self.mod._parse(SUBMIT + ["--repeat-of=" + JOB])
        self.assertEqual(args["repeat_of"], JOB)
        for path in ("/a/b.pdf", "~/b.Pdf", "/Users/alex/Rozpo\u010det.pdf"):
            self.mod._parse(documented("inspect", PDF=path))

    def test_hostile_shapes_exit_2_without_any_request(self):
        shapes = hostile_shapes()
        self.assertGreaterEqual(len(shapes), 60)
        for label, argv in shapes.items():
            opener = FakeOpener()
            code, lines = self.run_script(argv, opener)
            self.assertEqual(code, 2, label)
            self.assertIn(lines[-1]["error"], ("usage", "invalid_value"), label)
            self.assertEqual(opener.requests, [], label)
        self.assertFalse(os.path.exists(self.state_root()))

    def test_first_line_is_the_script_line_for_every_exit_code(self):
        digest = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
        missing = os.path.join(self.base, "missing.json")
        for argv, expected in (
            (["jobs"], 0),
            (["bogus"], 2),
            (["check", "--credentials=" + missing, "--region=us"], 3),
        ):
            code, lines = self.run_script(argv)
            self.assertEqual(code, expected)
            self.assertEqual(lines[0], {"event": "script", "version": "0.2.0", "sha256": digest})
            self.assertEqual(lines[-1]["command"], None if argv == ["bogus"] else argv[0])
            self.assertIs(lines[-1]["ok"], code == 0)

    def test_tilde_paths_use_the_home_given_to_main_never_HOME(self):
        os.makedirs(os.path.join(self.home, "Documents"))
        with open(os.path.join(self.home, "Documents", "a.pdf"), "wb") as stream:
            stream.write(b"%PDF-1.4\n%%EOF\n")
        code, lines = self.run_script(["inspect", "--input=~/Documents/a.pdf"])
        self.assertEqual(code, 0)
        self.assertEqual(
            lines[-1]["realpath"], os.path.realpath(os.path.join(self.home, "Documents", "a.pdf"))
        )
        self.assertTrue(os.path.isdir(self.state_root()))

    def test_non_posix_exits_2(self):
        with mock.patch.object(self.mod, "fcntl", None):
            code, lines = self.run_script(["jobs"])
        self.assertEqual((code, lines[-1]["error"]), (2, "unsupported_platform"))
        with mock.patch.object(self.mod.os, "name", "nt"):
            code, lines = self.run_script(["jobs"])
        self.assertEqual((code, lines[-1]["error"]), (2, "unsupported_platform"))


class InvocationTests(ScriptTestCase):
    """main(home=None) checks the interpreter flags, the environment and HOME (in process)."""

    def invoke(self, isolated=1, no_bytecode=True, environment=None, pw_dir=None):
        flags = types.SimpleNamespace(flags=types.SimpleNamespace(isolated=isolated))
        flags.dont_write_bytecode = no_bytecode
        flags.stdout, flags.stderr, flags.platform = sys.stdout, sys.stderr, sys.platform
        account = types.SimpleNamespace(pw_dir=pw_dir or self.home)
        environment = {"HOME": self.home} if environment is None else environment
        missing = os.path.join(self.base, "missing.json")
        argv = ["check", "--credentials=" + missing, "--region=us"]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(self.mod, "sys", flags))
            stack.enter_context(mock.patch.dict(os.environ, environment, clear=True))
            stack.enter_context(mock.patch.object(self.mod.pwd, "getpwuid", return_value=account))
            return self.run_script(argv, home=None)

    def test_clean_invocation_reaches_the_command(self):
        code, lines = self.invoke()
        self.assertEqual((code, lines[-1]["error"]), (3, "credential_missing"))

    def test_missing_isolation_or_bytecode_flag_exits_2(self):
        for isolated, no_bytecode in ((0, True), (1, False), (0, False)):
            code, lines = self.invoke(isolated, no_bytecode)
            self.assertEqual((code, lines[-1]["error"]), (2, "invocation"))

    def test_refused_variables_are_named_without_their_values(self):
        names = (
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "OPENSSL_CONF",
            "OPENSSL_ENGINES",
            "DEVELOPER_DIR",
        )
        for name in names + ("LD_PRELOAD", "DYLD_INSERT_LIBRARIES"):
            code, lines = self.invoke(environment={"HOME": self.home, name: "/secret/value-77"})
            self.assertEqual((code, lines[-1]["error"]), (2, "unexpected_environment"), name)
            self.assertEqual(lines[-1]["variable"], name)
            self.assertNotIn("value-77", self.stdout_text)

    def test_proxy_and_library_path_variables_are_not_refused(self):
        for name in (
            "https_proxy",
            "HTTPS_PROXY",
            "no_proxy",
            "LD_LIBRARY_PATH",
            "DYLD_LIBRARY_PATH",
        ):
            code, lines = self.invoke(environment={"HOME": self.home, name: "http://127.0.0.1:9"})
            self.assertEqual((code, lines[-1]["error"]), (3, "credential_missing"), name)

    def test_home_must_be_the_password_database_home(self):
        for environment in ({}, {"HOME": self.decoy}, {"HOME": self.home + "/"}):
            code, lines = self.invoke(environment=environment)
            self.assertEqual((code, lines[-1]["variable"]), (2, "HOME"), environment)
        code, lines = self.invoke(environment={"HOME": "relative"}, pw_dir="relative")
        self.assertEqual((code, lines[-1]["variable"]), (2, "HOME"))


class SubprocessTests(ScriptTestCase):
    """The real interpreter flags and environment, with a HOME that is never the account home."""

    def spawn(self, flags, environment):
        missing = os.path.join(self.base, "missing.json")
        argv = [
            sys.executable,
            *flags,
            str(SCRIPT),
            "check",
            "--credentials=" + missing,
            "--region=us",
        ]
        env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}
        env.update(environment)
        done = subprocess.run(
            argv, env=env, cwd=self.base, capture_output=True, text=True, timeout=60
        )
        self.assert_no_secrets(done.stdout + done.stderr)
        self.assertEqual(done.stderr, "", "no internal error and nothing else on stderr")
        lines = [json.loads(line) for line in done.stdout.splitlines()]
        return done, lines

    def test_a_foreign_HOME_is_refused_before_any_file_access(self):
        done, lines = self.spawn(["-I", "-B"], {"HOME": self.decoy})
        self.assertEqual(done.returncode, 2)
        self.assertEqual(
            (lines[-1]["error"], lines[-1]["variable"]), ("unexpected_environment", "HOME")
        )
        self.assertEqual(lines[0]["sha256"], hashlib.sha256(SCRIPT.read_bytes()).hexdigest())
        self.assertEqual(done.stderr, "")
        self.assertEqual(os.listdir(self.decoy), [])

    def test_unset_HOME_and_refused_variables_exit_2(self):
        done, lines = self.spawn(["-I", "-B"], {})
        self.assertEqual((done.returncode, lines[-1]["variable"]), (2, "HOME"))
        for name in ("SSL_CERT_FILE", "DEVELOPER_DIR"):
            done, lines = self.spawn(["-I", "-B"], {"HOME": self.decoy, name: "/x"})
            self.assertEqual((done.returncode, lines[-1]["variable"]), (2, name))
        done, lines = self.spawn(
            ["-I", "-B"], {"HOME": self.decoy, "https_proxy": "http://127.0.0.1:9"}
        )
        self.assertEqual((done.returncode, lines[-1]["variable"]), (2, "HOME"))

    def test_missing_isolation_flag_exits_2(self):
        done, lines = self.spawn(["-B"], {"HOME": self.decoy})
        self.assertEqual((done.returncode, lines[-1]["error"]), (2, "invocation"))


ALLOWED_IMPORTS = {
    "__future__",
    "hashlib",
    "json",
    "math",
    "os",
    "re",
    "signal",
    "socket",
    "ssl",
    "stat",
    "sys",
    "uuid",
    "collections",
    "contextlib",
    "datetime",
    "functools",
    "http.client",
    "operator",
    "time",
    "urllib.error",
    "urllib.parse",
    "urllib.request",
    "fcntl",
    "pwd",
}
PINNED_HOSTS = {
    "pdf-services-ue1.adobe.io",
    "pdf-services-ew1.adobe.io",
    "pdf-services.adobe.io",
    "dcplatformstorageservice-prod-us-east-1.s3-accelerate.amazonaws.com",
    "dcplatformstorageservice-prod-eu-west-1.s3.amazonaws.com",
}
# Dotted names in the script that are its own files, not hosts. Listed by name, because
# .md and .py are also country domains.
OWN_FILE_NAMES = {
    "commands.md",
    "compressed.pdf",
    "extracted.json",
    "properties.json",
    "state.lock",
}
_DOTTED = re.compile(r"(?i)\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z][a-z0-9-]*[a-z]\b")
# Every os attribute the script may use; anything else (system, popen, posix_spawn, fork,
# exec*, spawn*, kill, ...) fails the test.
OS_ATTRIBUTES = {
    "O_CREAT", "O_EXCL", "O_NOFOLLOW", "O_NONBLOCK", "O_RDONLY", "O_RDWR", "O_WRONLY",
    "close", "environ", "fdopen", "fstat", "fsync", "getuid", "link", "listdir", "lstat",
    "makedirs", "mkdir", "name", "open", "path", "replace", "stat", "unlink", "urandom",
}  # fmt: skip
OS_PATH_ATTRIBUTES = {"basename", "dirname", "join", "lexists", "realpath"}
FROM_IMPORTS = {
    ("__future__", "annotations"), ("collections", "namedtuple"), ("contextlib", "suppress"),
    ("datetime", "datetime"), ("datetime", "timezone"), ("functools", "partial"),
    ("http.client", "HTTPException"), ("operator", "itemgetter"), ("time", "monotonic"),
    ("time", "sleep"), ("time", "time"), ("urllib.error", "HTTPError"),
    ("urllib.error", "URLError"), ("urllib.parse", "quote"), ("urllib.parse", "unquote"),
    ("urllib.parse", "urlencode"), ("urllib.parse", "urlsplit"),
    ("urllib.request", "HTTPRedirectHandler"), ("urllib.request", "HTTPSHandler"),
    ("urllib.request", "ProxyHandler"), ("urllib.request", "Request"),
    ("urllib.request", "build_opener"),
}  # fmt: skip


def dotted_names(strings):
    """Every dotted name with an alphabetic last label in the given strings, minus own files."""
    return {m for text in strings for m in _DOTTED.findall(text)} - OWN_FILE_NAMES


class StaticTests(unittest.TestCase):
    def setUp(self):
        self.source = SCRIPT.read_text(encoding="ascii")
        self.tree = ast.parse(self.source)

    def test_parses_as_python_39_smoke_test(self):
        ast.parse(self.source, feature_version=(3, 9))

    def test_no_python_310_runtime_constructs(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.keyword):
                self.assertNotIn(node.arg, ("slots", "kw_only", "strict"))
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "isinstance":
                self.assertFalse(any(isinstance(n, ast.BinOp) for n in ast.walk(node.args[1])))
            if isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, ("fromisoformat", "removeprefix", "bit_count", "UTC"))
            self.assertNotIsInstance(node, getattr(ast, "Match", ()))

    def test_imports_are_on_the_allow_list(self):
        imported = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        self.assertLessEqual(imported, ALLOWED_IMPORTS)
        for name in ("argparse", "subprocess", "ctypes", "pickle", "marshal", "shutil", "tempfile"):
            self.assertNotIn(name, imported)
        self.assertNotIn("create_connection", self.source)
        self.assertNotRegex(self.source, r"os\.(system|popen|exec|spawn|posix_spawn|fork)")
        froms = {
            (node.module, alias.name)
            for node in ast.walk(self.tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        self.assertLessEqual(froms, FROM_IMPORTS)

    def test_os_is_used_only_through_an_allow_list(self):
        def dotted(node):
            """The dotted name of a Name or Attribute chain, such as "os.path.join"."""
            if isinstance(node, ast.Name):
                return node.id
            inner = dotted(node.value) if isinstance(node, ast.Attribute) else None
            return inner and inner + "." + node.attr

        names = [dotted(n) for n in ast.walk(self.tree) if isinstance(n, ast.Attribute)]
        attributes = {n.split(".")[1] for n in names if n and n.split(".")[0] == "os"}
        paths = {n.split(".")[2] for n in names if n and n.startswith("os.path.")}
        self.assertLessEqual(attributes, OS_ATTRIBUTES)
        self.assertLessEqual(paths, OS_PATH_ATTRIBUTES)
        bare = sum(1 for n in ast.walk(self.tree) if isinstance(n, ast.Name) and n.id == "os")
        direct = [n for n in ast.walk(self.tree) if isinstance(n, ast.Attribute)]
        direct = [n for n in direct if isinstance(n.value, ast.Name) and n.value.id == "os"]
        self.assertEqual(bare, len(direct), "os is never passed around or aliased")
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "getattr":
                self.assertEqual(getattr(node.args[0], "id", ""), "_Run", "getattr only on _Run")
        for spawn in ("os.posix_spawn", "os.fork", "os.system", "os.kill", "os.execv"):
            tree = ast.parse(f"x = {spawn}")
            attribute = next(n for n in ast.walk(tree) if isinstance(n, ast.Attribute))
            self.assertNotIn(attribute.attr, OS_ATTRIBUTES, spawn)

    def test_no_dynamic_code(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, ("eval", "exec", "compile", "__import__"))

    def test_host_inventory_is_exactly_the_five_pinned_hosts(self):
        strings = [
            n.value
            for n in ast.walk(self.tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        ]
        self.assertEqual(dotted_names(strings), PINNED_HOSTS)
        for sample, host in (
            ("dcplatform-mirror.example.org", "dcplatform-mirror.example.org"),
            ("https://evil.cloud/x?y=1", "evil.cloud"),
            ("Upload to files.example.dev now.", "files.example.dev"),
            ("evil.com.py", "evil.com.py"),
        ):
            self.assertEqual(dotted_names([sample]), {host}, sample)
        self.assertNotIn("http://", self.source)
        self.assertNotIn("verify_mode", self.source)
        self.assertNotIn("_create_unverified_context", self.source)

    def test_script_fits_limits(self):
        self.assertLessEqual(self.source.count("\n"), 950)
        self.assertLessEqual(len(SCRIPT.read_bytes()), 64 * 1024)
        self.assertFalse(SCRIPT.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))
        self.assertTrue(self.source.isascii())

    def test_main_entry_installs_the_signal_handler_only(self):
        self.assertIn('if __name__ == "__main__":', self.source)
        tail = self.source.split('if __name__ == "__main__":', 1)[1]
        self.assertEqual(tail.count("signal.signal("), 2)
        self.assertIn("sys.exit(main(sys.argv[1:]))", tail)


if __name__ == "__main__":
    unittest.main()
