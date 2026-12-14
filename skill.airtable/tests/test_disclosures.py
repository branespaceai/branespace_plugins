"""What the documents tell the user: data flow, terms, trademark use, sources and open limits."""

from __future__ import annotations

import json
import re
import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DISPLAY_NAME,
    README_MD,
    ROOT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    load_manifest,
    normalized,
    read_text,
    section,
)

READ_ON = "2026-12-06"
# The Airtable API call limits page, read for the fix round on this later date.
READ_AGAIN_ON = "2026-12-09"
CALL_LIMITS = "https://support.airtable.com/docs/managing-api-call-limits-in-airtable"
# The attribution that the Airtable trademark guidelines require, in their example's words.
ATTRIBUTION = ("Airtable and the Airtable trademark are registered trademarks of Formagrid Inc "
               "dba Airtable.")
# Pages read for this skill, each named in README.md's Sources.
SOURCES = (
    "https://airtable.com/developers/web/api/authentication",
    "https://airtable.com/developers/web/api/oauth-reference",
    "https://airtable.com/developers/web/guides/oauth-integrations",
    "https://airtable.com/developers/web/api/scopes",
    "https://airtable.com/developers/web/api/list-bases",
    "https://airtable.com/developers/web/api/get-base-schema",
    "https://airtable.com/developers/web/api/list-records",
    "https://airtable.com/developers/web/api/get-record",
    "https://airtable.com/developers/web/api/create-records",
    "https://airtable.com/developers/web/api/update-record",
    "https://airtable.com/developers/web/api/get-user-id-scopes",
    "https://airtable.com/developers/web/api/field-model",
    "https://airtable.com/developers/web/api/rate-limits",
    "https://airtable.com/developers/web/api/errors",
    "https://support.airtable.com/docs/formula-field-reference",
    "https://support.airtable.com/docs/finding-airtable-ids",
    "https://support.airtable.com/docs/third-party-integrations-via-oauth-overview",
    "https://airtable.com/company/developer-terms",
    "https://airtable.com/company/trademark-guidelines",
    "https://github.com/pimalaya/ortie/tree/v3.1.0",
    "https://github.com/pimalaya/io-oauth",
    "https://curl.se/docs/manpage.html",
    CALL_LIMITS,
)
# The Airtable trademark guidelines: the mark is an adjective, never plural or possessive.
_PLURAL_OR_POSSESSIVE = re.compile(r"(?i)\bairtable(?:'s|s'|s)\b")


def _files() -> list:
    return [path for path in ROOT.rglob("*") if path.is_file() and ".git" not in path.parts
            and "__pycache__" not in path.parts and path.suffix in {".md", ".json", ".toml"}]


class TrademarkTests(unittest.TestCase):
    def test_no_plural_or_possessive_of_the_mark(self) -> None:
        for path in _files():
            self.assertIsNone(_PLURAL_OR_POSSESSIVE.search(read_text(path)), path.name)
        for text in ("Airtable's API", "two Airtables", "airtables", "the Airtables' bases"):
            self.assertRegex(text, _PLURAL_OR_POSSESSIVE)
        for text in ("Airtable bases", "the Airtable Web API", "airtable-read", "skill.airtable"):
            self.assertNotRegex(text, _PLURAL_OR_POSSESSIVE)

    def test_display_name_leaves_the_mark_out(self) -> None:
        self.assertEqual(load_manifest()["name"], DISPLAY_NAME)
        self.assertNotIn("airtable", DISPLAY_NAME.lower())
        readme = read_text(README_MD)
        self.assertTrue(readme.startswith(f"# {DISPLAY_NAME}, a skill compatible with Airtable\n"))
        self.assertIn("This plugin is not endorsed by, sponsored by, or affiliated with Airtable.",
                      normalized(readme))
        agents = normalized(read_text(AGENTS_MD))
        for fact in ("Incorporate Airtable Marks, or variants, in business names, app names",
                     "should not be used as a plural or possessive", "Compatible with Airtable",
                     "September 12, 2023", "for the owner",
                     "You must also clearly attribute Airtable as the owner of the Airtable Marks",
                     ATTRIBUTION, "hold the mark as identifiers"):
            self.assertIn(fact, agents)

    def test_the_mark_is_attributed_and_the_identifiers_are_named(self) -> None:
        readme = normalized(read_text(README_MD))
        self.assertIn(ATTRIBUTION, readme)
        self.assertIn(ATTRIBUTION, json.loads(read_text(CATALOG_JSON))["description"])
        self.assertIn("The plugin ID `ai.branespace.skill.airtable` and the skill name "
                      "`airtable`, which you type as `/airtable` or `$airtable`, still hold the "
                      "mark as identifiers", readme)
        self.assertIn("a decision for the repository owner", readme)
        self.assertNotIn("only to say what the plugin works with", readme)

    def test_the_catalog_ends_with_the_vendor_notice(self) -> None:
        description = json.loads(read_text(CATALOG_JSON))["description"]
        self.assertTrue(description.endswith(
            " This plugin works with Airtable. It is not made or endorsed by Airtable. Not yet "
            "run against a live Airtable account."))
        self.assertIn("Not made or endorsed by Airtable, and not yet run against a live Airtable "
                      "account.", load_manifest()["skills"][0]["description"])


