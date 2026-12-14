"""What DeepL keeps, the approval choice and the plugin's status stay disclosed everywhere.

These pin facts (sections, dates, sources and DeepL's own short quotes), not whole sentences.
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
    SKILL_MD,
    clause_before,
    load_manifest,
    negations,
    normalized,
    read_text,
    section,
)

TERMS = "https://www.deepl.com/en/pro-license"
PRIVACY = "https://www.deepl.com/en/privacy"
READ_ON = "2026-12-06"
# DeepL's own words, quoted in the README: terms 3.3.2 and 8.3.11, Privacy Policy sections 3
# and 4.
QUOTES = (
    "DeepL API Developer reserves the right to perpetually store any Content or Processed "
    "Content.",
    "to train and improve our neural networks and algorithms",
    "Customer shall not process any personal data with the API.",
    "your texts will not be used to improve the quality of our services",
)
# What each disclosure says for each kind of key, with the section that says it: for a free
# key, permanent storage (terms 3.3.2), training (Privacy Policy section 13, which refers to
# section 3) and no personal data (terms 8.3.11); for any other key, temporary storage (3.1.2),
# encrypted copies for at most 72 hours (3.1.4) and no use to improve the services (Privacy
# Policy section 4); for both, DeepL's choice of where it processes (3.1.3).
FACTS = {
    "free": ("permanently", "train and improve", "personal data"),
    "paid": ("temporarily", "72 hours", "used to improve"),
    "both": ("third-party cloud",),
}
TERMS_SECTIONS = {"free": ("3.3.2", "8.3.11"), "paid": ("3.1.2", "3.1.4"), "both": ("3.1.3",)}
PRIVACY_SECTIONS = {"free": ("13", "3"), "paid": ("4",), "both": ()}
# The words whose clause must stay affirmative, so that "may store permanently" cannot become
# "never stores permanently": storage and training for a free key, temporary storage for any
# other key.
AFFIRMED = {"free": ("permanently", "train"), "paid": ("temporarily",), "both": ()}
# A guarantee that no check can back: the personal-data rule rests on the Agent's judgment.
_GUARANTEE = re.compile(r"never sends [^.;]{0,40}personal data")
# Core facts that were true once and are not now.
STALE = (
    "each approval applies to that one command only",
    "at most 10 earlier turns",
    "12,000 characters",
    "cannot yet install packages from the Registry",
    "R&D candidate",
    "(R&D)",
)


def _keeps(path) -> str:
    heading = {README_MD: "## What DeepL does with your texts"}.get(path, "## What DeepL keeps")
    return normalized(section(read_text(path), heading))


def _parts(path) -> dict[str, str]:
    """The disclosure's bullets for a free key, for any other key and for both."""
    text = _keeps(path)
    free, paid, both = (text.index(marker) for marker in ("**Free key", "**Any other key",
                                                          "**Both.**"))
    return {"free": text[free:paid], "paid": text[paid:both], "both": text[both:]}


class StorageDisclosureTests(unittest.TestCase):
    def test_each_disclosure_names_its_sources_and_dates(self) -> None:
        for path in (README_MD, SKILL_MD, SAFETY_MD):
            text = _keeps(path)
            for fact in (TERMS, PRIVACY, "August 2026", "October 2026", READ_ON):
                self.assertIn(fact, text, (path.name, fact))

    def test_each_kind_of_key_gets_its_own_facts_and_sections(self) -> None:
        for path in (README_MD, SKILL_MD, SAFETY_MD):
            for kind, text in _parts(path).items():
                label = (path.name, kind)
                for fact in FACTS[kind]:
                    self.assertIn(fact, text, (*label, fact))
                for number in TERMS_SECTIONS[kind]:
                    self.assertRegex(text, rf"[Ss]ection {re.escape(number)}\b", (*label, number))
                for number in PRIVACY_SECTIONS[kind]:
                    self.assertRegex(text, rf"\({number}\)|section {number}(?![.0-9])",
                                     (*label, number))
                for word in AFFIRMED[kind]:
                    self.assertEqual(negations(clause_before(text, word)), [], (*label, word))
            self.assertRegex(_parts(path)["paid"], r"not (be )?used to improve", path.name)

    def test_readme_quotes_deepl_and_names_the_update_dates(self) -> None:
        text = _keeps(README_MD)
        for quote in QUOTES:
            self.assertIn(f'"{quote}"', text)
        self.assertIn('"Last update: August 2026"', text)
        self.assertIn('"Last update: October 2026"', text)
        for number in ("1.13", "3.3.3", "8.1.5"):
            self.assertIn(f"section {number}", text)
        self.assertIn("not legal advice", text)
        sources = normalized(section(read_text(README_MD), "## Sources"))
        self.assertIn(f"Read on {READ_ON}", sources)
        for url in (TERMS, PRIVACY):
            self.assertIn(url, sources)

    def test_the_agent_discloses_before_the_first_translation(self) -> None:
        before = normalized(section(read_text(SKILL_MD), "## Before the first command"))
        self.assertIn("Before the first translation of the conversation, tell the user what "
                      "DeepL's terms say", before)
        consent = normalized(section(read_text(SKILL_MD), "## Characters and consent"))
        for phrase in ("that the text goes to DeepL", "which kind of key it uses",
                       '"Approve once"'):
            self.assertIn(phrase, consent)
        for path in (README_MD, CATALOG_JSON):
            self.assertRegex(normalized(read_text(path)),
                             r"Agent (first )?tells you .{0,40}before the first translation")

    def test_no_personal_data_with_a_free_key(self) -> None:
        skill = _keeps(SKILL_MD)
        for phrase in ("With a free key, never send a text that holds personal data",
                       "the user's own included", "placeholders", "If the user insists",
                       "do not send it"):
            self.assertIn(phrase, skill)
        checklist = normalized(section(read_text(README_MD), "## Approving each command"))
        self.assertIn("with `free.curl`, no personal data", checklist)

    def test_the_personal_data_rule_is_never_stated_as_a_guarantee(self) -> None:
        statements = {
            "plugin.json": load_manifest()["skills"][0]["description"],
            "catalog.json": json.loads(read_text(CATALOG_JSON))["description"],
            README_MD.name: _keeps(README_MD),
            SAFETY_MD.name: _keeps(SAFETY_MD),
            AGENTS_MD.name: normalized(read_text(AGENTS_MD)),
        }
        for name, text in statements.items():
            self.assertRegex(text, r"recognis(es|ing) personal data", name)
            self.assertNotRegex(text, _GUARANTEE, name)
        for path in DOCUMENTS:
            self.assertNotRegex(normalized(read_text(path)), _GUARANTEE, path.name)

    def test_storage_statements_stay_affirmative_in_the_short_descriptions(self) -> None:
        description = load_manifest()["skills"][0]["description"]
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text, words in (("plugin.json", description, ("permanently", "training")),
                                  ("catalog.json", catalog,
                                   ("permanently", "training", "temporarily"))):
            for word in words:
                self.assertEqual(negations(clause_before(text, word)), [], (name, word))


