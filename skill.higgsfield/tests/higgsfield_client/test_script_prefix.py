"""The self-check of design 3.7, in its order: the prefix (-I, -S, -B, never -O, Python 3.9 or
later); the refused variables, named and never valued, LD_ and DYLD_ included; the platforms of
each script (the Agent scripts POSIX only, hf_terminal.py POSIX and Windows); the account HOME
(POSIX only); the turn-folder rule of the turn words (PWD naming the real folder, env -C moves,
real paths, the turn and skill folder shapes); the terminal rule of the user words (terminals,
workspaces by given and real path, PWD on POSIX only, Windows paths split on both separators
and compared without case); a refusal prints only its result line; each module run directly
exits 2 silently; and sealed child processes that run 0600 copies as Core does, with ssl and
hashlib not loaded on a refusal.
"""

import hashlib
import io
import json
import ntpath
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

REFUSED = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
SEALED = ("HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "TMPDIR", "PWD")
GOOD = types.SimpleNamespace(isolated=1, no_site=1, optimize=0)
HOME, RECEIPT, SAME = "/Users/tester", "0123456789abcdef", object()
USER_WORDS = ("signin", "signout", "caps", "resolve")
TURN_WORDS = {"rest": ("attach",), "review": ("estimate",), "write": ("generate", "cancel")}
TURN_WORDS["terminal"] = ()
MODULES = ("hf_model.py", "hf_profiles.py", "hf_store.py", "hf_wire.py", "os_vault.py")
MODULES += ("hf_results.py",)
PYTHON = S.PREFIX[0] if os.access(S.PREFIX[0], os.X_OK) else sys.executable
ESTIMATE = ["estimate", "--profile=recraft", "--aspect=1:1", "--format=jpg", "--prompt=A red fox"]
GENERATE = ["generate", "--max-usd=0.04", "--spend=up to 0.04 USD of my Higgsfield balance"]
GENERATE += ["--send-prompt-to=Higgsfield and Recraft", "--expect=g-" + "0" * 32]
GENERATE += ["--confirm=ABCDEFGH23"] + ESTIMATE[1:]
ATTACH = ["attach", "--send-image-to=my model provider on later turns", "--receipt=" + RECEIPT]
ATTACH += ["--image=1"]
WORDS_ARGV = {"estimate": ESTIMATE, "generate": GENERATE, "attach": ATTACH}
WORDS_ARGV.update(
    cancel=["cancel", "--receipt=" + RECEIPT], resolve=["resolve", "--receipt=" + RECEIPT]
)
WORDS_ARGV.update(signin=["signin"], signout=["signout"], caps=["caps"], receipts=["receipts"])
SCRIPT_OF = {"estimate": "hf_review.py", "generate": "hf_write.py", "cancel": "hf_write.py"}
SCRIPT_OF.update(attach="hf_rest.py", receipts="hf_rest.py")
SCRIPT_OF.update({word: "hf_terminal.py" for word in USER_WORDS})
# Loads hf_rest.py as an entry script would, then reports what sys.modules holds.
PROBE = """\
import importlib.util, sys
spec = importlib.util.spec_from_file_location("hf_rest", sys.argv[1])
module = importlib.util.module_from_spec(spec)
module.PROGRAM = ("hf_review.py", ("estimate",), ("estimate",), (), ("posix",))
try:
    spec.loader.exec_module(module)
    code = None
except SystemExit as stop:
    code = stop.code
names = ("ssl", "_ssl", "hashlib", "_hashlib", "http.client", "socket", "ctypes", "subprocess")
found = sorted(name for name in names if name in sys.modules)
import json
sys.stdout.write(json.dumps({"probe": True, "code": code, "loaded": found}) + "\\n")
"""
# The child believes it runs on Windows once the guard's own imports are done; nothing else
# changes.
AS_WINDOWS = net.GUARD.replace("_path = sys.argv[2]\n", "os.name = 'nt'\n_path = sys.argv[2]\n")


def place(name):
    """The place a real run checks with: name, words, turn words, user words, platforms."""
    module = S.load(name)
    if name == "rest":
        return module.NAME, tuple(module.FORMS), module.TURN_WORDS, (), module.PLATFORMS
    user = module.USER_WORDS if name == "terminal" else ()
    turn = () if name == "terminal" else module.TURN_WORDS
    return module.NAME, module.WORDS, turn, user, module.PROGRAM.platforms


def probe(**changes):
    found = {"flags": GOOD, "environ": {"HOME": HOME}, "version": (3, 9, 6), "os_name": "posix"}
    found.update(dont_write_bytecode=True, home=HOME)
    found.update(changes)
    return found


def layout(base, parent, turn, skill, name):
    """<base>/<parent>/<turn>/work and inputs/<skill>/<name>, a copy of the plugin's script."""
    root = Path(base) / parent / turn
    (root / "work").mkdir(parents=True, exist_ok=True)
    (root / "inputs" / skill).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(S.SKILL_DIR / name), str(root / "inputs" / skill / name))
    return str(root / "work"), str(root / "inputs" / skill / name)


