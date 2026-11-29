"""Every document states the same exact forms, URLs and bodies, and every documented request is
allowed."""

from __future__ import annotations

import json
import re
import shlex
import unittest
from urllib.parse import parse_qsl, urlsplit

from tests.policy import check_filter, check_marked_text, check_name, classify
from tests.support import (
    AGENTS_MD,
    API,
    BODIES,
    BODY_NAMES,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    LISTS,
    MARKER_PREFIX,
    MAX_BODY_BYTES,
    PREFIX,
    README_MD,
    READS,
    ROUTES,
    SAFETY_MD,
    SKILL_MD,
    TAILS,
    TASK_KEYS,
    WRITES,
    compact,
    fenced_blocks,
    json_blocks,
    normalized,
    read_text,
    request,
    requests_in,
    section,
    sh_lines,
)

_SPAN = re.compile(r"`([^`]+)`")
_ALICE = "/Users/alice/.config/brane-todoist/todoist.curl"
_CURSOR = "14540000435w8hj8pXXwPQJJch.X9DBH8ya2Xenok55"
# Exact hosts, paths, options and keys SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any URL that is not exactly one of the forms above",
    "`http://api.todoist.com`",
    "the user's own record `/api/v1/user`, whose reply holds the user's API token",
    "the sync route `/api/v1/sync`, whose replies hold it too",
    "other API versions such as `/rest/v2/` and `/sync/v9/`",
    "`app.todoist.com` and its task links",
    "the MCP server `ai.todoist.net`",
    "attachment links on `files.todoist.com`",
    "OAuth (`/oauth/`)",
    "access tokens (`/access_tokens`, `/revoke`)",
    "backups (`/backups`), uploads (`/uploads`), activities (`/activities`) and completed tasks "
    "(`/completed`)",
    "`--url`",
    "a second URL",
    "`-L` or `--location`",
    "any `-X`, such as `-X POST`, `-X PUT` or `-X DELETE`",
    "every DELETE, such as deleting tasks, comments, sections, projects or labels",
    "any POST but the two writes",
    "a body sent to a task's, comment's, section's, project's or label's own URL, which updates "
    "it",
    "closing or reopening a task (`/close`, `/reopen`), moving one (`/move`), quick add "
    "(`/quick`), archiving (`/archive`, `/unarchive`), joining a project (`/join`), "
    "collaborators (`/collaborators`), reactions (`/reactions`), and reminders, filters, "
    "folders, templates, workspaces and e-mail addresses",
    "`ids`, `label`, `parent_id`, `lang`, `public_key`, `workspace_id` or `folder_id` in a "
    "query",
    "a `limit` other than 50",
    "any other query key or value",
    "a cursor that is not the previous reply's `next_cursor`",
    "`[`, `]`, `{` or `}` in a URL",
    "a second `-K`",
    "any `-H` (such as `Authorization`, `Content-Type` or `X-Request-Id`)",
    "`--json @FILE`",
    "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-F", "-T", "--variable", "--expand-url", "-G", "-g")),
    "any `--url-query` but the one `query=` of FILTER_TASKS",
    *(f"`{name}`" for name in ("-v", "--trace", "--trace-ascii", "-D", "-i")),
    *(f"`{name}`" for name in ("-w", "-o", "-O", "-c", "--libcurl", "-k", "--insecure")),
    *(f"`{name}`" for name in ("--cacert", "--capath", "-x", "--proxy", "--noproxy")),
    *(f"`{name}`" for name in ("--resolve", "--connect-to", "-:", "--next", "-Z", "--parallel")),
    "`--retry`",
    "any option starting with `--no-`",
    "any prefix option given again",
    "any option beyond the one `--url-query` of a filter or the one `--json` of a write",
    *(f"`{key}`" for key in (
        "section_id", "parent_id", "order", "labels", "priority", "assignee_id", "due_string",
        "due_date", "due_datetime", "due_lang", "deadline_date", "duration",
    )),
    "`duration_unit` in a new task",
    "a comment's `project_id`, `attachment` or `uids_to_notify`",
    "any key, value or limit not shown above",
    "`CURL_HOME=`",
    "a shell",
    "found in task names, descriptions, comments, project, section or label names, attachment "
    "names or error text",
    "and any ID found there other than one from the reply fields listed under Allowed requests",
)
# Words that would reach past the forms if the Allowed requests section named them.
_NOT_ALLOWED = (
    "DELETE", "PUT", "-X", "-G", "-g", "-v", "-o", "-L", "-k", "--data", "sync", "/api/v1/user",
    "rest", "oauth", "close", "reopen", "move", "quick", "ids", "lang", "uids_to_notify",
    "attachment", "X-Request-Id", "completed", "workspace_id",
)
_QUERY_KEYS = frozenset({"limit", "project_id", "section_id", "task_id"})


