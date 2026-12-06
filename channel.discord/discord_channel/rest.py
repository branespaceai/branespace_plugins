"""Strict stdlib client for Discord's fixed HTTP API; one attempt, no proxies or redirects.

The bot token travels only in the Authorization header, over TLS, to
https://discord.com/api/v10. No URL, token, response body or raw exception ever
leaves this module.
"""

from __future__ import annotations

import http.client
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

API = "https://discord.com/api/v10"
MAX_RESPONSE_BYTES = 1_048_576
# Discord does not document a token format; this only keeps the header line intact.
TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{20,512}")
# The closed set of requests this plugin makes, plus Create Message for one channel id.
FIXED = frozenset(
    (
        ("GET", "/users/@me"),
        ("GET", "/applications/@me"),
        ("GET", "/gateway/bot"),
        ("POST", "/users/@me/channels"),
    )
)
_MESSAGES = re.compile(r"/channels/([1-9][0-9]{0,19})/messages")
_KEPT = ("retry-after", "x-ratelimit-remaining", "x-ratelimit-reset-after")
_MAX_WAIT_SECONDS = 3600.0
_USER_AGENT = "DiscordBot (https://branespace.ai, 0.2)"


class DiscordUnavailable(RuntimeError):
    """Content-free transport failure; a send may or may not have reached Discord."""


class DiscordApiError(RuntimeError):
    """Discord's definite refusal (a 4xx answer): the request did not take effect."""

    def __init__(self, status: int, retry_after: float = 0.0):
        super().__init__(f"discord_http_{status}")
        self.status = status
        self.retry_after = retry_after


@dataclass(frozen=True, repr=False)
class Answer:
    """A decoded JSON object and how long Discord says this bucket stays exhausted."""

    value: dict
    hold: float


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # The token header must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry the token anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def _kept(headers) -> dict:
    """Only the single-valued rate-limit headers; nothing else is read."""
    kept = {}
    for name in _KEPT:
        try:
            values = headers.get_all(name) or []
        except AttributeError:
            return {}
        if len(values) == 1 and type(values[0]) is str:
            kept[name] = values[0]
    return kept


def https_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with _opener().open(request, timeout=timeout) as response:
            return response.status, _kept(response.headers), response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status, kept = error.code, _kept(error.headers)
        error.close()
        return status, kept, b""
    except urllib.error.URLError, OSError, ValueError, http.client.HTTPException:
        raise DiscordUnavailable("discord_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _seconds(value: object) -> float:
    """A bounded positive wait in seconds from a header, or 0.0."""
    if type(value) is not str or not 0 < len(value) <= 16:
        return 0.0
    try:
        seconds = float(value)
    except ValueError:
        return 0.0
    return seconds if 0 < seconds <= _MAX_WAIT_SECONDS else 0.0


def require_token(value: object) -> str:
    """A header-safe bot token; checked before anything is dispatched."""
    if type(value) is not str or TOKEN.fullmatch(value) is None:
        raise ValueError("discord_token_invalid")
    return value


def _url(method: str, path: str) -> str:
    if (method, path) in FIXED:
        return API + path
    match = _MESSAGES.fullmatch(path) if type(path) is str else None
    if method == "POST" and match is not None and int(match[1]) < 2**64:
        return API + path
    raise ValueError("unsupported_discord_request")


def call(token, method, path, body=None, *, timeout=15.0, transport=https_transport) -> Answer:
    """One request. DiscordApiError for a 4xx refusal, DiscordUnavailable otherwise.

    ValueError means nothing was sent.
    """
    url = _url(method, path)
    headers = {
        "Authorization": "Bot " + require_token(token),
        "Accept": "application/json",
        "User-Agent": _USER_AGENT,
    }
    data = None
    if method == "POST":
        data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif body is not None:
        raise ValueError("unexpected_discord_body")
    status, kept, raw = transport(method, url, headers, data, timeout)
    kept = kept if type(kept) is dict else {}
    if type(status) is int and 400 <= status < 500:
        raise DiscordApiError(status, _seconds(kept.get("retry-after")) if status == 429 else 0.0)
    if status not in (200, 201) or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise DiscordUnavailable("discord_response_invalid")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise DiscordUnavailable("discord_response_invalid") from None
    if type(value) is not dict:
        raise DiscordUnavailable("discord_response_invalid")
    exhausted = kept.get("x-ratelimit-remaining") == "0"
    return Answer(value, _seconds(kept.get("x-ratelimit-reset-after")) if exhausted else 0.0)


class Holds:
    """Discord's announced waits per bot. A send waits out a short one or is refused unsent.

    Nothing is ever retried here: a wait happens only before the one attempt.
    """

    def __init__(self, *, clock=time.monotonic, sleep=time.sleep):
        self._until: dict[str, float] = {}
        self._guard = threading.Lock()
        self._clock, self._sleep = clock, sleep

    def note(self, key: str, seconds: float) -> None:
        if type(seconds) is not float or not 0 < seconds <= _MAX_WAIT_SECONDS:
            return
        with self._guard:
            until = self._clock() + seconds
            if until > self._until.get(key, 0.0):
                self._until[key] = until

    def wait(self, key: str, *, limit: float) -> None:
        with self._guard:
            remaining = self._until.get(key, 0.0) - self._clock()
            if remaining <= 0:
                self._until.pop(key, None)
                return
        if remaining > limit:
            raise ValueError("discord_rate_limited")
        self._sleep(remaining)


HOLDS = Holds()
