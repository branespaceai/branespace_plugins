"""The limits and the cost table every document states, the figures and claims that must stay out,
the points that every document marks as not verified, and the numbered setup steps that README.md
and setup.md share."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    COST_ROWS,
    DOCUMENTS,
    GEN4_IMAGE_720P,
    GEN4_VIDEO_RATIOS,
    GEN45_TEXT_RATIOS,
    IMAGE_PRICES,
    IMAGE_RATIOS,
    KEY_CHECK_LINE,
    KEY_LINES,
    MAX_SEED,
    PRICE_DATE,
    README_MD,
    SAFETY_MD,
    SECOND_PRICES,
    SETUP_MD,
    SKILL_MD,
    VEO_PRICES,
    VEO_RATIOS,
    VEO_SECONDS,
    cost,
    fenced_blocks,
    normalized,
    read_text,
    request,
    section,
    table_rows,
    usd,
    without_fences,
)
from tests.test_sentinels import missing

# Figures from the kick-start, other skills or older API versions, and other skills' names.
_WRONG_FIGURES = (
    "--max-time 60", "60 seconds", "often 64", "2024-09-13", "5.21.0", "4.21.0",
    "1,000 characters", "120 credits per request", "250 credits", "3 MiB", "25 MiB",
    "dev.runwayml.com/", "hostinger", "Hostinger", "brane-hostinger", "Mail API", "Firecrawl",
    "brane-firecrawl", "HM_TOKEN", "FC_KEY", "fc-", "12 credits per image", "5 credits per second "
    "with audio", "4 credits", "16 credits",
)
# Claims that the research found wrong or outdated, or that the skill must never make. Matched
# whatever their case.
_RETIRED = (
    "the key is read-only", "a read-only key", "scoped key that", "spend-capped key that",
    "the key can only", "keys can be limited", "spend limit on the key", "per-key spend limit",
    "may incur costs", "moderated generations are free", "moderated generations are not charged",
    "not charged when moderat", "refunds moderated", "cancel never deletes",
    "cancel only cancels", "a 204 means the task was cancelled", "204 means cancelled",
    "links never expire", "permanent link", "links do not expire", "downloads the output",
    "saves the output", "the skill retries", "retries the generation", "retry the generation",
    "safe to resend", "resend it if", "polls until", "wait_for_task_output", "waitForTaskOutput",
    "outcome_unknown", "standalone-runway-workbench", "api_key", "the balance is a cap",
    "auto-billing is safe", "auto-billing is off by default", "estimatedCost is the final",
    "the exact final charge", "upper-case tags", "tags are case-insensitive",
    "runway never trains", "not used for training", "opt out of training",
    "uploads the image", "uploads a local file", "the mcp server is supported",
    "0 with a task `id`", "a timeout, an error or a turn", "`/Volumes` or `/Users/Shared`",
    "dev.runwayml.com/api", "gen4_turbo text-to-video", "the review guarantees",
    "doubles the price", "never deletes a finished task", "a finished task is never deleted",
    "catches a key file that now holds another key", "may follow only an emoji or symbol",
    "no link twice in one body", "at most once every 5 seconds as Runway asks",
    "never pass one to curl or another tool", "or another failure is charged",
    "shows whether the cancelled task is charged",
    # Wording that the port of the sibling reviews' hardening replaced on 2026-10-16: the shorter
    # list of folders that others can fill, and curl's old reason for an absolute path.
    "`/run/media` or `/Users/Shared`", "removable disks can fill.", "removable disks can fill:",
    "a bare `curl`", "is not on the sealed `PATH`",
)


def _present(text: str, wrong: str) -> bool:
    """A wrong figure is present unless it only appears inside a longer number or word."""
    return re.search(rf"(?<![0-9,.A-Za-z]){re.escape(wrong)}(?![0-9,])", text) is not None


def _retired_in(text: str) -> list[str]:
    lowered = normalized(text).lower()
    return [wrong for wrong in _RETIRED if wrong.lower() in lowered]


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "1 to 1,000 UTF-16 code units", f"a whole number from 0 to {MAX_SEED}",
                "at most 8,192 bytes, each key once", "has 13 to 2,048 characters",
                "3 to 16 lower-case ASCII letters, digits and `_`", "2 to 10 for `gen4.5` and "
                "`gen4_turbo`, and 4, 6 or 8 for `veo3.1` and `veo3.1_fast`",
                "Read one task at most 3 times in one Run", "at most once every 5 seconds",
                "expires within 24 to 48 hours", "larger than 700,000 bytes", "(often 16)",
                "0.5 to 2.358 for `gen4_turbo`, and 0.5 to 2 for `gen4.5` and Veo",
                "of up to 16 MB", "under 640 by 640 pixels", "the 30 days before today (UTC)",
                f"read on {PRICE_DATE}", "a credit costs $0.01",
                "hold at most about 3,000 characters", "within ten seconds",
            ),
            COMMANDS_MD: (
                "| `--max-time 90` |", "stops after 90 seconds", "120 seconds", "786,432 bytes",
                "larger than 700,000 bytes", "at most 128 arguments and 8,192 bytes per argument",
                "(often 16)", "curl 7.83.0 or newer", "8.4.0 or newer is recommended",
                "at most 8,192 bytes", "version 2024-11-06", "runwayml 5.22.0",
                "@runwayml/sdk 4.22.0", "read on 2026-10-15", "within 24 to 48 hours",
                "once every five seconds", "0.5 to 2.358 for `gen4_turbo` and 0.5 to 2",
                "The seventeen arguments after CURL",
            ),
            README_MD: (
                "`--max-time 90`", "768 KiB and 120 seconds", "curl 7.83.0 or newer",
                "13 to 2,048 characters", "1 to 1,000 UTF-16 code units", "at most 8,192 bytes",
                "at most 3 times in a Run and never in a loop",
                "at most one read of a task every 5 seconds", "hold at most about 3,000 characters",
                "within 24 to 48 hours", "the minimum payment is $10, which buys 1,000 credits "
                "at $0.01 each", "125 `gen4_image` images or three 8-second `veo3.1` videos with "
                "audio", "up to 150 credits a second", "version 2024-11-06", "runwayml 5.22.0",
                "@runwayml/sdk 4.22.0", "`key_` followed by 128 hexadecimal characters",
                "the next seventeen arguments",
            ),
            SAFETY_MD: (
                "curl 7.83.0 or newer", "the next seventeen arguments", "at $0.01 each",
                "up to 150 credits a second", "within 24 to 48 hours", "section 4.4, updated "
                "2026-09-15",
            ),
            SETUP_MD: (
                "curl 7.83.0 or newer", "the minimum payment is $10, which buys 1,000 credits at "
                "$0.01 each", "`key_` followed by 128 hexadecimal characters",
                "keeps the key only when it is 132 characters long", "at most 2,048 characters",
            ),
            AGENTS_MD: (
                "`--max-time 90`", "curl 7.83.0 or newer", "of 13 to 2,048 characters",
                "at most 1,000 UTF-16 code units", f"from 0 to {MAX_SEED}",
                "at most 8,192 bytes", "at most 3 reads of one task in a Run",
                "tags of 3 to 16 lower-case letters, digits and `_`",
                "hold at most about 3,000 characters",
            ),
            CATALOG_JSON: ("in the 30 days before today",),
        }
        for path, phrases in figures.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost figures")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            self.assertEqual(found, [], path.name)
            self.assertNotRegex(text, r"(forms|commands) need curl 7\.8[0-2]\.", path.name)

    def test_ratio_lists_agree_with_the_policy(self) -> None:
        def codes(values: tuple[str, ...]) -> str:
            spans = [f"`{value}`" for value in values]
            return ", ".join(spans[:-1]) + " and " + spans[-1]

        sentence = (
            "For `gen4_image` and `gen4_image_turbo` it is one of " + codes(IMAGE_RATIOS)
            + "; for `gen4.5` in TEXT_VIDEO one of " + codes(GEN45_TEXT_RATIOS)
            + "; for `gen4.5` and `gen4_turbo` in IMAGE_VIDEO one of " + codes(GEN4_VIDEO_RATIOS)
            + "; and for `veo3.1` and `veo3.1_fast` one of " + codes(VEO_RATIOS) + "."
        )
        self.assertIn(sentence, normalized(read_text(SKILL_MD)))

    def test_cost_table_agrees_across_documents(self) -> None:
        # SKILL.md, README.md and safety.md show the same table, row for row, built from the
        # prices in support.py, each after the date it was read.
        for path, heading in ((SKILL_MD, "## Costs"), (README_MD, "## Costs"),
                              (SAFETY_MD, "## Credits")):
            text = section(read_text(path), heading)
            self.assertEqual(tuple(table_rows(text)), COST_ROWS, path.name)
            self.assertIn(f"Runway's pricing page, read on {PRICE_DATE}, gives these prices; a "
                          "credit costs $0.01, and sales tax may apply:", normalized(text))
        # The table's figures are the prices times the documented durations.
        self.assertEqual(IMAGE_PRICES, {"gen4_image": 8, "gen4_image_turbo": 2})
        self.assertEqual(SECOND_PRICES, {"gen4.5": 12, "gen4_turbo": 5})
        self.assertEqual(VEO_PRICES, {"veo3.1": (40, 20), "veo3.1_fast": (15, 10)})
        self.assertEqual([cost("veo3.1", s, True) for s in VEO_SECONDS], [160, 240, 320])
        self.assertEqual([cost("veo3.1_fast", s, False) for s in VEO_SECONDS], [40, 60, 80])
        self.assertEqual((cost("gen4.5", 2), cost("gen4.5", 10)), (24, 120))
        self.assertEqual((usd(8), usd(120), usd(320), usd(2)), ("$0.08", "$1.20", "$3.20",
                                                                "$0.02"))
        # The 720p price of gen4_image is named, but never stated as the cost of a ratio.
        for path in (SKILL_MD, SAFETY_MD, README_MD):
            text = normalized(read_text(path))
            self.assertIn(f"{GEN4_IMAGE_720P} credits", text, path.name)
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            self.assertNotRegex(text, r"`gen4_image` (costs|is) 5 credits(?! (for a|at) 720p)",
                                path.name)
        # commands.md states each model's price in its section, and AGENTS.md the rule.
        commands = normalized(read_text(COMMANDS_MD))
        for phrase in ("Cost: 8 credits ($0.08) for `gen4_image`, the higher of Runway's two "
                       "prices, and 2 credits ($0.02) for `gen4_image_turbo`",
                       "Cost: `gen4.5` 12 credits a second; `veo3.1` 40 a second with audio and "
                       "20 without; `veo3.1_fast` 15 a second with audio and 10 without",
                       "Cost: `gen4.5` 12 credits a second; `gen4_turbo` 5 a second; Veo as in "
                       "section 5"):
            self.assertIn(phrase, commands)
        self.assertIn("a dated cost table, with `gen4_image` at its higher 1080p price",
                      normalized(read_text(AGENTS_MD)))

    def test_no_document_states_an_unverified_cost_as_fact(self) -> None:
        # Runway documents no charge for reads and no charge for cancels: nothing is called free.
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            for sentence in re.split(r"(?<=[.!?])\s+", text):
                if re.search(r"(?i)\b(costs? nothing|free of charge|is free|are free)\b",
                             sentence):
                    self.assertIn("not verified", sentence, (path.name, sentence))
        catalog = json.loads(read_text(CATALOG_JSON))
        for field in ("summary", "description"):
            self.assertNotRegex(catalog[field], r"(?i)\bfree\b")

    def test_retired_wording_stays_out(self) -> None:
        for path in DOCUMENTS:
            self.assertEqual(_retired_in(read_text(path)), [], path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("The Key Is Read-Only.", "Moderated generations are FREE.",
                     "A 204 Means The Task Was Cancelled.", "It May Incur Costs.",
                     "Links Never Expire.", "OUTCOME_UNKNOWN", "A Bare `CURL` is fine."):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("Runway offers no read-only, scoped or spend-capped key."),
                         [])

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("use --max-time 60 here", "--max-time 60"))
        self.assertFalse(_present("version 15.21.0 and 5.21.01", "5.21.0"))
        self.assertTrue(_present("about 4 credits", "4 credits"))
        self.assertFalse(_present("about 24 credits and 14 credits", "4 credits"))

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: (
                "whether an account can hold several projects is not verified",
                "that it starts off is not verified",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "(that every Runway key has this shape is not verified on a live key)",
                "which shows whether Runway accepts its own output links as inputs (not "
                "verified)",
                "so a key works until it is disabled (inferred)",
                "because which ratios Runway bills at 720p (5 credits) is not verified",
                "how Runway answers a generation that the balance does not cover, are not "
                "documented (not verified)",
                "Whether Runway's own output links work as later inputs is not verified",
                "and whether capital letters work is not verified",
                "that anyone holding them can open (inferred)",
                "without today (inferred from Runway's reference)",
                "How long a task takes is not documented (not verified).",
                "whether it shows the task's ID is not verified",
                "whether it passes prompts and images on to that model's maker is not "
                "documented (not verified)",
                "carry a signed token (inferred from Runway's example)",
                "implies that failures other than moderation are refunded (not verified)",
            ),
            COMMANDS_MD: (
                "(most likely with exit code 6, 7 or 28; not verified)",
                "state their size in advance is not verified",
                "whether every route answers that with JSON is not verified",
                "(inferred, not verified)",
                "(an estimate, not verified)",
                "(whether capital letters work is not verified)",
                "No task was created (inferred).",
                "is not documented (not verified)",
            ),
            SKILL_MD: (
                "(which ratios cost 5 is not verified)",
                "(inferred from Runway's reference, not verified)",
                "How long a task takes is not documented (not verified).",
                "inferred from Runway's example",
                "(whether it shows the task's ID is not verified)",
                "Whether Runway's own output links work as inputs is not verified",
                "and whether a cancelled task is charged is not documented (not verified)",
                "Runway documents no charge for ORG, USAGE and TASK reads (not verified).",
                "implies that failures other than moderation are refunded (not verified)",
            ),
            SAFETY_MD: (
                "whether a cancelled task is charged is not documented (not verified).",
                "implies that failures other than moderation are refunded (not verified)",
                "so anyone holding a link can open it until it expires (inferred)",
                "so it works until the user disables it in the developer portal (inferred)",
                "is not documented (not verified)",
            ),
            SETUP_MD: (
                "whether an account can hold several projects is not verified",
                "that it starts off is not verified",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "(that every Runway key has this shape is not verified on a live key)",
                "so a key works until it is disabled (inferred)",
                "which shows whether Runway accepts its own output links as inputs (not "
                "verified)",
            ),
        }
        for path, phrases in points.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost unverified marks")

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


# AGENTS.md keeps its records of Core as it was, dated or pinned to a commit, as history. A record
# that names a removed Core rule may stay only when a dated correction follows it right away; the
# removed rules may appear nowhere else.
_CORE_AGENTS = _CORE_PLUGIN / "AGENTS.md"
_CORE_FIX = re.compile(r"\n- \d{4}-\d{2}-\d{2} correction to the record above: ")


def _core_corrected_records(text: str) -> list[str]:
    """Return each record that names a removed Core rule and that a dated correction follows."""
    return [
        record
        for record in re.findall(r"^- .*(?:\n  .+)*", text, re.MULTILINE)
        if any(phrase in " ".join(record.split()) for phrase in _CORE_STALE)
        and _CORE_FIX.match(text.split(record, 1)[1])
    ]


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = path.read_text(encoding="utf-8")
            if path == _CORE_AGENTS:
                for record in _core_corrected_records(text):
                    text = text.replace(record, "")
            text = " ".join(text.split())
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_only_a_record_with_a_dated_correction_is_kept(self) -> None:
        record = "- 2026-10-01: Core passes on at most\n  10 earlier turns within 12,000 characters."
        fix = "\n- 2026-12-05 correction to the record above: Core compacts them now.\n"
        self.assertEqual(_core_corrected_records(record + fix), [record])
        for text in (
            record + "\n",
            record + "\n- 2026-12-05: Core compacts them now.\n",
            record + "\n\n- 2026-12-05 correction to the record above: later.\n",
            "- 2026-10-01: Core reads files.\n" + fix,
        ):
            self.assertEqual(_core_corrected_records(text), [], text)

    def test_agents_md_holds_no_record_of_a_removed_rule_today(self) -> None:
        text = _CORE_AGENTS.read_text(encoding="utf-8")
        self.assertEqual(_core_corrected_records(text), [])


_STEPS = [
    "1. Check curl", "2. Create a dedicated developer project", "3. Create an API key",
    "4. Check the environment", "5. Save the key in a curl configuration file", "6. Check it",
    "7. Tell the Agent the paths", "8. First live use",
]


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("Runway setup")]


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Replacing the key", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.dev.runwayml.com/v1/`",
                "Runway's MCP servers, its SDKs, its agent skills and the credits of a Runway app "
                "plan are not supported",
                "In Runway's developer portal at `dev.runway.com`, as Runway's setup guide links "
                "it",
                "whether an account can hold several projects is not verified",
                "API credits belong to the project, are separate from the credits of a Runway app "
                "plan, and are spent by every key of the project",
                "the minimum payment is $10, which buys 1,000 credits at $0.01 each (sales tax may "
                "apply)",
                "Runway checks the balance every hour and charges the saved card when it is below "
                "a threshold, so the balance would no longer stop spending",
                "that it starts off is not verified",
                "which spends the credits first and then bills further usage to AWS",
                "Buying credits needs the Admin or Billing admin role.",
                "the prepaid balance is the hard stop: a key has no spend limit of its own",
                "API Keys tab",
                "creating and disabling keys needs the Admin or Developer role",
                "Runway shows the key once",
                "A key is `key_` followed by 128 hexadecimal characters (Runway's troubleshooting "
                "guide).",
                "Runway documents no expiry date for keys, so a key works until it is disabled "
                "(inferred).",
                "The key is not limited: Runway offers no read-only, scoped or spend-capped key.",
                "It can spend the project's whole balance on any of Runway's models and delete "
                "tasks with their outputs, also through routes this skill never uses.",
                "removing a member does not disable the keys they created",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the key",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` in the loop keeps the key only when it is 132 characters long, `key_` "
                "followed by nothing but the hexadecimal digits `0` to `9` and `a` to `f`, listed "
                "one by one so that no language setting widens them",
                "(that every Runway key has this shape is not verified on a live key)",
                "Control-D at the prompt leaves an old file as it was",
                "`printf` is built into the shell",
                "`command rm -f` first removes an old file, or a symbolic link in its place",
                "`command` skips an alias or a function named `rm`",
                "Control-C, not Return, to drop it (Control-U would keep it in the shell's",
                "in ksh, `read -rs` would show the key and save it in the shell history",
                "`bg` instead of `fg`, the block can spin in the background until",
                "`kill` with its job number", "pressed Return, the key is now on",
                "never written through that link",
                "`>|` writes the new file even when",
                "`noclobber` option is set",
                "`chmod 600` keeps it readable only by",
                "`(` and `)`",
                "pasted lines one at a time",
                "would run as a command",
                "subshell",
                "Control-C",
                "`set +x +a`",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`",
                "`POSIX_JOBS`",
                "`functrace`",
                "`extdebug`",
                "Control-Z",
                "asks again after an empty line",
                "`fg` typed after Control-Z",
                "a line of the block pasted a second time",
                "At the prompt, Control-Z does nothing, and Control-C cancels",
                "the trap has no effect once",
                "naming TSTP, a known limit",
                "`trap - TSTP` after the loop lets Control-Z stop the block again",
                "`ulimit -c 0` turns off core files for the block",
                "a race in zsh itself",
                "If the block prints \"Nothing was saved.\", it has ended without a",
                "a bash that sets `TMOUT`",
                "the line after `trap - TSTP` says \"Nothing was saved.\"",
                "Control-D on an empty line ends it",
                "`nocasematch` option set, the check also lets through",
                '`header = "Authorization: Bearer ..."`',
                "the version header is not secret and is part of every command instead",
                "`RUNWAYML_API_SECRET`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's ORG read",
                "it is wrong or disabled, or the account is suspended",
                "zsh, the default shell on macOS",
                "and the quotes around the header because it holds a space",
                "`curl` is the output of `command -v curl`. The skill refuses a curl under "
                "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, "
                "`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, "
                "`/Library/AppStore` or a top-level folder whose name starts with a dot, such as "
                "`/.vol`, which other accounts or removable disks can fill or which lead into "
                "such folders.",
                "without `~`",
                "`/Users/NAME/.config/brane-runway/runway.curl` on macOS, or "
                "`/home/NAME/.config/brane-runway/runway.curl` on Linux",
                "ccepts no other place",
                "only the two paths",
                "The Agent restates both paths in its replies, so that later turns of a long "
                "conversation still have them",
                "the old key in the project's API Keys tab",
                "Deleting the key file alone does not end the key.",
            ):
                self.assertIn(phrase, normal, phrase)
        # setup.md also says that the block keeps a shell with errexit open.
        self.assertIn("the block ends with status 0, which keeps a shell with `errexit` "
                      "on open", normalized(setup))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        readme = _prose(read_text(README_MD))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|creates|copies|buys)\b")

    def test_first_live_use_reads_before_it_spends(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 6)
        for item, phrase in zip(
            items,
            ("an ORG read, which must show the balance bought in step 2 and the six models of "
             "this skill in `tier.models`",
             "a USAGE read, which must show the credits used per day before today",
             "one image with `gen4_image_turbo` (2 credits) and one reference image at a link the "
             "user hosts",
             "one 2-second `gen4_turbo` video (10 credits) with that output link as its first "
             "frame",
             "a second 2-second `gen4_turbo` video, cancelled while a task read shows it "
             "`PENDING`, `THROTTLED` or `RUNNING`",
             "a look at the developer portal's usage page and at Manage, then Request History"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        self.assertIn("after checking the review and the approval dialog, then task reads until "
                      "it shows `SUCCEEDED` or `FAILED`, and the output link opened in the user's "
                      "own browser", items[2])
        self.assertIn("if the link has at most 2,048 characters, which shows whether Runway "
                      "accepts its own output links as inputs (not verified)", items[3])
        self.assertIn("and a task read afterwards, for which Runway documents HTTP 404", items[4])
        self.assertIn("to compare with what the Agent reported and to see whether the cancelled "
                      "task was charged", items[5])
        # The README states the same six steps in one paragraph.
        readme = normalized(read_text(README_MD))
        for phrase in ("an ORG read, which must show the balance bought in step 2 and the six "
                       "models of this skill in `tier.models`",
                       "a USAGE read, which must show the credits used per day before today",
                       "one image with `gen4_image_turbo` (2 credits) and one reference image at "
                       "a link you host, after checking the review and the approval dialog",
                       "the output link opened in your own browser",
                       "one 2-second `gen4_turbo` video (10 credits) with that output link as its "
                       "first frame, if the link has at most 2,048 characters, which shows "
                       "whether Runway accepts its own output links as inputs (not verified)",
                       "a second 2-second `gen4_turbo` video, cancelled while a task read shows it "
                       "`PENDING`, `THROTTLED` or `RUNNING`, after checking the cancel's review",
                       "a task read afterwards, for which Runway documents HTTP 404",
                       "to see whether the cancelled task was charged",
                       "Never use a real person's likeness or private images for a test"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        self.assertEqual(classify(request("ORG", curl=fields["curl"], config=fields["config"])),
                         "ORG")
        self.assertTrue(fields["config"].endswith("/.config/brane-runway/runway.curl"))

    def test_setup_says_to_press_return_and_to_paste_the_key_only_when_asked(self) -> None:
        # Pasting the key at the shell's prompt, before the block asks for it, would show it
        # and keep it in the history; so both pages say to press Return after the block and to
        # wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(KEY_CHECK_LINE)
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertIn("When it asks for the key", after, path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the key before the block asks for it",
                             path.name)

    def test_the_pasted_block_stays_within_1024_bytes(self) -> None:
        # Without bracketed paste, macOS's bash 3.2 now and then garbled a pasted block longer than
        # 1,024 bytes, so the block stays within that.
        self.assertLessEqual(len(("\n".join(KEY_LINES) + "\n").encode()), 1024)


if __name__ == "__main__":
    unittest.main()
