"""Writes carry exactly the agreed values, as raw text or numbers, inside bounded ranges.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a sheet title or a value such as `x" "--account=evil@example.com` can look
like the end of one argument and the start of another. Without `--input=RAW`, Google parses
text as typing, so `=IMPORTXML(...)` would become a formula that can send cell contents to any
web address.
"""

from __future__ import annotations

import json
import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    INSERT_ROWS,
    QUOTE_MARKS,
    RAW_INPUT,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    VALUES_MAX_BYTES,
    VALUES_MAX_CHARACTERS,
    WRITE_PREFIX,
    check_title,
    check_values,
    classify,
    normalized,
    quote_pair,
    range_shape,
    read_text,
    requests_in,
    section,
)

_SID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-AbC"
_ONLY_THE_ASKED_CELLS = (
    "RANGE covers only the cells the user asked to change. Never include another cell and never"
    " fill a cell of VALUES from a read. If the cells do not form one rectangle, propose one"
    " update per rectangle, each reviewed and approved on its own."
)
_AGREEMENT_STARTS_A_RUN = (
    "The agreement comes in a later message, which starts a new Run: there, run the write as"
    " your review shows it, with its `id`, TITLE, RANGE and VALUES verbatim, and do not repeat"
    " the listing, the metadata or the read."
)


def _values(rows: object) -> str:
    return "--values-json=" + json.dumps(rows, ensure_ascii=False, separators=(",", ":"))


def _append(rows: object, title: str = "Expenses") -> tuple[str, ...]:
    start = "'" + title.replace("'", "''") + "'!A1"
    return WRITE_PREFIX + ("sheets", "append", _SID, start, _values(rows), INSERT_ROWS, RAW_INPUT)


def _update(cells: str, rows: object) -> tuple[str, ...]:
    return WRITE_PREFIX + ("sheets", "update", _SID, cells, _values(rows), RAW_INPUT)


# Pairs that can look like an argument boundary: ASCII, single, typographic, mixed and look-alike
# quotes, two spaces, a no-break or ideographic space, and an invisible character beside the
# space.
_PAIRS = (
    '" "',
    "' '",
    '"  "',
    "\u201d \u201c",
    "\u201c \u201d",
    '" \u201c',
    "\u2019 \u2018",
    "\uff02 \uff02",
    "\u2033 \u2033",
    "\u3003 \u3003",
    "\u00bb \u00ab",
    '"\u00a0"',
    '"\u3000"',
    '" \u200b "',
)
# Quotes that cannot look like a boundary: quotes around words, an empty pair, two quotes with
# nothing between them, a lone quote between spaces, and backticks, which are not quotation
# marks.
_ORDINARY = (
    'He said "yes".',
    "It's 'fine', isn't it?",
    '"a""b"',
    "\u201cQ3\u201d report",
    "rock 'n' roll",
    'a " b',
    "`a` `b`",
)
# The remedy of the curl skills' JSON-body rule. In a CLI argument it would make a pair look more
# real, so no document of this skill offers it.
_WRONG_FIX = (
    "suggest typographic quotes",
    "typographic quotes instead",
    "typographic or single quotes instead",
    "use typographic",
)


