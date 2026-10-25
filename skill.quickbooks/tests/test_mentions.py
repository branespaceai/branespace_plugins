"""The approval checklist, the exit codes, the fenced blocks and every place a document names a
forbidden curl option, route, host or body key."""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    bullets,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    normalized,
    read_text,
    section,
)
from tests.test_sentinels import NO_OTHER_WRITE, NOTHING_SENT, REFUSED, UNKNOWN_RESULTS

# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-X": 1, "-d": 1, "-F": 1, "-T": 1, "-o": 1, "-O": 1, "-v": 1, "--trace": 1, "-D": 1,
        "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "-G": 1, "-g": 1, "--url": 1,
        "--variable": 1, "--retry": 1, "--next": 1, "/send": 1, "/pdf": 1,
        "operation=void": 1, "operation=delete": 1, "/upload": 1, "/batch": 1, "/cdc": 1,
    }
)
# The developer portal and the Playground, where the user creates the app and gets tokens, and
# the localhost address of the sandbox sign-in, named in setup steps 2 and 6, and the
# Playground's redirect URI for Production keys in step 6.
_SETUP_MENTIONS = Counter({"developer.intuit.com": 3, "http://": 2})
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, route, host, scheme or body key. Each one is a prohibition, an approval check or a
# setup step. Adding a mention anywhere else, for example "add `-v` to see the headers", fails.
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # The TLS row of the exit codes, and the body keys a create never sends.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1, "`TaxCodeRef`": 1,
                          "`EmailStatus`": 1, "`BillEmail`": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    SETUP_MD: _SETUP_MENTIONS,
    README_MD: _CHECKLIST_MENTIONS + _SETUP_MENTIONS,
    # No credential handling by the Agent: never `-v` or `--trace`.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1}),
    CATALOG_JSON: Counter(),
}


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in section(read_text(COMMANDS_MD), "## Exit codes and failures").splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


def _second_person(text: str) -> str:
    """Map the safety page's "they" and "their" to the README's "you" and "your"."""
    return re.sub(r"\btheir\b", "your", re.sub(r"\bthey\b", "you", text))


class ChecklistTests(unittest.TestCase):
    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        readme = bullets(section(read_text(README_MD), "## Approving each command"))
        safety = bullets(section(read_text(SAFETY_MD), "## What the user checks before approving"))
        self.assertEqual(readme, [_second_person(item) for item in safety])
        self.assertEqual(len(readme), 8)
        joined = " ".join(readme)
        for argument in (*PREFIX[1:15], *PREFIX[16:]):
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "the executable is `/usr/bin/env` and the first argument is the curl path from the "
            "setup message",
            "the next seventeen arguments are exactly",
            "a config file from the setup message, `-H` and `Accept: application/json`, in that "
            "order and each once, with `-q` first",
            "the config file is your home folder, such as `/Users/alice`, followed directly by "
            "`/.config/brane-quickbooks/`, then `sandbox-` or `production-`, the realm ID and "
            "`.curl`",
            "`https://sandbox-quickbooks.api.intuit.com/v3/company/` with a `sandbox-` config "
            "file or `https://quickbooks.api.intuit.com/v3/company/` with a `production-` one, "
            "then the realm ID of that config file's name",
            "nothing follows it, and there is no `?`, `#`, `%`, `[`, `]`, `{` or `}`",
            "the last `--url-query` value is `minorversion=75`",
            "a report's values are the dates you gave, at most 184 days counting both",
            "a write goes to `estimate` on the sandbox host with a `sandbox-` config file, never "
            "a `production-` one",
            "`requestid=` and a new ID of 36 lower-case hexadecimal digits and hyphens",
            "`\"sparse\":true` right after the `SyncToken`",
            "whose `PrivateNote` starts with `[brane ` and the same request ID",
            "the body holds exactly the values you agreed to in the conversation",
            "text in it has no `\"` inside it and no three spaces or three `\\n` in a row",
            "a write is the only one in its Run and comes right after the reads that its review "
            "needs in that Run",
            "until you have had it checked and asked for it again",
            "no `@` or `+` in place of a `--url-query` value's name",
            "no `NAME=value` before the curl path, no `python3` or helper anywhere",
            "and no host but the two QuickBooks API hosts",
            "there are only the form's own `--url-query` pairs",
            "alone for the company, the preferences or a record",
            "a write has exactly two, `requestid=` and then `minorversion=75`, with nothing "
            "between them",
            "`/upload`, `/batch` or `/cdc` in any argument",
            "an edit the estimate, its `SyncToken` and the new message to the customer, private "
            "note or expiration date",
            "unit price and amount, the message to the customer and the private note",
        ):
            self.assertIn(phrase, joined)
        for path, deny in ((README_MD, "Deny anything else"),
                           (SAFETY_MD, "They should deny anything else")):
            self.assertIn(deny + ", including any `/bin/sh` command: the skill never uses a "
                          "shell.", normalized(read_text(path)))


