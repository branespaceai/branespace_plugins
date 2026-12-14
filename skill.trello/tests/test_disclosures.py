"""Trello's terms, what a write leaves behind, the approval choice and the plugin's status stay
disclosed everywhere.

These pin facts (sections, dates, sources and short quotes), not whole sentences.
"""

from __future__ import annotations

import json
import re
import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    bullets,
    clause_before,
    load_manifest,
    negations,
    normalized,
    read_text,
    section,
)

TERMS = "https://developer.atlassian.com/platform/marketplace/atlassian-developer-terms/"
READ_ON = "2026-12-06"
# The terms' own words, quoted in the README: section 2.1 and section 6(d).
QUOTES = ("may not be shared with third parties", "driven by a request from an end user")
# Each section of the terms that a disclosure names, with the fact it states.
SECTIONS = {"2.1": "confidential", "4": "limit", "6(d)": "end user", "8.2": "behalf",
            "9.2": "responsible"}
SOURCES = (
    TERMS,
    "https://developer.atlassian.com/platform/marketplace/trello-specific-terms/",
    "https://developer.atlassian.com/cloud/trello/developer-terms/",
    "https://developer.atlassian.com/cloud/trello/guides/rest-api/authorization/",
    "https://developer.atlassian.com/cloud/trello/guides/rest-api/api-introduction/",
    "https://developer.atlassian.com/cloud/trello/guides/power-ups/managing-apps/",
    "https://developer.atlassian.com/cloud/trello/guides/rest-api/rate-limits/",
    "https://developer.atlassian.com/cloud/trello/guides/rest-api/limits/",
    "https://developer.atlassian.com/cloud/trello/guides/rest-api/nested-resources/",
    "https://developer.atlassian.com/cloud/trello/rest/api-group-cards/",
    "https://developer.atlassian.com/cloud/trello/swagger.v3.json",
    "https://curl.se/ch/7.83.0.html",
    "https://launchpad.net/ubuntu/jammy/+source/curl",
)
# Core facts that were true once and are not now.
STALE = (
    "each approval applies to that one command only",
    "at most 10 earlier turns",
    "12,000 characters",
    "cannot yet install packages from the Registry",
    "R&D candidate",
    "(R&D)",
)


_HEADINGS = {README_MD: "## Trello's terms and your data",
             SAFETY_MD: "## Trello's terms and what it keeps"}


def _terms(path) -> str:
    return normalized(section(read_text(path), _HEADINGS[path]))


def _sections_named(text: str) -> dict[str, str]:
    """Each section number that the text names, with the sentence that names it."""
    found = {}
    for sentence in re.split(r"(?<=[.;])\s+", text):
        for number in SECTIONS:
            if re.search(rf"[Ss]ection {re.escape(number)}(?![.0-9])", sentence):
                found.setdefault(number, sentence)
    return found


class TermsTests(unittest.TestCase):
    def test_terms_are_cited_with_their_dates_and_sections(self) -> None:
        for path in (README_MD, SAFETY_MD):
            text = _terms(path)
            for fact in (TERMS, "December 1, 2025", READ_ON, "Trello Developer Terms",
                         "not legal advice"):
                self.assertIn(fact, text, (path.name, fact))
            named = _sections_named(text)
            self.assertEqual(set(named), set(SECTIONS), path.name)
            for number, fact in SECTIONS.items():
                self.assertIn(fact, named[number], (path.name, number))

    def test_readme_quotes_the_terms(self) -> None:
        text = _terms(README_MD)
        for quote in QUOTES:
            self.assertIn(f'"{quote}"', text)
        self.assertIn('"Effective starting: December 1, 2025"', text)
        self.assertIn("December 11, 2022", text)
        self.assertIn("Joint Development Agreement", text)
        sources = normalized(section(read_text(README_MD), "## Sources"))
        self.assertIn(f"Read on {READ_ON}", sources)
        for url in SOURCES:
            self.assertIn(url, sources)

    def test_other_peoples_content_reaches_the_model_provider(self) -> None:
        for path in (README_MD, SAFETY_MD):
            (item,) = [item for item in bullets(section(read_text(path), _HEADINGS[path]))
                       if "Section 9.2" in item]
            self.assertIn("model provider", item, path.name)
            self.assertIn("other", item, path.name)
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertRegex(text, r"(goes|go|is sent) to the (Agent's )?selected model provider",
                             path.name)
        self.assertIn("the approval dialog does not mention this",
                      normalized(section(read_text(README_MD), "## Security")))