class PrefixTests(unittest.TestCase):
    """3.7 step 2.1: bad_prefix, and step 2.2: the refused variables."""

    def setUp(self):
        self.rest = S.load("rest")

    def test_the_documented_prefix_passes(self):
        ok = self.rest.prefix_ok
        for version in ((3, 9, 0), (3, 9, 6), (3, 14, 5, "final", 0), (4, 0, 0)):
            self.assertTrue(ok(GOOD, True, version), version)

    def test_isolated_mode_is_required(self):
        for flags in (types.SimpleNamespace(isolated=0, no_site=1, optimize=0),):
            self.assertFalse(self.rest.prefix_ok(flags, True, (3, 14, 5)))
        self.assertFalse(
            self.rest.prefix_ok(types.SimpleNamespace(no_site=1, optimize=0), True, (3, 9))
        )

    def test_no_site_is_required(self):
        flags = types.SimpleNamespace(isolated=1, no_site=0, optimize=0)
        self.assertFalse(self.rest.prefix_ok(flags, True, (3, 14, 5)))
        flags = types.SimpleNamespace(isolated=1, optimize=0)
        self.assertFalse(self.rest.prefix_ok(flags, True, (3, 14, 5)))

    def test_bytecode_writing_must_be_off(self):
        for value in (False, 1, None, "yes"):
            self.assertFalse(self.rest.prefix_ok(GOOD, value, (3, 14, 5)), value)

    def test_python_3_9_or_later(self):
        for version in ((3, 8, 18), (3, 8, 0), (2, 7, 18), (3, 0, 0)):
            self.assertFalse(self.rest.prefix_ok(GOOD, True, version), version)

    def test_optimize_flags_are_refused(self):
        """S10: -O and -OO would strip assert statements; the scripts never depend on them."""
        for level in (1, 2):
            flags = types.SimpleNamespace(isolated=1, no_site=1, optimize=level)
            self.assertFalse(self.rest.prefix_ok(flags, True, (3, 14, 5)), level)
        self.assertFalse(
            self.rest.prefix_ok(types.SimpleNamespace(isolated=1, no_site=1), True, (3, 9))
        )

    def test_the_refused_names_and_prefixes_are_the_design_lists(self):
        self.assertEqual(
            (self.rest.REFUSED_NAMES, self.rest.REFUSED_PREFIXES), (REFUSED, ("LD_", "DYLD_"))
        )

    def test_each_refused_name_is_found(self):
        for name in REFUSED:
            self.assertEqual(self.rest.refused_variable(list(SEALED) + [name]), name)

    def test_every_ld_and_dyld_name_is_found(self):
        names = ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "LD_", "DYLD_INSERT_LIBRARIES")
        for name in names + ("DYLD_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH", "DYLD_"):
            self.assertEqual(self.rest.refused_variable(["HOME", name, "PWD"]), name)

    def test_the_names_the_shim_adds_and_other_names_pass(self):
        others = ["SDKROOT", "CPATH", "LIBRARY_PATH", "MANPATH", "PYTHONPATH", "OLD_LD_X"]
        others += ["ld_preload", "XDG_CONFIG_HOME", "SSLKEYLOGFILE", "SSL", "DYLD", "LD"]
        self.assertIsNone(self.rest.refused_variable(list(SEALED) + others))
        self.assertIsNone(self.rest.refused_variable([]))

    def test_the_first_refused_name_in_sorted_order_is_named(self):
        self.assertEqual(self.rest.refused_variable(["SSL_CERT_FILE", "LD_X", "DYLD_X"]), "DYLD_X")