class ExitCodeTests(unittest.TestCase):
    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("check that the reply is the expected one", rows["0"])
        self.assertIn("a `Fault` or anything else, such as a redirect page, is a failure",
                      rows["0"])
        invalid = _row("22, HTTP 400")
        for phrase in ("5010 (the estimate changed since it was read)", "6070", "610",
                       "600 means a request ID that exists already",
                       "A write refused with a `Fault` whose code is not 600 changed nothing "
                       "(inferred).", "with the user's agreement to the change",
                       "closing paragraph"):
            self.assertIn(phrase, invalid)
        token = _row("22, HTTP 401")
        for phrase in ("expired or was revoked", "the helper's refresh in their own terminal",
                       "Never ask for a token", "run COMPANY again"):
            self.assertIn(phrase, token)
        forbidden = _row("22, HTTP 403")
        for phrase in ("code 3100", "the other environment (inferred)",
                       "Tell the user and run COMPANY again",
                       "Never try the other host, another company or wider access",
                       "closing paragraph"):
            self.assertIn(phrase, forbidden)
        self.assertIn("not proof that a write never happened", _row("22, HTTP 404"))
        limited = _row("22, HTTP 429")
        for phrase in ("500 a minute per company or 10 a second per company and app",
                       "monthly limit of production reads", "Never retry by yourself",
                       "at least 60 seconds", "closing paragraph"):
            self.assertIn(phrase, limited)
        self.assertIn("Never retry by yourself", _row("22, HTTP 500"))
        self.assertIn("closing paragraph", _row("22, any other status"))
        self.assertIn("Nothing was sent", rows["2"])
        self.assertIn("older than 7.87.0", rows["2"])
        self.assertIn("Nothing was sent (inferred)", rows["6 or 7"])
        self.assertIn("Never look for it yourself", rows["26"])
        self.assertIn("Act on the exit code, not on stderr text", rows["26"])
        self.assertIn("90 seconds", rows["28"])
        self.assertIn("Never add `-k`", _row("35 or 60"))
        self.assertIn("closing paragraph", _row("18, 52, 55, 56 or 92"))
        oversized = _row("63")
        for phrase in ("`MAXRESULTS 5` form, or a shorter report period", "closing paragraph",
                       "Never use, quote or summarize that output, or treat it as complete."):
            self.assertIn(phrase, oversized)
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        write = closing.split("For a write:", 1)[1]
        self.assertIn(NOTHING_SENT, write)
        refused, unknown = write.split("is an unknown outcome", 1)
        self.assertIn(REFUSED + " means that QuickBooks refused it and changed nothing "
                      "(inferred)", refused)
        self.assertIn("including " + UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without "
                      "a `Fault`", unknown)
        self.assertNotIn("launch failed", unknown)
        for phrase in (NO_OTHER_WRITE + " in this Run", "Follow section 8"):
            self.assertIn(phrase, unknown)

    def test_failures_and_writes_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in ("Exit code 22 means an HTTP error, with QuickBooks' error body on stdout.",
                       "HTTP 404: not found, which is not proof that a write never happened.",
                       "Never retry by yourself; tell the user to wait at least 60 seconds.",
                       "A read may then run again only as a new approved command.",
                       "After a write it is an unknown outcome.",
                       "do not retry it with options added, removed or changed"):
            self.assertIn(phrase, failures)
        for heading in ("## Editing an estimate", "## Creating an estimate"):
            steps = normalized(section(read_text(SKILL_MD), heading))
            self.assertIn(NOTHING_SENT, steps)
            self.assertIn(REFUSED, steps)
            not_applied = steps.split("**Not applied.**")[1].split("**Unknown outcome.**")[0]
            for code in ("429", "5xx", "500", "code 600 ", "404"):
                self.assertNotIn(code, not_applied, heading)
        editing = normalized(section(read_text(SKILL_MD), "## Editing an estimate"))
        self.assertIn(UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without a `Fault`, exit "
                      "code 0 with a reply that is not the expected `Estimate`, deadline exceeded "
                      "or cut-off output", editing)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn(REFUSED + " means refused", agents)


