"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import re
import shlex
import unittest

from tests.policy import classify
from tests.support import (
    API,
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    DOCUMENTS,
    ENV_LINE,
    INSTALL_LINES,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    USER_TERMINAL_LINES,
    VERSION_HEADER,
    fenced_blocks,
    normalized,
    read_text,
    sh_lines,
)

_FENCE = re.compile(r"^ *```[a-z]*\n.*?^ *```$", re.DOTALL | re.MULTILINE)


def _prose(text: str) -> str:
    return normalized(_FENCE.sub("", text))


def _setup_message(path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text") if block.startswith("Notion setup")
    ]


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFG]( |$)|--insecure|--trace|--data|NOTION_API_KEY|NOTION_TOKEN"
                    r"|\becho\b|\bexport NT|\bntn_|\bsudo\b|\bcat\b|history|Notion-Beta",
                    (path.name, line),
                )

    def test_token_is_read_hidden_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs NT_TOKEN"))
        # printf is a shell builtin in zsh and bash, so the token reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K: no version line.
        words = shlex.split(KEY_LINES[4])
        self.assertEqual(
            words,
            ["printf", 'header = "Authorization: Bearer %s"\\n', "$NT_TOKEN", ">", CONFIG_FILE],
        )
        self.assertNotIn("Notion-Version", KEY_LINES[4])
        self.assertEqual(KEY_LINES[5:], ("unset NT_TOKEN", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2], (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "NT_TOKEN" in line],
                         [line for line in KEY_LINES if "NT_TOKEN" in line] * 2)

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        names = words[4][2:-2].split("|")
        self.assertEqual(
            names,
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_whoami(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{VERSION_HEADER}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], [API + "users/me"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "whoami")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create an internal connection", "3. Share one page with it",
             "4. Check the environment", "5. Save the token in a curl configuration file",
             "6. Check it", "7. Tell the Agent the paths", "8. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.notion.com/v1/`",
                "Only a Workspace Owner can create an internal connection.",
                "Developer portal, under Build, Internal connections",
                "Create a new connection",
                "`Branespace`",
                "Configuration tab",
                "Read content",
                "Insert content only if the Agent should append notes and create child pages",
                "which is the safer choice",
                "Update content off, so that Notion refuses every edit, move or trash of existing "
                "content",
                "Read comments and Insert comments off",
                "No user information",
                "starts with `ntn_` (older tokens start with `secret_`)",
                "Where exactly the portal shows the capability settings is not verified.",
                "A personal access token is no substitute",
                "it cannot be limited to reading",
                "A new connection can see no page.",
                "Add connection",
                "Content access tab",
                "Sharing a page also shares all its child pages",
                "never the whole workspace",
                "or the relation properties are left out",
                "need curl 7.87.0 or newer: 7.87.0 added `--url-query`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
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
                "`printf` is built into the shell",
                "`unset NT_TOKEN`",
                "no `Notion-Version` line",
                "`NOTION_API_KEY`",
                "`drwx------`",
                "`-rw-------`",
                "`\"type\":\"bot\"`",
                "a `bot.owner` with `\"type\":\"workspace\"`",
                "`\"type\":\"person\"`",
                "zsh, the default shell on macOS",
                "the quotes around `Notion-Version: 2026-03-11` keep it one argument",
                "without `~`",
                "only the two paths",
                "a note appended to a disposable page below the dedicated page",
                "which must find each marker once",
                "refreshes it on the connection's Configuration tab",
                "Whether the old token stops working at once is not verified.",
                "(the exact menu items are not verified)",
                "most likely with HTTP 401 (not verified)",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_reads_before_it_inserts(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 6)
        for item, phrase in zip(
            items,
            ("a whoami check", "a search for the dedicated page", "as Markdown",
             "a query of its rows", "a note appended to a disposable page",
             "a child page created under that disposable page"),
            strict=True,
        ):
            self.assertIn(phrase, item)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        request = (fields["curl"], *PREFIX[1:15], fields["config"], *PREFIX[16:], API + "users/me")
        self.assertEqual(classify(request), "whoami")
        self.assertTrue(fields["config"].endswith("/.config/brane-notion/notion.curl"))
        self.assertNotIn("ntn_", message)


if __name__ == "__main__":
    unittest.main()
