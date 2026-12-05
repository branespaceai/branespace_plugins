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
    KEY_ALPHABET,
    KEY_CHECK_LINE,
    KEY_LENGTH,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    USER_TERMINAL_LINES,
    VERSION_HEADER,
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
    without_fences,
)

_STEPS = [
    "1. Check curl", "2. Create a dedicated developer project", "3. Create an API key",
    "4. Check the environment", "5. Save the key in a curl configuration file", "6. Check it",
    "7. Tell the Agent the paths", "8. First live use",
]
# The key check as regular expressions over the shell's "LENGTH KEY" word: the first branch
# refuses any character but the listed hexadecimal digits after `key_`, the second writes a key
# of the documented length, and every other value is refused.
_REFUSE = re.compile(rf"{KEY_LENGTH} key_.*[^{KEY_ALPHABET}].*", re.DOTALL)
_WRITE = re.compile(rf"{KEY_LENGTH} key_.*", re.DOTALL)


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("Runway setup")]


def _key_check(value: str) -> str:
    """What the case line does with a key the user pasted."""
    word = f"{len(value)} {value}"
    if _REFUSE.fullmatch(word):
        return "unexpected"
    if _WRITE.fullmatch(word):
        return "written"
    return "not a key"


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(set(sh_lines(path)) & USER_TERMINAL_LINES,
                                 f"{path.name} repeats setup lines")
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                checked = line.replace("command -v", "command").replace("read -rs", "read")
                # The check line's version header is the only `-H` a user line holds.
                checked = checked.replace(f"-H '{VERSION_HEADER}'", "")
                self.assertNotRegex(
                    checked,
                    r"(^| )-[kvoLdFGXHI]( |$)|--insecure|--trace|--data|--json|RUNWAYML_API_SECRET"
                    r"|\becho\b|\bexport RW|\bsudo\b|\bcat\b|history|Bearer [^%]|mcp\.runwayml"
                    r"|text_to_image|text_to_video|image_to_video|DELETE",
                    (path.name, line),
                )

    def test_key_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs RW_KEY"))
        self.assertEqual(KEY_LINES[4], KEY_CHECK_LINE)
        # The file is written only when the key has the documented shape; printf is a shell
        # builtin in zsh and bash, so the key reaches no program's argv, and the file holds
        # exactly the one header line that curl reads with -K.
        words = shlex.split(KEY_CHECK_LINE)
        self.assertEqual(words[:3], ["case", "${#RW_KEY} $RW_KEY", "in"])
        self.assertEqual(words[3], f"{KEY_LENGTH} key_*[^{KEY_ALPHABET}]*)")
        write = words.index(f"{KEY_LENGTH} key_*)")
        self.assertEqual(words[write : write + 7],
                         [f"{KEY_LENGTH} key_*)", "printf",
                          'header = "Authorization: Bearer %s"\\n', "$RW_KEY", ">", CONFIG_FILE,
                          ";;"])
        self.assertEqual(words[-5:], ["*)", "printf", "Not a Runway key: nothing was saved.\\n",
                                      ";;", "esac"])
        self.assertEqual(KEY_CHECK_LINE.count(" > "), 1)
        self.assertLess(KEY_CHECK_LINE.index("Unexpected"), KEY_CHECK_LINE.index(" > "))
        self.assertNotIn("!", KEY_CHECK_LINE)  # no history expansion in an interactive shell
        self.assertNotIn("echo", KEY_CHECK_LINE)
        self.assertEqual(KEY_LINES[5:], ("unset RW_KEY", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "RW_KEY" in line],
                         [line for line in KEY_LINES if "RW_KEY" in line] * 2)

    def test_key_check_matches_the_documented_shape(self) -> None:
        # Runway's troubleshooting guide: `key_` followed by 128 hexadecimal characters.
        self.assertEqual(KEY_ALPHABET, "0123456789abcdef")
        self.assertEqual(KEY_LENGTH, len("key_") + 128)
        # Built from fragments so that the repository's secret scan does not match this file.
        for key in ("key" + "_" + "0" * 128, "key" + "_" + "ab12" * 32, "key" + "_" + "f" * 128):
            self.assertEqual(_key_check(key), "written", key[:12])
        for key in ("key" + "_" + "0" * 127 + "G", "key" + "_" + "A" * 128,
                    "key" + "_" + "0" * 127 + " ", "key" + "_" + "0" * 126 + '"x',
                    "key" + "_" + "0" * 127 + "\\", "key" + "_" + "0" * 127 + "\u00e9",
                    "key" + "_" + "0" * 127 + "\n"):
            self.assertEqual(_key_check(key), "unexpected", key[-3:])
        for key in ("", "key" + "_", "key" + "_" + "0" * 127, "key" + "_" + "0" * 129,
                    "KEY" + "_" + "0" * 128, "kex" + "_" + "0" * 128, "0" * 132,
                    "Bearer key" + "_" + "0" * 121):
            self.assertEqual(_key_check(key), "not a key", key[:12])

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_the_org_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{VERSION_HEADER}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], [API + "organization"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "ORG")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Replacing the key", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.dev.runwayml.com/v1/`",
                "Runway's MCP servers, its SDKs, its agent skills and the credits of a Runway app "
                "plan are not supported",
                "In Runway's developer portal at `dev.runway.com`, as Runway's setup guide links "
                "it",
                "whether an account can hold several projects is not verified",
                "API credits belong to the project, are separate from the credits of a Runway app "
                "plan, and are spent by every key of the project",
                "the minimum payment is $10, which buys 1,000 credits at $0.01 each (sales tax may "
                "apply)",
                "Runway checks the balance every hour and charges the saved card when it is below "
                "a threshold, so the balance would no longer stop spending",
                "that it starts off is not verified",
                "which spends the credits first and then bills further usage to AWS",
                "Buying credits needs the Admin or Billing admin role.",
                "the prepaid balance is the hard stop: a key has no spend limit of its own",
                "API Keys tab",
                "creating and disabling keys needs the Admin or Developer role",
                "Runway shows the key once",
                "A key is `key_` followed by 128 hexadecimal characters (Runway's troubleshooting "
                "guide).",
                "Runway documents no expiry date for keys, so a key works until it is disabled "
                "(inferred).",
                "The key is not limited: Runway offers no read-only, scoped or spend-capped key.",
                "It can spend the project's whole balance on any of Runway's models and delete "
                "tasks with their outputs, also through routes this skill never uses.",
                "removing a member does not disable the keys they created",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the key",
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
                "`case` line writes the file only when the key is 132 characters long, `key_` "
                "followed by nothing but the hexadecimal digits `0` to `9` and `a` to `f`, listed "
                "one by one so that no language setting widens them",
                "(that every Runway key has this shape is not verified on a live key)",
                "(on a first setup the next `chmod` then fails; when replacing a key, the old file "
                "stays as it was)",
                "`printf` is built into the shell",
                "`unset RW_KEY`",
                '`header = "Authorization: Bearer ..."`',
                "the version header is not secret and is part of every command instead",
                "`RUNWAYML_API_SECRET`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's ORG read",
                "it is wrong or disabled, or the account is suspended",
                "zsh, the default shell on macOS",
                "and the quotes around the header because it holds a space",
                "`curl` is the output of `command -v curl`. The skill refuses a curl under "
                "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, "
                "`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, "
                "`/Library/AppStore` or a top-level folder whose name starts with a dot, such as "
                "`/.vol`, which other accounts or removable disks can fill or which lead into "
                "such folders.",
                "without `~`",
                "`/Users/NAME/.config/brane-runway/runway.curl` on macOS, or "
                "`/home/NAME/.config/brane-runway/runway.curl` on Linux",
                "ccepts no other place",
                "only the two paths",
                "The Agent restates both paths in its replies, so that later turns of a long "
                "conversation still have them",
                "the old key in the project's API Keys tab",
                "Deleting the key file alone does not end the key.",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        readme = _prose(read_text(README_MD))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|creates|copies|buys)\b")

    def test_first_live_use_reads_before_it_spends(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 6)
        for item, phrase in zip(
            items,
            ("an ORG read, which must show the balance bought in step 2 and the six models of "
             "this skill in `tier.models`",
             "a USAGE read, which must show the credits used per day before today",
             "one image with `gen4_image_turbo` (2 credits) and one reference image at a link the "
             "user hosts",
             "one 2-second `gen4_turbo` video (10 credits) with that output link as its first "
             "frame",
             "a second 2-second `gen4_turbo` video, cancelled while a task read shows it "
             "`PENDING`, `THROTTLED` or `RUNNING`",
             "a look at the developer portal's usage page and at Manage, then Request History"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        self.assertIn("after checking the review and the approval dialog, then task reads until "
                      "it shows `SUCCEEDED` or `FAILED`, and the output link opened in the user's "
                      "own browser", items[2])
        self.assertIn("if the link has at most 2,048 characters, which shows whether Runway "
                      "accepts its own output links as inputs (not verified)", items[3])
        self.assertIn("and a task read afterwards, for which Runway documents HTTP 404", items[4])
        self.assertIn("to compare with what the Agent reported and to see whether the cancelled "
                      "task was charged", items[5])
        # The README states the same six steps in one paragraph.
        readme = normalized(read_text(README_MD))
        for phrase in ("an ORG read, which must show the balance bought in step 2 and the six "
                       "models of this skill in `tier.models`",
                       "a USAGE read, which must show the credits used per day before today",
                       "one image with `gen4_image_turbo` (2 credits) and one reference image at "
                       "a link you host, after checking the review and the approval dialog",
                       "the output link opened in your own browser",
                       "one 2-second `gen4_turbo` video (10 credits) with that output link as its "
                       "first frame, if the link has at most 2,048 characters, which shows "
                       "whether Runway accepts its own output links as inputs (not verified)",
                       "a second 2-second `gen4_turbo` video, cancelled while a task read shows it "
                       "`PENDING`, `THROTTLED` or `RUNNING`, after checking the cancel's review",
                       "a task read afterwards, for which Runway documents HTTP 404",
                       "to see whether the cancelled task was charged",
                       "Never use a real person's likeness or private images for a test"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        self.assertEqual(classify(request("ORG", curl=fields["curl"], config=fields["config"])),
                         "ORG")
        self.assertTrue(fields["config"].endswith("/.config/brane-runway/runway.curl"))


if __name__ == "__main__":
    unittest.main()
