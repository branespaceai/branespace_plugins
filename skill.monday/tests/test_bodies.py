"""The bodies: exact query texts, typed variables, column values, update bodies and size."""

from __future__ import annotations

import json
import unittest

from tests.policy import (
    _check_variable,
    check_body,
    check_date,
    check_number,
    check_update_text,
    check_values,
    classify,
)
from tests.support import (
    MAX_BODY_BYTES,
    MAX_LONG_TEXT,
    MAX_NAME,
    MAX_REVIEW_TEXT,
    MAX_TEXT,
    MAX_UPDATE,
    QUERIES,
    VARIABLES,
    body,
    compact,
    hidden_characters,
    request,
    update_html,
)

_BOARD = "1234567890"
_ITEM = "2345678901"
# Line and paragraph separators, a non-breaking space and two invisible Hangul fillers: each
# breaks or hides text that the documents call one line of ordinary visible characters.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb",
    # Default-ignorable marks, variation selectors and the blank Braille pattern, at the edges
    # of each range.
    "a\u034fb", "a\u17b4b", "a\u17b5b", "a\u180bb", "a\u180fb", "a\ufe00b", "a\ufe0eb",
    "a\U000e0100b", "a\U000e01efb", "a\u2800b",
    # The emoji selector anywhere but right after a visible emoji or symbol: after an ASCII or
    # non-ASCII letter, a combining accent or another invisible character it shows nothing.
    "a\ufe0fb", "\ufe0fa", "\u2764\ufe0f\ufe0f", "a\u3164\ufe0f", "\u00e9\ufe0f",
    "e\u0301\ufe0f", "\u0436\ufe0f", "a\u2800\ufe0f",
)
# A space or a line break at the edges of a text, or a line that ends in a space: the review
# cannot show them. Line breaks are allowed only in long text values and update texts.
_EDGES = (" a", "a ", " a b", "a b ")
_LINE_EDGES = ("a\n", "\na", "a \nb", "a\n \nb", "a\nb ")
# The ASCII double quote, which could make text look like the body's own keys and values in
# the approval dialog, a backslash, which inside VALUES could hide which `\"` is a quote of the
# documented shapes, and runs of three spaces or line breaks, which can push the rest of the
# text out of view in the review's fenced blocks that do not wrap.
_QUOTES = ('Say "hi"', '"', 'x","values":"', 'x\\",\\"status\\":{\\"index\\":3}')
_BACKSLASHES = ("a\\b", "\\", "C:\\temp", "end\\")
_SPACES = ("a   b", "a    b", "Two   spaces here")
_LINE_BREAKS = ("a\n\n\nb", "a\n\n\n\nb", "x\n\n\ny z")
# Emoji and symbols keep their selector: it shows right after them.
_EMOJI = (
    "Love \u2764\ufe0f", "\u2764\ufe0f first", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f",
    "\u00a9\ufe0f 2026", "Brand\u2122\ufe0f",
)


def _change(values: object) -> str:
    text = values if isinstance(values, str) else compact(values)
    return body("CHANGE", board=_BOARD, item=_ITEM, values=text)


def _create(values: object) -> str:
    text = values if isinstance(values, str) else compact(values)
    return body("CREATE", board=_BOARD, group="topics", name="New item", values=text)


def _update(html: str) -> str:
    return body("POST_UPDATE", item=_ITEM, body=html)


def _raw(form: str, variables: dict, query: str | None = None) -> str:
    return compact({"query": QUERIES[form] if query is None else query, "variables": variables})


