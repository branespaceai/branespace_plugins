"""Strict stdlib client for one Mattermost server's REST API v4; no retries, proxies or redirects.

The bot token travels only in the Authorization header, only over TLS with a
verified certificate, and only to the server named by the connection. No URL,
token or server error text ever leaves this module.
"""

from __future__ import annotations

import http.client
import json
import ssl
import urllib.error
import urllib.request

from .routing import require_token, server_url

# The closed set of calls, each with the one success status its reference documents.
CALLS = {
    ("GET", "users/me"): 200,
    ("GET", "users/me/channels"): 200,
    ("POST", "users/ids"): 200,
    ("POST", "posts"): 201,
}
MAX_RESPONSE_BYTES = 4_194_304
_USER_AGENT = "Branespace-Mattermost-Channel/0.1"


class MattermostUnavailable(RuntimeError):
    """Content-free transport failure; a post may or may not have been created."""


class MattermostApiError(RuntimeError):
    """The server's definite refusal (a 4xx answer): the call did not take effect."""

    def __init__(self, status: int):
        super().__init__(f"mattermost_http_{status}")
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # A bearer token must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry the token anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with _opener().open(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except urllib.error.URLError, OSError, ValueError, http.client.HTTPException:
        raise MattermostUnavailable("mattermost_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _constant(_):
    raise ValueError


def call(server, token, method, path, body=None, *, timeout=15.0, transport=https_transport):
    """One request. MattermostApiError for a 4xx refusal, MattermostUnavailable otherwise.

    ValueError means nothing was sent.
    """
    expected = CALLS.get((method, path))
    if expected is None:
        raise ValueError("unsupported_mattermost_call")
    if server_url(server) != server:
        raise ValueError("invalid_server_url")
    require_token(token)
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": _USER_AGENT,
    }
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
    status, raw = transport(method, server + "/api/v4/" + path, headers, data, timeout)
    if type(status) is int and 400 <= status < 500:
        raise MattermostApiError(status)
    if status != expected or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise MattermostUnavailable("mattermost_response_invalid")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    except ValueError, UnicodeError, RecursionError:
        raise MattermostUnavailable("mattermost_response_invalid") from None
