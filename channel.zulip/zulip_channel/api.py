"""Strict stdlib client for one Zulip server's REST API; no retries, proxies or redirects.

The bot's email and API key travel only in the HTTP Basic Authorization header,
only over TLS with a verified certificate, and only to the server named by the
connection. No URL, key or server error text ever leaves this module.
"""

from __future__ import annotations

import base64
import http.client
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .routing import require_api_key, require_email, server_url

# The closed set of calls; each answers 200 with result "success" when it succeeds.
CALLS = frozenset(
    (
        ("GET", "users/me"),
        ("POST", "register"),
        ("GET", "events"),
        ("DELETE", "events"),
        ("POST", "messages"),
    )
)
USER_PATH = re.compile(r"users/[1-9][0-9]{0,15}")  # GET users/{user_id}, the one variable call.
MAX_RESPONSE_BYTES = 4_194_304
MAX_TIMEOUT_SECONDS = 600.0
_USER_AGENT = "Branespace-Zulip-Channel/0.1"
_FIELD = re.compile(r"[a-z_]{1,32}")


class ZulipUnavailable(RuntimeError):
    """Content-free transport failure; a message may or may not have been sent."""


class ZulipApiError(RuntimeError):
    """The server's definite refusal (a 4xx answer): the call did not take effect."""

    def __init__(self, status: int):
        super().__init__(f"zulip_http_{status}")
        self.status = status


@dataclass(frozen=True, repr=False)
class Credentials:
    """The bot's Zulip API email and API key; checked before anything is sent."""

    email: str
    api_key: str

    def __post_init__(self):
        require_email(self.email)
        require_api_key(self.api_key)

    def authorization(self) -> str:
        pair = f"{self.email}:{self.api_key}".encode("ascii")
        return "Basic " + base64.b64encode(pair).decode("ascii")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Credentials must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry the credentials anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with _opener().open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if response.length:
                # Content-Length promised more than arrived. Python returns the short
                # body without an error, so a 200 cut short is a failure, never a whole.
                raise ZulipUnavailable("zulip_response_incomplete")
            return response.status, raw
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        return status, b""
    except urllib.error.URLError, OSError, ValueError, http.client.HTTPException:
        raise ZulipUnavailable("zulip_unreachable") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _constant(_):
    raise ValueError


def _fields(params) -> dict:
    """Form fields: fixed lowercase names with text values."""
    if params is None:
        return {}
    if type(params) is not dict or not all(
        type(name) is str and _FIELD.fullmatch(name) and type(value) is str
        for name, value in params.items()
    ):
        raise ValueError("invalid_zulip_parameters")
    return params


def call(
    server, credentials, method, path, params=None, *, timeout=15.0, transport=https_transport
):
    """One request. ZulipApiError for a 4xx refusal, ZulipUnavailable otherwise.

    ValueError means nothing was sent.
    """
    if (method, path) not in CALLS and not (
        method == "GET" and type(path) is str and USER_PATH.fullmatch(path)
    ):
        raise ValueError("unsupported_zulip_call")
    if server_url(server) != server:
        raise ValueError("invalid_server_url")
    if type(credentials) is not Credentials:
        raise ValueError("zulip_credentials_invalid")
    if type(timeout) not in (int, float) or not 0 < timeout <= MAX_TIMEOUT_SECONDS:
        raise ValueError("invalid_zulip_timeout")
    encoded = urllib.parse.urlencode(_fields(params))
    headers = {
        "Authorization": credentials.authorization(),
        "Accept": "application/json",
        "User-Agent": _USER_AGENT,
    }
    url, data = server + "/api/v1/" + path, None
    if method == "GET":
        if encoded:
            url += "?" + encoded
    else:
        # Zulip reads POST and DELETE parameters from a form-encoded body.
        data = encoded.encode("ascii")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    status, raw = transport(method, url, headers, data, timeout)
    if type(status) is int and 400 <= status < 500:
        raise ZulipApiError(status)
    if status != 200 or type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        raise ZulipUnavailable("zulip_response_invalid")
    try:
        answer = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    except ValueError, UnicodeError, RecursionError:
        raise ZulipUnavailable("zulip_response_invalid") from None
    if type(answer) is not dict or answer.get("result") != "success":
        raise ZulipUnavailable("zulip_response_invalid")
    return answer
