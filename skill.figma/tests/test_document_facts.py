"""Facts the documents state, checked against the script: fences, error extras, scopes, limits."""

from __future__ import annotations

import re
import unittest

from tests.fakes import (
    ERROR_EXTRAS,
    KEY,
    VERSION,
    FakeResponse,
    ScriptTestCase,
    file_body,
    frame,
    images_body,
    me_body,
    meta_body,
    nodes_body,
    png_bytes,
    respond,
)
from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    bullet_items,
    fence_tags,
    fenced_blocks,
    json_blocks,
    load_script,
    normalized,
    read_text,
    requests_in,
    section,
)

# The only fence tags each document may use; the block parsers read exactly these.
FENCE_TAGS = {
    README_MD: {"text", "sh"},
    SETUP_MD: {"sh"},
    SKILL_MD: {"json"},
    COMMANDS_MD: {"json", "text"},
    SAFETY_MD: set(),
    AGENTS_MD: {"sh"},
}
# The token scope each endpoint needs, from Figma's endpoint documentation; the render host
# needs none. A new route needs an entry here before the scope tables can pass.
ENDPOINT_SCOPES = {
    "me": "current_user:read",
    "meta": "file_metadata:read",
    "file": "file_content:read",
    "nodes": "file_content:read",
    "images": "file_content:read",
    "versions": "file_versions:read",
    "comments": "file_comments:read",
    "render_host": None,
}
# SKILL.md's sentences about exit codes, with the error codes each one stands for.
SKILL_EXIT_SENTENCES = {
    "3": (
        "3 means the token file is missing, unsafe or does not hold one token",
        {"token_missing", "token_unsafe", "token_invalid"},
    ),
    "4": ("4 means Figma refused the token", {"figma_forbidden"}),
    "7": ("Exit code 7 means Figma's rate limit was reached", {"rate_limited"}),
    "8": (
        "On exit code 8, try once more only if the user agrees",
        {"network_error", "deadline_exceeded", "figma_unavailable"},
    ),
}


class FenceTests(unittest.TestCase):
    def test_every_fence_has_a_tag_the_checks_read(self):
        for path, allowed in FENCE_TAGS.items():
            text = read_text(path)
            tags = fence_tags(text)
            self.assertLessEqual(set(tags), allowed, path.name)
            # The block parsers see every fence, so no block escapes the request, terminal-line
            # and verification-line checks.
            parsed = sum(len(fenced_blocks(text, tag)) for tag in allowed)
            self.assertEqual(parsed, len(tags), path.name)

    def test_the_fence_reader_refuses_odd_fences(self):
        self.assertEqual(fence_tags("```jsonc\n{}\n```\n"), ["jsonc"])
        # An indented fence is read here but not by the block parsers, so the count check above
        # refuses it.
        self.assertEqual(fence_tags("  ```sh\nx\n  ```\n"), ["sh"])
        self.assertEqual(fenced_blocks("  ```sh\nx\n  ```\n", "sh"), [])
        for text in ("```sh\nx\n", "```sh\nx\n````\n", "```sh\nx\n```sh\n"):
            with self.assertRaises(ValueError, msg=text):
                fence_tags(text)

    def test_every_json_block_in_commands_md_is_a_request(self):
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))


class ErrorExtrasTests(unittest.TestCase):
    def documented_extras(self):
        """Map each code in commands.md's list of error fields to the fields it may carry."""
        result = {}
        for item in bullet_items(section(read_text(COMMANDS_MD), "## Output")):
            fields, separator, codes = item.partition(": ")
            self.assertEqual(separator, ": ", item)
            for code in re.findall(r"`([a-z_]+)`", codes):
                result.setdefault(code, set()).update(re.findall(r"`([a-z_]+)`", fields))
        return result

    def test_documented_extras_are_the_ones_the_tests_allow(self):
        self.assertEqual(self.documented_extras(), ERROR_EXTRAS)
        self.assertLessEqual(set(ERROR_EXTRAS), set(load_script().ERRORS))