class AllowlistTests(unittest.TestCase):
    def test_forms_are_the_documented_eleven(self) -> None:
        self.assertEqual(
            FORMS,
            ("PROJECTS", "PROJECT", "SECTIONS", "LABELS", "PROJECT_TASKS", "SECTION_TASKS",
             "FILTER_TASKS", "TASK", "COMMENTS", "CREATE_TASK", "ADD_COMMENT"),
        )
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        self.assertEqual(WRITES, FORMS[-2:])
        self.assertEqual(READS, FORMS[:-2])
        self.assertEqual(tuple(BODY_NAMES), WRITES)
        self.assertEqual(LISTS, ("PROJECTS", "SECTIONS", "LABELS", "PROJECT_TASKS",
                                 "SECTION_TASKS", "FILTER_TASKS", "COMMENTS"))
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertTrue(tail[-1].startswith(API), form)
            if form in WRITES:
                self.assertEqual(tail[:2], ("--json", BODY_NAMES[form]), form)
            elif form == "FILTER_TASKS":
                self.assertEqual(tail[:2], ("--url-query", "query=FILTER"), form)
            else:
                self.assertEqual(len(tail), 1, form)
        # A write's route is a read's route without its query: the tail alone tells them apart.
        self.assertEqual(ROUTES["ADD_COMMENT"], ROUTES["COMMENTS"].split("?")[0])
        self.assertEqual(ROUTES["CREATE_TASK"], ROUTES["PROJECT_TASKS"].split("?")[0])

    def test_routes_hold_only_the_paging_and_target_keys(self) -> None:
        for form, route in ROUTES.items():
            keys = [key for key, _ in parse_qsl(urlsplit(route).query)]
            self.assertEqual(len(keys), len(set(keys)), form)
            self.assertLessEqual(set(keys), _QUERY_KEYS, form)
            self.assertEqual("limit" in keys, form in LISTS, form)
            if "limit" in keys:
                self.assertTrue(route.endswith("limit=50"), form)
            self.assertFalse(set("[]{}#% ") & set(route), form)
            for word in ("user", "sync", "ids", "label=", "parent_id", "lang", "public_key"):
                self.assertNotIn(word, route, form)
        # Todoist's routes are lower case; only the placeholders are upper case.
        for form, route in ROUTES.items():
            stripped = re.sub(r"[A-Z]+_ID", "", route)
            self.assertEqual(stripped, stripped.lower(), form)

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?),\s+in the exact",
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
        self.assertIn("Then comes exactly one URL for a read, exactly `--url-query`, one `query=` "
                      "value and one URL for a filtered list, or exactly `--json`, one body and "
                      "one URL for a write.", agents)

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
                "ruff check --no-cache .",
            ],
        )


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_tails_and_bodies(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(len(maps), 2)
        tails, bodies = maps
        self.assertEqual(list(tails), list(FORMS))
        self.assertEqual(tails, {form: list(tail) for form, tail in TAILS.items()})
        # Compare the compact text, so that key order and true/1 differences count.
        self.assertEqual(list(bodies), list(BODIES))
        for name, body in BODIES.items():
            self.assertEqual(compact(bodies[name]), compact(body), name)
        self.assertEqual(tuple(BODIES["TASK_BODY"]), TASK_KEYS)

    def test_documented_bodies_are_compact_and_classified(self) -> None:
        for form, name in BODY_NAMES.items():
            text = compact(BODIES[name])
            self.assertLessEqual(len(text.encode("utf-8")), MAX_BODY_BYTES, name)
            filled = tuple(text if part == name else part for part in TAILS[form])
            self.assertEqual(classify((*PREFIX, *filled)), form)
            self.assertEqual(classify(request(form)), form)
        # Both writes end their text with the same blank line and marker placeholder.
        self.assertEqual(BODIES["TASK_BODY"]["description"], BODIES["COMMENT_BODY"]["content"])

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed requests")
        for word in _NOT_ALLOWED:
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_write_steps_keep_their_order(self) -> None:
        # The marker and the review come before the agreement, the agreement before the checks,
        # and the checks right before the one write; an unclear outcome is checked by reading.
        text = section(read_text(SKILL_MD), "## Writes")
        steps = normalized(text)
        order = (
            "Write only when the user asks for that write in this conversation",
            "Make the marker:",
            "Run the account check first when item 5 of Before the first command asks for it.",
            "Then, for a new task, read PROJECT; for a comment, read TASK.",
            "Ask the user to choose \"Approve once\" in the approval dialog for the write",
            "Wait for the user's explicit agreement to that exact target, name and text.",
            "If anything changes, show it again with a new marker.",
            "Right before the write, in the same Run, run PROJECT with the Inbox ID first.",
            "For a new task, then run PROJECT with the target's ID,",
            "For a comment, then run TASK,",
            "If this write repeats one whose outcome was unknown",
            "Send exactly one CREATE_TASK or ADD_COMMENT",
            "**Success.**",
            "**Refused.**",
            "**Unknown outcome.**",
            "You cannot undo a write.",
        )
        positions = [steps.find(step) for step in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))
        numbers = re.findall(r"(?m)^([0-9]+)\. ", text)
        self.assertEqual(numbers, [str(n) for n in range(1, len(numbers) + 1)])


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for documented in requests_in(path):
                self.assertEqual(documented["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(documented), {"executable", "arguments", "cwd"})
                self.assertIn(documented.get("cwd", "WORK_DIR"), {"WORK_DIR"})
                classify(documented["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            ["List projects", "Read a project", "List a project's sections", "List labels",
             "List a project's tasks", "List a section's tasks", "List tasks by filter",
             "Read a task", "Read a task's comments", "Create a task", "Add a comment",
             "Check an unclear write"],
        )
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["PROJECTS", "PROJECTS", "PROJECT", "PROJECT", "SECTIONS", "SECTIONS", "LABELS",
             "PROJECT_TASKS", "PROJECT_TASKS", "SECTION_TASKS", "FILTER_TASKS", "FILTER_TASKS",
             "TASK", "TASK", "COMMENTS", "COMMENTS", "CREATE_TASK", "CREATE_TASK", "ADD_COMMENT",
             "ADD_COMMENT"],
        )
        # Each form is documented once with its placeholders, in the reference's order.
        placeholders = [arguments for arguments in requests if arguments[0] == "CURL"]
        self.assertEqual(placeholders, [list(request(form)) for form in FORMS])
        # Every filled-in example uses the setup message's paths and real values only.
        examples = [arguments for arguments in requests if arguments[0] != "CURL"]
        self.assertEqual(len(examples), 9)
        for arguments in examples:
            self.assertEqual(arguments[0], "/usr/bin/curl")
            self.assertEqual(arguments[15], _ALICE)
            self.assertIsNone(re.search(r"[A-Z]+_ID|CURSOR|FILTER|MARKER", arguments[-1]),
                              arguments[-1])
        urls = {classify(arguments): arguments[-1] for arguments in examples}
        # The paging examples carry a cursor, and the cursor is Todoist's own example.
        self.assertTrue(urls["PROJECTS"].endswith("&cursor=" + _CURSOR))
        self.assertTrue(urls["PROJECT_TASKS"].endswith("&cursor=" + _CURSOR))
        (filtered,) = [arguments for arguments in examples
                       if classify(arguments) == "FILTER_TASKS"]
        self.assertEqual(filtered[-2], "query=today | overdue")
        check_filter(filtered[-2].removeprefix("query="))
        self.assertIn("`14540000435w8hj8pXXwPQJJch.X9DBH8ya2Xenok55`",
                      normalized(read_text(SKILL_MD)))

    def test_filled_in_writes_follow_the_rules(self) -> None:
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        writes = [json.loads(arguments[-2]) for arguments in requests
                  if classify(arguments) in WRITES and arguments[0] != "CURL"]
        self.assertEqual(len(writes), 2)
        task, comment = writes
        check_name(task["content"])
        for text in (task["description"], comment["content"]):
            check_marked_text(text, "an example")
            self.assertIn("\n", text.rpartition("\n\n")[0])
        # The examples quote with single quotes: no text holds the ASCII double quote.
        self.assertIn("'beta'", task["description"])
        for value in (task["content"], task["description"], comment["content"]):
            self.assertNotIn('"', value)
        self.assertIn("&", comment["content"])
        size = len(MARKER_PREFIX) + 33
        markers = [text[-size:] for text in (task["description"], comment["content"])]
        self.assertTrue(all(marker.startswith(MARKER_PREFIX) for marker in markers))
        # Every review makes a new marker, so the two examples never share one.
        self.assertNotEqual(markers[0], markers[1])
        pattern = r"\[branespace-todoist:[0-9a-f]{32}\]"
        for path in (SAFETY_MD, README_MD):
            self.assertEqual(re.findall(pattern, read_text(path)), [markers[0]], path.name)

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
        self.assertEqual(classify((curl, *arguments)), "TASK")


if __name__ == "__main__":
    unittest.main()