class AcceptedBodyTests(unittest.TestCase):
    def test_documented_and_filled_bodies_are_accepted(self) -> None:
        good = (
            ("CHECK", body("CHECK")),
            ("BOARDS", body("BOARDS", page=1)),
            ("BOARDS", body("BOARDS", page=1000)),
            ("BOARD", body("BOARD", board=["1"])),
            ("BOARD", body("BOARD", board=["9" * 20])),
            ("ITEMS", body("ITEMS", board=[_BOARD])),
            ("NEXT_ITEMS", body("NEXT_ITEMS", cursor="a")),
            ("NEXT_ITEMS", body("NEXT_ITEMS", cursor="a" * 4096)),
            ("NEXT_ITEMS", body("NEXT_ITEMS", cursor="MSw5Nz+/=:!#$%&'()*,.;<>?@[]^_`{|}~-")),
            ("ITEM", body("ITEM", item=[_ITEM])),
            ("SUBITEMS", body("SUBITEMS", item=[_ITEM])),
            ("UPDATES", body("UPDATES", item=[_ITEM], page=2)),
            ("ASSETS", body("ASSETS", item=[_ITEM])),
            ("CHANGE", _change({"name": "Launch checklist v2"})),
            ("CHANGE", _change({"text": "Owner: Alice"})),
            ("CHANGE", _change({"text0": "t" * 1000})),
            ("CHANGE", _change({"numbers": "42.5", "numbers3": "-7"})),
            ("CHANGE", _change({"long_text": {"text": "Line one\nLine two"}})),
            ("CHANGE", _change({"long_text": {"text": "l" * 2000}})),
            ("CHANGE", _change({"status": {"index": 0}})),
            ("CHANGE", _change({"status": {"index": 9999}})),
            ("CHANGE", _change({"date4": {"date": "2026-10-15"}})),
            ("CHANGE", _change({"date4": {"date": "2028-02-29"}})),
            ("CHANGE", _change({"checkbox": {"checked": "true"}})),
            ("CHANGE", _change({"checkbox": None, "numbers": None, "text": None,
                                "long_text": None, "status": None, "date4": None})),
            ("CHANGE", _change({f"col_{n}": "v" for n in range(12)})),
            ("CHANGE", _change({"text_mk1abc-23": "Caf\u00e9 \u201cquoted\u201d / 2026"})),
            ("CHANGE", _change({"text": "It's 'quoted'", "name": "Two  spaces",
                                "long_text": {"text": "First\n\nThird, after a blank line"}})),
            ("CREATE_NAME", body("CREATE_NAME", board=_BOARD, group="topics",
                                 name="Path a\\b \u201cdraft\u201d")),
            ("CREATE", _create({"status": {"index": 1}, "text": "Owner: Alice"})),
            ("CREATE", _create({"date4": {"date": "2026-10-15"}})),
            ("CREATE_NAME", body("CREATE_NAME", board=_BOARD, group="new_group-29179",
                                 name="Collect launch feedback")),
            ("CREATE_NAME", body("CREATE_NAME", board=_BOARD, group="topics", name="n" * 255)),
            ("POST_UPDATE", _update(update_html("Done."))),
            ("POST_UPDATE", _update(update_html("Tom & Jerry <3 \"quotes\" it's\nNext line"))),
            ("POST_UPDATE", _update(update_html("First\n\nThird, after a blank line"))),
            ("POST_UPDATE", _update(update_html("Gr\u00fc\u00dfe aus K\u00f6ln \u2013 @alice"))),
            ("POST_UPDATE", _update(update_html("a&b; &amp; literal <br> text"))),
            ("POST_UPDATE", _update(update_html("Indented below:\n  second line"))),
            ("CHANGE", _change({"long_text": {"text": "Line one\n  indented"}})),
            *(("CHANGE", _change({"name": text, "text": text, "long_text": {"text": text}}))
              for text in _EMOJI),
            *(("CREATE_NAME", body("CREATE_NAME", board=_BOARD, group="topics", name=text))
              for text in _EMOJI),
            *(("POST_UPDATE", _update(update_html(text + "\n" + text))) for text in _EMOJI),
        )
        for form, text in good:
            self.assertEqual(check_body(text), form, text)
            self.assertEqual(classify(request(form, **json.loads(text)["variables"])), form)
        # ASCII-escaped JSON is the same compact body, also inside the values string.
        escaped = json.dumps({"query": QUERIES["CHANGE"], "variables": {
            "board": _BOARD, "item": _ITEM,
            "values": json.dumps({"text": "Caf\u00e9"}, separators=(",", ":"))}},
            separators=(",", ":"))
        self.assertEqual(check_body(escaped), "CHANGE")

    def test_body_size_limit_is_exact(self) -> None:
        # Within the cap of 3,000 characters, only characters of three or four bytes, such as
        # emoji, reach the body's 8,192 bytes.
        def change_body(count: int) -> str:
            return _change({"long0": {"text": "\U0001f600" * 1900},
                            "long1": {"text": "y" * count}})

        count = next(n for n in range(1, MAX_REVIEW_TEXT - 1900)
                     if len(change_body(n).encode("utf-8")) == MAX_BODY_BYTES)
        self.assertEqual(len(change_body(count + 1).encode("utf-8")), MAX_BODY_BYTES + 1)
        self.assertEqual(check_body(change_body(count)), "CHANGE")
        with self.assertRaises(AssertionError):
            check_body(change_body(count + 1))

    def test_a_full_update_fits_the_argument(self) -> None:
        # 1,000 characters fit even when each is written as a six-byte escape, or as a
        # four-byte character; the kick-start's 5,000 do not.
        for text in ('"' * MAX_UPDATE, "'" * MAX_UPDATE, "\U0001f600" * MAX_UPDATE,
                     "a\n" * (MAX_UPDATE // 2 - 1) + "aa"):
            update = _update(update_html(text))
            self.assertLessEqual(len(update.encode("utf-8")), MAX_BODY_BYTES)
            self.assertEqual(check_body(update), "POST_UPDATE")
        kick_start = _update(update_html('"' * 5000))
        self.assertGreater(len(kick_start.encode("utf-8")), MAX_BODY_BYTES)
        with self.assertRaises(AssertionError):
            check_body(_update(update_html("a" * (MAX_UPDATE + 1))))

    def test_names_and_texts_of_one_change_fit_its_review(self) -> None:
        # At most 3,000 characters of names and texts in one change, so that its review fits what
        # Branespace passes on to later turns; numbers values do not count.
        full = {"long_text": {"text": "l" * MAX_LONG_TEXT}, "text": "t" * MAX_TEXT}
        self.assertEqual(sum((MAX_LONG_TEXT, MAX_TEXT)), MAX_REVIEW_TEXT)
        self.assertEqual(check_body(_change(full)), "CHANGE")
        self.assertEqual(check_body(_change({**full, "numbers": "123456789012"})), "CHANGE")
        name = "n" * MAX_NAME
        create = body("CREATE", board=_BOARD, group="topics", name=name, values=compact({
            "long_text": {"text": "l" * MAX_LONG_TEXT}, "text": "t" * (MAX_TEXT - MAX_NAME)}))
        self.assertEqual(check_body(create), "CREATE")
        over = (
            _change({**full, "name": "x"}), _change({**full, "text2": "x"}),
            _change({"long0": {"text": "l" * MAX_LONG_TEXT}, "long1": {"text": "l" * 1001}}),
            body("CREATE", board=_BOARD, group="topics", name=name, values=compact({
                "long_text": {"text": "l" * MAX_LONG_TEXT},
                "text": "t" * (MAX_TEXT - MAX_NAME + 1)})),
        )
        for text in over:
            with self.assertRaisesRegex(AssertionError, "at most 3000 characters", msg=text[:80]):
                check_body(text)


class RejectedBodyTests(unittest.TestCase):
    def test_body_shapes_outside_the_form_are_rejected(self) -> None:
        good = body("ITEM", item=[_ITEM])
        parsed = json.loads(good)
        bad = (
            json.dumps(parsed),
            " " + good,
            good + "\n",
            good.replace(":", ": ", 1),
            compact({"variables": parsed["variables"], "query": parsed["query"]}),
            compact({**parsed, "operationName": "BraneItem"}),
            compact({**parsed, "extensions": {"persistedQuery": {}}}),
            compact({"query": parsed["query"]}),
            compact({"query": parsed["query"], "variables": None}),
            compact({"query": parsed["query"], "variables": [["2345678901"]]}),
            "[" + good + "]",
            good[:-1] + ',"variables":{}}',
            good.replace('"2345678901"', "NaN"),
            good.replace('"2345678901"', "Infinity"),
            good.replace("BraneItem", "Brane\\u0049tem"),
            "BODY",
            "ITEM",
            "{}",
            "{",
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                check_body(text)

    def test_query_texts_outside_the_documents_are_rejected(self) -> None:
        def with_query(form: str, old: str, new: str) -> str:
            query = QUERIES[form]
            self.assertIn(old, query)
            return _raw(form, VARIABLES[form], query.replace(old, new, 1))

        bad = (
            with_query("CHECK", "query BraneCheck", "query  BraneCheck"),
            with_query("CHECK", "query BraneCheck", "query BraneCheckX"),
            with_query("CHECK", "query BraneCheck", "query"),
            with_query("CHECK", "{ me {", "{ who: me {"),
            with_query("CHECK", "me { id", "me { email id"),
            with_query("CHECK", "{ me {", "{ __schema { types { name } } me {"),
            with_query("CHECK", "me { id", "me @include(if: true) { id"),
            with_query("CHECK", " }", " } } query BraneOther { me { id }"),
            with_query("BOARDS", "limit: 25", "limit: 500"),
            with_query("BOARDS", "state: active", "state: all"),
            with_query("BOARDS", "state: active", "state: active, hierarchy_types: [multi_level]"),
            with_query("BOARD", "settings", "settings_str"),
            with_query("ITEM", "exclude_nonactive: true", "exclude_nonactive: false"),
            with_query("ITEM", "value } } }", "value } url email } }"),
            with_query("ASSETS", "created_at", "created_at public_url"),
            with_query("ASSETS", "created_at", "created_at url url_thumbnail"),
            with_query("UPDATES", "text_body", "body"),
            with_query("UPDATES", "limit: 25", "limit: 100"),
            with_query("CHANGE", "create_labels_if_missing: false", "create_labels_if_missing: true"),
            with_query("CHANGE", "change_multiple_column_values", "change_simple_column_value"),
            with_query("CHANGE", "{ id }", "{ id name column_values { id value } }"),
            with_query("CREATE", ", create_labels_if_missing: false", ""),
            with_query("CREATE_NAME", "item_name: $name)",
                       "item_name: $name, position_relative_method: before_at)"),
            with_query("POST_UPDATE", "body: $body)", "body: $body, mentions_list: [])"),
            with_query("POST_UPDATE", "item_id: $item,", "parent_id: $item,"),
            _raw("CHECK", {}, "mutation BraneDelete { delete_item(item_id: 1) { id } }"),
            _raw("CHECK", {}, "{ me { id } }"),
            _raw("CHECK", {}, "query BraneCheck { me { id name account { id name } } version { "
                               "kind value } }\n"),
            _raw("ITEM", VARIABLES["ITEM"], QUERIES["ITEM"].replace("$item", '"123"').replace(
                "($item: [ID!]!) ", "")),
            _raw("CHECK", {}, QUERIES["ITEM"]),
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                check_body(text)

    def test_variables_outside_the_documents_are_rejected(self) -> None:
        bad = (
            _raw("CHECK", {"page": 1}),
            _raw("BOARDS", {}),
            _raw("BOARDS", {"page": 1, "limit": 500}),
            _raw("UPDATES", {"page": 1, "item": [_ITEM]}),
            _raw("CHANGE", {"item": _ITEM, "board": _BOARD, "values": "VALUES"}),
            # IDs: strings of 1 to 20 digits, in a one-element list where the type is a list.
            *(body("ITEM", item=[value]) for value in (
                2345678901, "0123", "abc", "1" * 21, "", "12 34", "-1", "1.0", "\u0661\u0662",
                None)),
            body("ITEM", item=[_ITEM, _ITEM]),
            body("ITEM", item=[]),
            body("ITEM", item=_ITEM),
            body("BOARD", board=[[_BOARD]]),
            body("CHANGE", board=[_BOARD], item=_ITEM, values="VALUES"),
            body("CHANGE", board=_BOARD, item=int(_ITEM), values="VALUES"),
            body("CHANGE", board="ITEM_ID", item=_ITEM, values="VALUES"),
            # Pages from 1 to 1,000, as whole numbers.
            *(body("BOARDS", page=value) for value in (0, -1, 1001, "1", 1.0, True, None)),
            body("UPDATES", item=[_ITEM], page=0),
            # Cursors: printable ASCII without spaces, quotes or backslashes.
            *(body("NEXT_ITEMS", cursor=value) for value in (
                "", "a b", 'a"b', "a\\b", "a\nb", "caf\u00e9", "a" * 4097, None, 5)),
            # Group IDs from BOARD.
            *(body("CREATE_NAME", board=_BOARD, group=value, name="x") for value in (
                "", "a b", "a/b", "g" * 129, "t\u00f6pics", 5, "a+b")),
            # Item names: one line of 1 to 255 visible characters.
            *(body("CREATE_NAME", board=_BOARD, group="topics", name=value) for value in (
                "", " ", "n" * 256, "a\nb", "a\tb", "Hidden\u200bname", "Bidi\u202ename", None,
                *_INVISIBLE, *_EDGES, *_LINE_EDGES, *_QUOTES, *_SPACES)),
            *(body("CREATE", board=_BOARD, group="topics", name=value, values='{"text":"x"}')
              for value in (*_QUOTES, *_SPACES)),
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                check_body(text)

    def test_column_values_outside_the_rules_are_rejected(self) -> None:
        bad = (
            # The string itself.
            "{}",
            "[]",
            "null",
            '"text"',
            '{"text": "x"}',
            '{"text":"x","text":"y"}',
            compact({f"col_{n}": "v" for n in range(13)}),
            # Column IDs.
            {"a b": "x"}, {"": "x"}, {"c" * 129: "x"}, {"col/1": "x"}, {"col.1": "x"},
            # Names.
            {"name": None}, {"name": ""}, {"name": "n" * 256}, {"name": "a\nb"},
            {"name": {"text": "x"}}, *({"name": text} for text in _INVISIBLE),
            *({"name": text} for text in (*_EDGES, *_LINE_EDGES)),
            *({"name": text} for text in (*_QUOTES, *_BACKSLASHES, *_SPACES)),
            # Text and numbers: never "", one line, visible characters, no space at the edges.
            {"text": ""}, {"numbers": ""}, {"text": " "}, {"text": "t" * 1001},
            {"text": "a\nb"}, {"text": "Hidden\u200bspace"}, {"text": "Tag\U000e0041char"},
            *({"text": text} for text in (*_INVISIBLE, *_EDGES, *_LINE_EDGES)),
            *({"text": text} for text in (*_QUOTES, *_BACKSLASHES, *_SPACES)),
            {"numbers": " 42"}, {"numbers": "42 "},
            {"numbers": 42}, {"numbers": 42.5}, {"numbers": True}, {"numbers": [1]},
            # Long text.
            {"long_text": {"text": ""}}, {"long_text": {"text": "l" * 2001}},
            {"long_text": {"text": "a\r\nb"}}, {"long_text": {"text": "Private\ue000use"}},
            {"long_text": {"text": None}}, {"long_text": {"text": "x", "extra": 1}},
            *({"long_text": {"text": text}} for text in (*_INVISIBLE, *_EDGES, *_LINE_EDGES)),
            *({"long_text": {"text": text}}
              for text in (*_QUOTES, *_BACKSLASHES, *_SPACES, *_LINE_BREAKS)),
            # Status by label ID only.
            {"status": {"label": "Done"}}, {"status": {"index": "1"}}, {"status": {"index": -1}},
            {"status": {"index": 10000}}, {"status": {"index": True}}, {"status": {"index": 1.0}},
            {"status": {"index": 1, "label": "Done"}}, {"status": {}},
            {"status": {"labels": ["Done"]}},
            # Dates without a time.
            {"date4": {"date": "2026-02-30"}}, {"date4": {"date": "2026-1-5"}},
            {"date4": {"date": "15.10.2026"}}, {"date4": {"date": "2026-10-15T09:00:00"}},
            {"date4": {"date": "2026-10-15", "time": "09:00:00"}}, {"date4": {"date": None}},
            # Checkbox: checked with "true", cleared with null.
            {"checkbox": {"checked": "false"}}, {"checkbox": {"checked": True}},
            {"checkbox": {"checked": "TRUE"}}, {"checkbox": {"checked": "true", "x": 1}},
            # Other column types.
            {"people": {"personsAndTeams": [{"id": 1, "kind": "person"}]}},
            {"dropdown": {"labels": ["a"]}}, {"link": {"url": "https://x.example", "text": "x"}},
            {"connect": {"item_ids": [1]}}, {"tags": {"tag_ids": [1]}},
            {"email": {"email": "a@x.example", "text": "a"}}, {"rating": {"rating": 5}},
            {"timeline": {"from": "2026-10-01", "to": "2026-10-02"}}, {"files": {"clear_all": True}},
        )
        for values in bad:
            with self.assertRaises(AssertionError, msg=values):
                check_body(_change(values))
        for values in ({"name": "New"}, {"text": None}, {"status": None, "text": "x"}):
            with self.assertRaises(AssertionError, msg=values):
                check_body(_create(values))
        self.assertEqual(check_body(_change({"name": "New"})), "CHANGE")
        # The values are one JSON string, never an object in the variables.
        with self.assertRaises(AssertionError):
            check_body(body("CHANGE", board=_BOARD, item=_ITEM, values={"text": "x"}))
        self.assertEqual(check_body(_create({"text": "x"})), "CREATE")

    def test_update_bodies_outside_the_rule_are_rejected(self) -> None:
        bad = (
            "Done.",
            "<p>Done.",
            "Done.</p>",
            "<p></p>",
            "<p> </p>",
            "<p><br></p>",
            "<p><b>Done</b></p>",
            '<p><a href="https://x.example">link</a></p>',
            "<p>Done.</p><p>Again.</p>",
            "<p>Line<br/>two</p>",
            "<p>Line\ntwo</p>",
            "<p>Tom & Jerry</p>",
            "<p>&nbsp;</p>",
            "<p>it&#39;s</p>",
            "<p>&AMP;</p>",
            '<p>say "hi"</p>',
            "<p>it's</p>",
            "<p>a > b</p>",
            "<p>Hidden\u200bspace</p>",
            "<p>Bidi\u202eoverride</p>",
            "<p>Windows\r<br>line</p>",
            *(f"<p>{text}</p>" for text in _INVISIBLE),
            *(update_html(text) for text in (*_EDGES, *_LINE_EDGES, *_SPACES, *_LINE_BREAKS)),
            "<p>a<br></p>",
            "<p><br>a</p>",
            "<p>a <br>b</p>",
            "<p>" + "a" * (MAX_UPDATE + 1) + "</p>",
            "<P>Done.</P>",
        )
        for html in bad:
            with self.assertRaises(AssertionError, msg=html):
                check_body(_update(html))

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The round trip through update_html() and the compact re-serialization would refuse
        # these too; each check below names the rule that refuses first, so that none of them
        # can be dropped unnoticed.
        layers = (
            (_update("<p><b>x</b></p>"), "no markup but <p> and <br>"),
            (_update('<p>say "hi"</p>'), "no markup but <p> and <br>"),
            (_update("<p>Tom & Jerry</p>"), "starts one of the five escapes"),
            (_update("<p>&nbsp;</p>"), "starts one of the five escapes"),
            (_update("<p>Line\ntwo</p>"), "exact escaped form"),
            (body("ITEM", item=["2345678901"])[:-1] + ',"variables":{}}', "repeats a key"),
            (_change('{"text":"x","text":"y"}'), "repeats a key"),
            (_change('{"text":"x"}').replace('\\"x\\"', '\\"x\\" '), "compact"),
            (body("CREATE_NAME", board=_BOARD, group="topics", name='Say "hi"'), "double quote"),
            (_change({"text": 'x","status":{"index":3},"y":"'}), "double quote"),
            (_change({"long_text": {"text": 'a "b"'}}), "double quote"),
            (_change({"name": "a\\b"}), "no backslash"),
            (_change({"text": "C:\\temp"}), "no backslash"),
            (_change({"long_text": {"text": "end\\"}}), "no backslash"),
            (body("CREATE_NAME", board=_BOARD, group="topics", name="a   b"), "three spaces"),
            (_change({"text": "a   b"}), "three spaces"),
            (_change({"long_text": {"text": "a\n\n\nb"}}), "three line breaks"),
            (_update(update_html("a\n\n\nb")), "three line breaks"),
            (_update(update_html("a   b")), "three spaces"),
        )
        for text, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=text):
                check_body(text)
        # The hidden-character rule itself refuses separators, non-ASCII spaces and fillers.
        for text in _INVISIBLE:
            for value in (body("CREATE_NAME", board=_BOARD, group="topics", name=text),
                          _change({"name": text}), _change({"text": text}),
                          _change({"long_text": {"text": text}}), _update(f"<p>{text}</p>")):
                with self.assertRaisesRegex(AssertionError, "invisible characters", msg=value):
                    check_body(value)
        # The edge rule refuses a space at the start or end of a name or text, and a line break
        # at either end of a long text or an update; the line rule refuses a line that ends in
        # a space inside them.
        for text in _EDGES:
            for value in (body("CREATE_NAME", board=_BOARD, group="topics", name=text),
                          _change({"name": text}), _change({"text": text}),
                          _change({"numbers": text.replace("a", "1").replace("b", "2")}),
                          _change({"long_text": {"text": text}}), _update(update_html(text))):
                with self.assertRaisesRegex(AssertionError, "starts or ends with a space",
                                            msg=value):
                    check_body(value)
        for text in ("a\n", "\na", "a\n\n", " a\nb"):
            for value in (_change({"long_text": {"text": text}}), _update(update_html(text))):
                with self.assertRaisesRegex(AssertionError, "starts or ends with a space",
                                            msg=value):
                    check_body(value)
        for text in ("a \nb", "a\n \nb", "a  \n\nb"):
            for value in (_change({"long_text": {"text": text}}), _update(update_html(text))):
                with self.assertRaisesRegex(AssertionError, "a line that ends in a space",
                                            msg=value):
                    check_body(value)
        # Every declared type has a rule; a type without one is refused, not passed.
        for name, kind in (("limit", "Int!"), ("page", "Int"), ("values", "String!"),
                           ("board", "[ID]"), ("cursor", "ID!"), ("group", "[ID!]!")):
            with self.assertRaisesRegex(AssertionError, "no rule", msg=(name, kind)):
                _check_variable("BOARDS", name, kind, 1)

    def test_value_and_text_rules_directly(self) -> None:
        for number in ("42.5", "-3", "0", "123456789012", "1.123456", "-0.5"):
            check_number(number)
        for number in ("", "1e5", "1,000", "1234567890123", "1.1234567", "+1", " 1", "NaN",
                       ".5", "5.", 42):
            with self.assertRaises(AssertionError, msg=number):
                check_number(number)
        check_date("2026-10-15")
        for date in ("2026-13-01", "2026-00-10", "26-10-15", "2026-10-15 ", 20261015):
            with self.assertRaises(AssertionError, msg=date):
                check_date(date)
        check_update_text("x" * MAX_UPDATE)
        check_update_text("a\nb")
        check_update_text("a\n\n  b")
        for text in ("", "x" * (MAX_UPDATE + 1), "a\rb", "a\x00b", " a", "a ", "a \nb",
                     "a\n", "\na", "a   b", "a\n\n\nb"):
            with self.assertRaises(AssertionError, msg=text):
                check_update_text(text)
        check_update_text('Say "hi" and C:\\temp')
        check_values("VALUES", create=True)
        with self.assertRaises(AssertionError):
            check_values({"text": "x"}, create=False)

    def test_hidden_characters_directly(self) -> None:
        # Each invisible mark range, at both of its ends, and the blank Braille pattern.
        for character in ("\u034f", "\u17b4", "\u17b5", "\u180b", "\u180f", "\ufe00", "\ufe0e",
                          "\U000e0100", "\U000e01ef", "\u2800", "\u3164", "\u2028", "\u00a0"):
            self.assertEqual(hidden_characters("a" + character + "b"), [character])
        # Their visible neighbours stay allowed.
        for text in ("a\u034eb", "a\u0350b", "\u17b3", "\u17b6", "\u180a", "\u1810", "\u2801",
                     "\u00e9", "\u2013", "\U0001f680"):
            self.assertEqual(hidden_characters(text), [], text)
        # The emoji selector shows only right after a visible emoji or symbol (category So).
        for text in ("\u2764\ufe0f", "x \u2764\ufe0f y", "\u263a\ufe0f\u2764\ufe0f",
                     "\u00a9\ufe0f", "\u2122\ufe0f", "\U0001f680\ufe0f"):
            self.assertEqual(hidden_characters(text), [], text)
        # After a letter, a combining accent or a symbol of another category it shows nothing.
        for text, found in (
            ("\ufe0f", ["\ufe0f"]),
            ("\u00e9\ufe0f", ["\ufe0f"]),
            ("e\u0301\ufe0f", ["\ufe0f"]),
            ("\u0436\ufe0f", ["\ufe0f"]),
            ("\u2194\ufe0f", ["\ufe0f"]),
            ("a\u2800\ufe0f", ["\u2800", "\ufe0f"]),
            ("a\ufe0f", ["\ufe0f"]),
            (" \ufe0f", ["\ufe0f"]),
            ("\n\ufe0f", ["\n", "\ufe0f"]),
            ("\u2764\ufe0f\ufe0f", ["\ufe0f"]),
            ("a\u3164\ufe0f", ["\u3164", "\ufe0f"]),
            ("a\u200b\ufe0f", ["\u200b", "\ufe0f"]),
            ("a\ufe0e\ufe0f", ["\ufe0e", "\ufe0f"]),
        ):
            self.assertEqual(hidden_characters(text), found, text)


if __name__ == "__main__":
    unittest.main()
