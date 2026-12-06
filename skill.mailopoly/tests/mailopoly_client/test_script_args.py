"""The strict parsers, the value rules, the self-check, the turn rule and sealed children."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from mailopoly_harness import fakes_net as net, support as harness
from mailopoly_harness.fakes_data import TURNS, WALL

load, Turn, SKILL_DIR, TAILS = harness.load, harness.Turn, harness.SKILL_DIR, harness.TAILS_ALLOWED
FILE_CALLS = ("open", "listdir", "scandir", "stat", "lstat", "fstat", "read", "mkdir", "makedirs")
RECEIPT, STAMP, CODE = (harness.SAMPLES[k] for k in ("RECEIPT_ID", "STAMP", "CODE"))
REFUSED = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
HEADS = {"read": ["read", "--tool=search_emails"], "review": ["review", "--tool=save_draft"]}
HEADS["draft"] = ["draft", "--tool=save_draft", "--expect=" + STAMP, "--confirm=" + CODE]
REVIEW_ARGV = HEADS["review"] + ['--args={"body":"Hello"}']
DRAFT_ARGV = HEADS["draft"] + ['--args={"body":"Hello"}']
AGREED = harness.substituted(list(TAILS["save the agreed draft"]))
TERMINAL_WORDS = (("read", ["sign-in"]), ("read", ["deactivate", "--tool=search_emails"]))
TERMINAL_WORDS += (("read", ["activate", "--tool=search_emails", "--category=read"]),)
TERMINAL_WORDS += (("draft", ["resolve", "--receipt=" + RECEIPT]),)
# Refused inside any string (10.2, 11.2): controls (LF, TAB, CR, NUL, DEL, NEL), format,
# private-use, unassigned, line and paragraph separators, default-ignorable code points and every
# space but U+0020.
BAD = ("\n", "\t", "\r", "\x00", "\x7f", chr(0x85), chr(0x200E), chr(0x202E), chr(0x2066))
BAD += (chr(0xFEFF), chr(0xAD), chr(0xE000), chr(0xF0000), chr(0x378), chr(0x2028), chr(0x2029))
BAD += (chr(0x3164), chr(0x115F), chr(0x180B), chr(0xFE0F), chr(0x34F), chr(0xE0041), chr(0x200B))
BAD += (chr(0xA0), chr(0x2003), chr(0x3000), chr(0x202F))
CYRILLIC = "".join(map(chr, (0x43E, 0x43F, 0x43B, 0x430, 0x442, 0x430)))
WIDE, SMILE = chr(0x4E2D), chr(0x1F600)  # 3 and 4 UTF-8 bytes; no look-alike alphabet
# Look-alike alphabets inside one word: Cyrillic, Greek, fullwidth, Armenian, Cherokee, Coptic,
# mathematical and halfwidth letters next to Latin ones.
MIXED = (
    "P" + chr(0x430) + "yment",
    chr(0x41A) + "ickoff",
    "alpha" + chr(0x3B2),
    chr(0xFF21) + "bc",
)
MIXED += (chr(0x570) + "ello", chr(0x13AA) + "bc", chr(0x2C81) + "bc", chr(0x1D41A) + "bc")
MIXED += (chr(0xFF76) + "a", "Pay_" + chr(0x440) + "al", "Line one\nP" + chr(0x430) + "yment")
SAME = object()


def parse(script, argv):
    """The script's own parser with its own program, as a real run calls it."""
    module = load(script)
    if script == "read":
        return module.parse(list(argv), module.READ_PROGRAM)
    return module.READ.parse(list(argv), module.PROGRAM)


def entry(name):
    return "mailopoly_" + name + ".py"


class FormTests(unittest.TestCase):
    def test_the_form_tables_are_the_documented_sets(self):
        read, review, draft = load("read"), load("review"), load("draft")
        forms = [("check", ((),)), ("tools", ((),)), ("describe", (("tool",),))]
        forms += [("read", (("tool", "args"),)), ("sign-in", ((),))]
        forms += [("activate", (("tool", "category"),)), ("deactivate", (("tool",),))]
        self.assertEqual(list(read.FORMS.items()), forms)
        forms = [
            ("review", (("tool", "args"),)),
            ("receipts", ((),)),
            ("reconcile", (("receipt",),)),
        ]
        self.assertEqual(list(review.FORMS.items()), forms)
        forms = [("draft", (("tool", "expect", "confirm", "args"),)), ("resolve", (("receipt",),))]
        self.assertEqual(list(draft.FORMS.items()), forms)
        user, programs = ("sign-in", "activate", "deactivate"), (read.READ_PROGRAM,)
        programs += (review.PROGRAM, draft.PROGRAM)
        found = [(p.name, p.forms, set(p.handlers), p.turn_words, p.user_words) for p in programs]
        expected = [("mailopoly_read.py", read.FORMS, set(read.FORMS), (), user)]
        expected += [("mailopoly_review.py", review.FORMS, set(review.FORMS), ("review",), ())]
        expected += [
            ("mailopoly_draft.py", draft.FORMS, set(draft.FORMS), ("draft",), ("resolve",))
        ]
        self.assertEqual(found, expected)
        trailing = [{}, {"repeat-of": ("review",)}, {"repeat-of": ("draft",)}]
        self.assertEqual([p.trailing for p in programs], trailing)
        # The places the real self-checks run with (6.2 steps 5 and 6).
        self.assertEqual(read.USER_ONLY, user)
        self.assertEqual((review.WORDS, review.TURN_WORDS), (tuple(review.FORMS), ("review",)))
        found = (draft.WORDS, draft.TURN_WORDS, draft.USER_ONLY)
        self.assertEqual(found, (tuple(draft.FORMS), ("draft",), ("resolve",)))
        tables = {entry("read"): read, entry("review"): review, entry("draft"): draft}
        for word, script in harness.SCRIPT_OF.items():
            self.assertIn(word, tables[script].FORMS)
        self.assertEqual(harness.USER_WORDS, {entry("read"): user, entry("draft"): ("resolve",)})
        for tail in TAILS.values():
            self.assertNotIn(tail[0], user + ("resolve",))

    def test_every_documented_tail_parses(self):
        for label, tail in TAILS.items():
            argv = harness.substituted(list(tail))
            command, options, _ = parse(harness.SCRIPT_OF[tail[0]][10:-3], argv)
            names = [argument[2:].split("=")[0] for argument in tail[1:]]
            self.assertEqual((command, list(options)), (tail[0], names), label)
        user = TERMINAL_WORDS + (("read", ["activate", "--tool=x", "--category=draft"]),)
        for script, argv in user:
            self.assertEqual(parse(script, argv)[0], argv[0])
        read = parse("read", harness.substituted(list(TAILS["read"])))
        self.assertEqual(read[2]["args"], {"query": "invoice"}, "--args comes back parsed")
        self.assertEqual(
            parse("draft", AGREED + ["--repeat-of=" + RECEIPT])[2]["repeat-of"], RECEIPT
        )


