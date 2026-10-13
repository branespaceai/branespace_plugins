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
    PRODUCT,
    SHOP,
    TOKEN_CREDENTIAL,
    FakeClock,
    FakeOpener,
    ScriptTestCase,
    disk_state,
    make_home,
    secret_fragments,
    tree_state,
    working_folder,
)
from tests.support import MODEL, SCRIPT, load_script, sample_next

# File-system calls that a refusal before any file access must never make.
FILE_CALLS = ("open", "listdir", "scandir", "stat", "lstat", "fstat", "getcwd", "read")


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.shopify = load_script()

    def refused(self, argv, code="bad_arguments", option=None):
        with self.assertRaises(self.shopify.Failure) as caught:
            self.shopify.parse(argv)
        self.assertEqual(caught.exception.code, code, argv)
        if option is not None:
            self.assertEqual(caught.exception.extra, {"option": option}, argv)
        return caught.exception

    def test_the_form_table_is_the_documented_set(self):
        self.assertEqual(
            list(self.shopify.FORMS),
            ["check", "whoami", "products", "product", "collections", "collection"]
            + ["inventory", "orders", "order"],
        )
        self.assertEqual(self.shopify.PAGING, tuple(self.shopify.FORMS)[2:])

    def test_valid_forms_parse(self):
        parse, shop = self.shopify.parse, "--shop=" + SHOP
        self.assertEqual(parse(["check", shop]), ("check", {"shop": SHOP}))
        self.assertEqual(parse(["products", shop, "--search=a"])[1]["search"], "a")
        self.assertEqual(parse(["product", shop, "--product=" + PRODUCT])[1]["product"], PRODUCT)
        self.assertEqual(parse(["orders", shop, "--pages=5"])[1]["pages"], "5")
        nxt = sample_next("order")
        self.assertEqual(parse(["order", shop, "--next=" + nxt, "--pages=2"])[1]["next"], nxt)

    def test_unknown_or_missing_command_is_refused(self):
        for argv in ([], ["Check"], ["help"], ["--shop=" + SHOP], ["note-set"], ["graphql"]):
            self.refused(argv)

    def test_repeated_option_is_refused_not_last_wins(self):
        self.refused(["whoami", "--shop=" + SHOP, "--shop=" + SHOP], option="shop")
        self.refused(["orders", "--shop=" + SHOP, "--pages=2", "--pages=3"], option="pages")

    def test_split_form_abbreviation_and_positionals_are_refused(self):
        self.refused(["whoami", "--shop", SHOP], option="shop")
        self.refused(["whoami", "--sho=" + SHOP], option="sho")
        self.refused(["whoami", SHOP])
        self.refused(["whoami", "--SHOP=" + SHOP])
        self.refused(["whoami", "-s=" + SHOP])
        self.refused(["products", "--shop=" + SHOP, "--search", "x"], option="search")

    def test_options_follow_the_documented_order(self):
        self.refused(["product", "--product=" + PRODUCT, "--shop=" + SHOP], option="product")
        self.refused(["orders", "--pages=2", "--shop=" + SHOP], option="pages")
        self.refused(
            ["products", "--shop=" + SHOP, "--search=a", "--next=" + sample_next("products")]
        )
        self.refused(["check", "--shop=" + SHOP, "--pages=2"], option="pages")
        self.refused(["whoami"], option="shop")
        self.refused(["product", "--shop=" + SHOP], option="product")

    def test_no_option_names_a_token_path_url_query_or_field(self):
        for option in ("token", "path", "url", "host", "query", "graphql", "field", "version"):
            self.refused(["whoami", "--shop=" + SHOP, f"--{option}=x"], option=option)

    def test_the_shop_is_the_canonical_myshopify_domain(self):
        for value in ("a.myshopify.com", "acme-store.myshopify.com", "x" * 63 + ".myshopify.com"):
            self.shopify.parse(["check", "--shop=" + value])
        for value in (
            "x.myshopify.com.evil.example",
            "Acme.myshopify.com",
            "acme",
            "https://acme.myshopify.com",
            "acme.myshopify.com/",
            "acme.myshopify.com.",
            "admin.shopify.com/store/acme",
            "-acme.myshopify.com",
            "acme-.myshopify.com",
            "a.b.myshopify.com",
            "x" * 64 + ".myshopify.com",
            "acme.myshopify.com\n",
            "",
        ):
            self.refused(["check", "--shop=" + value], code="bad_shop")

    def test_ids_are_gids_of_the_exact_kind(self):
        cases = {"product": "Product", "collection": "Collection", "variant": "ProductVariant"}
        cases["order"] = "Order"
        command = {"product": "product", "collection": "collection", "variant": "inventory"}
        command["order"] = "order"
        for option, kind in cases.items():
            for number in ("1", "12345678901234567890"):
                value = f"gid://shopify/{kind}/{number}"
                self.shopify.parse([command[option], "--shop=" + SHOP, f"--{option}={value}"])
            for value in (
                "gid://shopify/Customer/1",
                f"gid://shopify/{kind}/0",
                f"gid://shopify/{kind}/01",
                f"gid://shopify/{kind}/123456789012345678901",
                f"gid://shopify/{kind}/1?inventory_item_id=2",
                f"gid://shopify/{kind}/1 ",
                "1001",
                "gid://shopify/InventoryItem/1",
            ):
                argv = [command[option], "--shop=" + SHOP, f"--{option}={value}"]
                self.refused(argv, option=option)

    def test_pages_is_two_to_five(self):
        for value in ("2", "3", "4", "5"):
            self.shopify.parse(["products", "--shop=" + SHOP, "--pages=" + value])
        for value in ("1", "6", "0", "05", "10", "", "2 ", "\u0663"):
            self.refused(["products", "--shop=" + SHOP, "--pages=" + value], option="pages")

    def test_search_text_rules(self):
        for value in ('Linen "summer" shirt', "a\\b", "Caf\u00e9", "x" * 150, " a "):
            self.shopify.parse(["products", "--shop=" + SHOP, "--search=" + value])
        for value in (
            "",
            "   ",
            "x" * 151,
            "a\tb",
            "a\nb",
            "a\u00a0b",
            "a\u202eb",
            "a\u200bb",
            "a\ufeffb",
            "a\u2028b",
            "a\ue000b",
            "a\udcffb",
            "Cafe\u0301",
            "a\u3000b",
        ):
            self.refused(["products", "--shop=" + SHOP, "--search=" + value], option="search")

    def test_next_has_the_signed_shape_of_its_own_command(self):
        for command in self.shopify.PAGING:
            self.shopify.parse([command, "--shop=" + SHOP, "--next=" + sample_next(command)])
        good = sample_next("products")
        for value in (
            sample_next("product"),
            good.replace("-2.", "-6.", 1),
            good.replace("-2.", "-1.", 1),
            good[:-1],
            good + "B",
            good.replace(".e30", ".e3=", 1),
            "products-2." + "A" * 7601 + "." + "B" * 22,
        ):
            self.refused(["products", "--shop=" + SHOP, "--next=" + value], option="next")