class RangeTests(unittest.TestCase):
    def test_ranges_name_both_corners_inside_the_bounds(self) -> None:
        for cells, shape in (
            ("'Budget 2026'!A1:F20", (20, 6)),
            ("'Budget 2026'!B5:C5", (1, 2)),
            ("'Bob''s plan'!A1:D10", (10, 4)),
            ("'Sheet1'!A1:E100", (100, 5)),
            ("'Sheet1'!AA1:AB2", (2, 2)),
            ("'Q3: \u010disla!'!A1:A1", (1, 1)),
        ):
            self.assertEqual(range_shape(cells, max_rows=100, max_cells=500), shape, cells)
        for cells in (
            "Sheet1!A1:B2",
            "'Sheet1'!A:B",
            "'Sheet1'!A1",
            "'Sheet1'",
            "Totals",
            "'Sheet1'!A1:A101",
            "'Sheet1'!A1:Z20",
            "'Sheet1'!B2:A1",
            "'Bob's'!A1:B2",
            "'Sheet1'!a1:b2",
            "'Sheet1'!A01:B2",
            "'Sheet1'!AAA1:AAA2",
            "'Sheet1'!A1:B2,'Sheet2'!A1:B2",
        ):
            with self.assertRaises(AssertionError, msg=cells):
                range_shape(cells, max_rows=100, max_cells=500)
        # An update covers at most 20 rows and 100 cells.
        self.assertEqual(range_shape("'S'!A1:E20", max_rows=20, max_cells=100), (20, 5))
        for cells in ("'S'!A1:A21", "'S'!A1:F20"):
            with self.assertRaises(AssertionError, msg=cells):
                range_shape(cells, max_rows=20, max_cells=100)

    def test_titles_hold_no_hidden_characters_or_quote_pairs(self) -> None:
        self.assertEqual(check_title("Bob''s plan"), "Bob's plan")
        self.assertEqual(check_title("x" * 100), "x" * 100)
        for title in ("x" * 101, "a\u202eb", "a\u200bb", "a\nb", 'x" "--account=e@example.com'):
            with self.assertRaises(AssertionError, msg=ascii(title)):
                check_title(title.replace("'", "''"))
        with self.assertRaisesRegex(AssertionError, "quote pair"):
            classify(_append([["a"]], title="x\u201d \u201c--account=e@example.com"))

    def test_the_range_quotes_count_toward_a_pair(self) -> None:
        # The range puts a single quote on each side of the title, and the dialog shows them.
        for title in ("Plan\u201d ", " \u201cPlan", "x' ", " ", "  'a", "b'  "):
            self.assertIsNone(quote_pair(title), ascii(title))
            written = title.replace("'", "''")
            with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(title)):
                range_shape(f"'{written}'!A1:B2", max_rows=100, max_cells=500)
            with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(title)):
                classify(_append([["a"]], title=title))
            with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(title)):
                classify(_update(f"'{written}'!A1:A1", [["a"]]))
        # Spaces inside a title, or next to a letter at either end, make no pair.
        for title in ("Budget 2026", " Plan", "Plan ", "rock 'n' roll", "Bob's plan"):
            written = title.replace("'", "''")
            self.assertEqual(range_shape(f"'{written}'!A1:B2", max_rows=100, max_cells=500), (2, 2))
            self.assertEqual(classify(_append([["a"]], title=title)), "sheets.append", title)


