"""Himalaya 3.0.0 and Ortie 3, the releases the documents were checked against.

The owner had the skill ported from Himalaya 2.1.0 and Ortie 2 on 2026-12-05. Himalaya 3.0.0
runs the 2.1.0 command forms without refusing them, but finds a message, reports a draft, a
refusal and the next page differently, so these tests keep every document on the forms and
outputs read from the tagged sources (himalaya v3.0.0, ortie v3.1.0).
"""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DRAFT_PREFIX,
    HIMALAYA_VERSION,
    JSON_PREFIX,
    README_MD,
    SAFETY_MD,
    SELECT,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    TEXT_PREFIX,
    USER_TERMINAL_LINES,
    classify,
    forbidden_mentions,
    normalized,
    read_text,
    section,
)

_DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON)
# Text that described Himalaya 2.1.0 or Ortie 2 and is wrong for the releases the skill needs.
# AGENTS.md keeps such text in its dated records, so it is not scanned.
_STALE = re.compile(
    "|".join(
        (
            re.escape("v2.1.0"),
            re.escape("2.2.0"),
            # Himalaya 2.1.0's draft line; 3.0.0 prints only {"id": ...}.
            "successfully created",
            "next_page",
            # 3.0.0 finds a message only in the folder --mailbox= names.
            re.escape("--mailbox=inbox"),
            # 3.0.0 percent-encodes IDs in the request path (io-msgraph 0.11.1, path_segment).
            "unencoded",
            # Neither Himalaya 3 nor Ortie 3 has a wizard.
            r"\bconfigure\b",
            "With refresh token",
            "HIMALAYA_" + r"\[",
        )
    )
)
# One folder ID as Graph prints it, and the shortest value Himalaya 3 takes as an ID
# (src/msgraph/client.rs, is_folder_id).
_FOLDER_ID = "AAMkAGI2TG93AAAuAAAAAAAiQ8W967B7TKBjgx9rVEURAQAiIsqMbYjsT5e-T7KzowPTAAAAAAEMAAA="
_SHORTEST_ID = "A" * 32


def _read(mailbox: str, *, identifier: str = "AAMkADNlNYjSAAA=") -> tuple[str, ...]:
    return TEXT_PREFIX + ("message", "read", identifier, mailbox, "--backend=msgraph")


def _goes_on(first_line: str) -> bool:
    """SKILL.md's rule: the first word after the program's name is exactly v3.0.0."""
    words = first_line.split()
    return len(words) >= 2 and words[1] == f"v{HIMALAYA_VERSION}"