class ParserTests(unittest.TestCase):
    def refused(self, argv, option=None, rule=None, script="read"):
        with self.assertRaises(load(script).Failure) as caught:
            parse(script, argv)
        extra = {} if option is None else {"option": option}
        extra.update({"rule": rule} if rule else {})
        self.assertEqual((caught.exception.code, caught.exception.extra), ("bad_arguments", extra))

    def test_unknown_or_missing_commands_are_refused_without_an_option(self):
        for argv in ([], ["Check"], ["help"], ["--tool=x"], ["review"], ["draft"], ["resolve"]):
            self.refused(argv)
        for argv in (["check"], ["read"], ["draft"], ["resolve"], ["sign-in"]):
            self.refused(argv, script="review")
        for argv in (["check"], ["review"], ["receipts"], ["reconcile"], ["activate"]):
            self.refused(argv, script="draft")

    def test_repeated_split_abbreviated_positional_and_out_of_order_options(self):
        tool, args, receipt = "--tool=search_emails", '--args={"query":"invoice"}', "--receipt="
        draft, repeat = AGREED, "--repeat-of=" + RECEIPT
        cases = [
            (["describe", tool, tool], "tool", "read"),
            (["read", tool, args, args], "args", "read"),
        ]
        cases += [(["describe", tool, "--tool=get_email"], "tool", "read")]
        cases += [(["activate", tool, "--category=read", "--category=read"], "category", "read")]
        cases += [(["reconcile", receipt + RECEIPT, receipt + RECEIPT], "receipt", "review")]
        cases += [
            (draft[:2] + draft[1:], "tool", "draft"),
            (draft + [repeat] * 2, "repeat-of", "draft"),
        ]
        cases += [(["describe", "--tool", "search_emails"], "tool", "read")]
        cases += [(["read", tool, "--args", '{"query":"invoice"}'], "args", "read")]
        cases += [(["reconcile", "--receipt", RECEIPT], "receipt", "review")]
        cases += [(["resolve", "--receipt", RECEIPT], "receipt", "draft")]
        cases += [(["describe", "--to=search_emails"], "to", "read")]
        cases += [
            (["describe", "--tools=x"], "tools", "read"),
            (["activate", tool, "--cat=read"], "cat", "read"),
        ]
        cases += [
            (["read", args, tool], "args", "read"),
            (["activate", "--category=read", tool], "category", "read"),
        ]
        cases += [(draft[:1] + [draft[2], draft[1]] + draft[3:], "expect", "draft")]
        cases += [(draft[:3] + [draft[4], draft[3]], "args", "draft")]
        cases += [(["review", '--args={"body":"x"}', "--tool=save_draft"], "args", "review")]
        cases += [(["describe"], "tool", "read"), (["read", tool], "args", "read")]
        cases += [
            (["check", tool], "tool", "read"),
            (["receipts", receipt + RECEIPT], "receipt", "review"),
        ]
        cases += [(draft[:4], "args", "draft")]
        for argv, option, script in cases:
            self.refused(argv, option, script=script)
        for argv in (
            ["search_emails"],
            ["--TOOL=x"],
            ["-t=x"],
            ["-tool=x"],
            ["--tool:x"],
            ["--=x"],
        ):
            self.refused(["describe"] + argv)
        self.refused(["describe", tool, "search_emails"])

    def test_repeat_of_only_trailing_and_only_for_review_and_draft(self):
        repeat = "--repeat-of=" + RECEIPT
        values = ("0123456789ABCDEF", "0123456789abcde", "0123456789abcdef0", "0123456789abcdeg")
        for script, argv in (("review", REVIEW_ARGV), ("draft", AGREED)):
            self.assertEqual(parse(script, argv + [repeat])[2]["repeat-of"], RECEIPT, script)
            for wrong in (argv[:1] + [repeat] + argv[1:], argv[:2] + [repeat] + argv[2:]):
                self.refused(wrong, "repeat-of", script=script)
            self.refused(argv + [repeat, repeat], "repeat-of", script=script)
            for value in values + ("", chr(0x661) * 16, RECEIPT[:9] + chr(0xFF19) + RECEIPT[10:]):
                self.refused(argv + ["--repeat-of=" + value], "repeat-of", "shape", script)
        others = [("review", ["receipts"]), ("review", ["reconcile", "--receipt=" + RECEIPT])]
        others += [("draft", ["resolve", "--receipt=" + RECEIPT]), ("read", ["check"])]
        others += [("read", ["read", "--tool=x", "--args={}"]), ("read", ["describe", "--tool=x"])]
        for script, argv in others:
            self.refused(argv + [repeat], "repeat-of", script=script)

    def test_tool_and_category_shapes(self):
        for value in ("a", "search_emails", "A.b-c_9", "x" * 128):
            self.assertEqual(parse("read", ["describe", "--tool=" + value])[1]["tool"], value)
        for value in ("", "x" * 129, "a b", "a/b", "a:b", "caf" + chr(0xE9), chr(0x661), "t\n"):
            self.refused(["describe", "--tool=" + value], "tool", "shape")
            self.refused(["review", "--tool=" + value, "--args={}"], "tool", "shape", "review")
            self.refused(["draft", "--tool=" + value] + DRAFT_ARGV[2:], "tool", "shape", "draft")
        for value in ("read", "draft"):
            parse("read", ["activate", "--tool=x", "--category=" + value])
        for value in ("Read", "write", "send", "", "read ", "readdraft", "read|draft"):
            self.refused(["activate", "--tool=x", "--category=" + value], "category", "shape")

    def test_receipt_ids_are_16_lowercase_ascii_hex_digits(self):
        """str.isdigit and re's \\d accept other scripts' digits; the receipt shape does not."""
        parse("review", ["reconcile", "--receipt=" + RECEIPT])
        digits = tuple(map(chr, (0x661, 0x669, 0xFF10, 0x6F0, 0x966, 0xB2, 0x2460)))
        values = [RECEIPT[:9] + digit + RECEIPT[10:] for digit in digits]
        values += [digit * 16 for digit in digits]
        values += ["0123456789ABCDEF", "0123456789abcde", "0123456789abcdef0", "0123456789abcdeg"]
        values += ["", " 123456789abcdef", RECEIPT + "\n", "0x23456789abcdef"]
        for value in values:
            self.refused(["reconcile", "--receipt=" + value], "receipt", "shape", "review")
            self.refused(["resolve", "--receipt=" + value], "receipt", "shape", "draft")

    def test_stamp_and_code_shapes(self):
        for value in ("AAAAAAAA27", "ZZZZZZZZZZ", "2345672345"):
            parse("draft", AGREED[:3] + ["--confirm=" + value] + AGREED[4:])
        stamps = ("d-" + "0" * 31, "d-" + "0" * 33, "d-" + "A" * 32, "D-" + "0" * 32, "")
        for value in stamps + ("h-" + "0" * 32, "d" + "0" * 34, "d-" + chr(0x661) * 32):
            self.refused(
                AGREED[:2] + ["--expect=" + value] + AGREED[3:], "expect", "shape", "draft"
            )
        codes = ("ABCDEFGHJ", "ABCDEFGHJKL", "abcdefghjk", "ABCDEFGHJ1", "ABCDEFGHJ8")
        for value in codes + ("ABCDEFGHJ0", "ABCDEFGHJ=", "", "ABCDEFGHJ" + chr(0xC4)):
            self.refused(
                AGREED[:3] + ["--confirm=" + value] + AGREED[4:], "confirm", "shape", "draft"
            )


