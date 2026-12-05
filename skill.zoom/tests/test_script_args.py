"""The strict parsers, the value rules, the self-check, the turn rule and sealed children."""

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
    MEETING,
    READ_A,
    TURNS,
    WALL,
    FakeClock,
    FakeNetwork,
    ScriptTestCase,
    Turn,
    changed,
    make_home,
    secret_fragments,
    token,
    tree_state,
    user,
)
from tests.support import SCRIPT_FILES, SKILL_DIR, TAILS, load, sample_next, substituted

FILE_CALLS = ("open", "listdir", "scandir", "stat", "lstat", "fstat", "read", "mkdir", "makedirs")
START = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(WALL + 7 * 86400))


def parser(name):
    module = load(name)
    program = module.PROGRAM if name != "rest" else module.REST_PROGRAM
    rest = module if name == "rest" else module.REST
    return lambda argv, now=WALL: rest.parse(argv, program, now)


class FormTests(unittest.TestCase):
    def test_the_form_tables_are_the_documented_sets(self):
        rest, review, write = load("rest"), load("review"), load("write")
        self.assertEqual(
            list(rest.FORMS),
            ["check", "whoami", "sign-in", "meetings", "meeting"]
            + ["sessions", "recordings", "files", "transcript"],
        )
        self.assertEqual(
            rest.FORMS["transcript"], (("session", "file"), ("session", "file", "cues"), ("next",))
        )
        self.assertEqual((rest.PAGING, rest.USER_ONLY), (("meetings", "recordings"), ("sign-in",)))
        self.assertEqual(len(review.FORMS["review-update"]), 15)
        self.assertEqual(
            review.FORMS["review-update"][-1], ("meeting", "topic", "agenda", "start", "duration")
        )
        self.assertEqual(
            write.FORMS["create"],
            tuple(("expect", "confirm") + f + ("timezone",) for f in review.FORMS["review-create"]),
        )
        self.assertEqual(
            write.FORMS["update"],
            tuple(("meeting", "expect", "confirm") + f[1:] for f in review.FORMS["review-update"]),
        )
        self.assertEqual(write.USER_ONLY, ("sign-in", "whoami", "resolve"))
        self.assertEqual(write.PROGRAM.trailing, {"repeat-of": ("create", "update")})

    def test_every_documented_tail_parses(self):
        for script, tails in TAILS.items():
            parse = parser(script[5:-3])
            for tail in tails.values():
                command, options, _ = parse(substituted(list(tail), WALL))
                self.assertEqual(command, tail[0])
        parse = parser("rest")
        self.assertEqual(parse(["meetings", "--pages=5"])[1], {"pages": "5"})
        self.assertEqual(
            parse(["recordings", "--next=" + sample_next("recordings"), "--pages=2"])[0],
            "recordings",
        )
        write = parser("write")
        tail = substituted(list(TAILS["zoom_write.py"]["apply the agreed change"]), WALL)
        self.assertEqual(
            write(tail + ["--repeat-of=0123456789abcdef"])[1]["repeat-of"], "0123456789abcdef"
        )


