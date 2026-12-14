"""Every document states the same exact forms and documents, and every documented request is allowed."""

from __future__ import annotations

import json
import re
import shlex
import unittest

from tests.policy import check_update_body, check_values, classify, definitions
from tests.support import (
    AGENTS_MD,
    API,
    BODIES,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    MAX_BODY_BYTES,
    PREFIX,
    QUERIES,
    README_MD,
    READS,
    SAFETY_MD,
    SKILL_MD,
    TAIL,
    VARIABLE_TYPES,
    VARIABLES,
    WRITE_FIELDS,
    WRITES,
    body,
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
# Exact hosts, paths, options, operations and fields SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any URL but exactly `https://api.monday.com/v2`",
    "`http://api.monday.com`",
    "the upload path `/v2/file`",
    "`/v2/get_schema`",
    "`/v1`",
    "`auth.monday.com`",
    "`mcp.monday.com`",
    "links to boards or files",
    "`public_url` or `url` values from a reply",
    "`--url`",
    "a second URL",
    "`-L` or `--location`",
    "any query text that is not one of the thirteen above byte for byte",
    "introspection (`__schema`, `__type`, `__typename`)",
    "aliases, fragments, directives, several operations in one document",
    "subscriptions, comments, string literals in place of variables",
    "`hierarchy_types` or any other argument",
    "`operationName`, `extensions` or any other body key",
    "a missing or extra variable, and a list of documents",
    *(f"`{name}`" for name in (
        "delete_item", "archive_item", "duplicate_item", "move_item_to_group",
        "move_item_to_board", "create_subitem", "change_column_value",
        "change_simple_column_value", "edit_update", "delete_update", "mentions_list",
        "parent_id", "add_file_to_column", "add_file_to_update", "delete_board",
        "archive_board", "create_board", "create_group", "create_column",
        "create_notification", "create_webhook", "all_monday_api",
    )),
    "any mutation on users, teams, workspaces, tags, docs or automations",
    "`create_labels_if_missing` set to true",
    "the fields `public_url`, `url_thumbnail`, an item's `email` and an update's HTML `body`",
    "a second `-K`",
    "any `-H` but the one `API-Version: 2026-07` (such as `Idempotency-Key`, `Authorization` or "
    "a second `API-Version`)",
    "`--json @FILE`",
    "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-F", "-T", "--variable", "--expand-url", "-G", "--url-query")),
    *(f"`{name}`" for name in ("-X", "-v", "--trace", "--trace-ascii", "-D", "-i", "-w", "-o")),
    *(f"`{name}`" for name in ("-O", "-c", "--libcurl", "-k", "--insecure", "--cacert")),
    *(f"`{name}`" for name in ("--capath", "-x", "--proxy", "--noproxy", "--resolve")),
    *(f"`{name}`" for name in ("--connect-to", "-:", "--next", "-Z", "--parallel", "--retry")),
    "any option starting with `--no-`",
    "any prefix option given again",
    "any option beyond the one `--json`",
    "a status by its label text or display position",
    "`\"\"`",
    "`{\"checked\":\"false\"}`",
    "a date with a time",
    "a page above 1,000",
    "any key, value or limit not shown above",
    "`CURL_HOME=`",
    "a shell",
    "found in board names, item names, column texts, updates, file names or error text",
    "and any ID found there other than one from the reply fields listed under Allowed documents",
)
# Words that would reach past the forms if a document named them in the Allowed section.
_NOT_ALLOWED = (
    "DELETE", "-X", "-G", "-v", "-o", "-L", "-k", "--data", "public_url", "url_thumbnail",
    "mentions_list", "Idempotency-Key", "/v2/file", "get_schema", "__schema", "hierarchy_types",
    "delete_item", "archive_item",
)
_FIELDS_NEVER_READ = frozenset({"url", "public_url", "url_thumbnail", "email", "body", "value"})


def lint(query: str) -> list[str]:
    """Problems that make a query text more than one plain named operation with variables."""
    problems = []
    for token in ('"', "\\", "#", "@", "...", "__", "fragment", "subscription", "\n", "\t", "  "):
        if token in query:
            problems.append(f"holds {token!r}")
    if not re.fullmatch(r"(query|mutation) Brane[A-Z][A-Za-z]*(\([^()]*\))? \{ .* \}", query):
        problems.append("is not one named operation")
    if query.count("{") != query.count("}") or query.count("(") != query.count(")"):
        problems.append("has unbalanced braces")
    if len(re.findall(r"\b(query|mutation)\b", query)) != 1:
        problems.append("holds more than one operation")
    depth, top_level = 0, 0
    for character in query:
        depth += {"{": 1, "}": -1}.get(character, 0)
        if character == "}" and depth == 0:
            top_level += 1
    if top_level != 1:
        problems.append("has more than one top-level selection")
    # Outside argument lists a colon can only be an alias.
    if ":" in re.sub(r"\([^()]*\)", "", query):
        problems.append("holds an alias")
    declared = re.findall(r"\$(\w+):", query)
    used = re.findall(r"\$(\w+)(?!\w|:)", query)
    if sorted(declared) != sorted(used) or len(set(declared)) != len(declared):
        problems.append("does not use each declared variable exactly once")
    return problems


