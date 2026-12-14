"""Writes carry exactly the agreed values, as raw text or numbers, inside bounded ranges.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a sheet title or a value such as `x" "--account=evil@example.com` can look
like the end of one argument and the start of another. Without `--input=RAW`, Google parses
text as typing, so `=IMPORTXML(...)` would become a formula that can send cell contents to any
web address.
"""

from __future__ import annotations

import json
import re
import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    INSERT_ROWS,
    NUMBER_MAX_DIGITS,
    QUOTE_MARKS,
    RAW_INPUT,
    READ_PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    VALUES_MAX_BYTES,
    VALUES_MAX_CHARACTERS,
    WRITE_PREFIX,
    _invisible,
    check_title,
    check_values,
    classify,
    fenced_blocks,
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
    " the listing or the metadata."
)
# The snapshot (owner decision of 2026-12-05). A range names cells by position and Google's
# values.update has no precondition, so a sort or an inserted row between the review and the
# user's agreement would make the update overwrite another record.
_SNAPSHOT_READ = (
    "**Snapshot.** In the Run of the agreement, right before an update, read exactly its RANGE"
    ' once more with "read range": this read is the snapshot.'
)
_SNAPSHOT_ALONE = (
    "Request it alone and wait for its result; never request the update together with it."
)
# Review fix of 2026-12-05: the snapshot is written as the review wrote the current values, as
# JSON padded with "" to the RANGE, and the two are compared character for character, so an
# empty cell, which Google leaves out at the end of a row, matches only an empty cell.
_SNAPSHOT_COMPARE = "Run the update only if they are the same"
_SNAPSHOT_JSON = (
    "Write its values exactly as the review wrote the current values (step 3)",
    'with `""` for each cell the read leaves out and each longer text cut the same way',
    "compare the two, character for character",
    "an empty cell then matches only an empty cell",
    "a cell that the review showed cut matches any text longer than 100 characters that starts"
    " with the same 100",
)
_SNAPSHOT_DIFFERS = "If they differ, or the read fails or is cut off, write nothing"
_SNAPSHOT_NOT_A_LOCK = (
    "The snapshot and the update are separate requests, not a lock: they are usually seconds"
    " apart, with the update's approval between them, and someone can still change the cells in"
    " that time; a sort or an inserted row that leaves the same values in the RANGE matches too."
)
# The snapshot and the check after an uncertain outcome are reads of the write, without the
# metadata that the Reading rules ask for before a Run's first read.
_READS_OF_A_WRITE = (
    'Two more reads of an update\'s RANGE belong to its write and need no "read metadata" first:'
    " the snapshot and the check after an uncertain outcome (Writing values, steps 5 and 9)."
)
_NO_APPEND_SNAPSHOT = (
    "An append has no snapshot: Google finds the end of the table when it writes and inserts new"
    " rows there, so a sort or an inserted row cannot make it overwrite anything."
)
_REVIEW_ANNOUNCES_THE_SNAPSHOT = (
    "Say too that, after the user agrees, you will read the RANGE once more and write only if it"
    " still shows these values (step 5)."
)
# How the review shows an update's current values, so that the snapshot can be written the same
# way: every cell as text, padded to the RANGE, cut at 100 characters, every hidden character
# escaped.
_REVIEW_JSON = (
    "in a second such block, written the same way but with every cell as text in double quotes:"
    " exactly as many rows, and cells in each row, as RANGE,",
    'with `""` for each cell that the read leaves out.',
    "cut to its first 100 characters followed by `...` inside the quotes when it is longer, so a"
    " cut cell is 103 characters long before escaping.",
    'Escape `"` as `\\"`, `\\` as `\\\\`, a line break as `\\n`, a tab as `\\t`, and any other'
    " control, invisible or bidirectional character as `\\u` with four lowercase hex digits,",
    "write every other character as itself.",
)
_SNAPSHOT_STATED = "After an update, also state its snapshot:"
_SNAPSHOT_STATED_AS_JSON = (
    "the values it held right before the write, written as in step 5, and say that the user can"
    " ask to put them back (step 11)."
)
# Within the reply-size rule: a snapshot too long for one reply is not stated, so it cannot be
# put back from the conversation.
_SNAPSHOT_TOO_LONG = (
    "If those values would make the reply longer than about 6,000 characters (Before the first"
    " command, item 5), state only the RANGE instead, and say that its earlier values are too"
    " long to repeat and that version history holds them."
)
_SNAPSHOT_NARROWS = (
    "Say also that the snapshot narrows the time in which another person's change, such as a"
    " sort, can make an update overwrite another record, but does not close it: others can still"
    " edit those cells in the time between the snapshot and the write, usually seconds, while"
    " the write's approval waits."
)
_VERSION_HISTORY_ONCE = (
    "Tell the user once, with the first write you report in this conversation, that Google"
    " Sheets' version history (File > Version history) shows and can restore earlier versions of"
    " the spreadsheet, the other way to undo a write, an append included."
)
# A later Run does not see the snapshot that an interrupted Run took.
_UNCERTAIN_UPDATE_SHOWS_THE_SNAPSHOT = (
    "For an update, check by reading the same RANGE once, without reading the metadata again,"
    " and show the user what it holds and, if this Run took one, the snapshot (step 10)."
)
_RESTORE_IS_A_NEW_UPDATE = (
    "**Putting values back.** When the user asks to undo an update, put back its snapshot only as"
    " a new update with every step above: read the RANGE, review, agreement and a new snapshot."
)
_RESTORE_ONLY_FROM_A_VISIBLE_SNAPSHOT = (
    "Use the snapshot only if your statement of it (step 10) is visible verbatim in an earlier"
    " message; a summary of earlier turns does not count. Otherwise never write values from"
    " memory: read the RANGE, show what it holds now, and ask the user which values to write, or"
    " point them to version history."
)
# Review fix of 2026-12-05: only a canonical decimal becomes a number, so `007` and `3.50` stay
# text, and the review says what a restore cannot bring back as it was.
_RESTORE_VALUES = (
    "A restore is the one update whose VALUES come from a read, because the user asks for"
    " exactly those values back.",
    "Write a cell as a number only when the snapshot shows it as a canonical decimal:",
    "Write every other cell as text,",
)
_RESTORE_REVIEW = (
    "In the review, say that the snapshot shows displayed values, so a cell that held a formula"
    " gets its last result;",
    "a formatted number such as `$1,200.00` or `3.50` becomes text;",
    "text that looks like a canonical decimal, such as a code `42` stored as text, becomes a"
    " number;",
    "a number that the sheet shows rounded, such as `3.14` for 3.14159, comes back rounded.",
    'a cell the snapshot shows as `""` or cut (step 3), or a value that step 7 does not allow,'
    " cannot be put back;",
    "if the RANGE no longer holds what the update wrote, that someone changed it since and the"
    " restore would replace that change.",
)
_RESTORE_AFTER_A_MOVE = (
    "If the new values landed in another record than the user meant, rows moved before the"
    " write, so the snapshot may not hold that record's earlier values: point the user to"
    " version history."
)
_THE_ONE_EXCEPTION = (
    "the one exception is putting back a snapshot when the user asks (step 11). Before an update,"
    " read exactly the RANGE you will update."
)
# In the order the write Run takes them: the review's read, the agreement that starts the write
# Run, the snapshot of exactly the RANGE, alone, the comparison, and only then the update, whose
# approval step follows.
_WRITE_RUN_ORDER = (
    "Read first.",
    "Write only after the user explicitly agrees to that exact write.",
    _AGREEMENT_STARTS_A_RUN,
    _SNAPSHOT_READ,
    _SNAPSHOT_ALONE,
    _SNAPSHOT_COMPARE,
    _SNAPSHOT_DIFFERS,
    "The computer approval shows the same values;",
)
# The old instruction that let the write Run skip the read.
_SKIPS_THE_READ = "the metadata or the read"