class ArgsTests(unittest.TestCase):
    def rule(self, command, text):
        """None when --args=text is accepted, else the rule it broke; the option is args."""
        try:
            parse(command, HEADS[command] + ["--args=" + text])
        except load(command).Failure as failure:
            self.assertEqual((failure.code, failure.extra["option"]), ("bad_arguments", "args"))
            self.assertEqual(sorted(failure.extra), ["option", "rule"])
            return failure.extra["rule"]
        return None

    def string(self, command, value, key="body"):
        return self.rule(
            command, json.dumps({key: value}, ensure_ascii=False, separators=(",", ":"))
        )

    def test_args_is_one_strict_json_object(self):
        shapes = ("[]", '[{"query":"x"}]', '"x"', "1", "null", "true")
        broken = ('{"q":NaN}', '{"q":Infinity}', '{"q":-Infinity}', '{"q":1e400}', "{", '{"q":1}x')
        broken += ('{"q":"a","q":"b"}', '{"q":{"r":1,"r":2}}', '{"q":' + "1" * 41 + "}", "")
        broken += ('{"q":"\\ud800"}', '{"\\udc00":"x"}', '{"q":"' + chr(0xD800) + '"}', "{'q':1}")
        broken += (chr(0xFEFF) + "{}",)
        for command in ("read", "review", "draft"):
            for text in shapes:
                self.assertEqual(self.rule(command, text), "shape", (command, text))
            for text in broken:
                self.assertEqual(self.rule(command, text), "json", (command, text))
            for text in ("{}", ' { "q" : 1 } ', '{"q":' + "1" * 15 + "}"):
                self.assertIsNone(self.rule(command, text), (command, text))

    def test_byte_limits(self):
        for command, limit in (("read", 4096), ("review", 6144), ("draft", 6144)):
            body = '{"query":"invoice"}' if command == "read" else '{"body":"Hello"}'
            self.assertIsNone(self.rule(command, body.ljust(limit)), command)
            self.assertEqual(self.rule(command, body.ljust(limit + 1)), "length", command)
            self.assertEqual(self.rule(command, body.ljust(8000)), "length", command)
        wide = json.dumps({"a": WIDE * 1000, "b": WIDE * 400}, ensure_ascii=False)
        self.assertTrue(len(wide) < 4096 < len(wide.encode("utf-8")), "UTF-8 bytes count")
        self.assertEqual(self.rule("read", wide), "length")
        self.assertIsNone(self.string("read", WIDE * 1000))
        big = json.dumps({"body": WIDE * 2663}, ensure_ascii=False, separators=(",", ":"))
        self.assertEqual(len(big.encode("utf-8")), 8000)
        for command in ("review", "draft"):
            self.assertEqual(self.rule(command, big), "length", command)
            self.assertIsNone(self.string(command, WIDE * 2044), command)
            self.assertIsNone(self.string(command, SMILE * 1330), command)
            self.assertEqual(self.string(command, SMILE * 1500), "length", "16,000 escaped bytes")

    def test_depth_items_and_integers(self):
        def nest(levels):
            value = "x"
            for _ in range(levels):
                value = {"k": value}
            return json.dumps(value)

        for command, depth, items in (("read", 8, 64), ("review", 4, 20), ("draft", 4, 20)):
            self.assertIsNone(self.rule(command, nest(depth)), command)
            self.assertEqual(self.rule(command, nest(depth + 1)), "depth", command)
            lists = json.dumps({"k": [[[["x"]]]]})
            self.assertEqual(self.rule(command, lists), None if depth == 8 else "depth")
            self.assertIsNone(self.rule(command, json.dumps({"k": ["x"] * items})))
            self.assertEqual(self.rule(command, json.dumps({"k": ["x"] * (items + 1)})), "length")
            self.assertEqual(self.rule(command, json.dumps({"k": [["x"] * (items + 1)]})), "length")
            for number in (2**53 - 1, -(2**53 - 1), 1.5, 0, True, 1e300):
                self.assertIsNone(self.rule(command, json.dumps({"k": number})), number)
            for number in (2**53, -(2**53), 10**39):
                self.assertEqual(self.rule(command, json.dumps({"k": number})), "range", number)
        self.assertEqual(self.rule("read", '{"k":' + "[" * 2000 + "]" * 2000 + "}"), "depth")

    def test_read_string_rules(self):
        self.assertIsNone(self.string("read", "x" * 1000, "query"))
        self.assertEqual(self.string("read", "x" * 1001, "query"), "length")
        self.assertEqual(self.string("read", "x", "k" * 1001), "length")
        for character in BAD:
            self.assertEqual(self.string("read", "a" + character), "characters", ascii(character))
            self.assertEqual(self.string("read", "x", "a" + character), "characters")
            escaped = json.dumps({"query": "a" + character + "b"})
            self.assertEqual(self.rule("read", escaped), "characters", "escapes are decoded first")
        letters = ("Caf" + chr(0xE9), CYRILLIC, WIDE + chr(0x6587), "Cafe" + chr(0x301), SMILE)
        for text in letters + MIXED[:1] + (" lead", "trail ", "a  b", chr(0x3B1) + chr(0x3B2)):
            self.assertIsNone(self.string("read", text, "query"), ascii(text))

    def test_draft_string_rules(self):
        good = ("Line one\nLine two", "a b", "", "Payment " + CYRILLIC, WIDE + "abc", "x" * 3000)
        good += ("Kickoff/" + CYRILLIC, "N" + chr(0xBA) + " 5", chr(0x98DF) + chr(0x3079))
        good += (chr(0x3A1) + chr(0x391) + chr(0x392),)
        refused = [" x", "x ", "\nx", "x\n", "\n", "a \nb", "a\r\nb", "Cafe" + chr(0x301)]
        refused += [chr(0x212B)] + ["a" + c + "b" for c in BAD if c != "\n"]
        for command in ("review", "draft"):
            for text in good:
                self.assertIsNone(self.string(command, text), ascii(text))
            for text in refused:
                self.assertEqual(self.string(command, text), "characters", ascii(text))
            for text in MIXED:
                self.assertEqual(self.string(command, text), "mixed_scripts", ascii(text))
            self.assertEqual(self.string(command, "x", "P" + chr(0x430) + "y"), "mixed_scripts")
            self.assertEqual(self.string(command, "x" * 3001), "length")
            both = {"body": "x" * 1500, "subject": "y" * 1500}
            self.assertIsNone(self.rule(command, json.dumps(both)))
            self.assertEqual(
                self.rule(command, json.dumps(dict(both, subject="y" * 1501))), "length"
            )
            nested = {"to": [{"email": "user@example.com", "name": " padded"}]}
            self.assertEqual(self.rule(command, json.dumps(nested)), "characters", "recursively")


class SelfCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="mailopoly-self-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.read, self.reviewer, self.drafter = load("read"), load("review"), load("draft")

    def test_prefix_needs_isolated_no_site_no_bytecode_and_3_9(self):
        ok, good = self.read.prefix_ok, SimpleNamespace(isolated=1, no_site=1)
        self.assertTrue(ok(good, True, (3, 9, 6)) and ok(good, True, (3, 14, 5, "final", 0)))
        flags = (SimpleNamespace(isolated=0, no_site=1), SimpleNamespace(isolated=1, no_site=0))
        flags += (SimpleNamespace(isolated=1), SimpleNamespace(no_site=1))
        for bad in flags:
            self.assertFalse(ok(bad, True, (3, 14, 5)), bad)
        for bytecode, version in ((False, (3, 14, 5)), (1, (3, 14, 5)), (True, (3, 8, 18))):
            self.assertFalse(ok(good, bytecode, version), (bytecode, version))

    def test_refused_variables(self):
        read, refused = self.read, self.read.refused_variable
        self.assertEqual((read.REFUSED_NAMES, read.REFUSED_PREFIXES), (REFUSED, ("LD_", "DYLD_")))
        names = REFUSED + ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_", "DYLD_INSERT_LIBRARIES")
        for name in names + ("DYLD_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH", "DYLD_"):
            self.assertEqual(refused(["HOME", "PATH", name, "PWD"]), name)
        sealed = ["HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "PWD", "TMPDIR"]
        others = ["SSLKEYLOGFILE", "XDG_CONFIG_HOME", "OLD_LD_X", "ld_preload", "PYTHONPATH", "SSL"]
        self.assertIsNone(refused(sealed + others))
        self.assertEqual(refused(["SSL_CERT_FILE", "LD_X", "DYLD_X"]), "DYLD_X", "first by name")

    def test_self_check_order_and_codes(self):
        read, home, turn = self.read, str(self.temp), Turn(self.temp)
        places = {"read": ("mailopoly_read.py", tuple(read.FORMS), (), read.USER_ONLY)}
        places["review"] = (
            "mailopoly_review.py",
            self.reviewer.WORDS,
            self.reviewer.TURN_WORDS,
            (),
        )
        places["draft"] = ("mailopoly_draft.py", self.drafter.WORDS, self.drafter.TURN_WORDS)
        places["draft"] += (self.drafter.USER_ONLY,)

        def check(script, word, cwd=home, path=None, terminal=True, named=SAME):
            path = path or str(SKILL_DIR / places[script][0])
            named = cwd if named is SAME else named
            found = read.self_check([word], places[script], cwd, path, lambda: terminal, named)
            return None if found is None else (found.code, found.extra)

        terminal, cwd = ("terminal_required", {}), ("bad_cwd", {})
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(read, "prefix_ok", return_value=True))
            account = SimpleNamespace(pw_dir=home)
            stack.enter_context(mock.patch.object(read.pwd, "getpwuid", lambda uid: account))
            stack.enter_context(mock.patch.dict(os.environ, {"HOME": home}, clear=True))
            self.assertIsNone(check("read", "check"))
            self.assertIsNone(check("review", "receipts", cwd="/", named=None))
            for script, argv in TERMINAL_WORDS:
                word, name = argv[0], places[script][0]
                self.assertIsNone(check(script, word))
                self.assertIsNone(check(script, word, named=home + "/."))
                self.assertEqual(check(script, word, terminal=False), terminal)
                for named in (None, "", "relative", "/", str(turn.work)):
                    self.assertEqual(check(script, word, named=named), terminal, named)
                for where in ({"cwd": str(turn.work)}, {"path": str(turn.skill / name)}):
                    self.assertEqual(check(script, word, **where), terminal, (word, where))
            for script in ("review", "draft"):
                inside = {"cwd": str(turn.work), "path": str(turn.skill / places[script][0])}
                self.assertIsNone(check(script, script, **inside))
                self.assertEqual(check(script, script), cwd)
                for named in (None, "", "work", home, str(turn.root)):
                    self.assertEqual(check(script, script, named=named, **inside), cwd, named)
            home_error = ("unexpected_environment", {"variable": "HOME"})
            os.environ["HOME"] = home + "/elsewhere"
            self.assertEqual((check("read", "check"), check("review", "review")), (home_error,) * 2)
            for pw_dir in ("relative", None, home + "/"):
                os.environ["HOME"], account.pw_dir = home, pw_dir
                self.assertEqual(check("read", "check"), home_error, pw_dir)
            account.pw_dir = home
            with mock.patch.object(read.pwd, "getpwuid", side_effect=KeyError("uid")):
                self.assertEqual(check("read", "check"), home_error)
            os.environ.update(HOME="/elsewhere", OPENSSL_CONF="/x")
            variable = ("unexpected_environment", {"variable": "OPENSSL_CONF"})
            self.assertEqual(check("draft", "draft"), variable, "the variable comes first")
            with mock.patch.object(read, "pwd", None):
                self.assertEqual(check("read", "check"), variable)
                del os.environ["OPENSSL_CONF"]
                self.assertEqual(check("read", "check"), ("unsupported_platform", {}))
            with mock.patch.object(os, "name", "nt"):
                self.assertEqual(check("read", "check"), ("unsupported_platform", {}))
            os.environ["LD_" + "X" * 70] = "1"
            self.assertEqual(check("read", "check"), ("unexpected_environment", {"variable": None}))
            read.prefix_ok.return_value = False
            self.assertEqual(check("read", "check"), ("bad_prefix", {}))


class TurnRuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="mailopoly-turn-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.read = load("read")

    def test_the_turn_folder_rule(self):
        turn_of, turn, name = self.read.turn_of, Turn(self.temp), "mailopoly_draft.py"
        script, work = str(turn.skill / name), str(turn.work)
        self.assertEqual(turn_of(work, script, name), TURNS[0])
        review = str(turn.skill / "mailopoly_review.py")
        self.assertEqual(turn_of(work, review, "mailopoly_review.py"), TURNS[0])
        other, inputs = Turn(self.temp / "other", TURNS[1]), turn.root / "inputs"
        (turn.skill / "scripts").mkdir()
        cases = [(work, script, "mailopoly_review.py"), (str(turn.root), script, name)]
        cases += [(str(turn.root / "outputs"), script, name), (str(other.work), script, name)]
        for path in (other.skill, SKILL_DIR, inputs, inputs / "not-a-skill", turn.work):
            cases.append((work, str(path / name), name))
        for path in ("skill-" + "0" * 31, "skill-" + "A" * 32, turn.skill / "scripts"):
            cases.append((work, str(inputs / path / name), name))
        for cwd, path, word in cases:
            self.assertIsNone(turn_of(cwd, path, word), (cwd, path, word))
        for folder in (
            self.temp / "plain" / TURNS[0],
            self.temp / "agent-session-workspaces" / "x",
        ):
            (folder / "work").mkdir(parents=True)
            skill = folder / "inputs" / ("skill-" + "a" * 32) / name
            self.assertIsNone(turn_of(str(folder / "work"), str(skill), name), folder)
        upper = Turn(self.temp / "upper", TURNS[1].upper())
        self.assertIsNone(turn_of(str(upper.work), str(upper.skill / name), name), "upper case")
        link, skill_link = self.temp / "link", self.temp / "skill-link"
        os.symlink(work, str(link))
        os.symlink(str(turn.skill), str(skill_link))
        self.assertEqual(turn_of(str(link), script, name), TURNS[0], "real paths count")
        self.assertEqual(turn_of(work, str(skill_link / name), name), TURNS[0])
        planted = inputs / ("skill-" + "f" * 32)
        planted.mkdir()
        os.symlink(str(SKILL_DIR / name), str(planted / name))
        self.assertIsNone(turn_of(work, str(planted / name), name), "a link out of the turn")

    def test_the_workspace_tripwire(self):
        inside, turn = self.read.in_workspace, Turn(self.temp)
        plain = str(SKILL_DIR / "mailopoly_read.py")
        self.assertTrue(inside(str(turn.work), plain))
        self.assertTrue(inside(str(self.temp), str(turn.skill / "mailopoly_read.py")))
        self.assertTrue(inside("/x/agent-session-workspaces/y", "/x/s.py"), "the given path")
        self.assertFalse(inside(str(self.temp), plain))
        self.assertFalse(inside("/x/agent-session-workspaces-old/y", "/x/s.py"))
        link, script = self.temp / "plain", self.temp / "script.py"
        os.symlink(str(turn.work), str(link))
        os.symlink(str(turn.skill / "mailopoly_read.py"), str(script))
        self.assertTrue(inside(str(link), plain), "a link into a turn")
        self.assertTrue(inside(str(self.temp), str(script)), "a script linked from a turn")
        self.assertTrue(inside(None, plain), "an unreadable path counts as inside")

    def test_pwd_must_name_the_real_folder(self):
        same, folder = self.read.same_folder, str(self.temp)
        os.symlink(folder, str(self.temp / "again"))
        for named in (folder, folder + "/.", str(self.temp / "again")):
            self.assertTrue(same(named, folder), named)
        for named in (None, "", "relative", folder + "/again/..", "/", folder + "x"):
            self.assertFalse(same(named, folder), named)


