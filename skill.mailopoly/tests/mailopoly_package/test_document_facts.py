"""Facts the documents state, checked against the scripts: fences, exits, error extras, data keys,
limits, the refusal tables, the schema subset, hosts and the fixed texts (design 6, 8.3, 9, 15.4)."""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

from mailopoly_harness import fakes_net as N
from mailopoly_harness.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    D3_STATEMENTS,
    ENDPOINTS,
    ERROR_EXTRAS,
    README_MD,
    RESIDUAL_RISK,
    SAFETY_MD,
    SCRIPT_FILES,
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    DraftTestCase,
    fenced_blocks,
    fences,
    json_blocks,
    load,
    normalized,
    prose,
    read_text,
    requests_in,
    section,
)
from mailopoly_package.test_package import BUDGETS

FENCE_TAGS = {
    README_MD: {"text", "sh"},
    SETUP_MD: {"sh"},
    SKILL_MD: {"json", "text"},
    COMMANDS_MD: {"json", "text"},
    SAFETY_MD: set(),
    AGENTS_MD: {"sh"},
}
# SKILL.md's sentence for each exit code (design 6.6); a new code for an exit fails the exit test
# until its sentence has been reviewed.
SKILL_EXIT_SENTENCES = {
    "1": "Exit code 1 means Mailopoly sent something the scripts do not accept, broke the protocol,"
    " or the script failed: stop and report it.",
    "2": "Exit code 2 means the command was refused locally, or the tool or sign-in changed: fix it"
    " only within the forms; after `stale` or `confirm_mismatch`, review again; after"
    " `catalog_changed`, tell the user.",
    "3": "Exit code 3 means a local file, the user's activation or a draft precondition needs the"
    " user: they act in their own terminal ([setup.md](setup.md)); after `review_missing`,"
    " `review_expired` or `review_same_turn`, review again in a new turn.",
    "4": "Exit code 4 means Mailopoly refused the credential or the access, its metadata moved, or a"
    " reply held this sign-in's credential: stop and explain the code.",
    "5": "Exit code 5 means a draft may have been saved: never repeat it.",
    "6": "Exit code 6 means there is no such tool now: check the name against `tools`.",
    "7": "Exit code 7 means a Mailopoly rate limit or the skill's own draft limits: stop every"
    " Mailopoly command for this request and tell the user.",
    "8": "On exit code 8, try once more only if the user agrees; for `tls_failed` and"
    " `address_refused`, stop.",
    "9": "Exit code 9 means a read got a protocol error or an unusable result: stop and report it.",
    "10": "Exit code 10 means the draft never left this computer.",
    "11": "Exit code 11 means an unresolved draft blocks every tool call.",
}
SKILL_EXIT_EXTRAS = (
    "`token_too_short` means Mailopoly's token lives too short for one command: tell the user.",
    "After `token_rejected`, run once more only if the user agrees.",
    "After `credential_reflected`, tell the user to revoke the connection in Mailopoly and sign in"
    " again; for a draft, say what `receipt_state` means.",
)
PROVIDERS = "Google (Gemini), Atlas Cloud, Fireworks AI, Anthropic (Claude), OpenAI and xAI (Grok)"
# design 11.3, 10.3 and 11.9.
DISCLOSURE = (
    "This saves one draft through Mailopoly's own tool; this skill never sends it. Mailopoly"
    " stores the draft and processes it with its AI providers. Mailopoly decides where the draft"
    " appears, in Mailopoly or in the mailbox's own Drafts folder, and whether a reply draft gets"
    " recipients or quoted text from the original message. Check the draft in Mailopoly and send"
    " it yourself if you want to. The check before the draft is not a lock: Mailopoly's tool can"
    " change in between."
)
COVERAGE = (
    "One tool result as Mailopoly returned it now, scrubbed and cut to fit; not a complete mailbox,"
    " and absence here is not absence in Mailopoly. Summaries, amounts, dates, priorities and"
    " suggested replies are Mailopoly's own AI output, not the mail itself."
)
HOW_TO_CHECK = (
    "This skill makes no tool call while a draft is unresolved, so it cannot look for the draft"
    " itself. In Mailopoly, and in the mailbox's own Drafts folder, look for a draft saved around"
    " the receipt's created time (UTC). Then the user runs resolve in their own terminal with saved"
    " or not_saved. A draft that is there does not show who saved it, and one that is missing may"
    " still appear later."
)
READ_NOTE = (
    "A read may have run in Mailopoly without its result reaching the Agent. Reads are never"
    " blocked or resolved; if it matters, look in Mailopoly for an effect the tool may have had."
)
R1_LABELS = {"sending": "sending", "deleting": "deleting"}
R1_LABELS["mail state"] = "hiding, archiving and other mail state"
R1_LABELS.update({k: k for k in ("mailbox management", "agent registration", "payments")})
R1_LABELS["scripts and wake behaviour"] = "scripts and wake behaviour"
R4_LABELS = ("scripts and wake", "agent registration", "sending", "payments", "mailbox management")
BARE_REASONS = ("read_verb", "read_only_hint", "draft_rule", "annotation_conflict")
BARE_REASONS += ("hidden_characters", "non_latin_text", "descriptor_invalid", "bad_name")
BARE_REASONS += ("descriptor_too_large", "title_too_long", "description_too_long")
BARE_REASONS += ("input_schema_missing", "task_required")
SCHEMA_REASONS = ("schema_too_large", "schema_too_deep", "schema_ref", "schema_recursive")
SCHEMA_REASONS += ("schema_unsupported",)


def items(text):
    """The top-level "- " items of the first list in text, normalized, wording unchanged."""
    found = []
    for line in text.splitlines():
        if line.startswith("- "):
            found.append(line[2:])
        elif found and line.startswith("  ") and line.strip():
            found[-1] += " " + line.strip()
        elif found and not line.strip():
            break
    return [normalized(item) for item in found]