def write_run_problems(writing: str) -> list[str]:
    """Return why a normalized Writing values section does not read the RANGE right before the
    update in the write Run; an empty list means it does."""
    missing = [mark for mark in _WRITE_RUN_ORDER if writing.count(mark) != 1]
    if missing:
        return [f"not stated exactly once: {mark}" for mark in missing]
    problems = []
    positions = [writing.index(mark) for mark in _WRITE_RUN_ORDER]
    if positions != sorted(positions):
        problems.append("the snapshot does not come between the agreement and the update")
    if _SKIPS_THE_READ in writing:
        problems.append("the write Run skips the read")
    return problems


def snapshot_pair_problems(requests: list[list[str]]) -> list[str]:
    """Return why a documented update with concrete cells is not right after a read of exactly
    its spreadsheet and range; an empty list means each one is."""
    problems = []
    for index, arguments in enumerate(requests):
        if classify(arguments) != "sheets.update":
            continue
        spreadsheet, cells = arguments[len(WRITE_PREFIX) + 2 : len(WRITE_PREFIX) + 4]
        if cells == "RANGE":
            continue
        snapshot = READ_PREFIX + ("sheets", "get", spreadsheet, cells)
        if index == 0 or tuple(requests[index - 1]) != snapshot:
            problems.append(f"no snapshot of {cells} right before its update")
    return problems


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
        # The review's read, then the agreement, which starts the write Run, then the snapshot of
        # exactly the RANGE, alone, and only then the update.
        self.assertEqual(write_run_problems(writing), [])
        two_runs = normalized(section(read_text(SAFETY_MD), "## Writing values"))
        self.assertIn(
            "and does not repeat the listing or the metadata. An update first reads its range"
            " once more, as the snapshot below.",
            two_runs,
        )
        # The command reference shows the snapshot right before the update it guards.
        update = section(read_text(COMMANDS_MD), "## 6. Update a range")
        requests = [json.loads(block)["arguments"] for block in fenced_blocks(update, "json")]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["sheets.update", "sheets.get", "sheets.update"],
        )
        self.assertEqual(snapshot_pair_problems(requests), [])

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


