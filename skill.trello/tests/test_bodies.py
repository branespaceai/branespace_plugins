"""The four bodies: exact keys, the IDs, the text and name rules, and the size."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_put_body, classify
from tests.support import (
    BODIES,
    MAX_BODY_BYTES,
    MAX_IDS,
    MAX_NAME,
    MAX_TEXT,
    UPDATE_KEYS,
    compact,
    hidden_characters,
    marked,
    request,
)

LIST = "560bf44ea68b16bd0fc2a9a9"
OTHER_LIST = "5abbe4b7ddc1b351ef961414"
LABEL = "546689ef74d650d567ffdd87"
MEMBER = "5c8a3e8f1d2b4a6c8e0f1a2b"
MARKER = "3f9c2a7e5b1d4c8f" + "a6e0b2d4c6e8f0a1"
OTHER_MARKER = "8d4e1f0a2b3c4d5e" + "6f708192a3b4c5d6"
# Line and paragraph separators, a non-breaking space, invisible Hangul fillers, format
# characters (zero-width, bidirectional, soft hyphen, byte order mark, tag), a private-use
# character and controls: each breaks or hides text that the documents call ordinary
# visible characters.
INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u200db",
    "a\u202eb", "a\u2066b", "a\ue000b", "a\U000e0041b", "a\tb", "a\rb", "a\x00b", "a\x7fb",
    "a\u00adb", "a\ufeffb",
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
EDGES = (" a", "a ", " a b", "a b ")
LINE_EDGES = ("a\n", "\na", "a \nb", "a\n \nb", "a\nb ")
# Words that start with an at sign, which Trello may turn into mentions.
MENTIONS = (
    "@alice", "Ping @alice", "Ping\n@alice", "Ask (@alice)", "x.@alice", "a @ b", "@",
    "\uff20alice", "Ping \ufe6balice", "a\uff20b",
)
# The ASCII double quote, which could make text look like the body's own keys and values in the
# approval dialog, and runs of three spaces or line breaks, which can push the rest of the text
# out of view in the review's fenced blocks that do not wrap.
QUOTES = ('Say "hi"', '"', 'x","idList":"5abbe4b7ddc1b351ef961414', 'Plan\n"beta"')
PADDING = ("a   b", "a    b", "a\n\n\nb", "a\n\n\n\nb", "a  \n\nb")
# Emoji and symbols keep their selector: it shows right after them.
EMOJI = ("Love \u2764\ufe0f", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f",
         "\u00a9\ufe0f 2026", "Flag \U0001f1e9\U0001f1ea")


def card(name: str = "Prepare the beta review", text: str = "Agenda and owners.",
         marker: str = MARKER, **changes: object) -> str:
    body = {"idList": LIST, "name": name, "desc": marked(text, marker)}
    body.update(changes)
    return compact(body)


def comment(text: str = "Shipped.", marker: str = MARKER) -> str:
    return compact({"text": marked(text, marker)})


def update(**fields: object) -> str:
    return compact(fields)


def create(body: str) -> str:
    return check_body("CREATE_CARD", body)


def add(body: str) -> str:
    return check_body("ADD_COMMENT", body)


def put(body: str) -> str:
    return check_put_body(body)


class AcceptedBodyTests(unittest.TestCase):
    def test_documented_and_filled_bodies_are_accepted(self) -> None:
        names = (
            "x", "n" * MAX_NAME, "Prepare the beta review", "Caf\u00e9 \u201cquoted\u201d \\ 2026",
            "It's 'quoted'", "Two  spaces", "Mail alice@example.com", "Fix A&B <now>",
            "\u0417\u0430\u0434\u0430\u0447\u0430", "50% done: #12 (v2)", "e\u0301t\u00e9",
            *EMOJI,
        )
        texts = (
            "x", "t" * MAX_TEXT, "Line one\nLine two", "First\n\nThird, after a blank line",
            "Indented below:\n  second line", "Tom & Jerry <3 \u201cquotes\u201d it's",
            "Gr\u00fc\u00dfe aus K\u00f6ln \u2013 alice@example.com", "a\\b and a/b",
            "Link: https://example.com/x stays plain text", "**bold** stays text", *EMOJI,
        )
        for name in names:
            self.assertEqual(create(card(name=name)), "CREATE_CARD", name)
            self.assertEqual(put(update(name=name)), "UPDATE_CARD", name)
        for text in texts:
            self.assertEqual(create(card(text=text)), "CREATE_CARD", text)
            self.assertEqual(add(comment(text)), "ADD_COMMENT", text)
            self.assertEqual(put(update(desc=text)), "UPDATE_CARD", text)
        # A new card without a description carries the marker alone.
        self.assertEqual(create(compact({"idList": LIST, "name": "Call the venue",
                                         "desc": marked("", MARKER)})), "CREATE_CARD")
        # The documented placeholders, and the placeholder names in SKILL.md's tails.
        for name, form in (("CARD_BODY", "CREATE_CARD"), ("COMMENT_BODY", "ADD_COMMENT")):
            self.assertEqual(check_body(form, compact(BODIES[name])), form)
            self.assertEqual(check_body(form, name), form)
        self.assertEqual(put(compact(BODIES["UPDATE_BODY"])), "UPDATE_CARD")
        self.assertEqual(put("UPDATE_BODY"), "UPDATE_CARD")
        self.assertEqual(put("ARCHIVE_BODY"), "ARCHIVE_CARD")
        self.assertEqual(put('{"closed":true}'), "ARCHIVE_CARD")

    def test_each_update_field_alone_and_in_order(self) -> None:
        accepted = (
            update(name="Ship the beta"), update(desc=""), update(desc="New\ndescription"),
            update(due="2026-12-11T16:00:00.000Z"), update(due=None),
            update(due="2028-02-29T23:59:00.000Z"), update(idList=OTHER_LIST),
            update(pos="top"), update(pos="bottom"), update(idLabels=""),
            update(idLabels=LABEL), update(idMembers=""), update(idMembers=MEMBER),
            update(idLabels=",".join(f"{index:024x}" for index in range(MAX_IDS))),
            update(due="2026-12-11T16:00:00.000Z", idList=OTHER_LIST, pos="top"),
            update(name="Ship", idLabels=LABEL + "," + LABEL[:-1] + "a", idMembers=""),
            update(**{key: value for key, value in zip(
                UPDATE_KEYS, ("n", "d", None, OTHER_LIST, "bottom", LABEL, MEMBER), strict=True)}),
        )
        for body in accepted:
            self.assertEqual(put(body), "UPDATE_CARD", body)
            arguments = request("UPDATE_CARD", body=body, CARD_ID="5e568d33e9b5e88bb99996d0")
            self.assertEqual(classify(arguments), "UPDATE_CARD")

    def test_full_texts_fit_one_argument(self) -> None:
        # Written as themselves, the longest name and text fit 8,192 bytes even when every
        # character takes four bytes, and so does the largest update.
        wide = "\U0001f680"
        full = card(name=wide * MAX_NAME, text=wide * MAX_TEXT)
        self.assertLessEqual(len(full.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(create(full), "CREATE_CARD")
        largest = update(name=wide * MAX_NAME, desc=wide * MAX_TEXT, due="2026-12-11T16:00:00.000Z",
                         idList=OTHER_LIST, pos="bottom",
                         idLabels=",".join(f"{index:024x}" for index in range(MAX_IDS)),
                         idMembers=",".join(f"{index + 99:024x}" for index in range(MAX_IDS)))
        self.assertLessEqual(len(largest.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(put(largest), "UPDATE_CARD")
        # The backslash is the one character left that JSON escapes in a text.
        escapes = card(name="\\" * MAX_NAME, text="\\" * MAX_TEXT)
        self.assertLessEqual(len(escapes.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(create(escapes), "CREATE_CARD")
        lines = comment("a\n" * (MAX_TEXT // 2 - 1) + "aa")
        self.assertEqual(add(lines), "ADD_COMMENT")
        with self.assertRaises(AssertionError):
            add(comment("x" * (MAX_TEXT + 1)))
        with self.assertRaises(AssertionError):
            create(card(text="x" * (MAX_TEXT + 1)))
        with self.assertRaises(AssertionError):
            create(card(name="x" * (MAX_NAME + 1)))
        with self.assertRaises(AssertionError):
            put(update(desc="x" * (MAX_TEXT + 1)))
        with self.assertRaises(AssertionError):
            put(update(name="x" * (MAX_NAME + 1)))


class RejectedBodyTests(unittest.TestCase):
    def test_body_shapes_outside_the_forms_are_rejected(self) -> None:
        good = card()
        parsed = json.loads(good)
        bad = (
            json.dumps(parsed),
            " " + good,
            good + "\n",
            good.replace(":", ": ", 1),
            good[:-1] + ',"name":"x"}',
            "[" + good + "]",
            compact(dict(reversed(list(parsed.items())))),
            compact({key: parsed[key] for key in parsed if key != "idList"}),
            compact({key: parsed[key] for key in parsed if key != "desc"}),
            compact({key: parsed[key] for key in parsed if key != "name"}),
            json.dumps(json.loads(card(name="Caf\u00e9")), separators=(",", ":")),
            *(compact({**parsed, key: value}) for key, value in (
                ("pos", "top"), ("due", "2026-12-11T16:00:00.000Z"), ("idLabels", ""),
                ("idMembers", ""), ("idBoard", "5b6893f01cb3228998cf629e"), ("start", None),
                ("dueComplete", True), ("idCardSource", "5e568d33e9b5e88bb99996d0"),
                ("keepFromSource", "all"), ("urlSource", "https://example.com/x"),
                ("fileSource", "@/etc/passwd"), ("mimeType", "text/plain"),
                ("address", "x"), ("locationName", "x"), ("coordinates", "1,2"),
                ("cardRole", "link"), ("key", "x"), ("token", "x"), ("closed", True),
            )),
            "CARD", "UPDATE_BODY", "COMMENT_BODY", "{}", "{", "", "@body.json",
            good.replace("}", ',"name":"x"}'),
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                create(text)
        bad_comments = (
            compact({"text": marked("Shipped.", MARKER), "idCard": LIST}),
            compact({"text": "Shipped."}),
            compact({"desc": marked("Shipped.", MARKER)}),
            compact({"text": marked("", MARKER)}),
            "{}",
            "CARD_BODY",
        )
        for text in bad_comments:
            with self.assertRaises(AssertionError, msg=text):
                add(text)

    def test_update_keys_order_and_values(self) -> None:
        bad = (
            "{}",
            update(idList=OTHER_LIST, name="x"),
            update(pos="top", due=None),
            update(idMembers="", idLabels=""),
            '{"name":"a","name":"b"}',
            update(closed=False),
            update(closed=True, name="x"),
            '{"closed": true}',
            '{"closed":true }',
            update(idBoard="5b6893f01cb3228998cf629e"),
            update(idBoard="5b6893f01cb3228998cf629e", idList=OTHER_LIST),
            update(start="2026-12-11T16:00:00.000Z"),
            update(dueComplete=True),
            update(dueReminder=60),
            update(subscribed=True),
            update(cover={"color": "red"}),
            update(idAttachmentCover=""),
            update(key="x"),
            update(token="x"),
            *(update(pos=value) for value in ("Top", "middle", "", 1, 1.5, "1", None, True)),
            *(update(due=value) for value in (
                "", "2026-12-11", "2026-12-11T16:00:00Z", "2026-12-11T16:00:30.000Z",
                "2026-12-11T16:00:00.001Z", "2026-12-11T16:00:00.000+01:00",
                "2026-13-01T00:00:00.000Z", "2026-02-30T00:00:00.000Z",
                "2026-12-11T24:00:00.000Z", "2026-12-11 16:00:00.000Z", "tomorrow", 1700000000,
                False,
            )),
            *(update(idList=value) for value in ("", "Fqd6NosI", LIST + ",", LIST.upper() + "x",
                                                 None, [LIST])),
            *(update(idLabels=value) for value in (
                LABEL + ",", "," + LABEL, LABEL + "," + LABEL, LABEL + "," + LABEL.upper(),
                LABEL + ", " + MEMBER, LABEL + ";" + MEMBER, "Fqd6NosI", [LABEL], None,
                ",".join(f"{index:024x}" for index in range(MAX_IDS + 1)),
            )),
            *(update(idMembers=value) for value in ("me", MEMBER + ",", [MEMBER], None)),
            *(update(name=value) for value in ("", " ", "a\nb", None, 1)),
            *(update(desc=value) for value in (" ", "\n", None, 1,
                                               marked("x", MARKER), "x [branespace-trello:y]")),
        )
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                put(text)

    def test_names_and_texts_hold_only_visible_text(self) -> None:
        for text in INVISIBLE:
            self.assertTrue(hidden_characters(text), text)
            for body in (card(name=text), card(text=text), comment(text)):
                with self.assertRaises(AssertionError, msg=repr(body)):
                    create(body) if body.startswith('{"idList"') else add(body)
            with self.assertRaises(AssertionError, msg=repr(text)):
                put(update(name=text))
            with self.assertRaises(AssertionError, msg=repr(text)):
                put(update(desc=text))
        for text in EMOJI:
            self.assertEqual(hidden_characters(text), [], text)

    def test_edges_quotes_padding_mentions_and_markers(self) -> None:
        for text in (*EDGES, *QUOTES, *PADDING, *MENTIONS, "[branespace-trello:x] y",
                     "x [Branespace-Trello:" + MARKER + "]"):
            with self.assertRaises(AssertionError, msg=repr(text)):
                add(comment(text))
            with self.assertRaises(AssertionError, msg=repr(text)):
                put(update(desc=text))
            if "\n" not in text:
                with self.assertRaises(AssertionError, msg=repr(text)):
                    create(card(name=text))
                with self.assertRaises(AssertionError, msg=repr(text)):
                    put(update(name=text))
        for text in LINE_EDGES:
            with self.assertRaises(AssertionError, msg=repr(text)):
                add(comment(text))
            with self.assertRaises(AssertionError, msg=repr(text)):
                create(card(text=text))
        for name in ("a\nb", "Line\n"):
            with self.assertRaises(AssertionError, msg=repr(name)):
                create(card(name=name))

    def test_markers(self) -> None:
        for marker in ("", "x", MARKER[:-1], MARKER + "0", MARKER.upper(), "g" * 32,
                       "MARKER", MARKER[:16] + "-" + MARKER[17:]):
            with self.assertRaises(AssertionError, msg=marker):
                add(comment(marker=marker))
            with self.assertRaises(AssertionError, msg=marker):
                create(card(marker=marker))
        for desc in (
            "Agenda.\n[branespace-trello:" + MARKER + "]",
            "Agenda.\n\n[branespace-trello:" + MARKER + "] ",
            "Agenda.\n\n[branespace-trello:" + MARKER + "]\n",
            "Agenda. [branespace-trello:" + MARKER + "]",
            "[branespace-trello:" + MARKER + "]\n\nAgenda.",
            "Agenda.\n\n[branespace-trello:" + MARKER + "]\n\n[branespace-trello:"
            + OTHER_MARKER + "]",
            "Agenda.",
            "",
        ):
            with self.assertRaises(AssertionError, msg=desc):
                create(compact({"idList": LIST, "name": "x", "desc": desc}))
            with self.assertRaises(AssertionError, msg=desc):
                add(compact({"text": desc}))
        # A comment never carries the marker alone.
        with self.assertRaises(AssertionError):
            add(compact({"text": marked("", MARKER)}))

    def test_body_size_limit(self) -> None:
        # The largest valid body stays below the cap (test_full_texts_fit_one_argument), so the
        # cap binds only on bodies that break other rules too; it is checked before parsing.
        for check, key in ((put, "name"), (add, "text"), (create, "idList")):
            with self.assertRaisesRegex(AssertionError, "at most 8192 bytes"):
                check('{"' + key + '":"' + "x" * MAX_BODY_BYTES + '"}')


if __name__ == "__main__":
    unittest.main()
