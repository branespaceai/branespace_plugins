"""The limits and the cost table every document states, the figures and claims that must stay
out, and the points that every document marks as not verified."""

from __future__ import annotations

import json
import re
import unittest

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
    normalized,
    read_text,
    section,
    table_rows,
    usd,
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
                "the key is 132 characters long", "at most 2,048 characters",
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


if __name__ == "__main__":
    unittest.main()
