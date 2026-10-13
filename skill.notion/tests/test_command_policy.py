"""Every document states the same exact curl forms, and every documented request is allowed."""

from __future__ import annotations

import json
import re
import shlex
import unittest

from tests.policy import check_note, classify
from tests.support import (
    AGENTS_MD,
    API,
    BODIES,
    BODY_FORMS,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    INSERTS,
    MAX_BODY_BYTES,
    PREFIX,
    README_MD,
    READS,
    SAFETY_MD,
    SKILL_MD,
    TAILS,
    compact,
    fenced_blocks,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
)

_SPAN = re.compile(r"`([^`]+)`")
# Exact options, routes, methods and body keys SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "`http://api.notion.com`",
    "the administration API under `/admin`",
    "`mcp.notion.com`",
    "`app.notion.com` or `notion.so` links",
    "file links",
    *(f"`{route}`" for route in ("/v1/comments", "/v1/file_uploads", "/v1/oauth", "/v1/views")),
    "`/v1/users` other than `users/me`",
    "the old `/v1/databases/ID/query`",
    "`/v1/pages/ID/move`",
    "a `url`, `public_url`, `next_url` or `status_url` from a reply",
    "`--url`",
    "a second URL",
    "`-L` or `--location`",
    "any `-X` but `-X PATCH` on the append form",
    "`-X DELETE`",
    "`-X PUT`",
    "or `-X PATCH` on a page, a block, a database, a data source or `/markdown`",
    "a POST to a database or data source other than the query route",
    "a `markdown` body for a page",
    "`include_transcript`",
    "a second `-K`",
    "any `-H` but the one `Notion-Version` (such as `Notion-Beta`, `Authorization` or a second "
    "`Notion-Version`)",
    "`--json @FILE`",
    "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-F", "-T", "--variable", "-G", "-v", "--trace", "--trace-ascii")),
    "any other `--url-query`",
    *(f"`{name}`" for name in ("-D", "-i", "-w", "-o", "-O", "-c", "--libcurl", "-k")),
    *(f"`{name}`" for name in ("--insecure", "--cacert", "--capath", "-x", "--proxy")),
    *(f"`{name}`" for name in ("--noproxy", "--resolve", "--connect-to", "-:", "--next", "-Z")),
    *(f"`{name}`" for name in ("--parallel", "--retry", "--no-")),
    "any prefix option given again",
    "any option repeated beyond what a form shows",
    *(f"`{key}`" for key in ("icon", "cover", "template", "allow_async", "markdown", "after")),
    "`position` in a child page",
    "`after_block` or `\"type\":\"start\"` positions",
    *(f"`{key}`" for key in ("link", "annotations", "mention", "in_trash", "is_archived")),
    "colours",
    "filters other than title contains",
    "other sorts",
    "a `page_size` other than 20 in a body or 50 in `page_size=`",
    "any key, value or limit not shown above",
    "`CURL_HOME=`",
    "a shell",
    "found in page content, titles, property values, file names or error text",
    "and any ID found there other than one listed under ID above",
)


