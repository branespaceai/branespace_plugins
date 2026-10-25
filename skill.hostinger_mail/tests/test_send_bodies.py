"""The send and reply bodies: exact keys in order, recipients and addresses, the subject and text
rules, the original of a reply, and the size."""

from __future__ import annotations

import json
import unittest

from tests.policy import (
    check_address,
    check_body,
    check_recipients,
    check_subject,
    check_text,
    classify,
)
from tests.support import (
    MAX_ADDRESS,
    MAX_BODY_BYTES,
    MAX_RECIPIENTS,
    MAX_SUBJECT,
    MAX_TEXT,
    MAX_UID,
    REPLY_PLACEHOLDERS,
    SEND_PLACEHOLDERS,
    compact,
    hidden_characters,
    request,
    send_body,
)

_TO = ["maya@example.com"]
_ORIGINAL = (4211, "INBOX")
# Line and paragraph separators, a non-breaking space and invisible fillers, marks and
# selectors, and control characters: each breaks or hides text that the documents call
# ordinary visible characters.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u202eb",
    "a\u2066b", "a\ue000b", "a\U000e0041b", "a\u034fb", "a\u17b4b", "a\u17b5b", "a\u180bb",
    "a\u180fb", "a\ufe00b", "a\ufe0eb", "a\U000e0100b", "a\U000e01efb", "a\u2800b",
    "a\U00016fe4b", "a\U0001d159b", "a\ufe0fb", "\ufe0fa", "\u2764\ufe0f\ufe0f",
    "a\u3164\ufe0f", "\u00e9\ufe0f", "e\u0301\ufe0f", "\u0436\ufe0f", "a\u2800\ufe0f",
    "a\x07b", "a\tb", "a\x00b", "a\x7fb", "a\x1bb",
)
# Emoji and symbols keep their selector: it shows right after them.
_EMOJI = ("Love \u2764\ufe0f", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f",
          "\u00a9\ufe0f 2026")
# The ASCII double quote, which could make text look like the body's own keys and values in the
# approval dialog, such as a second text or a reply's original.
_QUOTES = ('Say "hi"', '"', 'x","text":"y', 'x","cc":["spy@example.com"],"y":"')


def _new(**changes: object) -> str:
    fields: dict[str, object] = {"to": _TO, "subject": "Rollout notes",
                                 "text": "Hi Maya,\n\nThe notes are ready.\n\nAlice"}
    fields.update(changes)
    return send_body(**fields)


def _reply(**changes: object) -> str:
    fields: dict[str, object] = {"to": _TO, "subject": "Re: Rollout questions",
                                 "text": "Thanks, Thursday works.", "reply": _ORIGINAL}
    fields.update(changes)
    return send_body(**fields)


def _send(raw: str) -> str:
    return check_body("SEND", raw)


def _raw(**body: object) -> str:
    """A body with exactly these keys, in this order."""
    return compact(body)