class ReadmeLimitTests(unittest.TestCase):
    def test_the_readme_names_what_the_skill_changes_or_cannot_check(self) -> None:
        readme = read_text(README_MD)
        can_do = normalized(section(readme, "## What the Agent can do"))
        limits = normalized(section(readme, "## Limits and unverified items"))
        for text in (can_do, limits):
            self.assertIn("straight double quote `\"`", text)
        self.assertIn("key limits (not verified)", limits)
        self.assertIn("8.3.5", limits)
        self.assertIn('"may not be stored in configuration files in plain text"', limits)
        approving = normalized(section(readme, "## Approving each command"))
        for phrase in ("look-alike letter", "no approval can confirm"):
            self.assertIn(phrase, approving)

    def test_usage_figures_are_read_as_deepl_documents_them(self) -> None:
        # DeepL returns 1000000000000 when no limit is configured, and only Pro API replies carry
        # the key's own fields.
        texts = {
            SKILL_MD.name: normalized(section(read_text(SKILL_MD), "## Reading results")),
            COMMANDS_MD.name: normalized(section(read_text(COMMANDS_MD), "## 1. Check usage")),
        }
        for name, text in texts.items():
            self.assertRegex(text, r"1000000000000 when no limit is configured", name)
            self.assertIn("Pro Classic", text, name)
            self.assertIn("Pro API accounts", text, name)
            self.assertNotIn("the most allowed;", text, name)


class ApprovalTests(unittest.TestCase):
    def test_every_translation_is_approved_once(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        self.assertIn('Ask the user to choose "Approve once"', skill)
        self.assertIn('never "Allow for this request"', skill)
        for path in (README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn('"Approve once", "Deny" and, when Core offers it, "Allow for this '
                          'request"', text, path.name)
        self.assertIn('Choose "Approve once" for every translation',
                      normalized(read_text(README_MD)))


class StatusTests(unittest.TestCase):
    def test_nothing_claims_a_live_run(self) -> None:
        for path, phrase in (
            (README_MD, "It has not been run against a live DeepL account"),
            (README_MD, "Not yet run against a live DeepL account"),
            (README_MD, "synthetic requests"),
            (COMMANDS_MD, "None of these commands has been run against the live DeepL API"),
            (SAFETY_MD, "None of this has been run against the live DeepL API"),
            (AGENTS_MD, "Nothing has run against the live API"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)
        self.assertIn("Status: version 0.1.0", read_text(README_MD))

    def test_registry_route_uses_the_current_wording(self) -> None:
        self.assertIn(
            "Signed releases are in the [Branespace Registry](https://registry.branespace.ai/"
            "plugins): install, enable and activate one in the Web Shell under **System > "
            "Settings > Plugins Manager**.",
            normalized(read_text(README_MD)),
        )

    def test_stale_core_facts_are_absent(self) -> None:
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            for phrase in STALE:
                self.assertNotIn(phrase, text, (path.name, phrase))


if __name__ == "__main__":
    unittest.main()
