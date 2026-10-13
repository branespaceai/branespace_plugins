"""Tool admission end to end: descriptor parsing one tool at a time (design 8.1), the hash over
exactly four fields (8.2), the activation store (8.5), activate and deactivate in the user's own
terminal (8.6), re-admission on every call (8.7), and the tools and describe output (8.8). Every
tool, description and schema is invented."""

from __future__ import annotations

import hashlib
import json
import os

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import DraftTestCase, ScriptTestCase, load, write_json

ADMIT = load("read").ADMIT
READ = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
STORE_SCHEMA = "branespace.skill.mailopoly.activations.v1"
NAME_PROMPT = "Type the tool's name to activate it: "
KEYS_PROMPT = "Argument keys the Agent may use, separated by spaces: "
HINT_PROMPT = "Type 'without hint' to activate it as a read tool anyway: "
DEFAULTS_PROMPT = "Type yes to activate with these defaults: "
ASKED = [NAME_PROMPT, KEYS_PROMPT, DEFAULTS_PROMPT]
CALLABLE = "This tool will be callable by the Agent, one approved command at a time, as "
LEFT_OUT = "Left out, so Mailopoly's defaults apply: "
ANNOTATED = 'Annotations: {"readOnlyHint":true,"destructiveHint":false}; taskSupport: null'
NO_HINT = (
    "This tool has no annotations, so Mailopoly does not state that it only reads, and"
    " Mailopoly's own scope check would not stop it from writing."
)
MISSING = object()
ROW_KEYS = sorted(
    "name hash admission reasons activated read_only_basis activation_current annotations title"
    " preview cut redacted".split()
)
TOOL_KEYS = sorted(
    "name title description hash admission reasons activated keys annotations task_support"
    " read_only_basis input_schema output_schema cut redacted".split()
)
TOKEN = {"scopes": ["read", "write"], "scope_source": "granted", "refreshed": False}
TOKEN.update(rotated=None, expires_in_seconds=3600)
SESSION_METHODS = ["initialize", "notifications/initialized", "tools/list"]
LONG = ("Searches every folder for the words given. " * 180)[:7600]


def session(tools=None, *more):
    """initialize, initialized, one catalog page, then the given steps and the DELETE."""
    return N.session_steps(tools) + list(more) + [N.deleted()]


def answer(text="ok"):
    return N.call_reply(N.tool_result(text=text), 3)


def replaced(name, **fields):
    """The invented catalog with one tool changed."""
    tools = D.catalog()
    for item in tools:
        if item["name"] == name:
            item.update(fields)
    return tools


