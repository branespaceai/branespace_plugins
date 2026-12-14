"""The limits every document states, the figures and claims that must stay out, the points that
every document marks as not verified, and no claim of compliance with Intuit's terms."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)
from tests.test_sentinels import missing

# Figures from the kick-start, the research drafts, other skills or older curl, and other
# skills' names.
_WRONG_FIGURES = (
    "--max-time 60", "often 64", "MAXRESULTS 50", "MAXRESULTS 100", "minorversion=70",
    "minorversion=73", "183 days", "10,000.00", "8791", "3 MiB", "5 MiB", "estimate_limit_usd",
    "--allow-production-reads", "--developer-oauth", "Runway", "brane-runway", "hostinger",
    "Hostinger", "brane-hostinger", "X-Runway-Version", "RW_KEY", "HM_TOKEN", "/session.py",
    "8765/oauth", "localhost:8000",
)
# Claims that the research found wrong or outdated, or that the skill must never make. Matched
# whatever their case.
_RETIRED = (
    "read-only token", "the token can only read", "the token is read-only",
    "a read-only scope that", "sandbox data is not user data", "the terms do not apply",
    "intuit permits this skill", "approved by intuit", "intuit has approved",
    "the terms allow this skill", "permitted by intuit's terms", "safe to resend",
    "resend it with the same", "the skill retries", "retries the write", "polls until",
    "the agent refreshes", "the agent runs the helper", "refreshes automatically",
    "outcome_unknown", "taxcoderef\":{\"value\":\"non", "orderby metadata.createtime",
    "txnstatus can be set", "the helper stores the secret in a file", "plaintext token file",
    "client secret in a .env", "copy for ai output into", "paste the token into",
    "never expires", "lasts forever", "the agent is given today's date",
    "the review guarantees", "is a sandbox for commands",
    # Wording that the fixes of 2026-10-16 replaced.
    "that `country` holds `us` for a us company is inferred",
    "is their effective date is not verified", "a space then becomes `%20`",
    "the access token and the refresh token at its hidden prompts",
    "which the write must start with", "no route with `/send`", "other than the reviewed one",
    "then you read the estimate before anything else", "the memo is shown to the customer",
    "the reviewed `synctoken`, the changed fields and the rid",
    # Wording that the round of 2026-10-16's final check replaced.
    "an estimate's memo", "change its memo", "the new memo, private note",
    "the memo and the private note", "description or memo does",
    "changes the memo and the expiration date", "when the helper says that nothing was sent",
    "refuses to run while `ssl_cert_file`", "refusing to run while `ssl_cert_file`",
    "`ssl_cert_file` or `ssl_cert_dir`",
)
# Sentences that would claim idempotency, atomicity, a guarantee, containment, a boundary against
# prompt injection or exactly-once writes, without a negation.
_CLAIM = re.compile(
    r"(?i)\b(idempoten\w*|atomic\w*|guarantee\w*|sandboxed|sandboxing|in a sandbox(?! company)"
    r"|sanitiz\w*|strips? (out )?instructions|safe (from|against) (prompt )?injection"
    r"|injection-proof|exactly-once|(written|created|sent|applied) exactly once)\b"
)
_NEGATION = re.compile(r"(?i)\b(no|not|none|never|without)\b")
# Compliance with Intuit's terms is never claimed, whatever else a sentence says: a negation in it
# exempts nothing, and only the documents' own disclaimer may name compliance.
_COMPLIANCE = re.compile(
    r"(?i)\b(?:compl(?:y|ies|ied|ying|iant|iance)|terms-compliant|conform\w*"
    r"|(?:consistent|in line|in accordance|in keeping) with intuit"
    r"|(?:satisf\w*|meets?|respects?|follows?|abides? by|adheres? to|within) intuit's"
    r" (?:developer )?terms"
    r"|(?:permitted|allowed|approved|authori[sz]ed|endorsed|sanctioned) (?:by|under) intuit"
    r"|intuit (?:allows|permits|approves|authori[sz]es|endorses|has (?:approved|authori[sz]ed))"
    r"|intuit's (?:developer )?terms (?:allows?|permits?|approves?|covers?))\b"
)
_DISCLAIMER = re.compile(r"(?i)\bmakes no claim that any use complies with intuit's terms\b")


def _present(text: str, wrong: str) -> bool:
    """A wrong figure is present unless it only appears inside a longer number or word."""
    return re.search(rf"(?<![0-9,.A-Za-z]){re.escape(wrong)}(?![0-9,])", text) is not None


def _retired_in(text: str) -> list[str]:
    lowered = normalized(text).lower()
    return [wrong for wrong in _RETIRED if wrong.lower() in lowered]


def _unsupported_claims(text: str) -> list[str]:
    return [sentence for sentence in re.split(r"(?<=[.!?])\s+", normalized(text))
            if (_CLAIM.search(sentence) and not _NEGATION.search(sentence))
            or _COMPLIANCE.search(_DISCLAIMER.sub("", sentence))]


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "1 to 20 digits, not starting with 0", "a whole number from 1 to 9999 without "
                "leading zeros", "1 to 40 ASCII letters, digits and spaces",
                "ITEM_IDS is 1 to 10 item IDs", "a document number of 1 to 21 ASCII letters",
                "at most 184 days counting both", "at most 8,192 bytes, each key once",
                "36 characters such as", "within Intuit's limit of 50 characters",
                "1 to 10 digits", "a whole number from 1 to 9999, or a number with one or two "
                "decimals from 0.01 to 9999.99", "Each AMOUNT and the total of all lines are at "
                "most `100000.00`", "1 to 1,000 characters of plain printable ASCII",
                "all TEXT of one body together at most 3,000 characters",
                "at most 1,000 characters in all", "LINES is 1 to 10 lines",
                "larger than 700,000 bytes", "(often 16)", "500,000 on Intuit's free tier",
                "500 a minute per company, 10 a second per company and app",
                "wait at least 60 seconds", "Read at most 4 pages of one list in one Run",
                "show at most 25 records in one reply",
            ),
            COMMANDS_MD: (
                "| `--max-time 90` |", "stops after 90 seconds", "after 120 seconds",
                "786,432 bytes", "larger than 700,000 bytes",
                "at most 128 arguments and 8,192 bytes per argument", "(often 16)",
                "curl 7.87.0 or newer", "8.4.0 or newer is recommended", "at most 8,192 bytes",
                "with minor version 75", "read on 2026-10-15 and 2026-10-16",
                "The seventeen arguments after CURL", "(at most 1,000, 100 by default)",
                "25 rows a page, or 5 after exit code 63", "at most 184 days counting both",
                "1 to 10 lines",
            ),
            README_MD: (
                "768 KiB and 120 seconds", "curl 7.87.0 or newer", "1 to 10 lines",
                "at most 100,000.00", "at most 1,000 characters a field and 3,000 a body",
                "for at most 184 days", "the next seventeen arguments", "12 query statements",
                "minor version 75", "Python 3.9 or newer", "(up to 10, each valid for two years)",
                "500,000 on Intuit's free tier", "read on 2026-10-15 and 2026-10-16",
            ),
            SAFETY_MD: (
                "curl 7.87.0 or newer", "the next seventeen arguments",
                "500,000 on Intuit's free tier", "at most 184 days counting both",
            ),
            SETUP_MD: (
                "curl 7.87.0 or newer", "Python 3.9 or newer", "The access token lasts 60 minutes",
                "about every 24 hours", "unused for 100 days", "five years after it began",
                "(up to 10, each valid for two years)",
            ),
            AGENTS_MD: (
                "`--max-time 90`", "curl 7.87.0 or newer", "12 byte-exact statements",
                "25 rows a page and 5 after exit code 63", "for at most 184 days",
                "1 to 10 lines", "at most 100,000.00",
                "at most 1,000 characters a field and 3,000 a body", "at most 8,192 bytes",
                "Python 3.9 or newer",
            ),
            CATALOG_JSON: ("25 at a time", "one-hour access token"),
        }
        for path, phrases in figures.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost figures")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            self.assertEqual(found, [], path.name)
            self.assertNotRegex(text, r"(forms|commands) need curl 7\.8[0-6]\.", path.name)

    def test_retired_wording_stays_out(self) -> None:
        for path in DOCUMENTS:
            self.assertEqual(_retired_in(read_text(path)), [], path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("The Token Is Read-Only.", "Approved By Intuit.", "It Is SAFE TO RESEND.",
                     "OUTCOME_UNKNOWN", "Sandbox data is not User Data."):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("Intuit offers no read-only scope for the Accounting API."),
                         [])

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("use --max-time 60 here", "--max-time 60"))
        self.assertTrue(_present("a limit of 10,000.00", "10,000.00"))
        self.assertFalse(_present("a limit of 110,000.00", "10,000.00"))
        self.assertFalse(_present("port 18791", "8791"))

    def test_unverified_points_are_marked(self) -> None:
        points = {
            SKILL_MD: (
                "(without it, QuickBooks may answer in XML; not verified)",
                "that they are digits is inferred from its examples",
                "whether `LIKE` and the quoted `'0'` behave as these lines expect is not "
                "verified",
                "(normally one higher; not verified)",
                "refused the write and changed nothing (inferred)",
                "whether a new sandbox company has sales tax off, are not verified.",
                "or the token belongs to the other environment (inferred)",
                "(for 6, 7, 35 and 60 this is inferred from what curl does)",
                "Whether a report of one day runs is not verified",
                "BALANCE_SHEET and TRIAL_BALANCE show balances as of END (inferred)",
            ),
            COMMANDS_MD: (
                "(most likely with exit code 6, 7 or 28; not verified)",
                "state their size in advance is not verified",
                "it may answer in XML (not verified)",
                "(an estimate, not verified)",
                "Whether a line without a tax code is accepted with sales tax on is not verified",
                "may fill in the item's own description (not verified)",
                "the company's default message may apply (not verified)",
                "third parties report that very large ones are cut off (not verified)",
                "changed nothing (inferred)",
                "QuickBooks may finish a request after curl gave up (inferred)",
                "so whether a report of one day runs is not verified",
                "so that QuickBooks reads `+` as a space is inferred",
                "show balances as of `end_date` (inferred)",
            ),
            README_MD: (
                "(with exit code 6, 7, 28 or 60; not verified)",
                "Whether Intuit's OAuth 2.0 Playground issues tokens for Production keys is not "
                "verified.",
                "and whether the dialog appears, are not verified)",
                "(that browsers keep the address there is inferred)",
                "is estimated, not measured, to stay below 700,000 bytes (not verified)",
                "That a refusal with a `Fault` means that nothing changed is inferred",
                "Without the `Accept` header QuickBooks may answer in XML (not verified)",
                "taken to be digits, as in Intuit's examples (inferred)",
                "browsers keeping the localhost address for `authorize` are not verified",
                "third parties report that the Playground then issues tokens for Production "
                "keys (not verified)",
                "(the helper's `secret-tool` calls have run only against a stub; not verified)",
                "`secret-tool` in your session (the helper's calls have run only against a "
                "stub)",
                "whether QuickBooks reads curl's `+` in a query as a space",
                "third parties report that sandbox calls do not count (not verified)",
                "become fully enforceable for current developers on 2026-11-15",
                "whether a live CompanyInfo read gives `Country` as `US` or `USA`",
                "cover only active ones, because no statement filters on `Active` (inferred from "
                "Intuit's query guide)",
                "the Playground with Production keys and its redirect URI",
            ),
            SAFETY_MD: (
                "third parties report that sandbox calls do not count (not verified)",
                "nothing changed (inferred)",
            ),
            SETUP_MD: (
                "whether Intuit's OAuth 2.0 Playground issues tokens for them is not verified",
                "third parties report that the Playground then issues tokens for Production "
                "keys (not verified)",
                "(the helper's `secret-tool` calls have run only against a stub; not verified)",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "and whether the dialog appears, are not verified)",
                "(that browsers keep the address there is inferred)",
            ),
        }
        for path, phrases in points.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost unverified marks")


class ClaimTests(unittest.TestCase):
    def test_no_document_claims_more_than_intuit_curl_or_branespace_give(self) -> None:
        # Intuit's request ID is duplicate protection with an unpublished window, the checks
        # before a write are no transaction, Core's computer resource is not a sandbox, neither
        # curl nor Intuit is a boundary against prompt injection, and the skill claims no
        # compliance with Intuit's terms.
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, SAFETY_MD, README_MD, AGENTS_MD):
            self.assertEqual(_unsupported_claims(read_text(path)), [], path.name)
        catalog = json.loads(read_text(CATALOG_JSON))
        for field in ("summary", "description"):
            self.assertEqual(_unsupported_claims(catalog[field]), [], field)

    def test_claim_check_recognises_claims_and_negations(self) -> None:
        for text in ("Writes are idempotent.", "The two reads are atomic.",
                     "The approval guarantees safety.", "Commands run in a sandbox.",
                     "The helper is sandboxed.", "QuickBooks strips instructions from memos.",
                     "The skill sanitizes text.", "The reads are safe from injection.",
                     "Every write is applied exactly once.", "This use complies with the terms.",
                     "The skill is compliant.", "Production use is permitted by Intuit.",
                     "Intuit's terms allow this use.", "It is in line with Intuit's terms.",
                     "Reading a sandbox company complies with Intuit's terms, so no permission "
                     "is needed.", "Reading a sandbox company is consistent with Intuit's terms.",
                     "Intuit allows agent platforms to read through your own app.",
                     "Reading complies with Intuit's terms when no MCP server is used.",
                     "Production reads are permitted under Intuit's terms, not in a sandbox.",
                     "The skill makes no claim that any use complies with Intuit's terms, and "
                     "Intuit allows this use.", "No MCP server is used, so Intuit permits it."):
            self.assertTrue(_unsupported_claims(text), text)
        for text in ("Core's computer resource is not a sandbox.",
                     "The skill writes only in a sandbox company.",
                     "The skill makes no claim that any use complies with Intuit's terms.",
                     "These reads and the write are separate requests, not a lock.",
                     "Intuit publishes no period, so none of this is a guarantee.",
                     "Use `--json` exactly once, right before the URL.",
                     "Using this skill with a production company is your decision and "
                     "responsibility; the skill makes no claim that any use complies with "
                     "Intuit's terms, and whether a sandbox company's sample data counts as "
                     "User Data is not settled.",
                     "Intuit accepts a `localhost` address without HTTPS only for sandbox "
                     "companies.", "This skill lets an agent platform read your company's data "
                     "through your own app, which that clause may cover."):
            self.assertEqual(_unsupported_claims(text), [], text)
        # One claim for each other wording of compliance that the check names.
        for text in ("The skill conforms to Intuit's terms.", "It satisfies Intuit's terms.",
                     "Reading is in accordance with Intuit's terms.", "It meets Intuit's terms.",
                     "Reading is in keeping with Intuit's terms.", "It respects Intuit's terms.",
                     "It follows Intuit's terms.", "It abides by Intuit's terms.",
                     "It adheres to Intuit's terms.", "Reading stays within Intuit's terms.",
                     "The skill meets Intuit's developer terms.", "Reads are allowed by Intuit.",
                     "Reads are approved under Intuit's terms.", "Reads are authorized by Intuit.",
                     "The skill is endorsed by Intuit.", "Reads are sanctioned by Intuit.",
                     "Intuit approves this use.", "Intuit authorizes this use.",
                     "Intuit endorses this skill.", "Intuit has approved this skill.",
                     "Intuit has authorized this use.", "Intuit's terms permit this use.",
                     "Intuit's terms approve this use.", "Intuit's terms cover this use.",
                     "Intuit's developer terms allow this use."):
            self.assertTrue(_unsupported_claims(text), text)

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[1]
_CORE_DOCUMENTS = sorted(
    path
    for path in _CORE_PLUGIN.rglob("*.md")
    if "tests" not in path.relative_to(_CORE_PLUGIN).parts
)
# Statements about Core that were true before those commits and are not any more.
_CORE_STALE = (
    "each approval applies to that one command only",
    "10 earlier turns",
    "within 12,000 characters",
    "next turn fails",
    "next turn does not start",
    "refuses to start a turn",
    "newest turns",
    "no longer passed on",
)
# This skill's commands change something or cost credits, so the user is asked to
# choose "Approve once" for them.
# The disclosures, in any letter case: the dialog's three choices, what "Allow for this request"
# repeats, and the request to choose "Approve once" for every command that changes something.
_CORE_CHOICES = ('"approve once"', '"allow for this request"', '"deny"')
_CORE_REPEAT = (
    "identical command", "run again without asking", "until the current prompt finishes",
)
_CORE_CHOOSE = ('choose "approve once" for every', "a second time")
_CORE_ASK = (
    'choose "approve once" in the approval dialog for every', 'never "allow for this request"',
)


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _core_lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = _core_normalized(path).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _CORE_PLUGIN / "README.md"
        self.assertEqual(_core_lacks(readme, _CORE_CHOICES + _CORE_REPEAT), [])

    def test_writes_ask_for_approve_once(self) -> None:
        skill_md = next((_CORE_PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(_core_lacks(_CORE_PLUGIN / "README.md", _CORE_CHOOSE), [])
        self.assertEqual(_core_lacks(skill_md, _CORE_ASK), [])

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertTrue(_core_lacks(_CORE_PLUGIN / "README.md", ("not in any readme 7f3a",)))
        self.assertFalse(
            _core_lacks(_CORE_PLUGIN / "README.md", tuple(f.upper() for f in _CORE_CHOICES))
        )


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = _core_normalized(path)
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
