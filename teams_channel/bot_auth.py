"""Microsoft Bot Framework token verification with the standard library only.

Implements every check of Microsoft's "Authenticate requests from the Bot
Connector service to your bot": RS256 with a published key, issuer, audience,
validity with five minutes' skew, the serviceUrl claim and channel
endorsements. The ingress child imports this as a top-level module, so it may
use only the standard library.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from dataclasses import dataclass

ISSUER = "https://api.botframework.com"
OPENID_URL = "https://login.botframework.com/v1/.well-known/openidconfiguration"
KEYS_URL = "https://login.botframework.com/v1/.well-known/keys"
SKEW_SECONDS = 300
MAX_TOKEN_CHARS = 8192
MAX_KEYS = 64
_SEGMENT = re.compile(r"[A-Za-z0-9_-]{2,8192}")
_KID = re.compile(r"[A-Za-z0-9_.+/=-]{1,128}")
# The DER DigestInfo prefix for SHA-256 (RFC 8017, section 9.2, note 1).
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


class TokenRejected(ValueError):
    """Content-free: this request is not from the Bot Framework for this bot."""


class UnknownKey(TokenRejected):
    """The token names a key missing from the cached set; it may have rotated."""


@dataclass(frozen=True, repr=False)
class SigningKey:
    n: int
    e: int
    endorsements: frozenset[str]


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _object(raw: bytes) -> dict:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise TokenRejected("invalid_token") from None
    if type(value) is not dict:
        raise TokenRejected("invalid_token")
    return value


def _b64url(value: object) -> bytes:
    if type(value) is not str or _SEGMENT.fullmatch(value) is None or len(value) % 4 == 1:
        raise TokenRejected("invalid_token")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _integer(value: object) -> int:
    try:
        return int.from_bytes(_b64url(value), "big")
    except TokenRejected:
        raise ValueError("invalid_key") from None


def parse_keys(document: object) -> dict[str, SigningKey]:
    """RSA signing keys by kid from a JWKS document; malformed documents are refused."""
    keys = document.get("keys") if type(document) is dict else None
    if type(keys) is not list or not 0 < len(keys) <= MAX_KEYS:
        raise ValueError("invalid_keys")
    result = {}
    for item in keys:
        if type(item) is not dict or item.get("kty") != "RSA" or item.get("use", "sig") != "sig":
            continue
        kid, endorsements = item.get("kid"), item.get("endorsements", [])
        if type(kid) is not str or _KID.fullmatch(kid) is None or kid in result:
            raise ValueError("invalid_keys")
        if (
            type(endorsements) is not list
            or len(endorsements) > 64
            or any(type(value) is not str or not 0 < len(value) <= 64 for value in endorsements)
        ):
            raise ValueError("invalid_keys")
        n, e = _integer(item.get("n")), _integer(item.get("e"))
        if not 2048 <= n.bit_length() <= 8192 or e != 65537:
            raise ValueError("invalid_keys")
        result[kid] = SigningKey(n, e, frozenset(endorsements))
    if not result:
        raise ValueError("invalid_keys")
    return result


def verify_rs256(key: SigningKey, signing_input: bytes, signature: bytes) -> bool:
    """RSASSA-PKCS1-v1_5 with SHA-256, comparing the complete expected encoding."""
    size = (key.n.bit_length() + 7) // 8
    if len(signature) != size:
        return False
    value = int.from_bytes(signature, "big")
    if value >= key.n:
        return False
    encoded = pow(value, key.e, key.n).to_bytes(size, "big")
    digest = _SHA256_PREFIX + hashlib.sha256(signing_input).digest()
    expected = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    return hmac.compare_digest(encoded, expected)


def _number(value: object) -> bool:
    return type(value) in (int, float) and value == value and abs(value) < 2**53


def verify(
    authorization: object, keys: dict[str, SigningKey], *, audience: str, now: float
) -> tuple[str, frozenset[str]]:
    """(serviceUrl claim, key endorsements) for a valid Bearer token, else TokenRejected."""
    if type(authorization) is not str or not authorization.startswith("Bearer "):
        raise TokenRejected("missing_token")
    token = authorization[len("Bearer ") :]
    if len(token) > MAX_TOKEN_CHARS or token.count(".") != 2:
        raise TokenRejected("invalid_token")
    header_part, payload_part, signature_part = token.split(".")
    header = _object(_b64url(header_part))
    if header.get("alg") != "RS256" or header.get("typ", "JWT") != "JWT" or "crit" in header:
        raise TokenRejected("invalid_token")
    kid = header.get("kid")
    if type(kid) is not str:
        raise TokenRejected("invalid_token")
    key = keys.get(kid)
    if key is None:
        raise UnknownKey("unknown_key")
    # Nothing in the payload is read before its signature verifies.
    if not verify_rs256(
        key, f"{header_part}.{payload_part}".encode("ascii"), _b64url(signature_part)
    ):
        raise TokenRejected("invalid_signature")
    claims = _object(_b64url(payload_part))
    exp, nbf = claims.get("exp"), claims.get("nbf")
    if (
        claims.get("iss") != ISSUER
        or type(audience) is not str
        or claims.get("aud") != audience
        or not _number(exp)
        or exp + SKEW_SECONDS < now
        or (nbf is not None and (not _number(nbf) or nbf - SKEW_SECONDS > now))
    ):
        raise TokenRejected("invalid_claims")
    service_url = claims.get("serviceUrl")
    if type(service_url) is not str or not 0 < len(service_url) <= 512:
        raise TokenRejected("invalid_claims")
    return service_url, key.endorsements