class ScopeTableTests(ScriptTestCase):
    """Run every command once against fakes and derive the scopes it needs from its calls."""

    def needed_scopes(self):
        runs = {
            "whoami": (["whoami"], [respond(me_body())]),
            "meta": (["meta", "--file=" + KEY], [respond(meta_body())]),
            "tree": (
                ["tree", "--file=" + KEY, "--version=" + VERSION],
                [respond(file_body([frame("2:1")]))],
            ),
            "node": (
                ["node", "--file=" + KEY, "--version=" + VERSION, "--node=2:1"],
                [respond(nodes_body("2:1", frame("2:1")))],
            ),
            "versions": (["versions", "--file=" + KEY], [respond({"versions": []})]),
            "comments": (["comments", "--file=" + KEY], [respond({"comments": []})]),
            "render": (
                ["render", "--file=" + KEY, "--version=" + VERSION, "--node=2:1", "--scale=1"],
                [respond(meta_body()), respond(images_body())]
                + [FakeResponse(png_bytes()), respond(meta_body())],
            ),
        }
        self.assertEqual(set(runs), set(self.figma.COMMANDS) - {"check"})
        needed = {}
        for command, (argv, steps) in runs.items():
            code, envelope, _, _ = self.execute(argv, *steps)
            self.assertEqual(code, 0, command)
            for call in envelope["calls"]:
                scope = ENDPOINT_SCOPES[call["endpoint"]]
                if scope is not None:
                    needed.setdefault(scope, set()).add(command)
        return needed

    def documented_scopes(self, path):
        rows = re.findall(r"^\| `([a-z_]+:[a-z]+)` \| (.*) \|$", read_text(path), re.MULTILINE)
        self.assertTrue(rows, path.name)
        return {scope: set(re.findall(r"`([a-z]+)`", commands)) for scope, commands in rows}

    def test_both_scope_tables_name_the_commands_that_need_each_scope(self):
        self.assertEqual(set(ENDPOINT_SCOPES), set(self.figma.ROUTES) | {"render_host"})
        needed = self.needed_scopes()
        for path in (README_MD, SETUP_MD):
            self.assertEqual(self.documented_scopes(path), needed, path.name)


class SkillExitSentenceTests(unittest.TestCase):
    def test_skill_md_names_exit_codes_as_the_script_does(self):
        errors = load_script().ERRORS
        text = normalized(read_text(SKILL_MD))
        for exit_code, (sentence, codes) in SKILL_EXIT_SENTENCES.items():
            self.assertIn(sentence, text)
            actual = {code for code, (number, _) in errors.items() if str(number) == exit_code}
            self.assertEqual(actual, codes, exit_code)
        mentioned = set()
        for first, second in re.findall(r"[Ee]xit codes? ([0-9]+)(?: and ([0-9]+))?", text):
            mentioned.update(number for number in (first, second) if number)
        self.assertEqual(mentioned, set(SKILL_EXIT_SENTENCES))


class LimitTests(unittest.TestCase):
    def test_documented_limits_are_the_script_constants(self):
        f = load_script()
        mib, megapixels = f.MAX_OUTPUT_BYTES // (1024 * 1024), f.MAX_PIXELS // 1000000
        render = f"{f.MAX_RENDER_BYTES:,} bytes"
        expected = {
            README_MD: (
                f"at most {render} and {megapixels} megapixels",
                f"at most {f.MAX_NODES} nodes",
                f"at most {f.MAX_VERSIONS} entries per page",
                f"at most {f.MAX_COMMENTS} comments of up to {f.MAX_MESSAGE:,} characters",
                f"Output over {f.STDOUT_BUDGET // 1024} KiB",
                f"at most {mib} MiB in total",
                f"larger than {f.MAX_TOKEN_FILE_BYTES // 1024} KiB",
                f"up to {f.STDOUT_BUDGET // 1024} KiB of JSON per command",
            ),
            SETUP_MD: (f"larger than {f.MAX_TOKEN_FILE_BYTES // 1024} KiB",),
            SKILL_MD: (
                f"at most {f.MAX_NODES} nodes",
                f"at most {f.MAX_COMMENTS} comments and {f.MAX_MESSAGE:,} characters",
                f"from 1 to {f.MAX_VERSIONS} (default {f.DEFAULT_PAGE_SIZE})",
            ),
            COMMANDS_MD: (
                f"the script itself prints at most {f.STDOUT_BUDGET:,}",
                f"At most {f.MAX_NODES} nodes",
                f"`text` up to {f.MAX_TEXT:,} characters",
                f"`fills` (at most {f.MAX_FILLS})",
                f"`style_ids` (at most {f.MAX_STYLES})",
                f"(at most {f.MAX_LIBRARY} each",
                f"(at most {f.MAX_BRANCHES}:",
                f"(1 to {f.MAX_VERSIONS}, default {f.DEFAULT_PAGE_SIZE})",
                f"`message` up to {f.MAX_MESSAGE:,} characters",
                f"At most {f.MAX_COMMENTS} comments",
                f"fewer than {f.MAX_OUTPUT_FILES} entries",
                f"under {mib} MiB in total",
                f"at most {megapixels} megapixels and {render}",
            ),
            SAFETY_MD: (
                f"text up to {f.MAX_TEXT:,} characters per node",
                f"at most {megapixels} megapixels and {render}",
                f"under {mib} MiB",
            ),
        }
        for path, phrases in expected.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, path.name)


if __name__ == "__main__":
    unittest.main()