class SelfCheckTests(unittest.TestCase):
    """3.7 step 2: the order of the checks, the platforms and the account HOME."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="higgsfield-self-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.rest = S.load("rest")
        self.turn = stores.Turn(self.temp, S.TURNS[0], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES)

    def check(self, word, name="rest", cwd=None, script=None, terminal=True, named=SAME, **changes):
        cwd = str(self.temp) if cwd is None else str(cwd)
        script = str(S.SKILL_DIR / S.ENTRY[name]) if script is None else str(script)
        named = cwd if named is SAME else named
        found = self.rest.self_check(
            [word], place(name), cwd, script, lambda: terminal, named, probe(**changes)
        )
        return None if found is None else (found.code, found.extra)

    def test_the_documented_prefix_and_place_pass(self):
        for name, word in (("rest", "check"), ("rest", "receipts"), ("terminal", "signin")):
            self.assertIsNone(self.check(word, name), (name, word))
        hooks = self.turn.hooks("hf_review.py")
        self.assertIsNone(self.check("estimate", "review", hooks["cwd"], hooks["script"]))

    def test_bad_prefix_comes_first(self):
        flags = types.SimpleNamespace(isolated=0, no_site=1, optimize=0)
        environ = {"HOME": "/elsewhere", "OPENSSL_CONF": "/x"}
        found = self.check(
            "estimate", "review", flags=flags, environ=environ, os_name="nt", named=None
        )
        self.assertEqual(found, ("bad_prefix", {}))

    def test_a_refused_variable_comes_before_the_platform(self):
        environ = {"HOME": "/elsewhere", "LD_LIBRARY_PATH": "/x"}
        found = self.check("estimate", "review", environ=environ, os_name="nt", pwd=None)
        self.assertEqual(found, ("unexpected_environment", {"variable": "LD_LIBRARY_PATH"}))

    def test_the_platform_comes_before_home(self):
        found = self.check("check", environ={"HOME": "/elsewhere"}, pwd=None)
        self.assertEqual(found, ("unsupported_platform", {}))
        found = self.check("check", environ={"HOME": "/elsewhere"}, os_name="nt")
        self.assertEqual(found, ("unsupported_platform", {}))

    def test_home_comes_before_the_folder_and_terminal_rules(self):
        home = ("unexpected_environment", {"variable": "HOME"})
        self.assertEqual(self.check("estimate", "review", environ={"HOME": "/elsewhere"}), home)
        self.assertEqual(self.check("signin", "terminal", environ={}, terminal=False), home)

    def test_a_refused_variable_is_named_and_never_valued(self):
        environ = {"HOME": HOME, "OPENSSL_CONF": "/private/value-of-openssl-conf"}
        found = self.rest.self_check(
            ["check"],
            place("rest"),
            str(self.temp),
            "/x/hf_rest.py",
            bool,
            None,
            probe(environ=environ),
        )
        self.assertEqual(
            (found.code, found.extra), ("unexpected_environment", {"variable": "OPENSSL_CONF"})
        )
        out = io.StringIO()
        self.rest.refuse(["check"], place("rest")[1], found, out)
        self.assertNotIn("value-of-openssl-conf", out.getvalue())
        self.assertIn('"variable":"OPENSSL_CONF"', out.getvalue())

    def test_a_refused_name_that_is_not_plain_is_not_echoed(self):
        for name in ("LD_" + "X" * 70, "LD_A B", "DYLD_" + chr(0xE9)):
            found = self.check("check", environ={"HOME": HOME, name: "1"})
            self.assertEqual(found, ("unexpected_environment", {"variable": None}), ascii(name))

    def test_the_agent_scripts_run_on_posix_only(self):
        for name in ("rest", "review", "write"):
            self.assertEqual(place(name)[4], ("posix",), name)
            program = S.load(name).REST_PROGRAM if name == "rest" else S.load(name).PROGRAM
            self.assertEqual(program.platforms, ("posix",), name)
            for system in ("nt", "java", "ce", ""):
                found = self.check(
                    "check" if name == "rest" else "x", name, os_name=system, environ={}
                )
                self.assertEqual(found, ("unsupported_platform", {}), (name, system))

    def test_hf_terminal_runs_on_posix_and_windows(self):
        self.assertEqual(place("terminal")[4], ("posix", "nt"))
        for word in USER_WORDS:
            self.assertIsNone(
                self.check(word, "terminal", os_name="nt", environ={}, named=None), word
            )
            self.assertIsNone(self.check(word, "terminal"), word)
        self.assertEqual(
            self.check("signin", "terminal", os_name="java"), ("unsupported_platform", {})
        )

    def test_posix_without_the_pwd_module_is_unsupported(self):
        for name, word in (("rest", "check"), ("terminal", "signin"), ("review", "estimate")):
            self.assertEqual(self.check(word, name, pwd=None), ("unsupported_platform", {}))
        self.assertIsNone(self.check("signin", "terminal", pwd=None, os_name="nt", named=None))

    def test_home_must_be_the_account_home(self):
        home = ("unexpected_environment", {"variable": "HOME"})
        cases = [{"environ": {"HOME": HOME + "/elsewhere"}}, {"environ": {}}]
        cases += [
            {"environ": {"HOME": HOME + "/"}},
            {"home": "Users/tester", "environ": {"HOME": "Users/tester"}},
        ]
        cases += [{"home": None, "environ": {"HOME": HOME}}, {"home": "", "environ": {"HOME": ""}}]
        for changes in cases:
            self.assertEqual(self.check("check", **changes), home, changes)
            self.assertEqual(self.check("signin", "terminal", **changes), home, changes)
        self.assertIsNone(self.check("check", home=HOME + "/", environ={"HOME": HOME + "/"}))

    def test_home_is_not_checked_on_windows(self):
        for environ in ({}, {"HOME": "/elsewhere"}):
            self.assertIsNone(
                self.check("caps", "terminal", os_name="nt", environ=environ, home=None)
            )

    def test_an_account_that_cannot_be_looked_up_is_a_home_refusal(self):
        account = self.rest.pwd
        if account is None:
            self.skipTest("POSIX only")
        changes = probe()
        del changes["home"]
        with mock.patch.object(account, "getpwuid", side_effect=KeyError("uid")):
            found = self.rest.self_check(
                ["check"], place("rest"), str(self.temp), "/x", bool, None, changes
            )
        self.assertEqual(
            (found.code, found.extra), ("unexpected_environment", {"variable": "HOME"})
        )
        record = types.SimpleNamespace(pw_dir=HOME)
        with mock.patch.object(account, "getpwuid", return_value=record):
            found = self.rest.self_check(
                ["check"], place("rest"), str(self.temp), "/x", bool, None, changes
            )
        self.assertIsNone(found)


class TurnRuleTests(unittest.TestCase):
    """3.7 step 2.5: <A>/agent-session-workspaces/<turn>/work and its inputs/skill-*/<script>."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="higgsfield-turn-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.rest = S.load("rest")
        self.turn = stores.Turn(self.temp, S.TURNS[0], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES)
        self.other = stores.Turn(
            self.temp / "other", S.TURNS[1], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES
        )
        self.work = str(self.turn.work)

    def script(self, name="hf_review.py", turn=None):
        return str((turn or self.turn).skill / name)

    def check(self, word, name, cwd, script, named=SAME):
        named = str(cwd) if named is SAME else named
        found = self.rest.self_check(
            [word], place(name), str(cwd), str(script), lambda: True, named, probe()
        )
        return None if found is None else (found.code, found.extra)

    def test_turn_of_names_the_turn_of_its_own_copy(self):
        for name in ("hf_review.py", "hf_write.py", "hf_rest.py"):
            self.assertEqual(
                self.rest.turn_of(self.work, self.script(name), name), S.TURNS[0], name
            )
        found = self.rest.turn_of(
            str(self.other.work), self.script("hf_write.py", self.other), "hf_write.py"
        )
        self.assertEqual(found, S.TURNS[1])

    def test_the_folder_must_be_the_turns_work_folder(self):
        for cwd in (
            self.turn.root,
            self.turn.outputs,
            self.turn.root / "inputs",
            self.turn.skill,
            self.temp,
        ):
            self.assertIsNone(self.rest.turn_of(str(cwd), self.script(), "hf_review.py"), cwd)
        work = self.turn.root / "work2"
        work.mkdir()
        self.assertIsNone(self.rest.turn_of(str(work), self.script(), "hf_review.py"))

    def test_the_turn_must_lie_in_agent_session_workspaces(self):
        for parent in (
            "plain",
            "agent-session-workspace",
            "Agent-Session-Workspaces",
            "workspaces",
        ):
            cwd, script = layout(
                self.temp / "p", parent, S.TURNS[2], S.SKILL_FOLDER, "hf_review.py"
            )
            self.assertIsNone(self.rest.turn_of(cwd, script, "hf_review.py"), parent)
        workspaces = "agent-session-workspaces"
        cwd, script = layout(
            self.temp / "p", workspaces, S.TURNS[2], S.SKILL_FOLDER, "hf_review.py"
        )
        self.assertEqual(self.rest.turn_of(cwd, script, "hf_review.py"), S.TURNS[2])

    def test_the_turn_folder_has_a_lowercase_uuid_name(self):
        for turn in (
            "x",
            S.TURNS[2].upper(),
            S.TURNS[2][:-1],
            S.TURNS[2] + "0",
            "{" + S.TURNS[2] + "}",
        ):
            cwd, script = layout(
                self.temp / "u", "agent-session-workspaces", turn, S.SKILL_FOLDER, "hf_review.py"
            )
            self.assertIsNone(self.rest.turn_of(cwd, script, "hf_review.py"), turn)

    def test_the_script_must_lie_in_the_turns_inputs_skill_folder(self):
        inputs = self.turn.root / "inputs"
        planted = []
        folders = (
            self.turn.work,
            self.turn.outputs,
            inputs,
            inputs / "not-a-skill",
            self.turn.skill / "sub",
        )
        folders += (self.turn.outputs / S.SKILL_FOLDER, self.turn.work / S.SKILL_FOLDER)
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(S.SKILL_DIR / "hf_review.py"), str(folder / "hf_review.py"))
            planted.append(str(folder / "hf_review.py"))
        planted += [str(S.SKILL_DIR / "hf_review.py"), str(self.temp / "hf_review.py")]
        for script in planted:
            self.assertIsNone(self.rest.turn_of(self.work, script, "hf_review.py"), script)

    def test_the_skill_folder_has_32_lowercase_hex_digits(self):
        inputs, name = self.turn.root / "inputs", "hf_review.py"
        for folder in (
            "skill-" + "0" * 31,
            "skill-" + "0" * 33,
            "skill-" + "A" * 32,
            "skill_" + "0" * 32,
        ):
            (inputs / folder).mkdir()
            shutil.copyfile(str(S.SKILL_DIR / name), str(inputs / folder / name))
            self.assertIsNone(
                self.rest.turn_of(self.work, str(inputs / folder / name), name), folder
            )
        (inputs / ("skill-" + "f" * 32)).mkdir()
        shutil.copyfile(str(S.SKILL_DIR / name), str(inputs / ("skill-" + "f" * 32) / name))
        found = self.rest.turn_of(self.work, str(inputs / ("skill-" + "f" * 32) / name), name)
        self.assertEqual(found, S.TURNS[0])

    def test_the_script_must_carry_its_own_name_and_turn(self):
        self.assertIsNone(self.rest.turn_of(self.work, self.script("hf_write.py"), "hf_review.py"))
        self.assertIsNone(
            self.rest.turn_of(self.work, self.script("hf_review.py", self.other), "hf_review.py")
        )
        self.assertIsNone(self.rest.turn_of(str(self.other.work), self.script(), "hf_review.py"))

    def test_real_paths_count_for_the_turn_rule(self):
        link, skill_link = self.temp / "link", self.temp / "skill-link"
        os.symlink(self.work, str(link))
        os.symlink(str(self.turn.skill), str(skill_link))
        self.assertEqual(self.rest.turn_of(str(link), self.script(), "hf_review.py"), S.TURNS[0])
        self.assertEqual(
            self.rest.turn_of(self.work, str(skill_link / "hf_review.py"), "hf_review.py"),
            S.TURNS[0],
        )
        planted = self.turn.root / "inputs" / ("skill-" + "e" * 32)
        planted.mkdir()
        os.symlink(str(S.SKILL_DIR / "hf_review.py"), str(planted / "hf_review.py"))
        self.assertIsNone(
            self.rest.turn_of(self.work, str(planted / "hf_review.py"), "hf_review.py")
        )

    def test_pwd_must_name_the_real_folder(self):
        same, folder = self.rest.same_folder, str(self.temp)
        os.symlink(folder, str(self.temp / "again"))
        for named in (folder, folder + "/.", str(self.temp / "again"), folder + "/"):
            self.assertTrue(same(named, folder), named)
        for named in (None, "", "relative", folder + "/again/..", "/", folder + "x", self.work):
            self.assertFalse(same(named, folder), named)

    def test_every_turn_word_refuses_outside_its_turn(self):
        for name, words in TURN_WORDS.items():
            for word in words:
                found = self.check(word, name, self.temp, self.script(S.ENTRY[name]))
                self.assertEqual(found, ("bad_cwd", {}), word)
                found = self.check(word, name, self.work, str(S.SKILL_DIR / S.ENTRY[name]))
                self.assertEqual(found, ("bad_cwd", {}), word)
                self.assertIsNone(
                    self.check(word, name, self.work, self.script(S.ENTRY[name])), word
                )

    def test_a_moved_folder_is_bad_cwd(self):
        """Core sets PWD to the folder it chose; /usr/bin/env -C moves the process without it."""
        cwd, script = str(self.other.work), self.script("hf_write.py", self.other)
        for named in (self.work, None, "", "work", str(self.temp), str(self.turn.root)):
            self.assertEqual(
                self.check("generate", "write", cwd, script, named), ("bad_cwd", {}), named
            )
        link = self.temp / "work-link"
        os.symlink(cwd, str(link))
        self.assertIsNone(self.check("generate", "write", cwd, script, str(link)), "a link to it")

    def test_other_words_ignore_the_folder(self):
        for word in ("check", "receipts", "status", "save"):
            self.assertIsNone(self.check(word, "rest", "/", "/nowhere/hf_rest.py", None), word)


