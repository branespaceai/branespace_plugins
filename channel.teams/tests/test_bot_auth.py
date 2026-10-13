"""Every Bot Framework token check, including the ones attackers try first."""

from __future__ import annotations

import json
import time
import unittest

from teams_channel import bot_auth
from teams_channel.bot_auth import TokenRejected, UnknownKey, parse_keys, verify
from tests.doubles import CLIENT, KID, SERVICE_URL, TEST_N, b64url, jwks, sign, token

KEYS = parse_keys(jwks())


def check(value, *, audience=CLIENT, now=None, keys=KEYS):
    return verify(value, keys, audience=audience, now=time.time() if now is None else now)


class VerifyTests(unittest.TestCase):
    def test_a_valid_token_yields_its_service_url_and_endorsements(self):
        self.assertEqual(check("Bearer " + token()), (SERVICE_URL, frozenset({"msteams"})))

    def test_claims_must_match_exactly(self):
        now = int(time.time())
        cases = {
            "issuer": token(iss="https://api.botframework.com.evil"),
            "sts issuer": token(iss="https://sts.windows.net/tenant/"),
            "audience": token(aud="00000000-0000-4000-8000-000000000000"),
            "audience list": token(aud=[CLIENT]),
            "expired": token(exp=now - 301),
            "not yet valid": token(nbf=now + 301),
            "bool expiry": token(exp=True),
            "string expiry": token(exp=str(now + 60)),
            "no service url": token(serviceUrl=None),
            "listed service url": token(serviceUrl=[SERVICE_URL]),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(TokenRejected):
                check("Bearer " + value, now=now)
        self.assertTrue(check("Bearer " + token(exp=now - 299, nbf=now + 299), now=now))

    def test_only_rs256_with_a_known_key_and_a_real_signature(self):
        valid = token()
        header, payload, signature = valid.split(".")
        forged_payload = b64url(
            json.dumps(
                {
                    "iss": bot_auth.ISSUER,
                    "aud": CLIENT,
                    "exp": int(time.time()) + 60,
                    "serviceUrl": SERVICE_URL,
                }
            ).encode()
        )
        cases = {
            "tampered payload": f"{header}.{forged_payload}.{signature}",
            "no signature": f"{header}.{payload}.",
            "alg none": token(header={"alg": "none"}),
            "hs256": token(header={"alg": "HS256"}),
            "crit": token(header={"crit": ["exp"]}),
            "typ": token(header={"typ": "JOSE+JSON"}),
            "no kid": token(header={"kid": None}),
            "extra segment": valid + ".x",
            "padding": valid.replace(".", "=.", 1),
            "oversized": "a" * 9000,
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(TokenRejected):
                check("Bearer " + value)
        for value in (None, "", valid, "bearer " + valid, "Basic " + valid, ["Bearer " + valid]):
            with self.subTest(authorization=str(value)[:12]), self.assertRaises(TokenRejected):
                check(value)
        with self.assertRaises(UnknownKey):
            check("Bearer " + token(header={"kid": "rotated-key"}))

    def test_a_signature_from_another_key_is_rejected(self):
        other = parse_keys(jwks(n=TEST_N - 2))
        self.assertIn(KID, other)
        with self.assertRaises(TokenRejected):
            check("Bearer " + token(), keys=other)

    def test_signature_integers_must_be_below_the_modulus_and_full_width(self):
        key = KEYS[KID]
        message = b"header.payload"
        good = sign(message)
        self.assertTrue(bot_auth.verify_rs256(key, message, good))
        self.assertFalse(bot_auth.verify_rs256(key, message, good[1:]))
        self.assertFalse(bot_auth.verify_rs256(key, message, TEST_N.to_bytes(256, "big")))
        self.assertFalse(bot_auth.verify_rs256(key, b"header.other", good))


class KeyTests(unittest.TestCase):
    def test_only_strong_rsa_signing_keys_are_kept(self):
        document = jwks()
        document["keys"].append({"kty": "EC", "kid": "ec", "crv": "P-256"})
        document["keys"].append(
            {"kty": "RSA", "use": "enc", "kid": "enc", "n": "AQAB", "e": "AQAB"}
        )
        self.assertEqual(set(parse_keys(document)), {KID})
        weak = jwks(n=TEST_N >> 1100)
        cases = {
            "weak modulus": weak,
            "exponent": {"keys": [{**jwks()["keys"][0], "e": "Aw"}]},
            "duplicate kid": {"keys": jwks()["keys"] * 2},
            "endorsements": {"keys": [{**jwks()["keys"][0], "endorsements": "msteams"}]},
            "no keys": {"keys": []},
            "only other keys": {"keys": [{"kty": "EC", "kid": "ec"}]},
            "not a document": [jwks()],
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                parse_keys(value)


if __name__ == "__main__":
    unittest.main()