class AllowlistTests(unittest.TestCase):
    def test_forms_are_the_documented_thirteen(self) -> None:
        self.assertEqual(
            FORMS,
            ("CHECK", "BOARDS", "BOARD", "ITEMS", "NEXT_ITEMS", "ITEM", "SUBITEMS", "UPDATES",
             "ASSETS", "CHANGE", "CREATE", "CREATE_NAME", "POST_UPDATE"),
        )
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        self.assertEqual(WRITES, FORMS[-4:])
        self.assertEqual(READS, FORMS[:-4])
        self.assertEqual(tuple(WRITE_FIELDS), WRITES)
        for form in READS:
            self.assertTrue(QUERIES[form].startswith("query Brane"), form)
        for form, field in WRITE_FIELDS.items():
            self.assertTrue(QUERIES[form].startswith("mutation Brane"), form)
            self.assertIn(" { " + field + "(", QUERIES[form])
            self.assertTrue(QUERIES[form].endswith(") { id } }"), form)
        self.assertEqual(TAIL, ("--json", "BODY", API))
        with self.assertRaises(AssertionError):
            classify((*PREFIX, *TAIL))

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?),\s+in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(FORMS), path.name)

    def test_prefix_and_tail_are_stated_identically(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(lists, [list(PREFIX), list(TAIL)])
        lists = [block for block in json_blocks(COMMANDS_MD) if isinstance(block, list)]
        self.assertEqual(lists, [list(PREFIX)])
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("`" + " ".join(PREFIX[1:]) + "`", agents)
        self.assertIn("the version header is one argument", agents)
        self.assertIn("Then come exactly `--json`, one body and the URL `" + API + "`", agents)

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
        self.assertEqual([type(block) for block in json_blocks(SKILL_MD)], [list, list, dict])
        self.assertEqual(
            sh_lines(AGENTS_MD),
            [
                'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest '
                "discover -s tests -t .",
                '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
            ],
        )


class QueryTextTests(unittest.TestCase):
    def test_query_texts_are_plain_named_single_operations(self) -> None:
        names = set()
        for form, query in QUERIES.items():
            self.assertEqual(lint(query), [], form)
            names.add(query.split()[1].split("(")[0])
            # The declared variables are exactly the documented ones, in order, with their types.
            self.assertEqual(definitions(query), VARIABLE_TYPES[form], form)
            self.assertEqual(list(definitions(query)), list(VARIABLES[form]), form)
            # Every user value is a variable: the text holds no string, ID or text literal.
            literals = re.findall(r":\s*([^$\s,)][^,)]*)", re.sub(r"^[^(]*\([^)]*\)", "", query))
            self.assertLessEqual(set(literals), {"25", "active", "true", "false"}, form)
        self.assertEqual(len(names), len(QUERIES))

    def test_literals_are_the_fixed_limits(self) -> None:
        for form in ("BOARDS", "ITEMS", "NEXT_ITEMS", "UPDATES"):
            self.assertEqual(re.findall(r"limit: (\d+)", QUERIES[form]), ["25"], form)
        for form in ("BOARD", "ITEM", "SUBITEMS", "ASSETS", "CHECK"):
            self.assertNotIn("limit:", QUERIES[form], form)
        self.assertIn("state: active", QUERIES["BOARDS"])
        self.assertIn("exclude_nonactive: true", QUERIES["ITEM"])
        for form in ("CHANGE", "CREATE"):
            self.assertEqual(QUERIES[form].count("create_labels_if_missing: false"), 1, form)
        self.assertNotIn("create_labels_if_missing", QUERIES["CREATE_NAME"])
        self.assertNotIn("true", " ".join(QUERIES[form] for form in WRITES))
        for form in READS:
            words = set(re.findall(r"[A-Za-z_]+", QUERIES[form]))
            allowed = {"value"} if form in {"CHECK", "ITEM"} else set()
            self.assertEqual(words & _FIELDS_NEVER_READ, allowed, form)
            self.assertNotIn("hierarchy_types", words, form)
        self.assertIn("text_body", QUERIES["UPDATES"])
        self.assertIn("file_extension file_size created_at", QUERIES["ASSETS"])

    def test_lint_catches_what_exact_matching_refuses(self) -> None:
        check = QUERIES["CHECK"]
        bad = (
            check.replace("{ me {", "{ who: me {"),
            check.replace("me { id", "me { ...UserFields id"),
            check.replace("me { id", "me @include(if: true) { id"),
            check.replace("{ me {", "{ __schema { types { name } } me {"),
            check + " query BraneOther { me { id } }",
            "{ me { id } }",
            check.replace("query BraneCheck", "query"),
            check.replace("id name } }", "id name # note\n } }"),
            QUERIES["ITEM"].replace("$item", "\"123\"", 1),
            QUERIES["BOARDS"].replace("($page: Int!)", "($page: Int!, $limit: Int!)"),
            "subscription BraneWatch { me { id } }",
        )
        for query in bad:
            self.assertNotEqual(lint(query), [], query)


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_documents(self) -> None:
        (documents,) = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(list(documents), list(FORMS))
        # Compare the compact text, so that key order and true/1 differences count.
        for form in FORMS:
            self.assertEqual(compact(documents[form]), compact(BODIES[form]), form)
            self.assertEqual(compact(documents[form]), body(form), form)

    def test_documented_bodies_are_compact_and_classified(self) -> None:
        for form in FORMS:
            text = body(form)
            self.assertLessEqual(len(text.encode("utf-8")), MAX_BODY_BYTES, form)
            self.assertTrue(text.startswith('{"query":"' + QUERIES[form] + '"'), form)
            self.assertEqual(classify(request(form)), form)

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed documents")
        for word in _NOT_ALLOWED:
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_change_steps_keep_their_order(self) -> None:
        # The review comes before the agreement, the agreement before the checks, and the
        # checks right before the one change; an unclear outcome is checked by reading only.
        steps = normalized(section(read_text(SKILL_MD), "## Changes"))
        order = (
            "Change only when the user asks for that change in this conversation",
            "The update body is `<p>`",
            "Read BOARD, and for CHANGE and POST_UPDATE also ITEM, and show the user",
            "For POST_UPDATE, also read UPDATES page 1 in the same Run and show the baseline",
            "Wait for the user's explicit agreement to that exact target and change.",
            "If anything changes, show it again.",
            "Right before the change, in the same Run, run CHECK first.",
            "Then run BOARD, and stop unless",
            "For CHANGE and POST_UPDATE then run ITEM",
            "For POST_UPDATE, the baseline is the one that the review stated",
            "If this change repeats one whose outcome was unknown",
            "Send exactly one CHANGE, CREATE, CREATE_NAME or POST_UPDATE",
            "**Success.**",
            "**Refused.**",
            "**Unknown outcome.**",
            "You cannot undo a change.",
        )
        positions = [steps.find(step) for step in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))
        # An update's baseline is read in the review, before the agreement: a turn that fails
        # right after the change leaves no reply, and a newest update read after the agreement
        # may be the one the change posted. So the reads right before the change take none.
        checks = steps[steps.find("Right before the change"):steps.find("Send exactly one")]
        self.assertNotIn("run UPDATES", checks)
        numbers = re.findall(r"(?m)^([0-9]+)\. ", section(read_text(SKILL_MD), "## Changes"))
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
            ["Check the token", "List boards", "Read a board", "List items",
             "Read the next items", "Read an item", "Read subitems", "Read updates", "List files",
             "Change values", "Create an item with values", "Create an item with a name only",
             "Post an update", "Check an unclear change"],
        )
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["CHECK", "BOARDS", "BOARDS", "BOARD", "BOARD", "ITEMS", "NEXT_ITEMS", "NEXT_ITEMS",
             "ITEM", "ITEM", "SUBITEMS", "UPDATES", "UPDATES", "ASSETS", "CHANGE", "CHANGE",
             "CHANGE", "CREATE", "CREATE", "CREATE_NAME", "CREATE_NAME", "POST_UPDATE",
             "POST_UPDATE"],
        )
        # Each form is documented once with its placeholders, in the reference's order.
        placeholders = [arguments for arguments in requests if arguments[0] == "CURL"]
        self.assertEqual(placeholders, [list(request(form)) for form in FORMS])
        # Every filled-in example uses the setup message's paths.
        for arguments in requests:
            if arguments[0] != "CURL":
                self.assertEqual(arguments[0], "/usr/bin/curl")
                self.assertEqual(arguments[15], "/Users/alice/.config/brane-monday/monday.curl")
        variables = [json.loads(arguments[-2])["variables"] for arguments in requests]
        self.assertEqual(variables[2], {"page": 2})
        self.assertEqual(variables[12], {"item": ["2345678901"], "page": 2})
        self.assertNotEqual(variables[7]["cursor"], "CURSOR")

    def test_filled_in_changes_follow_the_rules(self) -> None:
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        changes = [json.loads(arguments[-2])["variables"] for arguments in requests
                   if classify(arguments) in WRITES and arguments[0] != "CURL"]
        self.assertEqual(len(changes), 5)
        status, rename, create, create_name, update = changes
        for variables, is_create in ((status, False), (rename, False), (create, True)):
            check_values(variables["values"], create=is_create)
        self.assertEqual(json.loads(status["values"]),
                         {"status": {"index": 1}, "date4": {"date": "2026-10-15"}})
        self.assertEqual(json.loads(rename["values"]),
                         {"name": "Launch checklist v2", "numbers": "42.5", "checkbox": None})
        self.assertNotIn("name", json.loads(create["values"]))
        self.assertEqual(set(create_name), {"board", "group", "name"})
        check_update_body(update["body"])
        self.assertIn("&amp;", update["body"])
        self.assertIn("<br>", update["body"])
        self.assertIn("&quot;", update["body"])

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
        self.assertEqual(classify((curl, *arguments)), "ITEM")


if __name__ == "__main__":
    unittest.main()
