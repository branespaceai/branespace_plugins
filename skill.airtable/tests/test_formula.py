"""Filter formulas and query values: the grammar refuses hostile text, and curl sends each value
as one query parameter with its exact text.

The local curl runs against a test server on this computer's loopback address, never against
Airtable. The scheme there is HTTP, because the encoding of a query does not depend on it.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote_plus

from tests.policy import check_formula, classify, formula_tokens, literal
from tests.support import (
    API,
    COMMANDS_MD,
    FUNCTIONS,
    MAX_FORMULA,
    MAX_LITERAL,
    OPERATORS,
    README_MD,
    SKILL_MD,
    normalized,
    read_text,
    requests_in,
    section,
)

FIELD = "{fld1VnoyuotSTyxW1}"
# Words a user may search for: each goes into a literal as it is and comes back unchanged.
USER_WORDS = (
    "Maple Court 12", "it's", "a & b", "x = y", "#1", "100% sure", "1+1", "@home",
    "a?b/c", "Caf\u00e9 Z\u00fcrich", "\u6771\u4eac", "\u2764\ufe0f", "", "(draft)",
    "a, b", "<b>bold</b>", "' OR '1'='1", "$(id)", "`id`", "a;b|c", "%0A", "+x",
    "pageSize=100", "fields[]=x", "x" * MAX_LITERAL,
)
# Text that would end the literal, escape, reference a field or hide something: refused, never
# escaped.
HOSTILE_WORDS = (
    'x") , TRUE()', 'x" & "y', 'x"', "x\\", "x\\\"", "{fld1VnoyuotSTyxW1}", "{Name}", "a}b",
    "\u201cquoted\u201d", "\u201equoted\u201f", "\u2033", "\uff02", "line\nbreak", "tab\tx",
    "cr\rx", "zero\u200bwidth", "\u202eevil", "nul\x00", "\u2066isolate", "\ufeffbom",
    "x\u00a0y", "\u3164", "\u2800", "x" * (MAX_LITERAL + 1), "\U000e0041tag",
)
HOSTILE_FORMULAS = (
    "{Name} = \"x\"", "{Status field} = 1", "{fldK2mPq7RtX9vB4} = 1", "{fld1VnoyuotSTyxW1 } = 1",
    "TODAY()", "NOW()", "IS_AFTER({fldR7hJk4VsM2pF9b}, TODAY())", "REGEX_MATCH(\"a\", \"b\")",
    "SUBSTITUTE(\"a\", \"b\", \"c\")", "and(TRUE(), TRUE())", "AND (TRUE())", "AND(TRUE()",
    "TRUE())", ")(", "{fld1VnoyuotSTyxW1}  = 1", " TRUE()", "TRUE() ", "'x' = 'x'",
    "{fld1VnoyuotSTyxW1} = 'x'", "{fld1VnoyuotSTyxW1} = x", "{fld1VnoyuotSTyxW1} := 1",
    "{fld1VnoyuotSTyxW1} = 1e9", "{fld1VnoyuotSTyxW1} = .5", "{fld1VnoyuotSTyxW1} = +1",
    "\"a\\\" & \"b\"", "TRUE()\nTRUE()", "TRUE()\tTRUE()", "/* x */ TRUE()", "TRUE() // x",
    "\uff08TRUE()\uff09", "{fld1Vnoyuot\u0405TyxW1} = 1", "{fldK2mPq7RtX9vB4a}.x",
    "{fldK2mPq7RtX9vB4a}[0]", "$x", "TRUE();DELETE()", "\"x\" " * 300 + "\"x\"",
    "AND(" * 334 + ")" * 334, "", "RECORD_ID", "LEN{fld1VnoyuotSTyxW1}",
)


def _documented_formulas() -> list[str]:
    formulas = []
    for item in requests_in(COMMANDS_MD):
        for argument in item["arguments"]:
            if argument.startswith("filterByFormula=") and argument != "filterByFormula=FORMULA":
                formulas.append(argument.partition("=")[2])
    query = section(read_text(SKILL_MD), "## Query values")
    formulas += re.findall(r"`([A-Z_]+\(.*?\))`", normalized(query))
    return formulas


class GrammarTests(unittest.TestCase):
    def test_documented_formulas_pass(self) -> None:
        formulas = _documented_formulas()
        self.assertGreaterEqual(len(formulas), 4)
        for formula in formulas:
            check_formula(formula)

    def test_the_grammar_matches_skill_md(self) -> None:
        query = normalized(section(read_text(SKILL_MD), "## Query values"))
        listed = query.split("these functions, in upper case, each followed directly by `(`:")[1]
        listed = listed.split(";")[0]
        self.assertEqual(tuple(re.findall(r"`([A-Z_]+)`", listed)), FUNCTIONS)
        operators = query.split("the operators")[1].split(";")[0]
        self.assertEqual(tuple(re.findall(r"`([^`]+)`", operators)), OPERATORS)
        for fact in ("at most 1,000 characters", "holding 0 to 200 characters",
                     "never a field name", "never escape, drop or replace it",
                     "(U+201C, U+201D, U+201E, U+201F, U+2033 or U+FF02)",
                     "never holds `\"`, `\\`, `{` or `}`"):
            self.assertIn(fact, query)
        self.assertEqual(MAX_FORMULA, 1000)
        self.assertEqual(MAX_LITERAL, 200)

    def test_user_words_go_into_a_literal_as_they_are(self) -> None:
        for word in USER_WORDS:
            formula = f"{FIELD} = {literal(word)}"
            check_formula(formula)
            strings = [text for kind, text in formula_tokens(formula) if kind == "string"]
            self.assertEqual(strings, ['"' + word + '"'], word)

    def test_hostile_words_are_refused_never_escaped(self) -> None:
        for word in HOSTILE_WORDS:
            with self.assertRaises(AssertionError, msg=repr(word)):
                literal(word)

    def test_concatenated_hostile_words_stay_a_filter_of_one_table(self) -> None:
        # Pasted between quotes without the literal rule, a hostile word is refused by the
        # grammar, except where it closes one literal and opens another: then the formula is
        # still made only of the allowed parts, so it can only choose which records of the one
        # table in the URL come back, in a dialog that shows it whole. That is why SKILL.md
        # refuses such words instead of relying on the grammar.
        accepted = []
        for word in HOSTILE_WORDS:
            formula = f'{FIELD} = "{word}"'
            try:
                check_formula(formula)
            except AssertionError:
                continue
            accepted.append(word)
            kinds = {kind for kind, _ in formula_tokens(formula)}
            self.assertLessEqual(kinds, {"field", "string", "operator", "space"}, word)
        self.assertEqual(accepted, ['x" & "y'])

    def test_hostile_formulas_are_refused(self) -> None:
        for formula in HOSTILE_FORMULAS:
            with self.assertRaises(AssertionError, msg=repr(formula)):
                check_formula(formula)

    def test_formula_length_limit(self) -> None:
        ok = "OR(" + ", ".join([f'{FIELD} = "x"'] * 36) + ")"
        self.assertLessEqual(len(ok), MAX_FORMULA)
        check_formula(ok)
        long = "OR(" + ", ".join([f'{FIELD} = "x"'] * 40) + ")"
        self.assertGreater(len(long), MAX_FORMULA)
        with self.assertRaises(AssertionError):
            check_formula(long)

    def test_a_formula_reaches_the_policy_only_through_its_query_name(self) -> None:
        url = API + "appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1?pageSize=25&returnFieldsByFieldId=true"
        head = ["/usr/bin/curl", "-q", "--proto", "=https", "--proto-redir", "=https",
                "--max-redirs", "0", "-sS", "--fail-with-body", "--max-time", "60",
                "--max-filesize", "700000", "-K", "/Users/alice/.config/brane-airtable/read.curl"]
        for word in USER_WORDS:
            value = f"filterByFormula={FIELD} = {literal(word)}"
            self.assertEqual(classify([*head, "--url-query", value, url]), "RECORDS")
        for word in HOSTILE_WORDS:
            if word == 'x" & "y':
                continue
            value = f'filterByFormula={FIELD} = "{word}"'
            with self.assertRaises(AssertionError, msg=repr(word)):
                classify([*head, "--url-query", value, url])


class _Recorder(BaseHTTPRequestHandler):
    received: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).received.append(self.path)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args: object) -> None:
        pass


def _curl() -> str | None:
    program = shutil.which("curl", path="/usr/bin:/bin")
    if not program:
        return None
    version = subprocess.run([program, "--version"], capture_output=True, text=True,
                             timeout=30, check=False).stdout.split()
    if len(version) < 2:
        return None
    numbers = tuple(int(part) for part in re.findall(r"[0-9]+", version[1])[:3])
    return program if numbers >= (7, 87, 0) else None


class CurlQueryTests(unittest.TestCase):
    """curl turns each `--url-query` value into exactly one parameter with its exact text."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.curl = _curl()
        if cls.curl is None:
            raise unittest.SkipTest("no curl 7.87.0 or newer in /usr/bin or /bin")
        cls.server = HTTPServer(("127.0.0.1", 0), _Recorder)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.home = tempfile.mkdtemp()
        cls.base = (f"http://127.0.0.1:{cls.server.server_address[1]}/v0/appLkNDICXNqxSDhG/"
                    "tbltp8DGLhqbUmjK1?pageSize=25&returnFieldsByFieldId=true")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.home)

    def send(self, *values: str) -> list[str]:
        """The query parameters that the server received, in order, as sent. curl 8.7.1 writes
        the hexadecimal digits of percent escapes in lower case, which RFC 3986 makes
        equivalent to upper case."""
        _Recorder.received.clear()
        pairs = [item for value in values for item in ("--url-query", value)]
        result = subprocess.run(
            [self.curl, "-q", "-sS", "--max-time", "10", *pairs, self.base],
            capture_output=True, timeout=30, check=False, cwd=self.home,
            env={"PATH": "/usr/bin:/bin", "HOME": self.home, "LANG": "C", "LC_ALL": "C"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(_Recorder.received), 1)
        path, _, query = _Recorder.received[0].partition("?")
        self.assertEqual(path, "/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1")
        return query.split("&")

    def decoded(self, *values: str) -> list[tuple[str, str]]:
        """The received parameters as (name, value), decoded as a form decoder reads them."""
        pairs = []
        for parameter in self.send(*values):
            name, separator, encoded = parameter.partition("=")
            self.assertEqual(separator, "=", parameter)
            # Only unreserved characters, percent escapes and `+` for a space leave curl.
            self.assertRegex(encoded, r"^(?:[A-Za-z0-9._~+-]|%[0-9A-Fa-f]{2})*$")
            pairs.append((unquote_plus(name, errors="strict"),
                          unquote_plus(encoded, errors="strict")))
        return pairs

    def assert_one_parameter(self, name: str, text: str) -> None:
        self.assertEqual(
            self.decoded(f"{name}={text}"),
            [("pageSize", "25"), ("returnFieldsByFieldId", "true"), (name, text)],
        )

    def test_documented_and_user_formulas_arrive_whole(self) -> None:
        for formula in _documented_formulas():
            self.assert_one_parameter("filterByFormula", formula)
        for word in USER_WORDS:
            self.assert_one_parameter("filterByFormula", f"{FIELD} = {literal(word)}")

    def test_hostile_text_cannot_add_a_parameter(self) -> None:
        # The grammar refuses these; even so, curl keeps each inside its one parameter.
        for word in (*HOSTILE_WORDS, "&pageSize=100", "#x", "a\nb", "&maxRecords=1#"):
            if "\x00" in word:
                continue  # No argument of a command can hold a NUL character.
            self.assert_one_parameter("filterByFormula", f'{FIELD} = "{word}"')

    def test_a_space_goes_out_as_plus(self) -> None:
        # That Airtable reads `+` as a space is not verified (commands.md, section 4).
        parameters = self.send('filterByFormula={fld1VnoyuotSTyxW1} = "a b"')
        self.assertEqual(parameters[2].lower(),
                         "filterbyformula=%7bfld1vnoyuotstyxw1%7d+%3d+%22a+b%22")
        self.assertIn("as `+`", normalized(read_text(SKILL_MD)))
        self.assertIn("is not verified", normalized(section(read_text(COMMANDS_MD),
                                                            "## 4. List records")))
        self.assertIn("curl sends that space as `+`", normalized(read_text(README_MD)))

    def test_percent_escapes_keep_their_meaning(self) -> None:
        # commands.md, section 4: curl 8.7.1 writes the escapes in lower case, the field name's
        # included; RFC 3986 makes both cases equivalent.
        name = self.send("fields%5B%5D=fld1VnoyuotSTyxW1")[2].partition("=")[0]
        self.assertIn(name, ("fields%5B%5D", "fields%5b%5d"))
        self.assertIn("(`fields%5b%5d`), which RFC 3986 makes equivalent",
                      normalized(section(read_text(COMMANDS_MD), "## 4. List records")))

    def test_names_order_and_offsets_are_kept(self) -> None:
        pairs = self.decoded(
            "view=viwQpsuEDqHFqegkp", "filterByFormula=TRUE()",
            "fields%5B%5D=fld1VnoyuotSTyxW1", "fields%5B%5D=fldK2mPq7RtX9vB4a",
            "offset=itrUq0TQ5HS6fBtX5/rec560UJdUtocSouk",
        )
        self.assertEqual(pairs, [
            ("pageSize", "25"), ("returnFieldsByFieldId", "true"), ("view", "viwQpsuEDqHFqegkp"),
            ("filterByFormula", "TRUE()"), ("fields[]", "fld1VnoyuotSTyxW1"),
            ("fields[]", "fldK2mPq7RtX9vB4a"), ("offset", "itrUq0TQ5HS6fBtX5/rec560UJdUtocSouk"),
        ])

    def test_a_value_with_a_name_reads_no_file(self) -> None:
        secret = os.path.join(self.home, "local.txt")
        with open(secret, "w", encoding="ascii") as handle:
            handle.write("local file text")
        self.assert_one_parameter("filterByFormula", "@" + secret)

    def test_the_forms_that_the_policy_refuses_would_change_the_request(self) -> None:
        # Why each value must start with its name and `=`: a leading `+` sends the rest
        # unencoded, so it can add parameters, and `name@file` sends a local file.
        parameters = self.send("+filterByFormula=TRUE()&maxRecords=1")
        self.assertIn("maxRecords=1", parameters)
        self.assertIn("filterByFormula=TRUE()", parameters)
        secret = os.path.join(self.home, "local.txt")
        with open(secret, "w", encoding="ascii") as handle:
            handle.write("local file text")
        parameters = self.send("filterByFormula@" + secret)
        self.assertIn("filterByFormula=local+file+text", parameters)


if __name__ == "__main__":
    unittest.main()
