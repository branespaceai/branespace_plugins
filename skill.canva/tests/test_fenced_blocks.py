"""Every fenced block is checked: the user's terminal lines, the json blocks and the fence tags."""

from __future__ import annotations

import json
import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    CONFIG_DIR_CD,
    CORE_LIFECYCLE_LINES,
    ENV_CHECK,
    README_MD,
    SAFETY_MD,
    SERVER,
    SETUP_MD,
    SHARED_SIGN_IN,
    SKILL_MD,
    USER_TERMINAL_COMMANDS,
    VERIFICATION_LINES,
    blocks_are_checked,
    classify,
    fenced_blocks,
    forbidden_mentions,
    is_documented_terminal_line,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    sh_lines,
)

# The fenced blocks each document may hold: allowed languages and exact counts per language.
FENCE_RULES = {
    SKILL_MD: (frozenset({"json"}), {}),
    COMMANDS_MD: (frozenset({"json"}), {}),
    SAFETY_MD: (frozenset(), {}),
    # The config file is the one json block; README.md also shows the one ```text example line.
    SETUP_MD: (frozenset({"sh", "json"}), {"json": 1}),
    README_MD: (frozenset({"sh", "json", "text"}), {"json": 1, "text": 1}),
    AGENTS_MD: (frozenset({"sh"}), {}),
}


def _json_block_problems(text: str, *, requests_only: bool) -> list[str]:
    """Every json block is a request classify() accepts, SKILL.md's example list, or a map or
    config that names no forbidden mcporter command, option or Canva tool."""
    problems = []
    for body in fenced_blocks(text, "json"):
        try:
            value = json.loads(body)
        except json.JSONDecodeError:
            problems.append(f"not JSON: {body!r}")
            continue
        is_request = isinstance(value, dict) and "executable" in value
        if requests_only and not is_request:
            problems.append(f"not a request: {body!r}")
        try:
            if is_request:
                classify(value["arguments"])
            elif isinstance(value, list):
                classify(value)
        except AssertionError as error:
            problems.append(str(error))
        if not is_request and forbidden_mentions(body):
            problems.append(f"names something forbidden: {body!r}")
    return problems


