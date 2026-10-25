"""The four bodies: fixed keys and values, the note and title rules, and the size limits."""

from __future__ import annotations

import copy
import json
import unittest

from tests.policy import check_note, check_title, classify
from tests.support import (
    API,
    BODIES,
    MAX_BODY_BYTES,
    MAX_NOTE,
    MAX_SEGMENT,
    PREFIX,
    SORT,
    compact,
    paragraph,
    split_note,
)

_CONFIG = "/Users/alice/.config/brane-notion/notion.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:15], _CONFIG, *PREFIX[16:])
_PAGE = "59833787-2cf9-4fdf-8782-e53db20768a5"
_SOURCE = "1f2e3d4c-5b6a-4798-8a7b-6c5d4e3f2a1b"
_CURSOR = "c02fc1d3-db8b-45c5-a222-27595b15aea7"
_MARKER = "[branespace-notion:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]"
_NOTE = "Decision: the beta ships on Friday.\nOwner: Alice.\n\n" + _MARKER
_ROUTES = {
    "SEARCH_BODY": ((), API + "search"),
    "QUERY_BODY": ((), API + f"data_sources/{_SOURCE}/query"),
    "NOTE_BODY": (("-X", "PATCH"), API + f"blocks/{_PAGE}/children"),
    "CHILD_PAGE_BODY": ((), API + "pages"),
}
# The ASCII double quote, which could make text look like the body's own keys and values in the
# approval dialog, and runs of three spaces or line breaks, which can push the rest of the text
# out of view in the review's fenced blocks that do not wrap.
_QUOTES = ('Say "hi"', '"', 'x","filter":{"property":"object","value":"page"},"y":"',
           'Plan "beta"')
_PADDING = ("a   b", "a    b", "a\n\n\nb", "a\n\n\n\nb", "a  \n\n\nb")


def _post(name: str, body: dict | str, head: tuple[str, ...] = _HEAD) -> tuple[str, ...]:
    options, url = _ROUTES[name]
    text = body if isinstance(body, str) else compact(body)
    return (*head, *options, "--json", text, url)


def _note(*segments: str) -> dict:
    return {"children": [paragraph(*segments)], "position": {"type": "end"}}


def _child(title: str = "Weekly review", *segments: str) -> dict:
    return {
        "parent": {"page_id": _PAGE},
        "properties": {"title": {"title": [{"type": "text", "text": {"content": title}}]}},
        "children": [paragraph(*(segments or (_NOTE,)))],
    }


def _body(name: str, **changes: object) -> dict:
    body = copy.deepcopy(BODIES[name])
    body.update(changes)
    return body


def _without(name: str, key: str) -> dict:
    return {k: v for k, v in BODIES[name].items() if k != key}


