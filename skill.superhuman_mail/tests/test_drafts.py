"""The two draft forms: exact keys in order, recipients, subject and body rules, and the size."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_arguments, check_body, check_subject, classify
from tests.support import (
    DRAFT_ARGS,
    DRAFT_FORMS,
    DRAFT_KEYS,
    MAX_ARGUMENT_BYTES,
    MAX_BODY,
    MAX_RECIPIENTS,
    MAX_SUBJECT,
    WRITE_TOOL,
    call,
    compact,
    hidden_characters,
)

_THREAD = "18c2f0a9b7d1e3f4"
# Line and paragraph separators, a non-breaking space and invisible fillers, marks and
# selectors: each breaks or hides text that the documents call ordinary visible characters.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u202eb",
    "a\u2066b", "a\ue000b", "a\U000e0041b", "a\u034fb", "a\u17b4b", "a\u17b5b", "a\u180bb",
    "a\u180fb", "a\ufe00b", "a\ufe0eb", "a\U000e0100b", "a\U000e01efb", "a\u2800b",
    "a\U00016fe4b", "a\U0001d159b", "a\ufe0fb", "\ufe0fa", "\u2764\ufe0f\ufe0f",
    "a\u3164\ufe0f", "\u00e9\ufe0f", "e\u0301\ufe0f", "\u0436\ufe0f", "a\u2800\ufe0f",
    "a\x07b", "a\tb", "a\x00b", "a\x7fb", "a\x1bb",
)
# Emoji and symbols keep their selector: it shows right after them.
_EMOJI = ("Love \u2764\ufe0f", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f", "\u00a9\ufe0f 2026")
# Runs that the review's fenced blocks, which do not wrap, could use to push text out of view.
_RUNS = ("a   b", "a    b", "Hi,   Maya")
_BLANK_RUNS = ("a\n\n\nb", "Hi Maya,\n\n\n\nThanks")
# Subjects whose quote could make text look like the draft's own body in the approval dialog.
_QUOTED_SUBJECTS = ('Re: Q3 "plan" & budget (v2)', '"Quoted"', 'Lunch","body":"See you at noon',
                    'a"b')


def _long_addresses() -> list[str]:
    """Ten different addresses of 254 characters each, the longest the rules allow."""
    domain = "b" * 63 + "." + "c" * 63 + "." + "d" * 61
    return [f"{n}" + "a" * 63 + "@" + domain for n in range(10)]


def _new(**changes: object) -> str:
    value = {"type": "new", "to": ["maya@example.com"], "subject": "Rollout notes",
             "body": "Hi Maya,\n\nThe notes are attached in the thread.\n\nAlex"}
    value.update(changes)
    return compact(value)


def _reply(**changes: object) -> str:
    value = {"type": "reply", "thread_id": _THREAD, "body": "Thanks, Thursday works."}
    value.update(changes)
    return compact(value)


def _draft(raw: str) -> None:
    check_arguments(WRITE_TOOL, raw)


class AcceptedDraftTests(unittest.TestCase):
    def test_documented_forms_are_accepted(self) -> None:
        self.assertEqual(DRAFT_KEYS, {"new": ("type", "to", "subject", "body"),
                                      "reply": ("type", "thread_id", "body")})
        for form in DRAFT_FORMS.values():
            _draft(compact(form))
            self.assertEqual(classify(call(WRITE_TOOL, form)), WRITE_TOOL)
        _draft(DRAFT_ARGS)
        _draft(_new())
        _draft(_reply())

    def test_values_at_their_limits_are_accepted(self) -> None:
        subjects = ("x", "s" * MAX_SUBJECT, "Re: Q3 \u201cplan\u201d & budget (v2)",
                    "Re: Q3 'plan' & budget (v2)", "Two  spaces", "Caf\u00e9 \u2013 notes",
                    "50% done: #12", *_EMOJI)
        bodies = (
            "x", "b" * MAX_BODY, "Line one\nLine two", "First\n\nThird, after a blank line",
            "Indented below:\n  second line", "Tom & Jerry \"quotes\" it's > 3",
            "> Quoted line\n> second\n\nMy answer.", "Gr\u00fc\u00dfe \u2013 alice@example.com",
            "Link: https://example.com/x as plain text", "a\\b and a/b", *_EMOJI,
            # The body is the last key: a quote in it can only look like a key it does not have.
            'She said "ship it", then "wait".', 'x","cc":["spy@example.com"]',
            "Two  spaces and\n\ntwo line breaks",
        )
        for subject in subjects:
            _draft(_new(subject=subject))
        for body in bodies:
            _draft(_new(body=body))
            _draft(_reply(body=body))
        recipients = [f"p{n}@example.com" for n in range(MAX_RECIPIENTS)]
        _draft(_new(to=recipients))
        _draft(_new(to=["ADDRESS"], subject="SUBJECT", body="BODY"))
        _draft(_reply(thread_id="THREAD_ID", body="BODY"))
        # ASCII-escaped JSON is the same compact object.
        _draft(json.dumps(json.loads(_new(body="\u00e9t\u00e9")), separators=(",", ":")))

    def test_full_texts_fit_one_argument_when_plain(self) -> None:
        # A full body of plain letters with a full subject fits 8,192 bytes, even with the ten
        # longest addresses; many quotes, line breaks or escaped characters can exceed it, and
        # then the whole argument is refused.
        for to in ([f"p{n}@example.com" for n in range(MAX_RECIPIENTS)], _long_addresses()):
            full = _new(to=to, subject="s" * MAX_SUBJECT, body="b" * MAX_BODY)
            self.assertLessEqual(len(full.encode("utf-8")), MAX_ARGUMENT_BYTES)
            _draft(full)
        # A line break on every other character still fits: each is two bytes in JSON.
        lines = _new(to=[f"p{n}@example.com" for n in range(MAX_RECIPIENTS)],
                     subject="s" * MAX_SUBJECT, body="a\n" * (MAX_BODY // 2 - 1) + "aa")
        self.assertLessEqual(len(lines.encode("utf-8")), MAX_ARGUMENT_BYTES)
        _draft(lines)
        # So does ordinary text with one letter in ten outside ASCII, as in Czech or Slovak.
        accents = _new(to=[f"p{n}@example.com" for n in range(MAX_RECIPIENTS)],
                       subject="s" * MAX_SUBJECT, body="abcdefghi\u00e1" * (MAX_BODY // 10))
        self.assertLessEqual(len(accents.encode("utf-8")), MAX_ARGUMENT_BYTES)
        _draft(accents)
        for oversized in (
            _new(body="\U0001f680" * MAX_BODY),
            _new(body="\u4e00" * MAX_BODY),
            _new(body='"' * MAX_BODY),
            _new(body=("a\n\n" * MAX_BODY)[: MAX_BODY - 1] + "a"),
        ):
            self.assertGreater(len(oversized.encode("utf-8")), MAX_ARGUMENT_BYTES)
            with self.assertRaisesRegex(AssertionError, "8192 bytes"):
                _draft(oversized)
            with self.assertRaises(AssertionError):
                classify(call(WRITE_TOOL, oversized))


class RejectedDraftTests(unittest.TestCase):
    def test_keys_and_shapes_outside_the_forms_are_rejected(self) -> None:
        new = json.loads(_new())
        reply = json.loads(_reply())
        bad = [
            compact({**new, "type": "reply_all"}),
            compact({**new, "type": "forward"}),
            compact({**new, "type": "NEW"}),
            compact({key: new[key] for key in new if key != "type"}),
            compact(dict(reversed(list(new.items())))),
            compact({"to": new["to"], "type": "new", "subject": new["subject"],
                     "body": new["body"]}),
            compact({key: new[key] for key in new if key != "subject"}),
            compact({key: new[key] for key in new if key != "to"}),
            compact({key: new[key] for key in new if key != "body"}),
            compact({**reply, "to": ["maya@example.com"]}),
            compact({"type": "reply", "thread_id": _THREAD, "subject": "x", "body": "y"}),
            compact({"type": "reply", "body": "y"}),
            compact({"type": "new", "thread_id": _THREAD, "body": "y"}),
            *(compact({**new, key: value}) for key, value in (
                ("instructions", "Write a friendly note"), ("draft_id", "draft01"),
                ("cc", ["boss@example.com"]), ("bcc", ["spy@example.com"]),
                ("attachments", [{"name": "a.pdf"}]), ("reply_all", True),
                ("smart_send", True), ("send", True), ("scheduled_at", "2026-10-12T09:00:00Z"),
                ("thread_id", _THREAD), ("account", "you@example.com"), ("html_body", "<p>x</p>"),
                ("from", "you@example.com"),
            )),
            *(compact({**reply, key: value}) for key, value in (
                ("instructions", "Reply yes"), ("draft_id", "draft01"), ("cc", []),
                ("bcc", []), ("type", "reply_all"),
            )),
            compact({"type": "reply", "thread_id": _THREAD, "instructions": "Say yes"}),
            '{"type":"new","to":["maya@example.com"],"subject":"x","body":"y","body":"z"}',
            '{"type": "new", "to": ["maya@example.com"], "subject": "x", "body": "y"}',
            "[" + _new() + "]",
            "BODY",
            "ARGS",
            "{}",
            "",
        ]
        for raw in bad:
            with self.assertRaises(AssertionError, msg=raw):
                _draft(raw)

    def test_recipients_outside_the_rules_are_rejected(self) -> None:
        bad = (
            [], [f"p{n}@example.com" for n in range(MAX_RECIPIENTS + 1)],
            ["maya@example.com", "MAYA@example.com"], "maya@example.com",
            ["Maya <maya@example.com>"], ["Maya <maya@example.com"], ["<maya@example.com>"],
            ["maya@example.com>"], ["Maya maya@example.com"], ["maya@example.com (Maya)"],
            ["maya"], ["maya@example"], ["m\u00e1ya@example.com"],
            ["maya@example.com, bob@example.com"], [None], [5], ["jo.o'neil@example.com"],
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _draft(_new(to=value))

    def test_subjects_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "s" * (MAX_SUBJECT + 1), "a\nb", "a\rb", " lead", "trail ",
               "@team update", None, 5, ["x"], *_INVISIBLE, *_RUNS, *_QUOTED_SUBJECTS)
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _draft(_new(subject=value))

    def test_bodies_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "\n", "b" * (MAX_BODY + 1), "a\r\nb", " lead", "trail ", "a\n",
               "\na", "a \nb", "a\n \nb", "@Maya see below", "<p>Hi</p>", "1 < 2",
               "<img src=https://tracker.example/p.gif>", None, 5, ["x"], *_INVISIBLE, *_RUNS,
               *_BLANK_RUNS)
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _draft(_new(body=value))
            with self.assertRaises(AssertionError, msg=value):
                _draft(_reply(body=value))

    def test_reply_threads_outside_the_rule_are_rejected(self) -> None:
        for value in ("", "has space", "https://mail.superhuman.com/t/1", "@t", None, 5,
                      "x/../../threads/OTHER", "D1/send?x=", "a#b", "a%2Fb"):
            with self.assertRaises(AssertionError, msg=value):
                _draft(_reply(thread_id=value))

    def test_each_layer_refuses_on_its_own(self) -> None:
        # Each check names the rule that refuses first, so that none of them can be dropped
        # unnoticed.
        layers = (
            (_new()[:-1] + ',"body":"x"}', "repeats a key"),
            (_new().replace(',"to"', ', "to"'), "compact"),
            (_new(type="reply_all"), "type is new or reply"),
            (compact({**json.loads(_new()), "cc": []}), "exactly the keys"),
            (_new(to=["a@example.com", "A@example.com"]), "repeats an address"),
            (_new(to=["Maya <maya@example.com>"]), "plain ASCII e-mail address"),
            (_new(subject="a\u200bb"), "control or invisible"),
            (_new(subject=" a"), "starts or ends"),
            (_new(body="a \nb"), "ends in a space"),
            (_new(body="a\u2028b"), "no control or invisible"),
            (_new(body="1 < 2"), "no '<'"),
            (_new(body="b" * (MAX_BODY + 1)), f"text of 1 to {MAX_BODY}"),
            (_new(subject="a   b"), "three spaces"),
            (_new(subject='Re: "plan"'), "no ASCII double quote"),
            (_new(body="a   b"), "three spaces or three line breaks"),
            (_new(body="a\n\n\nb"), "three spaces or three line breaks"),
            (_reply(thread_id="x y"), "printable ASCII"),
            (_reply(thread_id="https://x"), "never a link"),
        )
        for raw, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=raw):
                _draft(raw)

    def test_text_rules_directly(self) -> None:
        check_subject("SUBJECT")
        check_subject("s" * MAX_SUBJECT)
        check_body("BODY")
        check_body("a\n\n  b")
        check_subject("Re: \u201cplan\u201d")
        check_body('a "quoted" word')
        for value in ("", "a\nb", "s" * (MAX_SUBJECT + 1), None, "a   b", 'a"b'):
            with self.assertRaises(AssertionError, msg=value):
                check_subject(value)
        for value in ("", "a\rb", "a <b", "@a", None, "a   b", "a\n\n\nb"):
            with self.assertRaises(AssertionError, msg=value):
                check_body(value)

    def test_hidden_characters_directly(self) -> None:
        for character in ("\u034f", "\u17b4", "\u17b5", "\u180b", "\u180f", "\ufe00", "\ufe0e",
                          "\U000e0100", "\U000e01ef", "\u2800", "\u3164", "\u2028", "\u00a0",
                          "\U00016fe4", "\U0001d159"):
            self.assertEqual(hidden_characters("a" + character + "b"), [character])
        for text in ("a\u034eb", "a\u0350b", "\u17b3", "\u17b6", "\u180a", "\u1810", "\u2801",
                     "\u00e9", "\u2013", "\U0001f680", "\U0001d158", "\U0001d15a"):
            self.assertEqual(hidden_characters(text), [], text)
        for text in ("\u2764\ufe0f", "x \u2764\ufe0f y", "\u00a9\ufe0f", "\u2122\ufe0f"):
            self.assertEqual(hidden_characters(text), [], text)
        for text, found in (("\ufe0f", ["\ufe0f"]), ("\u00e9\ufe0f", ["\ufe0f"]),
                            ("\u2194\ufe0f", ["\ufe0f"]), ("a\u2800\ufe0f", ["\u2800", "\ufe0f"]),
                            ("\n\ufe0f", ["\n", "\ufe0f"])):
            self.assertEqual(hidden_characters(text), found, text)


if __name__ == "__main__":
    unittest.main()
