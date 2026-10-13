"""Strict stdlib client for the fixed Telegram Bot API host; no retries, proxies or redirects.

The Bot API carries the token in the URL path. It is sent only over TLS to
api.telegram.org, and no URL, description or raw exception ever leaves this module.
"""

from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.request

API = "https://api.telegram.org/bot"
METHODS = frozenset(("getMe", "getUpdates", "getWebhookInfo", "sendMessage"))
MAX_RESPONSE_BYTES = 4_194_304
TOKEN = re.compile(r"[0-9]{1,20}:[A-Za-z0-9_-]{20,128}")
_USER_AGENT = "Branespace-Telegram-Channel/0.2"


class TelegramUnavailable(RuntimeError):
    """Content-free transport failure; a send may or may not have reached Telegram."""


class TelegramApiError(RuntimeError):
    """Telegram's definite refusal (a 4xx answer): the method did not take effect."""

    def __init__(self, status: int):
        super().__init__(f"telegram_http_{status}")
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # A token in the path must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry the token anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(url: str, body: bytes, timeout: float):
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        with _opener().open(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except urllib.error.URLError, OSError, ValueError:
        raise TelegramUnavailable("telegram_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def require_token(value: object) -> str:
    """A well-formed bot token; checked before anything is dispatched."""
    if type(value) is not str or TOKEN.fullmatch(value) is None:
        raise ValueError("telegram_token_invalid")
    return value


def call(token: str, method: str, params: dict, *, timeout=15.0, transport=https_transport):
    """One request. TelegramApiError for a 4xx refusal, TelegramUnavailable otherwise.

    ValueError means nothing was sent.
    """
    if method not in METHODS:
        raise ValueError("unsupported_telegram_method")
    require_token(token)
    body = json.dumps(params, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    status, raw = transport(API + token + "/" + method, body, timeout)
    if type(status) is int and 400 <= status < 500:
        raise TelegramApiError(status)
    if status != 200 or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise TelegramUnavailable("telegram_response_invalid")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise TelegramUnavailable("telegram_response_invalid") from None
    if type(value) is not dict or value.get("ok") is not True or "result" not in value:
        raise TelegramUnavailable("telegram_response_invalid")
    return value["result"]