class AcceptedBodyTests(unittest.TestCase):
    def test_documented_and_filled_bodies_are_accepted(self) -> None:
        search = _body("SEARCH_BODY", query="Project plan")
        good = (
            ("SEARCH_BODY", search),
            ("SEARCH_BODY", {**search, "filter": {"property": "object", "value": "data_source"}}),
            ("SEARCH_BODY", _without("SEARCH_BODY", "query")),
            ("SEARCH_BODY", {**search, "start_cursor": _CURSOR}),
            ("SEARCH_BODY", _body("SEARCH_BODY", query="q" * 200)),
            ("SEARCH_BODY", _body("SEARCH_BODY", query="Caf\u00e9 \u201cplan\u201d \\ 2026")),
            ("SEARCH_BODY", _body("SEARCH_BODY", query="Bob's 'plan'")),
            ("QUERY_BODY", BODIES["QUERY_BODY"]),
            ("QUERY_BODY", {"filter": {"property": "title", "title": {"contains": "launch"}},
                            **BODIES["QUERY_BODY"]}),
            ("QUERY_BODY", {"filter": {"property": "title", "title": {"contains": "Bob's"}},
                            **BODIES["QUERY_BODY"], "start_cursor": _CURSOR}),
            ("QUERY_BODY", {**BODIES["QUERY_BODY"], "start_cursor": _CURSOR}),
            ("NOTE_BODY", _note(_NOTE)),
            ("NOTE_BODY", _note("x\n\n" + _MARKER)),
            ("NOTE_BODY", _note(*split_note("a" * MAX_NOTE + "\n\n" + _MARKER))),
            ("NOTE_BODY", _note("First part. ", "Second part.\n\n" + _MARKER[:10], _MARKER[10:])),
            ("NOTE_BODY", _note("Line one\n\nLine two\n\n" + _MARKER)),
            ("NOTE_BODY", _note("Gr\u00fc\u00dfe aus K\u00f6ln \u2013 \u00e9t\u00e9\n\n" + _MARKER)),
            ("NOTE_BODY", _note("Tom & Jerry \u201cquotes\u201d it's, two  spaces\n\n" + _MARKER)),
            ("CHILD_PAGE_BODY", _child()),
            ("CHILD_PAGE_BODY", _child("t" * 200)),
            ("CHILD_PAGE_BODY", _child("It's the \u201cbeta\u201d  review")),
            ("CHILD_PAGE_BODY",
             _child("Weekly review", *split_note("b" * MAX_NOTE + "\n\n" + _MARKER))),
        )
        forms = {"SEARCH_BODY": "search", "QUERY_BODY": "query rows", "NOTE_BODY": "append note",
                 "CHILD_PAGE_BODY": "create child page"}
        for name, body in good:
            self.assertEqual(classify(_post(name, body)), forms[name], body)
        # The documents' placeholders, which go only with the placeholder curl and key file.
        placeholders = (
            ("SEARCH_BODY", BODIES["SEARCH_BODY"]),
            ("SEARCH_BODY", {**_without("SEARCH_BODY", "query"), "start_cursor": "CURSOR"}),
            ("QUERY_BODY", {"filter": {"property": "title", "title": {"contains": "TEXT"}},
                            **BODIES["QUERY_BODY"], "start_cursor": _CURSOR}),
            ("NOTE_BODY", BODIES["NOTE_BODY"]),
            ("CHILD_PAGE_BODY", BODIES["CHILD_PAGE_BODY"]),
        )
        for name, body in placeholders:
            self.assertEqual(classify(_post(name, body, head=PREFIX)), forms[name], body)
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=body):
                classify(_post(name, body))
        # ASCII-escaped JSON is the same compact body.
        escaped = json.dumps(_note("Caf\u00e9\n\n" + _MARKER), separators=(",", ":"))
        self.assertEqual(classify(_post("NOTE_BODY", escaped)), "append note")

    def test_body_size_limit_is_exact(self) -> None:
        def note_body(ascii_count: int) -> str:
            # 2,600 three-byte characters plus ASCII filler: under 3,000 characters, near 8 KiB.
            text = "\u4e2d" * 2600 + "a" * ascii_count + "\n\n" + _MARKER
            return compact(_note(*split_note(text)))

        count = next(n for n in range(400) if len(note_body(n).encode("utf-8")) == MAX_BODY_BYTES)
        self.assertEqual(len(note_body(count + 1).encode("utf-8")), MAX_BODY_BYTES + 1)
        self.assertEqual(classify(_post("NOTE_BODY", note_body(count))), "append note")
        with self.assertRaises(AssertionError):
            classify(_post("NOTE_BODY", note_body(count + 1)))
        # A full 3,000-character ASCII note fits; the byte cap binds first for wider text, and only
        # three- or four-byte characters, such as Chinese characters, reach it within 3,000.
        self.assertLess(len(compact(_note(*split_note("a" * MAX_NOTE + "\n\n" + _MARKER)))),
                        MAX_BODY_BYTES)
        for text in ("\u4e2d" * 2800, '"' * 5000, "\n" * 5000):
            with self.assertRaises(AssertionError, msg=text[:3]):
                classify(_post("NOTE_BODY", _note(*split_note(text + "x\n\n" + _MARKER))))