class TerminalRuleTests(unittest.TestCase):
    """3.7 step 2.6: terminals on both ends, no workspace, PWD on POSIX only."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="higgsfield-terminal-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.rest = S.load("rest")
        self.turn = stores.Turn(self.temp, S.TURNS[0], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES)
        self.plain = str(S.SKILL_DIR / "hf_terminal.py")

    def check(self, word, cwd, script, terminal=True, named=SAME, **changes):
        named = str(cwd) if named is SAME else named
        found = self.rest.self_check(
            [word],
            place("terminal"),
            str(cwd),
            str(script),
            lambda: terminal,
            named,
            probe(**changes),
        )
        return None if found is None else found.code

    def test_in_workspace_by_given_and_real_path(self):
        inside = self.rest.in_workspace
        self.assertTrue(inside(str(self.turn.work), self.plain))
        self.assertTrue(inside(str(self.temp), str(self.turn.skill / "hf_terminal.py")))
        self.assertTrue(inside("/x/agent-session-workspaces/y", "/x/s.py"), "the given path")
        self.assertFalse(inside(str(self.temp), self.plain))
        self.assertFalse(
            inside("/x/agent-session-workspaces-old/y", "/x/Agent-Session-Workspaces/s.py")
        )
        link, script = self.temp / "plain", self.temp / "script.py"
        os.symlink(str(self.turn.work), str(link))
        os.symlink(str(self.turn.skill / "hf_terminal.py"), str(script))
        self.assertTrue(inside(str(link), self.plain), "a link into a turn: the real path counts")
        self.assertTrue(inside(str(self.temp), str(script)), "a script linked from a turn")
        self.assertTrue(inside(None, self.plain), "an unreadable path counts as inside")

    def test_windows_paths_split_on_both_separators_without_case(self):
        inside, cases = self.rest.in_workspace, []
        cases += [
            ("C:\\Users\\T\\agent-session-workspaces\\x\\work", "C:\\Tools\\hf_terminal.py", True)
        ]
        cases += [("C:/Users/T/Agent-Session-Workspaces/x/work", "C:/Tools/hf_terminal.py", True)]
        cases += [
            ("C:\\Users\\T", "C:\\base/AGENT-SESSION-WORKSPACES\\t/inputs\\hf_terminal.py", True)
        ]
        cases += [("\\\\server\\share\\agent-session-workspaces\\t\\work", "C:\\x.py", True)]
        cases += [("C:\\Users\\T\\Documents", "C:\\Tools\\hf_terminal.py", False)]
        cases += [
            ("C:\\Users\\T\\agent-session-workspaces-old\\x", "C:\\Tools\\hf_terminal.py", False)
        ]
        with mock.patch.object(os.path, "realpath", ntpath.realpath):
            for cwd, script, expected in cases:
                self.assertEqual(inside(cwd, script, True), expected, (cwd, script))

    def test_posix_paths_split_on_slashes_only_and_keep_case(self):
        inside = self.rest.in_workspace
        self.assertFalse(
            inside("/x\\agent-session-workspaces\\y", "/x/s.py"), "a backslash is a name byte"
        )
        self.assertFalse(inside("/x/AGENT-SESSION-WORKSPACES/y", "/x/s.py"))
        self.assertTrue(inside("/x\\y/agent-session-workspaces/z", "/x/s.py"))

    def test_user_words_need_a_terminal_on_both_ends(self):
        for word in USER_WORDS:
            self.assertEqual(
                self.check(word, self.temp, self.plain, terminal=False), "terminal_required"
            )
            self.assertIsNone(self.check(word, self.temp, self.plain), word)
            self.assertEqual(
                self.check(word, self.temp, self.plain, False, os_name="nt", environ={}),
                "terminal_required",
            )

    def test_user_words_refuse_in_a_workspace_by_given_or_real_path(self):
        link = self.temp / "into-turn"
        os.symlink(str(self.turn.work), str(link))
        inside = str(self.turn.skill / "hf_terminal.py")
        for cwd, script in ((self.turn.work, self.plain), (link, self.plain), (self.temp, inside)):
            for word in USER_WORDS:
                self.assertEqual(
                    self.check(word, cwd, script), "terminal_required", (word, cwd, script)
                )

    def test_user_words_need_pwd_naming_the_real_folder_on_posix(self):
        again = self.temp / "again"
        os.symlink(str(self.temp), str(again))
        for word in USER_WORDS:
            for named in (
                None,
                "",
                "relative",
                "/",
                str(self.turn.work),
                str(self.temp / "nowhere"),
            ):
                found = self.check(word, self.temp, self.plain, named=named)
                self.assertEqual(found, "terminal_required", (word, named))
            self.assertIsNone(self.check(word, self.temp, self.plain, named=str(again)), word)

    def test_windows_ignores_pwd_for_user_words(self):
        windows = {"os_name": "nt", "environ": {}}
        for word in USER_WORDS:
            for named in (None, "", "D:\\elsewhere", str(self.turn.work)):
                self.assertIsNone(
                    self.check(word, self.temp, self.plain, named=named, **windows), (word, named)
                )
        cwd = "C:\\Users\\T\\agent-session-workspaces\\" + S.TURNS[0] + "\\work"
        with mock.patch.object(os.path, "realpath", ntpath.realpath):
            found = self.check("signin", cwd, "C:\\Tools\\hf_terminal.py", named=None, **windows)
        self.assertEqual(found, "terminal_required")

    def test_terminal_ok_needs_stdin_and_stdout(self):
        asked = []
        for answers, expected in (
            ((1, 1), True),
            ((1, 0), False),
            ((0, 1), False),
            ((0, 0), False),
        ):

            def isatty(descriptor, answers=answers):
                asked.append(descriptor)
                return bool(answers[descriptor])

            with mock.patch.object(os, "isatty", isatty):
                self.assertEqual(self.rest.terminal_ok(), expected, answers)
        self.assertLessEqual(set(asked), {0, 1})

    def test_the_user_words_are_exactly_the_four(self):
        self.assertEqual(place("terminal")[3], USER_WORDS)
        self.assertEqual(S.load("terminal").PROGRAM.user_words, USER_WORDS)
        for name in ("rest", "review", "write"):
            self.assertEqual(place(name)[3], (), name)


class InProcessTests(S.ScriptTestCase):
    """The same rules in whole runs: nothing asked, read, sent or written before a refusal."""

    def test_every_user_word_refuses_without_a_terminal_before_any_dialog(self):
        for word in USER_WORDS:
            for hooks in (
                {"terminal": lambda: False},
                {"pwd": None},
                self.turns[0].hooks("hf_terminal.py"),
            ):
                code, envelope, network, _ = self.run_script(
                    "terminal", WORDS_ARGV[word], allowed=[], **hooks
                )
                self.assertEqual(
                    (code, envelope["error"]["code"]), (2, "terminal_required"), (word, hooks)
                )
                self.assertEqual((network.requests, self.vault.calls, self.said), ([], [], []))

    def test_resolve_needs_the_users_terminal(self):
        argv = WORDS_ARGV["resolve"]
        result = self.run_script("terminal", argv, terminal=lambda: False, allowed=[])
        self.assertError(result, "terminal_required", 2)
        result = self.run_script(
            "terminal", argv, allowed=[], **self.turns[1].hooks("hf_terminal.py")
        )
        self.assertError(result, "terminal_required", 2)

    def test_every_turn_word_refuses_outside_its_turn_before_reading_the_store(self):
        for word in ("estimate", "generate", "cancel", "attach"):
            name = {"hf_review.py": "review", "hf_write.py": "write", "hf_rest.py": "rest"}[
                SCRIPT_OF[word]
            ]
            places = [{}, dict(self.turns[0].hooks(SCRIPT_OF[word]), pwd=str(self.turns[1].work))]
            places += [dict(self.turns[0].hooks(SCRIPT_OF[word]), pwd=None)]
            places += [
                dict(
                    self.turns[0].hooks(SCRIPT_OF[word]), script=str(S.SKILL_DIR / SCRIPT_OF[word])
                )
            ]
            for hooks in places:
                code, envelope, network, _ = self.run_script(
                    name, WORDS_ARGV[word], allowed=[], **hooks
                )
                self.assertEqual((code, envelope["error"]["code"]), (2, "bad_cwd"), (word, hooks))
                self.assertEqual((network.requests, self.vault.calls), ([], []))

    def test_a_refusal_prints_only_its_result_line(self):
        failures = [self.rest.Failure(code) for code in ("bad_prefix", "unsupported_platform")]
        failures += [self.rest.Failure(code) for code in ("bad_cwd", "terminal_required")]
        failures.append(self.rest.Failure("unexpected_environment", variable="OPENSSL_CONF"))
        failures.append(self.rest.Failure("unexpected_environment", variable="HOME"))
        for name, argv in (
            ("rest", ["check"]),
            ("review", ESTIMATE),
            ("write", GENERATE),
            ("terminal", ["caps"]),
        ):
            for given in (argv, ["unknown"], []):
                for failure in failures:
                    out = io.StringIO()
                    code = self.script(name).run(list(given), out=out, refusal=failure)
                    envelope = self.check_output(code, out.getvalue(), "", name, event=False)
                    command = given[0] if given == argv else None
                    found = (
                        code,
                        envelope["error"]["code"],
                        envelope["command"],
                        envelope["calls"],
                    )
                    self.assertEqual(found, (2, failure.code, command, []), (name, given))
                    self.assertNotIn('"event"', out.getvalue(), "no script line before a refusal")

    def test_refuse_writes_one_line_with_the_fixed_message(self):
        out = io.StringIO()
        failure = self.rest.Failure("unexpected_environment", variable="DYLD_INSERT_LIBRARIES")
        code = self.rest.refuse(["status", "--receipt=" + RECEIPT], self.rest.FORMS, failure, out)
        envelope = self.check_output(code, out.getvalue(), "", event=False)
        self.assertEqual((code, envelope["untrusted"], envelope["truncated"]), (2, False, False))
        self.assertEqual(envelope["error"]["variable"], "DYLD_INSERT_LIBRARIES")
        for code in (
            "bad_prefix",
            "unexpected_environment",
            "unsupported_platform",
            "bad_cwd",
            "terminal_required",
        ):
            self.assertEqual(self.rest.ERRORS[code][0], 2, code)


@unittest.skipUnless(os.name == "posix", "the sealed command line is POSIX")
class SealedProcessTests(unittest.TestCase):
    """0600 copies of the scripts in a disposable turn, run as Core runs them: /usr/bin/env, the
    interpreter, -I -S -B, a sealed environment. Refusals before anything loads run the command
    line itself; the others run under GUARD with "home", which reports HOME as the account's."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="higgsfield-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = self.temp / "home"
        self.home.mkdir(mode=0o700)
        self.turn = stores.Turn(self.temp, S.TURNS[0], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES)
        self.other = stores.Turn(
            self.temp / "other", S.TURNS[1], S.SKILL_FOLDER, S.SKILL_DIR, S.SCRIPT_FILES
        )

    def launch(self, script, argv, flags=S.PREFIX[1:], guard=None, cwd=None, folder=None, **where):
        cwd = str(cwd or self.temp)
        environment = {"HOME": str(self.home), "USER": "tester", "LOGNAME": "tester"}
        environment.update(PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="C", LC_ALL="C")
        environment.update(
            TMPDIR=str(self.temp), PWD=where.get("pwd", cwd), **where.get("extra", {})
        )
        command = list(where.get("prefix", (S.EXECUTABLE,))) + [PYTHON] + list(flags)
        command += list(guard or ()) + [str(Path(folder or self.turn.skill) / script)] + list(argv)
        before = S.tree_state(self.temp)
        result = subprocess.run(
            command,
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(result.stderr, b"", "nothing on stderr")
        text = result.stdout.decode("ascii")
        self.assertEqual(S.secret_fragments(text), [])
        lines = [json.loads(line) for line in text.splitlines()]
        return result.returncode, lines, S.changed(before, S.tree_state(self.temp), self.temp)

    def refused(self, script, argv, code, expected=None, **keywords):
        exit_code, lines, changes = self.launch(script, argv, **keywords)
        self.assertEqual(len(lines), 1, "only the result line: " + repr(lines))
        error = lines[0]["error"]
        found = (
            exit_code,
            lines[0]["exit"],
            error["code"],
            {k: v for k, v in error.items() if k not in ("code", "message")},
        )
        self.assertEqual(found, (2, 2, code, expected or {}), (script, argv, keywords))
        return lines[0], changes

    def guarded(self, **keywords):
        return dict(keywords, guard=("-c", net.GUARD, "home"))

    def test_missing_prefix_flags_are_refused_by_every_entry_script(self):
        cache = "pycache_prefix=" + str(self.temp / "cache")
        for script, argv in (
            ("hf_rest.py", ["receipts"]),
            ("hf_review.py", ESTIMATE),
            ("hf_write.py", GENERATE),
        ):
            for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache)):
                self.refused(script, argv, "bad_prefix", flags=flags)
        for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache)):
            self.refused("hf_terminal.py", ["caps"], "bad_prefix", flags=flags)

    def test_optimize_flags_are_refused_by_every_entry_script(self):
        for flag in ("-O", "-OO"):
            for script, argv in (("hf_rest.py", ["check"]), ("hf_review.py", ESTIMATE)):
                _, changes = self.refused(script, argv, "bad_prefix", flags=S.PREFIX[1:] + (flag,))
                self.assertEqual(changes, [])
            for script, argv in (("hf_write.py", GENERATE), ("hf_terminal.py", ["signin"])):
                self.refused(script, argv, "bad_prefix", flags=S.PREFIX[1:] + (flag,))

    def test_refused_variables_are_named_without_their_values(self):
        """DYLD_ names and DEVELOPER_DIR are covered in-process: macOS strips the first before a
        protected binary runs, and the /usr/bin/python3 shim itself reads the second."""
        names = (
            "OPENSSL_CONF",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "OPENSSL_MODULES",
            "OPENSSL_ENGINES",
        )
        names += ("OPENSSL_CONF_INCLUDE", "LD_LIBRARY_PATH", "LD_BIND_NOW")
        for index, name in enumerate(names):
            script, argv = (
                ("hf_rest.py", ["receipts"]),
                ("hf_review.py", ESTIMATE),
                ("hf_terminal.py", ["caps"]),
            )[index % 3]
            extra = {name: str(self.temp / ("value-" + name.lower()))}
            line, changes = self.refused(
                script, argv, "unexpected_environment", {"variable": name}, extra=extra
            )
            self.assertNotIn("value-", json.dumps(line))
            self.assertEqual(changes, [])

    def test_home_must_be_the_account_home(self):
        for script, argv in (
            ("hf_rest.py", ["receipts"]),
            ("hf_review.py", ESTIMATE),
            ("hf_write.py", GENERATE),
        ):
            _, changes = self.refused(
                script, argv, "unexpected_environment", {"variable": "HOME"}, cwd=self.turn.work
            )
            self.assertEqual(changes, [])
        self.refused("hf_terminal.py", ["signin"], "unexpected_environment", {"variable": "HOME"})

    def test_ssl_and_hashlib_are_not_loaded_on_a_refusal(self):
        path = str(self.turn.skill / "hf_rest.py")
        runs = [
            {"flags": S.PREFIX[1:] + ("-O",)},
            {"extra": {"OPENSSL_CONF": str(self.temp / "x.cnf")}},
            {},
        ]
        for keywords in runs:
            exit_code, lines, _ = self.launch("hf_rest.py", [], guard=("-c", PROBE), **keywords)
            self.assertEqual((exit_code, len(lines)), (0, 2), lines)
            self.assertEqual(lines[0]["status"], "error", lines)
            self.assertEqual((lines[1]["code"], lines[1]["loaded"]), (2, []), (keywords, lines))
        probe_file = self.temp / "probe.py"
        probe_file.write_text(PROBE, encoding="ascii")
        exit_code, lines, _ = self.launch(
            "probe.py", [path], guard=("-c", net.GUARD, "home"), folder=self.temp
        )
        self.assertEqual(len(lines), 1, lines)
        self.assertIsNone(lines[0]["code"], "the control run passes the self-check")
        self.assertLessEqual({"ssl", "hashlib"}, set(lines[0]["loaded"]), "and then loads them")

    def test_each_module_run_directly_exits_2_without_output(self):
        for name in MODULES:
            result = subprocess.run(
                [S.EXECUTABLE, PYTHON] + list(S.PREFIX[1:]) + [str(self.turn.skill / name)],
                cwd=str(self.temp),
                env={
                    "HOME": str(self.home),
                    "PATH": "/usr/bin:/bin",
                    "LANG": "C",
                    "TMPDIR": str(self.temp),
                },
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", b""), name)

    def test_receipts_prints_the_script_line_with_the_digests_of_its_copy(self):
        exit_code, lines, changes = self.launch("hf_rest.py", ["receipts"], **self.guarded())
        digests = {
            name: hashlib.sha256((self.turn.skill / name).read_bytes()).hexdigest()
            for name in S.SCRIPT_FILES
        }
        self.assertEqual(
            lines[0],
            {"event": "script", "name": "hf_rest.py", "version": "0.1.0", "sha256": digests},
        )
        self.assertEqual(sorted(lines[0]["sha256"]), sorted(S.SCRIPT_FILES), "all ten files")
        data = lines[1]["data"]
        self.assertEqual((exit_code, len(lines), lines[1]["status"]), (0, 2, "ok"))
        self.assertEqual(
            (data["rows"], data["unresolved"], data["state_folder"]), ([], 0, "missing")
        )
        self.assertEqual(changes, [], "receipts never creates the state folder")

    def test_turn_words_refuse_outside_their_turn(self):
        moved = (S.EXECUTABLE, "-C", str(self.other.work))
        runs = (
            ("hf_review.py", ESTIMATE),
            ("hf_write.py", GENERATE),
            ("hf_write.py", WORDS_ARGV["cancel"]),
        )
        for script, argv in runs + (("hf_rest.py", ATTACH),):
            self.refused(script, argv, "bad_cwd", **self.guarded())
            self.refused(
                script,
                argv,
                "bad_cwd",
                **self.guarded(cwd=self.turn.work, pwd=str(self.other.work)),
            )
            _, changes = self.refused(
                script,
                argv,
                "bad_cwd",
                **self.guarded(cwd=self.turn.work, folder=self.other.skill, prefix=moved),
            )
            self.assertEqual(changes, [])

    def test_from_the_turn_folder_the_self_check_passes(self):
        for script, argv in (("hf_review.py", ESTIMATE), ("hf_write.py", GENERATE)):
            exit_code, lines, changes = self.launch(
                script, argv, **self.guarded(cwd=self.turn.work)
            )
            self.assertEqual(len(lines), 2, lines)
            self.assertEqual(lines[0]["event"], "script")
            self.assertEqual((exit_code, lines[1]["error"]["code"]), (3, "store_unavailable"))
            self.assertEqual(lines[1]["calls"], [], "nothing was sent")

    def test_terminal_words_refuse_without_a_terminal(self):
        plain = self.temp / "plain"
        plain.mkdir()
        for name in S.SCRIPT_FILES:
            shutil.copyfile(str(S.SKILL_DIR / name), str(plain / name))
            os.chmod(str(plain / name), 0o600)
        for word in USER_WORDS:
            for folder, cwd in (
                (plain, self.temp),
                (self.turn.skill, self.temp),
                (plain, self.turn.work),
            ):
                _, changes = self.refused(
                    "hf_terminal.py",
                    WORDS_ARGV[word],
                    "terminal_required",
                    **self.guarded(folder=folder, cwd=cwd),
                )
                self.assertEqual(changes, [], (word, folder, cwd))

    def test_a_windows_os_name_refuses_the_agent_scripts_but_not_hf_terminal(self):
        self.assertEqual(AS_WINDOWS.count("os.name = 'nt'"), 1)
        windows = ("-c", AS_WINDOWS, "plain")
        for script, argv in (
            ("hf_rest.py", ["receipts"]),
            ("hf_review.py", ESTIMATE),
            ("hf_write.py", GENERATE),
        ):
            self.refused(script, argv, "unsupported_platform", guard=windows, cwd=self.turn.work)
        for word in USER_WORDS:
            self.refused(
                "hf_terminal.py", WORDS_ARGV[word], "terminal_required", guard=windows, pwd=""
            )


if __name__ == "__main__":
    unittest.main()