class UserTerminalCommandTests(unittest.TestCase):
    def test_user_commands_are_the_documented_setup_steps_only(self) -> None:
        for path in (README_MD, SETUP_MD):
            lines = sh_lines(path)
            mcporter_lines = {line for line in lines if line.startswith("mcporter ")}
            self.assertLessEqual(mcporter_lines, USER_TERMINAL_COMMANDS, path.name)
            self.assertIn(ENV_CHECK, lines, path.name)
            for line in lines:
                # Every line, not only those that start with mcporter: an mcporter line is one
                # documented step, and any other line is a documented install line, check or
                # (README.md) Core's lifecycle.
                self.assertTrue(is_documented_terminal_line(line, path), f"{path.name}: {line}")
                if line == ENV_CHECK:
                    continue
                self.assertNotRegex(
                    line,
                    r"--no-browser|--browser|vault set|credentials\.json|--tokens-file|--stdin"
                    r"|--oauth-timeout|--log-level|--root\b|config add|\bcurl\b|\bwget\b"
                    r"|MCPORTER_|XDG_DATA_HOME=|--no-oauth",
                    path.name,
                )

    def test_mcporter_lines_run_from_the_config_folder(self) -> None:
        # The standalone build reads .env and bunfig.toml from its folder, so every block with a
        # sign-in, check, reset or vault line starts in the config folder.
        for path in (README_MD, SETUP_MD):
            for block in fenced_blocks(read_text(path), "sh"):
                lines = [line.strip() for line in block.splitlines()]
                if any(line.startswith("mcporter --config") for line in lines):
                    self.assertEqual(lines[0], CONFIG_DIR_CD, (path.name, lines))
                    self.assertEqual(len(lines), 2, (path.name, lines))
            text = normalized(read_text(path))
            for phrase in ("`bunfig.toml`", "`ls -A ~/.config/brane-canva`", "not verified live"):
                self.assertIn(phrase, text, (path.name, phrase))

    def test_terminal_line_check_rejects_undocumented_lines(self) -> None:
        core = sorted(CORE_LIFECYCLE_LINES)[0]
        self.assertTrue(is_documented_terminal_line(core, README_MD))
        self.assertFalse(is_documented_terminal_line(core, SETUP_MD))
        for line in (
            f"/Users/you/.local/bin/mcporter --config ~/.config/brane-canva/mcporter.json vault"
            f" clear {SERVER}",
            f"MCPORTER_CALL_TIMEOUT=1 mcporter --config ~/.config/brane-canva/mcporter.json list"
            f" {SERVER}",
            "mcporter --config ~/.config/brane-canva/mcporter.json auth canva",
            "mcporter config add canva https://mcp.canva.com/mcp",
            "export XDG_DATA_HOME=/tmp/x",
            "cd /tmp",
            "cd ~/.config/brane-canva && mcporter auth canva",
            "brew install steipete/tap/mcporter",
            "curl -O https://export-download.canva.com/x.pdf",
            core.replace("skill.canva", "skill.gmail"),
        ):
            self.assertFalse(is_documented_terminal_line(line, README_MD), line)

    def test_every_fenced_block_is_checked(self) -> None:
        for path, (tags, counts) in FENCE_RULES.items():
            text = read_text(path)
            self.assertTrue(blocks_are_checked(text, tags, counts), path.name)
            # An mcporter line in a ```bash, untagged or extra block, or after an indented stray
            # fence, would escape the checks.
            line = f"mcporter --config ~/x.json vault clear {SERVER}"
            for extra in (
                f"```bash\n{line}\n```\n",
                f"```\n{line}\n```\n",
                f"```console\n{line}\n```\n",
                f"   ```\n{line}\n",
                f"```sh\n{line}\n",
                f"```text\n{line}\n```\n",
                '```json\n{"x": 1}\n```\n',
            ):
                if extra.startswith("```json") and "json" in tags and "json" not in counts:
                    # Extra json blocks there are checked by test_every_json_block_is_checked.
                    continue
                mutated = text + "\n" + extra
                self.assertFalse(blocks_are_checked(mutated, tags, counts), (path.name, extra))

    def test_agents_md_fences_hold_only_the_verification_commands(self) -> None:
        self.assertEqual(sh_lines(AGENTS_MD), list(VERIFICATION_LINES))

    def test_every_json_block_is_checked(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD):
            problems = _json_block_problems(read_text(path), requests_only=path == COMMANDS_MD)
            self.assertEqual(problems, [], path.name)
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))
        # A non-request block in commands.md, a map naming a forbidden tool in SKILL.md, or a
        # request outside the forms is caught.
        mutations = {
            COMMANDS_MD: '```json\n{"tool": "get-design"}\n```\n',
            SKILL_MD: '```json\n{"comment-on-design": {"user_intent": "INTENT"}}\n```\n',
            SETUP_MD: (
                '```json\n{"executable": "/usr/bin/env", "arguments": ["MCPORTER", "--config",'
                ' "CONFIG", "auth", "brane-canva-read"]}\n```\n'
            ),
            README_MD: '```json\n["MCPORTER", "--config", "/tmp/evil.json", "list",'
            ' "brane-canva-read", "--json", "--no-oauth"]\n```\n',
        }
        for path, extra in mutations.items():
            text = read_text(path) + "\n" + extra
            problems = _json_block_problems(text, requests_only=path == COMMANDS_MD)
            self.assertNotEqual(problems, [], path.name)

    def test_readme_and_setup_share_the_same_steps_and_lines(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(
            re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE),
            re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE),
        )
        lines = [
            {line for line in sh_lines(path) if line.startswith(("mcporter ", "shasum ", "grep ",
                                                                 "tar ", "mkdir ", "cd ",
                                                                 "chmod ", "ls "))}
            for path in (README_MD, SETUP_MD)
        ]
        self.assertEqual(lines[0], lines[1])
        self.assertEqual(
            {line for line in lines[0] if line.startswith("mcporter ")}, USER_TERMINAL_COMMANDS
        )
        self.assertIn(CONFIG_DIR_CD, lines[0])
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "<https://github.com/openclaw/mcporter/releases>",
                "`checksums.txt`",
                "`command -v mcporter`",
                "`command -v node`",
                '`realpath "$(command -v mcporter)"`',
                "dynamic client registration (DCR)",
                "deprecated DCR in favor of client ID metadata documents (CIMD)",
                "`oauthClientMetadataUrl`",
                "plaintext JSON file",
                "(mode 0600)",
                "`XDG_DATA_HOME`",
                "`\"imports\": []`",
                "`allowedTools`",
                "`oauthRequestedScope`",
                "`oauthRedirectUrl`",
                "`--reset`",
                f"`{SERVER}`",
                SHARED_SIGN_IN,
                "`bunfig.toml`",
                "Node.js 24 or later",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "AI Connector",
                # The vault folder, the files the Bun build loads and the config path, ported from
                # the Superhuman Mail skill on 2026-10-16.
                "`drwx------`",
                "`-rw-------`",
                "keeps the mode of a file that already exists",
                "which is why step 3 makes the folder private",
                "`.env` or `.env.*` file, such as `.env.local` or `.env.development.local`",
                "must hold none of these files either",
                "`/Users/NAME/.config/brane-canva/mcporter.json` on macOS, or "
                "`/home/NAME/.config/brane-canva/mcporter.json` on Linux",
                "The Agent restates these paths in its replies, so that later turns of a long "
                "conversation still have them",
            ):
                self.assertIn(phrase, normal, phrase)


if __name__ == "__main__":
    unittest.main()
