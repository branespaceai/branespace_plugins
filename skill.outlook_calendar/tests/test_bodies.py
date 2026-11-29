"""An "add event" body holds exactly the agreed details, readable in the review and the dialog.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so every quote of the JSON body shows as `\\"`. Texts hold no ASCII double
quote, which JSON would have to escape, and no two quotation marks of any kind with only spaces
between them: typographic quotes show without a backslash, so such a pair could look like the
end of the body and the start of another argument. The documents never offer typographic quotes
as the fix.
"""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_text, classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    CONFIG_INDEX,
    EVENT_TEMPLATE,
    EVENTS_URL,
    MAX_BODY_BYTES,
    MAX_NOTE,
    MAX_PLACE,
    MAX_SUBJECT,
    PREFIX,
    QUOTE_MARKS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    quote_pair,
    read_text,
)

ZONE = "Europe/Prague"
_WRITE = (
    "/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], "/Users/alice/.config/brane-outlook-calendar/write.curl",
    "-H", f'Prefer: outlook.timezone="{ZONE}"',
)
_UUID = "3f2b8c1e-9d4a-4f6b-8e2c-7a1d5b9c0e4f"
# Pairs that can look like an argument boundary: single, typographic, mixed and look-alike quotes,
# two spaces, a no-break or ideographic space, a line separator, which the dialog does not escape,
# and an invisible character beside the space.
_PAIRS = (
    "' '",
    "'  '",
    "\u201d \u201c",
    "\u201c \u201d",
    "\u2019 \u2018",
    "\uff02 \uff02",
    "\u2033 \u2033",
    "\u02ba \u02ba",
    "\u05f4 \u05f4",
    "\u3003 \u3003",
    "\u00bb \u00ab",
    "'\u00a0'",
    "'\u3000'",
    "'\u2028'",
    "' \u200b '",
    "'\u200b '",
)
# Quotes that cannot look like a boundary: quotes around words, an empty pair, two quotes with
# nothing between them, a lone quote between spaces, and backticks, which are not quotation marks.
_ORDINARY = (
    "It's 'fine', isn't it?",
    "\u201cQ3\u201d review",
    "rock 'n' roll",
    "a ' b",
    "''a''b",
    "`a` `b`",
)
# The remedy of the curl skills' JSON-body rule. It would make a pair look more real, so no
# document of this skill offers it.
_WRONG_FIX = (
    "suggest typographic quotes",
    "typographic quotes instead",
    "typographic or single quotes instead",
    "use typographic",
)


def event(subject: str = "Dentist", start: str = "2026-12-08T09:30:00",
          end: str = "2026-12-08T10:15:00", place: str | None = None, note: str | None = None,
          zone: str = ZONE, transaction: str = _UUID) -> str:
    body: dict[str, object] = {
        "subject": subject,
        "start": {"dateTime": start, "timeZone": zone},
        "end": {"dateTime": end, "timeZone": zone},
    }
    if place is not None:
        body["location"] = {"displayName": place}
    if note is not None:
        body["body"] = {"contentType": "text", "content": note}
    body["transactionId"] = transaction
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"))


def _real(body: str) -> None:
    check_body(body, ZONE, placeholder=False)