def word_lists(heading):
    """{label: [words]} of every "- LABEL: `w`, ..." item of the first list under a heading."""
    found = {}
    for item in items(section(read_text(COMMANDS_MD), heading)):
        label, separator, rest = item.partition(": ")
        assert separator, item
        found[label] = re.findall(r"`([^`]+)`", rest)
    return found


def text_table(heading):
    """The lines of the one text block under a heading, each split into words."""
    (block,) = fenced_blocks(section(read_text(COMMANDS_MD), heading), "text")
    return tuple(tuple(line.split()) for line in block.splitlines() if line.strip())


def exit_rows():
    table = section(read_text(COMMANDS_MD), "## Exit codes and failures")
    return {
        line.split("|")[1].strip(): line.split("|")[2]
        for line in table.splitlines()
        if line.startswith("| ") and not line.startswith("| Exit")
    }


def documented_extras():
    """{code: extras} from the bullets of commands.md's Output section: the field names before
    the colon, without parentheses, value lists (from ...) and rule names (for rule ...)."""
    found = {}
    for item in items(section(read_text(COMMANDS_MD), "## Output")):
        fields, separator, codes = item.partition(": ")
        assert separator, item
        fields = re.split(r", from | for rule ", re.sub(r"\([^()]*\)", "", fields))[0]
        for code in re.findall(r"`([a-z_]+)`", codes):
            found.setdefault(code, set()).update(re.findall(r"`([a-z_]+)`", fields))
    return found


def _keys(node, assigned):
    if isinstance(node, ast.Dict):
        return {key.value for key in node.keys if isinstance(key, ast.Constant)}
    if isinstance(node, ast.IfExp):
        return _keys(node.body, assigned) | _keys(node.orelse, assigned)
    if isinstance(node, ast.DictComp) and isinstance(node.generators[0].iter, ast.Tuple):
        return {element.value for element in node.generators[0].iter.elts}
    if isinstance(node, ast.Name) and node.id in assigned:
        return assigned[node.id]
    return {"<dynamic>"}


def script_extras():
    """{code: extras} of every Failure, Fault or Refused the scripts raise with a fixed code."""
    found = {}
    for name in SCRIPT_FILES:
        tree = ast.parse((SKILL_DIR / name).read_text(encoding="ascii"))
        scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        for scope in scopes:
            assigned = {
                node.targets[0].id: _keys(node.value, {})
                for node in ast.walk(scope)
                if isinstance(node, ast.Assign)
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, (ast.Dict, ast.DictComp))
            }
            for node in ast.walk(scope):
                callee = getattr(node, "func", None)
                callee = getattr(callee, "id", None) or getattr(callee, "attr", None)
                if callee not in ("Failure", "Fault", "Refused") or not node.args:
                    continue
                if not isinstance(node.args[0], ast.Constant):
                    continue
                keys = set()
                for keyword in node.keywords:
                    added = {keyword.arg} if keyword.arg else _keys(keyword.value, assigned)
                    keys |= added
                found.setdefault(node.args[0].value, set()).update(keys - {"sent", "data"})
    return found


def documented_data_keys():
    """Each command's top-level data keys, from the "Output `data`:" sentence of its section in
    commands.md, without the nested keys in parentheses."""
    keys = {}
    for part in read_text(COMMANDS_MD).split("\n## ")[1:]:
        words = [json.loads(block)["arguments"][5] for block in fenced_blocks(part, "json")]
        match = re.search(r"Output `data`: (.*?)\.(?:\s|$)", normalized(prose(part)))
        if match is None:
            continue
        body, previous = match.group(1), None
        while body != previous:
            body, previous = re.sub(r"\([^()]*\)", "", body), body
        for word in words:
            keys[word] = set(re.findall(r"`([a-z0-9_]+)`", body))
    return keys


def nested_keys(command, key):
    """The keys named inside the parentheses after `key` in a command's Output sentence."""
    part = [p for p in read_text(COMMANDS_MD).split("\n## ") if '"' + command + '"' in p][0]
    text = normalized(prose(part))
    start = text.index("`" + key + "` (") + len(key) + 4
    depth, end = 1, start
    while depth:
        depth += {"(": 1, ")": -1}.get(text[end], 0)
        end += 1
    inner = text[start : end - 1]
    while "(" in inner:
        inner = re.sub(r"\([^()]*\)", "", inner)
    return set(re.findall(r"`([a-z0-9_]+)`", inner))


class FenceTests(unittest.TestCase):
    def test_every_fence_has_a_tag_the_checks_read(self):
        for path, allowed in FENCE_TAGS.items():
            tags = [tag for tag, _ in fences(read_text(path))]
            self.assertLessEqual(set(tags), allowed, path.name)
            self.assertEqual(
                sum(len(fenced_blocks(read_text(path), tag)) for tag in allowed), len(tags)
            )

    def test_the_fence_reader_refuses_an_open_fence(self):
        for text in ("```sh\nx\n", "````text\nx\n```\n"):
            with self.assertRaises(ValueError):
                fences(text)
        self.assertEqual(
            fences("````text\n```\nmailopoly text\n```\n````\n"),
            [("text", "```\nmailopoly text\n```\n")],
        )

    def test_every_json_block_in_commands_md_is_a_request(self):
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))
        self.assertEqual(len(requests_in(COMMANDS_MD)), 8)


