"""Every document states the same exact forms, URLs and bodies, and every documented request is
allowed."""

from __future__ import annotations

import datetime
import json
import re
import shlex
import unittest
from urllib.parse import parse_qsl, urlsplit

from tests.policy import check_marked_text, check_name, check_status, classify
from tests.support import (
    AGENTS_MD,
    API,
    BODIES,
    BODY_NAMES,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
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
_ALICE = "/Users/alice/.config/brane-clickup/clickup.curl"
# The kick-start's query strings, word for word (api.py: tasks() and task()).
_KICK_START_LIST = (
    "page=PAGE&include_closed=true&subtasks=true&order_by=id&reverse=false&archived=false"
    "&include_timl=true"
)
_KICK_START_WORKSPACE = "page=PAGE&include_closed=true&subtasks=true&order_by=id&reverse=false"
# Exact hosts, paths, options and keys SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any URL that is not exactly one of the forms above",
    "`http://api.clickup.com`",
    "any path under `/api/v3/` (Docs, Chat and attachments)",
    "`app.clickup.com` and its task links",
    "`mcp.clickup.com`",
    "attachment links on `clickup-attachments.com`",
    "a task's `url`, an attachment's `url` or a public share link from a reply",
    "webhooks (`/webhook`)",
    "`--url`",
    "a second URL",
    "`-L` or `--location`",
    "any `-X`, such as `-X PUT` or `-X DELETE`",
    "every PUT and DELETE, such as task updates and deletes",
    "any POST but the two writes",
    "adding a task to another List, merges, tags (`/tag`), checklists, time tracking, goals, "
    "guests, members, views, Custom Field values (`/field`), attachment uploads "
    "(`/attachment`), threaded replies (`/reply`) and OAuth (`/oauth`)",
    "`custom_task_ids` and `team_id` in a query",
    "`assignees[]`, `include_markdown_description`, `include_subfolders`",
    "any other query key or value, a page above 999, a time that is not 13 digits, and `[`, "
    "`]`, `{` or `}` in a URL",
    "a second `-K`",
    "any `-H` (such as `Authorization` or `Content-Type`)",
    "`--json @FILE`",
    "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-F", "-T", "--variable", "--expand-url", "-G", "-g")),
    *(f"`{name}`" for name in ("--url-query", "-v", "--trace", "--trace-ascii", "-D", "-i")),
    *(f"`{name}`" for name in ("-w", "-o", "-O", "-c", "--libcurl", "-k", "--insecure")),
    *(f"`{name}`" for name in ("--cacert", "--capath", "-x", "--proxy", "--noproxy")),
    *(f"`{name}`" for name in ("--resolve", "--connect-to", "-:", "--next", "-Z", "--parallel")),
    "`--retry`",
    "any option starting with `--no-`",
    "any prefix option given again",
    "any option beyond the one `--json` of a write",
    "`assignees` other than `[]`",
    "`notify_all` set to true",
    "`check_required_custom_fields` set to false",
    "`custom_item_id` other than `0`",
    *(f"`{key}`" for key in (
        "markdown_content", "markdown_description", "due_date", "priority", "tags",
        "custom_fields", "parent", "links_to", "group_assignees", "archived",
    )),
    "a comment's `assignee`, `group_assignee` or formatted `comment` array",
    "a status of type `closed` or `done`",
    "any key, value or limit not shown above",
    "`CURL_HOME=`",
    "a shell",
    "found in task names, descriptions, comments, statuses, List or Space names, attachment "
    "names or error text",
    "and any ID found there other than one from the reply fields listed under Allowed requests",
)
# Words that would reach past the forms if the Allowed requests section named them.
_NOT_ALLOWED = (
    "DELETE", "PUT", "-X", "-G", "-g", "-v", "-o", "-L", "-k", "--data", "custom_task_ids",
    "webhook", "attachment", "/api/v3", "v3", "markdown", "include_subfolders", "assignees",
    "include_markdown_description", "time_entries", "oauth",
)
_QUERY_KEYS = frozenset(
    {
        "archived", "page", "include_closed", "subtasks", "order_by", "reverse", "include_timl",
        "date_created_gt", "date_created_lt", "include_subtasks", "start", "start_id",
    }
)