class ValuesTests(unittest.TestCase):
    def test_the_documented_writes_are_accepted(self) -> None:
        requests = [
            r["arguments"] for r in requests_in(COMMANDS_MD) if "--input=RAW" in r["arguments"]
        ]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["sheets.append", "sheets.append", "sheets.update", "sheets.update"],
        )
        self.assertEqual(
            check_values(requests[1][-3]),
            [["2026-11-27", "Coffee", 3.5], ["2026-11-28", "Lunch", 12]],
        )
        self.assertEqual(check_values(requests[3][-2], shape=(1, 2), update=True), [["Paid", 120]])

    def test_values_are_compact_json_of_text_and_plain_numbers(self) -> None:
        for rows in (
            [["Coffee", 3.5, -12, 0, 1.25]],
            [["Rozpo\u010det", "a, b | c"], ["", "x"]],
            [['He said "yes"', "back\\slash"]],
            [["x"]] * 20,
            [["y"] * 5] * 20,
        ):
            self.assertEqual(classify(_append(rows)), "sheets.append", rows)
        for text in (
            '[["a", "b"]]',
            '[ ["a"] ]',
            '[["caf\\u00e9"]]',
            '[["a"],\n["b"]]',
            '[["a"]],',
            "[[1e3]]",
            "[[12.50]]",
            "[[-0]]",
            "[[NaN]]",
            "[[Infinity]]",
            "[[true]]",
            "[[null]]",
            '[[{"a":1}]]',
            "[[[1]]]",
            "[]",
            "[[]]",
            '["a"]',
            '[["a","b"],["c"]]',
            "[[1234567890123456]]",
            "VALUE",
            "@values.json",
            "-",
        ):
            with self.assertRaises(AssertionError, msg=text):
                check_values("--values-json=" + text)
        # Placeholders stay placeholders.
        self.assertIsNone(check_values("--values-json=VALUES"))

    def test_text_never_becomes_a_formula(self) -> None:
        for text in ('=IMPORTXML("https://x","//a")', "+1", "-5 apples", "@here", "=1+1"):
            with self.assertRaisesRegex(AssertionError, "never starts with", msg=text):
                classify(_append([[text]]))
        # A formula sign inside text, and a negative number written as a number, are fine.
        for rows in ([["a=b", "x+y", "1-2"]], [[-5, "minus five"]]):
            self.assertEqual(classify(_append(rows)), "sheets.append", rows)

    def test_text_holds_no_hidden_characters_or_runs_of_spaces(self) -> None:
        for text in ("a\nb", "a\tb", "a\u202eb", "a\u200bb", "a\u2028b", "a   b", "\ufeffx"):
            with self.assertRaises(AssertionError, msg=ascii(text)):
                classify(_append([[text]]))
        self.assertEqual(classify(_append([["a  b"]])), "sheets.append")

    def test_caps_on_rows_cells_and_size(self) -> None:
        for rows in ([["x"]] * 21, [["y"] * 101], [["y"] * 6] * 17):
            with self.assertRaises(AssertionError, msg=len(rows)):
                classify(_append(rows))
        # `[["` and `"]]` add six characters: 1,994 x's are exactly 2,000 characters.
        self.assertEqual(classify(_append([["x" * 1994]])), "sheets.append")
        with self.assertRaisesRegex(AssertionError, "2,000 characters"):
            classify(_append([["x" * 1995]]))
        # UTF-8 needs at most four bytes a character, so the longest VALUES is at most 8,000
        # bytes and its argument fits Core's 8,192 bytes per argument.
        self.assertLessEqual(4 * VALUES_MAX_CHARACTERS, VALUES_MAX_BYTES)
        self.assertLessEqual(len("--values-json=") + VALUES_MAX_BYTES, 8192)

    def test_an_update_matches_its_range_and_never_clears(self) -> None:
        self.assertEqual(classify(_update("'Budget 2026'!B5:C5", [["Paid", 120]])), "sheets.update")
        self.assertEqual(classify(_update("'S'!A1:B2", [["a", "b"], ["c", 4]])), "sheets.update")
        for cells, rows in (
            ("'Budget 2026'!B5:C5", [["Paid"]]),
            ("'Budget 2026'!B5:C5", [["Paid", 120, 3]]),
            ("'Budget 2026'!B5:C5", [["Paid", 120], ["x", 1]]),
            ("'S'!A1:B2", [["a", "b"]]),
            ("'S'!A1:A1", [[""]]),
            ("'S'!A1:A21", [["x"]] * 21),
        ):
            with self.assertRaises(AssertionError, msg=(cells, rows)):
                classify(_update(cells, rows))
        # An append may leave a new cell empty; it overwrites nothing.
        self.assertEqual(classify(_append([["2026-11-27", "", 3]])), "sheets.append")


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"x{pair}--account=e@example.com"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        for text in _ORDINARY:
            self.assertIsNone(quote_pair(text), ascii(text))
            self.assertEqual(classify(_append([[text]])), "sheets.append", text)

    def test_every_value_rejects_a_pair(self) -> None:
        for pair in ('" "', "\u201d \u201c", '"\u00a0"', "' '"):
            with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(pair)):
                classify(_append([[f"x{pair}--account=e@example.com"]]))
        # JSON delimiters around a cell of spaces alone show as `\" \"` in the dialog too.
        with self.assertRaisesRegex(AssertionError, "quote pair"):
            classify(_append([["a", " ", "b"]]))

    def test_the_documented_examples_are_pairs(self) -> None:
        # Each example the documents give is a pair by the tests' measure, written as the text
        # holds it or, after a backslash, as the dialog shows it.
        examples = {
            SKILL_MD: ('`" "`', "`' '`", '`x" "--account=...`'),
            SAFETY_MD: ('`x" "--account=...`', '`x\\" \\"--account=...`', '`\\" \\"`'),
            README_MD: ('`\\" \\"`',),
            AGENTS_MD: ('`" "`',),
        }
        for path, spans in examples.items():
            text = read_text(path)
            for span in spans:
                self.assertIn(span, text, path.name)
                self.assertIsNotNone(quote_pair(span.strip("`").replace('\\"', '"')), span)
        self.assertIsNone(quote_pair('`"word"`'))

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


