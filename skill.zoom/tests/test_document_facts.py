"""Facts the documents state, checked against the scripts: fences, extras, scopes, exits, limits."""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

from tests.fakes import (
    ERROR_EXTRAS,
    FAKE_KEY,
    MEETING,
    SESSION,
    START,
    FakeResponse,
    WriteTestCase,
    meeting_raw,
    page,
    reply,
    session_raw,
    token,
    user,
    vtt,
)
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    README_MD,
    SAFETY_MD,
    SCRIPTS,
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    bullet_items,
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
from tests.test_script_review import put_receipt

FENCE_TAGS = {
    README_MD: {"text", "sh"},
    SETUP_MD: {"sh"},
    SKILL_MD: {"json", "text"},
    COMMANDS_MD: {"json", "text"},
    SAFETY_MD: set(),
    AGENTS_MD: {"sh"},
}
STATUSES = {"more", "none", "window_end", "repeated", "too_long", "budget", "deadline", "truncated"}
READ_COMMANDS = ("whoami", "meetings", "meeting", "sessions", "recordings", "files", "transcript")
READ_COMMANDS += ("review-create", "review-update", "reconcile")
# SKILL.md's sentence for each exit code, with the error codes it stands for. A new code for one of
# these exits fails the test until its sentence has been reviewed.
SKILL_EXIT_SENTENCES = {
    "1": "Exit code 1 means Zoom sent something the scripts do not accept, the request was refused,"
    " or the script failed",
    "2": "Exit code 2 means the command was refused locally, or the object changed",
    "3": "Exit code 3 means a local file or state needs the user, or a write precondition is not met",
    "4": "Exit code 4 means Zoom refused the credential, a scope or the access, or the identity is not the pinned one",
    "5": "Exit code 5 means a write may have happened",
    "6": "Exit code 6 means there is no such object, or it belongs to another host",
    "7": "Exit code 7 means a Zoom rate limit or the skill's own write limits",
    "8": "On exit code 8, try once more only if the user agrees",
    "9": "Exit code 9 means the transcript cannot be read",
    "10": "Exit code 10 means the write never left this computer",
    "11": "Exit code 11 means an unresolved write blocks writes for this host",
}
SKILL_EXIT_CODES = {
    "1": {"bad_response", "request_refused", "output_too_large", "internal_error"},
    "5": {"outcome_unknown", "accepted_unverified", "receipt_not_finalized"},
    "7": {"rate_limited", "cooldown_active", "daily_cap_reached"},
    "8": {"network_error", "tls_failed", "deadline_exceeded", "zoom_unavailable"},
    "10": {"not_sent"},
    "11": {"writes_blocked"},
}


def documented_extras():
    documented = {}
    for item in bullet_items(section(read_text(COMMANDS_MD), "## Output")):
        fields, separator, codes = item.partition(": ")
        assert separator, item
        fields = re.sub(r"\([^()]*\)", "", fields).split(",")[0]
        for code in re.findall(r"`([a-z_]+)`", codes):
            documented.setdefault(code, set()).update(re.findall(r"`([a-z_]+)`", fields))
    return documented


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
            fences("````text\n```\nzoom text\n```\n````\n"), [("text", "```\nzoom text\n```\n")]
        )

    def test_every_json_block_in_commands_md_is_a_request(self):
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))


class ErrorExtrasTests(unittest.TestCase):
    def test_documented_extras_are_the_ones_the_tests_allow(self):
        self.assertEqual(documented_extras(), ERROR_EXTRAS)
        self.assertLessEqual(set(ERROR_EXTRAS), set(load("rest").ERRORS))


