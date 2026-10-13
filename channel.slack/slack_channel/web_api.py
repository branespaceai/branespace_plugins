"""Strict stdlib HTTPS client for Slack's fixed Web API host; no retries or proxies."""

from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

API = "https://slack.com/api/"
METHODS = frozenset(
    (
        "apps.connections.open",
        "auth.test",
        "bots.info",
        "chat.postMessage",
        "conversations.list",
        "users.info",
    )
)
MAX_RESPONSE_BYTES = 1_048_576
_ERROR = re.compile(r"[a-z0-9_]{1,64}")
_USER_AGENT = "Branespace-Slack-Channel/0.3"


class SlackUnavailable(RuntimeError):
    """Content-free transport failure; a write may or may not have reached Slack."""


class SlackApiError(RuntimeError):
    """Slack's documented refusal: the method did not take effect."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxies or redirects can move a bearer token elsewhere.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(url: str, headers: dict, body: bytes, timeout: float):
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with _opener().open(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except urllib.error.URLError, OSError, ValueError:
        raise SlackUnavailable("slack_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def call(
    method: str,
    token: str,
    params: dict,
    *,
    json_body=False,
    timeout=15.0,
    transport=https_transport,
) -> dict:
    """One request. Raises SlackApiError for Slack's refusal, SlackUnavailable otherwise."""
    if method not in METHODS:
        raise ValueError("unsupported_slack_method")
    if (
        type(token) is not str
        or not 0 < len(token) <= 512
        or not token.isascii()
        or any(character.isspace() for character in token)
    ):
        raise SlackUnavailable("invalid_token")
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": _USER_AGENT,
    }
    if json_body:
        body = json.dumps(params, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    else:
        body = urllib.parse.urlencode(params).encode("ascii")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    status, raw = transport(API + method, headers, body, timeout)
    if status == 429:
        raise SlackApiError("ratelimited")
    if status != 200 or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise SlackUnavailable("slack_response_invalid")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except ValueError, UnicodeError, RecursionError:
        raise SlackUnavailable("slack_response_invalid") from None
    if type(value) is not dict or type(value.get("ok")) is not bool:
        raise SlackUnavailable("slack_response_invalid")
    if value["ok"]:
        return value
    error = value.get("error")
    raise SlackApiError(error if type(error) is str and _ERROR.fullmatch(error) else "slack_error")