class LocalRefusalTests(harness.DraftTestCase):
    def silent(self, text):
        raise AssertionError("a refused command reached a prompt")

    def watched(self, name, argv, **hooks):
        """Run with every file-system call watched; return (code, envelope, calls)."""
        out, err, network = io.StringIO(), io.StringIO(), net.FakeNetwork()
        hooks = dict({"ask": self.silent, "say": self.silent, "home": str(self.home)}, **hooks)
        hooks.update(out=out, connection=network, clock=net.FakeClock(), wall=lambda: WALL)
        before = harness.tree_state(self.temp)
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stderr(err))
            spies = {n: mock.patch.object(os, n, wraps=getattr(os, n)) for n in FILE_CALLS}
            spies = {n: stack.enter_context(spy) for n, spy in spies.items()}
            code = self.script(name).run(list(argv), resolver=net.FakeResolver(), **hooks)
        calls = {n: spy.call_args_list for n, spy in spies.items() if spy.called}
        self.assertEqual(harness.tree_state(self.temp), before, "a refusal writes nothing")
        self.assertEqual(network.requests, [], "a refusal sends nothing")
        return code, self.check_output(code, out.getvalue(), err.getvalue(), name), calls

    def test_bad_arguments_stop_before_any_file_or_network_access(self):
        args, tool = '--args={"query":"invoice"}', "--tool=search_emails"
        cases = [("read", ["tools", "--token=x"]), ("read", ["read", args, tool])]
        cases += [("read", ["read", tool, '--args={"query":"a","query":"b"}'])]
        cases += [
            ("read", ["describe", "--tool", "search_emails"]),
            ("read", ["describe", tool, tool]),
        ]
        cases += [
            ("read", ["read", tool, "--args=[]"]),
            ("read", ["activate", tool, "--category=w"]),
        ]
        cases += [("review", ["review", "--tool=save_draft", '--args={"body":" padded"}'])]
        cases += [("review", ["reconcile", "--receipt=" + chr(0x661) * 16])]
        cases += [("draft", HEADS["draft"][:2] + ["--expect=x"] + DRAFT_ARGV[3:])]
        cases += [("draft", HEADS["draft"] + ['--args={"body":"' + "x" * 7980 + '"}'])]
        cases += [("draft", ["resolve", "--receipt=0123456789ABCDEF"])]
        for name, argv in cases:
            code, envelope, calls = self.watched(name, argv, cwd=str(self.temp))
            found = (code, envelope["error"]["code"], envelope["calls"])
            self.assertEqual(found, (2, "bad_arguments", []), argv)
            self.assertEqual(calls, {}, argv)

    def test_review_and_draft_need_the_turn_folder_before_any_file_access(self):
        first, second = self.turns
        for name, argv in (("review", REVIEW_ARGV), ("draft", DRAFT_ARGV)):
            places = [(self.temp, SKILL_DIR / entry(name)), (first.work, SKILL_DIR / entry(name))]
            places += [(self.temp, first.skill / entry(name))]
            places += [(first.work, second.skill / entry(name))]
            places += [(first.work, first.skill / "mailopoly_read.py")]
            for cwd, script in places:
                code, envelope, calls = self.watched(name, argv, cwd=str(cwd), script=str(script))
                self.assertEqual((code, envelope["error"]["code"]), (2, "bad_cwd"), (cwd, script))
                self.assertEqual([c for c in calls if c not in ("stat", "lstat", "fstat")], [])

    def test_pwd_must_name_the_real_folder(self):
        """Core sets PWD to the folder it chose; /usr/bin/env -C or a wrapper's cd moves the
        process without PWD, so review, draft and the terminal-only words refuse then."""
        first, second = self.turns
        for name, argv in (("review", REVIEW_ARGV), ("draft", DRAFT_ARGV)):
            hooks = first.hooks(entry(name))
            for named in (None, "", "work", str(second.work), str(self.temp), str(first.root)):
                code, envelope, calls = self.watched(name, argv, pwd=named, **hooks)
                self.assertEqual((code, envelope["error"]["code"]), (2, "bad_cwd"), named)
        link, again = self.temp / "turn-link", self.temp / "again"
        os.symlink(str(first.work), str(link))
        os.symlink(str(self.temp), str(again))
        result = self.run_review(REVIEW_ARGV, *net.session_steps(), net.deleted(), pwd=str(link))
        self.assertEqual((result[0], result[1]["status"]), (0, "ok"), "a link to the same folder")
        for name, argv in TERMINAL_WORDS:
            hooks = {"cwd": str(self.temp), "script": str(SKILL_DIR / entry(name))}
            for named in (None, "", "relative", str(first.work), str(self.home)):
                code, envelope, _ = self.watched(
                    name, argv, terminal=lambda: True, pwd=named, **hooks
                )
                self.assertEqual((code, envelope["error"]["code"]), (2, "terminal_required"), named)
        hooks = {"script": str(SKILL_DIR / "mailopoly_draft.py"), "ask": self.silent}
        hooks.update(terminal=lambda: True, pwd=str(again), allowed=self.allow("state"))
        result = self.run_script("draft", ["resolve", "--receipt=" + RECEIPT], **hooks)
        self.assertError(result, "unknown_receipt", 3)

    def test_terminal_words_refuse_without_a_terminal_or_in_a_turn(self):
        turn, link = self.turns[0], self.temp / "into-turn"
        os.symlink(str(turn.work), str(link))
        for name, argv in TERMINAL_WORDS:
            plain, inside = str(SKILL_DIR / entry(name)), str(turn.skill / entry(name))
            places = [(False, self.temp, plain), (True, turn.work, plain), (True, link, plain)]
            places += [(True, self.temp, inside), (True, turn.work, inside)]
            for terminal, cwd, script in places:
                hooks = {"terminal": lambda t=terminal: t, "cwd": str(cwd), "script": script}
                code, envelope, calls = self.watched(name, argv, **hooks)
                self.assertEqual((code, envelope["error"]["code"]), (2, "terminal_required"), argv)
                self.assertEqual(calls.get("open", []), [], argv)

    def test_a_refusal_prints_only_its_result_line(self):
        for name, argv in (("read", ["check"]), ("review", ["review"]), ("draft", ["resolve"])):
            module = self.script(name)
            failures = [
                module.Failure(code) for code in ("bad_prefix", "bad_cwd", "terminal_required")
            ]
            failures.append(module.Failure("unexpected_environment", variable="OPENSSL_CONF"))
            for argument in (argv, ["unknown"], []):
                for failure in failures:
                    out = io.StringIO()
                    code = module.run(argument, out=out, refusal=failure)
                    envelope = self.check_output(code, out.getvalue(), "", name, event=False)
                    command = argument[0] if argument[:1] == argv else None
                    found = (code, envelope["error"]["code"], envelope["command"])
                    self.assertEqual(found, (2, failure.code, command))