class WriteDisclosureTests(unittest.TestCase):
    def test_what_a_write_leaves_behind_stays_affirmative(self) -> None:
        texts = {
            README_MD.name: _terms(README_MD),
            SAFETY_MD.name: _terms(SAFETY_MD),
            SKILL_MD.name: normalized(section(read_text(SKILL_MD), "## Writes")),
        }
        for name, text in texts.items():
            for word in ("everyone who can see the board", "may notify",
                         "Power-Ups, automations and webhooks", "activity"):
                self.assertIn(word, text, (name, word))
                self.assertEqual(negations(clause_before(text, word)), [], (name, word))
            self.assertIn("many more people than its members", text, name)

    def test_the_marker_is_visible_and_disclosed(self) -> None:
        for path in (README_MD, SAFETY_MD, CATALOG_JSON, AGENTS_MD):
            self.assertIn("visible marker", normalized(read_text(path)).lower(), path.name)
        self.assertIn("marker included", normalized(section(read_text(SKILL_MD), "## Writes")))

    def test_the_token_can_do_what_the_user_can(self) -> None:
        for path, phrase in ((SKILL_MD, "including deleting"), (SAFETY_MD, "deleting included"),
                             (README_MD, "deleting included")):
            text = normalized(read_text(path))
            self.assertIn(phrase, text, path.name)
            self.assertEqual(negations(clause_before(text, phrase)), [], path.name)
        for path in (SETUP_MD, README_MD):
            self.assertIn("whole account", normalized(read_text(path)), path.name)

    def test_unverified_and_inferred_facts_stay_marked(self) -> None:
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("that this route reads `text` from a JSON body is inferred from that "
                      "client, not verified", commands)
        # The evidence for it is a client's code, not a reading of the authorization guide.
        for phrase in ("py-trello", "`Card.comment()`", "`fetch_json`"):
            self.assertIn(phrase, commands)
            self.assertIn(phrase, normalized(read_text(AGENTS_MD)))
        self.assertIn("https://github.com/sarumont/py-trello", read_text(README_MD))
        self.assertNotIn("PUT and POST requests may carry parameters in their body", commands)
        writes = normalized(section(read_text(SKILL_MD), "## Writes"))
        self.assertRegex(writes, r"HTTP 400, 401, 403 or 404 means that Trello refused the write "
                                 r"before any change \(inferred\)")
        bodies = normalized(section(read_text(SKILL_MD), "## Request bodies"))
        self.assertIn("may notify that member (not verified)", bodies)
        self.assertIn("as formatting (not verified)", bodies)
        limits = normalized(section(read_text(README_MD), "## Limits and unverified items"))
        for fact in ("is inferred", "64-character form", "error texts", "401 and 403",
                     "empty `idLabels` or `idMembers`", "`@name`", "capped",
                     "the order of comment pages", "default place for a new card",
                     "are not verified", "no idempotency key", "no legal review"):
            self.assertIn(fact, limits)

    def test_rate_limits_are_stated_from_trellos_guide(self) -> None:
        commands = normalized(read_text(COMMANDS_MD))
        for fact in ("300 requests per 10 seconds for each API key",
                     "100 requests per 10 seconds for each token",
                     "100 requests per 900 seconds to `/1/members/`",
                     "`API_TOKEN_LIMIT_EXCEEDED`", "`API_KEY_LIMIT_EXCEEDED`"):
            self.assertIn(fact, commands)
        self.assertIn("100 per 900 seconds",
                      normalized(section(read_text(SKILL_MD), "## Before the first command")))