def digest(raw):
    four = {key: raw.get(key) for key in ("annotations", "description", "inputSchema", "name")}
    text = json.dumps(four, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def display_tool():
    """A read tool whose display has every line of 8.6 step 4: a 7,600-character description,
    titles, descriptions, an enum, defaults, nested names through $ref (each once), a cut text."""
    query = {"type": "string", "title": "Query", "default": "inbox"}
    query["description"] = "Words to search \u00e9."
    folder = {"anyOf": [{"enum": ["inbox", "sent"], "type": "string"}, {"type": "null"}]}
    folder.update(default=None, title="Folder")
    properties = {"query": query, "folder": folder}
    properties["mode"] = {"type": "string", "enum": ["fast", "full"]}
    properties["options"] = {"$ref": "#/$defs/Options"}
    properties["notes"] = {"type": "string", "description": "n" * 9000}
    raw = D.tool("get_display", LONG, properties)
    options = {"depth": {"type": "integer"}, "inner": {"$ref": "#/$defs/Inner"}}
    options["other"] = {"$ref": "#/$defs/Inner"}
    inner = {"type": "object", "properties": {"leaf": {"type": "string"}}}
    raw["inputSchema"]["$defs"] = {"Options": {"type": "object", "properties": options}}
    raw["inputSchema"]["$defs"]["Inner"] = inner
    return raw


class Case(ScriptTestCase):
    def dialog(self, *answers, terminal=True):
        """The terminal hooks: typed answers in order, and what was said and asked."""
        self.said, self.asked, queue = [], [], list(answers)

        def ask(prompt):
            self.asked.append(prompt)
            return queue.pop(0)

        hooks = {"terminal": lambda: terminal, "ask": ask, "say": self.said.append}
        return dict(hooks, pwd=str(self.temp))

    def activate_dialog(self, name, category, *answers, tools=None, allowed=None, **hooks):
        argv = ["activate", "--tool=" + name, "--category=" + category]
        hooks = dict(self.dialog(*answers), **hooks)
        allowed = self.allow("token", "state") if allowed is None else allowed
        return self.run_read(argv, *session(tools), allowed=allowed, **hooks)

    def typed(self, name, category, *answers, **keywords):
        """activate, typing the tool's name first and then the answers."""
        return self.activate_dialog(name, category, name, *answers, **keywords)

    def deactivate_dialog(self, name, *answers, **hooks):
        hooks = dict(self.dialog(*answers), **hooks)
        return self.run_read(["deactivate", "--tool=" + name], allowed=self.allow("state"), **hooks)

    def entries(self):
        path = self.state / "activations.json"
        return json.loads(path.read_text())["tools"] if path.exists() else None

    def store(self, value):
        self.make_state()
        if isinstance(value, dict):
            value = (json.dumps(value) + "\n").encode("ascii")
        return write_json(self.state / "activations.json", value)

    def entry(self, **fields):
        value = {"category": "read", "hash": ADMIT.tool_hash(D.search_emails()), "keys": ["query"]}
        value.update(read_only_basis="hint", activated="2026-09-21T14:12:20Z")
        return dict(value, **fields)


class Parsing(Case):
    def parse(self, **fields):
        raw = dict(name="get_item", description="Get one item.", inputSchema={"type": "object"})
        raw.update(fields)
        return ADMIT.descriptor({k: v for k, v in raw.items() if v is not MISSING}, 4)

    def test_an_element_that_is_not_an_object(self):
        for raw in ("x", 5, None, [], True, ["name"]):
            found = ADMIT.descriptor(raw, 4)
            self.assertEqual(found.reasons, ["descriptor_invalid"], raw)
            fields = (found.position, found.name, found.hash, found.input_schema)
            self.assertEqual(fields, (4, None, None, None))

    def test_at_most_64_kib_in_canonical_form(self):
        raw = {"name": "get_item", "inputSchema": {"type": "object"}, "_meta": {"pad": ""}}
        raw["_meta"]["pad"] = "a" * (65536 - len(ADMIT.canonical(raw)))
        self.assertEqual((len(ADMIT.canonical(raw)), ADMIT.descriptor(raw, 0).reasons), (65536, []))
        raw["_meta"]["pad"] += "a"
        found = ADMIT.descriptor(raw, 0)
        fields = (found.reasons, found.name, found.input_schema)
        self.assertEqual(fields, (["descriptor_too_large"], "get_item", None))
        raw["_meta"]["pad"] = "\u00e9" * 11000
        self.assertEqual(ADMIT.descriptor(raw, 0).reasons, ["descriptor_too_large"])

    def test_names(self):
        for name in ("a" * 128, "get.item-2_X", "a"):
            found = self.parse(name=name)
            self.assertEqual((found.name, found.reasons), (name, []))
        bad = ("a" * 129, "get item", "", 5, None, "get/item", "get_\u00e9", "get\n", MISSING)
        for name in bad:
            found = self.parse(name=name)
            self.assertEqual((found.name, found.reasons), (None, ["bad_name"]), name)

    def test_title_and_description(self):
        self.assertEqual(self.parse(title="t" * 256, description="d" * 8192).reasons, [])
        for fields, reason in (
            ({"title": "t" * 257}, "title_too_long"),
            ({"description": "d" * 8193}, "description_too_long"),
            ({"title": 5}, "descriptor_invalid"),
            ({"description": ["Get one item."]}, "descriptor_invalid"),
        ):
            self.assertEqual(self.parse(**fields).reasons, [reason], fields)
        self.assertEqual(self.parse(description=MISSING, title=MISSING).reasons, [])

    def test_input_schema(self):
        broken = (MISSING, None, "x", [], {"type": "array"}, {"properties": {}})
        for schema in broken + ({"type": ["object"]},):
            found = self.parse(inputSchema=schema)
            self.assertEqual((found.input_schema, found.reasons), (None, ["input_schema_missing"]))
        kept = {"type": "object", "x": 1}
        self.assertEqual(self.parse(inputSchema=kept).input_schema, kept)

    def test_output_schema_is_advisory(self):
        found, shape = self.parse(outputSchema="x"), {"type": "object"}
        self.assertEqual((found.output_schema, found.reasons), (None, []))
        self.assertEqual(self.parse(outputSchema=shape).output_schema, shape)

    def test_annotations(self):
        good = {"title": "t" * 256, "readOnlyHint": True, "destructiveHint": False}
        good.update({"x-note": "kept", "idempotentHint": True, "openWorldHint": False})
        found = self.parse(annotations=good)
        self.assertEqual((found.annotations, found.reasons), (good, []))
        broken = ("x", [], 5, {"readOnlyHint": "true"}, {"destructiveHint": 1})
        for value in broken + ({"idempotentHint": None},):
            found = self.parse(annotations=value)
            self.assertEqual((found.annotations, found.reasons), (None, ["descriptor_invalid"]))
        for value in ({"openWorldHint": 0}, {"title": "t" * 257}, {"title": 5}):
            self.assertEqual(self.parse(annotations=value).reasons, ["descriptor_invalid"], value)

    def test_execution(self):
        for execution, support, reasons in (
            ("x", None, ["descriptor_invalid"]),
            ([], None, ["descriptor_invalid"]),
            (5, None, ["descriptor_invalid"]),
            ({"taskSupport": "maybe"}, None, ["descriptor_invalid"]),
            ({"taskSupport": "required"}, "required", ["task_required"]),
            ({"taskSupport": "optional"}, "optional", []),
            ({"taskSupport": "forbidden"}, "forbidden", []),
            ({}, None, []),
        ):
            found = self.parse(execution=execution)
            self.assertEqual((found.task_support, found.reasons), (support, reasons), execution)

    def test_schema_annotations_keep_their_shapes(self):
        parse_tool = load("read").parse_tool
        for keyword, value in (
            ("description", ["x"]),
            ("description", {"a": "b"}),
            ("title", ["x"]),
            ("title", {"a": "b"}),
            ("$comment", 5),
            ("format", ["date"]),
            ("deprecated", "yes"),
            ("readOnly", "true"),
            ("writeOnly", 0),
        ):
            raw = D.tool("get_item", "Get one item.", {"q": {"type": "string", keyword: value}})
            found = ADMIT.admission(parse_tool(raw, 0).descriptor, "read", False)
            self.assertEqual(found, ("refused", ["schema_unsupported:" + keyword]), keyword)
        shapes = {"title": "Q", "description": "Q.", "$comment": "c", "format": "date"}
        shapes.update(deprecated=False, readOnly=True, writeOnly=False, type="string")
        raw = D.tool("get_item", "Get one item.", {"q": shapes})
        self.assertEqual(ADMIT.admission(parse_tool(raw, 0).descriptor, "read", False), ("ok", []))

    def test_icons_meta_and_other_keys_are_ignored(self):
        plain, noted = self.parse(), {"note": "Send now \u202e \u0435 https://x.example"}
        icons = [{"src": "https://icons.example/a.png"}]
        found = self.parse(icons=icons, _meta=noted, other=["\x1b"])
        self.assertEqual((found.reasons, found.hash), ([], plain.hash))


class Hash(Case):
    def test_the_hash_covers_exactly_four_fields(self):
        raw = D.search_emails(title="Search", execution={"taskSupport": "optional"})
        base = ADMIT.tool_hash(raw)
        self.assertEqual((base, ADMIT.descriptor(raw, 0).hash), (digest(raw), digest(raw)))
        bare = D.tool("list_events", "List events.", annotations=None)
        self.assertEqual(ADMIT.tool_hash(bare), digest(bare))
        for change in (
            {"title": "Find mail"},
            {"outputSchema": {"type": "object"}},
            {"execution": {"taskSupport": "required"}},
            {"icons": [{"src": "x"}], "_meta": {"a": 1}, "other": 1},
        ):
            self.assertEqual(ADMIT.tool_hash(dict(raw, **change)), base, change)
        for change in (
            {"description": "Search mail."},
            {"annotations": {"readOnlyHint": True}},
            {"inputSchema": {"type": "object"}},
            {"name": "search_mail"},
        ):
            self.assertNotEqual(ADMIT.tool_hash(dict(raw, **change)), base, change)


class Store(Case):
    def test_the_store_after_activate(self):
        self.typed("search_emails", "read", "query folder query", "yes")
        self.typed("list_events", "read", "without hint", "end start")
        self.typed("save_draft", "draft", "body", "yes")
        value = json.loads((self.state / "activations.json").read_text())
        tools, now = D.catalog(), "2026-09-21T14:13:20Z"
        expected = {"search_emails": ("read", ["folder", "query"], "hint")}
        expected["list_events"] = ("read", ["end", "start"], "typed")
        expected["save_draft"] = ("draft", ["body"], None)
        self.assertEqual((sorted(value), value["schema"]), (["schema", "tools"], STORE_SCHEMA))
        for name, (category, keys, basis) in expected.items():
            entry = {"category": category, "hash": ADMIT.tool_hash(D.find(tools, name))}
            entry.update(keys=keys, read_only_basis=basis, activated=now)
            self.assertEqual(value["tools"][name], entry)
        files = (self.state / "activations.json", self.state)
        self.assertEqual([os.stat(str(path)).st_mode & 0o777 for path in files], [0o600, 0o700])

    def test_malformed_stores_are_state_unsafe(self):
        good = self.entry()
        variants = [{"schema": "x", "tools": {}}, {"schema": STORE_SCHEMA, "tools": []}]
        variants += [{"schema": STORE_SCHEMA, "tools": {}, "extra": 1}, {"schema": STORE_SCHEMA}]
        broken = ({"category": "write"}, {"category": "draft"}, {"hash": "A" * 64})
        broken += ({"hash": "0" * 63}, {"keys": ["query", "folder"]}, {"keys": ["q", "q"]})
        broken += ({"keys": ["a b"]}, {"keys": "q"}, {"read_only_basis": None}, {"extra": 1})
        broken += ({"keys": [f"k{index:02d}" for index in range(65)]}, {"read_only_basis": "maybe"})
        broken += ({"activated": "2026-09-21 14:12:20"}, {"keys": [1, "q"]}, {"keys": [["q"]]})
        tools = [{"search_emails": dict(good, **fields)} for fields in broken]
        tools += [{"search emails": good}, {f"tool_{index:02d}": good for index in range(65)}]
        variants += [{"schema": STORE_SCHEMA, "tools": value} for value in tools]
        variants += [b"{", b"[]", b'{"schema":"a","schema":"b","tools":{}}']
        for value in variants:
            with self.subTest(value=value):
                self.store(value)
                self.assertError(self.run_read(READ, allowed=()), "state_unsafe", 3)
        self.store({"schema": STORE_SCHEMA, "tools": {"search_emails": good}})
        os.chmod(str(self.state / "activations.json"), 0o644)
        self.assertError(self.run_read(READ, allowed=()), "state_unsafe", 3)

    def test_entries_lacking_a_key_are_state_unsafe(self):
        for missing in ("keys", "read_only_basis"):
            lacking = self.entry()
            del lacking[missing]
            self.store({"schema": STORE_SCHEMA, "tools": {"search_emails": lacking}})
            self.assertError(self.run_read(READ, allowed=()), "state_unsafe", 3)
        for entry in ("x", [], None):
            self.store({"schema": STORE_SCHEMA, "tools": {"search_emails": entry}})
            self.assertError(self.run_read(READ, allowed=()), "state_unsafe", 3)

    def test_at_most_64_tools(self):
        many = {f"tool_{index:02d}": self.entry() for index in range(63)}
        self.store({"schema": STORE_SCHEMA, "tools": dict(many, search_emails=self.entry(keys=[]))})
        argv = ["read", "--tool=search_emails", "--args={}"]
        result = self.run_read(argv, *session(None, answer()))
        self.assertEqual(result[0], 0, result[3])
        self.store({"schema": STORE_SCHEMA, "tools": dict(many, tool_63=self.entry())})
        result = self.typed("search_emails", "read", "query", "yes")
        self.assertError(result, "input_invalid", 2)
        self.assertEqual((len(self.entries()), "search_emails" in self.entries()), (64, False))
        crowded = dict(many, tool_63=self.entry(), search_emails=self.entry())
        self.store({"schema": STORE_SCHEMA, "tools": crowded})
        self.assertError(self.run_read(READ, allowed=()), "state_unsafe", 3)


class Activate(Case):
    def test_the_terminal_rule(self):
        activate = ["activate", "--tool=search_emails", "--category=read"]
        for hooks in ({"terminal": False}, {"pwd": "/"}):
            for argv in (activate, ["deactivate", "--tool=search_emails"]):
                terminal = hooks.get("terminal", True)
                dialog = self.dialog("search_emails", "query", terminal=terminal)
                dialog.update({"pwd": hooks["pwd"]} if "pwd" in hooks else {})
                result = self.run_read(argv, allowed=(), **dialog)
                self.assertError(result, "terminal_required", 2)
                self.assertEqual((result[2].requests, self.asked, self.said), ([], [], []))

    def test_a_read_tool_typed_name_and_keys(self):
        result = self.typed("search_emails", "read", "query folder query", "yes")
        self.assertEqual(result[0], 0, result[3])
        tool_hash = ADMIT.tool_hash(D.search_emails())
        data = {"category": "read", "hash": tool_hash, "keys": ["folder", "query"]}
        data.update(read_only_basis="hint", activated="2026-09-21T14:13:20Z", tool="search_emails")
        self.assertEqual(result[1]["data"], data)
        self.assertEqual((self.asked, result[1]["untrusted"]), (ASKED, False))
        said = ['Tool: "search_emails"']
        said += ['Description: "Search every connected inbox by sender, date, topic or phrase."']
        said += [ANNOTATED, "Hash: " + tool_hash]
        for name, kind, title, default in (
            ("query", '["string","null"]', "Query", "null"),
            ("folder", '["string","null"]', "Folder", "null"),
            ("limit", '"integer"', "Limit", "20"),
            ("sent_after", '["string","null"]', "Sent After", "null"),
        ):
            said += ['Property "' + name + '": ' + kind, '  title: "' + title + '"']
            said.append("  default: " + default)
        said += [CALLABLE + "read.", LEFT_OUT + '["limit","sent_after"]']
        self.assertEqual(self.said, said)
        self.assertEqual(result[2].methods(), SESSION_METHODS)
        self.assertEqual(result[2].paths()[-1], ("DELETE", "/mcp-server/"))

    def test_a_wrong_typed_name_saves_nothing(self):
        for typed in ("search_email", "", "SEARCH_EMAILS", " search_emails"):
            argv = ("search_emails", "read", typed, "query")
            result = self.activate_dialog(*argv, allowed=self.allow("token"))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((self.asked, self.entries()), ([NAME_PROMPT], None))

    def test_typed_keys_for_both_categories_without_default(self):
        for name, category, keys in (
            ("search_emails", "read", "query bcc"),
            ("get_email", "read", ""),
            ("get_email", "read", "Email_id"),
            ("save_draft", "draft", "to subject"),
            ("save_draft", "draft", "body cc"),
            ("save_draft", "draft", ""),
        ):
            result = self.typed(name, category, keys, allowed=self.allow("token"))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((self.asked[-1], self.entries()), (KEYS_PROMPT, None), (name, keys))
        everything = ["body", "reply_to_email_id", "subject", "to"]
        for name, category, keys, stored in (
            ("search_emails", "read", "", []),
            ("get_email", "read", " email_id  ", ["email_id"]),
            ("save_draft", "draft", "to body subject reply_to_email_id", everything),
        ):
            result = self.typed(name, category, keys, "yes")
            found = (result[0], result[1]["data"]["keys"], self.entries()[name]["keys"])
            self.assertEqual(found, (0, stored, stored))
        self.assertEqual(self.entries()["save_draft"]["read_only_basis"], None)
        self.assertIn('Property "body": "string" (required)', self.said)
        self.assertEqual(self.said[-1], CALLABLE + "draft.")

    def test_the_statement_only_for_a_read_tool_without_annotations(self):
        result = self.typed("list_events", "read", "yes", "start", allowed=self.allow("token"))
        self.assertError(result, "input_invalid", 2)
        found = (self.asked, self.said[-1], self.entries())
        self.assertEqual(found, ([NAME_PROMPT, HINT_PROMPT], NO_HINT, None))
        result = self.typed("list_events", "read", "without hint", "start")
        self.assertEqual(result[1]["data"]["read_only_basis"], "typed")
        found = (self.asked, self.entries()["list_events"]["read_only_basis"])
        self.assertEqual(found, ([NAME_PROMPT, HINT_PROMPT, KEYS_PROMPT], "typed"))
        for name, keys in (("search_emails", "query"), ("save_draft", "body")):
            self.typed(name, "draft" if name == "save_draft" else "read", keys, "yes")
            self.assertEqual((self.asked, NO_HINT in self.said), (ASKED, False))
        result = self.typed("list_invoices", "read", "without hint", "")
        self.assertEqual((result[1]["error"]["reasons"], self.asked), (["read_only_hint"], []))

    def test_a_refusal_is_final(self):
        reasons = ["read_verb", "read_only_hint", "R1:send", "R2:send", "R9:send"]
        for name, category, why in (
            ("send_email", "read", reasons),
            ("hide_emails", "draft", ["draft_rule", "R1:hide", "R2:hide"]),
            ("get_danger", "read", ["annotation_conflict"]),
            ("get_report", "read", ["task_required"]),
            ("search_regex", "read", ["schema_unsupported:pattern"]),
            ("get_escape", "read", ["hidden_characters"]),
            ("save_draft", "read", ["read_verb", "read_only_hint"]),
        ):
            result = self.typed(name, category, "without hint", "body", allowed=self.allow("token"))
            self.assertError(result, "tool_refused", 3)
            found = (sorted(result[1]["error"]["reasons"]), self.asked, self.said)
            self.assertEqual(found, (sorted(why), [], []))
            self.assertIsNone(self.entries())
        result = self.typed("get_nothing", "read", allowed=self.allow("token"))
        self.assertError(result, "tool_unknown", 6)

    def test_terminal_output_is_escaped(self):
        text = 'Get one caf\u00e9 note.\rDone "quoted".'
        note = D.tool("get_note", text, {"q": {"type": "string"}}, title="Caf\u00e9 note")
        note["annotations"] = {"readOnlyHint": True, "x-note": "\x1b[2J"}
        result = self.typed("get_note", "read", "q", tools=D.catalog() + [note])
        self.assertEqual(result[0], 0, result[3])
        said = ['Title: "Caf\\u00e9 note"']
        said += ['Description: "Get one caf\\u00e9 note.\\rDone \\"quoted\\"."']
        said += ['Annotations: {"readOnlyHint":true,"x-note":"\\u001b[2J"}; taskSupport: null']
        self.assertEqual(self.said[1:4], said)
        self.assertTrue(all(32 <= ord(character) <= 126 for character in "".join(self.said)))

    def test_the_whole_display_and_the_defaults_prompt(self):
        tools, argv = D.catalog() + [display_tool()], ("get_display", "read", "query mode")
        for typed in ("no", "", "YES", " yes"):
            result = self.typed(*argv, typed, tools=tools, allowed=self.allow("token"))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((self.asked[-1], self.entries()), (DEFAULTS_PROMPT, None))
        result = self.typed(*argv, "yes", tools=tools)
        self.assertEqual((result[0], result[1]["data"]["keys"]), (0, ["mode", "query"]))
        notes = json.dumps("n" * 9000)
        cut = notes[:8192] + " [cut: " + str(len(notes) - 8192) + " more characters]"
        said = ['Tool: "get_display"', "Description: " + json.dumps(LONG), ANNOTATED]
        said += ["Hash: " + ADMIT.tool_hash(tools[-1]), 'Property "query": "string"']
        said += ['  title: "Query"', '  description: "Words to search \\u00e9."']
        said += ['  default: "inbox"', 'Property "folder": ["string","null"]', '  title: "Folder"']
        said += ["  default: null", 'Property "mode": "string"', '  enum: ["fast","full"]']
        said += ['Property "options": "object"']
        said += ['  nested properties: ["depth","inner","other","leaf"]']
        said += ['Property "notes": "string"', "  description: " + cut, CALLABLE + "read."]
        said += [LEFT_OUT + '["folder"]']
        self.assertEqual((self.said, self.asked), (said, ASKED))
        self.assertTrue(all(32 <= ord(character) <= 126 for character in "".join(self.said)))

    def test_activate_replaces_an_older_entry(self):
        self.typed("search_emails", "read", "query folder", "yes")
        self.typed("search_emails", "read", "limit", "yes")
        found = (list(self.entries()), self.entries()["search_emails"]["keys"])
        self.assertEqual(found, (["search_emails"], ["limit"]))

    def test_deactivate(self):
        self.activate("search_emails")
        self.activate("get_email", keys=("email_id",))
        result = self.deactivate_dialog("search_emails", "get_email")
        self.assertError(result, "input_invalid", 2)
        self.assertEqual(sorted(self.entries()), ["get_email", "search_emails"])
        result = self.deactivate_dialog("search_emails", "search_emails")
        data = {"tool": "search_emails", "category": "read", "deactivated": True}
        self.assertEqual(result[1]["data"], data)
        found = (sorted(self.entries()), self.asked, result[2].requests)
        self.assertEqual(found, (["get_email"], ["Type the tool's name to deactivate it: "], []))
        result = self.deactivate_dialog("search_emails", "search_emails")
        self.assertError(result, "not_activated", 3)
        self.assertError(self.run_read(READ, allowed=()), "not_activated", 3)


class Reviews(DraftTestCase, Case):
    def review_draft(self, name, tools):
        argv = ["review", "--tool=" + name, '--args={"body":"Hello"}']
        return self.run_review(argv, *session(tools))

    def test_deactivate_ends_that_tools_reviews(self):
        tools = D.catalog() + [D.save_draft(name="compose_draft")]
        self.activate("compose_draft", "draft", ("body",), tools=tools)
        for name in ("save_draft", "compose_draft"):
            self.assertEqual(self.review_draft(name, tools)[0], 0)
        self.assertEqual(len(self.records("reviews")), 2)
        result = self.deactivate_dialog("save_draft", "save_draft")
        self.assertEqual(result[1]["data"]["category"], "draft")
        self.assertEqual([record["tool"] for record in self.records("reviews")], ["compose_draft"])

    def test_r8_after_a_sign_in_that_became_requested(self):
        tools = replaced("save_draft", description="This tool sends the draft immediately.")
        self.activate("save_draft", "draft", ("body",), tools=tools)
        self.assertEqual(self.review_draft("save_draft", tools)[0], 0)
        self.write_file("token.json", D.requested_record())
        result = self.review_draft("save_draft", tools)
        self.assertError(result, "tool_refused", 3)
        self.assertEqual(result[1]["error"]["reasons"], ["R8:sends"])

    def test_a_review_needs_a_draft_activation(self):
        self.activate("search_emails")
        result = self.run_review(["review", "--tool=search_emails", '--args={"query":"x"}'])
        self.assertError(result, "wrong_category", 3)
        self.assertEqual(result[2].requests, [])


class Readmission(Case):
    def read_with(self, tools, *more):
        return self.run_read(READ, *session(tools, *more))

    def test_the_hash_must_match(self):
        self.activate("search_emails")
        hints = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True}
        inputs = D.schema("search_emails", {"query": {"type": "string"}})
        changes = ({"description": "Search mail."}, {"annotations": hints}, {"inputSchema": inputs})
        for fields in changes:
            result = self.read_with(replaced("search_emails", **fields))
            self.assertError(result, "descriptor_changed", 3)
            self.assertNotIn("tools/call", result[2].methods())
        for fields in ({"title": "Find mail"}, {"outputSchema": {"type": "object"}}):
            result = self.read_with(replaced("search_emails", **fields), answer())
            self.assertEqual((result[0], result[2].methods()[-1]), (0, "tools/call"), result[3])
        self.activate("search_emails", digest="0" * 64)
        self.assertError(self.read_with(None), "descriptor_changed", 3)

    def test_what_the_hash_leaves_out_is_admitted_again(self):
        self.activate("search_emails")
        for fields, reasons in (
            ({"title": "Archive Emails"}, ["R1:archive"]),
            ({"execution": {"taskSupport": "required"}}, ["task_required"]),
            ({"title": "Find \u0435mail"}, ["non_latin_text"]),
        ):
            result = self.read_with(replaced("search_emails", **fields))
            self.assertError(result, "tool_refused", 3)
            found = (result[1]["error"]["reasons"], "tools/call" in result[2].methods())
            self.assertEqual(found, (reasons, False))

    def test_missing_wrong_category_and_not_activated(self):
        self.activate("search_emails")
        result = self.read_with([tool for tool in D.catalog() if tool["name"] != "search_emails"])
        self.assertError(result, "tool_missing", 6)
        self.activate("search_emails", "draft")
        unknown = ["read", "--tool=get_email", '--args={"email_id":"e"}']
        for argv, code in ((READ, "wrong_category"), (unknown, "not_activated")):
            result = self.run_read(argv, allowed=())
            self.assertError(result, code, 3)
            self.assertEqual(result[2].requests, [])

    def test_a_read_tool_without_annotations_needs_the_typed_basis(self):
        self.activate("list_events", keys=("start",), basis="typed")
        argv = ["read", "--tool=list_events", '--args={"start":"2026-10-01"}']
        self.assertEqual(self.run_read(argv, *session(None, answer()))[0], 0)
        self.activate("list_events", keys=("start",), basis="hint")
        result = self.run_read(argv, *session())
        self.assertError(result, "tool_refused", 3)
        self.assertEqual(result[1]["error"]["reasons"], ["read_only_hint"])

    def test_a_changed_tool_list_before_the_call(self):
        self.activate("search_emails")
        changed = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
        page = N.sse_reply(changed, N.message({"tools": D.catalog()}, 2))
        result = self.run_read(READ, N.init_reply(), N.accepted(), page, N.deleted())
        self.assertError(result, "catalog_changed", 2)
        self.assertEqual(result[2].methods(), SESSION_METHODS)