class ScopeTableTests(WriteTestCase):
    def documented(self, text):
        rows = re.findall(r"^\| `([a-z_]+:[a-z_]+:[a-z_]+)` \| (.*) \|$", text, re.MULTILINE)
        return {scope: set(re.findall(r"`([a-z-]+)`", commands)) for scope, commands in rows}

    def needed(self, commands, allowed):
        model, table = self.rest.MODEL, {scope: set() for scope in allowed}
        for command in commands:
            for scope in model.needed_scopes(command):
                table[scope].add(command)
        return table

    def test_both_read_tables_are_the_route_tables(self):
        model = self.rest.MODEL
        expected = self.needed(READ_COMMANDS, model.READ_SCOPES)
        setup = read_text(SETUP_MD)
        self.assertEqual(
            self.documented(section(setup, "## 1. The read app (recommended: your own sign-in)")),
            expected,
        )
        self.assertEqual(
            self.documented(section(read_text(README_MD), "### The read app")), expected
        )
        write = self.needed(("create", "update"), model.WRITE_SCOPES)
        self.assertEqual(
            self.documented(
                section(setup, "## 2. The write app (only for creating or changing meetings)")
            ),
            write,
        )
        readme = normalized(section(read_text(README_MD), "### The write app"))
        for scope in model.WRITE_SCOPES:
            self.assertIn(f"`{scope}`", readme)

    def test_the_route_tables_are_what_the_commands_send(self):
        model, routes = self.rest.MODEL, self.rest.READ_ROUTES
        runs = {
            "whoami": (["whoami"], ()),
            "meetings": (["meetings"], (page([]),)),
            "meeting": (["meeting", "--meeting=" + MEETING], (reply(meeting_raw()),)),
            "sessions": (
                ["sessions", "--meeting=" + MEETING],
                (reply(meeting_raw()), reply({"meetings": []})),
            ),
            "recordings": (["recordings", "--from=2026-09-01", "--to=2026-09-20"], (page([]),)),
            "files": (["files", "--session=" + SESSION], (reply(session_raw()),)),
            "transcript": (
                ["transcript", "--session=" + SESSION, "--file=file-transcript-0001"],
                (
                    reply(session_raw()),
                    FakeResponse(200, vtt(2), {"Content-Type": "text/vtt"}),
                    reply(session_raw()),
                ),
            ),
        }
        patterns = {}
        for name, (method, host, template, _) in routes.items():
            pattern = re.sub(r"\\\{[A-Za-z]+\\\}", "[^/]+", re.escape(template))
            patterns[name] = (method, host, re.compile(pattern))
        for command, (argv, steps) in runs.items():
            code, envelope, network, text = self.run_rest(argv, token(), user(), *steps)
            self.assertEqual(code, 0, (command, text))
            sent = set()
            for host, method, path in network.paths():
                found = [
                    n
                    for n, (m, h, p) in patterns.items()
                    if (m, h) == (method, host) and p.fullmatch(path)
                ]
                self.assertLessEqual(len(found), 2 if host == "zoom.us" else 1, path)
                sent.update(found[:1])
            scopes = {model.ROUTE_SCOPES[name] for name in sent if name in model.ROUTE_SCOPES}
            self.assertEqual(scopes, set(model.needed_scopes(command)), command)


class SkillExitSentenceTests(unittest.TestCase):
    def test_skill_md_names_exit_codes_as_the_scripts_do(self):
        errors, text = load("rest").ERRORS, normalized(read_text(SKILL_MD))
        for exit_code, sentence in SKILL_EXIT_SENTENCES.items():
            self.assertIn(sentence, text)
            script = {code for code, (number, _) in errors.items() if str(number) == exit_code}
            if exit_code in SKILL_EXIT_CODES:
                self.assertEqual(script, SKILL_EXIT_CODES[exit_code], exit_code)
            self.assertTrue(script, exit_code)
        mentioned = set(re.findall(r"[Ee]xit codes? ([0-9]+)", text))
        self.assertEqual(mentioned, set(SKILL_EXIT_SENTENCES))
        self.assertEqual({str(number) for number, _ in errors.values()}, set(SKILL_EXIT_SENTENCES))


