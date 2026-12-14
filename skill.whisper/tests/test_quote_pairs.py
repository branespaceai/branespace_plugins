"""No path holds an ASCII double quote or two quotation marks with only spaces between them.

The approval dialog shows each argument in double quotes, one space apart, and a `"` inside an
argument as `\\"`, so a file name such as `x" "--model` can look like the end of one argument and
the start of another. Typographic quotes and other look-alikes show without a backslash. The
GitHub skill keeps such pairs out of its write texts; this skill keeps them out of its paths.
Apostrophes in ordinary names, such as `Bob's memo.m4a`, stay allowed.
"""

from __future__ import annotations

import unittest

from tests.support import (
    CHECK_OPTION,
    FORMAT_WHITELIST,
    LS,
    QUOTE_MARKS,
    README_MD,
    SKILL_MD,
    WAV_SUFFIX,
    classify,
    normalized,
    quote_pair,
    read_text,
)

_FOLDER = "/Users/alice/Recordings"
_SPACE = " "
# Pairs that can look like an argument boundary: ASCII, single, typographic, mixed and look-alike
# quotes, two spaces, a no-break or ideographic space, a line separator and an invisible
# character beside the space.
_PAIRS = (
    '" "',
    "' '",
    '"  "',
    chr(0x201D) + _SPACE + chr(0x201C),
    chr(0x201C) + _SPACE + chr(0x201D),
    '" ' + chr(0x201C),
    chr(0x2019) + _SPACE + chr(0x2018),
    chr(0xFF02) + _SPACE + chr(0xFF02),
    chr(0x2033) + _SPACE + chr(0x2033),
    chr(0x02BA) + _SPACE + chr(0x02BA),
    chr(0x05F4) + _SPACE + chr(0x05F4),
    chr(0x3003) + _SPACE + chr(0x3003),
    chr(0xBB) + _SPACE + chr(0xAB),
    "'" + chr(0xA0) + "'",
    "'" + chr(0x3000) + "'",
    "'" + chr(0x2028) + "'",
    "' " + chr(0x200B) + " '",
)
# Quotes that cannot look like a boundary: an apostrophe inside a word, quotes around words, two
# quotes with nothing between them, and a lone quote between spaces.
_ORDINARY = (
    "Bob's memo",
    "Don't Panic",
    "rock 'n' roll",
    chr(0x201C) + "Q3" + chr(0x201D) + " review",
    "a ' b",
    "it''s",
)


def _requests(name: str) -> tuple[tuple[str, ...], ...]:
    """One request of each form with the name in a path it checks, reads or writes."""
    return (
        (LS, CHECK_OPTION, f"{_FOLDER}/{name}.m4a"),
        (LS, CHECK_OPTION, f"{_FOLDER}/{name}"),
        ("WHISPER", "--model", "MODEL", "--language", "auto", "--duration", "600000",
         "--output-txt", "--output-file", f"{_FOLDER}/{name}", "--file", f"{_FOLDER}/a.mp3"),
        ("WHISPER", "--model", "MODEL", "--language", "auto", "--duration", "600000",
         "--output-srt", "--output-file", f"{_FOLDER}/a", "--file", f"{_FOLDER}/{name}.wav"),
        ("FFMPEG", "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-protocol_whitelist",
         "file", "-format_whitelist", FORMAT_WHITELIST, "-t", "600", "-i",
         f"{_FOLDER}/{name}.mp4", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
         f"{_FOLDER}/a{WAV_SUFFIX}"),
        ("FFMPEG", "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-protocol_whitelist",
         "file", "-format_whitelist", FORMAT_WHITELIST, "-t", "600", "-i",
         f"{_FOLDER}/a.mp4", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
         f"{_FOLDER}/{name}{WAV_SUFFIX}"),
    )


class QuotePairTests(unittest.TestCase):
    def test_every_kind_of_pair_is_found(self) -> None:
        for pair in _PAIRS:
            self.assertEqual(quote_pair(f"x{pair}--model"), pair, ascii(pair))
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"a{mark} {mark}b"), f"{mark} {mark}", ascii(mark))

    def test_ordinary_quotes_are_no_pair(self) -> None:
        for text in (*_ORDINARY, "a'\t'b", "a'\n'b"):
            self.assertIsNone(quote_pair(text), ascii(text))

    def test_a_pair_in_any_path_is_rejected(self) -> None:
        for pair in _PAIRS:
            for arguments in _requests(f"x{pair}--model"):
                with self.assertRaises(AssertionError, msg=ascii(arguments)):
                    classify(arguments)
        # Pairs without an ASCII double quote or a hidden character fail on the pair itself.
        for pair in (chr(0x201D) + _SPACE + chr(0x201C), "' '", "'" + chr(0xA0) + "'"):
            for arguments in _requests(f"x{pair}y"):
                with self.assertRaisesRegex(AssertionError, "quote pair", msg=ascii(arguments)):
                    classify(arguments)

    def test_an_ascii_double_quote_is_rejected_on_its_own(self) -> None:
        for arguments in _requests('The "best" take'):
            with self.assertRaisesRegex(AssertionError, "double quote", msg=arguments):
                classify(arguments)

    def test_ordinary_names_are_accepted(self) -> None:
        for name in _ORDINARY:
            for arguments in _requests(name):
                classify(arguments)

    def test_the_documents_state_the_rule(self) -> None:
        self.assertIn(
            "never holds `\"`, two quotation marks of any kind with only spaces between them",
            normalized(read_text(SKILL_MD)),
        )
        readme = normalized(read_text(README_MD))
        self.assertIn(
            "So the skill refuses paths that hold invisible or bidirectional characters, `\"`, or "
            "two quotation marks of any kind with only spaces between them, which in the dialog can "
            "look like the end of one argument and the start of another.",
            readme,
        )
        # Only the programs' and the model's paths are ASCII: the README claims no more.
        self.assertIn(
            "Look-alike letters from other alphabets are refused only in the paths of the programs "
            "and the model, whose names are ASCII; recording, folder and file names may hold them, "
            "so read unusual names with care.",
            readme,
        )
        self.assertNotIn("refuses paths that hold them", readme)


if __name__ == "__main__":
    unittest.main()