class SealedProcessTests(unittest.TestCase):
    """Run 0600 copies of the scripts as Core would: sealed environment, -I -S -B, cwd in the
    turn's work folder. exact=True runs the command line itself through /usr/bin/env; only paths
    that refuse before any network module loads use it. Others run under GUARD with "home"."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="mailopoly-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.turn = Turn(self.temp)

    def start(self, script, arguments, home, flags=harness.PREFIX[1:], exact=False, **where):
        cwd, folder = (
            where.get("cwd") or str(self.turn.work),
            where.get("folder") or self.turn.skill,
        )
        environment = {"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C"}
        environment.update(LC_ALL="C", TMPDIR=str(self.temp), PWD=cwd, **where.get("extra", {}))
        path, python = str(Path(folder) / script), where.get("python") or sys.executable
        command = list(where.get("prefix") or [harness.EXECUTABLE]) + [python] + list(flags)
        command += ([path] if exact else ["-c", net.GUARD, "home", path]) + list(arguments)
        pipes = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
        return subprocess.Popen(
            command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL, **pipes
        )

    def launch(self, script, arguments, home, **keywords):
        before = harness.tree_state(self.temp)
        stdout, stderr = self.start(script, arguments, home, **keywords).communicate(timeout=60)
        self.assertEqual(stderr, b"", "stderr stays empty")
        text = stdout.decode("ascii")
        self.assertEqual(harness.secret_fragments(text), [])
        changes = set(harness.changed(before, harness.tree_state(self.temp), self.temp))
        return [json.loads(line) for line in text.splitlines()], changes

    def script_line(self, name):
        files = {file: (self.turn.skill / file).read_bytes() for file in harness.SCRIPT_FILES}
        digests = {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}
        return {"event": "script", "name": name, "version": "0.2.0", "sha256": digests}

    def test_the_guard_blocks_the_network_in_the_child(self):
        probe = self.temp / "probe.py"
        for program in ("socket.getaddrinfo('localhost', 9)", "socket.socket()"):
            probe.write_text("import socket\n" + program + "\n", encoding="ascii")
            command = [sys.executable, "-I", "-S", "-B", "-c", net.GUARD, "real", str(probe)]
            options = {"env": {"PATH": "/usr/bin:/bin"}, "stdin": subprocess.DEVNULL}
            result = subprocess.run(command, capture_output=True, timeout=60, **options)
            self.assertEqual(result.returncode, 99, program)

    def test_check_passes_with_a_fake_home_and_names_every_digest(self):
        lines, changes = self.launch("mailopoly_read.py", ["check"], harness.make_home(self.temp))
        self.assertEqual((len(lines), lines[-1]["exit"]), (2, 0), lines)
        self.assertEqual(lines[0], self.script_line("mailopoly_read.py"))
        data = lines[-1]["data"]
        self.assertTrue(data["isolated"] and data["no_site"] and data["dont_write_bytecode"])
        found = (data["credential"], data["registration"], data["local_key"], data["tls_minimum"])
        self.assertEqual(found, ("ok", "ok", "ok", "TLSv1_2"))
        self.assertEqual(changes, set(), "check writes nothing")

    def test_check_without_a_credential_creates_nothing(self):
        home = self.temp / "empty"
        home.mkdir()
        lines, changes = self.launch("mailopoly_read.py", ["check"], home)
        failure, data = lines[-1], lines[-1]["data"]
        self.assertEqual((failure["exit"], failure["error"]["code"]), (3, "credential_missing"))
        self.assertEqual((data["state_folder"], data["local_key"]), ("missing", "missing"))
        self.assertEqual(changes, set())

    def test_missing_prefix_flags_are_refused_by_every_entry_script(self):
        home, cache = harness.make_home(self.temp), "pycache_prefix=" + str(self.temp / "cache")
        runs = (("mailopoly_read.py", ["check"]), ("mailopoly_review.py", ["receipts"]))
        for script, argv in runs + (("mailopoly_draft.py", ["resolve", "--receipt=" + RECEIPT]),):
            for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache)):
                lines, _ = self.launch(script, argv, home, flags=flags, exact=True)
                self.assertEqual(len(lines), 1, "no script line before the refusal")
                found = (lines[0]["exit"], lines[0]["error"]["code"])
                self.assertEqual(found, (2, "bad_prefix"), (script, flags))

    def test_refused_variables_are_named_without_their_values(self):
        """DYLD_ names are covered in-process: macOS strips them before a protected binary runs."""
        home = harness.make_home(self.temp)
        runs = [("mailopoly_read.py", ["check"], REFUSED + ("LD_LIBRARY_PATH",))]
        runs += [("mailopoly_review.py", ["receipts"], ("OPENSSL_MODULES", "LD_LIBRARY_PATH"))]
        runs += [("mailopoly_draft.py", DRAFT_ARGV, ("SSL_CERT_DIR", "LD_LIBRARY_PATH"))]
        for script, argv, names in runs:
            for name in names:
                extra = {name: str(self.temp / ("value-" + name.lower()))}
                lines, changes = self.launch(script, argv, home, extra=extra, exact=True)
                self.assertEqual((len(lines), changes), (1, set()), name)
                failure = lines[0]["error"]
                found = (failure["code"], failure["variable"])
                self.assertEqual(found, ("unexpected_environment", name))
                self.assertNotIn("value-", json.dumps(lines))

    def test_openssl_conf_is_never_opened_before_the_refusal(self):
        """OpenSSL 3 reads OPENSSL_CONF as soon as ssl or hashlib loads; here it names a FIFO, and
        a writer thread notes whether anything opened it for reading while the child ran."""
        home, fifo = harness.make_home(self.temp), self.temp / "openssl.cnf"
        os.mkfifo(str(fifo), 0o600)
        for script in harness.ENTRY_FILES:
            seen = {"done": False, "opened": None}

            def writer(seen=seen):
                handle = os.open(str(fifo), os.O_WRONLY)  # waits for a reader
                seen["opened"] = not seen["done"]
                os.close(handle)

            thread = threading.Thread(target=writer, daemon=True)
            thread.start()
            argv, extra = (
                DRAFT_ARGV if "draft" in script else ["check"],
                {"OPENSSL_CONF": str(fifo)},
            )
            lines, _ = self.launch(script, argv, home, extra=extra, exact=True)
            seen["done"] = True
            reader = os.open(str(fifo), os.O_RDONLY | os.O_NONBLOCK)
            thread.join(30)
            os.close(reader)
            self.assertEqual(seen["opened"], False, script + " let OpenSSL read OPENSSL_CONF")
            found = (len(lines), lines[0]["error"]["code"])
            self.assertEqual(found, (1, "unexpected_environment"))

    def test_home_must_be_the_account_home(self):
        """The exact command line Core runs, with /usr/bin/python3 itself where it exists."""
        home, python = harness.make_home(self.temp), harness.PREFIX[0]
        python = python if os.access(python, os.X_OK) else sys.executable
        runs = (("mailopoly_read.py", ["check"]), ("mailopoly_review.py", ["receipts"]))
        for script, argv in runs + (("mailopoly_draft.py", DRAFT_ARGV),):
            lines, changes = self.launch(script, argv, home, exact=True, python=python)
            self.assertEqual((len(lines), changes), (1, set()), script)
            failure = lines[0]["error"]
            found = (failure["code"], failure["variable"])
            self.assertEqual(found, ("unexpected_environment", "HOME"))

    def test_terminal_words_refuse_in_real_runs(self):
        home, plain = harness.make_home(self.temp), self.temp / "plain"
        plain.mkdir()
        for name in harness.SCRIPT_FILES:
            shutil.copyfile(str(SKILL_DIR / name), str(plain / name))
            os.chmod(str(plain / name), 0o600)
        places = ((self.turn.skill, self.temp), (self.turn.skill, self.turn.work), (plain, plain))
        for script, argv in TERMINAL_WORDS:
            for folder, cwd in places:
                lines, changes = self.launch(entry(script), argv, home, folder=folder, cwd=str(cwd))
                found = (len(lines), lines[0]["error"]["code"], changes)
                self.assertEqual(found, (1, "terminal_required", set()), (argv, cwd))

    def test_turn_words_refuse_outside_their_turn_in_real_runs(self):
        home, earlier = harness.make_home(self.temp), Turn(self.temp / "earlier", TURNS[1])
        moved = [harness.EXECUTABLE, "-C", str(earlier.work)]
        for script, argv in (
            ("mailopoly_draft.py", DRAFT_ARGV),
            ("mailopoly_review.py", REVIEW_ARGV),
        ):
            lines, changes = self.launch(script, argv, home, cwd=str(self.temp))
            self.assertEqual((len(lines), lines[0]["error"]["code"]), (1, "bad_cwd"), script)
            lines, more = self.launch(script, argv, home, folder=earlier.skill, prefix=moved)
            self.assertEqual((len(lines), lines[0]["error"]["code"]), (1, "bad_cwd"), script)
            self.assertEqual(changes | more, set())

    def test_a_draft_without_a_credential_sends_and_writes_nothing(self):
        home = harness.make_home(self.temp, token=False)
        lines, changes = self.launch("mailopoly_draft.py", DRAFT_ARGV, home)
        self.assertEqual(lines[0], self.script_line("mailopoly_draft.py"))
        found = (len(lines), lines[-1]["error"]["code"], lines[-1]["calls"], changes)
        self.assertEqual(found, (2, "credential_missing", [], set()))

    def test_receipts_never_creates_the_state_folder(self):
        lines, changes = self.launch(
            "mailopoly_review.py", ["receipts"], harness.make_home(self.temp)
        )
        self.assertEqual(lines[0], self.script_line("mailopoly_review.py"))
        expected = {"rows": [], "unresolved": 0, "blocked": False, "uncertain_reads": []}
        expected.update(uncertain_reads_total=0, state_folder="missing")
        self.assertEqual((lines[-1]["exit"], lines[-1]["data"], changes), (0, expected, set()))


if __name__ == "__main__":
    unittest.main()
