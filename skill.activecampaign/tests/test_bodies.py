"""check_body() accepts the documented bodies and refuses every key, value and text rule break."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body
from tests.support import (
    BODIES,
    BODY_NAMES,
    COMMANDS_MD,
    CONTACT_KEYS,
    DEAL_KEYS,
    DOCUMENTS,
    EXAMPLE_MARKER,
    MARKER_PATTERN,
    MAX_ARGUMENT_BYTES,
    MAX_DESCRIPTION,
    MAX_EMAIL,
    MAX_NAME,
    MAX_NOTE,
    MAX_PHONE,
    MAX_TITLE,
    MAX_VALUE,
    PREFIX,
    compact,
    marked,
    read_text,
    requests_in,
    with_example_marker,
)
from tests.support import MARKER as MARKER_PLACEHOLDER

HEX = "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1"
MARKER = "[branespace-activecampaign:" + HEX + "]"


def contact(**fields: object) -> str:
    return compact({"contact": fields or {"email": "jane.doe@example.com"}})


def deal(**changes: object) -> str:
    fields: dict[str, object] = {
        "title": "Website redesign", "description": marked("Budget approved.", HEX),
        "contact": "42", "value": 1250000, "currency": "usd", "group": "1", "stage": "2",
        "owner": "5",
    }
    fields.update(changes)
    return compact({"deal": {key: value for key, value in fields.items() if value is not None}})


def note(text: str, marker: str = HEX) -> str:
    return compact({"note": {"note": marked(text, marker)}})


class AcceptedTests(unittest.TestCase):
    def test_documented_bodies(self) -> None:
        for form, name in BODY_NAMES.items():
            self.assertEqual(check_body(form, name), form)
            self.assertEqual(check_body(form, compact(BODIES[name])), form)
        # The commands.md examples carry real values, and the placeholder MARKER in place of a
        # marker that could be copied; filled in, each is a body the policy accepts.
        for item in requests_in(COMMANDS_MD):
            arguments = item["arguments"]
            if "--json" in arguments:
                body = arguments[arguments.index("--json") + 1]
                form = {"contacts": "CREATE_CONTACT", "contacts/42": "UPDATE_CONTACT",
                        "deals": "CREATE_DEAL", "deals/7": "UPDATE_DEAL",
                        "contacts/42/notes": "ADD_CONTACT_NOTE",
                        "deals/7/notes": "ADD_DEAL_NOTE"}[arguments[-1].split("/api/3/")[1]]
                (filled,) = with_example_marker([body])
                self.assertEqual(check_body(form, filled, placeholder=False), form)
                parsed = json.loads(body)
                for text in (parsed.get("note", {}).get("note"),
                             parsed.get("deal", {}).get("description")):
                    if text is not None:
                        self.assertTrue(text.endswith("\n\n" + MARKER_PLACEHOLDER), text)
                        with self.assertRaises(AssertionError):
                            check_body(form, body, placeholder=False)
        self.assertEqual(len(requests_in(COMMANDS_MD)), 18)
        self.assertEqual(PREFIX.count("--json"), 0)

    def test_no_document_holds_a_marker_that_could_be_copied(self) -> None:
        # The check of an unclear write matches a marker's 32 hexadecimal characters, so a marker
        # copied from an example would match an earlier write.
        for path in DOCUMENTS:
            self.assertIsNone(MARKER_PATTERN.search(read_text(path)), path.name)
        self.assertRegex(EXAMPLE_MARKER, MARKER_PATTERN)
        self.assertIn(MARKER_PLACEHOLDER, read_text(COMMANDS_MD))

    def test_contacts(self) -> None:
        accepted = (
            contact(email="jane.doe@example.com", firstName="Jane", lastName="Doe",
                    phone="+1 555 010 0199"),
            contact(email="j@example.co.uk"),
            contact(email="o'brien+news@mail.example.org", lastName="O'Brien"),
            contact(email="jane@example.com", phone="(020) 7946-0000"),
            contact(email="jane@example.com", firstName="J\xfcrgen", lastName="M\xfcller"),
            contact(email="a@b.cd", firstName="\U00004e2d\U00006587", lastName="x" * MAX_NAME),
            contact(email="x" * (MAX_EMAIL - 12) + "@example.com"),
            contact(email="jane@example.com", phone="1" * MAX_PHONE),
        )
        for body in accepted:
            self.assertEqual(check_body("CREATE_CONTACT", body, placeholder=False),
                             "CREATE_CONTACT", body)
        for body in (contact(firstName="Janet"), contact(lastName="Doe", phone="+44 20 7946"),
                     contact(firstName="Jane", lastName="Doe", phone="555")):
            self.assertEqual(check_body("UPDATE_CONTACT", body, placeholder=False),
                             "UPDATE_CONTACT", body)

    def test_deals(self) -> None:
        for body in (
            deal(), deal(value=0), deal(value=MAX_VALUE), deal(currency="eur"),
            deal(description=MARKER), deal(description=marked("x" * MAX_DESCRIPTION, HEX)),
            deal(title="x" * MAX_TITLE), deal(description=marked("Line one.\nLine two.", HEX)),
            deal(title="Q3 renewal \N{EN DASH} \N{LEFT DOUBLE QUOTATION MARK}gold"
                       "\N{RIGHT DOUBLE QUOTATION MARK} plan"),
            deal(contact="9999999999", group="1", stage="10", owner="1"),
        ):
            self.assertEqual(check_body("CREATE_DEAL", body, placeholder=False), "CREATE_DEAL",
                             body)
        for fields in ({"title": "New title"}, {"value": 1400000, "stage": "3"},
                       {"owner": "6"}, {"title": "T", "value": 0, "stage": "3", "owner": "6"}):
            body = compact({"deal": fields})
            self.assertEqual(check_body("UPDATE_DEAL", body, placeholder=False), "UPDATE_DEAL",
                             body)

    def test_notes(self) -> None:
        for body in (
            note("Called about the renewal; she asked for a quote by Friday."),
            note("x" * MAX_NOTE), note("First line.\nSecond line.\n\nNew paragraph."),
            note("Email jane@example.com about it."), note("C:\\Users\\jane is a folder."),
            note("\N{BULLET} one\n\N{BULLET} two"), note("Price: 5 & 6 EUR, 50% off"),
            note("It's 'quoted'"), note("\U00004e2d" * MAX_NOTE),
        ):
            for form in ("ADD_CONTACT_NOTE", "ADD_DEAL_NOTE"):
                self.assertEqual(check_body(form, body, placeholder=False), form, body)

    def test_largest_bodies_fit_one_argument(self) -> None:
        # Three-byte characters, the most that a character up to U+FFFF takes, at every limit.
        widest = "\U00004e2d"
        bodies = (
            note(widest * MAX_NOTE),
            deal(title=widest * MAX_TITLE, description=marked(widest * MAX_DESCRIPTION, HEX),
                 contact="9999999999", value=MAX_VALUE, group="9999999999", stage="9999999999",
                 owner="9999999999"),
            contact(email="x" * (MAX_EMAIL - 12) + "@example.com", firstName=widest * MAX_NAME,
                    lastName=widest * MAX_NAME, phone="1" * MAX_PHONE),
            note("\\" * MAX_NOTE),
        )
        for body in bodies:
            self.assertLessEqual(len(body.encode("utf-8")), MAX_ARGUMENT_BYTES)
        self.assertEqual(check_body("ADD_DEAL_NOTE", bodies[0], placeholder=False),
                         "ADD_DEAL_NOTE")
        self.assertEqual(check_body("CREATE_DEAL", bodies[1], placeholder=False), "CREATE_DEAL")
        self.assertEqual(check_body("CREATE_CONTACT", bodies[2], placeholder=False),
                         "CREATE_CONTACT")
        self.assertEqual(check_body("ADD_CONTACT_NOTE", bodies[3], placeholder=False),
                         "ADD_CONTACT_NOTE")


class RefusedTests(unittest.TestCase):
    def assertRefused(self, form: str, body: str) -> None:  # noqa: N802
        with self.assertRaises(AssertionError, msg=repr((form, body))):
            check_body(form, body, placeholder=False)

    def test_shape(self) -> None:
        for form, body in (
            ("ADD_CONTACT_NOTE", '{"note": {"note": "Hi\\n\\n' + MARKER + '"}}'),
            ("ADD_CONTACT_NOTE", ' {"note":{"note":"Hi\\n\\n' + MARKER + '"}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"Hi\\n\\n' + MARKER + '"}}\n'),
            ("ADD_CONTACT_NOTE", '[{"note":{"note":"Hi\\n\\n' + MARKER + '"}}]'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"H\\u0069\\n\\n' + MARKER + '"}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"Gr\\u00fc\\u00dfe\\n\\n' + MARKER + '"}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"a\\/b\\n\\n' + MARKER + '"}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"Hi\\n\\n' + MARKER + '","note":"x"}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"Hi\\n\\n' + MARKER + '"},"note":{}}'),
            ("ADD_CONTACT_NOTE", '{"note":{"note":"Hi\\n\\n' + MARKER + '"}'),
            ("ADD_CONTACT_NOTE", "@note.json"), ("ADD_CONTACT_NOTE", ""),
            ("ADD_CONTACT_NOTE", '{"note":"Hi"}'), ("ADD_CONTACT_NOTE", '{"note":null}'),
            ("CREATE_DEAL", deal().replace("1250000", "NaN")),
            ("CREATE_DEAL", deal().replace("1250000", "1.25e6")),
            ("CREATE_DEAL", deal().replace("1250000", "1250000.0")),
            ("CREATE_DEAL", deal().replace("1250000", "-0")),
            ("CREATE_CONTACT", contact().replace(":", ": ", 1)),
        ):
            self.assertRefused(form, body)

    def test_bodies_belong_to_their_form(self) -> None:
        for form in BODY_NAMES:
            for name in set(BODY_NAMES.values()) - {BODY_NAMES[form]}:
                with self.assertRaises(AssertionError):
                    check_body(form, name)
        self.assertRefused("UPDATE_CONTACT", contact(email="jane@example.com"))
        self.assertRefused("CREATE_CONTACT", contact(firstName="Jane"))
        self.assertRefused("UPDATE_DEAL", deal())
        self.assertRefused("CREATE_DEAL", compact({"deal": {"title": "x"}}))
        self.assertRefused("ADD_DEAL_NOTE", contact())
        self.assertRefused("CREATE_CONTACT", note("Hi"))
        self.assertRefused("CREATE_CONTACT", compact({"contacts": {"email": "a@b.cd"}}))

    def test_keys(self) -> None:
        for key, value in (
            ("fieldValues", [{"field": "1", "value": "x"}]), ("tags", ["vip"]),
            ("lists", [{"list": "1", "status": "1"}]), ("form", "1"), ("account", "1"),
            ("orgid", "1"), ("organization", "Acme"), ("allowNullEmail", True), ("ip4", "1.2.3.4"),
            ("whatsapp_id", "1"), ("channelIdentities", []), ("id", "42"), ("email2", "x"),
        ):
            self.assertRefused("CREATE_CONTACT", compact({"contact": {"email": "a@b.cd",
                                                                      key: value}}))
            self.assertRefused("UPDATE_CONTACT", compact({"contact": {"firstName": "A",
                                                                      key: value}}))
        self.assertRefused("UPDATE_CONTACT", compact({"contact": {"email": "a@b.cd"}}))
        self.assertRefused("UPDATE_CONTACT", compact({"contact": {}}))
        for key, value in (("status", 1), ("percent", 50), ("group", "2"), ("contact", "43"),
                           ("fields", []), ("account", "1"), ("description", MARKER)):
            self.assertRefused("UPDATE_DEAL", compact({"deal": {"title": "T", key: value}}))
        self.assertRefused("UPDATE_DEAL", compact({"deal": {}}))
        for key, value in (("status", 0), ("percent", 0), ("fields", []), ("account", "1")):
            self.assertRefused("CREATE_DEAL", deal(**{key: value}))
        for key in DEAL_KEYS:
            self.assertRefused("CREATE_DEAL", deal(**{key: None}))
        for key, value in (("mentionStrings", ["@alice"]), ("is_draft", True), ("listId", "1"),
                           ("relid", "42"), ("reltype", "Subscriber")):
            self.assertRefused("ADD_CONTACT_NOTE", compact({"note": {
                "note": marked("Hi", HEX), key: value}}))

    def test_key_order(self) -> None:
        self.assertRefused("CREATE_CONTACT", compact({"contact": {"firstName": "Jane",
                                                                  "email": "a@b.cd"}}))
        self.assertRefused("UPDATE_CONTACT", compact({"contact": {"phone": "1",
                                                                  "firstName": "Jane"}}))
        self.assertRefused("UPDATE_DEAL", compact({"deal": {"stage": "3", "value": 1}}))
        fields = json.loads(deal())["deal"]
        reordered = dict(reversed(list(fields.items())))
        self.assertRefused("CREATE_DEAL", compact({"deal": reordered}))
        self.assertEqual(CONTACT_KEYS, ("email", "firstName", "lastName", "phone"))

    def test_ids_values_and_currencies(self) -> None:
        for value in ("042", "0", "", "12345678901", "4 2", "-1", "1.0", "\U00000664\U00000662",
                      "CONTACT_ID", 42, None, ["42"]):
            self.assertRefused("CREATE_DEAL", deal(contact=value))
            self.assertRefused("UPDATE_DEAL", compact({"deal": {"stage": value}}))
        for value in (-1, MAX_VALUE + 1, 1.5, "1250000", True, False, None, [1]):
            self.assertRefused("CREATE_DEAL", deal(value=value))
            self.assertRefused("UPDATE_DEAL", compact({"deal": {"value": value}}))
        for value in ("USD", "us", "usdx", "u5d", "", "CURRENCY", 1, "\U00000443sd"):
            self.assertRefused("CREATE_DEAL", deal(currency=value))

    def test_email_and_phone(self) -> None:
        for value in ("", "jane", "jane@", "@example.com", "jane@example", "jane doe@example.com",
                      'jane"@example.com', "<jane@example.com>", "jane@example.com ",
                      "j\xe4ne@example.com", "jane@ex\U00000430mple.com", "a@b@example.com",
                      "x" * (MAX_EMAIL - 11) + "@example.com", "EMAIL", 1, None):
            self.assertRefused("CREATE_CONTACT", compact({"contact": {"email": value}}))
        for value in ("", "phone", "+", " 555", "555 ", "555\n1", "1" * (MAX_PHONE + 1),
                      "555/1234", "\U00000665\U00000665", 5550100, None, "PHONE"):
            self.assertRefused("UPDATE_CONTACT", compact({"contact": {"phone": value}}))

    def test_names_and_titles(self) -> None:
        for value in (
            "", " ", "Jane ", " Jane", "Ja\nne", "Ja\tne", 'Jane "JD" Doe', "<b>Jane</b>",
            "a > b", "x" * (MAX_NAME + 1), "Jane\U0000200bDoe", "Jane\U0000202eeoD",
            "Jane\U000000a0Doe", "Jane\U0000fe0f", "Jane\U0001f600", "@jane", "hi @jane",
            "hi \N{FULLWIDTH COMMERCIAL AT}jane", "Jane   Doe", "[branespace-activecampaign:x]",
            "\U00003164", "FIRST_NAME", 1, None,
        ):
            self.assertRefused("UPDATE_CONTACT", compact({"contact": {"firstName": value}}))
        for value in ("x" * (MAX_TITLE + 1), "Launch \U0001f680", "TITLE", "Deal\rname"):
            self.assertRefused("UPDATE_DEAL", compact({"deal": {"title": value}}))

    def test_texts_and_markers(self) -> None:
        for body in (
            note(""), note(" "), note("x" * (MAX_NOTE + 1)), note(" Hi"), note("Hi "),
            note("Hi \nthere"), note("Hi\n\n\nthere"), note("Hi   there"), note('Say "hi"'),
            note("<script>x</script>"), note("Hi\r\nthere"), note("Hi\tthere"),
            note("Hi\U0000200dthere"), note("Hi\U00002028there"), note("Hi\U0000e000"),
            note("Thanks @alice"), note("Thanks\n@alice"), note("Hi \U0001f44b"),
            note("See " + MARKER), note("[BRANESPACE-ACTIVECAMPAIGN:x]"),
            note("Hi", marker=HEX.upper()), note("Hi", marker=HEX[:-1]), note("Hi", marker="MARKER"),
            compact({"note": {"note": "Hi\n" + MARKER}}),
            compact({"note": {"note": "Hi\n\n" + MARKER + " "}}),
            compact({"note": {"note": "Hi"}}), compact({"note": {"note": MARKER}}),
            compact({"note": {"note": "TEXT\n\n[branespace-activecampaign:MARKER]"}}),
        ):
            self.assertRefused("ADD_DEAL_NOTE", body)
        for description in (marked("x" * (MAX_DESCRIPTION + 1), HEX), "Budget approved.",
                            "", MARKER + "\n\n" + MARKER, marked("a\U0001f600", HEX)):
            self.assertRefused("CREATE_DEAL", deal(description=description))


if __name__ == "__main__":
    unittest.main()