class ExitCodeTests(unittest.TestCase):
    def test_exit_code_table_matches_the_scripts(self):
        rows, expected, errors = exit_rows(), {}, load("read").ERRORS
        for code, (exit_code, _) in errors.items():
            expected.setdefault(str(exit_code), set()).add(code)
        numeric = {key for key in rows if key.isdigit()}
        self.assertEqual(numeric, set(expected) | {"0"})
        for key in numeric - {"0"}:
            self.assertEqual(set(re.findall(r"`([a-z_]+)`", rows[key])), expected[key], key)
        self.assertEqual(set(expected), {str(number) for number in range(1, 12)})
        self.assertTrue(any("`env:`" in key for key in rows))
        self.assertTrue(any("`xcrun:`" in key and "`xcode-select:`" in key for key in rows))
        self.assertIn("deadline exceeded", rows)
        for name in ("review", "draft"):
            self.assertEqual(load(name).READ.ERRORS, errors, name)

    def test_skill_md_names_exit_codes_as_the_scripts_do(self):
        errors, text = load("read").ERRORS, normalized(read_text(SKILL_MD))
        for exit_code, sentence in SKILL_EXIT_SENTENCES.items():
            self.assertIn(sentence, text)
            for code in re.findall(r"`([a-z_]+)`", sentence):
                if code != "tools":
                    self.assertEqual(str(errors[code][0]), exit_code, code)
        for sentence in SKILL_EXIT_EXTRAS:
            self.assertIn(sentence, text)
        for code, exit_code in (("token_too_short", 1), ("token_rejected", 4)):
            self.assertEqual(errors[code][0], exit_code)
        self.assertEqual(errors["credential_reflected"][0], 4)
        mentioned = set(re.findall(r"[Ee]xit codes? ([0-9]+)", text))
        self.assertEqual(mentioned, set(SKILL_EXIT_SENTENCES))
        self.assertEqual({str(number) for number, _ in errors.values()}, set(SKILL_EXIT_SENTENCES))
        results = section(read_text(SKILL_MD), "## Drafts")
        for code in ("not_sent", "outcome_unknown", "accepted_unverified", "calls_blocked"):
            self.assertIn("`" + code + "`", results)


class ErrorExtrasTests(unittest.TestCase):
    def test_documented_extras_are_the_ones_the_tests_allow(self):
        self.assertEqual(documented_extras(), ERROR_EXTRAS)
        self.assertLessEqual(set(ERROR_EXTRAS), set(load("read").ERRORS))
        self.assertIn(
            "After a read's `tools/call` may have left, every error of that read also carries"
            " `note`.",
            normalized(read_text(COMMANDS_MD)),
        )
        self.assertIn("credential_reflected", ERROR_EXTRAS)
        self.assertNotIn("token_too_short", ERROR_EXTRAS)

    def test_the_scripts_add_only_documented_extras(self):
        found = script_extras()
        errors = load("read").ERRORS
        for code, keys in found.items():
            if keys:
                self.assertIn(code, errors, code)
            self.assertNotIn("<dynamic>", keys, code)
            self.assertLessEqual(keys, ERROR_EXTRAS.get(code, set()), code)
        for code in ("bad_arguments", "credential_reflected", "outcome_unknown", "tool_refused"):
            self.assertTrue(found.get(code), code)


class DataKeyTests(DraftTestCase):
    """Every command prints exactly the top-level data keys commands.md lists for it."""

    def test_every_command_prints_its_documented_data_keys(self):
        documented, found = documented_data_keys(), {}
        self.assertEqual(
            set(documented),
            {"check", "tools", "describe", "read", "review"}
            | {
                "draft",
                "receipts",
                "reconcile",
            },
        )

        def session():
            return (*N.session_steps(), N.deleted())

        found["check"] = [self.run_read(["check"], allowed=())[1]["data"]]
        found["tools"] = [self.run_read(["tools"], *session())[1]["data"]]
        describe = ["describe", "--tool=save_draft"]
        found["describe"] = [self.run_read(describe, *session())[1]["data"]]
        self.activate("search_emails", "read", ("query",))
        argv = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
        structured = N.tool_result(text="{}", structured={"emails": [], "next_cursor": None})
        reads = []
        for result in (structured, N.tool_result(text="plain answer")):
            steps = (*N.session_steps(), N.call_reply(result, 3), N.deleted())
            reads.append(self.run_read(argv, *steps)[1]["data"])
        found["read"] = reads
        args = '--args={"body":"Hello there","subject":"Hi"}'
        review = self.run_review(["review", "--tool=save_draft", args], *session())[1]["data"]
        found["review"] = [review]
        saved = N.tool_result(text="{}", structured={"draft_id": "d-1", "status": "saved"})
        steps = (*N.session_steps(), N.call_reply(saved, 3), N.deleted())
        draft = self.run_draft(review["draft_tail"], *steps)[1]["data"]
        found["draft"] = [draft]
        lost = (*N.session_steps(), N.Phase("read", OSError("reset")), N.deleted())
        failed = self.run_read(argv, *lost, allowed=self.allow("token", "notes"))[1]
        self.assertEqual(failed["error"]["code"], "reply_lost")
        found["receipts"] = [self.run_script("review", ["receipts"], allowed=())[1]["data"]]
        found["reconcile"] = [
            self.run_script("review", ["reconcile", "--receipt=" + ident], *session(), allowed=())[
                1
            ]["data"]
            for ident in (draft["receipt"], failed["error"]["note"])
        ]
        self.assertEqual(set(found), set(documented))
        alternatives = {"read": ({"text"}, {"result"}), "reconcile": ({"note"}, {"receipt"})}
        for command, runs in found.items():
            for index, data in enumerate(runs):
                left_out = alternatives.get(command, (set(), set()))[index]
                self.assertEqual(set(data), documented[command] - left_out, (command, index))
        self.check_nested(found)

    def check_nested(self, found):
        tools = found["tools"][0]
        for key in ("token", "catalog"):
            self.assertEqual(set(tools[key]), nested_keys("tools", key), key)
        self.assertEqual(set(found["read"][0]["session"]), nested_keys("read", "session"))
        rows = normalized(prose(section(read_text(COMMANDS_MD), "## 2. List the tools")))
        (listed,) = re.findall(r"Each row, in Mailopoly's order: (.*?)\. ", rows)
        listed = re.sub(r"\([^()]*\)", "", listed)
        self.assertEqual(set(tools["rows"][0]), set(re.findall(r"`([a-z_]+)`", listed)))
        receipts = found["receipts"][0]
        self.assertEqual(set(receipts["rows"][0]), nested_keys("receipts", "rows"))
        self.assertEqual(
            set(receipts["uncertain_reads"][0]), nested_keys("receipts", "uncertain_reads")
        )
        reply = found["draft"][0]["reply"]
        self.assertEqual(set(reply) | {"text"}, nested_keys("draft", "reply"))
        self.assertEqual(found["reconcile"][1]["how_to_check"], READ_NOTE)
        self.assertEqual(found["reconcile"][0]["how_to_check"], HOW_TO_CHECK)