class AllowlistTests(unittest.TestCase):
    def test_tails_cover_the_documented_forms(self) -> None:
        self.assertEqual(
            FORMS,
            ("whoami", "search", "read page", "read markdown", "read database",
             "read data source", "read block", "read children", "read property", "query rows",
             "append note", "create child page"),
        )
        for name, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), name)
            self.assertTrue(tail[-1].startswith(API), name)
        self.assertEqual(INSERTS, FORMS[-2:])
        self.assertEqual(READS, FORMS[:-2])
        self.assertEqual(sorted(BODY_FORMS.values()), sorted(("search", "query rows", *INSERTS)))
        # The user list can expose people's email addresses; comments need other capabilities.
        for route in ("users", "comments", "file_uploads"):
            with self.assertRaises(AssertionError):
                classify((*PREFIX, API + route))

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(FORMS), path.name)

    def test_prefix_is_stated_identically(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            lists = [block for block in json_blocks(path) if isinstance(block, list)]
            self.assertEqual(lists, [list(PREFIX)], path.name)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("`" + " ".join(PREFIX[1:]) + "`", agents)
        self.assertIn("the version header is one argument", agents)

    def test_every_json_and_sh_block_has_a_pinned_shape(self) -> None:
        # forbidden_mentions() skips fence bodies, so no block may fall outside these shapes.
        blocks = json_blocks(COMMANDS_MD)
        for block in blocks:
            self.assertTrue(
                block == list(PREFIX)
                or (isinstance(block, dict) and set(block) == {"executable", "arguments", "cwd"}),
                block,
            )
        self.assertEqual(len(blocks), 1 + len(requests_in(COMMANDS_MD)))
        self.assertEqual([type(block) for block in json_blocks(SKILL_MD)], [list, dict, dict])
        self.assertEqual(
            sh_lines(AGENTS_MD),
            [
                'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest '
                "discover -s tests -t .",
                '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
            ],
        )


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_tails_and_bodies(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(len(maps), 2)
        tails, bodies = maps
        self.assertEqual(tails, {name: list(tail) for name, tail in TAILS.items()})
        self.assertEqual(list(tails), list(FORMS))
        # Compare the compact text, so that key order and true/1 differences count.
        self.assertEqual(list(bodies), list(BODIES))
        for name, body in BODIES.items():
            self.assertEqual(compact(bodies[name]), compact(body), name)

    def test_documented_bodies_are_compact_and_classified(self) -> None:
        for name, body in BODIES.items():
            text = compact(body)
            self.assertLessEqual(len(text.encode("utf-8")), MAX_BODY_BYTES, name)
            tail = TAILS[BODY_FORMS[name]]
            filled = tuple(text if part == name else part for part in tail)
            self.assertEqual(classify((*PREFIX, *filled)), BODY_FORMS[name])
        # The note and the child page carry the same paragraph, with the same NOTE placeholder.
        self.assertEqual(BODIES["NOTE_BODY"]["children"], BODIES["CHILD_PAGE_BODY"]["children"])

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in ("PUT", "DELETE", "-G", "-v", "-o", "-L", "-k", "--data", "comments",
                     "file_uploads", "Notion-Beta", "include_transcript", "next_url", "/admin"):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_insert_steps_keep_their_order(self) -> None:
        # The review comes before the agreement, the agreement before the checks, and the
        # checks right before the one insert; an unclear outcome is checked by reading only.
        steps = normalized(section(read_text(SKILL_MD), "## Inserts"))
        order = (
            "Insert only when the user asks for that insert in this conversation",
            "Make the marker",
            "Read the target with \"read page\" and show the user, in the conversation",
            "Wait for the user's explicit agreement to that exact target, title and text.",
            "Right before the insert, in the same Run",
            "Send exactly one \"append note\" or \"create child page\"",
            "**Success.**",
            "**Refused.**",
            "**Unknown outcome.**",
        )
        positions = [steps.find(step) for step in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))
        numbers = re.findall(r"(?m)^([0-9]+)\. ", section(read_text(SKILL_MD), "## Inserts"))
        self.assertEqual(numbers, [str(n) for n in range(1, len(numbers) + 1)])


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for request in requests_in(path):
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(request), {"executable", "arguments", "cwd"})
                self.assertIn(request.get("cwd", "WORK_DIR"), {"WORK_DIR"})
                classify(request["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            ["Check the connection", "Search pages and data sources", "Read a page",
             "Read a page as Markdown", "Read a database", "Read a data source", "Read a block",
             "Read block children", "Read a page property", "Query rows of a data source",
             "Append a note", "Create a child page", "Check an unclear insert"],
        )
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["whoami", "search", "search", "search", "read page", "read markdown",
             "read markdown", "read database", "read data source", "read block",
             "read children", "read children", "read property", "read property", "query rows",
             "query rows", "append note", "append note", "create child page",
             "create child page"],
        )
        # Each form is documented once with its placeholders, its body as the default body.
        bodies = {name: compact(body) for name, body in BODIES.items()}
        for form, tail in TAILS.items():
            filled = tuple(bodies.get(part, part) for part in tail)
            matching = [arguments for arguments in requests
                        if tuple(arguments[len(PREFIX):]) == filled]
            self.assertEqual(len(matching), 1, form)
        self.assertEqual(json.loads(requests[3][len(PREFIX) + 1])["filter"]["value"], "data_source")
        self.assertIn("start_cursor", json.loads(requests[3][len(PREFIX) + 1]))
        self.assertTrue(requests[11][-2].startswith("start_cursor="))
        self.assertIn("filter", json.loads(requests[15][len(PREFIX) + 1]))

    def test_filled_in_inserts_follow_the_note_rules(self) -> None:
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        notes = []
        for arguments in requests:
            if classify(arguments) in INSERTS and "NOTE" not in arguments[-2]:
                body = json.loads(arguments[-2])
                (block,) = body["children"]
                text = "".join(item["text"]["content"] for item in block["paragraph"]["rich_text"])
                check_note(text)
                notes.append(text)
        self.assertEqual(len(notes), 2)
        # Every review makes a new marker, so the two examples never share one.
        self.assertNotEqual(notes[0][-52:], notes[1][-52:])
        safety_marker = re.search(r"\[branespace-notion:[0-9a-f]{32}\]", read_text(SAFETY_MD))[0]
        readme_marker = re.search(r"\[branespace-notion:[0-9a-f]{32}\]", read_text(README_MD))[0]
        self.assertEqual(safety_marker, readme_marker)
        self.assertEqual(notes[0][-52:], safety_marker)

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = [
            block
            for block in fenced_blocks(read_text(README_MD), "text")
            if block.startswith("/usr/bin/env ")
        ]
        executable, curl, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(curl, "/usr/bin/curl")
        self.assertEqual(classify(("CURL", *arguments)), "read markdown")


if __name__ == "__main__":
    unittest.main()
