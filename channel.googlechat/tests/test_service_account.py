"""Key validation, the JWT-bearer grant's exact shape and the per-scope token cache."""

from __future__ import annotations

import base64
import json
import pickle
import unittest
import urllib.parse
from unittest import mock

from googlechat_channel import google_api, rs256, service_account
from googlechat_channel.google_api import (
    CHAT_SCOPE,
    PUBSUB_SCOPE,
    GoogleApiError,
    GoogleUnavailable,
    Token,
)
from googlechat_channel.service_account import (
    Credentials,
    CredentialsClosed,
    KeyInvalid,
    parse_key,
)
from tests.doubles import (
    EMAIL,
    KEY,
    KEY_2048,
    KEY_2048_OTHER,
    KEY_4096,
    KEY_ID,
    PROJECT,
    TOKEN_URL,
    Google,
    key_document,
)


def segment(part: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def rejected(test, value):
    with test.assertRaises(KeyInvalid) as caught:
        parse_key(value)
    test.assertEqual(str(caught.exception), "service_account_key_invalid")
    # No chained exception: a JSONDecodeError would carry the whole key text.
    test.assertIsNone(caught.exception.__context__)
    test.assertIsNone(caught.exception.__cause__)


class KeyValidationTests(unittest.TestCase):
    def test_a_downloaded_key_in_every_pasted_form_is_accepted(self):
        pretty = key_document()
        forms = {
            "as downloaded": pretty,
            "stripped": pretty.strip(),
            "line breaks removed by a password field": pretty.replace("\n", ""),
            "compact": json.dumps(json.loads(pretty), separators=(",", ":")),
            "without universe_domain": key_document(universe_domain=None),
            "4096-bit": key_document(KEY_4096),
        }
        for name, text in forms.items():
            with self.subTest(name):
                account = parse_key(text)
                self.assertEqual(
                    (account.project, account.email, account.key_id), (PROJECT, EMAIL, KEY_ID)
                )
        self.assertNotEqual(parse_key(KEY).digest, parse_key(key_document(KEY_2048_OTHER)).digest)

    def test_other_credentials_and_mismatches_are_refused(self):
        cases = {
            "authorized_user": key_document(type="authorized_user"),
            "external_account": key_document(type="external_account"),
            "no type": key_document(type=None),
            "token uri": key_document(token_uri="https://evil.example/token"),
            "token uri path": key_document(token_uri=TOKEN_URL + "/"),
            "universe": key_document(universe_domain="example.com"),
            "project mismatch": key_document(project_id="other-project-1"),
            "project shape": key_document(project_id="Brane_Fixture"),
            "email elsewhere": key_document(client_email="someone@gmail.com"),
            "email another project": key_document(
                client_email="branespace-google-chat@other-project-1.iam.gserviceaccount.com"
            ),
            "email name shape": key_document(client_email=f"x@{PROJECT}.iam.gserviceaccount.com"),
            "developer email": key_document(
                client_email="123-compute@developer.gserviceaccount.com"
            ),
            "key id": key_document(private_key_id="xyz"),
            "key id uppercase": key_document(private_key_id=KEY_ID.upper()),
            "no key": key_document(private_key=None),
            "pkcs1 key": key_document(
                private_key=KEY_2048.replace("PRIVATE KEY", "RSA PRIVATE KEY")
            ),
            "non-string field": key_document(client_id=1),
            "duplicate member": key_document()[:-3] + ',\n  "type": "service_account"\n}',
            "not an object": "[]",
            "not json": "type=service_account",
            "empty": "",
            "oversized": " " * 16_385,
            "bytes": KEY.encode(),
            "lone surrogate": KEY.replace("100000000000000000001", "\ud800"),
        }
        for name, value in cases.items():
            with self.subTest(name):
                rejected(self, value)

    def test_nothing_shows_the_key(self):
        account = parse_key(KEY)
        self.assertEqual(repr(account), "<Google service account>")
        self.assertNotIn("PRIVATE", repr(account) + repr(Credentials(account)))
        with self.assertRaises(TypeError):
            pickle.dumps(account)
        with self.assertRaises(KeyInvalid) as caught:
            parse_key(key_document(project_id="other-project-1"))
        self.assertNotIn(PROJECT, str(caught.exception))


class GrantTests(unittest.TestCase):
    def setUp(self):
        service_account._tokens.clear()
        self.addCleanup(service_account._tokens.clear)
        self.google = Google()
        patcher = mock.patch.object(google_api, "https_transport", self.google)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.account = parse_key(KEY)

    def test_the_grant_request_shape(self):
        with mock.patch.object(service_account.time, "time", return_value=1_790_000_000.7):
            token = service_account.access_token(self.account, CHAT_SCOPE)
        [(kind, method, url, headers, body, timeout, limit)] = self.google.calls
        self.assertEqual((kind, method, url), ("token", "POST", TOKEN_URL))
        self.assertEqual(headers["Content-Type"], "application/x-www-form-urlencoded")
        self.assertNotIn("Authorization", headers)
        form = urllib.parse.parse_qs(body.decode("ascii"), strict_parsing=True)
        self.assertEqual(set(form), {"grant_type", "assertion"})
        self.assertEqual(form["grant_type"], ["urn:ietf:params:oauth:grant-type:jwt-bearer"])
        [assertion] = form["assertion"]
        header, claims, signature = assertion.split(".")
        self.assertEqual(segment(header), {"alg": "RS256", "typ": "JWT", "kid": KEY_ID})
        self.assertEqual(
            segment(claims),
            {
                "iss": EMAIL,
                "scope": CHAT_SCOPE,
                "aud": TOKEN_URL,
                "iat": 1_790_000_000,
                "exp": 1_790_000_300,
            },
        )
        raw = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        key = rs256.load_pem(KEY_2048)
        self.assertTrue(rs256.verify(key.n, key.e, f"{header}.{claims}".encode(), raw))
        self.assertEqual((type(token), token.scope), (Token, CHAT_SCOPE))
        self.assertEqual(repr(token), "<Google access token>")
        self.assertEqual((timeout, limit), (15.0, google_api.MAX_RESPONSE_BYTES))

    def test_one_token_per_scope_cached_until_five_minutes_before_expiry(self):
        chat = service_account.access_token(self.account, CHAT_SCOPE)
        pubsub = service_account.access_token(self.account, PUBSUB_SCOPE)
        self.assertNotEqual(chat.value, pubsub.value)
        scopes = [segment(assertion.split(".")[1])["scope"] for assertion in self.assertions()]
        self.assertEqual(scopes, [CHAT_SCOPE, PUBSUB_SCOPE])
        self.assertIs(service_account.access_token(self.account, CHAT_SCOPE), chat)
        self.assertEqual(self.google.kinds(), ["token", "token"])
        now = service_account.time.monotonic()
        with mock.patch.object(service_account.time, "monotonic", return_value=now + 3599 - 301):
            self.assertIs(service_account.access_token(self.account, CHAT_SCOPE), chat)
        with mock.patch.object(service_account.time, "monotonic", return_value=now + 3599 - 299):
            renewed = service_account.access_token(self.account, CHAT_SCOPE)
        self.assertNotEqual(renewed.value, chat.value)
        other = parse_key(key_document(KEY_2048_OTHER))
        service_account.access_token(other, CHAT_SCOPE)
        self.assertEqual(self.google.kinds(), ["token"] * 4)

    def assertions(self):
        return [
            urllib.parse.parse_qs(call[4].decode())["assertion"][0]
            for call in self.google.calls
            if call[0] == "token"
        ]

    def test_before_mint_runs_only_before_a_new_grant_and_may_refuse_it(self):
        calls = []
        service_account.access_token(
            self.account, PUBSUB_SCOPE, before_mint=lambda: calls.append(1)
        )
        service_account.access_token(
            self.account, PUBSUB_SCOPE, before_mint=lambda: calls.append(2)
        )
        self.assertEqual(calls, [1])
        refused = RuntimeError("inactive")
        with self.assertRaises(RuntimeError):
            service_account.access_token(
                self.account, CHAT_SCOPE, before_mint=mock.Mock(side_effect=refused)
            )
        self.assertEqual(self.google.kinds(), ["token"])

    def test_malformed_or_refused_grants(self):
        for response, error in (
            ((400, b""), GoogleApiError),
            ((503, b""), GoogleUnavailable),
            ({"access_token": "t", "expires_in": 3599, "token_type": "MAC"}, GoogleUnavailable),
            ({"access_token": "t", "expires_in": 300, "token_type": "Bearer"}, GoogleUnavailable),
            (
                {"access_token": "t t", "expires_in": 3599, "token_type": "Bearer"},
                GoogleUnavailable,
            ),
            ({"access_token": 7, "expires_in": 3599, "token_type": "Bearer"}, GoogleUnavailable),
            (
                {"access_token": "t", "expires_in": "3599", "token_type": "Bearer"},
                GoogleUnavailable,
            ),
        ):
            with self.subTest(response=response):
                self.google.responses["token"] = response
                with self.assertRaises(error):
                    service_account.access_token(self.account, CHAT_SCOPE)
        self.assertEqual(service_account._tokens, {})

    def test_only_the_two_scopes(self):
        for scope in ("https://www.googleapis.com/auth/cloud-platform", CHAT_SCOPE + " x"):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                service_account.access_token(self.account, scope)
        with self.assertRaises(ValueError):
            service_account.access_token(object(), CHAT_SCOPE)
        self.assertEqual(self.google.calls, [])

    def test_closed_credentials_mint_nothing_and_drop_their_tokens(self):
        credentials = Credentials(self.account)
        self.assertEqual(credentials.token(PUBSUB_SCOPE).scope, PUBSUB_SCOPE)
        other = parse_key(key_document(KEY_2048_OTHER))
        service_account.access_token(other, CHAT_SCOPE)
        credentials.close()
        with self.assertRaises(CredentialsClosed):
            credentials.token(PUBSUB_SCOPE)
        # This key's tokens are gone from memory; another key's are untouched.
        self.assertEqual({key[0] for key in service_account._tokens}, {other.digest})
        credentials.close()  # Idempotent.
        with self.assertRaises(TypeError):
            Credentials(KEY)

    def test_after_mint_runs_only_after_a_new_grant_and_its_refusal_keeps_nothing(self):
        checks = []

        def refuse():
            checks.append("refused")
            raise LookupError("revoked")

        with self.assertRaises(LookupError):
            service_account.access_token(self.account, CHAT_SCOPE, after_mint=refuse)
        self.assertEqual((checks, service_account._tokens), (["refused"], {}))
        self.assertEqual(self.google.kinds(), ["token"])
        token = service_account.access_token(
            self.account, CHAT_SCOPE, after_mint=lambda: checks.append("ok")
        )
        again = service_account.access_token(
            self.account, CHAT_SCOPE, after_mint=lambda: checks.append("cached")
        )
        self.assertIs(token, again)
        self.assertEqual(checks, ["refused", "ok"])


if __name__ == "__main__":
    unittest.main()
