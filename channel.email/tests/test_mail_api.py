"""The stdlib IMAP and SMTP clients against in-process fakes; no mail server is contacted."""

from __future__ import annotations

import ssl
import unittest
from datetime import UTC, datetime
from unittest import mock

from email_channel import mail_api
from email_channel.mail_api import Mailbox, MailRefused, MailUnavailable, internaldate, submit
from tests.doubles import ACCOUNT, PASSWORD, SENDER, SETTINGS, message, soon
from tests.servers import FakeIMAP, FakeSMTP, wired

PAYLOAD = b"From: brane@example.net\r\nTo: ivan@example.org\r\n\r\n.first\r\nsecond\r\n"
STARTTLS = {**SETTINGS, "smtp_port": 587, "smtp_security": "starttls"}


class TlsTests(unittest.TestCase):
    def test_every_connection_verifies_certificates_and_host_names(self):
        context = mail_api.tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertGreaterEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        # The stdlib fallbacks this replaces verify nothing.
        self.assertEqual(ssl._create_stdlib_context().verify_mode, ssl.CERT_NONE)

    def test_the_wraps_name_the_configured_hosts(self):
        imap, smtp = FakeIMAP(), FakeSMTP()
        with wired(imap, smtp) as (network, tls):
            Mailbox(SETTINGS, PASSWORD).close()
            submit(SETTINGS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
        self.assertEqual(tls.hosts, ["imap.example.net", "smtp.example.net"])
        self.assertEqual(network.connections, [("imap.example.net", 993), ("smtp.example.net", 465)])

    def test_internaldate_is_parsed_without_the_locale(self):
        self.assertEqual(
            internaldate(b'(INTERNALDATE " 1-Dec-2026 10:00:05 -0130")'),
            datetime(2026, 12, 1, 11, 30, 5, tzinfo=UTC),
        )
        for meta in (b'INTERNALDATE "1-Dec-2026 10:00:05 +0000"', b'INTERNALDATE "31-Foo-2026 '
                     b'10:00:05 +0000"', b'INTERNALDATE "31-Feb-2026 10:00:05 +0000"', b"x"):
            with self.subTest(meta=meta), self.assertRaises(MailUnavailable):
                internaldate(meta)


class MailboxTests(unittest.TestCase):
    def open(self, imap, **options):
        with wired(imap):
            return Mailbox({**SETTINGS, **options}, PASSWORD)

    def test_a_read_only_session_starts_at_the_live_tail(self):
        imap = FakeIMAP(uidnext=40)
        imap.deliver(message(), soon())  # Already waiting: uid 40, before the session.
        with wired(imap):
            mailbox = Mailbox(SETTINGS, PASSWORD)
            self.assertEqual((mailbox.uidvalidity, mailbox.next_uid, mailbox.exists), (7, 41, 1))
            self.assertEqual(mailbox.poll(), [])
            uid = imap.deliver(message("Book a table"), soon())
            self.assertEqual(mailbox.poll(), [uid])
            fetched = mailbox.fetch(uid)
            self.assertEqual((fetched.uid, fetched.size), (uid, len(fetched.raw)))
            self.assertIn(b"Book a table", fetched.raw)
            self.assertIsNotNone(fetched.received.utcoffset())
            self.assertEqual(mailbox.poll(), [])  # "41:*" still names the last message.
            mailbox.close()
        verbs = imap.verbs()
        # Newer 3.14 releases of imaplib also re-read CAPABILITY after LOGIN.
        self.assertEqual(verbs[0], "CAPABILITY")
        self.assertEqual([verb for verb in verbs if verb != "CAPABILITY"][:2], ["LOGIN", "EXAMINE"])
        self.assertEqual(verbs[-1], "LOGOUT")
        self.assertTrue(set(verbs) <= {"CAPABILITY", "LOGIN", "EXAMINE", "NOOP", "UID SEARCH",
                                       "UID FETCH", "LOGOUT"})
        [fetch] = [args for verb, args in imap.commands if verb == "UID FETCH"]
        self.assertIn(b"BODY.PEEK[]<0.262145>", fetch)
        [login] = [args for verb, args in imap.commands if verb == "LOGIN"]
        self.assertEqual(login, b'"brane@example.net" "fixture-app-password 1234"')

    def test_fetch_reads_items_after_the_literal_and_skips_other_responses(self):
        imap = FakeIMAP()
        imap.uid_after_literal = True
        imap.extra_fetch = b"* 1 FETCH (FLAGS (\\Seen))\r\n"
        with wired(imap):
            mailbox = Mailbox(SETTINGS, PASSWORD)
            uid = imap.deliver(message(), soon())
            self.assertEqual(mailbox.poll(), [uid])
            self.assertEqual(mailbox.fetch(uid).uid, uid)
            self.assertIsNone(mailbox.fetch(uid + 5))  # Expunged meanwhile: nothing to read.
            with self.assertRaises(MailUnavailable):
                mailbox.fetch(uid)  # Never behind the cursor.
            mailbox.close()

    def test_recent_headers_read_only_the_evidence_fields(self):
        imap = FakeIMAP()
        for text in ("one", "two", "three"):
            imap.deliver(message(text), soon())
        with wired(imap):
            mailbox = Mailbox(SETTINGS, PASSWORD)
            found = mailbox.recent_headers(2)
            mailbox.close()
        self.assertEqual([item.uid for item in found], [41, 42])
        for item in found:
            self.assertIn(b"Authentication-Results:", item.raw)
            self.assertNotIn(b"Subject:", item.raw)
            self.assertNotIn(b"Plan", item.raw)
        [fetch] = [args for verb, args in imap.commands if verb == "FETCH"]
        self.assertTrue(fetch.startswith(b"2:3 (UID INTERNALDATE BODY.PEEK[HEADER.FIELDS ("))
        with wired(FakeIMAP()):
            empty = Mailbox(SETTINGS, PASSWORD)
            self.assertEqual(empty.recent_headers(100), [])
            empty.close()

    def test_failures_to_start_are_content_free(self):
        cases = (
            (FakeIMAP(capabilities="IMAP4"), {}),
            (FakeIMAP(capabilities="IMAP4rev1 LOGINDISABLED"), {}),
            (FakeIMAP(), {"username": "other@example.net"}),
            (FakeIMAP(mailbox="Branespace"), {}),
        )
        for imap, options in cases:
            with self.subTest(capabilities=imap.capabilities, options=options):
                with self.assertRaises(MailUnavailable) as raised:
                    self.open(imap, **options)
                self.assertNotIn(PASSWORD, str(raised.exception))
                self.assertIsNone(raised.exception.__cause__)
                if options:
                    self.assertNotIn("EXAMINE", imap.verbs())  # A refused sign-in reads nothing.
        with wired():
            with self.assertRaises(MailUnavailable):
                Mailbox(SETTINGS, PASSWORD)  # Nothing listens there.

    def test_loss_refusal_or_drift_ends_the_session(self):
        for change in ("bye", "close", "no", "validity"):
            with self.subTest(change=change):
                imap = FakeIMAP()
                with wired(imap):
                    mailbox = Mailbox(SETTINGS, PASSWORD)
                    if change == "validity":
                        imap.change_validity = True
                    else:
                        imap.fail["NOOP"] = change
                    with self.assertRaises(MailUnavailable):
                        mailbox.poll()
                    mailbox.close()

    def test_a_silent_server_times_out(self):
        imap = FakeIMAP()
        with wired(imap):
            mailbox = Mailbox(SETTINGS, PASSWORD, timeout=0.3)
            imap.fail["NOOP"] = "silent"
            with self.assertRaises(MailUnavailable):
                mailbox.poll()
            mailbox.close()

    def test_literals_are_bounded(self):
        imap = FakeIMAP()
        imap.ignore_partial = True
        with wired(imap), mock.patch.object(mail_api, "MAX_MESSAGE_BYTES", 64):
            mailbox = Mailbox(SETTINGS, PASSWORD)
            uid = imap.deliver(message("x" * 500), soon())
            self.assertEqual(mailbox.poll(), [uid])
            with self.assertRaises(MailUnavailable):
                mailbox.fetch(uid)
            mailbox.close()


class SubmitTests(unittest.TestCase):
    def test_one_submission_over_implicit_tls(self):
        smtp = FakeSMTP()
        with wired(smtp):
            submit(SETTINGS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
        [session] = smtp.sessions
        self.assertEqual(session["ehlo"], ["[127.0.0.1]"])
        self.assertEqual(session["auth"], (ACCOUNT, True))
        self.assertEqual(session["mail"], ["mail from:<brane@example.net>"])
        self.assertEqual(session["rcpt"], ["rcpt to:<ivan@example.org>"])
        self.assertEqual(session["data"], PAYLOAD)
        self.assertTrue(session.get("quit"))

    def test_starttls_is_required_before_the_password(self):
        smtp = FakeSMTP(port=587, starttls=True)
        with wired(smtp) as (_, tls):
            submit(STARTTLS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
        [session] = smtp.sessions
        self.assertEqual((session["ehlo"], tls.hosts), (["[127.0.0.1]"] * 2, ["smtp.example.net"]))
        self.assertEqual(session["auth"], (ACCOUNT, True))
        plain = FakeSMTP(port=587, starttls=True, offer_starttls=False)
        with wired(plain), self.assertRaises(MailRefused):
            submit(STARTTLS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
        [session] = plain.sessions
        self.assertEqual((session["auth"], session["mail"]), (None, []))

    def test_definite_refusals_are_distinct_from_uncertain_outcomes(self):
        cases = (
            ({"MAIL": "550 No"}, MailRefused, False),
            ({"RCPT": "550 No such user"}, MailRefused, False),
            ({"RCPT": "452 Try later"}, MailRefused, False),
            ({"DATA": "554 No"}, MailRefused, False),
            ({"END": "552 Too big"}, MailRefused, True),
            ({"END": "451 Later"}, MailRefused, True),
            ({"END": "close"}, MailUnavailable, True),
            ({"END": "999 What"}, MailUnavailable, True),
        )
        for replies, error, sent in cases:
            with self.subTest(replies=replies):
                smtp = FakeSMTP(replies=replies)
                with wired(smtp), self.assertRaises(error) as raised:
                    submit(SETTINGS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
                self.assertNotIn(PASSWORD, str(raised.exception))
                self.assertIsNone(raised.exception.__cause__)
                context = raised.exception.__context__
                self.assertTrue(context is None or raised.exception.__suppress_context__)
                [session] = smtp.sessions  # One attempt, never repeated.
                self.assertEqual("data" in session, sent)

    def test_failures_before_any_data_send_nothing(self):
        with wired(), self.assertRaises(MailRefused):
            submit(SETTINGS, PASSWORD, ACCOUNT, SENDER, PAYLOAD)
        smtp = FakeSMTP()
        with wired(smtp), self.assertRaises(MailRefused):
            submit(SETTINGS, "wrong password", ACCOUNT, SENDER, PAYLOAD)
        self.assertEqual(smtp.sessions[0]["mail"], [])
        with wired(smtp), self.assertRaises(MailRefused):
            submit(SETTINGS, PASSWORD, ACCOUNT, SENDER, b"")


if __name__ == "__main__":
    unittest.main()