class RejectedBodyTests(unittest.TestCase):
    def test_search_bodies_outside_the_form_are_rejected(self) -> None:
        search = _body("SEARCH_BODY", query="Project plan")
        bad = (
            _body("SEARCH_BODY", query=""),
            _body("SEARCH_BODY", query=" "),
            _body("SEARCH_BODY", query="q" * 201),
            _body("SEARCH_BODY", query="line\nbreak"),
            _body("SEARCH_BODY", query="plan\u202e"),
            _body("SEARCH_BODY", query=5),
            *(_body("SEARCH_BODY", query=text) for text in _QUOTES),
            _body("SEARCH_BODY", filter={"property": "object", "value": "database"}),
            _body("SEARCH_BODY", filter={"value": "page", "property": "object"}),
            _body("SEARCH_BODY", filter={"property": "object", "value": "page", "in_trash": True}),
            _body("SEARCH_BODY", filter={"in_trash": True}),
            _body("SEARCH_BODY", sort={"timestamp": "last_edited_time", "direction": "ascending"}),
            _body("SEARCH_BODY", sort={"property": "relevance"}),
            _body("SEARCH_BODY", sort={"direction": "descending", "timestamp": "last_edited_time"}),
            _body("SEARCH_BODY", page_size=50),
            _body("SEARCH_BODY", page_size=100),
            _body("SEARCH_BODY", page_size=20.0),
            _body("SEARCH_BODY", page_size="20"),
            {**search, "start_cursor": "a b"},
            {**search, "start_cursor": ""},
            {"start_cursor": _CURSOR, **search},
            {"filter": search["filter"], "query": "x", "sort": SORT, "page_size": 20},
            _without("SEARCH_BODY", "filter"),
            _without("SEARCH_BODY", "sort"),
            _without("SEARCH_BODY", "page_size"),
            {**search, "in_trash": True},
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                classify(_post("SEARCH_BODY", body))

    def test_query_bodies_outside_the_form_are_rejected(self) -> None:
        title = {"property": "title", "title": {"contains": "launch"}}
        query = BODIES["QUERY_BODY"]
        bad = (
            {"filter": {"property": "Name", "title": {"contains": "x"}}, **query},
            {"filter": {"property": "title", "title": {"equals": "x"}}, **query},
            {"filter": {"property": "title", "title": {"contains": "x", "equals": "x"}}, **query},
            {"filter": {"property": "title", "rich_text": {"contains": "x"}}, **query},
            {"filter": {"property": "Status", "status": {"equals": "Done"}}, **query},
            {"filter": {"and": [title]}, **query},
            {"filter": {"or": [title, title]}, **query},
            {"filter": {"timestamp": "last_edited_time", "last_edited_time": {"past_week": {}}},
             **query},
            {"filter": {"property": "title", "title": {"contains": ""}}, **query},
            {"filter": {"property": "title", "title": {"contains": "x" * 201}}, **query},
            {"filter": {"property": "title", "title": {"contains": "x\u200b"}}, **query},
            *({"filter": {"property": "title", "title": {"contains": text}}, **query}
              for text in _QUOTES),
            {**query, "filter": title},
            {"sorts": [{"property": "Name", "direction": "ascending"}], "page_size": 20},
            {"sorts": [SORT, SORT], "page_size": 20},
            {"sorts": [], "page_size": 20},
            {"sorts": [SORT], "page_size": 50},
            {"sorts": [SORT]},
            {"page_size": 20, "sorts": [SORT]},
            {**query, "is_archived": True},
            {**query, "in_trash": True},
            {**query, "result_type": "page"},
            {**query, "start_cursor": 'a"b'},
            {"start_cursor": _CURSOR, **query},
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                classify(_post("QUERY_BODY", body))

    def test_note_bodies_outside_the_form_are_rejected(self) -> None:
        good = _note(_NOTE)
        block = good["children"][0]
        item = {"type": "text", "text": {"content": _NOTE}}
        bad = (
            {"children": good["children"]},
            {"position": {"type": "end"}, "children": good["children"]},
            {**good, "position": {"type": "start"}},
            {**good, "position": {"type": "after_block", "after_block": {"id": _PAGE}}},
            {**good, "after": _PAGE},
            {**good, "position": {"type": "end"}, "extra": 1},
            {"children": [block, block], "position": {"type": "end"}},
            {"children": [], "position": {"type": "end"}},
            {"children": [{**block, "object": "page"}], "position": {"type": "end"}},
            {"children": [{"object": "block", "type": "heading_1", "heading_1": block["paragraph"]}],
             "position": {"type": "end"}},
            {"children": [{"type": "paragraph", "paragraph": block["paragraph"]}],
             "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [item], "color": "red"}}],
             "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [item], "children": [block]}}],
             "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {**item, "annotations": {"bold": True}}]}}], "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"type": "text", "text": {"content": _NOTE, "link": {"url": "https://x.example"}}}
            ]}}], "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"type": "mention", "mention": {"user": {"id": _PAGE}}},
                item]}}], "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"type": "equation", "equation": {"expression": "x"}}, item]}}],
             "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"text": {"content": _NOTE}, "type": "text"}]}}], "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"type": "text", "text": {"content": ""}}, item]}}], "position": {"type": "end"}},
            {"children": [{**block, "paragraph": {"rich_text": [
                {"type": "text", "plain_text": _NOTE}]}}], "position": {"type": "end"}},
            # Text, segments and the marker.
            _note(*split_note("a" * (MAX_NOTE + 1) + "\n\n" + _MARKER)),
            _note("a" * (MAX_SEGMENT + 1), "\n\n" + _MARKER),
            _note(*split_note("a" * 1000 + "\n\n" + _MARKER, 200)),
            _note("\U0001f600" * 1100, "\n\n" + _MARKER),
            _note("No marker at all."),
            _note("Marker without a blank line\n" + _MARKER),
            _note("Marker not last\n\n" + _MARKER + " "),
            _note("\n\n" + _MARKER),
            _note("   \n\n" + _MARKER),
            _note("Upper-case marker\n\n" + _MARKER.upper()),
            _note("Short marker\n\n[branespace-notion:3f9c2a7e]"),
            _note("Other prefix\n\n[brane-notion:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]"),
            _note("Two markers " + _MARKER + "\n\n" + _MARKER),
            _note("Copied [Branespace-Notion:00]\n\n" + _MARKER),
            _note("Tab\tseparated\n\n" + _MARKER),
            _note("Windows\r\nline\n\n" + _MARKER),
            _note("Hidden\u200bspace\n\n" + _MARKER),
            _note("Bidi\u202eoverride\n\n" + _MARKER),
            _note("Private\ue000use\n\n" + _MARKER),
            _note("Tag\U000e0041char\n\n" + _MARKER),
            # Quotes and runs of spaces or line breaks, also right before the blank line.
            *(_note(text + "\n\n" + _MARKER) for text in (*_QUOTES, *_PADDING)),
            _note("Ends with a line break\n\n\n" + _MARKER),
            _note("First part ", '"quoted" second part\n\n' + _MARKER),
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                classify(_post("NOTE_BODY", body))

    def test_child_page_bodies_outside_the_form_are_rejected(self) -> None:
        good = _child()
        bad = (
            {**good, "parent": {"type": "page_id", "page_id": _PAGE}},
            {**good, "parent": {"page_id": "ID", "type": "page_id"}},
            {**good, "parent": {"data_source_id": _PAGE}},
            {**good, "parent": {"database_id": _PAGE}},
            {**good, "parent": {"workspace": True}},
            {**good, "parent": {"page_id": _PAGE.replace("-", "")}},
            {**good, "parent": {"page_id": _PAGE.upper()}},
            {**good, "properties": {"title": [{"type": "text", "text": {"content": "x"}}]}},
            {**good, "properties": {"title": {"type": "title", "title": [
                {"type": "text", "text": {"content": "x"}}]}}},
            {**good, "properties": {"Name": {"title": [{"type": "text", "text": {"content": "x"}}]}}},
            {**good, "properties": {"title": {"title": [
                {"type": "text", "text": {"content": "x"}},
                {"type": "text", "text": {"content": "y"}}]}}},
            {**good, "properties": {**good["properties"], "Status": {"select": {"name": "x"}}}},
            {"parent": good["parent"], "properties": good["properties"]},
            {"parent": good["parent"], "properties": good["properties"], "markdown": "# x"},
            {**good, "icon": {"type": "emoji", "emoji": "x"}},
            {**good, "cover": {"type": "external", "external": {"url": "https://x.example/c.png"}}},
            {**good, "template": {"type": "default"}},
            {**good, "position": {"type": "page_end"}},
            {**good, "allow_async": True},
            {"children": good["children"], "parent": good["parent"],
             "properties": good["properties"]},
            {**good, "children": [paragraph(_NOTE), paragraph(_NOTE)]},
            {**good, "children": [paragraph("No marker")]},
            _child(""),
            _child(" "),
            _child("t" * 201),
            _child("Two\nlines"),
            _child("Hidden\u2066title"),
            _child("Title " + _MARKER),
            *(_child(text) for text in _QUOTES),
            _child("a   b"),
            _child("Weekly review", 'Say "hi"\n\n' + _MARKER),
            _child("Weekly review", "a   b\n\n" + _MARKER),
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                classify(_post("CHILD_PAGE_BODY", body))

    def test_body_text_must_be_compact_ordered_strict_json(self) -> None:
        good = compact(_body("SEARCH_BODY", query="Project plan"))
        for text in (
            json.dumps(_body("SEARCH_BODY", query="Project plan")),
            " " + good,
            good + "\n",
            good.replace(":", ": ", 1),
            good[:-1] + ',"page_size":20}',
            good.replace('"page_size":20', '"page_size":NaN'),
            good.replace('"page_size":20', '"page_size":Infinity'),
            "[" + good + "]",
            good.replace('"Project plan"', '"Project\\/plan"'),
            "SEARCH",
            "NOTE_BODY",
            "{}",
            "{",
        ):
            with self.assertRaises(AssertionError, msg=text):
                classify(_post("SEARCH_BODY", text))
        self.assertEqual(classify(_post("SEARCH_BODY", good)), "search")
        self.assertEqual(classify(_post("SEARCH_BODY", "SEARCH_BODY", head=PREFIX)), "search")

    def test_note_and_title_rules_directly(self) -> None:
        check_note(_NOTE)
        check_note("x" * MAX_NOTE + "\n\n" + _MARKER)
        with self.assertRaises(AssertionError):
            check_note("x" * (MAX_NOTE + 1) + "\n\n" + _MARKER)
        check_note("Two  spaces, 'single' and \u201ctypographic\u201d quotes\n\n" + _MARKER)
        for text in (*_QUOTES, *_PADDING, "a\n"):
            with self.assertRaises(AssertionError, msg=text):
                check_note(text + "\n\n" + _MARKER)
        check_title("Weekly review 2026-10-01")
        check_title("TITLE")
        check_title("It's the \u201cbeta\u201d  review")
        for title in ("", "t" * 201, "a\nb", "a\tb", None, 'a "b"', "a   b"):
            with self.assertRaises(AssertionError, msg=title):
                check_title(title)


if __name__ == "__main__":
    unittest.main()