class ParserTests(unittest.TestCase):
    def refused(self, argv, option=None, rule=None, script="rest"):
        with self.assertRaises(load(script).Failure) as caught:
            parser(script)(argv)
        self.assertEqual(caught.exception.code, "bad_arguments", argv)
        expected = {} if option is None else {"option": option}
        expected.update({"rule": rule} if rule else {})
        if option is not None:
            self.assertEqual(caught.exception.extra, expected, argv)

    def test_unknown_or_missing_command_is_refused(self):
        for argv in (
            [],
            ["Check"],
            ["help"],
            ["--meeting=" + MEETING],
            ["delete"],
            ["create"],
            ["resolve"],
        ):
            self.refused(argv)
        for argv in (["meetings"], ["review-create"], ["check"]):
            self.refused(argv, script="write")

    def test_repeated_split_abbreviated_and_positional_options_are_refused(self):
        self.refused(["meeting", "--meeting=" + MEETING, "--meeting=" + MEETING], "meeting")
        self.refused(["meetings", "--pages=2", "--pages=3"], "pages")
        self.refused(["meeting", "--meeting", MEETING], "meeting")
        self.refused(["meeting", "--meet=" + MEETING], "meet")
        self.refused(["meeting", MEETING])
        self.refused(["meeting", "--MEETING=" + MEETING])
        self.refused(["meeting", "-m=" + MEETING])

    def test_options_follow_the_documented_order_and_names(self):
        self.refused(["transcript", "--file=f", "--session=" + "a" * 10], "file")
        self.refused(["recordings", "--to=2026-09-20", "--from=2026-09-10"], "to")
        self.refused(["meetings", "--type=upcoming", "--next=" + sample_next("meetings")], "next")
        self.refused(["check", "--pages=2"], "pages")
        self.refused(["meeting", "--pages=2"], "pages")
        self.refused(["meeting"], "meeting")
        for option in (
            "token",
            "path",
            "url",
            "host",
            "query",
            "scope",
            "client",
            "user",
            "host-user",
        ):
            self.refused(["whoami", "--" + option + "=x"], option)
        create = ["create", "--expect=h-" + "0" * 32, "--confirm=ABCDEFGHJK", "--topic=x"]
        create += ["--start=" + START, "--duration=30"]
        self.refused(create + ["--pages=2"], "pages", script="write")
        self.refused(
            create + ["--repeat-of=0123456789abcdef", "--repeat-of=0123456789abcdef"],
            "repeat-of",
            script="write",
        )
        self.refused(
            ["update", "--meeting=" + MEETING, "--expect=m-" + "0" * 32, "--confirm=ABCDEFGHJK"],
            "topic",
            script="write",
        )

    def test_meeting_session_file_and_receipt_rules(self):
        parse = parser("rest")
        for value in ("12345678", "123456789012345", "81234567890"):
            parse(["meeting", "--meeting=" + value])
        for value in (
            "1234567",
            "1234567890123456",
            "01234567890",
            "8123456789a",
            "",
            " 81234567890",
        ):
            self.refused(["meeting", "--meeting=" + value], "meeting", "shape")
        for value in ("abcdefgh", "/ajXp112QmuoKj4854875==", "a+b/c_d-e=", "A" * 64):
            parse(["files", "--session=" + value])
        for value in ("abcdefg", "=" * 10, "A" * 65, "abc def gh", "abcdefgh%2F", "abcdefgh\n"):
            self.refused(["files", "--session=" + value], "session", "shape")
        for value in ("a", "A_b-1", "f" * 64):
            parse(["transcript", "--session=abcdefgh", "--file=" + value])
        for value in ("", "f" * 65, "a.b", "a/b"):
            self.refused(["transcript", "--session=abcdefgh", "--file=" + value], "file", "shape")
        for value in ("0123456789ABCDEF", "0123456789abcde", "0123456789abcdefa"):
            self.refused(["reconcile", "--receipt=" + value], "receipt", "shape", script="review")

    def test_dates_and_the_calendar_month_window(self):
        parse = parser("rest")
        now = 1790000000 + 200 * 86400  # 2027-04-09, so that every window below is past
        for first, last in (
            ("2026-02-01", "2026-02-28"),
            ("2026-01-31", "2026-02-27"),
            ("2024-01-30", "2024-02-28"),
        ):
            parse(["recordings", "--from=" + first, "--to=" + last], now)
        for first, last, rule in (
            ("2026-02-01", "2026-03-01", "window"),
            ("2026-01-31", "2026-02-28", "window"),
            ("2026-01-01", "2026-01-31", "window"),
            ("2026-03-10", "2026-03-09", "window"),
            ("2010-12-31", "2011-01-05", "range"),
            ("2026-02-30", "2026-03-01", "shape"),
            ("2026-2-01", "2026-02-02", "shape"),
        ):
            option = "from" if rule in ("range", "shape") else "to"
            self.refused(["recordings", "--from=" + first, "--to=" + last], option, rule)
        today = time.strftime("%Y-%m-%d", time.gmtime(WALL))
        tomorrow = time.strftime("%Y-%m-%d", time.gmtime(WALL + 86400))
        later = time.strftime("%Y-%m-%d", time.gmtime(WALL + 2 * 86400))
        parse(["recordings", "--from=" + today, "--to=" + tomorrow])
        self.refused(["recordings", "--from=" + today, "--to=" + later], "to", "range")

    def test_cues_pages_type_and_next_rules(self):
        parse = parser("rest")
        for value in ("1-1", "1-200", "19801-20000"):
            parse(["transcript", "--session=abcdefgh", "--file=f", "--cues=" + value])
        for value, rule in (
            ("0-5", "shape"),
            ("1-201", "range"),
            ("5-4", "range"),
            ("1-200001", "shape"),
            ("19900-20001", "range"),
            ("01-5", "shape"),
        ):
            self.refused(
                ["transcript", "--session=abcdefgh", "--file=f", "--cues=" + value], "cues", rule
            )
        for value in ("1", "6", "05", ""):
            self.refused(["meetings", "--pages=" + value], "pages", "shape")
        self.refused(["meetings", "--type=scheduled"], "type", "shape")
        good = sample_next("meetings")
        for value in (
            sample_next("recordings"),
            good.replace("-2.", "-6.", 1),
            good.replace("-2.", "-1.", 1),
            good[:-1],
        ):
            self.refused(["meetings", "--next=" + value], "next", "shape")
        self.refused(["transcript", "--next=" + sample_next("meetings")], "next", "shape")
        parse(["transcript", "--next=" + sample_next("transcript")])
        longest = "meetings-2." + "A" * 7600 + "." + "B" * 22
        self.assertLessEqual(
            len("--next=" + longest), 7700, "the longest shape fits the argument limit"
        )
        parse(["meetings", "--next=" + longest])
        self.refused(["meetings", "--next=" + longest.replace(".", ".A", 1)], "next", "shape")

    def test_topic_rules(self):
        parse = parser("review")
        base = ["review-create", "--topic=X", "--start=" + START, "--duration=30"]
        for value in ("Planning", "x" * 200, "Caf" + chr(0xE9), "a b", chr(0x4E2D) * 200):
            parse(base[:1] + ["--topic=" + value] + base[2:])
        for value, rule in (
            ("", "length"),
            ("x" * 201, "length"),
            (" padded", "characters"),
            ("padded ", "characters"),
            ("two\nlines", "characters"),
            ("tab\there", "characters"),
            ("rlo" + chr(0x202E) + "x", "characters"),
            ("zero" + chr(0x200B) + "width", "characters"),
            ("nb" + chr(0xA0) + "space", "characters"),
            ("Cafe" + chr(0x301), "characters"),
            ("private" + chr(0xE000), "characters"),
            ("filler" + chr(0x3164), "characters"),
            ("tag" + chr(0xE0041), "characters"),
            ("lone" + chr(0xDCFF), "characters"),
            # The agreement's fenced blocks do not wrap: no run of three spaces.
            ("three   spaces", "characters"),
            ("x" + " " * 150 + "y", "characters"),
        ):
            self.refused(base[:1] + ["--topic=" + value] + base[2:], "topic", rule, script="review")
        parse(base[:1] + ["--topic=two  spaces"] + base[2:])

    def test_agenda_rules(self):
        parse = parser("review")
        head = ["review-create", "--topic=T"]
        tail = ["--start=" + START, "--duration=30"]
        for value in (
            "Line one\nLine two",
            "  kept as typed  \n",
            "x" * 2000,
            "One blank line\n\nthen two  spaces",
        ):
            self.assertEqual(parse(head + ["--agenda=" + value] + tail)[2]["agenda"], value)
        for value, rule in (
            ("x" * 2001, "length"),
            ("", "length"),
            ("cr\r\nhere", "characters"),
            ("tab\t", "characters"),
            # The agreement's fenced blocks do not wrap: no run of three spaces or line breaks.
            ("three   spaces", "characters"),
            ("two blank\n\n\nlines", "characters"),
            ("end\n\n\n", "characters"),
        ):
            self.refused(head + ["--agenda=" + value] + tail, "agenda", rule, script="review")
        update = parser("review")(["review-update", "--meeting=" + MEETING, "--agenda="])
        self.assertEqual(update[2]["agenda"], "")

    def test_start_time_rules(self):
        parse = parser("review")

        def argv(value):
            return ["review-create", "--topic=T", "--start=" + value, "--duration=30"]

        offset_utc = {
            "2026-09-21T16:18:20+02:00": "2026-09-21T14:18:20Z",
            "2026-09-21T09:18:20-05:00": "2026-09-21T14:18:20Z",
        }
        for value, utc in offset_utc.items():
            self.assertEqual(parse(argv(value))[2]["start"], utc)
        self.assertEqual(parse(argv("2026-09-21T14:18:20Z"))[2]["start"], "2026-09-21T14:18:20Z")
        far = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(WALL + 730 * 86400))
        parse(argv(far))
        for value, rule in (
            ("2026-09-21T14:18:19Z", "future"),
            ("2026-09-21T14:14:20Z", "future"),
            (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(WALL + 730 * 86400 + 1)), "range"),
            ("2026-09-22T14:18:20+14:01", "range"),
            ("2026-09-22T14:18:20+05:60", "shape"),
            ("2026-09-22T14:18:20", "shape"),
            ("2026-09-22 14:18:20Z", "shape"),
            ("2026-09-22T14:18:20.5Z", "shape"),
            ("2026-02-30T14:18:20Z", "shape"),
            ("2026-09-22T24:00:00Z", "shape"),
            ("2026-09-22T14:18:20+0200", "shape"),
        ):
            self.refused(argv(value), "start", rule, script="review")

    def test_duration_stamp_and_code_rules(self):
        base = ["review-create", "--topic=T", "--start=" + START]
        for value in ("1", "1440", "45"):
            parser("review")(base + ["--duration=" + value])
        for value, rule in (
            ("0", "shape"),
            ("1441", "range"),
            ("01", "shape"),
            ("10000", "shape"),
            ("1.5", "shape"),
        ):
            self.refused(base + ["--duration=" + value], "duration", rule, script="review")
        write = ["--topic=T", "--start=" + START, "--duration=30", "--timezone=UTC"]
        for stamp in ("m-" + "0" * 32, "h-" + "0" * 31, "h-" + "G" * 32, "h-" + "0" * 33):
            self.refused(
                ["create", "--expect=" + stamp, "--confirm=ABCDEFGHJK"] + write,
                "expect",
                "shape",
                script="write",
            )
        for stamp in ("h-" + "0" * 32,):
            self.refused(
                [
                    "update",
                    "--meeting=" + MEETING,
                    "--expect=" + stamp,
                    "--confirm=ABCDEFGHJK",
                    "--topic=T",
                ],
                "expect",
                "shape",
                script="write",
            )
        for code in ("ABCDEFGHJ", "abcdefghjk", "ABCDEFGHJ1", "ABCDEFGHJKL"):
            self.refused(
                ["create", "--expect=h-" + "0" * 32, "--confirm=" + code] + write,
                "confirm",
                "shape",
                script="write",
            )

    def test_time_zone_rules(self):
        head = ["create", "--expect=h-" + "0" * 32, "--confirm=ABCDEFGHJK", "--topic=T"]
        head += ["--start=" + START, "--duration=30"]
        for zone in ("UTC", "Europe/Bratislava", "America/Argentina/Buenos_Aires", "Etc/GMT+1"):
            self.assertEqual(parser("write")(head + ["--timezone=" + zone])[2]["timezone"], zone)
        for zone in ("", "Europe/", "/UTC", "Europe//X", "a/b/c/d", "Euro pe", "../etc", "U" * 65):
            self.refused(head + ["--timezone=" + zone], "timezone", "shape", script="write")
        self.refused(head, "timezone", script="write")

    def test_a_word_may_not_mix_look_alike_alphabets(self):
        parse = parser("review")
        tail = ["--start=" + START, "--duration=30"]
        cyrillic = "".join(map(chr, (0x43E, 0x43F, 0x43B, 0x430, 0x442, 0x430)))
        for topic in (
            "Payment " + cyrillic,
            "Kickoff/" + cyrillic,
            chr(0x98DF) + chr(0x3079) + chr(0x308B),
        ):
            parse(["review-create", "--topic=" + topic] + tail)
        parse(["review-create", "--topic=N" + chr(0xBA) + " 5"] + tail)
        for topic in (
            "P" + chr(0x430) + "yment",
            chr(0x41A) + "ickoff",
            "Pay_" + chr(0x440) + "al",
            chr(0xFF21) + "bc",
            "alpha" + chr(0x3B2),
        ):
            self.refused(
                ["review-create", "--topic=" + topic] + tail, "topic", "mixed_scripts", "review"
            )
        agenda = ["review-create", "--topic=T", "--agenda=Line one\nP" + chr(0x430) + "yment"]
        self.refused(agenda + tail, "agenda", "mixed_scripts", script="review")
        write = ["update", "--meeting=" + MEETING, "--expect=m-" + "0" * 32, "--confirm=ABCDEFGHJK"]
        self.refused(
            write + ["--topic=" + chr(0x41A) + "ickoff"], "topic", "mixed_scripts", "write"
        )


