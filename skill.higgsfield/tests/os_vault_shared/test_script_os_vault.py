"""The shared credential-store module os_vault.py, interface 1, through test doubles only:
the interface, Item, store()'s read-back rule, the macOS /usr/bin/security backend and its child
process. test_script_os_vault_native.py covers the platform choice and the Linux and Windows
backends with the basics defined here.

Byte-identical in every plugin that carries os_vault.py, with __init__.py and
test_script_os_vault_native.py, so it imports nothing from its carrier: it finds the module as
the one skills/*/os_vault.py beside this tests folder, runs it from its source by explicit path
(no bytecode), and brings its own doubles. setUp blocks subprocess.Popen, ctypes.CDLL and (when
present) ctypes.WinDLL, so no test can reach a real Keychain, Secret Service or Credential
Manager. The item is invented. Python 3.9 or later, standard library only.
"""

import contextlib
import ctypes
import glob
import os
import runpy
import stat
import subprocess
import types
import unittest
from unittest import mock

TESTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOUND = sorted(glob.glob(os.path.join(TESTS, "..", "skills", "*", "os_vault.py")))


def _load():
    """The shared module, run from its source by explicit path; no bytecode is written."""
    module = types.ModuleType("os_vault_shared_subject")
    module.__file__ = FOUND[0]
    with open(FOUND[0], encoding="ascii") as handle:
        exec(compile(handle.read(), FOUND[0], "exec"), module.__dict__)
    return module


V = _load()
SERVICE, ACCOUNT = "example.invalid.os-vault-test", "example-account"
LABEL, TARGET = "Example os_vault test item", "example.invalid.os-vault-test/example-account"
ATTRIBUTES = {"service": SERVICE, "account": ACCOUNT, "schema": "example.invalid.v1"}
QUERY = {name.encode("ascii"): value.encode("ascii") for name, value in ATTRIBUTES.items()}
PATTERN, VALUE_MAX = r"t1\.[a-z0-9]{8,64}", 67
VALUE, OTHER, DAMAGED = "t1.abcdefgh2345", "t1.zyxwvuts9876", "t1.damaged0"
RAW, RAW_OTHER, RAW_DAMAGED = VALUE.encode("ascii"), OTHER.encode("ascii"), DAMAGED.encode()
HOME, USER, UID = "/home/example-user", "example-user", 1000
SECURITY, TAIL = "/usr/bin/security", "/Library/Keychains/login.keychain-db"
KEYCHAIN = HOME + TAIL
CHILD = {"HOME": HOME, "USER": USER, "LOGNAME": USER, "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
CHILD.update(LANG="C", LC_ALL="C", TMPDIR="/tmp")
FIND = [SECURITY, "find-generic-password", "-a", ACCOUNT, "-s", SERVICE]
PROBE, READ = FIND + [KEYCHAIN], FIND + ["-w", KEYCHAIN]
DELETE = [SECURITY, "delete-generic-password", "-a", ACCOUNT, "-s", SERVICE, KEYCHAIN]
FOLDER, BUS = "/run/user/1000", "/run/user/1000/bus"
NAMES = (b"org.freedesktop.secrets", b"/org/freedesktop/secrets")
NAMES += (b"org.freedesktop.Secret.Service",)
MESSAGE, ACCENT = b"GERROR-MESSAGE-NEVER-READ", "caf" + chr(0xE9)
REG, DIR, SOCK, LNK = stat.S_IFREG, stat.S_IFDIR, stat.S_IFSOCK, stat.S_IFLNK
P, E = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)


def item(**changes):
    fields = dict(service=SERVICE, account=ACCOUNT, label=LABEL, attributes=ATTRIBUTES)
    fields.update(target=TARGET, value_max=VALUE_MAX, value_pattern=PATTERN)
    fields.update(changes)
    return V.Item(**fields)


def node(kind, mode, uid=UID):
    return types.SimpleNamespace(st_mode=kind | mode, st_uid=uid)


def nothing(*arguments):
    return None


