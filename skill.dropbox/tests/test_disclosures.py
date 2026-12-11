"""Dropbox's terms, what a save leaves behind, where data goes, the approval choice and the
plugin's status stay disclosed everywhere.

These pin facts (dates, sources and short phrases), not whole sentences.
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
    load_manifest,
    normalized,
    numbered,
    read_text,
    section,
)

TERMS = "https://www.dropbox.com/developers/reference/tos"
SOURCES = {
    "2026-12-07": (
        "https://docs.dropboxapi.com/dropbox-api/docs/oauth",
        "https://docs.dropboxapi.com/dropbox-api/docs/get-started/authorization",
        "https://docs.dropboxapi.com/dropbox-api/docs/get-started/tutorial/app-console",
        "https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/developer-guide",
        "https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/branding-guide",
        "https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/"
        "request-response-formats",
        "https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/json-encoding",
        "https://docs.dropboxapi.com/dropbox-api/docs/error-handling",
        "https://docs.dropboxapi.com/dropbox-api/docs/performance",
        "https://docs.dropboxapi.com/dropbox-api/api-reference/user-endpoints/files/list-folder",
        "https://github.com/dropbox/dropbox-api-spec",
        TERMS,
        "https://github.com/pimalaya/ortie/tree/v3.1.0",
    ),
    "2026-12-09": (
        "https://curl.se/docs/manpage.html",
        "https://curl.se/ch/7.83.0.html",
        "https://launchpad.net/ubuntu/jammy/+source/curl",
    ),
    "2026-12-10": (
        "https://docs.dropboxapi.com/dropbox-api/docs/oauth",
        "https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/developer-guide",
        "https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/branding-guide",
        "https://github.com/dropbox/dropbox-api-spec/tree/505b07f",
    ),
}
# Core facts that were true once and are not now, and labels the public copy no longer uses.
STALE = (
    "each approval applies to that one command only",
    "at most 10 earlier turns",
    "12,000 characters",
    "cannot yet install packages from the Registry",
    "R&D candidate",
    "(R&D)",
)
_PROVIDER = re.compile(r"(goes|go|is sent) to the (Agent's )?selected model provider")


def _part(path, heading: str) -> str:
    return normalized(section(read_text(path), heading))


class TermsTests(unittest.TestCase):
    def test_terms_and_dropboxs_guidance_on_registering_apps_are_stated(self) -> None:
        terms = _part(README_MD, "## Dropbox's terms and your app")
        for fact in (TERMS, "posted March 1, 2025", "Developer Terms and Conditions",
                     "which you read first", "development status",
                     "Setup step 4 is what Dropbox's OAuth guide asks app makers not to tell "
                     "their users to do",
                     'Its section "Testing with a generated token" says: "Do not instruct your '
                     'users to register their own Dropbox application"',
                     "in another case only: software that wraps the Dropbox platform for other "
                     "developers to use",
                     '"must still sign up for their own Dropbox app key"',
                     "so that passage does not cover this skill",
                     "this was not discussed with Dropbox",
                     "must not contain the word Dropbox"):
            self.assertIn(fact, terms)
        for gone in ("is for you to judge", "such a tool", "pulls two ways"):
            self.assertNotIn(gone, normalized(read_text(README_MD)))
        decisions = _part(AGENTS_MD, "## Open owner decisions")
        (register,) = [item for item in decisions.split("- **")
                       if item.startswith("Who registers the Dropbox app.**")]
        for fact in ('section "Testing with a generated token"',
                     '"Do not instruct your users to register their own Dropbox application"',
                     '"must still sign up for their own Dropbox app key"',
                     "covers only software that wraps the platform for other developers to use",
                     "so it does not support step 4",
                     "ship as disclosed, or the owner registers one Branespace Dropbox app",
                     "PKCE", "no secret in any file", "changes the 2026-12-06 decision",
                     "Legal or vendor review may be wanted"):
            self.assertIn(fact, register)
        (name,) = [item for item in decisions.split("- **")
                   if item.startswith('The display name "Dropbox".**')]
        for fact in ("shouldn't include the word \"Dropbox\"", "can't begin with \"drop\"",
                     '"may not confuse or mislead users into thinking your app is affiliated"',
                     '"to identify or direct a user to a Dropbox integration"',
                     "is the owner's call", '0.1.0 keeps "Dropbox"'):
            self.assertIn(fact, name)
        self.assertIn("Developer Terms", _part(SETUP_MD, "## 4. Create the Dropbox app"))
        self.assertIn("Developer Terms", json.loads(read_text(CATALOG_JSON))["description"])

    def test_sources_are_listed_with_the_dates_they_were_read(self) -> None:
        sources = _part(README_MD, "## Sources")
        for date, urls in SOURCES.items():
            self.assertIn(f"Read on {date}:", sources)
            start = sources.index(f"Read on {date}:")
            for url in urls:
                self.assertIn(url, sources[start:], url)
        for fact in ("`files.stone`, commit 505b07f (2026-12-03)", "io-oauth 0.8.0",
                     "`auth.stone` (`AuthError`, the reasons of HTTP 401)",
                     "`team_log.stone` (`ActorLogInfo`, `EventTypeArg`)",
                     '"Testing with a generated token"'):
            self.assertIn(fact, sources)
        self.assertIn("as read on 2026-12-07", normalized(read_text(README_MD)))


class DataTests(unittest.TestCase):
    def test_output_reaches_the_model_provider(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            self.assertRegex(normalized(read_text(path)), _PROVIDER, path.name)
        leaves = _part(README_MD, "## What leaves this computer")
        for fact in ("your access token, in the `Authorization` header",
                     "including other people's content in shared folders",
                     "The approval dialog does not say so", "may sync and show it"):
            self.assertIn(fact, leaves)
        data = _part(SAFETY_MD, "## Data leaving the computer")
        for fact in ("including other people's content in shared folders",
                     "dialog does not say so", "may sync it"):
            self.assertIn(fact, data)
        for text in (leaves, data):
            self.assertIn("the team keeps a detailed activity log that its administrators can "
                          "read; whether it records this app's reads and saves is not verified",
                          text)
            for fact in ("(`team_log.stone`) names an app as a possible actor (`app`)",
                         "linking an app (`app_link_user`)", "downloading files (`file_download`)",
                         "adding files (`file_add`)"):
                self.assertIn(fact, text)
        agents = _part(AGENTS_MD, "## Builder's decisions (2026-12-07), with evidence")
        for fact in ("- **Team activity log.** `team_log.stone` (commit 505b07f",
                     "an `app` member in `ActorLogInfo`", "`app_link_user`", "`file_download`",
                     "`file_add`", "is not verified"):
            self.assertIn(fact, agents)
        self.assertIn("## Other people's data", read_text(SAFETY_MD))

    def test_a_save_may_sync_and_notify(self) -> None:
        review = numbered(section(read_text(SKILL_MD), "## Saving a text file"))[5]
        self.assertIn("may sync and show the new file", review)
        self.assertIn("so the user's Dropbox apps may notify them as usual",
                      normalized(read_text(COMMANDS_MD)))
        self.assertIn("the user's apps may notify them", normalized(read_text(AGENTS_MD)))

    def test_access_types_and_the_upload_tokens_power(self) -> None:
        for path, phrase in (
            (SKILL_MD, "The upload token can change and delete every file"),
            (SAFETY_MD, "also allows changing, moving and deleting every file that the app can "
                        "reach"),
            (SETUP_MD, "That file's token can change and delete every file that the app can "
                       "reach"),
            (README_MD, "The upload token can then change and delete every one of those files"),
            (README_MD, "That token can change and delete every file that your app can reach"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)
        for path in (SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertRegex(text, r"(App folder|limited to its own folder)", path.name)
            self.assertRegex(text, r"(?i)recommended", path.name)
        for path in (SAFETY_MD, SETUP_MD, README_MD):
            self.assertIn("including folders that others share with", normalized(read_text(path)),
                          path.name)


class GuaranteeTests(unittest.TestCase):
    def test_judgment_is_never_stated_as_a_guarantee(self) -> None:
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        self.assertIn("The skill tells the Agent to treat file names and file text as untrusted "
                      "data, which rests on the Agent's judgment", catalog)
        security = _part(README_MD, "## Security")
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

    def test_public_copy_states_the_agents_behaviour_as_instructions(self) -> None:
        # Only Core's approval and limits are enforced, so the public pages never state what the
        # Agent does as a fact of the plugin.
        description = load_manifest()["skills"][0]["description"]
        readme = normalized(read_text(README_MD))
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for text in (description, readme, catalog):
            self.assertNotRegex(
                text,
                r"(?i)\b(the agent never (deletes|saves|reads)|treats file (names|text)|is "
                r"treated as untrusted|every save needs|every command is one of|sends only "
                r"fixed requests|never (sends|resends) a save)\b",
            )
        what = _part(README_MD, "## What the Agent can do")
        for phrase in (
            "The skill tells the Agent to save only when you ask for it in the conversation",
            "after a review of the exact path and text and your agreement",
            "never into a shared folder",
            "Core then asks for your approval of the exact command",
            "to treat file names and file text as untrusted data and show them to you as code",
            "never to send a save whose outcome is unclear again by itself",
            "the skill tells the Agent to use no other command",
            "Only Core's approval of each command, and its limits, are enforced",
        ):
            self.assertIn(phrase, what)
        self.assertIn("None of the skill's forms deletes, moves, renames, copies or shares files "
                      "or changes sharing", readme)
        for phrase in ("the skill tells the Agent to use no other request and to treat file "
                       "names and text as untrusted data",
                       "only after the user agrees to its exact path and text"):
            self.assertIn(phrase, description)

    def test_unverified_and_inferred_facts_stay_marked(self) -> None:
        commands = normalized(read_text(COMMANDS_MD))
        self.assertRegex(commands, r"HTTP 400, 401, 403, 409 or 429 means that Dropbox refused "
                                   r"it before any change \(inferred\)")
        self.assertIn("Nothing was sent (inferred)", commands)
        self.assertIn("Dropbox refuses it (HTTP 400 or 401; not verified)", commands)
        limits = _part(README_MD, "## Limitations and unverified items")
        for fact in ("Not run against a live Dropbox account", "both sign-ins of one app side by "
                     "side", "the replies' exact shapes are not verified", "`account_info.read`",
                     "only on some Dropbox plans", "cannot page a search", "a file's name does "
                     "not prove its content", "not verified that any has them",
                     "`limit` is approximate", "8,192-byte argument limit", "7.83.0",
                     "Windows is not supported", "paired remote channels were not reviewed"):
            self.assertIn(fact, limits)
        self.assertIn("side by side is not verified", _part(SETUP_MD, "## 6. Sign in with Ortie"))


class ApprovalTests(unittest.TestCase):
    def test_every_save_is_approved_once(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        self.assertIn('Ask the user to choose "Approve once"', skill)
        self.assertIn('never "Allow for this request"', skill)
        for path in (README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertIn('"Approve once", "Deny" and, when Core offers it, "Allow for this '
                          'request"', text, path.name)
        self.assertIn('Choose "Approve once" for every save', normalized(read_text(README_MD)))
        self.assertIn('asks the user to choose "Approve once" for the save',
                      normalized(read_text(AGENTS_MD)))
        self.assertIn('the Agent asks the user to choose "Approve once" for every save',
                      normalized(read_text(SAFETY_MD)))
        self.assertIn('for which you choose "Approve once"',
                      json.loads(read_text(CATALOG_JSON))["description"])


class StatusTests(unittest.TestCase):
    def test_nothing_claims_a_live_run(self) -> None:
        for path, phrase in (
            (README_MD, "It has not been run against a live Dropbox account"),
            (README_MD, "synthetic requests and replies"),
            (README_MD, "Ortie is not installed here"),
            (COMMANDS_MD, "None of these commands has been run against a live Dropbox account"),
            (COMMANDS_MD, "synthetic replies"),
            (SAFETY_MD, "None of this has been verified live"),
            (AGENTS_MD, "Nothing has run against the live API"),
            (CATALOG_JSON, "Not yet run against a live Dropbox account"),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)
        self.assertIn("Status: version 0.1.0", read_text(README_MD))
        self.assertIn("not yet run against a live Dropbox account",
                      load_manifest()["skills"][0]["description"])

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