class PrefixTests(unittest.TestCase):
    def setUp(self):
        self.shopify = load_script()

    def test_prefix_needs_isolated_no_site_no_bytecode_and_3_9(self):
        ok, good = self.shopify.prefix_ok, SimpleNamespace(isolated=1, no_site=1)
        self.assertTrue(ok(good, True, (3, 9, 6)))
        self.assertTrue(ok(good, True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=0, no_site=1), True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=1, no_site=0), True, (3, 14, 5)))
        self.assertFalse(ok(good, False, (3, 14, 5)))
        self.assertFalse(ok(good, True, (3, 8, 18)))
        self.assertFalse(ok(SimpleNamespace(), True, (3, 14, 5)))

    def test_refused_variables(self):
        refused = self.shopify.refused_variable
        for name in self.shopify.REFUSED_NAMES + ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_X"):
            self.assertEqual(refused(["HOME", "PATH", name]), name)
        for name in ("DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH", "DYLD_X"):
            self.assertEqual(refused(["PATH", name]), name)
        sealed = ["HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "PWD", "TMPDIR"]
        self.assertIsNone(refused(sealed + ["SSLKEYLOGFILE", "XDG_CONFIG_HOME", "OLD_LD_X"]))
        self.assertEqual(
            self.shopify.REFUSED_NAMES,
            ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
            + ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR"),
        )
        self.assertEqual(self.shopify.REFUSED_PREFIXES, ("LD_", "DYLD_"))

    def test_self_check_order_and_codes(self):
        shopify, home = self.shopify, os.path.realpath(tempfile.gettempdir())
        account = SimpleNamespace(pw_dir=home)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(shopify, "prefix_ok", return_value=True))
            stack.enter_context(mock.patch.object(shopify.pwd, "getpwuid", return_value=account))
            stack.enter_context(mock.patch.dict(os.environ, {"HOME": home}, clear=True))
            self.assertIsNone(shopify.self_check())
            os.environ["HOME"] = home + "/elsewhere"
            failure = shopify.self_check()
            self.assertEqual(
                (failure.code, failure.extra), ("unexpected_environment", {"variable": "HOME"})
            )
            os.environ.update(HOME=home, LD_LIBRARY_PATH="/x")
            failure = shopify.self_check()
            self.assertEqual(failure.extra, {"variable": "LD_LIBRARY_PATH"})
            del os.environ["LD_LIBRARY_PATH"]
            with mock.patch.object(shopify, "pwd", None):
                self.assertEqual(shopify.self_check().code, "unsupported_platform")
            with mock.patch.object(shopify.os, "name", "nt"):
                self.assertEqual(shopify.self_check().code, "unsupported_platform")
            # The check refuses only systems that are not POSIX, and its message says so.
            message = shopify.ERRORS["unsupported_platform"][1]
            self.assertIn("only on a POSIX system", message)
            shopify.prefix_ok.return_value = False
            self.assertEqual(shopify.self_check().code, "bad_prefix")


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
                    mock.patch.object(self.shopify.os, name, wraps=getattr(os, name))
                )
                for name in FILE_CALLS
            }
            code = self.shopify.run(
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
        for argv, code in (
            (["products", "--shop=" + SHOP, "--token=x"], "bad_arguments"),
            (["whoami", "--shop=Acme.myshopify.com"], "bad_shop"),
            (["product", "--shop=" + SHOP, "--product=gid://shopify/Customer/1"], "bad_arguments"),
            (["orders", "--shop=" + SHOP, "--pages=6"], "bad_arguments"),
        ):
            exit_code, envelope, calls = self.run_watched(argv)
            self.assertEqual((exit_code, envelope["error"]["code"]), (2, code))
            self.assertEqual(calls, {}, "no file is touched before the arguments parse")
            self.assertEqual(envelope["calls"], [])

    def test_a_refusal_prints_only_its_result_line(self):
        for failure in (
            self.shopify.Failure("bad_prefix"),
            self.shopify.Failure("unexpected_environment", variable="OPENSSL_CONF"),
            self.shopify.Failure("unsupported_platform"),
        ):
            code, envelope, calls = self.run_watched(["check", "--shop=" + SHOP], refusal=failure)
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
    """Run 0600 copies of the scripts as Core would: env -i style, -I -S -B, cwd=<turn>/work.

    By default the child runs behind GUARD. exact=True runs the exact command line instead; only
    paths that refuse before any network module loads use it."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="shopify-skill-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        skill = self.temp / "turn" / "inputs" / ("skill-" + "0123456789abcdef" * 2)
        skill.mkdir(parents=True)
        self.work = self.temp / "turn" / "work"
        self.work.mkdir()
        for source in (SCRIPT, MODEL):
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

    def test_check_passes_with_a_private_credential(self):
        home = make_home(self.temp / "private")
        code, lines = self.launch(["check", "--shop=" + SHOP], home)
        self.assertEqual(code, 0, lines)
        script = hashlib.sha256(self.script.read_bytes()).hexdigest()
        model = hashlib.sha256((self.script.parent / MODEL.name).read_bytes()).hexdigest()
        event = {"event": "script", "version": "0.1.0", "sha256": script, "model_sha256": model}
        self.assertEqual(lines[0], event)
        data = lines[-1]["data"]
        self.assertTrue(data["isolated"] and data["no_site"] and data["dont_write_bytecode"])
        self.assertEqual(
            (data["credential"], data["credential_kind"]), ("ok", "client_credentials")
        )
        self.assertEqual(data["tls_minimum"], "TLSv1_2")
        self.assertEqual(
            sorted(p.name for p in self.script.parent.iterdir()), sorted([SCRIPT.name, MODEL.name])
        )

    def test_check_reports_unsafe_missing_and_token_credentials(self):
        cases = (
            (make_home(self.temp / "shared", file_mode=0o644), 3, "credential_unsafe"),
            (self.temp / "nobody", 3, "credential_missing"),
            (make_home(self.temp / "token", credential=TOKEN_CREDENTIAL), 0, None),
        )
        for home, exit_code, error in cases:
            (self.temp / "nobody").mkdir(exist_ok=True)
            code, lines = self.launch(["check", "--shop=" + SHOP], home)
            self.assertEqual(code, exit_code, lines)
            self.assertEqual(lines[-1].get("error", {}).get("code"), error)

    def test_missing_prefix_flags_are_refused(self):
        home = make_home(self.temp / "flags")
        # Without -B the interpreter itself writes bytecode, so its cache lives elsewhere.
        outside = Path(tempfile.mkdtemp(prefix="shopify-skill-pycache-")).resolve()
        self.addCleanup(shutil.rmtree, str(outside), True)
        cache = "pycache_prefix=" + str(outside / "pycache")
        for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache), ("-B",)):
            code, lines = self.launch(["check", "--shop=" + SHOP], home, flags=flags, exact=True)
            self.assertEqual(len(lines), 1, "no script line before the refusal")
            self.assertEqual((code, lines[0]["error"]["code"]), (2, "bad_prefix"), flags)

    def test_refused_variables_are_named_without_their_values(self):
        home = make_home(self.temp / "variables")
        names = load_script().REFUSED_NAMES + ("LD_LIBRARY_PATH", "LD_BRANESPACE_TEST")
        names += ("DYLD_BRANESPACE_TEST",)
        for name in names:
            value = str(self.temp / ("value-" + name.lower()))
            extra = {name: value}
            code, lines = self.launch(["check", "--shop=" + SHOP], home, extra=extra, exact=True)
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
        extra = {"OPENSSL_CONF": str(fifo)}
        process = self.start(["check", "--shop=" + SHOP], home, extra=extra, exact=True)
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
        code, lines = self.launch(["check", "--shop=" + SHOP], home, exact=True)
        self.assertEqual(len(lines), 1)
        error = lines[0]["error"]
        self.assertEqual(
            (code, error["code"], error["variable"]), (2, "unexpected_environment", "HOME")
        )

    def test_local_refusals_never_reach_the_network(self):
        home = make_home(self.temp / "local")
        for arguments, exit_code, error in (
            (["products", "--shop=Acme.myshopify.com"], 2, "bad_shop"),
            (["products", "--shop=" + SHOP, "--pages=9"], 2, "bad_arguments"),
            (["whoami", "--shop=" + "other-store.myshopify.com"], 3, "credential_missing"),
        ):
            code, lines = self.launch(arguments, home)
            self.assertEqual((code, lines[-1]["error"]["code"]), (exit_code, error))
            self.assertEqual(lines[-1]["calls"], [])


if __name__ == "__main__":
    unittest.main()