# How the other documents explain the snapshot, the restore and the append decision.
_SNAPSHOT_EXPLAINED = {
    COMMANDS_MD: (
        "The same form takes the snapshot right before an update (section 6).",
        "Right before the update, in the Run of the user's agreement, read exactly the same RANGE"
        " once more with section 4: this read is the snapshot. Request it alone and wait for its"
        " result.",
        "The snapshot and the update are separate requests, not a lock: Google's update has no"
        " precondition, so a change in the seconds between them, while the update's approval"
        " waits, is not caught.",
        "After the write, the reply states the snapshot, the RANGE and the values it held, or only"
        " the RANGE when they are too long for one reply.",
        "Putting those values back is a new update with its own review and snapshot (SKILL.md,"
        " Writing values, steps 10 and 11).",
    ),
    SAFETY_MD: (
        "**Snapshot before an update.** A range names cells by their position, and Google's update"
        " overwrites whatever those cells hold when it arrives: it has no precondition, version"
        " check or lock.",
        "So, right before an update, in the Run of the agreement, the Agent reads the same range"
        " once more and writes only if every cell still shows what the review showed; otherwise it"
        " writes nothing, shows what changed and offers a new review.",
        "if the values are too long for one reply, it states only the range and points to version"
        " history.",
        "This narrows the window but does not close it: the snapshot and the write are separate"
        " requests, usually seconds apart, with the write's approval between them, and someone can"
        " edit the cells in that time;",
        "**Putting values back.** A restore is a new update, reviewed and approved like any other,"
        " with its own snapshot.",
        "The Agent never puts back a snapshot that it no longer sees verbatim, such as one kept only"
        " in a summary of earlier turns.",
        "Only a plain decimal in its shortest form, such as `3.5` or `-12`, is written as a number:",
        "text that looks like such a number, such as a code `42` stored as text, comes back as a"
        " number, and a number the sheet showed rounded, such as `3.14` for 3.14159, comes back"
        " rounded.",
        "**No snapshot for an append.** An append reuses no reviewed position:",
        "spreadsheet (File > Version history), where the user can see and restore earlier values."
        " It is the other way to undo a write;",
    ),
    README_MD: (
        "Right before an update, the Agent reads the range again, a snapshot, and writes only if it"
        " still shows the values you reviewed;",
        "if the values are too long for one reply, it shows only the range, and version history"
        " holds them.",
        "That narrows the window but does not close it: someone can still edit the range between"
        " the snapshot and the write, usually seconds apart, while the write's approval waits for"
        " you.",
        "but an edit in the seconds between, while the write's approval waits, is not caught,",
        "nor a change after the first 100 characters of a long value.",
        "a number shown rounded comes back rounded, text that looks like a plain decimal, such as a"
        " code `42`, comes back as a number,",
        "keeps a version history (File > Version history) in which you can see and restore earlier"
        " versions; it is the other way to undo a write, an append included.",
        "An update writes to cells by their position, and Google's API offers no check that they"
        " still hold what you reviewed.",
        "Appends are not read again before the write, because they insert new rows and overwrite"
        " nothing.",
    ),
    AGENTS_MD: (
        "On 2026-12-05 the owner decided, for this plugin:",
        "In the owner's words: \"We could do some kind of snapshot of the sheet state before our"
        " update. So, if rows get mixed up, users have at least a chance to 'undo' the change.\"",
        "No command or option was added.",
        "Judgment call made while implementing the snapshot, as the owner asked: appends get no"
        " header re-read.",
        "except when the user asks to put back a snapshot;",
        'right before an update, in that Run, the Agent reads exactly its RANGE once more with "read'
        ' range", alone, as the snapshot,',
    ),
}
_CORRECTION = (
    "Correction of 2026-12-05: the owner's snapshot decision (Owner decisions, 2026-12-05) settles"
    " the read in the second item: before an update, the write Run now reads the RANGE once more,"
    " as the snapshot."
)


