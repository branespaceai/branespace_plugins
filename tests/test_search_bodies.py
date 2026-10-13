"""The search bodies: the six forms, their keys in order, the dates, the terms and compact JSON."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_date, check_term, classify
from tests.support import (
    MAX_BODY_BYTES,
    MAX_TERMS,
    SEARCH_KEYS,
    SEARCH_PLACEHOLDERS,
    compact,
    request,
    search_body,
)

_DAY = "2026-10-08"
# Line and paragraph separators, a non-breaking space, invisible fillers, marks and selectors,
# and control characters: each breaks or hides text that the documents call one visible line.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u202eb",
    "a\u2066b", "a\ue000b", "a\U000e0041b", "a\u034fb", "a\ufe00b", "a\U000e0100b", "a\u2800b",
    "a\U0001d159b", "a\ufe0fb", "a\x07b", "a\tb", "a\nb", "a\rb", "a\x00b", "a\x7fb", "a\x1bb",
)


def _search(raw: str) -> str:
    return check_body("SEARCH", raw)


class AcceptedSearchTests(unittest.TestCase):
    def test_the_six_forms_are_accepted(self) -> None:
        self.assertEqual(
            [tuple(json.loads(line.replace("UID", "1"))) for line in SEARCH_PLACEHOLDERS],
            list(SEARCH_KEYS),
        )
        good = (
            search_body(since=_DAY),
            search_body(since="2026-09-01", before="2026-10-01"),
            search_body(since="2026-09-01", **{"from": "maya@example.com"}),
            search_body(since="2026-09-01", to="sales@example.org"),
            search_body(since=_DAY, subject="Rollout notes"),
            search_body(since=_DAY, text="invoice 4711"),
            search_body(since="2024-02-29", before="2024-03-01"),
            search_body(since=_DAY, **{"from": "Maya Lin"}),
            search_body(since=_DAY, subject="Re: \"Q3\" plan & budget (v2) \u2013 caf\u00e9"),
            search_body(since=_DAY, subject="Launch \U0001f680 and \u2764\ufe0f"),
            search_body(since=_DAY, text="a\\b and a/b"),
            search_body(since=_DAY, **{"from": "f" * MAX_TERMS["from"]}),
            search_body(since=_DAY, to="t" * MAX_TERMS["to"]),
            search_body(since=_DAY, subject="s" * MAX_TERMS["subject"]),
            search_body(since=_DAY, text="x" * MAX_TERMS["text"]),
            *SEARCH_PLACEHOLDERS,
            "SEARCH_BODY",
        )
        for raw in good:
            self.assertEqual(_search(raw), "SEARCH", raw)
            self.assertEqual(classify(request("SEARCH", body=raw)), "SEARCH")
        # ASCII-escaped JSON is the same compact body.
        escaped = json.dumps({"since": _DAY, "subject": "Caf\u00e9"}, separators=(",", ":"))
        self.assertIn("\\u00e9", escaped)
        self.assertEqual(_search(escaped), "SEARCH")

    def test_full_terms_fit_one_argument(self) -> None:
        # Even written as \u escapes, the longest term fits 8,192 bytes.
        widest = json.dumps({"since": _DAY, "text": "\u00e9" * MAX_TERMS["text"]},
                            separators=(",", ":"))
        self.assertLessEqual(len(widest.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(_search(widest), "SEARCH")


class RejectedSearchTests(unittest.TestCase):
    def test_keys_outside_the_forms_are_rejected(self) -> None:
        good = {"since": _DAY, "subject": "Rollout notes"}
        bad = (
            compact({}),
            compact({"subject": "Rollout notes"}),
            compact({"before": _DAY}),
            compact({"subject": "Rollout notes", "since": _DAY}),
            compact({"before": "2026-10-09", "since": _DAY}),
            compact({**good, "from": "maya@example.com"}),
            compact({"since": _DAY, "from": "maya@example.com", "to": "sam@example.org"}),
            compact({"since": _DAY, "before": "2026-10-09", "text": "x"}),
            *(compact({"since": _DAY, key: value}) for key, value in (
                ("flags", ["\\Seen"]), ("uid", "1:100"), ("header", "X-Spam:yes"),
                ("body", "x"), ("cc", "x"), ("larger", 0), ("smaller", 100), ("bcc", "x"),
                ("unseen", True), ("folder", "INBOX"), ("page", 2), ("sort", "-uid"),
                ("Since", _DAY), ("FROM", "x"),
            )),
            '{"since":"2026-10-08","subject":"a","subject":"b"}',
            '{"since": "2026-10-08"}',
            ' {"since":"2026-10-08"}',
            '{"since":"2026-10-08"}\n',
            '[{"since":"2026-10-08"}]',
            '{"since":NaN}',
            '{"since":"2026-10-08"',
            "{}",
            "",
            "SEND_BODY",
            "REPLY_BODY",
            "BODY",
            '{"since":"DATE","subject":"SUBJECT"}',
            '{"since":"DATE","before":"DATE","text":"TERM"}',
        )
        for raw in bad:
            with self.assertRaises(AssertionError, msg=raw):
                _search(raw)

    def test_dates_outside_the_rule_are_rejected(self) -> None:
        for value in ("2026-02-30", "2026-13-01", "2026-1-8", "20261008", "2026/10/08",
                      "2026-10-08T00:00:00", "2026-10-08Z", " 2026-10-08", "2026-10-08 ",
                      "08-10-2026", "2026-\u0661\u0660-08", "", None, 20261008,
                      ["2026-10-08"]):
            with self.assertRaises(AssertionError, msg=value):
                _search(compact({"since": value}))
        # A placeholder line is accepted only whole: a real term never comes with DATE.
        for raw in ('{"since":"DATE","subject":"Rollout notes"}',
                    '{"since":"2026-10-08","before":"DATE"}'):
            with self.assertRaises(AssertionError, msg=raw):
                _search(raw)
        # before is later than since: never the same day, never earlier.
        for since, before in (("2026-10-08", "2026-10-08"), ("2026-10-09", "2026-10-08"),
                              ("2026-10-08", "2026-02-30")):
            with self.assertRaises(AssertionError, msg=(since, before)):
                _search(search_body(since=since, before=before))
        check_date("2026-10-08")
        with self.assertRaisesRegex(AssertionError, "real day"):
            check_date("2026-02-29")

    def test_terms_outside_the_rule_are_rejected(self) -> None:
        for key, limit in MAX_TERMS.items():
            bad = ("", " ", "x" * (limit + 1), " lead", "trail ", "two\nlines", None, 5,
                   ["x"], {"x": 1}, True, *_INVISIBLE)
            for value in bad:
                with self.assertRaises(AssertionError, msg=(key, value)):
                    _search(compact({"since": _DAY, key: value}))
                with self.assertRaises(AssertionError, msg=(key, value)):
                    check_term(value, key)
            check_term("x" * limit, key)
        # The address terms keep the API's 320; the others its 1,024.
        self.assertEqual(MAX_TERMS, {"from": 320, "to": 320, "subject": 1024, "text": 1024})

    def test_emoji_keep_their_selector_only_after_a_symbol(self) -> None:
        for text in ("Who sent the \u2764\ufe0f card?", "\u00a9\ufe0f 2026"):
            _search(search_body(since=_DAY, subject=text))
        for text in ("Who\ufe0f sent it", "\u00e9\ufe0f", "x\u2800\ufe0f"):
            with self.assertRaises(AssertionError, msg=text):
                _search(search_body(since=_DAY, subject=text))

    def test_each_layer_refuses_on_its_own(self) -> None:
        layers = (
            ('{"since":"2026-10-08","since":"2026-10-09"}', "repeats a key"),
            ('{"since": "2026-10-08"}', "compact"),
            (compact({"since": _DAY, "uid": "1:*"}), "six forms"),
            (compact({"since": "2026-10-8"}), "YYYY-MM-DD"),
            (compact({"since": "2026-02-30"}), "real day"),
            (search_body(since=_DAY, before=_DAY), "before is later"),
            (search_body(since=_DAY, subject="a\u200bb"), "control or invisible"),
            (search_body(since=_DAY, subject=" a"), "starts or ends"),
            (search_body(since=_DAY, subject="s" * 1025), "1 to 1024"),
            (search_body(since=_DAY, to="t" * 321), "1 to 320"),
            ("SEND_BODY", "does not belong"),
            ('{"since":"2026-10-08"', "not JSON"),
            ("[]", "JSON object"),
        )
        for raw, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=raw):
                _search(raw)


if __name__ == "__main__":
    unittest.main()
