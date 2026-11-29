"""A saved file is a new small plain-text file, and its text holds no quote pair.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a text that holds `x" "--url-query` can look like it ends there and is
followed by another argument. Typographic quotes show without a backslash, so they make such a
pair look more real rather than less, and the documents never offer them as the fix.
"""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    GRAPH,
    MAX_TEXT_BYTES,
    QUOTE_MARKS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    UPLOAD_PREFIX,
    check_text,
    classify,
    normalized,
    quote_pair,
    read_text,
)

_UPLOAD = TAILS["upload text file"]
# Pairs that can look like an argument boundary: ASCII, single, typographic, mixed and look-alike
# quotes, two spaces, a no-break or ideographic space, a line separator, which the dialog does
# not escape, and an invisible character beside the space.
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
    "\u02ba \u02ba",
    "\u05f4 \u05f4",
    "\u3003 \u3003",
    "\u00bb \u00ab",
    '"\u00a0"',
    '"\u3000"',
    '"\u2028"',
    '" \u200b "',
    '"\u200b "',
)
# Quotes that cannot look like a boundary: quotes around words, an empty pair, two quotes with
# nothing between them, a lone quote between spaces, and backticks, which are not quotation marks.
_ORDINARY = (
    'He said "yes".',
    "It's 'fine', isn't it?",
    'Use ["a", "b"] or x = ""',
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
_GOOD_NAMES = ("notes.txt", "meeting%20notes.md", "Q3-plan_v2.txt", "a.md")
_BAD_NAMES = (
    "notes",
    "notes.exe",
    "notes.TXT",
    "notes.txt.exe",
    ".txt",
    "a b.txt",
    "a%2Fb.txt",
    "a/b.txt",
    "../a.txt",
    "a%20%20b.txt",
    "%20a.txt",
    "a\u00e9.txt",
    "a'b.txt",
    "x" * 97 + ".txt",
)


def _upload(text: str = "Hello\n", name: str = "notes.txt") -> tuple[str, ...]:
    url = GRAPH + f"me/drive/items/01BYE5RZ6QN3ZWBTUFOFD3GSPGOHDJD36K:/{name}:/content"
    return UPLOAD_PREFIX + _UPLOAD[:7] + (text, url)


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"x{pair}--url-query"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        # A line break or a tab between two quotes shows as `\n` or `\t` in the dialog.
        for text in (*_ORDINARY, '"a"\n"b"', '"a"\t"b"'):
            self.assertIsNone(quote_pair(text), ascii(text))

    def test_a_pair_anywhere_in_the_text_is_rejected(self) -> None:
        for pair in _PAIRS:
            for text in (f"x{pair}--url-query\n", f"Line one\nx{pair}y\nLine three\n"):
                with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(text)):
                    check_text(text)
        with self.assertRaisesRegex(AssertionError, "quote pair"):
            classify(_upload('x" "--url-query\n'))

    def test_ordinary_quotes_in_a_text_are_accepted(self) -> None:
        for text in _ORDINARY:
            self.assertEqual(classify(_upload(text + "\n")), "upload text file", text)

    def test_the_documented_examples_are_pairs(self) -> None:
        examples = {
            SKILL_MD: ('`" "`', "`' '`", '`x" "--url-query`'),
            SAFETY_MD: ('`x" "--url-query`', '`x\\" \\"--url-query`', '`\\" \\"`'),
            README_MD: ('`" "`', '`\\" \\"`'),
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


class TextAndNameTests(unittest.TestCase):
    def test_plain_texts_up_to_the_limit_are_accepted(self) -> None:
        full = ("w" * 79 + "\n") * (MAX_TEXT_BYTES // 80)
        self.assertEqual(len(full.encode("utf-8")), MAX_TEXT_BYTES)
        for text in (
            "x",
            full,
            "Agenda\n\n- Budget review\n- Hiring plan\n",
            "@not a file\n",
            "-starts with a dash\n",
            "Dobr\u00fd den,  two spaces are fine.\n",
            "A backslash \\n stays two characters.\n",
        ):
            self.assertEqual(classify(_upload(text)), "upload text file", text[:40])

    def test_rejected_texts(self) -> None:
        for text, reason in (
            ("", "1 to 4000 bytes"),
            ("w" * (MAX_TEXT_BYTES + 1), "1 to 4000 bytes"),
            ("\u010d" * (MAX_TEXT_BYTES // 2 + 1), "1 to 4000 bytes"),
            ("   \n", "visible text"),
            ("Hi\r\nthere\n", "real newlines"),
            ("Hi   there\n", "three spaces"),
            ("Hi\n\n\nthere\n", "three line breaks"),
            ("Hi\u200b there\n", "hidden"),
            ("Hi \u202eereht\n", "hidden"),
            ("Hi\u00a0there\n", "hidden"),
            ("Hi\u2029there\n", "hidden"),
            ("Tab\tseparated\n", "hidden"),
        ):
            with self.assertRaisesRegex(AssertionError, reason, msg=ascii(text[:40])):
                check_text(text)

    def test_file_names(self) -> None:
        for name in _GOOD_NAMES:
            self.assertEqual(classify(_upload(name=name)), "upload text file", name)
        for name in _BAD_NAMES:
            with self.assertRaises(AssertionError, msg=name):
                classify(_upload(name=name))

    def test_one_save_per_run_and_a_check_first(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        for phrase in (
            "One file per Run, even when the user agreed to two files together.",
            'Right before the save, in the same Run, run "check name" with the same FOLDER_ID and'
            " NAME.",
            'Send exactly one "upload text file" with the agreed FOLDER_ID, NAME and TEXT and'
            " UPLOAD_CONFIG.",
            "then `.txt` or `.md`, at most 100 characters in all",
        ):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
