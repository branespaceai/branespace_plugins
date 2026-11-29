"""Setup and failure guidance matches gog v0.48.1 and Core's sealed command environment."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    _FENCE,
    AGENTS_MD,
    COMMANDS_MD,
    DRY_RUN,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    is_documented_terminal_line,
    normalized,
    read_text,
    section,
    setup_step,
)

DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD)

# gog's sheets metadata prints every Sheet object from Spreadsheets.Get without a field mask
# (internal/cmd/sheets.go, SheetsMetadataCmd), and --select does not reach into arrays
# (internal/outfmt/outfmt.go, getAtPath).
METADATA_UNMASKED = (
    "gog has no field mask for this command and prints each sheet whole, so the output can also"
    " hold protected ranges with the email addresses of the people who may edit them"
)
# With a terminal and no --no-input, gog offers its own re-authorization
# (internal/cmd/auth.go, confirmReauthorization), which can include earlier grants. The README
# note speaks to the user; setup.md carries SETUP_REAUTHORIZE, byte for byte as in every gog
# skill's setup.md.
README_REAUTHORIZE = (
    "If gog asks `Re-authorize now? [y/N]`, answer N: its re-authorization can merge older,"
    " broader grants back into the sign-in. Instead repeat the sign-in line from step 6"
    " exactly, with `--force-consent` added."
)
SETUP_REAUTHORIZE = """\
If gog asks `Re-authorize now? [y/N]`, the user answers N: its
re-authorization can merge older, broader grants back into the sign-in.
Instead the user repeats the sign-in line from step 6 exactly, with
`--force-consent` added.
"""
REAUTHORIZE_CLAUSE = "(answering N if gog asks to re-authorize)"
REAUTHORIZE_LAYER = (
    "gog's own re-authorization prompt in the user's terminal (`Re-authorize now? [y/N]`)"
    " asks Google to include such a grant, so the user answers N and repeats the setup step 6"
    " line with `--force-consent`."
)
# The dry run prints {"dry_run", "op", "request"} and echoes the raw --drive-scope and
# --gmail-scope values, whose default is "full" (internal/cmd/auth_add.go). The paragraph is
# the shared gog-skill text.
DRY_RUN_NOTE = (
    "To see exactly which scopes a line requests before {}, put `--json --dry-run` right after"
    " `gog`; gog then prints the scopes and signs nothing in. Read the `scopes` list under"
    " `request`. The `drive_scope` and `gmail_scope` fields only repeat the `--drive-scope` and"
    " `--gmail-scope` flags, or their default `full` when a flag is left out, even with"
    " `--readonly`, so `full` there does not mean full access is requested. For the read-only"
    " Sheets line:"
)
# Core's Linux computer environment has no DBUS_SESSION_BUS_ADDRESS, and gog then forces its
# file backend, whose password comes only from GOG_KEYRING_PASSWORD or a terminal.
README_LINUX_KEYRING = (
    "- Keyrings: macOS uses the Keychain. On Linux, commands run by Branespace get no D-Bus"
    " session address, so gog always uses its encrypted file keyring, even on a desktop, and"
    " that keyring's password cannot be supplied through Branespace's sealed command"
    " environment; a Secret Service keyring filled from your terminal is not used."
)
SAFETY_LINUX_KEYRING = (
    "On Linux, Branespace's sealed environment has no D-Bus session address, so gog always"
    " uses its own encrypted file keyring there, even in a desktop session, and that keyring"
    " needs a password (`GOG_KEYRING_PASSWORD`) that the sealed environment does not supply."
    " Sign-ins saved in a Secret Service keyring from the user's terminal are not visible to"
    " it, so the skill cannot run on Linux today."
)
# Core runs /usr/bin/env, which reports a bad program path itself (BSD env; GNU env quotes
# the path); a launch failure carries no exit code or output. Shared gog-skill rows.
ENV_ROWS = (
    "| 127, stderr `env: GOG: No such file or directory` (on Linux the path is quoted) | GOG is"
    " not gog's path. | Ask the user for the output of `command -v gog` from their own"
    " terminal. |",
    "| 126, stderr `env: GOG: Permission denied` | GOG is not an executable file, for example a"
    " folder. | Ask the user for the output of `command -v gog` from their own terminal. |",
    "| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`,"
    " for example because the working folder is invalid. | Stop and tell the user; do not"
    " retry. |",
)
# gog maps Google's 403 to exit code 6 (internal/cmd/exit_codes.go, httpStatusExitCode); a
# missing write scope is a 403 with insufficient authentication scopes.
EXIT_6_REMEDIES = (
    "Stop and tell the user; read the reason in stderr, and never relay gog's hint.",
    "For either cause, the user repeats setup step 6 ([setup.md](setup.md)).",
    "If the Google Sheets API or the Google Drive API is disabled, the user repeats setup step 2.",
    "If the user may not edit the spreadsheet, tell them.",
)
# Google's own statement (developers.google.com/identity/protocols/oauth2/native-app),
# followed by the shared gog-skill sentence, kept verbatim.
GOOGLE_REVOCATION = (
    "Google states that revocation removes all permissions previously granted to the Cloud"
    " project, for every client registered under it."
)
SHARED_REVOCATION = {
    SETUP_MD: (
        "If other gog skills use the same account and OAuth client, this revokes their access too.",
        "This does not revoke the grant at Google, and it also removes a combined sign-in used"
        " by other gog skills.",
    ),
    README_MD: (
        "If another gog skill uses the same account and OAuth client (a combined sign-in), both"
        " steps stop it too.",
    ),
}


def _exit_rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in read_text(COMMANDS_MD).splitlines()
        if line.startswith("| ")
    }


class GogBehaviourTests(unittest.TestCase):
    def test_unmasked_metadata_is_described_as_gog_prints_it(self) -> None:
        metadata = normalized(
            section(read_text(COMMANDS_MD), "## 3. Read a spreadsheet's metadata")
        )
        self.assertIn(METADATA_UNMASKED, metadata)
        self.assertIn("Use only the fields shown above and never repeat the others.", metadata)
        limits = normalized(section(read_text(README_MD), "## Limitations and unverified items"))
        self.assertIn("gog's `sheets metadata` has no field mask", limits)
        self.assertIn("A narrower read would need a field mask in gog itself.", limits)

    def test_reauthorize_prompt_is_answered_no(self) -> None:
        setup = setup_step(read_text(SETUP_MD), "7. Check it")
        self.assertIn(f"```\n\n{SETUP_REAUTHORIZE}\n", setup)
        readme = setup_step(read_text(README_MD), "7. Check it in your terminal")
        self.assertIn(README_REAUTHORIZE, normalized(readme))
        self.assertNotIn(README_REAUTHORIZE, normalized(read_text(SETUP_MD)))
        # Every place that sends the user back to the check names the prompt.
        keyring = _exit_rows()["1, stderr says `keyring connection timed out`"]
        self.assertIn(REAUTHORIZE_CLAUSE, keyring)
        limits = section(read_text(SAFETY_MD), "## Platform limits")
        self.assertIn(REAUTHORIZE_CLAUSE, normalized(limits))
        for step in (setup, readme):
            self.assertIn(REAUTHORIZE_CLAUSE, normalized(step))
        layer = section(read_text(SAFETY_MD), "## Layers that protect the spreadsheets")
        self.assertIn(REAUTHORIZE_LAYER, normalized(layer.split("\n2. ")[0]))
        for path in DOCUMENTS:
            self.assertNotRegex(read_text(path), r"(?i)answers? (y|yes)\b", path.name)

    def test_dry_run_is_read_by_its_scopes_list(self) -> None:
        for path, signing in ((SETUP_MD, "signing in"), (README_MD, "you sign in")):
            text = read_text(path)
            before = text[: text.index(f"```sh\n{DRY_RUN}\n```\n")]
            paragraph = before.rstrip("\n").rsplit("\n\n", 1)[1]
            self.assertEqual(normalized(paragraph), DRY_RUN_NOTE.format(signing), path.name)

    def test_linux_keyring_follows_the_sealed_environment(self) -> None:
        platforms = section(read_text(README_MD), "## Platforms")
        self.assertIn(README_LINUX_KEYRING, normalized(platforms))
        self.assertNotIn("Credential Manager", platforms)
        # Its own paragraph, after the Keychain paragraph.
        limits = section(read_text(SAFETY_MD), "## Platform limits").rstrip("\n").split("\n\n")
        self.assertEqual(len(limits), 3)
        self.assertEqual(normalized(limits[2]), SAFETY_LINUX_KEYRING)
        self.assertIn("Keychain dialog", limits[1])

    def test_bad_gog_path_is_reported_by_env(self) -> None:
        rows = [line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| ")]
        start = rows.index(ENV_ROWS[0])
        self.assertEqual(tuple(rows[start : start + 3]), ENV_ROWS)
        self.assertFalse([row for row in rows if "starts with `env:`" in row])

    def test_exit_6_maps_each_cause_to_its_remedy(self) -> None:
        row = _exit_rows()["6"]
        for remedy in EXIT_6_REMEDIES:
            self.assertIn(remedy, row)
        self.assertLess(row.index("replaced this one"), row.index("setup step 6"))
        self.assertLess(row.index("setup step 6"), row.index("setup step 2"))

    def test_gogs_own_sign_in_hints_are_never_followed(self) -> None:
        # gog's exit-4 hint names `--services sheets` (drive + spreadsheets) or `--services
        # drive` (drive), both without --readonly (internal/errfmt/errfmt.go).
        for path in (SETUP_MD, README_MD):
            again = normalized(setup_step(read_text(path), "Signing in again"))
            self.assertIn("would request full Drive access (`drive`)", again, path.name)
            self.assertIn("full Drive and Sheets access", again, path.name)
        for path in (SETUP_MD, README_MD):
            self.assertIn(
                "gog's own `--services sheets` would request full Drive access (`drive`), and even"
                " with `--readonly` it requests `drive.readonly`, which reads every Drive file",
                normalized(read_text(path)),
                path.name,
            )


class SharedWordingTests(unittest.TestCase):
    def test_revocation_states_google_then_the_gog_skill_case(self) -> None:
        for path, sentences in SHARED_REVOCATION.items():
            text = normalized(read_text(path))
            self.assertEqual(text.count(GOOGLE_REVOCATION), 1, path.name)
            for sentence in sentences:
                self.assertIn(sentence, text, path.name)
            self.assertLess(text.index(GOOGLE_REVOCATION), text.index(sentences[0]), path.name)

    def test_agents_names_the_template_and_the_siblings(self) -> None:
        text = normalized(read_text(AGENTS_MD))
        self.assertIn(
            "`skill.google_drive` is the template this plugin follows, `skill.gmail` the pattern"
            " for agreed writes, and `skill.google_calendar` the reference for the shared"
            " gog-skill convention",
            text,
        )
        intro = normalized(read_text(README_MD).split("\n## ", 1)[0])
        self.assertTrue(
            re.search(r"Gmail \(gog\), Google Contacts \(gog\), Google Calendar", intro)
        )
        self.assertIn("Google Drive (gog) skills", intro)

    def test_check_step_notes_are_stated_once(self) -> None:
        for path in (README_MD, SETUP_MD):
            flat = normalized(read_text(path))
            self.assertEqual(flat.count("gog also writes its own token entry back"), 1, path.name)
            self.assertEqual(flat.count("gog auth service-account status"), 1, path.name)
            self.assertEqual(flat.count("may write a refreshed sign-in back"), 1, path.name)


def _blocks_are_checked(text: str, *, readme: bool) -> bool:
    """True when every fenced block is a checked ```sh block, plus README's one ```text example.

    A block tagged anything else (```bash, ```console) or untagged would escape both the
    terminal-line check and the mention inventory, which drops every fenced block.
    """
    tags = [lang for lang, _ in _FENCE.findall(text)]
    fence_lines = sum(line.startswith("```") for line in text.splitlines())
    return (
        fence_lines == 2 * len(tags)
        and set(tags) <= {"sh", "text"}
        and tags.count("text") == (1 if readme else 0)
    )


class TerminalBlockTests(unittest.TestCase):
    def test_every_fenced_block_is_a_checked_terminal_block(self) -> None:
        for path in (README_MD, SETUP_MD):
            readme = path == README_MD
            self.assertTrue(_blocks_are_checked(read_text(path), readme=readme), path.name)
            # A gog line in a ```bash, untagged or extra ```text block escapes the checks.
            extra = "```bash\ngog --account you@gmail.com sheets clear ID 'Sheet1'!A1:B2\n```\n"
            for tag in ("bash", "", "text"):
                text = read_text(path) + extra.replace("bash", tag, 1)
                self.assertFalse(_blocks_are_checked(text, readme=readme), (path.name, tag))

    def test_terminal_line_check_rejects_undocumented_lines(self) -> None:
        lifecycle = (
            '"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.google_sheets'
            ' --home "$BRANESPACE_HOME"'
        )
        self.assertFalse(is_documented_terminal_line(lifecycle, readme=False))
        self.assertTrue(is_documented_terminal_line(lifecycle, readme=True))
        for line in (
            "/opt/homebrew/bin/gog auth add you@gmail.com --services sheets",
            "gog auth add you@gmail.com --services sheets --readonly",
            "GOG_KEYRING_BACKEND=file gog auth list",
            "export GOG_HOME=/tmp/x",
            "brew install gogcli",
            "security find-generic-password -s gogcli",
            lifecycle.replace("google_sheets", "google_drive"),
        ):
            self.assertFalse(is_documented_terminal_line(line, readme=True), line)


if __name__ == "__main__":
    unittest.main()
