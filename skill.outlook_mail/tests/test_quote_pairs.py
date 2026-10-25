"""No draft text holds two quotation marks with only spaces between them.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a draft whose subject is `Re: x" "--account=outlook-read` can look like it
ends there and is followed by another argument. Typographic quotes show without a backslash, so
they make such a pair look more real rather than less, and the documents never offer them as the
fix.
"""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DRAFT_PREFIX,
    QUOTE_MARKS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    check_mime,
    classify,
    normalized,
    quote_pair,
    read_text,
)

_CREATE = ("msgraph", "message", "create", "--folder=drafts", "--")
_HEAD = (
    "From: you@example.com\nTo: alice@example.com\nSubject: SUBJECT\n"
    "MIME-Version: 1.0\nContent-Type: text/plain; charset=utf-8\n"
    "Content-Transfer-Encoding: 8bit\n\n"
)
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


def _mime(subject: str = "Hello", body: str = "Hi Alice") -> str:
    return _HEAD.replace("SUBJECT", subject) + body + "\n"


def _reply(parent: str) -> str:
    headers = f"Subject: Re: Hello\nIn-Reply-To: {parent}\nReferences: {parent}\n"
    return _HEAD.replace("Subject: SUBJECT\n", headers) + "Hi\n"


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"Re: x{pair}--account=x"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        # A line break or a tab between two quotes shows as `\n` or `\t` in the dialog.
        for text in (*_ORDINARY, '"a"\n"b"', '"a"\t"b"'):
            self.assertIsNone(quote_pair(text), ascii(text))

    def test_a_pair_anywhere_in_the_draft_is_rejected(self) -> None:
        for pair in _PAIRS:
            value = f"x{pair}--account=outlook-read"
            for mime in (
                _mime(subject=f"Re: {value}"),
                _mime(body=f"See {value}"),
                _mime(body=f"Line one\n{value}\nLine three"),
                _HEAD.replace("alice@example.com", f"a{pair}b@example.com") + "Hi\n",
                _reply(f"<a{pair}b@example.com>"),
            ):
                with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(mime)):
                    check_mime(mime)
        with self.assertRaisesRegex(AssertionError, "quote pair"):
            classify(DRAFT_PREFIX + _CREATE + (_mime(subject='Re: x" "--account=outlook-read'),))

    def test_ordinary_quotes_in_a_draft_are_accepted(self) -> None:
        for text in _ORDINARY:
            check_mime(_mime(subject=text))
            self.assertEqual(classify(DRAFT_PREFIX + _CREATE + (_mime(body=text),)), "create draft")
        check_mime(_mime(body='"a"\n"b"'))
        # A Message-ID may hold a quote, since it never holds a space.
        check_mime(_reply('<"a"@example.com>'))

    def test_the_documented_examples_are_pairs(self) -> None:
        # Each example the documents give is a pair by the tests' measure, written as the text
        # holds it or, after a backslash, as the dialog shows it.
        examples = {
            SKILL_MD: ('`" "`', "`' '`", '`Re: x" "--account=...`'),
            COMMANDS_MD: ('`" "`',),
            SAFETY_MD: ('`Re: x" "--account=...`', '`Re: x\\" \\"--account=...`', '`\\" \\"`'),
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
        sibling = (
            "If the user's text has one, Suggest Typographic Quotes, such as U+201C and U+201D, "
            "or single quotes instead, and say so in the review."
        )
        self.assertTrue([wrong for wrong in _WRONG_FIX if wrong in sibling.lower()])


if __name__ == "__main__":
    unittest.main()