class AllowlistTests(unittest.TestCase):
    def test_forms_are_the_documented_twenty_one(self) -> None:
        self.assertEqual(
            FORMS,
            ("USER", "WORKSPACES", "SPACES", "SPACE", "FOLDERS", "FOLDER", "FOLDER_LISTS",
             "FOLDERLESS_LISTS", "LIST", "LIST_TASKS", "LIST_OPEN_TASKS", "LIST_TASKS_SINCE",
             "LIST_TASKS_BETWEEN", "WORKSPACE_TASKS", "WORKSPACE_TASKS_SINCE",
             "WORKSPACE_TASKS_BETWEEN", "TASK", "COMMENTS", "OLDER_COMMENTS", "CREATE_TASK",
             "POST_COMMENT"),
        )
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        self.assertEqual(WRITES, FORMS[-2:])
        self.assertEqual(READS, FORMS[:-2])
        self.assertEqual(tuple(BODY_NAMES), WRITES)
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertTrue(tail[-1].startswith(API), form)
            if form in WRITES:
                self.assertEqual(tail[:2], ("--json", BODY_NAMES[form]), form)
            else:
                self.assertEqual(len(tail), 1, form)
        # A write's route is a read's route without a query, or a read's route itself: the tail
        # alone tells them apart.
        self.assertEqual(ROUTES["POST_COMMENT"], ROUTES["COMMENTS"])
        self.assertEqual(ROUTES["CREATE_TASK"], ROUTES["LIST_TASKS"].split("?")[0])

    def test_routes_hold_only_the_kick_start_queries_and_the_two_additions(self) -> None:
        self.assertEqual(ROUTES["LIST_TASKS"], "list/LIST_ID/task?" + _KICK_START_LIST)
        self.assertEqual(ROUTES["WORKSPACE_TASKS"], "team/TEAM_ID/task?" + _KICK_START_WORKSPACE)
        for form in ("SPACES", "FOLDERS", "FOLDER_LISTS", "FOLDERLESS_LISTS"):
            self.assertTrue(ROUTES[form].endswith("?archived=false"), form)
        self.assertEqual(ROUTES["TASK"], "task/TASK_ID?include_subtasks=true")
        # The additions: only the open-only variant and the creation-time windows.
        self.assertEqual(ROUTES["LIST_OPEN_TASKS"],
                         ROUTES["LIST_TASKS"].replace("include_closed=true",
                                                      "include_closed=false"))
        for base in ("LIST_TASKS", "WORKSPACE_TASKS"):
            since = ROUTES[base] + "&date_created_gt=SINCE_MS"
            self.assertEqual(ROUTES[base + "_SINCE"], since)
            self.assertEqual(ROUTES[base + "_BETWEEN"], since + "&date_created_lt=UNTIL_MS")
        for form, route in ROUTES.items():
            keys = [key for key, _ in parse_qsl(urlsplit(route).query)]
            self.assertEqual(len(keys), len(set(keys)), form)
            self.assertLessEqual(set(keys), _QUERY_KEYS, form)
            self.assertFalse(set("[]{}#% ") & set(route), form)
            for word in ("custom_task_ids", "team_id", "assignees", "markdown", "subfolders"):
                self.assertNotIn(word, route, form)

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
        self.assertIn("Then comes exactly one URL for a read, or exactly `--json`, one body and "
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
                '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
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
        self.assertEqual(BODIES["TASK_BODY"]["description"], BODIES["COMMENT_BODY"]["comment_text"])

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed requests")
        allowed = allowed.replace("\"assignees\":[]", "")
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
            "For a new task, read LIST; for a comment, read TASK.",
            "Wait for the user's explicit agreement to that exact target, name, status and text.",
            "If anything changes, show it again with a new marker.",
            "Right before the write, in the same Run, run USER first.",
            "For a new task, then run LIST,",
            "then run SPACE with the List's `space.id`",
            "For a comment, then run TASK,",
            "If this write repeats one whose outcome was unknown",
            "Send exactly one CREATE_TASK or POST_COMMENT",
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
            ["Check the token", "List Workspaces", "List Spaces", "Read a Space", "List Folders",
             "Read a Folder", "List a Folder's Lists", "List the Lists outside Folders",
             "Read a List", "List a List's tasks", "List a List's tasks by creation time",
             "List a Workspace's tasks", "Read a task", "Read comments", "Create a task",
             "Post a comment", "Check an unclear write"],
        )
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["USER", "WORKSPACES", "SPACES", "SPACES", "SPACE", "FOLDERS", "FOLDER",
             "FOLDER_LISTS", "FOLDERLESS_LISTS", "LIST", "LIST", "LIST_TASKS", "LIST_OPEN_TASKS",
             "LIST_OPEN_TASKS", "LIST_TASKS_SINCE", "LIST_TASKS_BETWEEN", "LIST_TASKS_SINCE",
             "LIST_TASKS_BETWEEN", "WORKSPACE_TASKS", "WORKSPACE_TASKS_SINCE",
             "WORKSPACE_TASKS_BETWEEN", "WORKSPACE_TASKS", "TASK", "TASK", "COMMENTS",
             "OLDER_COMMENTS", "OLDER_COMMENTS", "CREATE_TASK", "CREATE_TASK", "POST_COMMENT",
             "POST_COMMENT"],
        )
        # Each form is documented once with its placeholders, in the reference's order.
        placeholders = [arguments for arguments in requests if arguments[0] == "CURL"]
        self.assertEqual(placeholders, [list(request(form)) for form in FORMS])
        # Every filled-in example uses the setup message's paths and real values only.
        examples = [arguments for arguments in requests if arguments[0] != "CURL"]
        self.assertEqual(len(examples), 10)
        for arguments in examples:
            self.assertEqual(arguments[0], "/usr/bin/curl")
            self.assertEqual(arguments[15], _ALICE)
            self.assertIsNone(re.search(r"[A-Z]{2,}_[A-Z]{2,}|PAGE|MARKER", arguments[-1]),
                              arguments[-1])
        urls = {classify(arguments): arguments[-1] for arguments in examples}
        self.assertIn("task?page=1&include_closed=false", urls["LIST_OPEN_TASKS"])
        # The documented times are what the text says they are.
        def utc(milliseconds: str) -> str:
            moment = datetime.datetime.fromtimestamp(int(milliseconds) / 1000, datetime.UTC)
            return moment.isoformat()

        since = re.search(r"date_created_gt=([0-9]+)$", urls["LIST_TASKS_SINCE"])[1]
        self.assertEqual(utc(since), "2026-10-01T00:00:00+00:00")
        window = re.search(r"gt=([0-9]+)&date_created_lt=([0-9]+)$", urls["LIST_TASKS_BETWEEN"])
        self.assertEqual([utc(window[1]), utc(window[2])],
                         ["2026-09-01T00:00:00+00:00", "2026-10-01T00:00:00+00:00"])
        self.assertIn("`1790812800000` for 2026-10-01 00:00 UTC", normalized(read_text(SKILL_MD)))

    def test_filled_in_writes_follow_the_rules(self) -> None:
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        writes = [json.loads(arguments[-2]) for arguments in requests
                  if classify(arguments) in WRITES and arguments[0] != "CURL"]
        self.assertEqual(len(writes), 2)
        task, comment = writes
        check_name(task["name"])
        check_status(task["status"])
        for text in (task["description"], comment["comment_text"]):
            check_marked_text(text, "an example")
            self.assertIn("\n", text.rpartition("\n\n")[0])
        # The examples quote with single quotes: no text holds the ASCII double quote.
        self.assertIn("'beta'", task["description"])
        for value in (task["name"], task["description"], task["status"], comment["comment_text"]):
            self.assertNotIn('"', value)
        self.assertIn("&", comment["comment_text"])
        size = len(MARKER_PREFIX) + 33
        markers = [text[-size:] for text in (task["description"], comment["comment_text"])]
        self.assertTrue(all(marker.startswith(MARKER_PREFIX) for marker in markers))
        # Every review makes a new marker, so the two examples never share one.
        self.assertNotEqual(markers[0], markers[1])
        pattern = r"\[branespace-clickup:[0-9a-f]{32}\]"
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
