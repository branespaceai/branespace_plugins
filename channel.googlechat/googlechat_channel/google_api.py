"""Strict stdlib HTTPS client for Google's fixed API hosts; no proxies, redirects or retries.

The signed assertion goes only to oauth2.googleapis.com. Each access token carries
one scope and goes only to that scope's host: pubsub for pubsub.googleapis.com and
chat.bot for chat.googleapis.com. No URL, token, key or response text leaves this
module; every error is a fixed content-free code.
"""

from __future__ import annotations

import http.client
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from types import MappingProxyType

TOKEN_URL = "https://oauth2.googleapis.com/token"
PUBSUB = "https://pubsub.googleapis.com/v1/"
CHAT = "https://chat.googleapis.com/v1/"
CHAT_SCOPE = "https://www.googleapis.com/auth/chat.bot"
PUBSUB_SCOPE = "https://www.googleapis.com/auth/pubsub"
SCOPES = MappingProxyType(
    {"chat.googleapis.com": CHAT_SCOPE, "pubsub.googleapis.com": PUBSUB_SCOPE}
)
HOSTS = frozenset(("oauth2.googleapis.com", *SCOPES))
MAX_RESPONSE_BYTES = 1_048_576
# Pub/Sub accepts messages up to 10 MB, about 13.4 MB once base64-encoded. One
# pulled message therefore always fits, so it can be read, acknowledged and dropped:
# nothing a topic publisher sends can wedge intake by being unreadable.
MAX_PULL_BYTES = 16 * 1_048_576
_DIRECT_MESSAGES = 'spaceType = "DIRECT_MESSAGE"'
_HUMANS = 'member.type = "HUMAN"'
_USER_AGENT = "Branespace-Google-Chat-Channel/0.2"


class GoogleUnavailable(RuntimeError):
    """Content-free transport failure; a POST may or may not have taken effect."""


class GoogleIdle(GoogleUnavailable):
    """The request was sent and no response began before the read timeout."""


class GoogleApiError(RuntimeError):
    """Google's definite refusal (a 4xx other than 408 or 499): it did not take effect."""

    def __init__(self, status: int):
        super().__init__(f"google_http_{status}")
        self.status = status


@dataclass(frozen=True, repr=False)
class Token:
    """An access token bound to the one scope, and so the one host, it was minted for."""

    scope: str
    value: str

    def __repr__(self) -> str:
        return "<Google access token>"

    def __reduce_ex__(self, protocol):
        raise TypeError("google_token_not_serializable")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # A bearer token or signed assertion must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry a credential anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(method: str, url: str, headers: dict, body, timeout: float, limit: int):
    request = urllib.request.Request(
        url, data=body, method=method, headers={**headers, "User-Agent": _USER_AGENT}
    )
    try:
        response = _opener().open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except TimeoutError:
        # urllib wraps connection and sending failures in URLError, so a bare
        # timeout here means the request went out and no response head arrived.
        raise GoogleIdle("google_idle") from None
    except urllib.error.URLError, OSError, ValueError, http.client.HTTPException:
        raise GoogleUnavailable("google_unreachable") from None
    with response:
        try:
            return response.status, response.read(limit + 1)
        except OSError, ValueError, http.client.HTTPException:
            raise GoogleUnavailable("google_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _require_url(url: str) -> str:
    """The host of an https URL on the allowlist, with no port, credentials or fragment."""
    parts = urllib.parse.urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname not in HOSTS
        or parts.netloc != parts.hostname
        or parts.fragment
    ):
        raise ValueError("google_url_refused")
    return parts.hostname


def _call(method, url, *, headers, body=None, timeout=15.0, limit=MAX_RESPONSE_BYTES, empty=False):
    """One request's JSON object; ValueError means nothing was sent."""
    _require_url(url)
    status, raw = https_transport(method, url, headers, body, timeout, limit)
    if type(status) is int and 400 <= status < 500 and status not in (408, 499):
        raise GoogleApiError(status)
    if type(status) is not int or not 200 <= status < 300:
        raise GoogleUnavailable("google_response_invalid")
    if type(raw) is not bytes or len(raw) > limit:
        raise GoogleUnavailable("google_response_invalid")
    if empty and not raw.strip():
        return {}
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        value = None  # Raised below, outside the handler: a JSONDecodeError holds the body.
    if type(value) is not dict:
        raise GoogleUnavailable("google_response_invalid")
    return value


def _authorized(method, url, token, payload=None, **options):
    host = _require_url(url)
    if type(token) is not Token or SCOPES.get(host) != token.scope:
        raise ValueError("google_token_scope_mismatch")  # Checked before anything is sent.
    headers = {"Authorization": "Bearer " + token.value, "Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _call(method, url, headers=headers, body=body, **options)


def exchange_assertion(assertion: str) -> dict:
    """The JWT-bearer grant at the fixed token endpoint; the assertion goes nowhere else."""
    body = urllib.parse.urlencode(
        {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}
    ).encode("ascii")
    return _call(
        "POST",
        TOKEN_URL,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        body=body,
    )


def get_subscription(token: Token, subscription: str) -> dict:
    return _authorized("GET", PUBSUB + subscription, token)


def permissions(token: Token, resource: str, wanted: list[str]) -> dict:
    """testIamPermissions for this token's own principal on a subscription or topic."""
    return _authorized(
        "POST", PUBSUB + resource + ":testIamPermissions", token, {"permissions": wanted}
    )


def pull(token: Token, subscription: str, *, max_messages: int, timeout: float) -> dict:
    """One long pull; GoogleIdle when it was still waiting at the read timeout."""
    return _authorized(
        "POST",
        PUBSUB + subscription + ":pull",
        token,
        {"maxMessages": max_messages},
        timeout=timeout,
        limit=MAX_PULL_BYTES,
        empty=True,
    )


def acknowledge(token: Token, subscription: str, ack_ids: list[str]) -> None:
    _authorized(
        "POST", PUBSUB + subscription + ":acknowledge", token, {"ackIds": ack_ids}, empty=True
    )


def direct_messages(token: Token) -> dict:
    query = urllib.parse.urlencode(
        {"filter": _DIRECT_MESSAGES, "pageSize": 100}, quote_via=urllib.parse.quote
    )
    return _authorized("GET", CHAT + "spaces?" + query, token)


def human_members(token: Token, space: str) -> dict:
    query = urllib.parse.urlencode(
        {"filter": _HUMANS, "pageSize": 10}, quote_via=urllib.parse.quote
    )
    return _authorized("GET", CHAT + space + "/members?" + query, token)


def create_message(token: Token, space: str, text: str) -> dict:
    """One app message in Chat's own markup syntax, which outgoing_text neutralized."""
    return _authorized(
        "POST",
        CHAT + space + "/messages",
        token,
        {"text": text, "markupSyntax": "MARKUP_SYNTAX_CHAT"},
        timeout=20.0,
    )