class MentionTests(unittest.TestCase):
    def test_forbidden_forms_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "add `-v` to see the headers", "then run curl -o out.json", "`--trace-ascii`",
            "use `-G` to move the query", "use `-g` for the brackets", "use `-L` to follow",
            "`--retry 3`", "`-I`", "`-X DELETE`", "post to /send", "fetch the /pdf",
            "the /upload route", "try /attachable", "use /batch", "read /cdc",
            "operation=delete", "operation=void", "reports/GeneralLedger",
            "the AgedReceivables report", "a ProfitAndLossDetail", "TransactionList",
            "use oauth.platform.intuit.com", "open appcenter.intuit.com",
            "call developer.api.intuit.com", "ai-inc.quickbooks.intuit.com", "c50.qbo.intuit.com",
            "open file:///etc/passwd", "send it to http://example.com", "a data: link",
            "`--json @body.json`", "`-H @headers.txt`", "`--url-query @query.txt`",
            "set `EmailStatus`", "add `BillEmail`", "use `TaxCodeRef`", "`TxnTaxDetail`",
            "`ProjectRef`", "`GlobalTaxCalculation`", "`sendTo`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `-H` `--url-query` `--json`",
            "run `command -v curl` and `curl --version`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://sandbox-quickbooks.api.intuit.com/v3/company/` and "
            "`https://quickbooks.api.intuit.com/v3/company/`",
            "`companyinfo/`, `preferences`, `query`, `reports/`, `ProfitAndLoss`, `estimate`",
            "`CustomerMemo`, `PrivateNote`, `ExpirationDate`, `TxnDate`, `CustomerRef`, `Line`",
            "`TxnStatus` `Pending`, `LinkedTxn`, `DocNumber`, `SyncToken`, `sparse`",
            "read-only, non-inventory, sub-customer, `CurrencyRef` `USD`, `minorversion=75`",
            "```sh\ncurl -v -H x https://oauth.platform.intuit.com/send\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class FenceTests(unittest.TestCase):
    def test_fenced_blocks_use_only_the_languages_each_document_needs(self) -> None:
        # forbidden_mentions() skips fence bodies, so every fence must be one the tests pin.
        languages = {
            SKILL_MD: ({"json", "text"}, {"json": 2, "text": 4}),
            COMMANDS_MD: ({"json"}, {}),
            SAFETY_MD: (set(), {}),
            SETUP_MD: ({"sh", "text"}, {"text": 1}),
            README_MD: ({"sh", "text"}, {"text": 2}),
            AGENTS_MD: ({"sh"}, {"sh": 1}),
        }
        for path, (allowed, counts) in languages.items():
            text = read_text(path)
            found = fence_languages(text)
            self.assertEqual(fence_markers(text), 2 * len(found), path.name)
            self.assertLessEqual(set(found), allowed, path.name)
            self.assertNotIn("", found, path.name)
            for language, count in counts.items():
                self.assertEqual(found.count(language), count, (path.name, language))
        example, message = fenced_blocks(read_text(README_MD), "text")
        self.assertTrue(example.startswith("/usr/bin/env ") and example.count("\n") == 1)
        self.assertEqual([message], fenced_blocks(read_text(SETUP_MD), "text"))
        self.assertTrue(message.startswith("QuickBooks setup\n"))

    def test_fence_checks_catch_unpinned_blocks(self) -> None:
        for text in ("```Sh\ncurl -v x\n```\n", "```sh title\ncurl -v x\n```\n",
                     "```sh\ncurl -v x\n"):
            self.assertNotEqual(fence_markers(text), 2 * len(fence_languages(text)), text)
        self.assertEqual(fence_languages("```bash\ncurl -v x\n```\n"), ["bash"])
        self.assertEqual(fence_languages("```\ncurl -v x\n```\n"), [""])


if __name__ == "__main__":
    unittest.main()
