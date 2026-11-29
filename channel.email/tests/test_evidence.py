"""Authentication-Results evidence: only the trusted server's topmost field counts."""

from __future__ import annotations

import unittest

from email_channel.evidence import authserv_id, parse, sender_authenticated
from tests.doubles import AUTHSERV, PASS

DOMAIN = "example.org"


def trusted(*fields):
    return sender_authenticated(list(fields), AUTHSERV, DOMAIN)


class ParseTests(unittest.TestCase):
    def test_a_folded_field_with_comments_and_quotes_parses(self):
        identity, results = parse(PASS)
        self.assertEqual(identity, AUTHSERV)
        self.assertEqual([(r.method, r.result) for r in results], [
            ("dkim", "pass"), ("spf", "pass"), ("dmarc", "pass")
        ])
        self.assertEqual(results[0].properties["header.i"], "@example.org")
        self.assertEqual(results[0].properties["header.b"], "AbC/+0=")
        self.assertEqual(results[2].properties, {"header.from": "example.org"})
        quoted = parse('"MX.Example.NET" 1; dkim = pass reason="good (yes); fine" header.d=x.org')
        self.assertEqual(quoted[0], AUTHSERV)
        self.assertEqual(quoted[1][0].properties, {"reason": "good (yes); fine", "header.d": "x.org"})
        self.assertEqual(parse(f"{AUTHSERV}; none"), (AUTHSERV, ()))
        self.assertEqual(len(parse(f"{AUTHSERV}; dkim/1=pass header.d=example.org;")[1]), 1)

    def test_malformed_fields_never_parse(self):
        for field in (
            "spf=pass smtp.mailfrom=example.org; dmarc=pass header.from=example.org",
            f"{AUTHSERV}; dmarc=pass header.from=example.org header.from=example.org",
            f"{AUTHSERV}; dmarc=pass (unclosed header.from=example.org",
            f"{AUTHSERV}; dmarc=pass header.from=\"example.org",
            f"{AUTHSERV};; dmarc=pass header.from=example.org",
            f"{AUTHSERV}; =pass",
            f"{AUTHSERV}; dmarc",
            f"{AUTHSERV}; dmarc=pass header.from=caf" + chr(0xE9) + ".org",
            f"{AUTHSERV}; dmarc=pass\x00 header.from=example.org",
            f"{AUTHSERV}; dmarc=pass header.from=" + "a" * 9_000,
            "",
            None,
        ):
            with self.subTest(field=str(field)[:60]):
                self.assertIsNone(parse(field))

    def test_the_id_comes_from_the_opening_segment_only(self):
        self.assertEqual(authserv_id(f"{AUTHSERV.upper()} (comment); x=y"), AUTHSERV)
        tail = f"{AUTHSERV}; spf=pass smtp.mailfrom=" + chr(0xFC) + "@evil.example"
        self.assertEqual(authserv_id(tail), AUTHSERV)
        self.assertEqual(authserv_id(f"{AUTHSERV}; dkim=pass header.b=" + "A" * 9_000), AUTHSERV)
        for field in ("spf=pass (ip) smtp.mailfrom=x", "a b c; x=y", "(only a comment); x", 7):
            with self.subTest(field=field):
                self.assertIsNone(authserv_id(field))


class TrustTests(unittest.TestCase):
    def test_dmarc_pass_or_an_exactly_aligned_dkim_pass_authenticates(self):
        self.assertTrue(trusted(PASS))
        self.assertTrue(trusted(f"{AUTHSERV}; dmarc=pass header.from=EXAMPLE.org"))
        self.assertTrue(trusted(f"{AUTHSERV}; dkim=pass header.d=example.org"))
        self.assertTrue(trusted(f"{AUTHSERV}; dkim=pass header.i=ivan@example.org"))
        self.assertTrue(trusted(f"{AUTHSERV}; dmarc=none header.from=example.org; dkim=pass header.d=example.org"))
        self.assertTrue(
            trusted(f"{AUTHSERV}; dmarc=bestguesspass header.from=example.org; dkim=pass header.i=@example.org")
        )
        self.assertTrue(
            trusted(f"{AUTHSERV}; dkim=fail header.d=example.org; dkim=pass header.d=example.org")
        )

    def test_anything_else_is_refused(self):
        for field in (
            f"{AUTHSERV}; dmarc=fail header.from=example.org; dkim=pass header.d=example.org",
            f"{AUTHSERV}; dmarc=temperror header.from=example.org; dkim=pass header.d=example.org",
            f"{AUTHSERV}; dmarc=pass header.from=other.example; dkim=pass header.d=example.org",
            f"{AUTHSERV}; dmarc=pass",
            f"{AUTHSERV}; dkim=pass header.d=mail.example.org",
            f"{AUTHSERV}; dkim=pass header.d=org",
            f"{AUTHSERV}; dkim=pass header.d=other.example header.i=@example.org",
            f"{AUTHSERV}; dkim=pass header.i=example.org",
            f"{AUTHSERV}; dkim=neutral header.d=example.org",
            f"{AUTHSERV}; spf=pass smtp.mailfrom=example.org",
            f"{AUTHSERV}; none",
            "spf=pass (ip) smtp.mailfrom=example.org; dkim=pass header.d=example.org;"
            "dmarc=pass action=none header.from=example.org",
            "other.example; dmarc=pass header.from=example.org",
        ):
            with self.subTest(field=field):
                self.assertFalse(trusted(field))
        self.assertFalse(trusted())

    def test_only_the_topmost_field_with_the_trusted_id_counts(self):
        forged = f"{AUTHSERV}; dmarc=pass header.from=example.org"
        genuine_fail = f"{AUTHSERV}; dmarc=fail header.from=example.org"
        self.assertFalse(trusted(genuine_fail, forged))
        self.assertTrue(trusted("bimi.example; bimi=skipped", forged, genuine_fail))
        self.assertTrue(trusted("other.example; dmarc=fail header.from=example.org", PASS))

    def test_an_unreadable_trusted_field_refuses_instead_of_falling_through(self):
        forged = f"{AUTHSERV}; dmarc=pass header.from=example.org"
        for genuine in (
            f"{AUTHSERV}; spf=pass smtp.mailfrom=" + chr(0xFC) + "@evil.example",
            f"{AUTHSERV}; dkim=pass header.b=" + "A" * 9_000,
            f"{AUTHSERV}; spf=pass smtp.mailfrom=\"unbalanced@evil.example",
        ):
            with self.subTest(genuine=genuine[:50]):
                self.assertFalse(trusted(genuine, forged))


if __name__ == "__main__":
    unittest.main()
