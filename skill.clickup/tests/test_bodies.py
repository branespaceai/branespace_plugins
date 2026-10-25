"""The two bodies: exact keys and fixed values, the text, name and status rules, and the size."""

from __future__ import annotations

import json
import unittest

from tests.policy import (
    check_body,
    check_name,
    check_status,
    check_status_choice,
    check_text,
    classify,
)
from tests.support import (
    BODIES,
    MAX_BODY_BYTES,
    MAX_NAME,
    MAX_STATUS,
    MAX_TEXT,
    comment_body,
    compact,
    hidden_characters,
    marked,
    request,
    task_body,
)

_MARKER = "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1"
_OTHER = "8d4e1f0a2b3c4d5e6f708192a3b4c5d6"
# Line and paragraph separators, a non-breaking space and two invisible Hangul fillers: each
# breaks or hides text that the documents call ordinary visible characters.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u202eb",
    "a\u2066b", "a\ue000b", "a\U000e0041b",
    # Default-ignorable marks, variation selectors and the blank Braille pattern, at the edges
    # of each range, and the Khitan small script filler and the musical null notehead.
    "a\u034fb", "a\u17b4b", "a\u17b5b", "a\u180bb", "a\u180fb", "a\ufe00b", "a\ufe0eb",
    "a\U000e0100b", "a\U000e01efb", "a\u2800b", "a\U00016fe4b", "a\U0001d159b",
    # The emoji selector anywhere but right after a visible emoji or symbol.
    "a\ufe0fb", "\ufe0fa", "\u2764\ufe0f\ufe0f", "a\u3164\ufe0f", "\u00e9\ufe0f",
    "e\u0301\ufe0f", "\u0436\ufe0f", "a\u2800\ufe0f",
)
# A space or a line break at the edges of a text, or a line that ends in a space: the review
# cannot show them. Line breaks are allowed only inside a description or comment.
_EDGES = (" a", "a ", " a b", "a b ")
_LINE_EDGES = ("a\n", "\na", "a \nb", "a\n \nb", "a\nb ")
# Words that start with an at sign, which ClickUp might turn into mentions.
_MENTIONS = (
    "@alice", "Ping @alice", "Ping\n@alice", "Ask (@alice)", "x.@alice", "a @ b", "@",
    "\uff20alice", "Ping \ufe6balice", "a\uff20b",
)
# The ASCII double quote, which could make text look like the body's own keys and values in
# the approval dialog, and runs of three spaces or line breaks, which can push the rest of the
# text out of view in the review's fenced blocks that do not wrap.
_QUOTES = ('Say "hi"', '"', 'x","status":"done', 'Plan\n"beta"')
_PADDING = ("a   b", "a    b", "a\n\n\nb", "a\n\n\n\nb", "a  \n\nb")
# Emoji and symbols keep their selector: it shows right after them.
_EMOJI = ("Love \u2764\ufe0f", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f",
          "\u00a9\ufe0f 2026")


def _task(**changes: object) -> str:
    fields = {"name": "Prepare the beta review", "text": "Agenda and owners.",
              "marker": _MARKER, "status": "to do"}
    extra = {key: changes.pop(key) for key in list(changes) if key not in fields}
    fields.update(changes)
    return task_body(**fields, **extra)


def _comment(text: str = "Shipped.", marker: str = _MARKER, **changes: object) -> str:
    return comment_body(text=text, marker=marker, **changes)


def _raw(which: str, /, **changes: object) -> str:
    """A body with whole keys replaced, in the placeholder's key order unless a key is new."""
    body = dict(BODIES[which])
    body.update(changes)
    return compact(body)


def _create(body: str) -> str:
    return check_body("CREATE_TASK", body)


def _post(body: str) -> str:
    return check_body("POST_COMMENT", body)