class LimitTests(unittest.TestCase):
    def test_documented_limits_are_the_script_constants(self):
        read, review, draft = load("read"), load("review"), load("draft")
        m, wire, store, schemas = read.MODEL, read.WIRE, read.STORE, read.SCHEMAS
        signin = read.module(read.SIGNIN_SPEC)
        hooks = {"clock": lambda: 0.0, "cwd": "/"}
        requests = {
            word: read._Context(read.READ_PROGRAM, word, None, 0, hooks).max_requests
            for word in ("read", "reconcile", "sign-in")
        }
        (tool,) = re.findall(r"\{1,([0-9]+)\}", m.SHAPES["tool"])
        reads, drafts = m.ARGS_LIMITS["read"], m.ARGS_LIMITS["draft"]
        expected = {
            COMMANDS_MD: (
                f"the scripts print less than {read.STDOUT_BUDGET:,}",
                f"A script aims to stop after {read.COMMAND_DEADLINE} seconds, starts no request"
                f" with less than {wire.MIN_REQUEST} seconds left and no tool call with less than"
                f" {wire.MIN_CALL}, and makes at most {requests['read']} requests"
                f" ({requests['reconcile']} for `reconcile`).",
                f"TOOL: 1 to {tool} letters, digits, `_`, `.` and `-`.",
                f"at most {reads[0]:,} bytes, nesting depth {reads[1]} and {reads[2]} items per"
                f" array for `read`; at most {drafts[0]:,} bytes, depth {drafts[1]} and {drafts[2]}"
                " items per array for `review` and `draft`.",
                f"Integers lie within plus or minus {m.MAX_INTEGER:,}.",
                f"at most {m.MAX_READ_STRING:,} characters each",
                f"All strings of a draft together hold at most {m.MAX_DRAFT_TEXT:,} characters.",
                f"the arguments hold at most {m.MAX_DRAFT_ESCAPED:,} bytes (`length`)",
                f"`title` and `preview`, cut at {read.TITLE_CAP} and {read.PREVIEW_CAP} printed",
                f"`description` cut at {read.DESCRIPTION_CAP:,} printed characters",
                f"strings cut at {read.SCHEMA_CAP} printed characters",
                f"cut at {m.FIRST_CAP:,} printed characters, and lower caps of {m.CAPS[1]:,},"
                f" {m.CAPS[2]:,}, {m.CAPS[3]} and {m.CAPS[4]} apply",
                f"of 1 to {m.MAX_ID} characters of `A-Za-z0-9._~:@+=/-`",
                f"the newest {store.MAX_NOTES} are kept",
                f"for {review.REVIEW_SECONDS // 60} minutes, at most {store.MAX_REVIEWS} open at"
                " once.",
                f"the daily cap of {draft.DAILY_CAP} drafts a day",
                f"at least {draft.MIN_LOCAL} seconds left.",
                f"at least {draft.MIN_DISPATCH} seconds left.",
                f"{draft.DEFAULT_PAUSE} seconds when Mailopoly names none, at most a day.",
                f"`rows` (the newest {review.MAX_RECEIPTS},",
                f"`uncertain_reads` (the newest {review.MAX_NOTES} notes,",
                f"at most {wire.MAX_PAGES} pages, {wire.MAX_TOOLS} tools,"
                f" {wire.CAP_PAGES // 2**20} MiB",
                f"{wire.CAP_MEDIUM // 1024} KiB for `initialize`, {wire.CAP_PAGES // 2**20} MiB for"
                f" the catalog, {wire.CAP_CALL // 2**20} MiB for a `tools/call`,"
                f" {wire.CAP_ERROR // 1024} KiB for an error.",
                f"outlives the command's deadline by {read.USE_MARGIN} seconds",
                f"The call phase lasts at most {wire.CALL_PHASE} seconds and ends"
                f" {wire.CALL_MARGIN} seconds before the deadline",
                f"id 1: {wire.OFFERED} offered; {wire.ACCEPTED[0]} or {wire.ACCEPTED[1]} accepted",
                f"A schema is at most {schemas.MAX_BYTES:,} bytes, {schemas.MAX_DEPTH} levels,"
                f" {schemas.MAX_NODES:,} nodes, {schemas.MAX_DEFS} definitions,"
                f" {schemas.MAX_PROPERTIES} properties per object, {schemas.MAX_ENUM} `enum`"
                f" members, {schemas.MAX_REQUIRED} `required` names and {schemas.MAX_BRANCHES}"
                " branches per `allOf`, `anyOf` or `oneOf`",
                f"no chain of more than {schemas.MAX_CHAIN}",
                f"Validation stops after {schemas.MAX_STEPS:,} steps",
                f"any {m.WINDOW}-character piece of each, or for the whole of one shorter than"
                f" {m.WINDOW} characters, and one shorter than {m.MIN_SECRET} characters is not",
                "`receipts`, at most 10 receipt IDs",
            ),
            SKILL_MD: (
                f"at most {reads[0]:,} bytes for a read and {drafts[0]:,} for a draft",
                f"Draft text is at most {m.MAX_DRAFT_TEXT:,} characters in all",
                f"six of the request's {m.MAX_DRAFT_ESCAPED:,} bytes",
                f"A review expires after {review.REVIEW_SECONDS // 60} minutes.",
            ),
            README_MD: (
                f"records the review for {review.REVIEW_SECONDS // 60} minutes",
                f"Drafts are limited to {draft.DAILY_CAP} a day",
                f"They aim to stop after {read.COMMAND_DEADLINE} seconds",
                f"runs longer than {m.MAX_RUN:,} characters",
                f"binds a listener to `{signin.LOOPBACK}` port {signin.PORT}",
                f"`{wire.REDIRECT}`",
                f"up to {read.STDOUT_BUDGET // 1024} KiB of JSON per command",
                f"(about {read.COMMAND_DEADLINE + read.USE_MARGIN} seconds)",
            ),
            SETUP_MD: (
                f"up to {signin.SHOWN:,} characters (a longer one is marked as cut)",
                f"binds a listener to `{signin.LOOPBACK}` port {signin.PORT}",
                f"It waits up to {signin.WAIT_SECONDS // 60} minutes",
                f"`{wire.REDIRECT}`",
            ),
            SAFETY_MD: (
                f"at most {requests['read']} requests",
                f"a daily cap of {draft.DAILY_CAP} drafts",
                f"runs longer than {m.MAX_RUN:,} characters",
                "on seven fixed routes",
            ),
            AGENTS_MD: (
                f"at most {requests['read']} requests per command ({requests['reconcile']} for"
                f" `reconcile`, {requests['sign-in']} for `sign-in`)",
                f"({schemas.MAX_STEPS:,} steps)",
                f"outlives the command's deadline by {read.USE_MARGIN} seconds",
                f"at most {store.MAX_FILE // 1024} KiB",
                "on seven fixed routes",
            ),
        }
        for path, phrases in expected.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, path.name)
        self.assertEqual(len(wire.ROUTES), 7)
        self.assertEqual((review.DAILY_CAP, draft.MAX_PAUSE, m.MAX_INTEGER), (20, 86400, 2**53 - 1))
        self.assertEqual(wire.REDIRECT, f"http://{signin.LOOPBACK}:{signin.PORT}/callback")
        waiting = f"Waiting up to {signin.WAIT_SECONDS // 60} minutes"
        self.assertIn(waiting, (SKILL_DIR / "mailopoly_signin.py").read_text(encoding="ascii"))
        self.assertEqual(m.SHAPES["expect"], "d-[0-9a-f]{32}")
        self.assertEqual(
            (m.SHAPES["confirm"], m.SHAPES["receipt"]), ("[A-Z2-7]{10}", "[0-9a-f]{16}")
        )
        values = normalized(section(read_text(COMMANDS_MD), "## Values"))
        for phrase in ("STAMP: `d-` and 32 lowercase hex digits", "CODE: 10 characters of `A-Z`"):
            self.assertIn(phrase, values)
        self.assertIn("RECEIPT_ID: 16 lowercase hex digits.", values)

    def test_agents_md_states_each_scripts_line_budget(self):
        text, found = normalized(read_text(AGENTS_MD)), {}
        for match in re.finditer(r"((?:`mailopoly_[a-z]+\.py`(?: and )?)+) ([0-9]+)", text):
            for name in re.findall(r"`(mailopoly_[a-z]+\.py)`", match.group(1)):
                found[name] = int(match.group(2))
        self.assertEqual(found, BUDGETS)

    def test_the_documented_value_rules_are_the_model_rules(self):
        model_source = (SKILL_DIR / "mailopoly_model.py").read_text(encoding="ascii")
        read_source = (SKILL_DIR / "mailopoly_read.py").read_text(encoding="ascii")
        rules = set(re.findall(r'Broken\("([a-z_]+)"\)', model_source))
        rules |= set(re.findall(r'rule="([a-z_]+)"', read_source))
        rules |= set(re.findall(r'"rule": "([a-z_]+)"', read_source))
        (listed,) = re.findall(r"`rule`: (.*?)\)", normalized(read_text(COMMANDS_MD)))
        self.assertEqual(set(re.findall(r"`([a-z_]+)`", listed)), rules)
        self.assertEqual(len(rules), 9)
        model = load("read").MODEL
        self.assertEqual(
            sorted(model.LOOK_ALIKE),
            sorted(
                ["LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"]
                + ["FULLWIDTH", "HALFWIDTH", "MATHEMATICAL"]
            ),
        )
        values = normalized(section(read_text(COMMANDS_MD), "## Values"))
        self.assertIn(
            "among Latin, Cyrillic, Greek, Armenian, Cherokee, Coptic and the fullwidth, halfwidth"
            " and mathematical forms (`mixed_scripts`)",
            values,
        )


