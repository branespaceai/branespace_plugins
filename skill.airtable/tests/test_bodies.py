"""The body of both writes: one compact JSON object whose values cannot change the request."""

from __future__ import annotations

import json
import re
import unittest

from tests.policy import check_body, classify
from tests.support import (
    BODY_KEYS,
    COMMANDS_MD,
    MAX_BODY_BYTES,
    MAX_BODY_FIELDS,
    MAX_CHOICES,
    MAX_LINE,
    MAX_LONG_TEXT,
    SKILL_MD,
    WRITES,
    body,
    normalized,
    read_text,
    requests_in,
    section,
)

F = ("fld1VnoyuotSTyxW1", "fldK2mPq7RtX9vB4a", "fldN5tLw8QzY3cD6e", "fldR7hJk4VsM2pF9b",
     "fldT3gB8nWx5Lq1Zc", "fldA1bC2dE3fG4hI5", "fldJ6kL7mN8oP9qR0", "fldS1tU2vW3xY4zA5",
     "fldB6cD7eF8gH9iJ0", "fldK1lM2nO3pQ4rS5", "fldT6uV7wX8yZ9aB0")
# The field types that SKILL.md lets a write set, in its order.
WRITABLE_TYPES = (
    "singleLineText", "email", "url", "phoneNumber", "multilineText", "number", "currency",
    "percent", "rating", "checkbox", "date", "dateTime", "singleSelect", "multipleSelects",
)
GOOD_VALUES = (
    "Maple Court 12", "alice@example.com", "https://example.com/a?b=c", "+1 555 0100",
    "Bright kitchen, small balcony.\nNo parking.", "Two lines\n\nwith a gap", 1850, -2.5,
    0.125, 0, 123456789012345, True, False, "2026-12-11", "2026-12-11T16:00:00.000Z",
    "Shortlist", ["Garden", "Garage"], [], "Caf\u00e9 \u6771\u4eac", "\u2764\ufe0f ok",
    "it's \u201cquoted\u201d", "a\\b", "{not a field}", "x" * MAX_LINE, "y" * MAX_LONG_TEXT,
    ["c" + str(n) for n in range(MAX_CHOICES)],
)
BAD_VALUES = (
    "", " ", " lead", "trail ", "line \nbreak", "\nlead", "trail\n", 'say "hi"', "a   b",
    "a\n\n\nb", "tab\tx", "cr\rx", "zero\u200bwidth", "\u202eevil", "x\u00a0y", "\ufe0fx",
    "a\ufe0f", "\u3164", "\u2800", "\U000e0041", "z" * (MAX_LONG_TEXT + 1),
    1234567890123456, 1e300, {"id": "usrL2PNC5o3H4lBEi"}, [{"url": "https://example.com"}],
    ["a", "a"], ["c" + str(n) for n in range(MAX_CHOICES + 1)], ["two\nlines"], [1], [None],
    [["nested"]],
)


class DocumentedBodyTests(unittest.TestCase):
    def test_documented_bodies_pass(self) -> None:
        bodies = []
        for item in requests_in(COMMANDS_MD):
            arguments = item["arguments"]
            if classify(arguments) in WRITES:
                bodies.append(arguments[arguments.index("--json") + 1])
        self.assertEqual(len(bodies), 5)
        for text in bodies:
            self.assertTrue(text.startswith('{"fields":{'), text)
            self.assertTrue(text.endswith(',"returnFieldsByFieldId":true}'), text)

    def test_skill_md_states_the_body_rules(self) -> None:
        rules = normalized(section(read_text(SKILL_MD), "## Request bodies"))
        for fact in ('starting with `{"fields":{`', "at most 8,192 bytes",
                     "exactly the keys `fields` and `returnFieldsByFieldId`, in that order",
                     "`fields` holds 1 to 10 FIELD_IDs of the table, each once",
                     "not as `\\u` escapes", "never holds `typecast`",
                     "one line of 1 to 200 characters", "a JSON string of 1 to 2,000 characters",
                     "at most 15 digits in all", "an array of 0 to 20 choice names",
                     "In UPDATE only, `null` empties a field", "no other type may be written",
                     "never holds the ASCII double quote", "three spaces in a row",
                     "three line breaks in a row", "never starts or ends with a space",
                     "The emoji selector U+FE0F may follow only an emoji or symbol",
                     "Never put a password, key, token or other secret in a body"):
            self.assertIn(fact, rules)
        # The types are the code spans before the colon of each item under "VALUE by the
        # field's `type`".
        items = section(read_text(SKILL_MD), "## Request bodies").split("\n  - ")[1:]
        types = [name for item in items if not item.startswith("In UPDATE only")
                 for name in re.findall(r"`([a-zA-Z]+)`", item.split(":")[0])]
        self.assertEqual(tuple(types), WRITABLE_TYPES)
        self.assertEqual((MAX_BODY_BYTES, MAX_BODY_FIELDS, MAX_LINE, MAX_LONG_TEXT, MAX_CHOICES),
                         (8192, 10, 200, 2000, 20))
        self.assertEqual(BODY_KEYS, ("fields", "returnFieldsByFieldId"))


