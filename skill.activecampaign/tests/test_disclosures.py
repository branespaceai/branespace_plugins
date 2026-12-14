"""What leaves the computer, what a write can set off, what the approval dialog can show, the
approval choice and the plugin's status stay disclosed everywhere.

These pin facts (sections, dates, sources and short phrases), not whole sentences.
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
    clause_before,
    load_manifest,
    negations,
    normalized,
    read_text,
    section,
)

READ_ON = "2026-12-06"
REFERENCE = "https://developers.activecampaign.com/reference/"
SOURCES = (
    *(REFERENCE + page for page in (
        "url", "authentication", "rate-limits", "pagination", "errors", "list-all-contacts",
        "get-contact", "create-a-new-contact", "update-a-contact-new", "list-all-deals",
        "retrieve-a-deal", "create-a-deal-new", "update-a-deal-new", "list-all-pipelines",
        "create-a-contact-note", "retrieve-contact-notes", "create-a-deal-note",
        "retrieve-deal-notes", "get-user-loggedin", "list-all-users", "retrieve-api-credentials",
        "reset-an-api-key", "create-a-new-group",
    )),
    "https://developers.activecampaign.com/page/webhooks",
    "https://www.activecampaign.com/legal/api-license-agreement",
    "https://help.activecampaign.com/hc/en-us/articles/115001736904",
    "https://help.activecampaign.com/hc/en-us/articles/115000364264",
    "https://curl.se/docs/manpage.html",
    "https://curl.se/ch/7.83.0.html",
    "https://curl.se/ch/7.87.0.html",
)
# Statements that no check can back: the personal-data and untrusted-content rules rest on the
# Agent's judgement, and no curl or ActiveCampaign behaviour is a boundary against prompt
# injection.
_GUARANTEE = re.compile(
    r"(?i)\b(?:never|won't|will not) (?:sends?|shares?|leaks?|exposes?|repeats?) [^.;]{0,40}"
    r"personal data|\b(?:prevents?|protects? against|stops?|blocks?) prompt injection"
    r"|\bimmune\b|\bguarantees\b|\bThe Agent (?:never|always) (?!to )"
)
# Words that a document may use only to deny them.
_DENIED = ("guarantee", "boundary against")
# Core facts that were true once and are not now.
STALE = (
    "each approval applies to that one command only",
    "at most 10 earlier turns",
    "12,000 characters",
    "cannot yet install packages from the Registry",
    "R&D candidate",
    "(R&D)",
)


def _text(path) -> str:
    if path == CATALOG_JSON:
        return normalized(json.loads(read_text(CATALOG_JSON))["description"])
    return normalized(read_text(path))


def _part(path, heading: str) -> str:
    return normalized(section(read_text(path), heading))


class PersonalDataTests(unittest.TestCase):
    def test_contact_records_are_named_as_personal_data_of_other_people(self) -> None:
        for path, heading in ((README_MD, "## Personal data"), (SKILL_MD, "## Personal data"),
                              (SAFETY_MD, "## Personal data")):
            text = _part(path, heading)
            for fact in ("IP addresses", "model provider", "email address"):
                self.assertIn(fact, text, (path.name, fact))
        for text in (_text(README_MD), _part(SKILL_MD, "## Personal data"), _text(CATALOG_JSON)):
            self.assertIn("personal data about other people", text)
        self.assertIn("Contact records are personal data of other people",
                      load_manifest()["skills"][0]["description"])
        for path, heading in ((README_MD, "## Personal data"), (SAFETY_MD, "## Personal data")):
            text = _part(path, heading)
            self.assertIn("not legal advice", text, path.name)
            self.assertRegex(text, r"approval dialog does not say", path.name)

    def test_what_leaves_the_computer_is_stated(self) -> None:
        readme = _part(README_MD, "## Personal data")
        for fact in ("**To ActiveCampaign** go your key, your searches, the IDs",
                     "**To the Agent's model provider** goes everything curl prints"):
            self.assertIn(fact, readme)
        safety = _part(SAFETY_MD, "## Data leaving the computer")
        for fact in ("Each command sends the key, the route, any search text, IDs and written "
                     "values to ActiveCampaign", "Everything curl prints is sent to the Agent's "
                     "selected model provider", "Never put secrets in a write"):
            self.assertIn(fact, safety)
        self.assertIn("goes to the Agent's selected model provider", _text(CATALOG_JSON))
        self.assertIn("everything a command prints reaches the model provider",
                      load_manifest()["skills"][0]["description"])

    def test_judgement_is_never_stated_as_a_guarantee(self) -> None:
        statements = {
            "plugin.json": load_manifest()["skills"][0]["description"],
            "catalog.json": _text(CATALOG_JSON),
            **{path.name: _text(path) for path in DOCUMENTS if path != CATALOG_JSON},
        }
        for name, text in statements.items():
            self.assertNotRegex(text, _GUARANTEE, name)
            # Every guarantee or boundary that a document names is one it denies.
            for word in _DENIED:
                start = 0
                while (index := text.lower().find(word, start)) >= 0:
                    clause = clause_before(text.lower(), word, index)
                    self.assertTrue(negations(clause), (name, clause))
                    start = index + 1
        self.assertIn("That rests on the Agent's judgement, so it is not a guarantee",
                      _part(README_MD, "## Personal data"))
        self.assertIn("so public copy never states it as a guarantee", _text(AGENTS_MD))
        self.assertIn("none of this is a guarantee", _part(README_MD, "## Security"))
        for text in ("The Agent never shares personal data.", "It blocks prompt injection.",
                     "The skill guarantees that.", "never sends a contact's personal data",
                     "The Agent never reads the file."):
            self.assertRegex(text, _GUARANTEE, text)
        for text in ("The skill tells the Agent never to read the file.",
                     "That rests on the Agent's judgement, so it is not a guarantee."):
            self.assertNotRegex(text, _GUARANTEE, text)


class WriteEffectTests(unittest.TestCase):
    def test_writes_can_start_automations_webhooks_and_notifications(self) -> None:
        for path in (README_MD, SAFETY_MD):
            text = _part(path, "## What a write can set off")
            for fact in ("webhooks", 'initiation options include "By the API"', "automations",
                         "emails or SMS", "deal notifications", "may email users",
                         "whether a change made through the API sends them is not verified",
                         "counts toward", "contact limit", "auto-upgrade",
                         "could not be read for this skill", "cannot see or stop",
                         "in every preview"):
                self.assertIn(fact, text, (path.name, fact))
        self.assertIn("Check your automations before you let the Agent move deals",
                      _part(README_MD, "## What a write can set off"))
        self.assertIn("automations and webhooks, which may send emails, and ActiveCampaign's "
                      "deal notifications may email your colleagues; the skill cannot see or "
                      "stop them", _text(CATALOG_JSON))

    def test_least_privilege_is_advised(self) -> None:
        layers = _part(SAFETY_MD, "## Layers that protect the account")
        for fact in ("describes no scopes", "(inferred)", "A dedicated user",
                     "The user's approval of each command", "grants no authority"):
            self.assertIn(fact, layers)
        security = _part(README_MD, "## Security")
        for fact in ("The key has no scopes", "a dedicated user in a limited group",
                     "Core's computer resource is not a sandbox"):
            self.assertIn(fact, security)
        self.assertIn("dedicated ActiveCampaign user with limited permissions",
                      _text(CATALOG_JSON))


class ApprovalDialogTests(unittest.TestCase):
    def test_what_the_dialog_can_and_cannot_show_about_the_address(self) -> None:
        texts = {
            README_MD.name: _part(README_MD, "## Approving each command"),
            SAFETY_MD.name: _part(SAFETY_MD, "## The API address"),
            COMMANDS_MD.name: _part(COMMANDS_MD, "## The API address"),
        }
        for name, text in texts.items():
            for fact in ("JSON quoting", "shows every other character as it is",
                         "the whole address", "invisible", "another alphabet", "Developer tab"):
                self.assertIn(fact, text, (name, fact))
            self.assertRegex(text, r"cannot say whether the account name is (yours|the "
                                   r"user's own)", name)
        self.assertIn("no approval can confirm", texts[README_MD.name])
        self.assertIn("cannot reveal a look-alike letter in the address", _text(CATALOG_JSON))
        self.assertIn("each new host needs an owner decision", texts[SAFETY_MD.name])

    def test_every_write_is_approved_once(self) -> None:
        skill = _text(SKILL_MD)
        self.assertIn('Ask the user to choose "Approve once"', skill)
        self.assertIn('never "Allow for this request"', skill)
        for path in (README_MD, AGENTS_MD):
            self.assertIn('"Approve once", "Deny" and, when Core offers it, "Allow for this '
                          'request"', _text(path), path.name)
        self.assertIn('Choose "Approve once" for every write', _text(README_MD))
        self.assertIn('its own "Approve once"', _text(SAFETY_MD))


class StatusTests(unittest.TestCase):
    def test_nothing_claims_a_live_run(self) -> None:
        for path, phrase in (
            (README_MD, "It has not been run against a live ActiveCampaign account"),
            (README_MD, "Not yet run against a live ActiveCampaign account"),
            (README_MD, "synthetic requests"),
            (COMMANDS_MD, "None of these commands has been run against a live ActiveCampaign "
                          "account"),
            (SAFETY_MD, "None of this has been run against a live ActiveCampaign account"),
            (AGENTS_MD, "Nothing has run against the live API"),
            (AGENTS_MD, "No request with a credential was sent"),
            (CATALOG_JSON, "Not yet run against a live ActiveCampaign account"),
        ):
            self.assertIn(phrase, _text(path), path.name)
        self.assertIn("Status: version 0.1.0", read_text(README_MD))

    def test_unverified_items_are_marked(self) -> None:
        limits = _part(README_MD, "## Limits and unverified items")
        for fact in ("`+` in a search", "`filters%5Bsearch%5D` is not verified", "`limit` and "
                     "`offset` on the deals and pipelines routes", "inferred from the "
                     "reference's 403 answers", "`pgDealListAll` means seeing all deals from "
                     "its name", "`@name`", "paid seat", "`/var/home`", "a name with `@`",
                     "fails closed", "search listings", "API License Agreement",
                     "internal business purposes", "excessive API calls", "limit or suspend",
                     "not legal advice", "cannot be checked mechanically",
                     "Windows is not supported"):
            self.assertIn(fact, limits)
        commands = _text(COMMANDS_MD)
        for fact in ("(not verified for this route)", "not against ActiveCampaign",
                     "is not verified", "(inferred; not verified)"):
            self.assertIn(fact, commands)
        for path in (SETUP_MD, README_MD):
            self.assertIn("menu names not verified", _text(path), path.name)

    def test_address_evidence_is_recorded(self) -> None:
        agents = _text(AGENTS_MD)
        for fact in ("RDAP", "MarkMonitor", "Cloudflare", "`*.api-us1.com`",
                     "explicitly not guaranteed", "each new host needs an owner decision"):
            self.assertIn(fact, agents)

    def test_sources_and_dates(self) -> None:
        sources = _part(README_MD, "## Sources")
        self.assertIn(f"Read on {READ_ON}", sources)
        for url in SOURCES:
            self.assertIn(url, sources)
        for path in (README_MD, COMMANDS_MD):
            self.assertIn(READ_ON, _text(path), path.name)
        self.assertIn(f"Owner decisions ({READ_ON})", read_text(AGENTS_MD))

    def test_registry_route_uses_the_current_wording(self) -> None:
        self.assertIn(
            "Signed releases are in the [Branespace Registry](https://registry.branespace.ai/"
            "plugins): install, enable and activate one in the Web Shell under **System > "
            "Settings > Plugins Manager**.",
            _text(README_MD),
        )

    def test_stale_core_facts_are_absent(self) -> None:
        for path in DOCUMENTS:
            text = _text(path)
            for phrase in STALE:
                self.assertNotIn(phrase, text, (path.name, phrase))


if __name__ == "__main__":
    unittest.main()