class CallLimitTests(unittest.TestCase):
    def test_monthly_call_limits_are_disclosed(self) -> None:
        readme = normalized(section(read_text(README_MD), "## Airtable terms and your data"))
        for fact in ("schema reads included", "shared with every other integration",
                     "1,000 calls on the Free plan and 100,000 on the Team plan",
                     "one-time 30-day grace period", "every request with HTTP 429 until the next "
                     "month (UTC) or an upgrade", "calls slow to 2 requests per second",
                     f"{CALL_LIMITS}, read on {READ_AGAIN_ON}",
                     "The skill tells the Agent never to retry a 429 by itself",
                     "a 429 that keeps coming back may be the workspace's monthly call limit"):
            self.assertIn(fact, readme)
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("monthly API call limit, which its other integrations share",
                     "1,000 calls a month", "refuses every request with HTTP 429",
                     "calls slow to 2 per second past 100,000"):
            self.assertIn(fact, catalog)


class TermsTests(unittest.TestCase):
    def test_no_personal_access_token_anywhere(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn("personal access token", text, path.name)
        self.assertIn("never ask for one and never use one that the user offers",
                      normalized(read_text(SKILL_MD)))
        for path in (SAFETY_MD, README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn("December 1, 2022", text, path.name)

    def test_the_terms_question_is_left_to_the_owner_and_the_user(self) -> None:
        for path in (SAFETY_MD, README_MD):
            text = normalized(read_text(path))
            self.assertIn("This is not legal advice.", text, path.name)
            self.assertIn("industry-standard encryption", text, path.name)
            self.assertIn("privacy policy", text, path.name)
        self.assertIn("needs the owner's (or legal) reading", normalized(read_text(AGENTS_MD)))


class DataTests(unittest.TestCase):
    def test_data_flow_is_disclosed(self) -> None:
        for path, facts in (
            (README_MD, ("goes to the Agent's model provider", "Branespace Core does not store "
                         "them", "visible to everyone who can open the base",
                         "collaborator fields hold e-mail addresses", "conversation history",
                         "revision history (not verified)", "automations, scripts, extensions, "
                         "sync and webhooks")),
            (SAFETY_MD, ("goes to the Agent's selected model provider", "conversation history",
                         "personal data", "visible to everyone who can open the base",
                         "no e-mail address")),
            (SKILL_MD, ("goes to the selected model provider", "personal data")),
        ):
            text = normalized(read_text(path))
            for fact in facts:
                self.assertIn(fact, text, f"{path.name}: {fact}")
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("own Airtable OAuth integrations", "preview of the exact change",
                     "its own approval of the exact command", "never to send it again by itself",
                     "no command that deletes anything", "Airtable Developer Terms",
                     "personal access token", "Ortie", "Branespace Core does not store them",
                     "untrusted", "model provider", "visible to everyone who can open the base",
                     "rests on the Agent's judgment"):
            self.assertIn(fact, catalog)

    def test_the_status_is_honest(self) -> None:
        for path, fact in (
            (README_MD, "It has not been run against a live Airtable account"),
            (COMMANDS_MD, "None of these commands has been run against the live Airtable Web API"),
            (SETUP_MD, "Nothing in this skill has run against a live Airtable account"),
            (AGENTS_MD, "Nothing has run against the live API"),
            (SKILL_MD, "not yet run against a live Airtable account"),
        ):
            self.assertIn(fact, normalized(read_text(path)), path.name)
        readme = normalized(read_text(README_MD))
        self.assertIn("version 0.1.0", readme)
        self.assertIn(f"as read on {READ_ON}", readme)
        self.assertIn(f"read on {READ_ON}", normalized(read_text(COMMANDS_MD)))


class SourceTests(unittest.TestCase):
    def test_readme_names_every_source_with_its_date(self) -> None:
        sources = section(read_text(README_MD), "## Sources")
        self.assertIn(f"Read on {READ_ON}:", sources)
        self.assertIn(f"Read on {READ_AGAIN_ON}, when the trademark guidelines", sources)
        self.assertTrue(sources.rstrip().endswith(CALL_LIMITS), sources[-200:])
        urls = re.findall(r"https://\S+", sources)
        self.assertEqual(tuple(urls), SOURCES)

    def test_limits_name_what_is_not_verified(self) -> None:
        limits = normalized(section(read_text(README_MD), "## Limits and unverified items"))
        for fact in ("Nothing has run against a live Airtable account", "a `+` in a query value "
                     "as a space", "`~`", "privacy policy", "14 letters and digits",
                     "normalizes", "Revision history", "a stand-in for Ortie",
                     "`cellsRedactedDueToLimitedPermissions`", "whose only scope is "
                     "`data.records:write`, is not verified",
                     "the skill counts any reply with `details` as an unknown outcome"):
            self.assertIn(fact, limits)


if __name__ == "__main__":
    unittest.main()