class Lstat:
    """lstat over a table of paths: a missing path or None is FileNotFoundError, an exception
    is raised; every path is recorded."""

    def __init__(self, entries):
        self.entries, self.calls = dict(entries), []

    def __call__(self, path):
        self.calls.append(path)
        found = self.entries.get(path)
        if found is None or isinstance(found, BaseException):
            raise found or FileNotFoundError(2, "missing")
        return found


def mac_lstat(home=HOME, **entries):
    table = {SECURITY: node(REG, 0o755, 0), home + TAIL: node(REG, 0o600)}
    table.update({SECURITY if k == "tool" else home + TAIL: v for k, v in entries.items()})
    return Lstat(table)


class Runner:
    """A login Keychain behind /usr/bin/security (probe, read, delete, security -i), scripted
    replies first; every call's argv, stdin, environment and timeout recorded."""

    def __init__(self, value=None, *replies):
        self.value, self.calls, self.replies = value, [], list(replies)
        self.locked = self.ignore = self.damage = False

    def __call__(self, argv, data, env, timeout):
        self.calls.append((list(argv), data, dict(env), timeout))
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            return reply
        if self.locked:
            return 36, b""
        if argv[1] == "-i":
            words = data.decode("ascii").split(" ")
            written = bytes.fromhex(words[words.index("-X") + 1]).decode("ascii")
            self.value = self.value if self.ignore else DAMAGED if self.damage else written
            return 0, b""
        if self.value is None:
            return 44, b""
        if argv[1] == "delete-generic-password":
            self.value = None
            return 0, b""
        return 0, (self.value + "\n" if "-w" in argv else 'keychain: "login"\n').encode("ascii")


def mac(runner=None, lstat=None, home=HOME, user=USER, subject=None):
    runner = Runner(VALUE) if runner is None else runner
    hooks = {"platform": ("darwin", "posix"), "runner": runner}
    hooks["lstat"] = mac_lstat(home) if lstat is None else lstat
    return V.open_vault(subject or item(), home, user, UID, hooks), runner


class Settled:
    """A Vault double for _settle and _previous: scripted reads and a scripted delete."""

    def __init__(self, reads, delete=True):
        self.reads, self.deleted, self.result = list(reads), 0, delete

    def read(self):
        found = self.reads.pop(0)
        if isinstance(found, BaseException):
            raise found
        return found

    def delete(self):
        self.deleted += 1
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


