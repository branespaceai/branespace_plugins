"""The Google service-account key, its JWT-bearer grant and in-memory token caching.

Core's connection lifecycle holds the whole JSON key as this plugin's one
connection secret. Only the transport calls reveal it; nothing here stores, logs
or returns it. Each grant signs a five-minute assertion for exactly one scope, so
the chat.bot token only ever reaches chat.googleapis.com and the pubsub token only
pubsub.googleapis.com, and a token exposed at one host carries no other authority.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass

from . import google_api, rs256
from .google_api import CHAT_SCOPE, PUBSUB_SCOPE, GoogleUnavailable, Token
from .routing import PROJECT, service_account_email

TOKEN_URI = google_api.TOKEN_URL
MAX_KEY_CHARS = 16_384  # Core's bound on one revealed secret.
ASSERTION_SECONDS = 300
REFRESH_MARGIN_SECONDS = 300
MIN_LIFETIME_SECONDS = 600
_KEY_ID = re.compile(r"[0-9a-f]{40}")
_TOKEN_TEXT = re.compile(r"[\x21-\x7e]{1,4096}")
_SCOPES = frozenset((CHAT_SCOPE, PUBSUB_SCOPE))
_tokens: dict[tuple[str, str], tuple[float, Token]] = {}
_tokens_guard = threading.Lock()


class KeyInvalid(ValueError):
    """Content-free: the secret is not an acceptable Google service-account key."""


class CredentialsClosed(RuntimeError):
    """The listener that held the key has stopped."""


@dataclass(frozen=True, repr=False, eq=False)
class ServiceAccount:
    project: str
    email: str
    key_id: str
    digest: str  # Names this key's cached tokens; never the key itself.
    signer: rs256.PrivateKey

    def __repr__(self) -> str:
        return "<Google service account>"

    def __reduce_ex__(self, protocol):
        raise TypeError("service_account_not_serializable")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise KeyInvalid("service_account_key_invalid")
        result[key] = value
    return result


def parse_key(text: object) -> ServiceAccount:
    """A Google service-account JSON key, strictly; no other credential type.

    The refusal is raised outside any handler, so it chains no other exception:
    a JSONDecodeError, for one, holds the whole key text in its doc attribute.
    """
    try:
        account = _parse_key(text)
    except Exception:
        account = None
    if account is None:
        raise KeyInvalid("service_account_key_invalid")
    return account


def _parse_key(text: object) -> ServiceAccount | None:
    if type(text) is not str or not 0 < len(text) <= MAX_KEY_CHARS:
        return None
    data = json.loads(text, object_pairs_hook=_pairs)
    if (
        type(data) is not dict
        or len(data) > 32
        or any(type(value) is not str for value in data.values())
        or data.get("type") != "service_account"
        or data.get("token_uri") != TOKEN_URI
        or data.get("universe_domain", "googleapis.com") != "googleapis.com"
    ):
        return None
    project, key_id = data.get("project_id"), data.get("private_key_id")
    if type(project) is not str or PROJECT.fullmatch(project) is None:
        return None
    if type(key_id) is not str or _KEY_ID.fullmatch(key_id) is None:
        return None
    email = service_account_email(data.get("client_email"), project)
    signer = rs256.load_pem(data.get("private_key"))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return ServiceAccount(project, email, key_id, digest, signer)


def _segment(value: dict) -> str:
    raw = json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def assertion(account: ServiceAccount, scope: str, *, now: int) -> str:
    """The signed JWT for one scope, valid for five minutes at the token endpoint only."""
    if scope not in _SCOPES or type(now) is not int:
        raise ValueError("google_scope_invalid")
    header = {"alg": "RS256", "typ": "JWT", "kid": account.key_id}
    claims = {
        "iss": account.email,
        "scope": scope,
        "aud": TOKEN_URI,
        "iat": now,
        "exp": now + ASSERTION_SECONDS,
    }
    signing_input = _segment(header) + "." + _segment(claims)
    signature = rs256.sign(account.signer, signing_input.encode("ascii"))
    return signing_input + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")


def access_token(
    account: ServiceAccount, scope: str, *, before_mint=None, after_mint=None
) -> Token:
    """A cached token for one scope, or a fresh grant about five minutes before expiry.

    before_mint, when given, runs before any new grant and may refuse it.
    after_mint, when given, runs after a new grant and may refuse its token, which
    is then neither cached nor returned.
    """
    if type(account) is not ServiceAccount or scope not in _SCOPES:
        raise ValueError("google_scope_invalid")
    key = (account.digest, scope)
    now = time.monotonic()
    with _tokens_guard:
        cached = _tokens.get(key)
    if cached is not None and cached[0] > now:
        return cached[1]
    if before_mint is not None:
        before_mint()
    value = google_api.exchange_assertion(assertion(account, scope, now=int(time.time())))
    token, lifetime = value.get("access_token"), value.get("expires_in")
    if (
        value.get("token_type") != "Bearer"
        or type(token) is not str
        or _TOKEN_TEXT.fullmatch(token) is None
        or type(lifetime) is not int
        or lifetime < MIN_LIFETIME_SECONDS
    ):
        raise GoogleUnavailable("google_token_invalid")
    issued = Token(scope, token)
    if after_mint is not None:
        after_mint()
    with _tokens_guard:
        if len(_tokens) > 16:
            _tokens.clear()
        _tokens[key] = (now + lifetime - REFRESH_MARGIN_SECONDS, issued)
    return issued


def forget(account: ServiceAccount) -> None:
    """Drops this key's cached tokens. Google still honors them until they expire."""
    with _tokens_guard:
        for key in [key for key in _tokens if key[0] == account.digest]:
            del _tokens[key]


class Credentials:
    """The key revealed once at a listener's start and kept for its life.

    close() drops this holder's reference and the key's cached tokens, after
    which no token can be minted from it; Python cannot promise the memory itself
    is erased. A later send or inspection reveals the key again and mints anew.
    """

    def __init__(self, account: ServiceAccount):
        if type(account) is not ServiceAccount:
            raise TypeError("service_account_required")
        self._account = account
        self._guard = threading.Lock()

    def token(self, scope: str, *, before_mint=None) -> Token:
        with self._guard:
            account = self._account
        if account is None:
            raise CredentialsClosed("google_credentials_closed")
        return access_token(account, scope, before_mint=before_mint)

    def close(self) -> None:
        with self._guard:
            account, self._account = self._account, None
        if account is not None:
            forget(account)

    def __repr__(self) -> str:
        return "<Google credentials>"

    def __reduce_ex__(self, protocol):
        raise TypeError("credentials_not_serializable")
