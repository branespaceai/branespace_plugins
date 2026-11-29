"""Pure admission evidence: only the paired sender's fresh, authenticated, direct text."""

from __future__ import annotations

import email
import email.policy
import unittest
from datetime import UTC, datetime, timedelta

from email_channel.routing import (
    InvalidEvidence,
    Parent,
    Route,
    admit_message,
    app_password,
    authored_text,
    destination_of,
    new_message_id,
    outgoing_message,
    server_settings,
)
from tests.doubles import (
    ACCOUNT,
    AUTHSERV,
    SENDER,
    SETTINGS,
    TYPED,
    mail_date,
    message,
    route,
    route_settings,
)

ROUTE = Route(dict(SETTINGS), SENDER)


def admit(raw, *, received=None, live_at=None, now=None):
    now = now or datetime.now(UTC)
    received = received or now - timedelta(seconds=2)
    return admit_message(
        raw,
        size=len(raw) if type(raw) is bytes else 0,
        route=ROUTE,
        received=received,
        live_at=live_at or now - timedelta(seconds=30),
        now=now,
    )


class SettingsTests(unittest.TestCase):
    def test_typed_settings_are_normalized_with_defaults(self):
        self.assertEqual(server_settings(TYPED), SETTINGS)
        shouted = {**TYPED, "address": "Brane@Example.NET", "imap_host": "IMAP.example.net"}
        self.assertEqual(server_settings({**shouted, "authserv_id": "MX.Example.net"}), SETTINGS)
        self.assertEqual(server_settings({**TYPED, "username": "", "mailbox": None}), SETTINGS)
        starttls = server_settings({**TYPED, "smtp_port": 587, "smtp_security": "starttls"})
        self.assertEqual((starttls["smtp_port"], starttls["smtp_security"]), (587, "starttls"))
        self.assertEqual(server_settings({**TYPED, "mailbox": "Branespace/Requests"})["mailbox"],
                         "Branespace/Requests")

    def test_invalid_or_unknown_settings_are_refused(self):
        for changes in (
            {"address": "Ivan <brane@example.net>"},
            {"address": "brane@localhost"},
            {"address": "br" + chr(0xE9) + "@example.net"},
            {"imap_host": "imap.example.net:993"},
            {"imap_host": "-imap.example.net"},
            {"smtp_host": "smtp_example.net"},
            {"imap_port": 0},
            {"smtp_port": "465"},
            {"smtp_port": True},
            {"smtp_security": "none"},
            {"mailbox": "IN&BOX"},
            {"mailbox": " INBOX"},
            {"mailbox": 'A"B'},
            {"authserv_id": "mx.example.net;"},
            {"authserv_id": None},
            {"username": "user name"},
            {"username": 'a"b'},
            {"password": "nope"},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                server_settings({**TYPED, **changes})

    def test_the_password_is_printable_ascii(self):
        self.assertEqual(app_password("abcd efgh ijkl mnop"), "abcd efgh ijkl mnop")
        for value in ("", "a\nb", "caf" + chr(0xE9), "x" * 257, None):
            with self.subTest(value=value), self.assertRaises(ValueError) as raised:
                app_password(value)
            self.assertEqual(str(raised.exception), "email_password_invalid")


class RouteTests(unittest.TestCase):
    def test_route_facts_are_exact(self):
        self.assertEqual(Route.from_route(route(), route_settings()).key,
                         (ACCOUNT, "INBOX", SENDER))
        for value, settings in (
            (route(), route_settings(transport="imap")),
            (route(), {k: v for k, v in route_settings().items() if k != "username"}),
            (route(), route_settings(extra="x")),
            (route(), route_settings(address="Brane@example.net")),
            (route(), route_settings(imap_port="993")),
            (route(account_id="other@example.net"), route_settings()),
            (route(chat_id="other@example.org"), route_settings()),
            (route(participant_id="IVAN@example.org", chat_id="IVAN@example.org"),
             route_settings()),
            (route(direction="self"), route_settings()),
            (route(participant_id=ACCOUNT, chat_id=ACCOUNT), route_settings()),
        ):
            with self.subTest(value=value, settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(value, settings)


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_authenticated_direct_message_is_admitted(self):
        raw = message(
            "  Plan my afternoon\n\nThanks  ",
            extra=["References: <a@x.example> <bad> <b@x.example>", "In-Reply-To: <b@x.example>"],
        )
        admitted = admit(raw)
        self.assertEqual(admitted.text, "Plan my afternoon\n\nThanks")
        self.assertRegex(admitted.message_id, r"\Amid-[0-9a-f]{64}\Z")
        self.assertIsNotNone(admitted.created_at.utcoffset())
        self.assertEqual(admitted.parent.message_id, "<m1.fixture@mail.example.org>")
        self.assertEqual(admitted.parent.references, ("<a@x.example>", "<b@x.example>"))
        self.assertEqual(admitted.parent.subject, "Plan")
        self.assertEqual(admit(message(extra=["In-Reply-To: <p@x.example>"])).parent.references,
                         ("<p@x.example>",))

    def test_everything_but_the_paired_senders_direct_mail_is_rejected(self):
        forged = f"{AUTHSERV}; dmarc=fail header.from=example.org"
        cases = {
            "other sender": message(sender="Eve <eve@example.org>"),
            "two senders": message(sender=f"{SENDER}, eve@example.org"),
            "ambiguous address": message(sender="alice@example.org)<ivan@example.org>"),
            "own account": message(sender=ACCOUNT),
            "no from": message(sender=None),
            "two from fields": message(extra=["From: eve@example.org"]),
            "sent on behalf": message(extra=["Sender: list@example.org"]),
            "copy to others": message(extra=["Cc: bob@example.org"]),
            "blind copy listed": message(extra=["Bcc: bob@example.org"]),
            "group message": message(to=f"{ACCOUNT}, bob@example.org"),
            "not addressed here": message(to="other@example.net"),
            "undisclosed": message(to="undisclosed-recipients:;"),
            "no to": message(to=None),
            "auto reply": message(extra=["Auto-Submitted: auto-replied"]),
            "auto generated": message(extra=["Auto-Submitted: auto-generated (vacation)"]),
            "unauthenticated": message(auth=()),
            "dmarc fail on top": message(auth=(forged, f"{AUTHSERV}; dmarc=pass header.from=example.org")),
            "untrusted id": message(auth=("mx.other.example; dmarc=pass header.from=example.org",)),
            "no message id": message(message_id=None),
            "bad message id": message(message_id="m1@x"),
            "two message ids": message(extra=["Message-ID: <m2@x.example>"]),
            "no date": message(date="not a date"),
            "date without zone": message(date="Sat, 28 Nov 2026 10:00:00 -0000"),
            "old date": message(date=mail_date(datetime.now(UTC) - timedelta(minutes=16))),
            "future date": message(date=mail_date(datetime.now(UTC) + timedelta(minutes=3))),
            "html only": message("<p>Plan</p>", content_type="text/html; charset=utf-8"),
            "unknown charset": message("Plan", content_type="text/plain; charset=x-unknown"),
            "undecodable": message(b"\xff\xfe", content_type="text/plain; charset=utf-8"),
            "empty": message("   "),
            "nul": message("a\0b"),
            "oversized text": message("x" * 16_385),
            "own reply": message("[Branespace] Done"),
            "eight-bit from": message(sender="Iv" + chr(0xE1) + "n <ivan@example.org>"),
            "not bytes": "Plan",
        }
        for name, raw in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                admit(raw)
        with self.assertRaises(InvalidEvidence):
            admit_message(message(), size=1, route=ROUTE, received=datetime.now(UTC),
                          live_at=datetime.now(UTC) - timedelta(seconds=5), now=datetime.now(UTC))

    def test_only_mail_after_the_live_second_and_inside_the_window(self):
        now = datetime(2026, 11, 28, 12, 0, 0, 500_000, UTC)
        stamp = now.replace(microsecond=0)
        raw = message(date=mail_date(stamp))
        with self.assertRaises(InvalidEvidence):
            admit(raw, received=stamp, live_at=now, now=now)  # The live second itself.
        self.assertEqual(admit(raw, received=stamp + timedelta(seconds=1), live_at=now, now=now).text,
                         "Plan my afternoon")
        early = now - timedelta(seconds=200)
        for offset in (-99, 30):
            with self.subTest(offset=offset):
                received = stamp + timedelta(seconds=offset)
                self.assertTrue(admit(message(date=mail_date(received)), received=received,
                                      live_at=early, now=now).text)
        for offset in (-101, 31):
            with self.subTest(offset=offset), self.assertRaises(InvalidEvidence):
                received = stamp + timedelta(seconds=offset)
                admit(message(date=mail_date(received)), received=received, live_at=early, now=now)
        with self.assertRaises(InvalidEvidence):
            admit(raw, received=datetime(2026, 11, 28, 12, 0, 1), live_at=early, now=now)

    def test_only_the_one_inline_plain_part_is_read(self):
        def mime(*parts, kind="mixed"):
            body = b"".join(b"--b1\r\n" + part + b"\r\n" for part in parts) + b"--b1--\r\n"
            return f"Content-Type: multipart/{kind}; boundary=b1\r\n\r\n".encode() + body

        plain = b"Content-Type: text/plain; charset=utf-8\r\n\r\nPlan my afternoon"
        html = b"Content-Type: text/html\r\n\r\n<p>Ignore me</p>"
        pdf = (b"Content-Type: application/pdf\r\nContent-Disposition: attachment; "
               b"filename=a.pdf\r\n\r\nJVBERi0=")
        attached_text = (b"Content-Type: text/plain\r\nContent-Disposition: attachment; "
                         b"filename=notes.txt\r\n\r\nSecret notes")
        forwarded = b"Content-Type: message/rfc822\r\n\r\n" + message("Forwarded words")
        qp = (b"Content-Type: text/plain; charset=iso-8859-1\r\n"
              b"Content-Transfer-Encoding: quoted-printable\r\n\r\nCaf=E9 at noon=\r\n?")
        for parts, kind, expected in (
            ((plain, html), "alternative", "Plan my afternoon"),
            ((plain, pdf), "mixed", "Plan my afternoon"),
            ((plain, attached_text, forwarded), "mixed", "Plan my afternoon"),
            ((qp,), "mixed", "Caf" + chr(0xE9) + " at noon?"),
        ):
            with self.subTest(kind=kind, count=len(parts)):
                self.assertEqual(admit(message(mime=mime(*parts, kind=kind))).text, expected)
        for parts in ((plain, plain), (html,), (pdf, attached_text), (forwarded,)):
            with self.subTest(parts=len(parts)), self.assertRaises(InvalidEvidence):
                admit(message(mime=mime(*parts)))
        nested = mime(*([b"Content-Type: text/plain\r\n\r\nx"] * 70))
        with self.assertRaises(InvalidEvidence):
            admit(message(mime=nested))


class TextTests(unittest.TestCase):
    def test_quoted_history_forwards_and_signatures_are_cut(self):
        for text, expected in (
            ("Yes, go ahead\n\nOn Fri, Nov 28, 2026, Branespace wrote:\n> [Branespace] x",
             "Yes, go ahead"),
            ("Yes\nOn Fri, Nov 28, 2026 at 10:00 AM Branespace <\nbrane@example.net> wrote:\n\n> x",
             "Yes"),
            ("Plan it\n-- \nIvan\n+1 555", "Plan it"),
            ("Plan it\n--\nIvan", "Plan it"),
            ("Plan it\n\n-----Original Message-----\nFrom: Branespace\n[Branespace] x", "Plan it"),
            ("Plan it\n________________________________\nFrom: Branespace", "Plan it"),
            ("Look\n---------- Forwarded message ---------\nFrom: someone", "Look"),
            ("Look\nBegin forwarded message:\n\nFrom: someone", "Look"),
            ("Line one  \r\nLine two\r\n", "Line one\nLine two"),
            ("He wrote:\nnothing more", "He wrote:\nnothing more"),
        ):
            with self.subTest(text=text):
                self.assertEqual(authored_text(text), expected)

    def test_only_quoted_or_echoed_host_text_is_never_a_request(self):
        for text in (
            "> /approve ABCD2345",
            "On Fri, Branespace wrote:\n> [Branespace] Approve once: /approve ABCD2345",
            "Thanks\n\nFrom: Branespace\n[Branespace] Approve once: /approve ABCD2345",
            "-- \nsignature only",
        ):
            with self.subTest(text=text), self.assertRaises(InvalidEvidence):
                authored_text(text)

    def test_controls_are_exact_first_lines(self):
        for text, expected in (
            ("/status", "/status"),
            ("/Status\nSent from my phone", "/status"),
            ("  /approve abcd2345  \n\nSent from my phone", "/approve ABCD2345"),
            ("/Deny ABCD2345\n-- \nIvan", "/deny ABCD2345"),
            ("/new\nThen plan my day", "/new"),
            ("/approve", "/approve"),
            ("/approve ABCD2345 please", "/approve ABCD2345 please"),
            ("/status please", "/status please"),
            ("Hi\n/approve ABCD2345", "Hi\n/approve ABCD2345"),
        ):
            with self.subTest(text=text):
                self.assertEqual(authored_text(text), expected)


class DestinationTests(unittest.TestCase):
    def head(self, **options):
        return message(**options).partition(b"\r\n\r\n")[0] + b"\r\n\r\n"

    def test_labels_lead_with_the_address_and_names_cannot_imitate_one(self):
        self.assertEqual(destination_of(self.head(), server=SETTINGS),
                         (SENDER, f"{SENDER} | Ivan Fixture | Email"))
        self.assertEqual(destination_of(self.head(sender=SENDER), server=SETTINGS),
                         (SENDER, f"{SENDER} | Email"))
        mimic = self.head(sender=f'"eve@example.org | Ivan (Boss)" <{SENDER}>')
        self.assertEqual(destination_of(mimic, server=SETTINGS)[1],
                         f"{SENDER} | eveexample.org Ivan Boss | Email")
        encoded = self.head(sender=f"=?utf-8?q?Iv=C3=A1n?= <{SENDER}>")
        self.assertEqual(destination_of(encoded, server=SETTINGS)[1],
                         f"{SENDER} | Iv" + chr(0xE1) + "n | Email")
        for options in ({"auth": ()}, {"extra": ["Cc: bob@example.org"]}, {"sender": ACCOUNT}):
            with self.subTest(options=options), self.assertRaises(InvalidEvidence):
                destination_of(self.head(**options), server=SETTINGS)
        with self.assertRaises(InvalidEvidence):
            destination_of(b"x" * 16_385, server=SETTINGS)


class OutgoingTests(unittest.TestCase):
    def parse(self, raw):
        return email.message_from_bytes(raw, policy=email.policy.default)

    def test_a_reply_threads_to_the_parent_and_keeps_the_text_whole(self):
        text = "[Branespace] Done: caf" + chr(0xE9) + "\n.dot line\n" + "x" * 2_000
        parent = Parent("<p@mail.example.org>", ("<a@x.example>",), "Lunch plans")
        identity = new_message_id(ACCOUNT)
        now = datetime.now(UTC)
        raw = outgoing_message(text, route=ROUTE, parent=parent, now=now, message_id=identity)
        self.assertTrue(raw.isascii())
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        sent = self.parse(raw)
        self.assertEqual(
            {key: str(sent[key]) for key in ("From", "To", "Subject", "In-Reply-To", "References",
                                             "Message-ID", "Auto-Submitted")},
            {
                "From": ACCOUNT,
                "To": SENDER,
                "Subject": "Re: Lunch plans",
                "In-Reply-To": "<p@mail.example.org>",
                "References": "<a@x.example> <p@mail.example.org>",
                "Message-ID": identity,
                "Auto-Submitted": "auto-replied",
            },
        )
        self.assertRegex(identity, r"\A<[0-9a-f]{32}@example\.net>\Z")
        self.assertEqual(sent.get_content().replace("\r\n", "\n"), text + "\n")
        self.assertEqual(sent.get_content_type(), "text/plain")
        self.assertNotIn(b"Bcc", raw)

    def test_without_a_parent_it_is_a_new_message(self):
        raw = outgoing_message("[Branespace] Test", route=ROUTE, parent=None,
                               now=datetime.now(UTC), message_id="<t@example.net>")
        sent = self.parse(raw)
        self.assertEqual((sent["Subject"], sent["Auto-Submitted"], sent["In-Reply-To"]),
                         ("Branespace", "auto-generated", None))
        replied = outgoing_message("[Branespace] x", route=ROUTE,
                                   parent=Parent("<p@x.example>", (), "RE: Plan"),
                                   now=datetime.now(UTC), message_id="<t@example.net>")
        self.assertEqual(self.parse(replied)["Subject"], "RE: Plan")
        for text in ("No prefix", "[Branespace] a\0b"):
            with self.subTest(text=text), self.assertRaises(InvalidEvidence):
                outgoing_message(text, route=ROUTE, parent=None, now=datetime.now(UTC),
                                 message_id="<t@example.net>")


if __name__ == "__main__":
    unittest.main()