class BodyTests(unittest.TestCase):
    def test_documented_forms_are_accepted(self) -> None:
        check_body(EVENT_TEMPLATE, "ZONE", placeholder=True)
        for body in (
            event(),
            event(place="Clinic, Main Street 12"),
            event(note="Bring the insurance card.\nArrive ten minutes early."),
            event(place="Room 4", note="Agenda:\n\n- budget\n- hiring"),
            event(subject="Sch\u016fzka s \u00fa\u010detn\u00ed", place="Kancel\u00e1\u0159"),
            event(start="2026-12-08T22:00:00", end="2026-12-09T22:00:00"),
            event(start="2026-12-08T09:30:00", end="2026-12-08T09:31:00"),
            event(subject="x" * MAX_SUBJECT, place="y" * MAX_PLACE, note="z" * MAX_NOTE),
        ):
            _real(body)
            self.assertEqual(classify(_WRITE + ("--json", body, EVENTS_URL)), "add event")
        check_body(event(zone="UTC"), "UTC", placeholder=False)

    def test_the_byte_limit_holds_within_the_character_limits(self) -> None:
        # Three bytes a character: every text within its limit, the body over 4,000 bytes.
        self.assertEqual(MAX_BODY_BYTES, 4000)
        wide = "\u65e5"
        too_long = event(subject=wide * MAX_SUBJECT, place=wide * MAX_PLACE, note=wide * MAX_NOTE)
        self.assertGreater(len(too_long.encode("utf-8")), MAX_BODY_BYTES)
        with self.assertRaisesRegex(AssertionError, "over 4000 bytes"):
            _real(too_long)
        _real(event(subject=wide * MAX_SUBJECT, place=wide * MAX_PLACE, note=wide * 700))

    def test_keys_order_and_values_are_exact(self) -> None:
        good = json.loads(event(place="Room 4", note="Hi"))

        def variant(**changes: object) -> str:
            body = dict(good) | changes
            return json.dumps(body, ensure_ascii=False, separators=(",", ":"))

        bad = (
            variant(attendees=[{"emailAddress": {"address": "alice@example.com"}, "type": "required"}]),
            variant(isOnlineMeeting=True),
            variant(isAllDay=True),
            variant(recurrence=None),
            variant(isReminderOn=False),
            variant(showAs="free"),
            json.dumps({"start": good["start"], "subject": "Dentist", "end": good["end"],
                        "transactionId": _UUID}, separators=(",", ":")),
            json.dumps({k: good[k] for k in ("subject", "start", "end")}, separators=(",", ":")),
            event().replace(",", ", "),
            event().replace('"Dentist"', '"Dentist","subject":"Other"'),
            event().replace("Dentist", "Dentist\\u0021"),
            event(note="x").replace('"contentType":"text"', '"contentType":"html"'),
            event(place="x").replace('{"displayName":"x"}', '{"displayName":"x","address":{}}'),
            event().replace('{"dateTime":"2026-12-08T09:30:00","timeZone":"Europe/Prague"}',
                            '{"timeZone":"Europe/Prague","dateTime":"2026-12-08T09:30:00"}'),
            event(start="2026-12-08T09:30:00+01:00"),
            event(start="2026-12-08T09:30"),
            event(start="2026-12-08T09:30:00.000"),
            event(start="2026-12-08"),
            event(start="2026-12-08T10:15:00", end="2026-12-08T10:15:00"),
            event(start="2026-12-08T10:15:00", end="2026-12-08T09:30:00"),
            event(start="2026-12-08T09:00:00", end="2026-12-09T09:00:01"),
            event(zone="UTC"),
            event(transaction=_UUID.upper()),
            event(transaction="branespace-1"),
            event(transaction=_UUID + "0"),
            event().replace("Dentist", "SUBJECT"),
            event(start="START"),
            event(transaction="TRANSACTION_ID"),
            "EVENT",
            "@/Users/alice/event.json",
            '{"subject":"x"}',
            "[]",
            "{",
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body[:80]):
                _real(body)

    def test_text_rules(self) -> None:
        bad = {
            "": "SUBJECT",
            "x" * (MAX_SUBJECT + 1): "SUBJECT",
            " Dentist": "SUBJECT",
            "Dentist ": "SUBJECT",
            "Dentist\n": "NOTE",
            'Say "hi"': "SUBJECT",
            "C:\\new": "PLACE",
            "two\nlines": "SUBJECT",
            "tab\there": "PLACE",
            "zero\u200bwidth": "SUBJECT",
            "bidi \u202eexe.pdf": "SUBJECT",
            "no\u00a0break": "SUBJECT",
            "line\u2028separator": "NOTE",
            "three   spaces": "SUBJECT",
            "a\n\n\nb": "NOTE",
            "x" * (MAX_NOTE + 1): "NOTE",
        }
        limits = {"SUBJECT": MAX_SUBJECT, "PLACE": MAX_PLACE, "NOTE": MAX_NOTE}
        for text, name in bad.items():
            with self.assertRaises(AssertionError, msg=(text[:40], name)):
                check_text(text, name, limits[name], placeholder=False, lines=name == "NOTE")
        for text, name in {
            "two  spaces": "SUBJECT",
            "a\n\nb": "NOTE",
            "\u010cesk\u00e1 po\u0161ta": "PLACE",
        }.items():
            check_text(text, name, limits[name], placeholder=False, lines=name == "NOTE")


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"x{pair}-K x"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        # A line break or a tab between two quotes shows as `\n` or `\t` in the dialog.
        for text in (*_ORDINARY, "'a'\n'b'", "'a'\t'b'"):
            self.assertIsNone(quote_pair(text), ascii(text))

    def test_a_pair_anywhere_in_a_body_is_rejected(self) -> None:
        for pair in _PAIRS:
            value = f"x{pair}-K y"
            for body in (event(subject=value), event(place=value), event(note=f"a\n{value}\nb")):
                with self.assertRaises(AssertionError, msg=ascii(body)):
                    _real(body)

    def test_ordinary_quotes_in_a_body_are_accepted(self) -> None:
        for text in _ORDINARY:
            _real(event(subject=text))
            _real(event(note=text))
        _real(event(note="'a'\n'b'"))

    def test_the_documented_examples_are_pairs(self) -> None:
        # Each example the documents give is a pair by the tests' measure.
        examples = {
            SKILL_MD: ("`' '`",),
            COMMANDS_MD: ("`' '`",),
            SAFETY_MD: ("`' '`",),
            README_MD: ("`' '`",),
            AGENTS_MD: ("`' '`",),
        }
        for path, spans in examples.items():
            text = read_text(path)
            for span in spans:
                self.assertIn(span, text, path.name)
                self.assertIsNotNone(quote_pair(span.strip("`")), span)
        self.assertIsNone(quote_pair("`'word'`"))

    def test_typographic_quotes_are_never_offered_as_the_fix(self) -> None:
        documents = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)
        for path in documents:
            text = normalized(read_text(path)).lower()
            for wrong in _WRONG_FIX:
                self.assertNotIn(wrong, text, path.name)
        sibling = (
            "If the user's text has one, Suggest Typographic Quotes, such as U+201C and U+201D, "
            "or single quotes instead, and say so in the review."
        )
        self.assertTrue([wrong for wrong in _WRONG_FIX if wrong in sibling.lower()])


if __name__ == "__main__":
    unittest.main()