class SelfCheckTests(unittest.TestCase):
    def setUp(self):
        self.rest = load("rest")

    def test_prefix_needs_isolated_no_site_no_bytecode_and_3_9(self):
        ok, good = self.rest.prefix_ok, SimpleNamespace(isolated=1, no_site=1)
        self.assertTrue(ok(good, True, (3, 9, 6)) and ok(good, True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=0, no_site=1), True, (3, 14, 5)))
        self.assertFalse(ok(SimpleNamespace(isolated=1, no_site=0), True, (3, 14, 5)))
        self.assertFalse(ok(good, False, (3, 14, 5)))
        self.assertFalse(ok(good, True, (3, 8, 18)))

    def test_refused_variables(self):
        refused = self.rest.refused_variable
        for name in self.rest.REFUSED_NAMES + ("LD_PRELOAD", "DYLD_INSERT_LIBRARIES"):
            self.assertEqual(refused(["HOME", "PATH", name]), name)
        sealed = ["HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "PWD", "TMPDIR"]
        self.assertIsNone(refused(sealed + ["SSLKEYLOGFILE", "XDG_CONFIG_HOME", "OLD_LD_X"]))
        self.assertEqual(self.rest.REFUSED_PREFIXES, ("LD_", "DYLD_"))

    def test_self_check_order_and_codes(self):
        rest, home = self.rest, os.path.realpath(tempfile.gettempdir())
        place = ("zoom_write.py", ("create", "resolve"), ("create",), ("resolve",))

        def check(word, cwd="/", script="/x/zoom_write.py", terminal=lambda: True, named="/"):
            return rest.self_check([word], place, cwd, script, terminal, named)

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(rest, "prefix_ok", return_value=True))
            stack.enter_context(
                mock.patch.object(rest.pwd, "getpwuid", return_value=SimpleNamespace(pw_dir=home))
            )
            stack.enter_context(mock.patch.dict(os.environ, {"HOME": home}, clear=True))
            self.assertIsNone(check("resolve"))
            self.assertEqual(check("create").code, "bad_cwd")
            for named in (None, "", "relative", "/tmp", "/b/agent-session-workspaces/x/work"):
                self.assertEqual(check("resolve", named=named).code, "terminal_required", named)
            self.assertIsNone(check("resolve", cwd=home, named=home + "/."))
            self.assertEqual(check("resolve", terminal=lambda: False).code, "terminal_required")
            inside = "/b/agent-session-workspaces/" + TURNS[0] + "/work"
            self.assertEqual(check("resolve", cwd=inside).code, "terminal_required")
            os.environ["HOME"] = home + "/elsewhere"
            self.assertEqual(
                (check("resolve").code, check("resolve").extra),
                ("unexpected_environment", {"variable": "HOME"}),
            )
            os.environ.update(HOME=home, OPENSSL_CONF="/x")
            self.assertEqual(check("create").extra, {"variable": "OPENSSL_CONF"})
            del os.environ["OPENSSL_CONF"]
            with mock.patch.object(rest, "pwd", None):
                self.assertEqual(check("create").code, "unsupported_platform")
            rest.prefix_ok.return_value = False
            self.assertEqual(check("create").code, "bad_prefix")


class TurnRuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="zoom-turn-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.rest = load("rest")

    def test_the_turn_folder_rule(self):
        turn = Turn(self.temp)
        script = str(turn.skill / "zoom_write.py")
        self.assertEqual(self.rest.turn_of(str(turn.work), script, "zoom_write.py"), TURNS[0])
        other = Turn(self.temp / "other", TURNS[1])
        for cwd, path, name in (
            (str(turn.work), script, "zoom_review.py"),
            (str(turn.root), script, "zoom_write.py"),
            (str(other.work), script, "zoom_write.py"),
            (str(turn.work), str(other.skill / "zoom_write.py"), "zoom_write.py"),
            (str(turn.work), str(SKILL_DIR / "zoom_write.py"), "zoom_write.py"),
            (str(turn.work), str(turn.root / "inputs" / "zoom_write.py"), "zoom_write.py"),
            (
                str(turn.work),
                str(turn.root / "inputs" / "not-a-skill" / "zoom_write.py"),
                "zoom_write.py",
            ),
        ):
            self.assertIsNone(self.rest.turn_of(cwd, path, name), (cwd, path, name))
        plain = self.temp / "elsewhere" / TURNS[0]
        (plain / "work").mkdir(parents=True)
        skill = plain / "inputs" / ("skill-" + "a" * 32) / "zoom_write.py"
        self.assertIsNone(self.rest.turn_of(str(plain / "work"), str(skill), "zoom_write.py"))
        upper = self.temp / "upper" / "agent-session-workspaces" / TURNS[1].upper()
        (upper / "work").mkdir(parents=True)
        self.assertIsNone(
            self.rest.turn_of(
                str(upper / "work"),
                str(upper / "inputs" / ("skill-" + "0" * 32) / "zoom_write.py"),
                "zoom_write.py",
            )
        )
        link = self.temp / "link"
        os.symlink(str(turn.work), str(link))
        self.assertEqual(
            self.rest.turn_of(str(link), script, "zoom_write.py"), TURNS[0], "real paths count"
        )

    def test_the_workspace_tripwire(self):
        turn = Turn(self.temp)
        self.assertTrue(self.rest.in_workspace(str(turn.work), "/x/zoom_write.py"))
        self.assertTrue(self.rest.in_workspace("/tmp", str(turn.skill / "zoom_write.py")))
        self.assertFalse(self.rest.in_workspace(str(self.temp), str(SKILL_DIR / "zoom_write.py")))
        link = self.temp / "plain"
        os.symlink(str(turn.work), str(link))
        self.assertTrue(self.rest.in_workspace(str(link), "/x/zoom_write.py"), "a link into a turn")


