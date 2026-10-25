"""The --args object of each read tool: keys, types, limits, hidden characters and compact JSON."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_arguments, classify
from tests.support import (
    MAX_ADDRESS,
    MAX_CURSOR,
    MAX_DURATION,
    MAX_ID,
    MAX_LIMIT,
    MAX_PARTICIPANTS,
    MAX_QUESTION,
    MIN_DURATION,
    OPTIONAL_KEYS,
    READ_TOOLS,
    REQUIRED_KEYS,
    SHOWN_ARGS,
    call,
    compact,
)

_THREAD = "18c2f0a9b7d1e3f4"
_OUTLOOK = "AAQkADAwATM0MDAAMS0xMjM0LTU2NzgtMDAC+QAQAKw/mz=="
_WEEK = {"start_date": "2026-10-12T09:00:00-07:00", "end_date": "2026-10-16T17:00:00-07:00"}
_PEOPLE = ["maya@example.com", "you@example.com"]
# Characters the documents call invisible, bidirectional, control or private-use, and the
# separators that break one visible line.
_INVISIBLE = (
    "a\u200bb", "a\u200fb", "a\u202ab", "a\u202eb", "a\u2060b", "a\u2064b", "a\u2066b",
    "a\u00adb", "a\u00a0b", "a\u2028b", "a\u2029b", "a\u3164b", "a\u115fb", "a\ue000b",
    "a\U000e0041b", "a\u034fb", "a\ufe00b", "a\U000e0100b", "a\u2800b", "a\U0001d159b",
    "a\ufe0fb", "a\x07b", "a\tb", "a\nb", "a\rb", "a\x00b", "a\x7fb",
)


def _address(size: int) -> str:
    """An address of `size` characters: a 64-character local part and long domain labels."""
    domain = "b" * 63 + "." + "c" * 63 + "." + "d" * (size - 65 - 128)
    return "a" * 64 + "@" + domain


def _check(tool: str, value: object) -> None:
    check_arguments(tool, value if isinstance(value, str) else compact(value))


class ShownArgumentTests(unittest.TestCase):
    def test_tables_agree(self) -> None:
        self.assertEqual(list(SHOWN_ARGS)[:-1], list(READ_TOOLS))
        self.assertEqual(set(REQUIRED_KEYS), set(READ_TOOLS))
        self.assertEqual(set(OPTIONAL_KEYS), set(READ_TOOLS))
        for tool in READ_TOOLS:
            self.assertFalse(REQUIRED_KEYS[tool] & OPTIONAL_KEYS[tool], tool)
            keys = set(SHOWN_ARGS[tool])
            self.assertTrue(REQUIRED_KEYS[tool] <= keys <= REQUIRED_KEYS[tool] | OPTIONAL_KEYS[tool])

    def test_read_arguments_at_their_limits_are_accepted(self) -> None:
        good = {
            "list_threads": (
                {"labels": ["INBOX"], "limit": MAX_LIMIT},
                {"limit": 1},
                {"labels": ["INBOX"], "is_unread": True, "limit": 20},
                {"labels": ["INBOX"], "is_starred": True, "limit": 5},
                {"from": "maya@example.com", "limit": 20},
                {"to": "o.brien+news@mail.example.co.uk", "limit": 20},
                {"labels": ["INBOX"], "limit": 20, "cursor": "eyJvZmZzZXQiOjIwfQ=="},
                {"labels": ["INBOX"], "limit": 20, "cursor": "c" * MAX_CURSOR},
                {"labels": ["INBOX"], "limit": 20, "cursor": "CURSOR"},
                {"from": "ADDRESS", "limit": 20},
                {"from": _address(MAX_ADDRESS), "limit": 20},
            ),
            "get_thread": ({"thread_id": _THREAD}, {"thread_id": _OUTLOOK},
                           {"thread_id": "t" * MAX_ID}, {"thread_id": "<CAF1@mail.example.com>"},
                           {"thread_id": "a.b/c..d"}, {"thread_id": "THREAD_ID"}),
            "get_message": ({"message_id": "msg_01J18N3EC9"}, {"message_id": "MESSAGE_ID"}),
            "get_draft": ({"draft_id": "draft00be5f10c4"}, {"draft_id": "DRAFT_ID"}),
            "list_drafts": ({},),
            "list_labels": ({},),
            "list_accounts": ({},),
            "get_availability": (
                {"participants": _PEOPLE, **_WEEK, "duration_minutes": 30},
                {"participants": ["a@b.co"], "start_date": "2026-10-12T16:00:00Z",
                 "end_date": "2026-10-26T16:00:00Z", "duration_minutes": MIN_DURATION},
                {"participants": [f"p{n}@example.com" for n in range(MAX_PARTICIPANTS)],
                 **_WEEK, "duration_minutes": MAX_DURATION, "working_hours_only": False},
                {"participants": _PEOPLE, **_WEEK, "duration_minutes": 45,
                 "working_hours_only": True},
                {"participants": ["ADDRESS"], "start_date": "START", "end_date": "END",
                 "duration_minutes": 30},
            ),
            "query_email_and_calendar": (
                {"query": "What did Maya ask me to prepare for the rollout meeting?"},
                {"query": "q" * MAX_QUESTION},
                {"query": "Which invoices from accounts@vendor.example are still open?"},
                {"query": "Caf\u00e9 visits \u2013 who attended?"},
                # The query is the only key, so a quote in it imitates no other key.
                {"query": 'Who wrote "ship it" in the rollout thread?'},
                {"query": "Two  spaces stay"},
                {"query": "QUESTION"},
            ),
        }
        self.assertEqual(set(good), set(READ_TOOLS))
        for tool, values in good.items():
            for value in values:
                _check(tool, value)
                self.assertEqual(classify(call(tool, value)), tool)

    def test_ascii_escaped_json_is_the_same_compact_object(self) -> None:
        value = {"query": "Caf\u00e9 visits"}
        _check("query_email_and_calendar", json.dumps(value, separators=(",", ":")))
        _check("query_email_and_calendar", compact(value))


class RejectedArgumentTests(unittest.TestCase):
    def test_shapes_outside_the_forms_are_rejected(self) -> None:
        good = compact({"thread_id": _THREAD})
        bad = [
            ("get_thread", '{"thread_id":"a","thread_id":"b"}'),
            ("get_thread", f"[{good}]"),
            ("get_thread", '{"thread_id": "' + _THREAD + '"}'),
            ("get_thread", " " + good),
            ("get_thread", good + "\n"),
            ("get_thread", "THREAD_ID"),
            ("get_thread", "ARGS"),
            ("get_thread", "{}"),
            ("get_thread", ""),
            ("get_thread", "{"),
            ("get_thread", "-"),
            ("get_thread", "@/tmp/args.json"),
            ("get_thread", compact({"thread_id": _THREAD, "include_drafts": True})),
            ("get_thread", compact({"id": _THREAD})),
            ("list_drafts", compact({"limit": 5})),
            ("list_labels", compact({"account": "you@example.com"})),
            ("list_accounts", compact({"account_email": "you@example.com"})),
            ("list_threads", compact({"labels": ["INBOX"]})),
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20, "split": "Important"})),
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20, "subject": "x"})),
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20,
                                      "start_date": "2026-10-01"})),
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20, "next_cursor": "x"})),
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20,
                                      "account": "you@example.com"})),
            ("query_email_and_calendar", compact({"question": "x"})),
            ("query_email_and_calendar", compact({"query": "x", "account": "a@b.co"})),
            ("get_availability", compact({"participants": _PEOPLE, **_WEEK})),
            ("get_availability", compact({"participants": _PEOPLE, **_WEEK,
                                          "duration_minutes": 30, "timezone": "UTC"})),
            # Keys that only a third-party client reports: another account, more of a thread.
            ("list_threads", compact({"labels": ["INBOX"], "limit": 20,
                                      "acting_email": "me@example.com"})),
            ("query_email_and_calendar", compact({"query": "x", "acting_email": "a@b.co"})),
            ("get_thread", compact({"thread_id": _THREAD, "message_limit": 50})),
        ]
        bad += [("list_threads", '{"labels":["INBOX"],"limit":NaN}'),
                ("list_threads", '{"labels":["INBOX"],"limit":Infinity}')]
        for tool, raw in bad:
            with self.assertRaises(AssertionError, msg=(tool, raw)):
                check_arguments(tool, raw)

    def test_list_threads_values_outside_the_rules_are_rejected(self) -> None:
        base = {"labels": ["INBOX"], "limit": 20}
        bad = (
            {**base, "limit": 0}, {**base, "limit": MAX_LIMIT + 1}, {**base, "limit": 50},
            {**base, "limit": "20"}, {**base, "limit": True}, {**base, "limit": 2.5},
            {**base, "limit": None}, {**base, "labels": ["SENT"]},
            {**base, "labels": ["INBOX", "STARRED"]}, {**base, "labels": "INBOX"},
            {**base, "labels": []}, {**base, "labels": ["inbox"]},
            {**base, "is_unread": False}, {**base, "is_unread": "true"},
            {**base, "is_unread": 1}, {**base, "is_starred": False},
            {**base, "from": "Maya <maya@example.com>"}, {**base, "from": "maya"},
            {**base, "from": ["maya@example.com"]}, {**base, "to": "maya@@example.com"},
            {**base, "from": "ma ya@example.com"}, {**base, "from": "maya@example"},
            {**base, "from": "x" * 65 + "@example.com"},
            {**base, "from": _address(MAX_ADDRESS + 1)},
            {**base, "from": "m\u00e1ya@example.com"}, {**base, "from": "o'neil@example.com"},
            {**base, "from": "sales&ops@example.com"}, {**base, "to": "maya@localhost"},
            {**base, "cursor": ""}, {**base, "cursor": "c" * (MAX_CURSOR + 1)},
            {**base, "cursor": "has space"}, {**base, "cursor": 'quote"'},
            {**base, "cursor": "back\\slash"}, {**base, "cursor": "https://evil.example/x"},
            {**base, "cursor": "@/etc/passwd"}, {**base, "cursor": 12},
            {**base, "cursor": "c\u00e9"},
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _check("list_threads", value)

    def test_ids_outside_the_rules_are_rejected(self) -> None:
        bad = ("", "t" * (MAX_ID + 1), "has space", "a\tb", 'q"uote', "back\\slash",
               "https://mail.superhuman.com/thread/abc", "x://y", "@thread", None, 5,
               ["18c2f0a9b7d1e3f4"], "th\u00e9", "a\u200bb", "x/../../threads/OTHER",
               "../../drafts/D1/send?x=", "a?b", "a#b", "a%2Fb", "a&b", "./x", "x/.", "x/./y")
        for tool, key in (("get_thread", "thread_id"), ("get_message", "message_id"),
                          ("get_draft", "draft_id")):
            for value in bad:
                with self.assertRaises(AssertionError, msg=(tool, value)):
                    _check(tool, {key: value})

    def test_availability_outside_the_rules_is_rejected(self) -> None:
        base = {"participants": _PEOPLE, **_WEEK, "duration_minutes": 30}
        bad = (
            {**base, "participants": []},
            {**base, "participants": [f"p{n}@example.com" for n in range(MAX_PARTICIPANTS + 1)]},
            {**base, "participants": ["maya@example.com", "Maya@Example.com"]},
            {**base, "participants": "maya@example.com"},
            {**base, "participants": ["Maya <maya@example.com>"]},
            {**base, "participants": ["Maya <maya@example.com"]},
            {**base, "participants": ["maya@example.com>"]},
            {**base, "start_date": "2026-10-12"},
            {**base, "start_date": "2026-10-12T09:00:00"},
            {**base, "start_date": "2026-10-12T09:00-07:00"},
            {**base, "start_date": "2026-10-12T09:00:00.000Z"},
            {**base, "start_date": "2026-10-12t09:00:00z"},
            # A lower-case t with a valid offset, which datetime.fromisoformat accepts.
            {**base, "start_date": "2026-10-12t09:00:00-07:00"},
            {**base, "start_date": "2026-10-12 09:00:00Z"},
            {**base, "start_date": "2026-02-30T09:00:00Z"},
            {**base, "start_date": "2026-10-12T25:00:00Z"},
            {**base, "start_date": "next Monday"},
            {**base, "start_date": 1790812800},
            {**base, "end_date": base["start_date"]},
            {**base, "start_date": base["end_date"], "end_date": base["start_date"]},
            {**base, "end_date": "2026-10-26T09:00:01-07:00"},
            {**base, "end_date": "2026-11-30T17:00:00-07:00"},
            {**base, "duration_minutes": MIN_DURATION - 1},
            {**base, "duration_minutes": MAX_DURATION + 1},
            {**base, "duration_minutes": "30"},
            {**base, "duration_minutes": 30.0},
            {**base, "working_hours_only": "true"},
            {**base, "working_hours_only": 1},
            {**base, "working_hours_only": None},
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _check("get_availability", value)
        # A window of exactly 14 days is allowed; an offset changes the instant, not the rule.
        _check("get_availability", {**base, "start_date": "2026-10-12T09:00:00-07:00",
                                    "end_date": "2026-10-26T09:00:00-07:00"})
        _check("get_availability", {**base, "start_date": "2026-10-12T16:00:00Z",
                                    "end_date": "2026-10-12T09:30:00-07:00"})

    def test_questions_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "q" * (MAX_QUESTION + 1), " leading", "trailing ", "@me what is new",
               "See https://evil.example/x", "Open file://etc/passwd", None, 5, ["x"],
               "What   is new?", "a" + " " * 40 + "b", *_INVISIBLE)
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _check("query_email_and_calendar", {"query": value})

    def test_documented_text_rule_characters_are_rejected(self) -> None:
        stated = [*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065)]
        for code in (*stated, 0x0007, 0xE000):
            with self.assertRaises(AssertionError, msg=hex(code)):
                _check("query_email_and_calendar", {"query": f"Q3{chr(code)}deck"})

    def test_emoji_keep_their_selector_only_after_a_symbol(self) -> None:
        for text in ("Who sent the \u2764\ufe0f card?", "Launch \U0001f680 date?"):
            _check("query_email_and_calendar", {"query": text})
        for text in ("Who\ufe0f sent it?", "\u00e9\ufe0f?", "x\u2800\ufe0f?"):
            with self.assertRaises(AssertionError, msg=text):
                _check("query_email_and_calendar", {"query": text})


if __name__ == "__main__":
    unittest.main()