def _rows(text: str) -> dict[str, str]:
    return {
        line.split(" | ")[0].removeprefix("| ").strip(): line
        for line in text.splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


class VersionGateTests(unittest.TestCase):
    def test_every_document_names_the_same_release(self) -> None:
        self.assertEqual(HIMALAYA_VERSION, "3.0.0")
        gate = f"is exactly `v{HIMALAYA_VERSION}`"
        for path in (SKILL_MD, COMMANDS_MD):
            self.assertIn(gate, normalized(read_text(path)), path.name)
        for path in (SETUP_MD, README_MD):
            self.assertIn(
                f"Himalaya's first line must start with `himalaya v{HIMALAYA_VERSION}`",
                normalized(read_text(path)),
                path.name,
            )
        self.assertIn(
            f"needs Himalaya {HIMALAYA_VERSION} (setup step 1)", normalized(read_text(SKILL_MD))
        )
        self.assertIn(f"exactly `v{HIMALAYA_VERSION}`", normalized(read_text(AGENTS_MD)))

    def test_the_documented_version_line_passes_the_gate_and_others_do_not(self) -> None:
        # Himalaya's long version: "v", the version, then the features it was built with
        # (pimalaya-cli 0.8.1, long_version!; himalaya v3.0.0, src/cli.rs).
        text = normalized(read_text(COMMANDS_MD))
        (example,) = re.findall(r"such as `(himalaya v[^`]+)`", text)
        self.assertTrue(_goes_on(example), example)
        for line in (
            "himalaya v3.0.1 +imap +msgraph",
            "himalaya v3.1.0",
            "himalaya v2.1.0 +imap +maildir",
            "himalaya 3.0.0",
            "himalaya v3.0.0-rc.1 +msgraph",
            "himalaya",
            "",
        ):
            self.assertFalse(_goes_on(line), line)


class OutputShapeTests(unittest.TestCase):
    def test_no_document_keeps_a_himalaya_2_or_ortie_2_statement(self) -> None:
        for path in _DOCUMENTS:
            self.assertIsNone(_STALE.search(normalized(read_text(path))), path.name)
        for text in ("`v2.1.0`", "the `successfully created` line", "`--mailbox=inbox`",
                     "`ortie configure`", "`With refresh token`", "HIMALAYA_[A-Z_]*"):
            self.assertRegex(text, _STALE, text)
        self.assertNotRegex("the storage commands the user configured", _STALE)

    def test_a_draft_reports_only_its_id(self) -> None:
        self.assertIn('After success, exit code 0 with `{"id": "DRAFT_ID"}`', read_text(SKILL_MD))
        self.assertIn(
            'Output, with exit code 0: `{"id": "DRAFT_ID"}`, the new draft\'s ID and nothing else.',
            normalized(read_text(COMMANDS_MD)),
        )
        self.assertIn("exit code 0 without an `id`", normalized(read_text(SKILL_MD)))

    def test_refusals_exit_3_except_for_read_message(self) -> None:
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn('`{"refusal": {"status", "reason", "message", "code", "retryAfter"}}`', commands)
        self.assertIn("`Server refused the request (HTTP STATUS): REASON: MESSAGE`", commands)
        self.assertIn('"read message" is the exception', commands)
        skill = normalized(read_text(SKILL_MD))
        self.assertIn("with exit code 3", skill)
        self.assertIn('"read message" is the exception', skill)
        rows = _rows(read_text(COMMANDS_MD))
        for status in ("401", "403", "404", "400 or 413", "429"):
            self.assertIn(f"3, status {status}", rows)
        self.assertFalse([key for key in rows if "`HTTP " in key and key.startswith("1, `")])
        (read,) = (line for key, line in rows.items() if key.startswith('1, "read message"'))
        for phrase in ("`parentFolderId`", "setup step 5", "list again"):
            self.assertIn(phrase, read)

    def test_lists_page_with_next_page(self) -> None:
        self.assertIn("`nextPage` is `null` on the last page.", normalized(read_text(SKILL_MD)))
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("`nextPage` is Microsoft's link to the next page, `null` when there are no "
                      "more.", commands)
        self.assertIn('"nextPage"}`', commands)


class ReadLookupTests(unittest.TestCase):
    def test_read_names_the_message_s_own_folder(self) -> None:
        self.assertEqual(
            TAILS["read message"],
            ("message", "read", "MESSAGE_ID", "--mailbox=FOLDER_ID", "--backend=msgraph"),
        )
        self.assertIn("parentFolderId", SELECT.removeprefix("--select=").split(","))
        self.assertIn(
            'In "read message", FOLDER_ID is the `parentFolderId` of the same list row as '
            "MESSAGE_ID, never a folder name such as `inbox`",
            normalized(read_text(SKILL_MD)),
        )
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn(
            "MESSAGE_ID is the message's `id` and FOLDER_ID its `parentFolderId`, both from the "
            "same row of a list.",
            commands,
        )
        self.assertIn("Never put a folder name such as `inbox` there", commands)
        self.assertIn("a read's folder given as the message's own `parentFolderId`",
                      normalized(read_text(SAFETY_MD)))

    def test_only_a_folder_id_is_accepted_as_the_mailbox(self) -> None:
        for mailbox in (f"--mailbox={_FOLDER_ID}", f"--mailbox={_SHORTEST_ID}"):
            self.assertEqual(classify(_read(mailbox)), "read message", mailbox)
        bad = (
            _read("--mailbox=inbox"),
            _read("--mailbox=sentitems"),
            _read("--mailbox=Inbox"),
            _read("--mailbox=" + "A" * 31),
            _read("--mailbox=AAMk/../../me" + "A" * 32),
            _read("--mailbox=AAMk'" + "A" * 32),
            _read("--mailbox=-" + "A" * 32),
            _read("--mailbox="),
            _read(f"--mailbox={_FOLDER_ID}", identifier="inbox'"),
            TEXT_PREFIX + ("message", "read", "AAMkADNlNYjSAAA=", "--backend=msgraph"),
            TEXT_PREFIX + ("message", "read", "AAMkADNlNYjSAAA=", "-m", _FOLDER_ID,
                           "--backend=msgraph"),
            TEXT_PREFIX + ("message", "read", "AAMkADNlNYjSAAA=", "--mailbox", _FOLDER_ID,
                           "--backend=msgraph"),
            TEXT_PREFIX + ("message", "read", f"--mailbox={_FOLDER_ID}", "AAMkADNlNYjSAAA=",
                           "--backend=msgraph"),
            TEXT_PREFIX + ("message", "read", "AAMkADNlNYjSAAA=", f"--mailbox={_FOLDER_ID}",
                           "--backend=msgraph", "--mailbox=inbox"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)


class CommandSetTests(unittest.TestCase):
    def test_himalaya_3_commands_and_names_stay_refused(self) -> None:
        old_select = (
            "--select=id,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,"
            "isRead,hasAttachments"
        )
        listing = ("msgraph", "message", "list", "--folder=inbox", "--top=10", SELECT)
        bad = (
            JSON_PREFIX + ("msgraph", "request", "GET", "/me/messages"),
            JSON_PREFIX + ("msgraph", "profile", "get"),
            DRAFT_PREFIX + ("msgraph", "message", "send-draft", "AAMk="),
            JSON_PREFIX + listing + ("--page-token=https://graph.microsoft.com/v1.0/me/messages",),
            JSON_PREFIX + ("msgraph", "mail-folder", "list", "--top=100", "--skip=100"),
            JSON_PREFIX + ("msgraph", "messages", "list", "--folder=inbox", "--top=10", SELECT),
            JSON_PREFIX + ("msgraph", "mail-folders", "list", "--top=100"),
            JSON_PREFIX + ("msgraph", "folders", "list", "--top=100"),
            JSON_PREFIX + ("msgraph", "folder", "list", "--top=100"),
            TEXT_PREFIX + ("msgraph", "attachments", "list", "AAMk="),
            TEXT_PREFIX + ("messages", "read", "AAMk=", f"--mailbox={_FOLDER_ID}",
                           "--backend=msgraph"),
            JSON_PREFIX + ("msgraph", "message", "list", "--folder=inbox", "--top=10", old_select),
            JSON_PREFIX + ("mcp",),
            JSON_PREFIX + ("pimdir", "status"),
            JSON_PREFIX + ("account", "capabilities"),
            JSON_PREFIX + ("envelope", "list"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_forbidden_section_names_the_himalaya_3_additions(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in (
            "`msgraph message send-draft`",
            "`msgraph request`, which sends any Microsoft Graph request",
            "`--page-token`",
            "`--hidden`",
            "`messages`",
            "`mail-folders`",
            "`attachments`",
            "`pimdir`",
            "`mcp`",
        ):
            self.assertIn(phrase, forbidden)

    def test_mention_inventory_knows_the_himalaya_3_trees(self) -> None:
        flagged = {
            "`msgraph request GET /me`": "msgraph request GET /me",
            "`msgraph message send-draft AAMk=`": "msgraph message send-draft AAMk=",
            "`msgraph messages list`": "msgraph messages list",
            "`msgraph mail-folders list`": "msgraph mail-folders list",
            "`msgraph attachments list AAMk=`": "msgraph attachments list AAMk=",
            "`messages read`": "messages read",
            "`account capabilities`": "account capabilities",
            "Then run ortie account list.": "ortie account list",
            "Then run himalaya mcp.": "himalaya mcp",
        }
        for text, mention in flagged.items():
            self.assertEqual(forbidden_mentions(text), Counter({mention: 1}), text)
        for text in (
            "`brew install himalaya` `brew pin himalaya` `brew install pimalaya/tap/ortie`",
            "`cargo install --locked himalaya --version 3.0.0`",
            "`himalaya --version` `ortie --version`",
            "Ortie 3 loads that Ortie file unchanged, and Himalaya 3 also reads it.",
        ):
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class SetupTests(unittest.TestCase):
    def test_setup_installs_from_homebrew_and_targets_ortie_3(self) -> None:
        self.assertEqual(
            USER_TERMINAL_LINES[:4],
            ("brew install himalaya", "brew install pimalaya/tap/ortie", "himalaya --version",
             "ortie --version"),
        )
        for path in (SETUP_MD, README_MD):
            text = normalized(read_text(path))
            for phrase in (
                "Ortie 3",
                "3.1.0",
                "`Refresh token` is `yes`",
                "Himalaya 3 and Ortie 3 read no `HIMALAYA_CONFIG` or `ORTIE_CONFIG`",
                "it must not mention `outlook-read` or `outlook-drafts`",
                "--redirect-uri=... <REDIRECTED_URI>",
            ):
                self.assertIn(phrase, text, f"{path.name}: {phrase}")
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("Ortie 3 as its token command (checked against Ortie v3.1.0)", commands)


if __name__ == "__main__":
    unittest.main()