class LocalRefusalTests(ScriptTestCase):
    def watched(self, name, argv, **hooks):
        """Run with every file-system call watched; return (code, envelope, calls)."""
        out, err, before = io.StringIO(), io.StringIO(), tree_state(self.temp)
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stderr(err))
            spies = {
                n: stack.enter_context(mock.patch.object(os, n, wraps=getattr(os, n)))
                for n in FILE_CALLS
            }
            code = self.script(name).run(
                argv,
                out=out,
                connection=FakeNetwork(),
                clock=FakeClock(),
                wall=lambda: WALL,
                home=str(self.home),
                **hooks,
            )
        calls = {n: spy.call_args_list for n, spy in spies.items() if spy.called}
        self.assertEqual(tree_state(self.temp), before, "a refusal writes nothing")
        return code, self.check_output(code, out.getvalue(), err.getvalue(), name), calls

    def test_bad_arguments_stop_before_any_file_or_network_access(self):
        for name, argv in (
            ("rest", ["meetings", "--token=x"]),
            ("rest", ["meeting", "--meeting=0123"]),
            ("review", ["review-create", "--topic= x", "--start=" + START, "--duration=30"]),
            (
                "write",
                [
                    "update",
                    "--meeting=" + MEETING,
                    "--expect=x",
                    "--confirm=ABCDEFGHJK",
                    "--topic=x",
                ],
            ),
        ):
            code, envelope, calls = self.watched(name, argv)
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["calls"]), (2, "bad_arguments", [])
            )
            self.assertEqual(calls, {}, (name, argv))

    def test_review_and_write_need_the_turn_folder_before_any_file_access(self):
        tail = ["--topic=Kickoff", "--start=" + START, "--duration=30"]
        for name, argv in (
            ("review", ["review-create"] + tail),
            (
                "write",
                ["create", "--expect=h-" + "0" * 32, "--confirm=ABCDEFGHJK"]
                + tail
                + ["--timezone=UTC"],
            ),
        ):
            code, envelope, calls = self.watched(
                name, argv, cwd=str(self.temp), script=str(SKILL_DIR / ("zoom_" + name + ".py"))
            )
            self.assertEqual((code, envelope["error"]["code"]), (2, "bad_cwd"))
            self.assertEqual(
                [c for c in calls if c not in ("stat", "lstat", "fstat")],
                [],
                "only real paths are read",
            )

    def test_pwd_must_name_the_real_folder(self):
        """Core sets PWD to the folder it chose; /usr/bin/env -C or a wrapper's cd moves the
        process without PWD, so reviews, writes and the terminal-only words refuse then."""
        turns = (Turn(self.temp), Turn(self.temp, TURNS[1]))
        tail = ["--topic=Kickoff", "--start=" + START, "--duration=30"]
        create = (
            ["create", "--expect=h-" + "0" * 32, "--confirm=ABCDEFGHJK"] + tail + ["--timezone=UTC"]
        )
        for name, argv in (("review", ["review-create"] + tail), ("write", create)):
            hooks = turns[0].hooks("zoom_" + name + ".py")
            for named in (None, str(turns[1].work), str(self.temp), "work"):
                code, envelope, calls = self.watched(name, argv, pwd=named, **hooks)
                self.assertEqual((code, envelope["error"]["code"]), (2, "bad_cwd"), named)
        link = self.temp / "turn-link"
        os.symlink(str(turns[0].work), str(link))
        hooks = dict(turns[0].hooks("zoom_review.py"), pwd=str(link))
        steps = (token(), user())
        result = self.run_script(
            "review", ["review-create"] + tail, *steps, allowed=("*",), **hooks
        )
        self.assertEqual((result[0], result[1]["status"]), (0, "ok"), "a link to the same folder")
        for name, argv in (
            ("rest", ["sign-in"]),
            ("write", ["resolve", "--receipt=0123456789abcdef"]),
        ):
            hooks = {
                "cwd": "/tmp",
                "script": str(SKILL_DIR / ("zoom_" + name + ".py")),
                "terminal": lambda: True,
            }
            for named in (None, str(turns[1].work), str(self.temp)):
                code, envelope, calls = self.watched(name, argv, pwd=named, **hooks)
                self.assertEqual((code, envelope["error"]["code"]), (2, "terminal_required"), named)

    def test_terminal_words_refuse_without_a_terminal_or_inside_a_turn(self):
        turn = Turn(self.temp)
        cases = [
            ("rest", ["sign-in"]),
            ("write", ["sign-in"]),
            ("write", ["whoami"]),
            ("write", ["resolve", "--receipt=0123456789abcdef"]),
        ]
        for name, argv in cases:
            script = str(SKILL_DIR / ("zoom_" + name + ".py"))
            code, envelope, calls = self.watched(
                name, argv, terminal=lambda: False, cwd=str(self.temp), script=script
            )
            self.assertEqual((code, envelope["error"]["code"]), (2, "terminal_required"), argv)
            self.assertEqual(calls.get("open", []), [], argv)
            for hooks in (
                {"cwd": str(turn.work), "script": script},
                {"cwd": str(self.temp), "script": str(turn.skill / ("zoom_" + name + ".py"))},
            ):
                code, envelope, calls = self.watched(name, argv, terminal=lambda: True, **hooks)
                self.assertEqual(
                    (code, envelope["error"]["code"]), (2, "terminal_required"), (argv, hooks)
                )

    def test_a_refusal_prints_only_its_result_line(self):
        rest = self.rest
        for failure in (
            rest.Failure("bad_prefix"),
            rest.Failure("unexpected_environment", variable="OPENSSL_CONF"),
            rest.Failure("bad_cwd"),
        ):
            out = io.StringIO()
            code = rest.run(["check"], out=out, refusal=failure)
            envelope = self.check_output(code, out.getvalue(), "", event=False)
            self.assertEqual((code, envelope["error"]["code"]), (2, failure.code))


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
    """Run 0600 copies of the scripts as Core would: sealed environment, -I -S -B, cwd in the
    turn's work folder. exact=True runs the exact command line; only paths that refuse before any
    network module loads use it."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="zoom-process-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.turn = Turn(self.temp)

    def start(
        self,
        script,
        arguments,
        home,
        flags=("-I", "-S", "-B"),
        extra=None,
        exact=False,
        cwd=None,
        prefix=(),
    ):
        environment = {"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C"}
        environment.update(LC_ALL="C", TMPDIR=str(self.temp), PWD=cwd or str(self.turn.work))
        environment.update(extra or {})
        path = str(self.turn.skill / script)
        entry = [path] if exact else ["-c", GUARD, "home", path]
        command = [*prefix, sys.executable, *flags, *entry, *arguments]
        options = {
            "cwd": cwd or str(self.turn.work),
            "env": environment,
            "stdin": subprocess.DEVNULL,
        }
        return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options)

    def launch(self, script, arguments, home, **keywords):
        before = tree_state(self.temp)
        stdout, stderr = self.start(script, arguments, home, **keywords).communicate(timeout=60)
        self.assertEqual(stderr, b"", "stderr stays empty")
        text = stdout.decode("ascii")
        self.assertEqual(secret_fragments(text), [])
        changes = set(changed(before, tree_state(self.temp), self.temp))
        return [json.loads(line) for line in text.splitlines()], changes

    def test_the_guard_blocks_the_network_in_the_child(self):
        probe = self.temp / "probe.py"
        for program in ("socket.getaddrinfo('localhost', 9)", "socket.socket()"):
            probe.write_text("import socket\n" + program + "\n", encoding="ascii")
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", GUARD, "real", str(probe)],
                env={"PATH": "/usr/bin:/bin"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 99, program)

    def test_check_passes_and_names_every_script_digest(self):
        home = make_home(self.temp / "private")
        lines, changes = self.launch("zoom_rest.py", ["check"], home)
        self.assertEqual(lines[-1]["exit"], 0, lines)
        digests = {
            name: hashlib.sha256((self.turn.skill / name).read_bytes()).hexdigest()
            for name in SCRIPT_FILES
        }
        self.assertEqual(
            lines[0],
            {"event": "script", "name": "zoom_rest.py", "version": "0.2.0", "sha256": digests},
        )
        data = lines[-1]["data"]
        self.assertTrue(data["isolated"] and data["no_site"] and data["dont_write_bytecode"])
        self.assertEqual(
            (data["read_credential"], data["read_route"], data["tls_minimum"]),
            ("ok", "user", "TLSv1_2"),
        )
        self.assertEqual(changes, set(), "check writes nothing")

    def test_check_without_a_credential_creates_nothing(self):
        home = self.temp / "empty"
        home.mkdir()
        lines, changes = self.launch("zoom_rest.py", ["check"], home)
        self.assertEqual((lines[-1]["exit"], lines[-1]["error"]["code"]), (3, "credential_missing"))
        self.assertEqual(lines[-1]["data"]["state_folder"], "missing")
        self.assertEqual(changes, set())

    def test_missing_prefix_flags_are_refused_by_every_entry_script(self):
        home = make_home(self.temp / "flags")
        outside = Path(tempfile.mkdtemp(prefix="zoom-pycache-")).resolve()
        self.addCleanup(shutil.rmtree, str(outside), True)
        cache = "pycache_prefix=" + str(outside / "pycache")
        for script, argv in (
            ("zoom_rest.py", ["check"]),
            ("zoom_review.py", ["receipts"]),
            ("zoom_write.py", ["resolve", "--receipt=0123456789abcdef"]),
        ):
            for flags in (("-S", "-B"), ("-I", "-B"), ("-I", "-S", "-X", cache)):
                lines, _ = self.launch(script, argv, home, flags=flags, exact=True)
                self.assertEqual(len(lines), 1, "no script line before the refusal")
                self.assertEqual(
                    (lines[0]["exit"], lines[0]["error"]["code"]),
                    (2, "bad_prefix"),
                    (script, flags),
                )

    def test_refused_variables_are_named_without_their_values(self):
        home = make_home(self.temp / "variables")
        # DYLD_ variables are covered in-process: macOS strips them before a protected binary runs.
        for name in ("SSL_CERT_FILE", "OPENSSL_CONF", "DEVELOPER_DIR", "LD_LIBRARY_PATH"):
            extra = {name: str(self.temp / ("value-" + name.lower()))}
            for script in ("zoom_rest.py", "zoom_review.py", "zoom_write.py"):
                lines, _ = self.launch(script, ["check"], home, extra=extra, exact=True)
                self.assertEqual(
                    (lines[0]["error"]["code"], lines[0]["error"]["variable"]),
                    ("unexpected_environment", name),
                )
                self.assertNotIn("value-", json.dumps(lines))

    def test_openssl_conf_is_not_read_before_the_refusal(self):
        """OpenSSL 3 reads OPENSSL_CONF as soon as ssl or hashlib loads; here it names a FIFO."""
        home = make_home(self.temp / "fifo")
        fifo = self.temp / "openssl.cnf"
        os.mkfifo(str(fifo), 0o600)
        for script in ("zoom_rest.py", "zoom_review.py", "zoom_write.py"):
            process = self.start(
                script, ["check"], home, extra={"OPENSSL_CONF": str(fifo)}, exact=True
            )
            opened, deadline = False, time.monotonic() + 30
            while process.poll() is None and time.monotonic() < deadline:
                try:
                    handle = os.open(str(fifo), os.O_WRONLY | os.O_NONBLOCK)
                except OSError as failure:
                    if failure.errno != errno.ENXIO:
                        raise
                    time.sleep(0.01)
                    continue
                opened = True
                os.close(handle)
            stdout, _ = process.communicate(timeout=60)
            self.assertFalse(opened, script + " let OpenSSL read OPENSSL_CONF before it refused")
            self.assertEqual(json.loads(stdout)["error"]["code"], "unexpected_environment")

    def test_home_must_be_the_account_home(self):
        home = make_home(self.temp / "not-the-account")
        lines, _ = self.launch("zoom_rest.py", ["check"], home, exact=True)
        self.assertEqual(
            (lines[0]["error"]["code"], lines[0]["error"]["variable"]),
            ("unexpected_environment", "HOME"),
        )

    def test_terminal_words_and_turn_rules_in_real_runs(self):
        home = make_home(self.temp / "words", write=dict(READ_A))
        lines, _ = self.launch("zoom_rest.py", ["sign-in"], home, cwd=str(self.temp))
        self.assertEqual((len(lines), lines[0]["error"]["code"]), (1, "terminal_required"))
        for argv in (["whoami"], ["resolve", "--receipt=0123456789abcdef"], ["sign-in"]):
            lines, _ = self.launch("zoom_write.py", argv, home)
            self.assertEqual(
                (len(lines), lines[0]["error"]["code"]), (1, "terminal_required"), argv
            )
        start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 7 * 86400))
        create = [
            "create",
            "--expect=h-" + "0" * 32,
            "--confirm=ABCDEFGHJK",
            "--topic=T",
            "--start=" + start,
            "--duration=30",
            "--timezone=UTC",
        ]
        lines, _ = self.launch("zoom_write.py", create, home, cwd=str(self.temp))
        self.assertEqual((len(lines), lines[0]["error"]["code"]), (1, "bad_cwd"))
        earlier = Turn(self.temp / "earlier", TURNS[1])
        moved = ("/usr/bin/env", "-C", str(earlier.work))
        for script, argv in (
            ("zoom_write.py", create),
            ("zoom_review.py", ["review-create"] + create[3:6]),
        ):
            command = [*moved, sys.executable, "-I", "-S", "-B", "-c", GUARD, "home"]
            command += [str(earlier.skill / script), *argv]
            environment = {"HOME": str(home), "PATH": "/usr/bin:/bin", "PWD": str(self.turn.work)}
            result = subprocess.run(
                command,
                cwd=str(self.turn.work),
                env=environment,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            lines = [json.loads(line) for line in result.stdout.decode("ascii").splitlines()]
            self.assertEqual((len(lines), lines[0]["error"]["code"]), (1, "bad_cwd"), script)
        os.unlink(str(home / ".config" / "branespace-zoom" / "write.json"))
        lines, changes = self.launch("zoom_write.py", create, home)
        self.assertEqual(
            (lines[-1]["error"]["code"], lines[-1]["calls"]), ("credential_missing", [])
        )
        self.assertEqual(changes, set())

    def test_receipts_never_creates_the_state_folder(self):
        home = make_home(self.temp / "receipts")
        lines, changes = self.launch("zoom_review.py", ["receipts"], home)
        self.assertEqual(
            lines[-1]["data"], {"rows": [], "unresolved": 0, "state_folder": "missing"}
        )
        self.assertEqual(changes, set())


if __name__ == "__main__":
    unittest.main()
