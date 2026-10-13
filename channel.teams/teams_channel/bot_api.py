"""Strict stdlib HTTPS client for fixed Microsoft hosts; no proxies, redirects or retries.

The bot's access token is a password-equivalent: it goes only to an allowlisted
Bot Connector host. No URL, token or response text leaves this module.
"""

from __future__ import annotations

import hashlib
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import bot_auth
from .routing import guid, service_url

LOGIN = "https://login.microsoftonline.com/"
SCOPE = "https://api.botframework.com/.default"
MAX_RESPONSE_BYTES = 1_048_576
_ACTIVITY_ID = re.compile(r"[A-Za-z0-9:._@;=|-]{1,256}")
_USER_AGENT = "Branespace-Teams-Channel/0.1"
_tokens: dict[tuple, tuple[float, str]] = {}
_tokens_guard = threading.Lock()


class TeamsUnavailable(RuntimeError):
    """Content-free transport failure; a send may or may not have reached Teams."""


class TeamsApiError(RuntimeError):
    """Microsoft's definite refusal (a 4xx answer): the request did not take effect."""

    def __init__(self, status: int):
        super().__init__(f"teams_http_{status}")
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # A bearer token must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    request = urllib.request.Request(
        url, data=body, method=method, headers={**headers, "User-Agent": _USER_AGENT}
    )
    try:
        with _opener().open(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except urllib.error.URLError, OSError, ValueError:
        raise TeamsUnavailable("teams_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _json(method, url, *, headers, body=None, timeout=15.0, transport=https_transport):
    status, raw = transport(method, url, headers, body, timeout)
    if type(status) is int and 400 <= status < 500:
        raise TeamsApiError(status)
    if status not in (200, 201) or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise TeamsUnavailable("teams_response_invalid")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise TeamsUnavailable("teams_response_invalid") from None
    if type(value) is not dict:
        raise TeamsUnavailable("teams_response_invalid")
    return value


def signing_keys(*, transport=https_transport) -> dict:
    """The Bot Framework's current JWKS document, fetched only from its fixed URLs."""
    config = _json(
        "GET", bot_auth.OPENID_URL, headers={"Accept": "application/json"}, transport=transport
    )
    algorithms = config.get("id_token_signing_alg_values_supported")
    if (
        config.get("issuer") != bot_auth.ISSUER
        or config.get("jwks_uri") != bot_auth.KEYS_URL
        or type(algorithms) is not list
        or "RS256" not in algorithms
    ):
        raise TeamsUnavailable("teams_metadata_invalid")
    document = _json(
        "GET", bot_auth.KEYS_URL, headers={"Accept": "application/json"}, transport=transport
    )
    try:
        bot_auth.parse_keys(document)
    except ValueError:
        raise TeamsUnavailable("teams_keys_invalid") from None
    return document


def access_token(tenant: str, client: str, secret: str, *, transport=https_transport) -> str:
    """A single-tenant client-credentials token for the Bot Connector, cached until near expiry."""
    guid(tenant)
    guid(client)
    if type(secret) is not str or not 0 < len(secret) <= 1024:
        raise ValueError("invalid_client_secret")
    key = (tenant, client, hashlib.sha256(secret.encode("utf-8")).hexdigest())
    now = time.monotonic()
    with _tokens_guard:
        cached = _tokens.get(key)
    if cached is not None and cached[0] > now:
        return cached[1]
    body = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client,
            "client_secret": secret,
            "scope": SCOPE,
        }
    ).encode("ascii")
    value = _json(
        "POST",
        f"{LOGIN}{tenant}/oauth2/v2.0/token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        body=body,
        transport=transport,
    )
    token, lifetime = value.get("access_token"), value.get("expires_in")
    if (
        value.get("token_type") != "Bearer"
        or type(token) is not str
        or not 0 < len(token) <= 16_384
        or type(lifetime) is not int
        or lifetime < 600
    ):
        raise TeamsUnavailable("teams_token_invalid")
    with _tokens_guard:
        if len(_tokens) > 16:
            _tokens.clear()
        _tokens[key] = (now + lifetime - 300, token)
    return token


def send_text(base: str, conversation: str, token: str, text: str, *, transport=https_transport):
    """One plain-text activity; returns the id Teams assigned. Never retried."""
    url = (
        service_url(base)
        + "v3/conversations/"
        + urllib.parse.quote(conversation, safe="")
        + "/activities"
    )
    body = json.dumps(
        {"type": "message", "text": text, "textFormat": "plain"},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    value = _json(
        "POST",
        url,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        },
        body=body,
        timeout=20.0,
        transport=transport,
    )
    activity = value.get("id")
    if type(activity) is not str or _ACTIVITY_ID.fullmatch(activity) is None:
        raise TeamsUnavailable("teams_response_invalid")
    return activity