class RefusalTableTests(unittest.TestCase):
    """commands.md states the refusal tables of mailopoly_admit.py in full (8.3)."""

    def setUp(self):
        self.admit = load("read").ADMIT

    def assertWords(self, words, constant, label):
        if isinstance(constant, (frozenset, set)):
            self.assertEqual(len(words), len(set(words)), label)
            self.assertEqual(sorted(words), sorted(constant), label)
        else:
            self.assertEqual(list(words), list(constant), label)

    def test_write_send_and_change_tables_are_the_constants(self):
        self.assertEqual(text_table("### WRITE"), self.admit.WRITE_LEMMAS)
        self.assertEqual(text_table("### SEND"), self.admit.SEND_LEMMAS)
        self.assertEqual(text_table("### CHANGE"), self.admit.CHANGE_LEMMAS)
        self.assertEqual(len(self.admit.WRITE_LEMMAS), 59)
        self.assertEqual(len(self.admit.SEND_LEMMAS), 17)

    def test_the_form_classes_and_grammar_words_are_the_constants(self):
        a, lists = self.admit, word_lists("### Form classes and the action grammar")
        expected = {"Base forms": a.BASE_EXTRAS, "Third-person forms": ("s", "es", "ies")}
        expected.update({"Ing forms": ("ing",), "Noun forms": a.NOUN_FORMS})
        expected.update({"Compound forms": a.COMPOUND_FORMS, "Noun-verbs": a.NOUN_VERBS})
        expected.update({"Verb markers": a.VERB_MARKERS, "Objects": a.DETERMINERS})
        expected.update({"Mail nouns": a.MAIL_NOUNS, "Negators": a.NEGATORS})
        expected.update({"Negation ends": a.NEGATION_ENDS, "Subjects": a.SUBJECTS})
        expected.update({"Auxiliaries": a.AUXILIARIES, "Modals": a.MODALS})
        expected.update({"Relative pronouns": a.RELATIVES, "State lemmas": a.STATE_LEMMAS})
        expected.update({"To-objects": a.TO_OBJECTS, "Adverbs": a.ADVERBS | {"ly"}})
        self.assertEqual(set(lists), set(expected) | {"Past forms"})
        self.assertEqual(lists["Adverbs"][-1], "ly")
        for label, constant in expected.items():
            self.assertWords(lists[label], constant, label)
        for form in lists["Past forms"]:
            self.assertEqual(a.CLASS_OF[form], a.PAST, form)
        for table, heading in ((a.WRITE, "WRITE"), (a.SEND, "SEND"), (a.CHANGE, "CHANGE")):
            self.assertEqual(self.classes(lists, text_table("### " + heading)), table, heading)

    def test_clause_stops_and_breaks_are_the_constants(self):
        a = self.admit
        text = normalized(section(read_text(COMMANDS_MD), "## Tool admission"))
        (stops,) = re.findall(r"line breaks and the stops (.*?) \(NFKC", text)
        found = [chr(int(code, 16)) for code in re.findall(r"U\+([0-9A-F]{4})", stops)]
        self.assertEqual("".join(found), a._STOPS)
        self.assertEqual(a._CLAUSE.pattern, "[.;:!?\r\n" + a._STOPS + "]+")
        (breaks,) = re.findall(r"Inside a clause each run of (.*?), is a BREAK", text)
        found = re.findall(r"`(.)`", breaks) + re.findall(r"U\+([0-9A-F]{4})", breaks)
        found = {chr(int(c, 16)) if len(c) == 4 else c for c in found}
        self.assertEqual(found, set(a._BREAKS.pattern[1:-2].replace("\\", "")))
        self.assertEqual(re.findall(r"` (-+) `", breaks), ["-", "--"])
        source = (SKILL_DIR / "mailopoly_admit.py").read_text(encoding="ascii")
        self.assertIn('.replace(" - ", ",").replace(" -- ", ",")', source)
        self.assertEqual(a.BREAK, ",")

    def classes(self, lists, lemmas):
        """The class and lemma of every form, by the rules commands.md states."""
        classes, lemma_of = {}, {}
        suffixes, ending = lists["Third-person forms"], lists["Ing forms"][0]
        for group in lemmas:
            for form in group:
                third = any(
                    form.endswith(s)
                    and (form[: -len(s)] in group or (s == "ies" and form[:-3] + "y" in group))
                    for s in suffixes
                )
                if form in lists["Noun forms"]:
                    kind = "noun"
                elif form in lists["Compound forms"]:
                    kind = "compound"
                elif form == group[0] or form in lists["Base forms"]:
                    kind = "base"
                elif form.endswith(ending):
                    kind = "ing"
                else:
                    kind = "third" if third else "past"
                classes[form], lemma_of[form] = kind, group[0]
        return classes, lemma_of

    def test_every_rule_list_is_the_constant(self):
        a, lists = self.admit, word_lists("### The rules")
        expected = {"R0 read verbs": a.READ_VERBS, "R0 draft verbs": a.DRAFT_VERBS}
        expected.update({"R1 " + label: a.R1[key].split() for label, key in R1_LABELS.items()})
        expected.update({"R3 words": a.SCRIPT_WORDS, "R5": a.R5})
        expected.update({"R4 " + label: a.R4[label] for label in R4_LABELS})
        expected.update({"R7 lemmas": a.R7_LEMMAS, "R7 read states": a.READ_STATES})
        expected.update(
            {"R9 action prefixes": a.ACTION_PREFIXES, "R9 filter names": a.FILTER_NAMES}
        )
        expected.update({"R9 filter endings": a.FILTER_ENDS, "R9 folders": a.FOLDERS})
        expected.update({"R10 red flags": a.RED_FLAGS, "Reply context words": a.REPLY_CONTEXT})
        expected["Reply anchors"] = a.REPLY_ANCHORS
        self.assertEqual(set(a.R1), set(R1_LABELS.values()))
        self.assertEqual(set(a.R4), set(R4_LABELS))
        self.assertEqual(set(lists), set(expected))
        for label, constant in expected.items():
            self.assertWords(lists[label], constant, label)

    def test_the_rules_name_their_reasons_and_word_sets(self):
        text = normalized(section(read_text(COMMANDS_MD), "## Tool admission"))
        source = (SKILL_DIR / "mailopoly_admit.py").read_text(encoding="ascii")
        for reason in BARE_REASONS:
            self.assertIn("`" + reason + "`", text, reason)
            self.assertIn('"' + reason + '"', source, reason)
        schema_source = (SKILL_DIR / "mailopoly_schema.py").read_text(encoding="ascii")
        for reason in SCHEMA_REASONS:
            self.assertIn("`" + reason + "`", normalized(read_text(COMMANDS_MD)), reason)
            self.assertIn('"' + reason, schema_source, reason)
        a = self.admit
        self.assertIn(
            "a form of `mark`, `unmark`, `flag` or `unflag` followed by a read state", text
        )
        self.assertEqual(a.READ_STATE_LEMMAS, ("mark", "unmark", "flag", "unflag"))
        self.assertIn("right after `and`, `or` or `then`", text)
        self.assertEqual(a.CONJUNCTIONS, ("and", "or", "then"))
        self.assertIn("A draft tool's name holds `draft` or `drafts`", text)
        self.assertEqual(a.DRAFT_WORDS, frozenset(("draft", "drafts")))
        self.assertIn("`destructiveHint: true` refuses both (`annotation_conflict`)", text)
        self.assertIn("The `outputSchema` is never matched.", text)
        names = re.findall(r"`([a-z]+Hint)`", normalized(read_text(COMMANDS_MD)))
        self.assertLessEqual(set(names), set(a.HINTS))