class SnapshotTests(unittest.TestCase):
    """Owner decision of 2026-12-05: an update reads its RANGE again right before the write,
    writes only if nothing changed, and states that snapshot so that it can be put back."""

    def test_the_write_run_takes_the_snapshot_before_the_update(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        for sentence in (
            _SNAPSHOT_READ,
            _SNAPSHOT_ALONE,
            _SNAPSHOT_COMPARE,
            *_SNAPSHOT_JSON,
            _SNAPSHOT_DIFFERS,
            _SNAPSHOT_NOT_A_LOCK,
            _NO_APPEND_SNAPSHOT,
            *_REVIEW_JSON,
            _REVIEW_ANNOUNCES_THE_SNAPSHOT,
        ):
            self.assertEqual(writing.count(sentence), 1, sentence)
        # The review tells the user to expect the read before the write.
        self.assertLess(
            writing.index(_REVIEW_ANNOUNCES_THE_SNAPSHOT), writing.index(_SNAPSHOT_READ)
        )
        # The Reading rules let the write's reads go without "read metadata".
        reading = normalized(section(read_text(SKILL_MD), "## Reading a spreadsheet"))
        self.assertEqual(reading.count(_READS_OF_A_WRITE), 1)
        # The snapshot is the existing "read range" tail: no command or option was added.
        self.assertIn('with "read range"', _SNAPSHOT_READ)
        self.assertIn(
            '"read range": ["sheets", "get", "SPREADSHEET_ID", "RANGE"]', read_text(SKILL_MD)
        )

    def test_the_old_write_run_fails_the_order_checks(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        step = writing[writing.index(_SNAPSHOT_READ) : writing.index("6. The computer approval")]
        skipping = _AGREEMENT_STARTS_A_RUN.replace(
            "the listing or the metadata.", "the listing, the metadata or the read."
        )
        # Before 2026-12-05: no snapshot, and the write Run did not repeat the read.
        before = writing.replace(step, "").replace(_AGREEMENT_STARTS_A_RUN, skipping)
        self.assertTrue(write_run_problems(before))
        # The snapshot stated after the update, or the read still skipped, fails too.
        self.assertTrue(write_run_problems(writing.replace(step, "") + " " + step))
        self.assertEqual(
            write_run_problems(writing.replace(_AGREEMENT_STARTS_A_RUN, skipping + " x")),
            [f"not stated exactly once: {_AGREEMENT_STARTS_A_RUN}"],
        )
        self.assertEqual(
            write_run_problems(
                writing.replace("6. The", "Never skip the metadata or the read. 6. The")
            ),
            ["the write Run skips the read"],
        )
        # In the command reference: no snapshot, the snapshot after the update, or a snapshot of
        # other cells.
        update = section(read_text(COMMANDS_MD), "## 6. Update a range")
        requests = [json.loads(block)["arguments"] for block in fenced_blocks(update, "json")]
        generic, snapshot, example = requests
        other = [*snapshot[:-1], "'Budget 2026'!B6:C6"]
        for wrong in ([generic, example], [generic, example, snapshot], [generic, other, example]):
            self.assertTrue(snapshot_pair_problems(wrong), wrong)

    def test_the_snapshot_is_stated_after_the_write(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        for sentence in (
            _SNAPSHOT_STATED,
            _SNAPSHOT_STATED_AS_JSON,
            _SNAPSHOT_TOO_LONG,
            _SNAPSHOT_NARROWS,
            _VERSION_HISTORY_ONCE,
            _UNCERTAIN_UPDATE_SHOWS_THE_SNAPSHOT,
            "Ask them also to check that each new value sits under the right heading.",
        ):
            self.assertEqual(writing.count(sentence), 1, sentence)
        self.assertLess(writing.index("10. After success"), writing.index(_SNAPSHOT_STATED))
        self.assertLess(writing.index(_SNAPSHOT_STATED), writing.index(_SNAPSHOT_TOO_LONG))
        self.assertLess(writing.index(_SNAPSHOT_STATED), writing.index(_RESTORE_IS_A_NEW_UPDATE))
        # Version history is named once, in the reply after a write.
        self.assertEqual(writing.count("version history (File > Version history)"), 1)

    def test_a_restore_is_a_new_reviewed_update_from_a_visible_snapshot(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        for sentence in (
            _RESTORE_IS_A_NEW_UPDATE,
            _RESTORE_ONLY_FROM_A_VISIBLE_SNAPSHOT,
            *_RESTORE_VALUES,
            *_RESTORE_REVIEW,
            _RESTORE_AFTER_A_MOVE,
            _THE_ONE_EXCEPTION,
        ):
            self.assertEqual(writing.count(sentence), 1, sentence)
        # The rule stays, and its one exception is named right after it.
        self.assertLess(writing.index(_ONLY_THE_ASKED_CELLS), writing.index(_THE_ONE_EXCEPTION))

    def test_the_other_documents_explain_the_snapshot(self) -> None:
        for path, phrases in _SNAPSHOT_EXPLAINED.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, (path.name, phrase))
        # Only AGENTS.md's dated proposal of 2026-11-28 still says the write Run skips the read,
        # and the dated correction follows it.
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            self.assertNotIn(_SKIPS_THE_READ, normalized(read_text(path)), path.name)
        agents = normalized(read_text(AGENTS_MD))
        self.assertEqual(agents.count(_CORRECTION), 1)
        if _SKIPS_THE_READ in agents:
            self.assertLess(agents.index(_SKIPS_THE_READ), agents.index(_CORRECTION))


# A model of the review's current values and of the snapshot written the same way (SKILL.md,
# Writing values, steps 3 and 5).
_CUT = 100
_SHORT_ESCAPES = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\t": "\\t"}


def _review_cell(text: str) -> str:
    if len(text) > _CUT:
        text = text[:_CUT] + "..."
    written = []
    for character in text:
        if character in _SHORT_ESCAPES:
            written.append(_SHORT_ESCAPES[character])
        elif _invisible(character):
            units = character.encode("utf-16-be")
            written.extend(
                f"\\u{int.from_bytes(units[i : i + 2]):04x}" for i in range(0, len(units), 2)
            )
        else:
            written.append(character)
    return '"' + "".join(written) + '"'


def review_json(values: list[list[str]], shape: tuple[int, int]) -> str:
    """Return the JSON in which a review shows a read's values for a RANGE of this shape, and in
    which the snapshot is written: every cell text, padded with "" to the RANGE."""
    rows, columns = shape
    grid = [
        [values[r][c] if r < len(values) and c < len(values[r]) else "" for c in range(columns)]
        for r in range(rows)
    ]
    return "[" + ",".join("[" + ",".join(map(_review_cell, row)) + "]" for row in grid) + "]"


# SKILL.md, Writing values, step 11: a canonical decimal, and nothing else, becomes a number.
_CANONICAL_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")


def restore_token(text: str) -> str:
    """Return the VALUES cell, as JSON, that a restore writes for a snapshot cell's text."""
    digits = sum(character in "0123456789" for character in text)
    if _CANONICAL_DECIMAL.fullmatch(text) and text != "-0" and digits <= NUMBER_MAX_DIGITS:
        return text
    return json.dumps(text, ensure_ascii=False)


_B5_C5 = "'Budget 2026'!B5:C5"
_REVIEW_EXAMPLE = re.compile(
    r"For B5:C5, a read that shows only the text `Open` for B5 is written `(\[\[[^`]*\]\])`,"
    r" and one that shows no values is written `(\[\[[^`]*\]\])`\."
)
_RESTORE_EXAMPLES = re.compile(
    r"never `-0`, such as ((?:`[^`]+`(?:, | or ))*`[^`]+`)\. Write every other cell as text,"
    r" such as ((?:`[^`]+`(?:, | or ))*`[^`]+`)\."
)


class SnapshotJsonTests(unittest.TestCase):
    """Review fix of 2026-12-05: the review shows an update's current values as JSON padded to
    the RANGE, and the snapshot must match that JSON character for character."""

    def test_the_documented_example_follows_the_rule(self) -> None:
        shape = range_shape(_B5_C5, max_rows=20, max_cells=100)
        update = normalized(section(read_text(COMMANDS_MD), "## 6. Update a range"))
        match = _REVIEW_EXAMPLE.search(update)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), review_json([["Open"]], shape))
        self.assertEqual(match.group(2), review_json([], shape))
        self.assertIn(_B5_C5, update)
        for phrase in (
            "Write its values as the review wrote the current values: a JSON array of rows with"
            ' every cell as text, exactly as many rows and cells as RANGE, `""` for each cell'
            " the read leaves out,",
            "Run the update only if that JSON is the same as the review's, character for"
            " character;",
        ):
            self.assertIn(phrase, update)
        reading = normalized(section(read_text(SKILL_MD), "## Reading results"))
        self.assertIn(
            "Google leaves out empty rows at the end and empty cells at the end of a row; an"
            ' update\'s review and snapshot show them as `""`',
            reading,
        )
        safety = normalized(read_text(SAFETY_MD))
        for phrase in (
            "The review shows the current values as JSON, every cell as text,",
            "the snapshot is written the same way and must match it character for character,",
        ):
            self.assertIn(phrase, safety)

    def test_padding_cutting_and_escaping(self) -> None:
        self.assertEqual(review_json([["Open"]], (2, 2)), '[["Open",""],["",""]]')
        cut = json.loads(review_json([["a" * 150]], (1, 1)))[0][0]
        self.assertEqual((len(cut), cut[-3:]), (103, "..."))
        self.assertEqual(json.loads(review_json([["a" * 100]], (1, 1)))[0][0], "a" * 100)
        hidden = 'say "hi"\\ \n\t\x07\u200b\u202e\u2028'
        written = review_json([[hidden]], (1, 1))
        self.assertEqual(written, '[["say \\"hi\\"\\\\ \\n\\t\\u0007\\u200b\\u202e\\u2028"]]')
        self.assertEqual(json.loads(written), [[hidden]])
        self.assertTrue(written.isascii())

    def test_the_comparison_catches_moved_and_emptied_cells(self) -> None:
        reviewed = review_json([["Open", "80"]], (1, 2))
        # Google leaves out a trailing empty cell; written out it is "".
        self.assertEqual(review_json([["Open", ""]], (1, 2)), review_json([["Open"]], (1, 2)))
        for changed in ([["80"]], [["", "Open"]], [["Open"]], [], [["Open", "80 "]]):
            self.assertNotEqual(review_json(changed, (1, 2)), reviewed, changed)
        # A cut value matches any longer text with the same first 100 characters, as safety.md
        # discloses, but not a text of exactly those 100 characters.
        long = "x" * 100
        self.assertEqual(review_json([[long + "a"]], (1, 1)), review_json([[long + "b"]], (1, 1)))
        self.assertNotEqual(review_json([[long]], (1, 1)), review_json([[long + "a"]], (1, 1)))


class RestoreNumberTests(unittest.TestCase):
    """Review fix of 2026-12-05: a restore writes a number only for a canonical decimal."""

    def test_the_documented_examples_follow_the_rule(self) -> None:
        writing = normalized(section(read_text(SKILL_MD), "## Writing values"))
        match = _RESTORE_EXAMPLES.search(writing)
        self.assertIsNotNone(match)
        numbers = re.findall(r"`([^`]+)`", match.group(1))
        texts = re.findall(r"`([^`]+)`", match.group(2))
        self.assertEqual((len(numbers), len(texts)), (3, 3))
        # The two cases the review found: a leading zero and a trailing zero stay text.
        self.assertLessEqual({"007", "3.50"}, set(texts))
        for number in numbers:
            self.assertEqual(restore_token(number), number)
        for text in texts:
            self.assertEqual(restore_token(text), json.dumps(text))

    def test_only_a_canonical_decimal_becomes_a_number(self) -> None:
        for number in ("0", "3.5", "-12", "0.25", "120", "-0.5", "123456789012345"):
            token = restore_token(number)
            self.assertEqual(token, number)
            check_values(f"--values-json=[[{token}]]", update=True)
        for text in ("007", "3.50", "1,200", "$1,200.00", ".5", "5.", "1e3", "0.0", "50%"):
            token = restore_token(text)
            self.assertEqual(json.loads(token), text)
            check_values(f"--values-json=[[{token}]]", update=True)
        self.assertEqual(json.loads(restore_token("1234567890123456")), "1234567890123456")
        # Text that step 7 does not allow cannot be put back.
        for text in ("-0", "+3", "-3.50", ""):
            self.assertEqual(json.loads(restore_token(text)), text)
            with self.assertRaises(AssertionError):
                check_values(f"--values-json=[[{restore_token(text)}]]", update=True)


if __name__ == "__main__":
    unittest.main()