class AcceptedBodyTests(unittest.TestCase):
    def test_documented_and_filled_bodies_are_accepted(self) -> None:
        names = (
            "x", "n" * MAX_NAME, "Prepare the beta review", "Caf\u00e9 \u201cquoted\u201d \\ 2026",
            "It's 'quoted'", "Two  spaces",
            "Mail alice@example.com", "Fix A&B <now>", "\u0417\u0430\u0434\u0430\u0447\u0430",
            "50% done: #12 (v2)", *_EMOJI,
        )
        texts = (
            "x", "t" * MAX_TEXT, "Line one\nLine two", "First\n\nThird, after a blank line",
            "Indented below:\n  second line", "Tom & Jerry <3 \u201cquotes\u201d it's",
            "Two  spaces and 'single' quotes",
            "Gr\u00fc\u00dfe aus K\u00f6ln \u2013 alice@example.com", "a\\b and a/b",
            "Link: https://example.com/x stays plain text", *_EMOJI,
        )
        statuses = ("to do", "in progress", "Ready for QA", "s" * MAX_STATUS, "\u00e9tape 2")
        for name in names:
            self.assertEqual(_create(_task(name=name)), "CREATE_TASK", name)
        for text in texts:
            self.assertEqual(_create(_task(text=text)), "CREATE_TASK", text)
            self.assertEqual(_post(_comment(text)), "POST_COMMENT", text)
        for status in statuses:
            self.assertEqual(_create(_task(status=status)), "CREATE_TASK", status)
        # The documented placeholders, and the placeholder names in SKILL.md's tails.
        self.assertEqual(_create(compact(BODIES["TASK_BODY"])), "CREATE_TASK")
        self.assertEqual(_post(compact(BODIES["COMMENT_BODY"])), "POST_COMMENT")
        self.assertEqual(_create("TASK_BODY"), "CREATE_TASK")
        self.assertEqual(_post("COMMENT_BODY"), "POST_COMMENT")
        # ASCII-escaped JSON is the same compact body.
        escaped = json.dumps(json.loads(_task(name="Caf\u00e9", text="\u00e9t\u00e9")),
                             separators=(",", ":"))
        self.assertEqual(_create(escaped), "CREATE_TASK")
        for body, form in ((_task(), "CREATE_TASK"), (_comment(), "POST_COMMENT")):
            values = {"LIST_ID": "901200000003"} if form == "CREATE_TASK" else {
                "TASK_ID": "86b1x2y3z"}
            self.assertEqual(classify(request(form, body=body, **values)), form)

    def test_full_texts_fit_one_argument(self) -> None:
        # Written as themselves, the longest name, text and status fit 8,192 bytes even when
        # every character takes four bytes; the kick-start's 10,000 characters do not.
        wide = "\U0001f680"
        full = _task(name=wide * MAX_NAME, text=wide * MAX_TEXT, status=wide * MAX_STATUS)
        self.assertLessEqual(len(full.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(_create(full), "CREATE_TASK")
        # The backslash is the one character left that JSON escapes in a text.
        escapes = _task(name="\\" * MAX_NAME, text="\\" * MAX_TEXT, status="\\" * MAX_STATUS)
        self.assertLessEqual(len(escapes.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(_create(escapes), "CREATE_TASK")
        with self.assertRaisesRegex(AssertionError, "double quote"):
            _create(_task(name='"' * MAX_NAME, text="\\" * MAX_TEXT))
        lines = _comment("a\n" * (MAX_TEXT // 2 - 1) + "aa")
        self.assertEqual(_post(lines), "POST_COMMENT")
        kick_start = _comment("x" * 10000)
        self.assertGreater(len(kick_start.encode("utf-8")), MAX_BODY_BYTES)
        with self.assertRaises(AssertionError):
            _post(kick_start)
        with self.assertRaises(AssertionError):
            _post(_comment("x" * (MAX_TEXT + 1)))
        with self.assertRaises(AssertionError):
            _create(_task(name="x" * (MAX_NAME + 1)))

    def test_body_size_limit_is_exact(self) -> None:
        # Characters outside ASCII written as \u escapes take six bytes each, so only escaped
        # text can reach the byte cap; the cap still binds exactly at 8,192 bytes.
        def escaped(count: int, pad: int) -> str:
            body = json.loads(_task(name="n" * pad, text="\u00e9" * count + "a"))
            return json.dumps(body, separators=(",", ":"))

        # Six name lengths cover every remainder of the six-byte steps.
        count, pad = next((n, p) for p in range(MAX_NAME - 6, MAX_NAME) for n in range(MAX_TEXT)
                          if len(escaped(n, p).encode("utf-8")) == MAX_BODY_BYTES)
        self.assertEqual(len(escaped(count, pad + 1).encode("utf-8")), MAX_BODY_BYTES + 1)
        self.assertEqual(_create(escaped(count, pad)), "CREATE_TASK")
        for body in (escaped(count, pad + 1), escaped(count + 1, pad)):
            with self.assertRaisesRegex(AssertionError, "at most 8192 bytes"):
                _create(body)


class RejectedBodyTests(unittest.TestCase):
    def test_body_shapes_outside_the_forms_are_rejected(self) -> None:
        good = _task()
        parsed = json.loads(good)
        bad = (
            json.dumps(parsed),
            " " + good,
            good + "\n",
            good.replace(":", ": ", 1),
            good[:-1] + ',"notify_all":false}',
            good.replace('"assignees":[]', '"assignees":NaN'),
            good.replace('"custom_item_id":0', '"custom_item_id":Infinity'),
            "[" + good + "]",
            compact(dict(reversed(list(parsed.items())))),
            compact({key: parsed[key] for key in parsed if key != "status"}),
            compact({key: parsed[key] for key in parsed if key != "assignees"}),
            compact({key: parsed[key] for key in parsed if key != "notify_all"}),
            compact({key: parsed[key] for key in parsed if key != "custom_item_id"}),
            compact({key: parsed[key] for key in parsed
                     if key != "check_required_custom_fields"}),
            compact({"description": parsed["description"], "name": parsed["name"],
                     **{key: parsed[key] for key in list(parsed)[2:]}}),
            *(compact({**parsed, key: value}) for key, value in (
                ("due_date", 1790812800000), ("due_date_time", False), ("priority", 2),
                ("tags", ["beta"]), ("custom_fields", [{"id": "x", "value": 1}]),
                ("parent", "86b1x2y3z"), ("markdown_description", "# x"),
                ("markdown_content", "# x"), ("links_to", "86b1x2y3z"),
                ("group_assignees", []), ("archived", False), ("time_estimate", 60000),
                ("points", 3), ("start_date", 1790812800000), ("watchers", []),
            )),
            "TASK",
            "BODY",
            "COMMENT_BODY",
            "{}",
            "{",
            "",
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                _create(text)
        comment = json.loads(_comment())
        bad_comments = (
            compact({"notify_all": False, "comment_text": comment["comment_text"]}),
            compact({"comment_text": comment["comment_text"]}),
            *(compact({**comment, key: value}) for key, value in (
                ("assignee", 183), ("group_assignee", "x"), ("comment", [{"text": "x"}]),
                ("custom_task_ids", True), ("resolved", False),
            )),
            compact({"comment": [{"text": "Shipped."}], "notify_all": False}),
            _task(),
            "TASK_BODY",
        )
        for text in bad_comments:
            with self.assertRaises(AssertionError, msg=text):
                _post(text)

    def test_fixed_values_stay_fixed(self) -> None:
        bad = (
            *(_task(assignees=value) for value in ([183], [0], "[]", None, {}, ["183"])),
            *(_task(notify_all=value) for value in (True, 0, "false", None, [])),
            *(_task(custom_item_id=value) for value in (1, 1001, 0.0, False, "0", None, -0.5)),
            *(_task(check_required_custom_fields=value) for value in (False, 1, "true", None)),
            *(_raw("TASK_BODY", name=value) for value in (None, 5, ["x"], {"text": "x"})),
            *(_raw("TASK_BODY", status=value) for value in (
                None, 1, {"status": "to do"}, ["to do"])),
            *(_raw("TASK_BODY", description=value) for value in (
                None, 5, [{"text": "x"}], {"text": "x"})),
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                _create(text)
        for value in (True, 0, "false", None):
            with self.assertRaises(AssertionError, msg=value):
                _post(_comment(notify_all=value))
        for value in (None, 5, [{"text": "x"}]):
            with self.assertRaises(AssertionError, msg=value):
                _post(_raw("COMMENT_BODY", comment_text=value))

    def test_names_outside_the_rule_are_rejected(self) -> None:
        bad = (
            "", " ", "n" * (MAX_NAME + 1), "a\nb", "a\tb", "a\rb", *_INVISIBLE, *_EDGES,
            *_LINE_EDGES, *_MENTIONS, *_QUOTES, "a   b", "Title [branespace-clickup:" + _MARKER + "]",
            "Copied [BRANESPACE-CLICKUP:00]",
        )
        for name in bad:
            with self.assertRaises(AssertionError, msg=name):
                _create(_task(name=name))

    def test_texts_outside_the_rule_are_rejected(self) -> None:
        bad = (
            "", " ", "   ", "t" * (MAX_TEXT + 1), "a\r\nb", "a\tb", "a\x00b", *_INVISIBLE,
            *_EDGES, *_LINE_EDGES, "a\n\n", "\n\na", " a\nb", *_MENTIONS, *_QUOTES, *_PADDING,
            "Two markers [branespace-clickup:" + _OTHER + "]",
            "Copied [Branespace-ClickUp:00]",
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                _create(_task(text=text))
            with self.assertRaises(AssertionError, msg=text):
                _post(_comment(text))

    def test_markers_outside_the_rule_are_rejected(self) -> None:
        text = "Shipped."
        bad = (
            text,
            text + "\n" + marked("", _MARKER).strip(),
            text + " " + marked("", _MARKER).strip(),
            marked(text, _MARKER) + " ",
            marked(text, _MARKER) + "\n",
            marked(text, _MARKER) + ".",
            marked(text, _MARKER.upper()),
            marked(text, _MARKER[:31]),
            marked(text, _MARKER + "0"),
            marked(text, "g" * 32),
            marked(text, "MARKER"),
            text + "\n\n[brane-clickup:" + _MARKER + "]",
            text + "\n\n(branespace-clickup:" + _MARKER + ")",
            text + "\n\n[branespace-clickup: " + _MARKER + "]",
            marked(text, _MARKER) + "\n\n" + marked("", _OTHER).strip(),
            "\n\n" + marked("", _MARKER).strip(),
            marked(" ", _MARKER),
            marked(text, _MARKER).replace("\n\n", "\n\u2028"),
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _post(_raw("COMMENT_BODY", comment_text=value))
            with self.assertRaises(AssertionError, msg=value):
                _create(_raw("TASK_BODY", name="x", description=value, status="to do"))
        # The placeholder is accepted only whole: a real text never takes the MARKER name.
        for value in ("Shipped.\n\n[branespace-clickup:MARKER]",
                      "TEXT\n\n[branespace-clickup:MARKER] ", "TEXT\n[branespace-clickup:MARKER]"):
            with self.assertRaises(AssertionError, msg=value):
                _post(_raw("COMMENT_BODY", comment_text=value))

    def test_statuses_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "s" * (MAX_STATUS + 1), "to\ndo", *_INVISIBLE, *_EDGES, 'to "do"',
               'to do","assignees":[183],"x":"', "to   do")
        for status in bad:
            with self.assertRaises(AssertionError, msg=status):
                _create(_task(status=status))

    def test_each_layer_refuses_on_its_own(self) -> None:
        # Each check below names the rule that refuses first, so that none of them can be
        # dropped unnoticed.
        layers = (
            (_task()[:-1] + ',"status":"x"}', "repeats a key"),
            (_task().replace('"assignees":[]', '"assignees": []'), "compact"),
            (_raw("TASK_BODY", extra=1), "exactly the keys"),
            (_task(assignees=[183]), "assignees must be"),
            (_task(notify_all=True), "notify_all must be"),
            (_task(custom_item_id=1), "custom_item_id must be"),
            (_task(check_required_custom_fields=False), "check_required_custom_fields must be"),
            (_task(text="Shipped.").replace(_MARKER, _MARKER.upper()), "ends with a blank line"),
            (_task(text="t" * (MAX_TEXT + 1)), "characters before the marker"),
            (_task(text="a\u200bb"), "no control or invisible"),
            (_task(text="a \nb"), "a line that ends in a space"),
            (_task(text="a\n\n"), "starts or ends with a space"),
            (_task(text="Ping @alice"), "starts with an at sign"),
            (_task(text="Copy [branespace-clickup:x"), "holds no marker"),
            (_task(name="Ping @alice"), "starts with an at sign"),
            (_task(name="a\u200bb"), "control or invisible"),
            (_task(name=" a"), "starts or ends with a space"),
            (_task(status="a\u200bb"), "control or invisible"),
            (_task(name='Say "hi"'), "double quote"),
            (_task(text='x","notify_all":true,"y":"'), "double quote"),
            (_task(status='to "do"'), "double quote"),
            (_task(name="a   b"), "three spaces"),
            (_task(text="a\n\n\nb"), "three line breaks"),
            (_task(status="to   do"), "three spaces"),
        )
        for text, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=text):
                _create(text)
        with self.assertRaisesRegex(AssertionError, "does not belong"):
            _post("TASK_BODY")
        with self.assertRaisesRegex(AssertionError, "not JSON"):
            _post('{"comment_text":"x"')

    def test_text_rules_directly(self) -> None:
        check_text("x" * MAX_TEXT)
        check_text("a\nb")
        check_text("a\n\n  b")
        check_text("mail alice@example.com")
        for text in ("", "x" * (MAX_TEXT + 1), "a\rb", "a\x00b", " a", "a ", "a \nb", "a\n",
                     "\na", "@a", "a @b", None, 5, 'a "b"', "a   b", "a\n\n\nb"):
            with self.assertRaises(AssertionError, msg=text):
                check_text(text)
        check_name("NAME")
        check_name("n" * MAX_NAME)
        for name in ("", "n" * (MAX_NAME + 1), "a\nb", "@a", None, 'a"b', "a   b"):
            with self.assertRaises(AssertionError, msg=name):
                check_name(name)
        check_status("STATUS")
        check_status("in progress")
        for status in ("", "a\nb", "s" * (MAX_STATUS + 1), None, 'a"b', "a   b"):
            with self.assertRaises(AssertionError, msg=status):
                check_status(status)

    def test_hidden_characters_directly(self) -> None:
        # Each invisible mark range, at both of its ends, the blank Braille pattern, the Khitan
        # small script filler and the musical null notehead.
        for character in ("\u034f", "\u17b4", "\u17b5", "\u180b", "\u180f", "\ufe00", "\ufe0e",
                          "\U000e0100", "\U000e01ef", "\u2800", "\u3164", "\u2028", "\u00a0",
                          "\U00016fe4", "\U0001d159"):
            self.assertEqual(hidden_characters("a" + character + "b"), [character])
        # Their visible neighbours stay allowed, such as the noteheads around the null one.
        for text in ("a\u034eb", "a\u0350b", "\u17b3", "\u17b6", "\u180a", "\u1810", "\u2801",
                     "\u00e9", "\u2013", "\U0001f680", "\U0001d158", "\U0001d15a"):
            self.assertEqual(hidden_characters(text), [], text)
        # The emoji selector shows only right after a visible emoji or symbol (category So).
        for text in ("\u2764\ufe0f", "x \u2764\ufe0f y", "\u263a\ufe0f\u2764\ufe0f",
                     "\u00a9\ufe0f", "\u2122\ufe0f", "\U0001f680\ufe0f"):
            self.assertEqual(hidden_characters(text), [], text)
        for text, found in (
            ("\ufe0f", ["\ufe0f"]),
            ("\u00e9\ufe0f", ["\ufe0f"]),
            ("e\u0301\ufe0f", ["\ufe0f"]),
            ("\u2194\ufe0f", ["\ufe0f"]),
            ("a\u2800\ufe0f", ["\u2800", "\ufe0f"]),
            ("\n\ufe0f", ["\n", "\ufe0f"]),
            ("\u2764\ufe0f\ufe0f", ["\ufe0f"]),
            ("a\u200b\ufe0f", ["\u200b", "\ufe0f"]),
        ):
            self.assertEqual(hidden_characters(text), found, text)


class StatusChoiceTests(unittest.TestCase):
    """A new task starts in one of the List's statuses, of an active type, as LIST shows them."""

    def _list(self, *statuses: tuple[str, object], archived: object = False) -> dict:
        return {"id": "901200000003", "archived": archived,
                "statuses": [{"status": name, "type": kind, "orderindex": index}
                             for index, (name, kind) in enumerate(statuses)]}

    def test_active_statuses_are_accepted(self) -> None:
        reply = self._list(("to do", "open"), ("in progress", "custom"), ("review", "custom"),
                           ("done", "done"), ("complete", "closed"))
        for status in ("to do", "in progress", "review"):
            check_status_choice(status, reply)
        check_status_choice("to do", {"statuses": [{"status": "to do", "type": "open"}]})

    def test_other_statuses_and_lists_are_rejected(self) -> None:
        reply = self._list(("to do", "open"), ("done", "done"), ("complete", "closed"),
                           ("odd", "unstarted"), ("blank", None), ("twice", "custom"),
                           ("twice", "custom"))
        for status in ("done", "complete", "odd", "blank", "twice", "missing", "To Do",
                       "to do ", "TO DO"):
            with self.assertRaises(AssertionError, msg=status):
                check_status_choice(status, reply)
        for bad in (self._list(("to do", "open"), archived=True), None, [], "list",
                    {"statuses": None}, {"statuses": "to do"}, {"statuses": [["to do"]]}):
            with self.assertRaises(AssertionError, msg=bad):
                check_status_choice("to do", bad)


if __name__ == "__main__":
    unittest.main()