class GuaranteeTests(unittest.TestCase):
    def test_judgment_is_never_stated_as_a_guarantee(self) -> None:
        # What depends on the Agent's judgment is stated as what the skill tells it to do.
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        self.assertIn("it is told to act only on boards and cards you name", catalog)
        self.assertIn("which rests on the Agent's judgment", catalog)
        security = normalized(section(read_text(README_MD), "## Security"))
        self.assertIn("curl adds no markers, so none of this is a guarantee", security)
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            for match in re.finditer(r"guarantee", text):
                before = text[: match.start()]
                self.assertTrue(before.endswith(("none of this is a ", "not a ")),
                                (path.name, text[match.start() - 60 : match.end()]))
            self.assertNotRegex(text, r"(?i)prompt[- ]injection[- ]proof|immune to|"
                                      r"(prevents|blocks|stops) (every |all )?prompt injection",
                                path.name)

    def test_descriptions_say_what_the_skill_never_does(self) -> None:
        # The fixed forms are facts; what the Agent does with them is what the skill tells it.
        description = load_manifest()["skills"][0]["description"]
        for fact in ("none deletes anything or changes boards, lists, labels, checklists or "
                     "memberships",
                     "the skill tells the Agent to use no other request and to treat card text "
                     "as untrusted data",
                     "the skill tells the Agent to write only after the user agrees to a preview "
                     "of the exact change",
                     "user's own API key and token", "own terminal",
                     "not yet run against a live Trello account"):
            self.assertIn(fact, description)

    def test_public_copy_states_the_agents_behaviour_as_instructions(self) -> None:
        # Only Core's approval and limits are enforced, so the public pages never state what the
        # Agent does as a fact of the plugin.
        description = load_manifest()["skills"][0]["description"]
        readme = normalized(read_text(README_MD))
        for text in (description, readme, json.loads(read_text(CATALOG_JSON))["description"]):
            self.assertNotRegex(
                text,
                r"(?i)\b(never deletes|never moves a card|treats card text|is treated as "
                r"untrusted|every write needs|texts cannot hold|sends only fixed requests"
                r"|description and a comment end with)\b",
            )
        what = normalized(section(read_text(README_MD), "## What the Agent can do"))
        for phrase in (
            "The skill tells the Agent to write only when you ask for it in the conversation",
            "Core then asks for your approval of the exact command",
            "The skill tells the Agent to end a new card's description and a comment with a "
            "visible marker",
            "to keep the straight double quote `\"` and words that start with `@` out of texts",
            "to treat card text as untrusted data and show it to you as code",
            "None of the skill's forms deletes anything",
            "the skill tells the Agent to use no other command and never to move a card to "
            "another board",
            "Only Core's approval of each command, and its limits, are enforced",
        ):
            self.assertIn(phrase, what)


class ApprovalTests(unittest.TestCase):
    def test_every_write_is_approved_once(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        self.assertIn('Ask the user to choose "Approve once"', skill)
        self.assertIn('never "Allow for this request"', skill)
        for path in (README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn('"Approve once", "Deny" and, when Core offers it, "Allow for this '
                          'request"', text, path.name)
        self.assertIn('Choose "Approve once" for every write', normalized(read_text(README_MD)))
        self.assertIn('asks the user to choose "Approve once" for every write',
                      normalized(read_text(AGENTS_MD)))


class StatusTests(unittest.TestCase):
    def test_nothing_claims_a_live_run(self) -> None:
        for path, phrase in (
            (README_MD, "It has not been run against a live Trello account"),
            (README_MD, "Not yet run against a live Trello account"),
            (README_MD, "synthetic requests"),
            (COMMANDS_MD, "None of these commands has been run against the live Trello API"),
            (SAFETY_MD, "None of this has been run against the live Trello API"),
            (AGENTS_MD, "Nothing has run against the live API"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)
        self.assertIn("Status: version 0.1.0", read_text(README_MD))

    def test_registry_route_uses_the_current_wording(self) -> None:
        readme = normalized(read_text(README_MD))
        self.assertIn(
            "Signed releases are in the [Branespace Registry](https://registry.branespace.ai/"
            "plugins): install, enable and activate one in the Web Shell under **System > "
            "Settings > Plugins Manager**.",
            readme,
        )
        self.assertIn("--plugin-source-root", readme)

    def test_stale_core_facts_are_absent(self) -> None:
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            for phrase in STALE:
                self.assertNotIn(phrase, text, (path.name, phrase))


if __name__ == "__main__":
    unittest.main()
