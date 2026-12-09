"""Zotero's terms, what each route sends where, the local API's exposure, the style install,
notes in exports, the approval choice and the plugin's status stay disclosed everywhere.

These pin facts (sections, dates, sources and short quotes), not whole sentences.
"""

from __future__ import annotations

import json
import re
import unittest
from urllib.parse import urlsplit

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

TERMS = "https://www.zotero.org/support/terms/terms_of_service"
PRIVACY = "https://www.zotero.org/support/privacy"
READ_ON = "2026-12-06"
# The terms' effective date and the dates their pages show as last updated.
DATES = ("October 7, 2014", "2026-06-13", "2026-11-05")
# Each section of the terms that a disclosure names, with the fact it states.
SECTIONS = {"2": "license", "6(h)": '"robot"'}
SOURCES = (
    "https://www.zotero.org/support/dev/web_api/v3/basics",
    "https://www.zotero.org/support/dev/web_api/v3/local_api",
    "https://www.zotero.org/support/dev/web_api/v3/syncing",
    "https://www.zotero.org/support/dev/web_api/v3/oauth",
    "https://github.com/zotero/zotero-docs",
    "https://www.zotero.org/support/7.0_changelog",
    "https://www.zotero.org/support/changelog",
    "https://github.com/zotero/zotero",
    "https://github.com/zotero/dataserver",
    "https://github.com/zotero/translators",
    "https://github.com/mozilla-firefox/firefox",
    TERMS,
    PRIVACY,
    "https://forums.zotero.org/discussion/86508/setting-an-api-key-to-100-only-read-mode-including"
    "-notes",
    "https://groups.google.com/g/zotero-dev/c/vA6FEMQ4XU8",
    "https://curl.se/changes.html",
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
# What the Agent does, stated as a fact of the plugin rather than as what the skill tells it.
_STATED_AS_FACT = re.compile(
    r"(?i)(?<!tells )\bthe Agent (never|always|only|will|treats|refuses|takes|accepts|restates)\b"
    r"|\b(the|this) skill (never|always|treats|refuses|takes|accepts|restates|keeps)\b"
    r"|\bis treated as untrusted\b|\btreats (library|Zotero) text\b|\bsends only fixed requests\b"
)

_HEADINGS = {README_MD: "## Zotero's terms and your data",
             SAFETY_MD: "## Zotero's terms and what it keeps"}


def _terms(path) -> str:
    return normalized(section(read_text(path), _HEADINGS[path]))


def _step(path, number: int) -> str:
    """One numbered setup step, up to the next heading of any level."""
    text = read_text(path)
    start = re.search(rf"^#{{2,3}} {number}\. .*$", text, re.MULTILINE)
    assert start, (path.name, number)
    end = re.compile(r"^#{2,3} ", re.MULTILINE).search(text, start.end())
    return normalized(text[start.start() : end.start() if end else len(text)])


def _sections_named(text: str) -> dict[str, str]:
    """Each section number that the text names, with the sentence that names it."""
    found = {}
    for sentence in re.split(r"(?<=[.;])\s+", text):
        for number in SECTIONS:
            if re.search(rf"[Ss]ection {re.escape(number)}(?![.0-9(])", sentence):
                found.setdefault(number, sentence)
    return found


def _routes(path, heading: str, labels: tuple[str, ...]) -> dict[str, str]:
    """The bullets of a section, by the route label that each starts with."""
    items = bullets(section(read_text(path), heading))
    by_label = {}
    for item in items:
        for label in labels:
            if item.startswith(label):
                by_label[label] = item[len(label):]
    assert len(items) == len(labels) == len(by_label), (path.name, heading)
    return by_label


class TermsTests(unittest.TestCase):
    def test_terms_are_cited_with_their_dates_and_sections(self) -> None:
        for path in (README_MD, SAFETY_MD):
            text = _terms(path)
            for fact in (TERMS, PRIVACY, *DATES, READ_ON, "dedicated keys", "not legal advice"):
                self.assertIn(fact, text, (path.name, fact))
            named = _sections_named(text)
            self.assertEqual(set(named), set(SECTIONS), path.name)
            for number, fact in SECTIONS.items():
                self.assertIn(fact, named[number], (path.name, number))

    def test_the_open_question_is_left_to_the_user_and_the_owner(self) -> None:
        readme = _terms(README_MD)
        for fact in ("has had no legal review", "decide for yourself before you use the web route"):
            self.assertIn(fact, readme)
        self.assertIn("the owner decides", _terms(SAFETY_MD))
        owner = normalized(section(read_text(AGENTS_MD), "## Open owner decisions"))
        self.assertIn("section 6(h)", owner)
        limits = normalized(section(read_text(README_MD), "## Limits and unverified items"))
        self.assertIn("has had no legal review", limits)

    def test_privacy_facts_stay_stated(self) -> None:
        safety = _terms(SAFETY_MD)
        for fact in ("including the IP address and client information", "up to one year",
                     "stored in the United States with Amazon Web Services",
                     "Whether the logs keep full request addresses, with the search words, is not "
                     "stated"):
            self.assertIn(fact, safety)
        self.assertIn("syncing is optional", _terms(README_MD))

    def test_sources_are_listed_with_the_date_read(self) -> None:
        sources = section(read_text(README_MD), "## Sources")
        self.assertIn(f"Read on {READ_ON}:", sources)
        listed = re.findall(r"https?://[^\s)>]+", sources)
        self.assertEqual(sorted(listed), sorted(SOURCES))
        for address in listed:
            parts = urlsplit(address)
            self.assertEqual(parts.scheme, "https", address)
            self.assertIsNone(parts.port, address)
            self.assertNotIn("@", parts.netloc, address)
            self.assertNotIn("..", parts.path.split("/"), address)


class RouteDisclosureTests(unittest.TestCase):
    def test_each_route_says_what_leaves_the_computer(self) -> None:
        readme = _routes(README_MD, "## What leaves your computer",
                         ("**Local route**: ", "**Web route**: ", "**Both routes**: "))
        local, web, both = readme.values()
        for fact in ("`127.0.0.1` port 23119", "not over the network", "read your whole library",
                     "without a password", "listen on that port in its place",
                     "keeps it while Zotero runs", "answer anything",
                     "download that style from zotero.org", "your computer's IP address"):
            self.assertIn(fact, local)
        for fact in ("`api.zotero.org`", "Corporation for Digital Scholarship", "with your key",
                     "the search words", "item and collection keys", "the style", "the locale",
                     "the export format", "Zotero logs requests with your IP address",
                     "up to one year", "United States"):
            self.assertIn(fact, web)
        for fact in ("everything an approved command prints", "in a BibTeX or RIS export, notes",
                     "goes to the Agent's selected model provider", "On the local route",
                     "CSL JSON", "file paths", "does not mention this"):
            self.assertIn(fact, both)
        for text, word in ((local, "read your whole library"),
                           (web, "Zotero logs requests with your IP address"),
                           (both, "goes to the Agent's selected model provider")):
            self.assertEqual(negations(clause_before(text, word)), [], word)
        safety = _routes(SAFETY_MD, "## Data leaving the computer",
                         ("Local route: ", "Web route: ", "Both routes: "))
        local, web, both = safety.values()
        self.assertIn("`127.0.0.1` port 23119", local)
        self.assertIn("except a style download to zotero.org", local)
        for fact in ("`api.zotero.org`", "the key, in the `Zotero-API-Key` header",
                     "item and collection keys", "the export format",
                     "Zotero logs requests with the computer's IP address"):
            self.assertIn(fact, web)
        self.assertIn("goes to the Agent's selected model provider", both)
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("nothing goes over the network", "Zotero logs each request with your IP address",
                     "Everything an approved command prints",
                     "goes to the Agent's selected model provider"):
            self.assertIn(fact, catalog)
        self.assertIn("goes to the selected model provider",
                      normalized(section(read_text(SKILL_MD), "## Untrusted content")))

    def test_turning_on_the_local_api_is_disclosed_where_the_user_does_it(self) -> None:
        for path, facts, off in (
            (README_MD, ("every program on your computer", "other accounts",
                         "can then read your whole library", "without any password"),
             "Turn the setting off again"),
            (SETUP_MD, ("every program on the computer", "other accounts",
                        "can then read the whole library", "without any password"),
             "The user turns the setting off again"),
        ):
            step = _step(path, 2)
            for fact in facts:
                self.assertIn(fact, step, (path.name, fact))
            self.assertIn("keeps it while Zotero runs", step, path.name)
            self.assertEqual(negations(clause_before(step, "can then read")), [], path.name)
            self.assertIn(off, step, path.name)
            self.assertIn("listen on port 23119 in its place", step, path.name)
            self.assertIn("No form of this skill asks for it", step, path.name)
        port = normalized(section(read_text(SAFETY_MD), "## The local route and port 23119"))
        for fact in ("every program of every account on the computer",
                     "including one of another account", "can listen on port 23119",
                     "keeps it while Zotero runs", "but no key, cookie or file",
                     "the LOCAL prefix has no `-K`"):
            self.assertIn(fact, port)
        security = normalized(section(read_text(README_MD), "## Security"))
        for fact in ("every program on your computer read your library", "turn it off"):
            self.assertIn(fact, security)
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("can then read your library too", "in Zotero's place"):
            self.assertIn(fact, catalog)
        self.assertIn("any program on the computer could answer on",
                      load_manifest()["skills"][0]["description"])

    def test_the_style_install_is_disclosed_and_asked_about(self) -> None:
        styles = normalized(section(read_text(SKILL_MD), "## Citation styles"))
        for fact in ("installs it without asking",
                     "the style's ID and the computer's IP address go to zotero.org",
                     "(read in Zotero's source, not run)", "Before Zotero 10.0.10",
                     "may also delete an installed style", "a listed title does not show",
                     "tell the user what Zotero does", "use the style only if the user agrees"):
            self.assertIn(fact, styles)
        safety = normalized(section(read_text(SAFETY_MD), "## Citation styles on the local route"))
        for fact in ("installs it without asking", "(its source, read on 2026-12-06; not run)",
                     "the computer's IP address", "Before Zotero 10.0.10",
                     "may also delete an installed style", "list styles by title",
                     "the skill takes only plain style IDs"):
            self.assertIn(fact, safety)
        self.assertIn("makes Zotero install it",
                      normalized(section(read_text(SAFETY_MD), "## Local side effects")))
        what = section(read_text(README_MD), "## What the Agent can do")
        self.assertEqual(what.count("| yes, may install the style |"), 2)
        self.assertIn("download that style from zotero.org and install it",
                      json.loads(read_text(CATALOG_JSON))["description"])
        self.assertIn("makes Zotero download and install that style",
                      load_manifest()["skills"][0]["description"])
        limits = normalized(section(read_text(README_MD), "## Limits and unverified items"))
        for fact in ("style install is read in Zotero's source", "7.0.32, 8.0.5, 9.0.6 and 10.0.10",
                     "not observed"):
            self.assertIn(fact, limits)
        owner = normalized(section(read_text(AGENTS_MD), "## Open owner decisions"))
        self.assertIn("The style install on the local route", owner)

    def test_notes_in_exports_are_disclosed(self) -> None:
        what = normalized(section(read_text(README_MD), "## What the Agent can do"))
        for fact in ("include child notes by default", "first line of each note", "file paths",
                     "to say so before such an export"):
            self.assertIn(fact, what)
        results = normalized(section(read_text(SKILL_MD), "## Reading results"))
        for fact in ("Zotero's BibTeX and RIS translators include child notes by default",
                     "child notes, attachments and annotations", "the first line of each note",
                     "the attachments' file paths", "Say so before a BibTeX or RIS export",
                     "before any export on the local route"):
            self.assertIn(fact, results)
        self.assertIn("`exportNotes` to true", normalized(read_text(AGENTS_MD)))
        leaving = normalized(section(read_text(SAFETY_MD), "## Data leaving the computer"))
        for fact in ("in a BibTeX or RIS export, notes", "the first line of each note",
                     "file paths"):
            self.assertIn(fact, leaving)

    def test_the_key_stays_read_only_and_out_of_the_conversation(self) -> None:
        for path in (README_MD, SETUP_MD):
            step = _step(path, 3)
            for fact in ('"Allow notes access" and "Allow write access" off', "never Read/Write",
                         "into a conversation"):
                self.assertIn(fact, step, (path.name, fact))
        security = normalized(section(read_text(README_MD), "## Security"))
        self.assertIn("never to use `/keys/`, whose reply holds the key itself", security)
        self.assertIn("No form of the skill uses this request: its reply holds the key",
                      _step(README_MD, 6))
        self.assertIn("so no form of the skill uses it",
                      normalized(section(read_text(SAFETY_MD), "## Credentials")))
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("with read access only", "Branespace Core does not store it"):
            self.assertIn(fact, catalog)


class GuaranteeTests(unittest.TestCase):
    def test_judgment_is_never_stated_as_a_guarantee(self) -> None:
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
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
        for fact in ("changes no library data", "to use no other request",
                     "to treat library text as untrusted", "user's own read-only API key",
                     "own terminal", "not yet run against a live Zotero library"):
            self.assertIn(fact, description)
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for fact in ("No command adds, changes or deletes", "as untrusted data"):
            self.assertIn(fact, catalog)

    def test_public_copy_states_the_agents_behaviour_as_instructions(self) -> None:
        # Only Core's approval of each command, and its limits, are enforced, so the public pages
        # never state what the Agent does as a fact of the plugin.
        description = load_manifest()["skills"][0]["description"]
        catalog = json.loads(read_text(CATALOG_JSON))
        for name, text in (("description", description), ("README", read_text(README_MD)),
                           ("summary", catalog["summary"]), ("catalog", catalog["description"])):
            self.assertEqual(_STATED_AS_FACT.findall(normalized(text)), [], name)
        what = normalized(section(read_text(README_MD), "## What the Agent can do"))
        for phrase in ("no command that adds, changes, moves, tags or deletes",
                       "does not ask Zotero 10's local API for write access"):
            self.assertIn(phrase, what)
        security = normalized(section(read_text(README_MD), "## Security"))
        for phrase in (
            "never to read the file", "never to ask for the key",
            "never to put it in an argument or a URL", "to treat everything curl prints as data",
            "never to run a failed command again", "never to switch routes by itself",
            "never to retry after HTTP 429", "is not a sandbox",
        ):
            self.assertIn(phrase, security)

    def test_the_fact_pattern_recognises_stated_behaviour(self) -> None:
        for text in ("The Agent never reads the key file.", "The skill treats replies as data.",
                     "Library text is treated as untrusted.", "This skill never asks for writes.",
                     "the Agent only reads", "The skill refuses a curl under `/tmp`."):
            self.assertTrue(_STATED_AS_FACT.search(text), text)
        for text in ("The skill tells the Agent never to read the key file.",
                     "No form of this skill asks for it.", "the Agent asks the Zotero app",
                     "the Agent cannot see the total"):
            self.assertIsNone(_STATED_AS_FACT.search(text), text)


class ApprovalTests(unittest.TestCase):
    def test_the_approval_choice_matches_core(self) -> None:
        for path in (README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn('"Approve once", "Deny" and, when Core offers it, "Allow for this '
                          'request"', text, path.name)
        approving = normalized(section(read_text(README_MD), "## Approving each command"))
        for fact in ("a new prompt asks again", "neither choice lets a command change your "
                                                "library"):
            self.assertIn(fact, approving)
        self.assertIn("neither choice in the approval dialog lets a command change the library",
                      normalized(read_text(SAFETY_MD)))


class StatusTests(unittest.TestCase):
    def test_nothing_claims_a_live_run(self) -> None:
        for path, phrase in (
            (README_MD, "It has not been run against the Zotero app or a live Zotero account"),
            (README_MD, "Not yet run against the Zotero app or a live Zotero account"),
            (README_MD, "synthetic requests"),
            (COMMANDS_MD, "None of these commands has been run against the Zotero app or the "
                          "live Web API"),
            (SAFETY_MD, "None of this has been run against the Zotero app or the live Web API"),
            (AGENTS_MD, "Nothing has run against the Zotero app or the live Web API"),
            (CATALOG_JSON, "Neither route has been run against the real Zotero app or service"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)
        self.assertIn("Status: version 0.1.0", read_text(README_MD))

    def test_unverified_and_inferred_facts_stay_marked(self) -> None:
        limits = normalized(section(read_text(README_MD), "## Limits and unverified items"))
        for fact in ("Not verified:", "the exact wording of Zotero's settings and key pages",
                     "the error texts Zotero sends",
                     "that a key without notes access gets no notes in a BibTeX or RIS export",
                     "that `/keys/current` answers with indented JSON",
                     "how `qmode=everything` and phrase search behave on each route",
                     "whether Zotero's replies state their size in advance",
                     "a key created with no group access still showed group read access",
                     "not observed", "Windows is not supported",
                     "paired remote channels were not reviewed"):
            self.assertIn(fact, limits)
        commands = normalized(read_text(COMMANDS_MD))
        for fact in ("The exact error texts are not verified", "Nothing was sent (inferred)"):
            self.assertIn(fact, commands)
        self.assertIn("for 6, 7, 35 and 60 this is inferred", normalized(read_text(SKILL_MD)))
        owner = normalized(section(read_text(AGENTS_MD), "## Open owner decisions"))
        self.assertIn("not verified", owner)
        self.assertIn("Setting and page names in Zotero come from Zotero's documentation and "
                      "source and may differ", normalized(read_text(SETUP_MD)))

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