class VaultTestCase(unittest.TestCase):
    def setUp(self):
        for owner, name in ((subprocess, "Popen"), (ctypes, "CDLL"), (ctypes, "WinDLL")):
            if hasattr(owner, name):
                blocked = AssertionError("blocked in the os_vault tests: " + name)
                self.start(mock.patch.object(owner, name, side_effect=blocked))
        self.start(mock.patch.dict(os.environ))

    def start(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    @contextlib.contextmanager
    def refused(self, code, reason=None, value=None):
        """Expect Refused(code, reason), whose text holds no value."""
        with self.assertRaises(V.Refused) as caught:
            yield
        self.assertEqual((caught.exception.code, caught.exception.reason), (code, reason))
        text = repr(caught.exception.args) + str(caught.exception)
        for secret in (VALUE, OTHER, RAW.hex(), RAW_OTHER.hex()) + ((value,) if value else ()):
            self.assertNotIn(secret, text)


class ModuleTests(VaultTestCase):
    def test_one_shared_module_is_found_and_loaded_by_path(self):
        found = (len(FOUND), V.OS_VAULT_INTERFACE, V.__name__)
        self.assertEqual(found, (1, 1, "os_vault_shared_subject"))

    def test_the_interface_constants(self):
        self.assertEqual((V.CALL_TIMEOUT, V.STDOUT_MAX, V.SECURITY_LINE_MAX), (20, 8192, 4000))
        self.assertEqual(
            (V.WINDOWS_BLOB_MAX, V.LINUX_SECRET_MAX, V.SECURITY), (2560, 4096, SECURITY)
        )
        self.assertEqual(
            (V.FOUND, V.MISSING, V.LOCKED, V.CHILD_PATH), (0, 44, (36, 51), CHILD["PATH"])
        )
        codes = ("missing", "locked", "ambiguous", "unreadable", "unavailable", "failed")
        self.assertEqual(V.CODES, codes)

    def test_refused_carries_only_a_code_and_a_reason(self):
        refused = V.Refused("unavailable", "timeout")
        found = (refused.args, refused.code, refused.reason)
        self.assertEqual(found, (("unavailable",), "unavailable", "timeout"))
        self.assertIsNone(V.Refused("missing").reason)

    def test_running_the_module_directly_exits_2(self):
        with self.assertRaises(SystemExit) as caught:
            runpy.run_path(FOUND[0], run_name="__main__")
        self.assertEqual(caught.exception.code, 2)

    def test_the_status_of_every_refusal(self):
        cases = [("missing", None), ("ambiguous", None), ("unreadable", None), ("locked", "item")]
        cases += [("locked", "keychain"), ("unavailable", "timeout"), ("unavailable", "platform")]
        for code, reason in cases:
            self.assertEqual(V._status(V.Refused(code, reason)), (code, reason))
        for reason in ("removed", "unchanged", "failed", None):
            self.assertEqual(V._status(V.Refused("failed", reason)), ("unavailable", "failed"))

    def test_the_previous_value(self):
        self.assertEqual(V._previous(Settled([VALUE])), VALUE)
        for code in ("missing", "unreadable"):
            self.assertIsNone(V._previous(Settled([V.Refused(code)])))
        with self.refused("locked", "keychain"):
            V._previous(Settled([V.Refused("locked", "keychain")]))

    def test_settle_saved_unchanged_removed_and_failed(self):
        self.assertEqual(V._settle(Settled([VALUE]), VALUE, None), "saved")
        self.assertEqual(V._settle(Settled([VALUE]), VALUE, OTHER), "saved")
        double = Settled([OTHER])
        with self.refused("failed", "unchanged"):
            V._settle(double, VALUE, OTHER)
        self.assertEqual(double.deleted, 0, "an unchanged item is never deleted")
        for reads, previous in (
            ([DAMAGED], OTHER),
            ([V.Refused("unreadable")], None),
            ([OTHER], None),
        ):
            double = Settled(reads)
            with self.refused("failed", "removed"):
                V._settle(double, VALUE, previous)
            self.assertEqual(double.deleted, 1, reads)
        with self.refused("failed", "failed"):
            V._settle(Settled([DAMAGED], V.Refused("locked", "keychain")), VALUE, OTHER)


class ItemTests(VaultTestCase):
    def assertRefused(self, field, *values):
        for value in values:
            with self.assertRaises(ValueError, msg=(field, value)):
                item(**{field: value})

    def test_a_valid_item_keeps_a_copy_of_its_attributes(self):
        attributes = dict(ATTRIBUTES)
        found = item(attributes=attributes)
        attributes["service"] = "changed"
        fields = (found.service, found.account, found.label, found.target, found.value_max)
        self.assertEqual(
            (found.attributes, fields), (ATTRIBUTES, (SERVICE, ACCOUNT, LABEL, TARGET, 67))
        )

    def test_service_and_account(self):
        for field in ("service", "account"):
            self.assertRefused(field, "with space", "", "a" * 129, "a/b", "a\tb", None, 5, ACCENT)
            self.assertEqual(
                getattr(item(**{field: "A.b_c:d-9" + "x" * 119}), field)[:9], "A.b_c:d-9"
            )

    def test_target(self):
        self.assertRefused("target", "", "a b", "t" * 257, "a\\b", None, ACCENT)
        self.assertEqual(item(target="a/b:c" + "t" * 251).target[:5], "a/b:c")

    def test_label(self):
        self.assertRefused("label", "", "a\tb", "line\n", ACCENT, "l" * 129, None, "\x7f")
        self.assertEqual(item(label="A label, ~ and spaces").label, "A label, ~ and spaces")

    def test_attribute_count_and_shape(self):
        many = {"a" + str(number): "v" for number in range(9)}
        self.assertRefused("attributes", {}, [("service", SERVICE)], None, many)
        many.pop("a8")
        self.assertEqual(len(item(attributes=many).attributes), 8)

    def test_attribute_names_and_values(self):
        for name in ("Service", "1abc", "a b", "a" * 65, "", "a/b", ACCENT):
            self.assertRefused("attributes", {name: "v"})
        self.assertRefused(
            "attributes", {"name": "a b"}, {"name": "v" * 129}, {"name": ""}, {"name": 3}
        )
        self.assertEqual(len(item(attributes={"a" * 64: "v/w:x" + "v" * 123}).attributes), 1)

    def test_value_max(self):
        self.assertRefused("value_max", 0, -1, 2561, 4096, True, 10.0, "10", None)
        self.assertEqual((item(value_max=1).value_max, item(value_max=2560).value_max), (1, 2560))

    def test_value_pattern(self):
        self.assertRefused("value_pattern", None, b"t1", 5)
        with self.assertRaises(ValueError) as caught:
            item(value_pattern="(")
        self.assertEqual(str(caught.exception), "item pattern")

    def test_accepts_the_whole_value_only(self):
        found, loose = item(), item(value_pattern=".+")
        self.assertTrue(found.accepts(VALUE))
        for bad in ("x" + VALUE, VALUE + ".", VALUE + "\n", "", None, RAW, "t1.ABCDEFGH"):
            self.assertFalse(found.accepts(bad), bad)
        self.assertFalse(item(value_max=11).accepts("t1.abcdefghij"), "longer than value_max")
        for bad in ("with space", "tab\there", "\x7f", ACCENT):
            self.assertFalse(loose.accepts(bad), bad)
        self.assertTrue(loose.accepts("!~" * 3))


class MacTests(VaultTestCase):
    def test_probe_argv_environment_and_timeout(self):
        vault, runner = mac()
        self.assertEqual(vault.probe(), ("present", None))
        self.assertEqual(runner.calls, [(PROBE, None, CHILD, 20)])

    def test_read_puts_w_before_the_keychain(self):
        vault, runner = mac()
        self.assertEqual(vault.read(), VALUE)
        self.assertEqual(runner.calls, [(READ, None, CHILD, 20)])

    def test_delete_argv_and_results(self):
        vault, runner = mac()
        self.assertEqual((vault.delete(), vault.delete()), (True, False))
        self.assertEqual([call[0] for call in runner.calls], [DELETE, DELETE])

    def test_store_writes_one_hex_line_on_stdin_then_reads_back(self):
        vault, runner = mac(Runner(OTHER))
        self.assertEqual(vault.store(VALUE), "saved")
        line = "add-generic-password -U -a " + ACCOUNT + " -s " + SERVICE + " -X " + RAW.hex()
        line += " " + KEYCHAIN + "\n"
        write = ([SECURITY, "-i"], line.encode("ascii"), CHILD, 20)
        self.assertEqual(runner.calls, [(READ, None, CHILD, 20), write, (READ, None, CHILD, 20)])
        self.assertEqual(runner.value, VALUE)

    def test_the_secret_is_never_in_argv_or_the_environment(self):
        vault, runner = mac(Runner(OTHER))
        for operation in (lambda: vault.store(VALUE), vault.probe, vault.read, vault.delete):
            operation()
        for argv, _, env, _ in runner.calls:
            text = " ".join(argv + list(env.values()))
            for secret in (VALUE, OTHER, RAW.hex(), RAW_OTHER.hex()):
                self.assertNotIn(secret, text)

    def test_the_child_environment_is_exactly_the_sealed_one(self):
        os.environ.update(
            OS_VAULT_CANARY="leak", DYLD_INSERT_LIBRARIES="/tmp/x.dylib", HOME="/other"
        )
        vault, runner = mac()
        self.assertEqual((vault.probe(), vault.read()), (("present", None), VALUE))
        self.assertEqual([call[2] for call in runner.calls], [CHILD, CHILD])
        self.assertEqual(V.MacKeychain(item(), HOME, USER, UID).env, CHILD)

    def test_probe_exit_mapping(self):
        cases = {0: ("present", None), 44: ("missing", None), 36: ("locked", "keychain")}
        cases.update({51: ("locked", "keychain"), 1: ("unavailable", "failed")})
        cases.update({128: ("unavailable", "failed"), 45: ("unavailable", "failed")})
        for code, expected in cases.items():
            self.assertEqual(mac(Runner(None, (code, b"")))[0].probe(), expected, code)

    def test_read_exit_mapping(self):
        cases = {44: ("missing", None), 36: ("locked", "keychain"), 51: ("locked", "keychain")}
        cases.update({1: ("unavailable", "failed"), 2: ("unavailable", "failed")})
        for code, refusal in cases.items():
            with self.refused(*refusal):
                mac(Runner(None, (code, RAW + b"\n")))[0].read()

    def test_delete_exit_mapping(self):
        cases = {36: ("locked", "keychain"), 51: ("locked", "keychain"), 1: ("failed", "failed")}
        for code, refusal in cases.items():
            with self.refused(*refusal):
                mac(Runner(None, (code, b"")))[0].delete()
        with self.refused("failed", "failed"):
            mac(Runner(None, V.Refused("unavailable", "timeout")))[0].delete()

    def test_stdout_over_the_cap_is_unreadable(self):
        vault = mac(Runner(None, (0, b"a" * 8193), (0, b"a" * 8192), (0, b"t" * 8193)))[0]
        self.assertEqual((vault.probe(), vault.probe()), (("unreadable", None), ("present", None)))
        with self.refused("unreadable"):
            vault.read()

    def test_read_takes_exactly_the_value_and_one_lf(self):
        outputs = [RAW, RAW + b"\n\n", RAW + b" \n", b" " + RAW + b"\n", RAW + b"\r\n", b"\n"]
        outputs += [
            ("t1." + ACCENT + "abcd\n").encode("utf-8"),
            b"t1.SHORT\n",
            b"t1." + b"a" * 65 + b"\n",
        ]
        for out in outputs:
            with self.refused("unreadable"):
                mac(Runner(None, (0, out)))[0].read()

    def test_tool_checks_before_any_spawn(self):
        cases = [
            (FileNotFoundError(2, "x"), "tool_missing"),
            (PermissionError(13, "x"), "tool_missing"),
        ]
        cases += [(node(LNK, 0o755, 0), "tool_unsafe"), (node(REG, 0o755, 501), "tool_unsafe")]
        cases += [(node(REG, 0o775, 0), "tool_unsafe"), (node(REG, 0o757, 0), "tool_unsafe")]
        cases += [(node(DIR, 0o755, 0), "tool_unsafe")]
        for found, reason in cases:
            vault, runner = mac(lstat=mac_lstat(tool=found))
            self.assertEqual(vault.probe(), ("unavailable", reason))
            for operation, arguments in (("read", ()), ("store", (VALUE,)), ("delete", ())):
                with self.refused("unavailable", reason):
                    getattr(vault, operation)(*arguments)
            self.assertEqual(runner.calls, [], reason)

    def test_login_keychain_checks_before_any_spawn(self):
        cases = (FileNotFoundError(2, "x"), PermissionError(13, "x"), node(REG, 0o600, 0))
        for found in cases + (node(DIR, 0o700), node(LNK, 0o600)):
            vault, runner = mac(lstat=mac_lstat(keychain=found))
            self.assertEqual(vault.probe(), ("unavailable", "no_login_keychain"))
            with self.refused("unavailable", "no_login_keychain"):
                vault.store(VALUE)
            self.assertEqual(runner.calls, [], found)

    def test_home_and_user_must_be_plain_paths_and_names(self):
        cases = (("/home/with space", USER), (None, USER), ("relative/home", USER), (HOME, None))
        for home, user in cases:
            lstat = mac_lstat(home if isinstance(home, str) else HOME)
            vault, runner = mac(lstat=lstat, home=home, user=user)
            self.assertEqual(vault.probe(), ("unavailable", "no_login_keychain"), home)
            self.assertEqual(runner.calls, [])

    def test_store_refuses_a_value_the_item_does_not_accept(self):
        for bad in ("t1.SHORT", "t1.abcdefgh x", "", None, RAW):
            lstat = mac_lstat()
            vault, runner = mac(Runner(OTHER), lstat)
            with self.refused("unreadable"):
                vault.store(bad)
            self.assertEqual((runner.calls, lstat.calls), ([], []))

    def test_store_write_failures_have_no_read_back(self):
        for reply in (
            (1, b""),
            (44, b""),
            V.Refused("unavailable", "timeout"),
            V.Refused("unreadable"),
        ):
            runner = Runner(OTHER, (0, RAW_OTHER + b"\n"), reply)
            with self.refused("failed", "failed"):
                mac(runner)[0].store(VALUE)
            self.assertEqual(len(runner.calls), 2, reply)

    def test_store_stops_when_the_previous_read_is_locked(self):
        runner = Runner(OTHER)
        runner.locked = True
        with self.refused("locked", "keychain"):
            mac(runner)[0].store(VALUE)
        self.assertEqual(len(runner.calls), 1)

    def test_store_outcomes_saved_unchanged_removed(self):
        self.assertEqual(mac(Runner())[0].store(VALUE), "saved")
        runner = Runner(OTHER)
        runner.ignore = True
        with self.refused("failed", "unchanged"):
            mac(runner)[0].store(VALUE)
        self.assertEqual((runner.value, [call[0] for call in runner.calls][-1]), (OTHER, READ))
        runner = Runner(OTHER)
        runner.damage = True
        with self.refused("failed", "removed"):
            mac(runner)[0].store(VALUE)
        deletes = [call for call in runner.calls if call[0] == DELETE]
        self.assertEqual((len(deletes), runner.value), (1, None))

    def test_store_when_the_delete_after_a_bad_read_back_fails(self):
        replies = ((0, RAW_OTHER + b"\n"), (0, b""), (0, RAW_DAMAGED + b"\n"), (1, b""))
        runner = Runner(OTHER, *replies)
        with self.refused("failed", "failed"):
            mac(runner)[0].store(VALUE)
        self.assertEqual([call[0] for call in runner.calls][-1], DELETE)

    def test_store_when_the_read_back_is_refused(self):
        runner = Runner(OTHER, (0, RAW_OTHER + b"\n"), (0, b""), (36, b""), (0, b""))
        with self.refused("failed", "removed"):
            mac(runner)[0].store(VALUE)
        self.assertEqual([call[0] for call in runner.calls][-1], DELETE)

    def test_the_line_is_one_lf_terminated_line_of_hex(self):
        data = mac()[0].line(VALUE)
        self.assertEqual((data.count(b"\n"), data.count(b"\r"), data.count(b"\0")), (1, 0, 0))
        head = b"add-generic-password -U -a " + ACCOUNT.encode() + b" -s " + SERVICE.encode()
        self.assertEqual(
            data, head + b" -X " + RAW.hex().encode() + b" " + KEYCHAIN.encode() + b"\n"
        )
        self.assertNotIn(RAW, data)

    def test_the_line_refuses_a_cr_lf_or_nul_that_bypassed_the_item(self):
        for field, bad in (("account", "a\rb"), ("service", "a\nb"), ("account", "a\0b")):
            vault = mac()[0]
            setattr(vault.item, field, bad)
            with self.refused("unavailable", "failed"):
                vault.line(VALUE)

    def test_the_line_bound_is_4000_bytes_and_nothing_spawns_beyond_it(self):
        fixed = len("add-generic-password -U -a  -s  -X  " + TAIL)
        fixed += len(ACCOUNT) + len(SERVICE) + 2 * len(VALUE)
        for extra, spawned in ((0, True), (1, False)):
            home = "/" + "h" * (4000 - fixed - 1 + extra)
            vault, runner = mac(Runner(), mac_lstat(home), home=home)
            if spawned:
                self.assertEqual((len(vault.line(VALUE)), vault.store(VALUE)), (4001, "saved"))
                self.assertEqual(len(runner.calls), 3)
            else:
                with self.refused("unavailable", "line_too_long"):
                    vault.store(VALUE)
                self.assertEqual(runner.calls, [])

    def test_with_the_real_lstat_and_no_login_keychain_nothing_is_spawned(self):
        runner = Runner(VALUE)
        vault = V.MacKeychain(item(), "/nonexistent-os-vault-test-home", USER, UID, runner)
        status, reason = vault.probe()
        self.assertEqual(status, "unavailable")
        self.assertIn(reason, ("tool_missing", "tool_unsafe", "no_login_keychain"))
        self.assertEqual(runner.calls, [])


def popen(out=RAW + b"\n", code=0, stall=False, error=None):
    made = []

    class Child:
        def __init__(self, argv, **options):
            if error is not None:
                raise error
            self.argv, self.options, self.inputs, self.killed = argv, options, [], False
            self.returncode = code
            made.append(self)

        def communicate(self, data=None, timeout=None):
            self.inputs.append((data, timeout))
            if stall and len(self.inputs) == 1:
                raise subprocess.TimeoutExpired(self.argv, timeout)
            return out, None

        def kill(self):
            self.killed = True

    return Child, made


class SpawnTests(VaultTestCase):
    def test_spawn_options_without_input(self):
        child, made = popen()
        env = dict(CHILD)
        with mock.patch.object(subprocess, "Popen", child):
            self.assertEqual(V._spawn(PROBE, None, env, 20), (0, RAW + b"\n"))
        expected = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "cwd": "/"}
        expected.update(stderr=subprocess.DEVNULL, close_fds=True, env=env)
        self.assertEqual(
            (made[0].argv, made[0].options, made[0].inputs), (PROBE, expected, [(None, 20)])
        )
        self.assertIs(made[0].options["env"], env)

    def test_spawn_options_with_input(self):
        child, made = popen(out=None, code=7)
        with mock.patch.object(subprocess, "Popen", child):
            self.assertEqual(V._spawn([SECURITY, "-i"], b"line\n", dict(CHILD), 20), (7, b""))
        options = made[0].options
        self.assertEqual(
            (options["stdin"], options["stderr"]), (subprocess.PIPE, subprocess.DEVNULL)
        )
        self.assertEqual(made[0].inputs, [(b"line\n", 20)])

    def test_a_stalled_child_is_killed(self):
        child, made = popen(stall=True)
        with mock.patch.object(subprocess, "Popen", child), self.refused("unavailable", "timeout"):
            V._spawn([SECURITY, "-i"], b"line\n", dict(CHILD), 20)
        self.assertEqual((made[0].killed, made[0].inputs), (True, [(b"line\n", 20), (None, None)]))

    def test_a_child_that_cannot_start_is_unavailable(self):
        for error in (OSError(2, "x"), FileNotFoundError(2, "x"), PermissionError(13, "x")):
            child, _ = popen(error=error)
            with (
                mock.patch.object(subprocess, "Popen", child),
                self.refused("unavailable", "failed"),
            ):
                V._spawn([SECURITY], None, dict(CHILD), 20)

    def test_the_keychain_backend_spawns_with_the_call_timeout(self):
        child, made = popen()
        vault = V.MacKeychain(item(), HOME, USER, UID, None, mac_lstat())
        with mock.patch.object(subprocess, "Popen", child):
            self.assertEqual(vault.read(), VALUE)
        self.assertEqual((made[0].inputs, made[0].options["env"]), ([(None, 20)], CHILD))


if __name__ == "__main__":
    unittest.main()