class Output(Case):
    def test_tools_rows_token_block_and_counts(self):
        self.activate("search_emails")
        self.activate("get_email", keys=("email_id",), digest="0" * 64)
        self.activate("list_events", keys=("start",), basis="typed")
        self.activate("save_draft", "draft", ("body",))
        tools = D.catalog() + ["x", D.tool("get item", "Get one item.")]
        code, envelope, _, text = self.run_read(["tools"], *session(tools))
        data, hashes = (
            envelope["data"],
            {tool["name"]: ADMIT.tool_hash(tool) for tool in D.catalog()},
        )
        found = (code, envelope["untrusted"], data["token"], data["blocked"])
        self.assertEqual(found, (0, True, TOKEN, False))
        counts = {"tools": 20, "pages": 1, "admissible": 7, "refused": 13, "unnamed": 2}
        self.assertEqual(data["catalog"], counts)
        rows = {row["name"]: row for row in data["rows"]}
        self.assertEqual([sorted(row) for row in data["rows"]], [ROW_KEYS] * 20)
        for name, admission, activated, basis, current in (
            ("search_emails", "ok", "read", "hint", True),
            ("get_email", "ok", "read", "hint", False),
            ("list_events", "ok", "read", "typed", True),
            ("save_draft", "ok", "draft", None, True),
            ("get_draft", "ok", None, None, None),
            ("get_broken", "refused", None, None, None),
        ):
            row = rows[name]
            found = (row["hash"], row["admission"], row["activated"], row["read_only_basis"])
            self.assertEqual(found, (hashes[name][:16], admission, activated, basis), name)
            self.assertEqual(row["activation_current"], current, name)
        hints = dict(dict.fromkeys(ADMIT.HINTS), destructiveHint=False)
        found = (rows["save_draft"]["annotations"], rows["list_events"]["annotations"])
        self.assertEqual(found, (hints, None))
        self.assertEqual(rows["get_broken"]["reasons"], ["descriptor_invalid", "read_only_hint"])
        found = (data["rows"][18]["reasons"][0], data["rows"][19]["reasons"][0])
        self.assertEqual(found, ("descriptor_invalid", "bad_name"))
        self.assertNotIn("get item", text)

    def test_needs_statement_pages_and_a_requested_token(self):
        self.write_file("token.json", D.requested_record())
        pages = [D.catalog()[:9], D.catalog()[9:] + ["x"]]
        steps = N.session_steps(pages=pages) + [N.deleted()]
        data = self.run_read(["tools"], *steps)[1]["data"]
        counts = {"tools": 19, "pages": 2, "admissible": 6, "refused": 13, "unnamed": 1}
        self.assertEqual(data["catalog"], counts)
        self.assertEqual(data["token"], dict(TOKEN, scope_source="requested"))
        row = [row for row in data["rows"] if row["name"] == "list_events"][0]
        found = (row["admission"], row["reasons"], row["read_only_basis"])
        self.assertEqual(found, ("needs_statement", ["read_only_hint"], None))

    def test_catalog_bounds(self):
        many = [D.tool(f"get_{index:03d}", "Get it.") for index in range(129)]
        for tools in (many, D.catalog() + [D.get_email()]):
            result = self.run_read(["tools"], *session(tools))
            self.assertError(result, "catalog_invalid", 1)
        result = self.run_read(["tools"], *session(many[:128]))
        self.assertEqual(result[1]["data"]["catalog"]["tools"], 128)

    def test_previews_shrink_then_disappear_before_rows_drop(self):
        for name_length, title_length, kept, preview, truncated in (
            (20, 80, 128, 60, False),
            (120, 80, 128, None, False),
            (128, 200, 124, None, True),
        ):
            tools = []
            for index in range(128):
                name = ("get_" + "x" * 128)[: name_length - 4] + f"{index:04d}"
                title = ("Item title " * 20)[:title_length]
                tools.append(D.tool(name, "Get one item. " * 43, title=title))
            code, envelope, _, text = self.run_read(["tools"], *session(tools))
            rows = envelope["data"]["rows"]
            self.assertEqual((code, envelope["truncated"], len(text) < 65536), (0, truncated, True))
            self.assertEqual([row["name"] for row in rows], [tool["name"] for tool in tools[:kept]])
            previews = {len(row["preview"]) if row["preview"] else None for row in rows}
            self.assertEqual(previews, {preview})
            self.assertTrue(all("preview" in row["cut"] for row in rows))
            self.assertEqual(envelope["data"]["catalog"]["tools"], 128)

    def test_describe(self):
        docs = "Docs at https://docs.example/a and password: hunter2 " + "y" * 400
        properties = {"see https://evil.example/x": {"type": "string", "description": docs}}
        properties["query"] = {"type": "string", "enum": ["https://a.example", "inbox"]}
        extra = {"title": "Odd https://t.example", "execution": {"taskSupport": "optional"}}
        odd = D.tool("get_odd", "Get odd things; see www.example.com now.", properties, **extra)
        tools = D.catalog() + [odd]
        self.activate("get_odd", keys=("query",), tools=tools)
        code, envelope, _, text = self.run_read(["describe", "--tool=get_odd"], *session(tools))
        tool = envelope["data"]["tool"]
        self.assertEqual((code, sorted(tool), envelope["data"]["token"]), (0, TOOL_KEYS, TOKEN))
        found = (tool["hash"], tool["admission"], tool["reasons"])
        self.assertEqual(found, (ADMIT.tool_hash(odd), "refused", ["R10:password"]))
        found = (tool["activated"], tool["keys"], tool["read_only_basis"], tool["task_support"])
        self.assertEqual(found, ("read", ["query"], "hint", "optional"))
        found = (tool["title"], tool["description"])
        self.assertEqual(found, ("Odd [link removed]", "Get odd things; see [link removed] now."))
        shown, key = tool["input_schema"]["properties"], "see [link removed]"
        self.assertEqual(sorted(shown), ["query", key])
        self.assertEqual(shown["query"]["enum"], ["[link removed]", "inbox"])
        described = shown[key]["description"]
        self.assertTrue(described.startswith("Docs at [link removed] and password: [removed] yyy"))
        self.assertLessEqual(len(described), 300)
        self.assertIn("/tool/input_schema/properties/" + key, tool["redacted"])
        self.assertEqual(tool["cut"], ["/tool/input_schema/properties/" + key + "/description"])
        self.assertNotIn("example", text)
        self.assertNotIn("hunter2", text)
        self.assertEqual(sorted(envelope["data"]), ["blocked", "session", "token", "tool"])

    def test_describe_states_and_unknown_tools(self):
        tool = self.run_read(["describe", "--tool=list_events"], *session())[1]["data"]["tool"]
        found = (tool["admission"], tool["read_only_basis"], tool["activated"], tool["keys"])
        self.assertEqual(found, ("needs_statement", None, None, None))
        events = ADMIT.tool_hash(D.find(D.catalog(), "list_events"))
        found = (tool["hash"], tool["annotations"], tool["output_schema"])
        self.assertEqual(found, (events, None, "none"))
        self.activate("list_events", keys=("start",), basis="typed")
        tool = self.run_read(["describe", "--tool=list_events"], *session())[1]["data"]["tool"]
        found = (tool["admission"], tool["read_only_basis"], tool["keys"])
        self.assertEqual(found, ("ok", "typed", ["start"]))
        result = self.run_read(["describe", "--tool=get_nothing"], *session())
        self.assertError(result, "tool_unknown", 6)