class SchemaTableTests(unittest.TestCase):
    def test_the_keyword_table_is_the_validators(self):
        schemas = load("read").SCHEMAS
        table = section(read_text(COMMANDS_MD), "## The schema subset")
        rows = {}
        for line in table.splitlines():
            cells = line.split("|")
            if line.startswith("| ") and cells[1].strip() not in ("Role", "---"):
                rows[cells[1].strip()] = re.findall(r"`([^`]+)`", cells[2])
        expected = {"validation": schemas.VALIDATION, "containers": schemas.CONTAINERS}
        expected.update(annotations=schemas.ANNOTATIONS, refused=schemas.REFUSED)
        self.assertEqual({key: tuple(value) for key, value in rows.items()}, expected)
        self.assertIn("and any keyword not listed above", table)
        pattern = r"Annotations have their own shapes: (.*?) are strings, (.*?) booleans"
        (shapes,) = re.findall(pattern, normalized(table))
        found = tuple(tuple(re.findall(r"`([^`]+)`", part)) for part in shapes)
        self.assertEqual(found, (schemas.TEXTS, schemas.FLAGS))


class EgressFactTests(unittest.TestCase):
    def test_the_readme_lists_exactly_the_hosts_the_scripts_contact(self):
        wire = load("read").WIRE
        hosts = section(read_text(README_MD), "## Hosts the scripts contact")
        urls = re.findall(r"`(https?://[^`]+)`", hosts)
        self.assertEqual(urls, [wire.ORIGIN, wire.REDIRECT, wire.AUTHORIZE])
        routes = set(wire.ROUTES.values())
        named = {(m, p) for m, p in routes if not p.startswith("/.well-known/")}
        paths = [s for s in re.findall(r"`([^`]+)`", hosts) if s.startswith("/")]
        self.assertEqual(sorted(set(paths)), sorted({p for _, p in named}))
        self.assertEqual(
            set(re.findall(r"`(GET|POST|DELETE|PUT|PATCH)`", hosts)), {m for m, _ in named}
        )
        self.assertEqual(sum(p.startswith("/.well-known/") for _, p in routes), 2)
        self.assertIn("the two metadata documents", normalized(hosts))
        self.assertIn("The scripts contact no other host.", normalized(hosts))
        self.assertEqual(ENDPOINTS, {" ".join(route) for route in routes})
        origin = "https://" + wire.HOST
        self.assertEqual(
            (wire.HOST, wire.ORIGIN, wire.ISSUER),
            ("fastapi.prod.aws.mailopoly.com", origin, origin),
        )
        self.assertEqual(
            (wire.ENDPOINT, wire.TOKEN, wire.REGISTER),
            tuple(origin + wire.ROUTES[name][1] for name in ("M1", "T1", "R1")),
        )
        self.assertEqual(
            (wire.RESOURCE, wire.AUTHORIZE),
            (origin + "/mcp-server", origin + "/mcp/oauth/authorize"),
        )
        expected = {"M1": ("POST", "/mcp-server/"), "M2": ("DELETE", "/mcp-server/")}
        expected.update({"T1": ("POST", "/mcp/oauth/token"), "T2": ("POST", "/mcp/oauth/token")})
        expected["D1"] = ("GET", "/.well-known/oauth-protected-resource/mcp-server")
        expected["D2"] = ("GET", "/.well-known/oauth-authorization-server")
        expected["R1"] = ("POST", "/mcp/oauth/register")
        self.assertEqual(wire.ROUTES, expected)

    def test_the_session_block_is_the_route_table(self):
        wire = load("read").WIRE
        lines = text_table("## The session")
        sent = {(line[0], line[1]) for line in lines if line[0] in ("POST", "DELETE", "GET")}
        self.assertEqual(sent, {wire.ROUTES["M1"], wire.ROUTES["M2"]})
        rpcs = [line[2] for line in lines if line[0] == "POST"]
        self.assertEqual(rpcs, ["initialize", "initialized", "tools/list", "tools/call"])

    def test_the_other_recipients_and_the_profile_are_named_everywhere(self):
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text in (
            ("SKILL.md", read_text(SKILL_MD)),
            ("README.md", read_text(README_MD)),
            ("safety.md", read_text(SAFETY_MD)),
            ("catalog.json", catalog),
        ):
            text = normalized(text).lower().replace("-", " ")
            for phrase in ("web search", "image generation", "profile", "memory"):
                self.assertIn(phrase, text, (name, phrase))
            self.assertIn("mcp" if name != "catalog.json" else "tool", text, name)

    def test_the_fixed_texts_are_the_reviewed_ones(self):
        model = load("read").MODEL
        self.assertEqual(model.DISCLOSURE, DISCLOSURE)
        self.assertEqual(model.COVERAGE, COVERAGE)
        self.assertEqual((model.HOW_TO_CHECK, model.READ_NOTE), (HOW_TO_CHECK, READ_NOTE))
        self.assertIn("{DISCLOSURE}", read_text(SKILL_MD))
        readme = normalized(section(read_text(README_MD), "## How a draft is agreed"))
        for phrase in (
            "this skill never sends it",
            "Mailopoly stores the draft and processes it with its AI providers",
            "Mailopoly decides where the draft appears, in Mailopoly or in the mailbox's own Drafts"
            " folder, and whether a reply draft gets recipients or quoted text from the original"
            " message.",
            "Check the draft in Mailopoly and send it yourself if you want to.",
            "The check before the draft is not a lock: Mailopoly's tool can change in between.",
        ):
            self.assertIn(phrase, readme)
            self.assertIn(phrase, DISCLOSURE)

    def test_the_owner_statements_are_in_readme_safety_and_skill(self):
        for path in (README_MD, SAFETY_MD, SKILL_MD):
            text = normalized(read_text(path))
            for statement in D3_STATEMENTS[:5]:
                self.assertEqual(text.count(statement), 1, (path.name, statement))
            self.assertEqual(text.count(RESIDUAL_RISK), 1, path.name)
            self.assertEqual(text.count(PROVIDERS), 1, path.name)
        self.assertEqual(normalized(read_text(AGENTS_MD)).count(RESIDUAL_RISK), 1)
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        self.assertNotIn(RESIDUAL_RISK, catalog)

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[2]
_CORE_DOCUMENTS = sorted(
    path
    for path in _CORE_PLUGIN.rglob("*.md")
    if "tests" not in path.relative_to(_CORE_PLUGIN).parts
)
# Statements about Core that were true before those commits and are not any more.
_CORE_STALE = (
    "each approval applies to that one command only",
    "10 earlier turns",
    "within 12,000 characters",
    "next turn fails",
    "next turn does not start",
    "refuses to start a turn",
    "newest turns",
    "no longer passed on",
)
# This skill's commands change something or cost credits, so the user is asked to
# choose "Approve once" for them.
# The disclosures, in any letter case: the dialog's three choices, what "Allow for this request"
# repeats, and the request to choose "Approve once" for every command that changes something.
_CORE_CHOICES = ('"approve once"', '"allow for this request"', '"deny"')
_CORE_REPEAT = (
    "identical command", "run again without asking", "until the current prompt finishes",
)
_CORE_CHOOSE = ('choose "approve once" for every', "a second time")
_CORE_ASK = (
    'choose "approve once" in the approval dialog for every', 'never "allow for this request"',
)


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _core_lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = _core_normalized(path).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _CORE_PLUGIN / "README.md"
        self.assertEqual(_core_lacks(readme, _CORE_CHOICES + _CORE_REPEAT), [])

    def test_writes_ask_for_approve_once(self) -> None:
        skill_md = next((_CORE_PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(_core_lacks(_CORE_PLUGIN / "README.md", _CORE_CHOOSE), [])
        self.assertEqual(_core_lacks(skill_md, _CORE_ASK), [])

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertTrue(_core_lacks(_CORE_PLUGIN / "README.md", ("not in any readme 7f3a",)))
        self.assertFalse(
            _core_lacks(_CORE_PLUGIN / "README.md", tuple(f.upper() for f in _CORE_CHOICES))
        )


# AGENTS.md keeps its records of Core as it was, dated or pinned to a commit, as history. A record
# that names a removed Core rule may stay only when a dated correction follows it right away; the
# removed rules may appear nowhere else.
_CORE_AGENTS = _CORE_PLUGIN / "AGENTS.md"
_CORE_FIX = re.compile(r"\n- \d{4}-\d{2}-\d{2} correction to the record above: ")


def _core_corrected_records(text: str) -> list[str]:
    """Return each record that names a removed Core rule and that a dated correction follows."""
    return [
        record
        for record in re.findall(r"^- .*(?:\n  .+)*", text, re.MULTILINE)
        if any(phrase in " ".join(record.split()) for phrase in _CORE_STALE)
        and _CORE_FIX.match(text.split(record, 1)[1])
    ]


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = path.read_text(encoding="utf-8")
            if path == _CORE_AGENTS:
                for record in _core_corrected_records(text):
                    text = text.replace(record, "")
            text = " ".join(text.split())
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_only_a_record_with_a_dated_correction_is_kept(self) -> None:
        record = "- 2026-10-01: Core passes on at most\n  10 earlier turns within 12,000 characters."
        fix = "\n- 2026-12-05 correction to the record above: Core compacts them now.\n"
        self.assertEqual(_core_corrected_records(record + fix), [record])
        for text in (
            record + "\n",
            record + "\n- 2026-12-05: Core compacts them now.\n",
            record + "\n\n- 2026-12-05 correction to the record above: later.\n",
            "- 2026-10-01: Core reads files.\n" + fix,
        ):
            self.assertEqual(_core_corrected_records(text), [], text)

    def test_agents_md_corrects_its_record_of_the_old_limit(self) -> None:
        text = _CORE_AGENTS.read_text(encoding="utf-8")
        records = _core_corrected_records(text)
        self.assertEqual(len(records), 1, records)
        self.assertIn("12,000", records[0])
        fix = re.match(r"\n(- .*(?:\n  .+)*)", text.split(records[0], 1)[1])
        fix_text = " ".join(fix[1].split())
        for fact in ("305c0dd10", "2026-10-25", "no fixed size limit", "summary"):
            self.assertIn(fact, fix_text)


if __name__ == "__main__":
    unittest.main()
