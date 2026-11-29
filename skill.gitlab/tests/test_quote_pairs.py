"""No title or body holds two quotation marks with only spaces between them.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a body such as `x" "--repo=https://gitlab.com/other/project` can look like
the end of one argument and the start of another. Typographic quotes show without a backslash, so
they make such a pair look more real rather than less, and the documents never offer them as the
fix. Quotes around words and in code stay, so Markdown bodies keep `"`. The rule is skill.github's,
ported unchanged.
"""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    QUOTE_MARKS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    classify,
    normalized,
    quote_pair,
    read_text,
)

_REPO = "--repo=https://HOST/PROJECT"
_MARKER = "\n\n<!-- branespace-gitlab:20261127-1430-kqzv -->"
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
# Markdown bodies that keep `"`: code with quoted keys and lists, and quotes on separate lines.
_CODE = (
    '```json\n{"key": "value", "list": ["a", "b"]}\n```',
    'Run `git commit -m "Fix the crash"` again.',
    '"a"\n"b"',
)
# The remedy of the curl skills' JSON-body rule. In a CLI argument it would make a pair look more
# real, so no document of this skill offers it.
_WRONG_FIX = (
    "suggest typographic quotes",
    "typographic quotes instead",
    "typographic or single quotes instead",
    "use typographic",
)


def _writes(title: str = "TITLE", body: str = "Thanks.") -> dict[str, tuple[str, ...]]:
    """The three writes, each with the given title or body."""
    return {
        "create issue": (
            "GLAB", "issue", "create", _REPO, "--title=" + title, "--description=" + body + _MARKER,
        ),
        "note on issue": ("GLAB", "issue", "note", "17", _REPO, "--message=" + body + _MARKER),
        "note on merge request": (
            "GLAB", "mr", "note", "create", "17", _REPO, "--message=" + body + _MARKER,
            "--resolvable=false",
        ),
    }


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"x{pair}--repo=https://x"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        # A line break or a tab between two quotes shows as `\n` or `\t` in the dialog.
        for text in (*_ORDINARY, *_CODE, '"a"\t"b"'):
            self.assertIsNone(quote_pair(text), ascii(text))

    def test_a_pair_in_a_title_or_body_is_rejected(self) -> None:
        for pair in _PAIRS:
            value = f"x{pair}--repo=https"
            requests = (
                _writes(title=value)["create issue"],
                *_writes(body=value).values(),
                *_writes(body=f"First line.\n{value}").values(),
            )
            for arguments in requests:
                with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(arguments)):
                    classify(arguments)

    def test_ordinary_quotes_and_code_are_accepted(self) -> None:
        for text in _ORDINARY:
            self.assertEqual(classify(_writes(title=text)["create issue"]), "create issue", text)
        for text in (*_ORDINARY, *_CODE):
            for label, arguments in _writes(body=text).items():
                self.assertEqual(classify(arguments), label, text)

    def test_the_documented_examples_are_pairs(self) -> None:
        # Each example the documents give is a pair by the tests' measure, written as the text
        # holds it or, after a backslash, as the dialog shows it.
        examples = {
            SKILL_MD: ('`" "`', "`' '`", '`x" "--repo=...`'),
            COMMANDS_MD: ('`" "`',),
            SAFETY_MD: ('`x" "--repo=...`', '`x\\" \\"--repo=...`', '`\\" \\"`'),
            README_MD: ('`" "`', '`\\" \\"`'),
            AGENTS_MD: ('`" "`',),
        }
        for path, spans in examples.items():
            text = read_text(path)
            for span in spans:
                self.assertIn(span, text, path.name)
                self.assertIsNotNone(quote_pair(span.strip("`").replace('\\"', '"')), span)
        for span in ('`"word"`', '`["a", "b"]`'):
            self.assertIn(span, read_text(SKILL_MD))
            self.assertIsNone(quote_pair(span), span)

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