class ValueTests(unittest.TestCase):
    def test_good_values_pass_in_both_writes(self) -> None:
        for value in GOOD_VALUES:
            for form in WRITES:
                check_body(body({F[0]: value}), form, placeholder=False)

    def test_bad_values_are_refused(self) -> None:
        for value in BAD_VALUES:
            for form in WRITES:
                with self.assertRaises(AssertionError, msg=repr(value)):
                    check_body(body({F[0]: value}), form, placeholder=False)

    def test_null_empties_a_field_only_in_an_update(self) -> None:
        check_body(body({F[0]: None}), "UPDATE", placeholder=False)
        with self.assertRaises(AssertionError):
            check_body(body({F[0]: None}), "CREATE", placeholder=False)

    def test_ten_fields_at_most_each_by_id(self) -> None:
        check_body(body({field: "x" for field in F[:10]}), "CREATE", placeholder=False)
        for fields in ({}, {field: "x" for field in F}, {"Name": "x"}, {"fld1Vnoyuot": "x"},
                       {"FIELD_ID": "x"}, {F[0].upper(): "x"}, {" " + F[0]: "x"}):
            with self.assertRaises(AssertionError, msg=repr(fields)):
                check_body(body(fields), "CREATE", placeholder=False)


class ShapeTests(unittest.TestCase):
    """Bodies that a value smuggled past the rules, or a careless Agent, would produce."""

    def refused(self, text: str, form: str = "CREATE") -> None:
        with self.assertRaises(AssertionError, msg=text):
            check_body(text, form, placeholder=False)

    def test_only_the_documented_keys_in_the_documented_order(self) -> None:
        good = body({F[0]: "Maple Court 12"})
        check_body(good, "CREATE", placeholder=False)
        for text in (
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true,"typecast":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"typecast":true,"returnFieldsByFieldId":true}',
            '{"returnFieldsByFieldId":true,"fields":{"fld1VnoyuotSTyxW1":"x"}}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"}}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":false}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":"true"}',
            '{"records":[{"fields":{"fld1VnoyuotSTyxW1":"x"}}],"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true,'
            '"performUpsert":{"fieldsToMergeOn":["fld1VnoyuotSTyxW1"]}}',
            '[{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true}]',
        ):
            self.refused(text)

    def test_a_value_cannot_close_its_string(self) -> None:
        # The words of a user who typed `x","fldK2mPq7RtX9vB4a":"y`: escaped, they hold `"`,
        # which a text never holds; pasted unescaped, they add a field that the review did not
        # show, which the dialog would show as part of the body.
        self.refused(body({F[0]: 'x","fldK2mPq7RtX9vB4a":"y'}))
        injected = '{"fields":{"fld1VnoyuotSTyxW1":"x","fldK2mPq7RtX9vB4a":"y"},' \
                   '"returnFieldsByFieldId":true}'
        check_body(injected, "CREATE", placeholder=False)  # Valid, so the review must show it.
        self.refused('{"fields":{"fld1VnoyuotSTyxW1":"x"},"typecast":true,"x":"},'
                     '"returnFieldsByFieldId":true}')

    def test_strict_compact_json(self) -> None:
        good = body({F[0]: "Caf\u00e9"})
        check_body(good, "CREATE", placeholder=False)
        for text in (
            '{"fields": {"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"Caf\\u00e9"},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x\\u0022y"},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x","fld1VnoyuotSTyxW1":"y"},'
            '"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":NaN},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":Infinity},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":1e5},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":1.50},"returnFieldsByFieldId":true}',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true}\n',
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true} ',
            '@/Users/alice/body.json', '@-', "FIELDS", "",
            '{"fields":{"fld1VnoyuotSTyxW1":"x"},"returnFieldsByFieldId":true}{}',
        ):
            self.refused(text)
        self.refused(json.dumps({"fields": {F[0]: "x"}, "returnFieldsByFieldId": True}))

    def test_the_body_fits_one_argument(self) -> None:
        fields = {field: "w" * 780 for field in F[:10]}
        text = body(fields)
        self.assertLessEqual(len(text.encode("utf-8")), MAX_BODY_BYTES)
        check_body(text, "CREATE", placeholder=False)
        fields = {field: "\u6771" * 780 for field in F[:10]}
        self.refused(body(fields))

    def test_placeholders_only_in_the_documents(self) -> None:
        for text in ("FIELDS_BODY", body({"FIELD_ID": "VALUE"})):
            check_body(text, "CREATE")
            self.refused(text)


if __name__ == "__main__":
    unittest.main()
