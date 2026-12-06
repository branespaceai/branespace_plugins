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
        block for block in fenced_blocks(read_text(path), "text") if block.startswith("Firecrawl setup")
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
                    r"(^| )-[kvoLHdF]( |$)|--insecure|--trace|--data|FIRECRAWL_API_KEY|\becho\b"
                    r"|\bexport FC|\bfc-|\bsudo\b|\bcat\b|history",
                    (path.name, line),
                )

    def test_key_is_read_hidden_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs FC_KEY"))
        # printf is a shell builtin in zsh and bash, so the key reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K.
        words = shlex.split(KEY_LINES[4])
        self.assertEqual(
            words,
            ["printf", 'header = "Authorization: Bearer %s"\\n', "$FC_KEY", ">", CONFIG_FILE],
        )
        self.assertEqual(KEY_LINES[5:], ("unset FC_KEY", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2], (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "FC_KEY" in line],
                         [line for line in KEY_LINES if "FC_KEY" in line] * 2)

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

    def test_check_line_uses_the_fixed_prefix_and_the_credit_check(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + "team/credit-usage"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])),
                         "check credits")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create a dedicated Firecrawl key", "3. Check the environment",
             "4. Save the key in a curl configuration file", "5. Check it",
             "6. Tell the Agent the paths", "7. First live use"],
        )
        self.assertIn("\n## Removing access\n", setup)
        self.assertIn("\n### Removing access\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.firecrawl.dev`",
                "1,000 credits per month",
                "10 scrapes and 2 crawl starts per minute",
                "`Branespace`",
                "Set limit",
                "per day or per week",
                "not verified for the free plan",
                "starts with `fc-`",
                "full access to",
                "there are no read-only keys",
                "exist only on Enterprise plans",
                "need curl 7.83.0 or newer",
                "only 7.83.0 stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on instead and sends the request without the key",
                "with the skill's `-sS` it prints no warning",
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
                "`unset FC_KEY`",
                "`FIRECRAWL_API_KEY`",
                "`drwx------`",
                "`-rw-------`",
                "zsh, the default shell on macOS",
                "without `~`",
                "only the two paths",
                "a site you own or may fetch" if text == readme else "a site that the user owns",
                "nothing is undone or refunded",
                "Never cause a charge only to test an error" if text == readme
                else "never causes a charge only to test an error",
                "on the API keys page",
                "(the exact menu item is not verified)",
                "most likely with HTTP 401 (not verified)",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_follows_the_kick_start_checklist(self) -> None:
        steps = re.search(r"## 7\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 6)
        for item, phrase in zip(
            items,
            ("a credit check", "a map with a limit of 3", "as Markdown only",
             "an extraction from that page with a small schema, checked by hand",
             "a crawl of 2 or 3 pages, or a batch of 2 URLs",
             "a cancel of a separate, disposable small crawl"),
            strict=True,
        ):
            self.assertIn(phrase, item)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        request = (fields["curl"], *PREFIX[1:-1], fields["config"], API + "team/credit-usage")
        self.assertEqual(classify(request), "check credits")
        self.assertTrue(fields["config"].endswith("/.config/brane-firecrawl/firecrawl.curl"))
        self.assertNotIn("fc-", message)


if __name__ == "__main__":
    unittest.main()
