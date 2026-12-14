"""The user's terminal lines, the config file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import json
import re
import unittest

from tests.policy import classify
from tests.support import (
    ADVERTISED_SCOPES,
    BASE_URL,
    CHECK_LABEL,
    CONFIG_DIR_CD,
    CONFIG_FILE,
    CORE_LIFECYCLE_LINES,
    DOCUMENTS,
    ENV_CHECK,
    FALLBACK_REDIRECT_URL,
    OTHER_TERMINAL_LINES,
    READ_TOOLS,
    README_MD,
    REDIRECT_PORT,
    REDIRECT_URL,
    REQUESTED_SCOPE,
    SERVER,
    SETUP_MD,
    SHARED_SIGN_IN,
    SUPERHUMAN_WRITE_TOOLS,
    TOOL_NAMES,
    USER_TERMINAL_COMMANDS,
    WRITE_TOOL,
    call,
    check_request,
    fenced_blocks,
    normalized,
    read_text,
    sh_lines,
    without_fences,
)

_STEPS = [
    "1. Check Superhuman's requirements", "2. Install mcporter",
    "3. Check the terminal's environment", "4. Write the config file",
    "5. Sign in to Superhuman", "6. Check it", "7. Tell the Agent the paths",
    "8. First live use",
]
# Server keys that would widen what mcporter does with this server, or let the environment in.
_WIDENING_KEYS = ("command", "args", "env", "headers", "bearerToken", "bearerTokenEnv",
                  "oauthScope", "oauthClientSecret", "oauthCommand", "tokenCacheDir",
                  "lifecycle", "blockedTools", "url", "serverUrl", "httpFetch")


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("Superhuman Mail setup")]


def _config_text(path) -> str:
    (block,) = fenced_blocks(read_text(path), "json")
    return block


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        documented = USER_TERMINAL_COMMANDS | OTHER_TERMINAL_LINES
        self.assertEqual(set(sh_lines(SETUP_MD)), documented)
        self.assertEqual(set(sh_lines(README_MD)), documented | CORE_LIFECYCLE_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(set(sh_lines(path)) & documented, path.name)
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                if line == ENV_CHECK:
                    continue
                self.assertNotRegex(
                    line,
                    r"vault set|credentials\.json|--tokens-file|--stdin|--oauth-timeout"
                    r"|--log-level|--root\b|config (add|login|logout|import)|\bcurl\b|\bwget\b"
                    r"|MCPORTER_|XDG_DATA_HOME=|--no-oauth|--browser\b|--http-url|--stdio"
                    r"|--allow-http|--insecure|\bsudo\b|\becho\b|\bcat\b|npx",
                    (path.name, line),
                )

    def test_mcporter_lines_run_from_the_config_folder(self) -> None:
        # The standalone build reads .env and bunfig.toml from its folder, so every block with a
        # sign-in, check, reset or vault line starts in the config folder.
        for path in (SETUP_MD, README_MD):
            blocks = [[line.strip() for line in block.splitlines()]
                      for block in fenced_blocks(read_text(path), "sh")]
            mcporter = [lines for lines in blocks
                        if any(line.startswith("mcporter --config") for line in lines)]
            self.assertEqual(len(mcporter), 4, path.name)
            for lines in mcporter:
                self.assertEqual(lines[0], CONFIG_DIR_CD, (path.name, lines))
                self.assertEqual(len(lines), 2, (path.name, lines))
            # Every user line names the config file and keeps the browser closed for the
            # sign-in, so that the user can open the address in Chrome.
            auth = [line for line in sh_lines(path) if " auth " in line]
            self.assertEqual(len(auth), 2, path.name)
            self.assertTrue(all(line.endswith("--no-browser") for line in auth), auth)

    def test_environment_check_prints_names_only(self) -> None:
        self.assertEqual(ENV_CHECK, "env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='")
        for path in (SETUP_MD, README_MD):
            self.assertIn(ENV_CHECK, sh_lines(path), path.name)
            self.assertIn("This prints only variable names.", normalized(read_text(path)))


class ConfigFileTests(unittest.TestCase):
    def test_config_file_is_stated_identically(self) -> None:
        for path in (SETUP_MD, README_MD):
            self.assertEqual(json.loads(_config_text(path)), CONFIG_FILE, path.name)
            self.assertEqual(_config_text(SETUP_MD), _config_text(README_MD))
            text = normalized(read_text(path))
            self.assertIn(f"If port {REDIRECT_PORT} is in use", text, path.name)
            self.assertIn("`~/.config/brane-superhuman/mcporter.json`", text, path.name)
            self.assertIn(f"`{FALLBACK_REDIRECT_URL}`", text, path.name)

    def test_config_file_is_the_least_privilege_shape(self) -> None:
        self.assertEqual(list(CONFIG_FILE), ["mcpServers", "imports"])
        self.assertEqual(CONFIG_FILE["imports"], [])
        self.assertEqual(list(CONFIG_FILE["mcpServers"]), [SERVER])
        server = CONFIG_FILE["mcpServers"][SERVER]
        self.assertEqual(set(server), {"baseUrl", "auth", "oauthRequestedScope",
                                       "oauthRedirectUrl", "allowedTools"})
        for key in _WIDENING_KEYS:
            self.assertNotIn(key, server)
        self.assertEqual(server["baseUrl"], BASE_URL)
        self.assertEqual(server["auth"], "oauth")
        # Exactly the allowed tools, and exactly one of them writes.
        self.assertEqual(server["allowedTools"], list(TOOL_NAMES))
        self.assertEqual(len(set(server["allowedTools"])), len(server["allowedTools"]))
        writes = [tool for tool in server["allowedTools"] if tool not in READ_TOOLS]
        self.assertEqual(writes, [WRITE_TOOL])
        self.assertFalse(set(server["allowedTools"]) & set(SUPERHUMAN_WRITE_TOOLS))
        # Only the identity scopes Superhuman advertises, offline_access among them.
        scopes = REQUESTED_SCOPE.split(" ")
        self.assertEqual(set(scopes), ADVERTISED_SCOPES)
        self.assertEqual(len(scopes), len(set(scopes)))
        self.assertTrue(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{4,5}/callback", REDIRECT_URL))
        for path in (SETUP_MD, README_MD):
            text = _config_text(path)
            self.assertNotIn("$", text, path.name)
            self.assertNotIn("${", text, path.name)

    def test_config_file_checks_catch_widened_examples(self) -> None:
        def problems(config: dict) -> list[str]:
            found = []
            server = config["mcpServers"].get(SERVER, {})
            if config.get("imports") != []:
                found.append("imports")
            if server.get("allowedTools") != list(TOOL_NAMES):
                found.append("allowedTools")
            if [tool for tool in server.get("allowedTools", []) if tool not in READ_TOOLS] != [
                WRITE_TOOL
            ]:
                found.append("one write tool")
            if "$" in json.dumps(config):
                found.append("placeholder")
            return found

        self.assertEqual(problems(CONFIG_FILE), [])
        server = CONFIG_FILE["mcpServers"][SERVER]
        mutations = (
            {"mcpServers": CONFIG_FILE["mcpServers"]},
            {**CONFIG_FILE, "imports": ["cursor"]},
            {**CONFIG_FILE, "mcpServers": {SERVER: {**server, "allowedTools": [
                *TOOL_NAMES, "send_draft"]}}},
            {**CONFIG_FILE, "mcpServers": {SERVER: {**server, "allowedTools": [
                *READ_TOOLS, "create_or_update_event"]}}},
            {**CONFIG_FILE, "mcpServers": {SERVER: {**server, "baseUrl": "${SUPERHUMAN_URL}"}}},
        )
        for config in mutations:
            self.assertNotEqual(problems(config), [], config)


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Signing in again", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "<https://github.com/openclaw/mcporter/releases>", "`checksums.txt`",
                "`command -v mcporter`", "`command -v node`",
                '`realpath "$(command -v mcporter)"`', "plaintext JSON file", "(mode 0600)",
                "`XDG_DATA_HOME`", '`"imports": []`', "`allowedTools`", "`oauthRequestedScope`",
                "`oauthRedirectUrl`", "`offline_access`", f"`{SERVER}`", SHARED_SIGN_IN,
                "`bunfig.toml`", "Node.js 24 or later",
                "on Windows a conversation may run only Windows PowerShell commands",
                "Business or higher", "Ask AI turned on", "up to about two days",
                "Superhuman Mail extension", "customer success manager", "Superhuman Mail has "
                "no public API and no personal API tokens", "which its terms forbid",
                "dynamic client registration", "`drwx------`", "`-rw-------`",
                "waits for up to about five minutes", "When the sign-in finishes, the command "
                "ends without a message (read from mcporter's source).",
                "That this sign-in works with mcporter has not been verified.",
                "Superhuman documents no way to revoke the sign-in on its side",
                "It sends nothing to Superhuman (read from mcporter's source).",
                "Whether Superhuman gives mcporter a refresh token is not verified",
                "rotates refresh tokens on every use (not verified)",
                "its MCP library takes a scope only from Superhuman's sign-in challenge, its "
                "resource metadata or mcporter's registration, and none of them names one "
                "(Superhuman's checked on 2026-10-08), and it adds `offline_access` only to such a "
                "scope (read from the source).",
                "The list works only inside mcporter: Superhuman would accept the token for every "
                "tool.", "Ignore any sign-in line in mcporter's error output",
                "every argument name in it is unconfirmed until this first use",
                '`realpath "$(command -v mcporter)"`, which ends in `mcporter/dist/cli.js`',
                "The message holds no token, only the paths.",
                # Setup safety steps that must stay in both files, and the review's fixes.
                "must hold none of these files either", "The file holds no secret and no `$`",
                "If an `MCPORTER_` name prints", "It also removes the sign-in for any other setup "
                "with the same server name and address.", "tokens and sign-in addresses out of "
                "any report", "`ls -A` must list only `mcporter.json`",
                "Superhuman may have renamed it", "`.env` or `.env.*` file, such as `.env.local` "
                "or `.env.development.local`", "keeps the mode of a file that already exists",
                "which is why step 4 makes the folder private", "The same lines make "
                "mcporter's own folder `~/.mcporter`, where step 5 stores the sign-in, readable "
                "only by", "a separate sign-in from another vault is a "
                "separate grant (inferred)", "keeps Ask AI questions and answers (its Ask AI help "
                "article)", "`/Users/NAME/.config/brane-superhuman/mcporter.json` on macOS, or "
                "`/home/NAME/.config/brane-superhuman/mcporter.json` on Linux", "such as "
                "`acting_email`, or asks for more of a thread, such as `message_limit`",
            ):
                self.assertIn(phrase, normal.replace("The user ignores", "Ignore"), phrase)
        self.assertIn("never points it at another server", normalized(setup))
        self.assertIn("never point it at another server", normalized(readme))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = normalized(without_fences(read_text(SETUP_MD)))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page.", prose)
        readme = normalized(without_fences(read_text(README_MD)))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|signs)\b")

    def test_first_live_use_reads_before_it_writes(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 9)
        for item, phrase in zip(
            items,
            ("the check, which must list exactly the ten tools", "a list of the linked accounts",
             "a list of a few inbox threads", "a read of one of those threads",
             "free times for a short meeting", "one Ask AI question",
             "an exact-text draft to the user's own address", "a read-back of that draft",
             "deleting that test draft in Superhuman"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        self.assertIn("compares each tool's argument schema with the keys the skill uses",
                      items[0])
        self.assertIn("after checking the review and the approval dialog", items[6])
        self.assertIn("word for word", items[7])
        readme = normalized(read_text(README_MD))
        for phrase in ("the check, which must list exactly the ten tools",
                       "compares each tool's argument schema with the keys the skill uses",
                       "an exact-text draft to your own address", "a read-back of that draft",
                       "deleting that test draft in Superhuman, which you do there"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["mcporter", "config"])
        base = (fields["mcporter"], "--config", fields["config"])
        self.assertEqual(classify(check_request(base=base)), CHECK_LABEL)
        self.assertEqual(classify(call("list_drafts", "{}", base=base)), "list_drafts")
        self.assertTrue(fields["config"].endswith("/.config/brane-superhuman/mcporter.json"))


if __name__ == "__main__":
    unittest.main()