class DocumentedRulesTests(unittest.TestCase):
    def test_skill_states_each_values_rule_once(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        for rule in (
            "1 to 20 rows, each with the same number of cells, at most 100 cells in all, and at"
            " most 2,000 characters and 8,000 bytes (it is one argument).",
            "Each cell is text in double quotes or a plain decimal number such as `3.5` or `-12`,"
            " with at most 15 digits; never `true`, `false`, `null`, an exponent, an object or a"
            " nested array.",
            'Write every character as itself, and escape only `"` as `\\"` and `\\` as `\\\\`.',
            "Text never starts with `=`, `+`, `-` or `@`: if `--input=RAW` were lost, Google would"
            " read such text as a formula.",
            "and never three spaces in a row.",
            "For an update, VALUES has exactly as many rows, and cells in each row, as RANGE, and"
            ' no cell is empty text `""`: an empty value would clear a cell, which this skill'
            " never does.",
            'Typographic quotes in place of `"` do not help: the dialog shows them without a'
            " backslash.",
            _ONLY_THE_ASKED_CELLS,
            _AGREEMENT_STARTS_A_RUN,
            "In the review, ask the user to choose Approve once for the write, never Allow for"
            " this request, which would let the identical write run again without a dialog until"
            " the prompt finishes.",
        ):
            self.assertEqual(writing.count(rule), 1, rule)

    def test_an_update_changes_only_the_cells_the_user_named(self) -> None:
        # A cell between two the user named would be rewritten with the text the read showed,
        # replacing a formula, while the review shows it unchanged.
        update = normalized(section(read_text(COMMANDS_MD), "## 6. Update a range"))
        self.assertEqual(update.count(_ONLY_THE_ASKED_CELLS), 1)
        for path, phrase in (
            (SAFETY_MD, "An update's range covers only the cells the user asked to change"),
            (README_MD, "updates only the cells you asked to change, never with values copied"),
            (AGENTS_MD, "an update's RANGE covers only the cells the user asked to change"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)

    def test_reviews_and_reads_come_before_writes(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        for phrase in (
            "Before an append, read the top rows of the sheet",
            "append only when that read shows a value in `A1`, or no values at all",
            "Before an update, read exactly the RANGE you will update.",
            "an update replaces whatever those cells hold, including a formula, which the read"
            " does not show",
            "whose listing row shows `capabilities.canEdit` true, in this Run or verbatim in an"
            " earlier message of yours, such as your review (step 3).",
            "that its listing row shows `capabilities.canEdit` true",
            "check by reading the same RANGE once, without reading the metadata again",
        ):
            self.assertIn(phrase, writing)
        self.assertLess(writing.index("Read first."), writing.index("Write only after the user"))
        two_runs = normalized(section(read_text(SAFETY_MD), "## Writing values"))
        self.assertIn("and does not repeat the listing, the metadata or the read.", two_runs)

    def test_the_dialog_shows_each_backslash_of_the_values_doubled(self) -> None:
        # The Web Shell writes each argument with JSON.stringify, which json.dumps matches here.
        argument = _values([['He said "yes"', "C:\\Users"]])
        self.assertEqual(argument, '--values-json=[["He said \\"yes\\"","C:\\\\Users"]]')
        shown = json.dumps(argument)
        # A `\"` of VALUES, such as the review shows, appears as `\\\"`.
        self.assertIn(r"\\\"yes\\\"", shown)
        self.assertIn("C:\\\\\\\\Users", shown)
        note = 'each `"` of the values as `\\"` and each `\\` doubled, so a `\\"` of the review'
        for path in (README_MD, SAFETY_MD):
            self.assertIn(note + ' shows as `\\\\\\"`', normalized(read_text(path)), path.name)
        self.assertIn(
            "it shows each backslash in a name query or the values doubled",
            normalized(read_text(README_MD)),
        )


if __name__ == "__main__":
    unittest.main()