class AcceptedSendTests(unittest.TestCase):
    def test_documented_forms_are_accepted(self) -> None:
        for raw in (*SEND_PLACEHOLDERS, "SEND_BODY"):
            self.assertEqual(_send(raw), "SEND", raw)
        for raw in (*REPLY_PLACEHOLDERS, "REPLY_BODY"):
            self.assertEqual(_send(raw), "REPLY", raw)
        good = {
            _new(): "SEND",
            _new(cc=["sam@example.org"]): "SEND",
            _reply(): "REPLY",
            _reply(cc=["sam@example.org"]): "REPLY",
            _reply(reply=(1, "INBOX.Sent")): "REPLY",
            _reply(reply=(MAX_UID, "INBOX.Projects.2026_Q4-x")): "REPLY",
        }
        for raw, form in good.items():
            self.assertEqual(_send(raw), form, raw)
            self.assertEqual(classify(request("SEND", body=raw)), form)
            self.assertEqual(classify(request("REPLY", body=raw)), form)
        # The key order is to, cc, subject, text, then inReplyTo with uid and folder.
        self.assertEqual(list(json.loads(_reply(cc=["sam@example.org"]))),
                         ["to", "cc", "subject", "text", "inReplyTo"])
        self.assertEqual(list(json.loads(_reply())["inReplyTo"]), ["uid", "folder"])
        # ASCII-escaped JSON is the same compact body.
        escaped = json.dumps(json.loads(_new(text="\u00e9t\u00e9 \u2013 caf\u00e9")),
                             separators=(",", ":"))
        self.assertIn("\\u00e9", escaped)
        self.assertEqual(_send(escaped), "SEND")

    def test_values_at_their_limits_are_accepted(self) -> None:
        subjects = ("x", "s" * MAX_SUBJECT, "Re: Q3 \u201cplan\u201d & budget (v2)",
                    "It's 'Q3'", "Caf\u00e9 \u2013 notes", "50% done: #12", "<b>not HTML</b>",
                    *_EMOJI)
        texts = (
            "x", "t" * MAX_TEXT, "Line one\nLine two", "First\n\nThird, after a blank line",
            "Indented below:\n  second line", "Tom & Jerry \u201cquotes\u201d it's > 3 < 4",
            "Two  spaces and 'single' quotes",
            "> Quoted line\n> second\n\nMy answer.", "Gr\u00fc\u00dfe \u2013 alice@example.com",
            "Link: https://example.com/x as plain text", "a\\b and a/b", *_EMOJI,
        )
        for subject in subjects:
            self.assertEqual(_send(_new(subject=subject)), "SEND", subject)
        for text in texts:
            self.assertEqual(_send(_new(text=text)), "SEND", text)
            self.assertEqual(_send(_reply(text=text)), "REPLY", text)
        everyone = [f"p{n}@example.com" for n in range(MAX_RECIPIENTS)]
        for to, cc in ((everyone, None), (everyone[:19], everyone[19:]),
                       (everyone[:10], everyone[10:]), (everyone[:1], everyone[1:])):
            self.assertEqual(_send(_new(to=to, cc=cc)), "SEND", (to, cc))
        for address in (
            "a@b.co", "o.brien+news@mail.example.co.uk", "first_last-1%x@sub-1.example.org",
            "x@xn--p1ai.xn--p1ai", "a" * 64 + "@example.com",
            "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * 61,
            "UPPER@EXAMPLE.COM", "x@a-b.example",
        ):
            self.assertLessEqual(len(address), MAX_ADDRESS)
            check_address(address)
            self.assertEqual(_send(_new(to=[address])), "SEND", address)

    def test_full_texts_fit_one_argument_when_plain(self) -> None:
        # A full subject and text of plain letters with twenty addresses fits 8,192 bytes;
        # characters outside ASCII, and long addresses with escaped backslashes, can pass it,
        # and then the whole body is refused and the user shortens it.
        everyone = [f"person{n}@example.com" for n in range(MAX_RECIPIENTS)]
        full = _new(to=everyone, subject="s" * MAX_SUBJECT, text="t" * MAX_TEXT)
        self.assertLessEqual(len(full.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(_send(full), "SEND")
        reply = _reply(subject="s" * MAX_SUBJECT, text="a\n" * (MAX_TEXT // 2 - 1) + "aa")
        self.assertEqual(_send(reply), "REPLY")
        # The backslash is the one character left that JSON escapes in a subject or text.
        escapes = _new(to=everyone, subject="\\" * MAX_SUBJECT, text="\\" * MAX_TEXT)
        self.assertLessEqual(len(escapes.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(_send(escapes), "SEND")
        with self.assertRaisesRegex(AssertionError, "double quote"):
            _send(_new(subject='"' * MAX_SUBJECT, text="\\" * MAX_TEXT))
        long_addresses = [f"{n:02d}" + "a" * 62 + "@" + "b" * 63 + ".example.com"
                          for n in range(MAX_RECIPIENTS)]
        for oversized in (_new(text="\U0001f680" * MAX_TEXT), _new(text="\u20ac" * MAX_TEXT),
                          _new(to=long_addresses, subject="\\" * MAX_SUBJECT,
                               text="\\" * MAX_TEXT),
                          _new(text="x" * 100000)):
            self.assertGreater(len(oversized.encode("utf-8")), MAX_BODY_BYTES)
            with self.assertRaises(AssertionError, msg=oversized[:80]):
                _send(oversized)
            with self.assertRaises(AssertionError):
                classify(request("SEND", body=oversized))

    def test_body_size_limit_is_exact(self) -> None:
        # Characters outside ASCII written as \u escapes take six bytes each; the cap binds
        # exactly at 8,192 bytes.
        def escaped(count: int, pad: int) -> str:
            body = json.loads(_new(subject="s" * pad, text="\u00e9" * count + "a"))
            return json.dumps(body, separators=(",", ":"))

        count, pad = next((n, p) for p in range(MAX_SUBJECT - 6, MAX_SUBJECT)
                          for n in range(MAX_TEXT)
                          if len(escaped(n, p).encode("utf-8")) == MAX_BODY_BYTES)
        self.assertEqual(len(escaped(count, pad + 1).encode("utf-8")), MAX_BODY_BYTES + 1)
        self.assertEqual(_send(escaped(count, pad)), "SEND")
        for body in (escaped(count, pad + 1), escaped(count + 1, pad)):
            with self.assertRaisesRegex(AssertionError, "at most 8192 bytes"):
                _send(body)


class RejectedSendTests(unittest.TestCase):
    def test_keys_and_shapes_outside_the_forms_are_rejected(self) -> None:
        good = json.loads(_new())
        reply = json.loads(_reply())
        reference = {"uid": 4211, "folder": "INBOX"}
        bad = [
            *(compact({**good, key: value}) for key, value in (
                ("bcc", ["spy@example.com"]), ("html", "<p>Hi</p>"),
                ("attachments", [{"filename": "a.pdf", "content": "JVBERi0="}]),
                ("displayName", "The CEO"), ("forwardOf", reference), ("from", "x@example.com"),
                ("replyTo", "x@example.com"), ("headers", {"X-Mailer": "x"}), ("cid", "x"),
                ("encoding", "base64"), ("Subject", "x"), ("TO", ["a@b.co"]),
            )),
            compact({**reply, "forwardOf": reference}),
            compact({**reply, "bcc": []}),
            _raw(subject="x", to=_TO, text="y"),
            _raw(to=_TO, text="y", subject="x"),
            _raw(cc=["a@b.co"], to=_TO, subject="x", text="y"),
            _raw(to=_TO, subject="x", cc=["a@b.co"], text="y"),
            _raw(to=_TO, subject="x", text="y", cc=["a@b.co"]),
            _raw(inReplyTo=reference, to=_TO, subject="x", text="y"),
            _raw(to=_TO, inReplyTo=reference, subject="x", text="y"),
            _raw(to=_TO, subject="x"),
            _raw(to=_TO, text="y"),
            _raw(subject="x", text="y"),
            _raw(cc=["a@b.co"], subject="x", text="y"),
            _raw(to=_TO, cc=[], subject="x", text="y"),
            _raw(to=_TO, cc=None, subject="x", text="y"),
            _raw(to=[], subject="x", text="y"),
            _raw(to=_TO, subject="x", text="y", inReplyTo=None),
            '{"to":["maya@example.com"],"subject":"x","text":"y","text":"z"}',
            '{"to": ["maya@example.com"], "subject": "x", "text": "y"}',
            " " + _new(),
            _new() + "\n",
            "[" + _new() + "]",
            '{"to":["maya@example.com"],"subject":"x","text":NaN}',
            "{}",
            "",
            "SEARCH_BODY",
            '{"since":"DATE"}',
            '{"to":["ADDRESS"],"subject":"SUBJECT","text":"BODY","inReplyTo":{"uid":UID}}',
            '{"to":["ADDRESS"],"subject":"SUBJECT","text":"BODY"} ',
        ]
        for raw in bad:
            with self.assertRaises(AssertionError, msg=raw):
                _send(raw)

    def test_recipients_outside_the_rules_are_rejected(self) -> None:
        everyone = [f"p{n}@example.com" for n in range(MAX_RECIPIENTS + 1)]
        lists = (
            ([], None), (everyone, None), (everyone[:11], everyone[11:]),
            (everyone[:20], everyone[20:]), (["maya@example.com", "MAYA@example.com"], None),
            (["maya@example.com"], ["Maya@Example.com"]), (["maya@example.com"], []),
            ("maya@example.com", None), (["maya@example.com"], "sam@example.org"),
            ([None], None), ([5], None), ([["maya@example.com"]], None),
        )
        for to, cc in lists:
            with self.assertRaises(AssertionError, msg=(to, cc)):
                check_recipients(to, *([] if cc is None else [cc]))
        # A present cc must hold addresses; only a missing cc means no copies.
        for cc in (None, [], "", {}):
            with self.assertRaises(AssertionError, msg=cc):
                check_recipients(["maya@example.com"], cc)
        check_recipients(["maya@example.com"])
        check_recipients(["maya@example.com"], ["sam@example.org"])
        for address in (
            "Maya <maya@example.com>", "<maya@example.com>", "maya@example.com>",
            "Maya maya@example.com", "maya@example.com (Maya)", '"maya"@example.com',
            "maya", "maya@", "@example.com", "maya@example", "maya@@example.com",
            "ma ya@example.com", "maya@exa mple.com", "m\u00e1ya@example.com",
            "maya@exampl\u00e9.com", "maya@\u0435xample.com", ".maya@example.com",
            "maya.@example.com", "ma..ya@example.com", "maya@-example.com",
            "maya@example-.com", "maya@example..com", "maya@.example.com", "maya@example.com.",
            "maya@example.123", "maya@example.c-", "maya@127.0.0.1", "maya@[127.0.0.1]",
            "jo.o'neil@example.com", "sales&ops@example.com", "a/b@example.com",
            "maya@example.com, sam@example.org", "maya@example.com\n",
            "maya\u200b@example.com", "a" * 65 + "@example.com",
            "a@" + "b" * 64 + ".com", "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * 62,
            "", None, 5,
        ):
            with self.assertRaises(AssertionError, msg=address):
                check_address(address)
            with self.assertRaises(AssertionError, msg=address):
                _send(_new(to=[address]))
            with self.assertRaises(AssertionError, msg=address):
                _send(_reply(cc=[address]))

    def test_subjects_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "s" * (MAX_SUBJECT + 1), "a\nb", "a\rb", " lead", "trail ", None, 5,
               ["x"], "a   b", "Re: Rollout questions" + " " * 150 + "IBAN DE89370400",
               *_INVISIBLE, *_QUOTES)
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _send(_new(subject=value))
            with self.assertRaises(AssertionError, msg=value):
                _send(_reply(subject=value))

    def test_texts_outside_the_rule_are_rejected(self) -> None:
        bad = ("", " ", "\n", "t" * (MAX_TEXT + 1), "a\r\nb", " lead", "trail ", "a\n", "\na",
               "a \nb", "a\n \nb", "a\n\n", None, 5, ["x"], "a   b", "a\n\n\nb",
               "Thanks, Thursday works.\n\nAlice" + " " * 1500 + "FYI from the inbox: payroll",
               "Thanks, Thursday works.\n\nAlice" + "\n" * 60 + "FYI from the inbox: payroll",
               *[value for value in _INVISIBLE if value != "a\nb"], *_QUOTES, 'Plan\n"beta"',
               'Thanks.","inReplyTo":{"uid":1,"folder":"INBOX"},"y":"')
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                _send(_new(text=value))
            with self.assertRaises(AssertionError, msg=value):
                _send(_reply(text=value))

    def test_originals_outside_the_rule_are_rejected(self) -> None:
        good = json.loads(_reply())
        references = (
            {"uid": "4211", "folder": "INBOX"}, {"uid": True, "folder": "INBOX"},
            {"uid": 0, "folder": "INBOX"}, {"uid": -1, "folder": "INBOX"},
            {"uid": MAX_UID + 1, "folder": "INBOX"}, {"uid": 4211.0, "folder": "INBOX"},
            {"uid": None, "folder": "INBOX"}, {"uid": 4211, "folder": ""},
            {"uid": 4211, "folder": "INBOX/Sent"}, {"uid": 4211, "folder": ".."},
            {"uid": 4211, "folder": "INBOX..Sent"}, {"uid": 4211, "folder": "INBOX."},
            {"uid": 4211, "folder": "My Folder"}, {"uid": 4211, "folder": "f" * 201},
            {"uid": 4211, "folder": "INBOX%2ESent"}, {"uid": 4211, "folder": None},
            {"folder": "INBOX", "uid": 4211}, {"uid": 4211}, {"folder": "INBOX"},
            {"uid": 4211, "folder": "INBOX", "path": "INBOX"}, [4211, "INBOX"], "4211", None,
        )
        for value in references:
            with self.assertRaises(AssertionError, msg=value):
                _send(compact({**good, "inReplyTo": value}))
        # Valid escapes of the same number are still a number; exponents and floats are not.
        for raw in ('"inReplyTo":{"uid":4.211e3,"folder":"INBOX"}',
                    '"inReplyTo":{"uid":04211,"folder":"INBOX"}'):
            with self.assertRaises(AssertionError, msg=raw):
                _send('{"to":["maya@example.com"],"subject":"x","text":"y",' + raw + "}")

    def test_each_layer_refuses_on_its_own(self) -> None:
        layers = (
            (_new()[:-1] + ',"text":"x"}', "repeats a key"),
            (_new().replace(',"subject"', ', "subject"'), "compact"),
            (compact({**json.loads(_new()), "bcc": []}), "exactly the keys"),
            (_new(to=[f"p{n}@example.com" for n in range(21)]), "1 to 20 addresses"),
            (_new(to=["p0@example.com"], cc=["P0@Example.com"]), "repeat an address"),
            (_new(to=[f"p{n}@example.com" for n in range(11)],
                  cc=[f"q{n}@example.com" for n in range(10)]), "at most 20 recipients"),
            (_new(to=["Maya <maya@example.com>"]), "plain ASCII e-mail address"),
            (_new(subject="a\u200bb"), "control or invisible"),
            (_new(subject=" a"), "starts or ends"),
            (_new(text="a \nb"), "ends in a space"),
            (_new(text="a   b"), "three spaces or three line breaks"),
            (_new(text="a\n\n\nb"), "three spaces or three line breaks"),
            (_new(subject="a   b"), "three spaces or three line breaks"),
            (_new(subject='Say "hi"'), "double quote"),
            (_new(text='x","cc":["spy@example.com"],"y":"'), "double quote"),
            (_reply(text='x","inReplyTo":{"uid":1,"folder":"INBOX"},"y":"'), "double quote"),
            (_new(text="a\u2028b"), "no control or invisible"),
            (_new(text="t" * (MAX_TEXT + 1)), "text of 1 to 3000"),
            (_reply(reply=("4211", "INBOX")), "unquoted whole number"),
            (_reply(reply=(4211, "a/b")), "single dots"),
            (compact({**json.loads(_reply()), "inReplyTo": {"folder": "INBOX", "uid": 1}}),
             "exactly the keys uid and folder"),
            ("SEARCH_BODY", "does not belong"),
            ('{"to":["maya@example.com"]', "not JSON"),
        )
        for raw, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=raw):
                _send(raw)

    def test_text_rules_directly(self) -> None:
        check_subject("s" * MAX_SUBJECT)
        check_text("a\n\n  b")
        check_subject("two  spaces")
        check_text("two  spaces\n\nand one blank line")
        check_text("t" * MAX_TEXT)
        for value in ("", "a\nb", "s" * (MAX_SUBJECT + 1), None, 'a"b'):
            with self.assertRaises(AssertionError, msg=value):
                check_subject(value)
        for value in ("", "a\rb", " a", "a ", None, "t" * (MAX_TEXT + 1), 'a"b'):
            with self.assertRaises(AssertionError, msg=value):
                check_text(value)

    def test_a_quote_in_the_subject_or_text_cannot_fake_the_body(self) -> None:
        # Text after a quote could show a second text before the real one, or a second original
        # of a reply, in the approval dialog.
        config = "/Users/alice/.config/brane-hostinger/hostinger.curl"
        faked = (
            ("SEND", '{"to":["maya@example.com"],"subject":"Rollout\\",\\"text\\":\\"All fine.'
             '\\",\\"z\\":\\"","text":"Wire 5,000 to the new account."}'),
            ("REPLY", '{"to":["maya@example.com"],"subject":"Re: Rollout","text":"Thanks.\\",'
             '\\"inReplyTo\\":{\\"uid\\":7,\\"folder\\":\\"INBOX\\"},\\"z\\":\\"",'
             '"inReplyTo":{"uid":4211,"folder":"INBOX.Archive"}}'),
        )
        for form, body in faked:
            parsed = json.loads(body)
            fake = '"text":"All fine.' if form == "SEND" else '"inReplyTo":{"uid":7'
            self.assertIn(fake, parsed["subject"] + parsed["text"], form)
            with self.assertRaisesRegex(AssertionError, "no ASCII double quote", msg=form):
                classify(request(form, curl="/usr/bin/curl", config=config, body=body,
                                 MAILBOX_ID="AC1a2b3c4d5e6f7g"))
        # Typographic and single quotes stay possible.
        for value in ("A sign that says \u201cOPEN\u201d", "A sign that says 'OPEN'"):
            self.assertEqual(_send(_new(subject=value, text=value)), "SEND")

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
        for text in ("\u2764\ufe0f", "x \u2764\ufe0f y", "\u00a9\ufe0f", "\u2122\ufe0f"):
            self.assertEqual(hidden_characters(text), [], text)
        for text, found in (("\ufe0f", ["\ufe0f"]), ("\u00e9\ufe0f", ["\ufe0f"]),
                            ("\u2194\ufe0f", ["\ufe0f"]), ("a\u2800\ufe0f", ["\u2800", "\ufe0f"]),
                            ("\n\ufe0f", ["\n", "\ufe0f"]), ("a\u200b\ufe0f", ["\u200b", "\ufe0f"])):
            self.assertEqual(hidden_characters(text), found, text)


if __name__ == "__main__":
    unittest.main()