def script_statuses():
    """Every next_status value the scripts set: assignments to status or to an envelope's
    next_status, keyword next_status, the fifth argument of ok() and follow's return values."""
    found = set()

    def constants(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.IfExp):
            return constants(node.body) | constants(node.orelse)
        return set()

    for name in ("zoom_rest.py", "zoom_model.py"):
        tree = ast.parse((SKILL_DIR / name).read_text(encoding="ascii"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    slot = (
                        isinstance(target, ast.Subscript)
                        and ast.unparse(target.slice) == "'next_status'"
                    )
                    if slot or (isinstance(target, ast.Name) and target.id == "status"):
                        found |= constants(node.value)
            if isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg == "next_status":
                        found |= constants(keyword.value)
                if isinstance(node.func, ast.Name) and node.func.id == "ok" and len(node.args) > 4:
                    found |= constants(node.args[4])
            if isinstance(node, ast.FunctionDef) and node.name in ("ok", "follow"):
                for inner in ast.walk(node):
                    if isinstance(inner, ast.Return) and isinstance(inner.value, ast.Tuple):
                        found |= constants(inner.value.elts[1])
                for default in node.args.defaults:
                    found |= constants(default) & STATUSES
    return found


class NextStatusTests(unittest.TestCase):
    def test_both_status_lists_name_exactly_the_statuses_the_scripts_set(self):
        self.assertEqual(script_statuses(), STATUSES)
        for path, heading in ((SKILL_MD, "## Paging"), (COMMANDS_MD, "## Paging and cue windows")):
            (item,) = [
                i
                for i in bullet_items(section(read_text(path), heading))
                if i.startswith("`next_status`")
            ]
            names = set(re.findall(r"`([a-z_]+)`", item)) - {"next_status", "next"}
            self.assertEqual(names, STATUSES, path.name)


def documented_data_keys():
    """Each command's top-level data keys, from the "Output `data`" sentence that follows its
    request in commands.md, without the nested keys in parentheses."""
    keys, waiting = {}, []
    for part in read_text(COMMANDS_MD).split("\n## ")[1:]:
        words = [json.loads(block)["arguments"][5] for block in fenced_blocks(part, "json")]
        waiting += [word for word in words if word not in waiting]
        match = re.search(
            r"Output `data`(?: of both reviews)?: (.*?)\.(?:\s|$)", normalized(prose(part))
        )
        if match is None:
            continue
        body, previous = match.group(1), None
        while body != previous:
            body, previous = re.sub(r"\([^()]*\)", "", body), body
        for word in waiting:
            keys[word] = set(re.findall(r"`([a-z0-9_]+)`", body))
        waiting = []
    return keys


class DataKeyTests(WriteTestCase):
    """Every command prints exactly the top-level data keys commands.md lists for it."""

    def test_every_command_prints_its_documented_data_keys(self):
        documented, found = documented_data_keys(), {}
        runs = {
            "check": (["check"], ()),
            "whoami": (["whoami"], (token(), user())),
            "meetings": (["meetings"], (token(), user(), page([]))),
            "meeting": (
                ["meeting", "--meeting=" + MEETING],
                (token(), user(), reply(meeting_raw())),
            ),
            "sessions": (
                ["sessions", "--meeting=" + MEETING],
                (token(), user(), reply(meeting_raw()), reply({"meetings": []})),
            ),
            "recordings": (
                ["recordings", "--from=2026-09-01", "--to=2026-09-20"],
                (token(), user(), page([])),
            ),
            "files": (["files", "--session=" + SESSION], (token(), user(), reply(session_raw()))),
        }
        for command, (argv, steps) in runs.items():
            found[command] = self.run_rest(argv, *steps)[1]["data"]
        steps = (
            token(),
            user(),
            reply(session_raw()),
            FakeResponse(200, vtt(2), {"Content-Type": "text/vtt"}),
            reply(session_raw()),
        )
        found["transcript"] = self.run_rest(
            ["transcript", "--session=" + SESSION, "--file=file-transcript-0001"], *steps
        )[1]["data"]
        create = self.run_review(
            ["review-create", "--topic=T", "--start=" + START, "--duration=30"], token(), user()
        )[1]["data"]
        update = self.run_review(
            ["review-update", "--meeting=" + MEETING, "--duration=45"],
            token(),
            user(),
            reply(meeting_raw()),
        )[1]["data"]
        found.update({"review-create": create, "review-update": update})
        created = reply(
            dict(meeting_raw(number="81234567899"), host_id="FakeHost-0001"), status=201
        )
        found["create"] = self.run_write(
            create["write_tail"], token(scope=self.write_scopes()), user(), created
        )[1]["data"]
        steps = (
            token(scope=self.write_scopes()),
            user(),
            reply(meeting_raw()),
            FakeResponse(204, b""),
        )
        found["update"] = self.run_write(update["write_tail"], *steps)[1]["data"]
        found["receipts"] = self.run_review(["receipts"])[1]["data"]
        receipt = put_receipt(self, state="accepted", key_id="0" * 16)
        found["reconcile"] = self.run_review(["reconcile", "--receipt=" + receipt["receipt"]])[1][
            "data"
        ]
        self.assertEqual(set(documented), set(found))
        alternatives = {
            "review-create": {"notifications"},
            "review-update": {"settings"},
            "update": {"settings_differ"},
        }
        for command, data in found.items():
            self.assertEqual(
                set(data), documented[command] - alternatives.get(command, set()), command
            )

    def write_scopes(self):
        return " ".join(self.rest.MODEL.WRITE_SCOPES)


class LimitTests(unittest.TestCase):
    def test_documented_limits_are_the_script_constants(self):
        rest, review, write = load("rest"), load("review"), load("write")
        m = rest.MODEL
        fetch = rest.module(rest.FETCH_SPEC)
        expected = {
            SKILL_MD: (
                f"expires after {rest.NEXT_LIFETIME // 60} minutes",
                f"A review expires after {review.REVIEW_SECONDS // 60} minutes",
                f"at most {m.MAX_PAGE} pages of {m.PAGE_SIZE}",
                f"N is 2 to {m.MAX_PAGE}, to fetch up to N pages of {m.PAGE_SIZE}",
                f"a topic of 1 to {m.NEW_TOPIC} characters",
                f"an agenda of up to {m.NEW_AGENDA:,} characters",
                f"MINUTES is 1 to {m.MAX_MINUTES}",
                f"at least {m.MIN_LEAD // 60} minutes ahead",
                f"at most {m.MAX_DATES} dates",
                f"a cue range of at most {m.MAX_WINDOW} cues",
                f"prints at most {m.MAX_WINDOW} cues",
            ),
            COMMANDS_MD: (
                f"the scripts print less than {rest.STDOUT_BUDGET:,}",
                f"stop after about {rest.COMMAND_DEADLINE} seconds",
                f"with less than {rest.MIN_SECONDS} seconds left",
                f"makes at most {rest.MAX_REQUESTS} requests",
                f"at most {m.MAX_NEXT_ARGUMENT:,} bytes as a whole",
                f"fits in {m.MAX_NEXT_ARGUMENT:,} bytes",
                f"at most {m.MAX_DATES} inclusive dates",
                f"N <= M <= {m.MAX_CUE_NUMBER:,}, at most {m.MAX_WINDOW} cues",
                f"1 to {m.NEW_TOPIC} characters in NFC",
                f"at most {m.MAX_TEXT_BYTES:,} UTF-8 bytes",
                f"0 to {m.NEW_AGENDA:,} characters",
                f"offset at most {m.MAX_OFFSET // 60}:00, at least {m.MIN_LEAD} seconds",
                f"at most {m.MAX_LEAD // 86400} days ahead",
                f"MINUTES: 1 to {m.MAX_MINUTES}",
                f"at most {m.MAX_PREVIEW} characters",
                f"`occurrences` (at most {m.MAX_OCCURRENCES})",
                f"at most {m.MAX_SESSIONS}) and `truncated`",
                f"(at most {m.MAX_FILES}, each",
                f"of at most {rest.MAX_TRANSCRIPT // (1024 * 1024)} MiB",
                "at most three times",
                f"cut at {m.MAX_CUE_TEXT:,} characters",
                f"at most {m.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"from page P at most {m.MAX_PAGE + 1} - P",
                f"only for {rest.NEXT_LIFETIME // 60} minutes",
                f"prints at most {m.MAX_WINDOW} cues",
                f"for {review.REVIEW_SECONDS // 60} minutes",
                f"the old topic cut at {review.BEFORE_TOPIC} printed characters",
                f"at most {review.BEFORE_AGENDA} printed characters",
                f"the daily cap of {write.DAILY_CAP} writes a day",
                f"the newest {review.MAX_RECEIPTS}",
                f"at most {m.MAX_PAGE} pages of scheduled meetings",
                f"topics are cut at {m.MAX_TOPIC:,} characters and agendas at {m.MAX_AGENDA:,}",
                f"at most {m.MAX_EXCESS_SCOPES} scopes",
                "at most 10 receipt IDs",
                "60 seconds when Zoom names none",
            ),
            README_MD: (
                f"at most {m.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"at most {m.MAX_WINDOW} cues",
                f"over {rest.STDOUT_BUDGET // 1024} KiB",
                f"stop after about {rest.COMMAND_DEADLINE} seconds",
                f"limited to {write.DAILY_CAP} a day per host",
                f"for {review.REVIEW_SECONDS // 60} minutes",
                f"a window of up to {m.MAX_DATES} days",
            ),
            SETUP_MD: (f"waits up to {rest.module(rest.SIGNIN_SPEC).WAIT_SECONDS // 60} minutes",),
            SAFETY_MD: (
                f"a daily cap of {write.DAILY_CAP} writes per host",
                f"at most {rest.MAX_REQUESTS} requests",
            ),
        }
        for path, phrases in expected.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, path.name)
        self.assertEqual((fetch.MAX_REQUESTS - 1, write.DAILY_CAP, review.DAILY_CAP), (3, 20, 20))
        self.assertEqual(
            (rest.MAX_REQUESTS, rest.MIN_TOKEN_SECONDS, rest.MAX_TOKEN_SECONDS), (9, 60, 7200)
        )
        self.assertEqual(write.cooldown_until(1000, None, None), 1060)

    def test_the_documented_value_rules_are_the_model_rules(self):
        source = (SKILL_DIR / "zoom_model.py").read_text(encoding="ascii")
        rules = set(re.findall(r'Broken\("([a-z_]+)"\)', source))
        (listed,) = re.findall(r"`rule`: (.*?)\)", normalized(read_text(COMMANDS_MD)))
        self.assertEqual(set(re.findall(r"`([a-z_]+)`", listed)), rules)
        self.assertIn("mixed_scripts", rules)
        model = load("rest").MODEL
        self.assertEqual(
            sorted(model.LOOK_ALIKE),
            sorted(
                ["LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"]
                + ["FULLWIDTH", "HALFWIDTH", "MATHEMATICAL"]
            ),
        )
        values = section(read_text(COMMANDS_MD), "## Values")
        for name in ("Latin", "Cyrillic", "Greek", "Armenian", "Cherokee", "Coptic", "fullwidth"):
            self.assertIn(name, values)
        self.assertEqual(model.STAMP_SETTINGS[-1], "email_notification")


class EgressFactTests(unittest.TestCase):
    def test_the_readme_lists_exactly_the_hosts_the_scripts_contact(self):
        rest = load("rest")
        signin, fetch = rest.module(rest.SIGNIN_SPEC), rest.module(rest.FETCH_SPEC)
        hosts = section(read_text(README_MD), "## Hosts the scripts contact")
        urls = re.findall(r"`(https?://[^`]+)`", hosts)
        expected = [
            "https://" + rest.TOKEN_HOST + rest.READ_ROUTES["T1"][2],
            "https://" + rest.API_HOST + "/v2",
        ]
        expected += ["http://" + signin.LOOPBACK + ":<port>/callback", signin.AUTHORIZE_URL]
        self.assertEqual(urls, expected)
        for host in fetch.REDIRECT_HOSTS:
            self.assertIn("`" + host + "`", hosts)
        self.assertIn("`eu01web.zoom.us`", hosts)
        self.assertRegex(fetch._CLUSTER.pattern, "web")
        self.assertIn("The scripts contact no other host.", normalized(hosts))

    def test_the_other_recipients_and_the_profile_are_named_everywhere(self):
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text in (
            ("SKILL.md", read_text(SKILL_MD)),
            ("README.md", read_text(README_MD)),
            ("safety.md", read_text(SAFETY_MD)),
            ("catalog.json", catalog),
        ):
            text = normalized(text).lower().replace("-", " ")
            for phrase in (
                "web search",
                "image generation",
                "profile",
                "mcp" if name != "catalog.json" else "tool",
            ):
                self.assertIn(phrase, text, (name, phrase))
            if name != "SKILL.md":
                self.assertIn("memory", text, name)

    def test_the_review_disclosure_is_the_reviewed_text(self):
        disclosure = load("review").DISCLOSURE
        for phrase in (
            "sends no invitation, starts no recording and joins no meeting",
            "Zoom may still email users with scheduling privileges",
            "The check before the write is not a lock",
            "A new meeting is shown in your Zoom profile's time zone, or in UTC when the profile names"
            " none; a changed start keeps the meeting's own time zone.",
        ):
            self.assertIn(phrase, disclosure)
        self.assertIn("{DISCLOSURE}", read_text(SKILL_MD))
        self.assertEqual(sorted(SCRIPTS), ["rest", "review", "write"])
        self.assertEqual(len(FAKE_KEY), 64)

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[1]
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
