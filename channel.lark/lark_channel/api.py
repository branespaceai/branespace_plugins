"""Strict stdlib client for a closed set of Lark or Feishu Open Platform calls.

No retries, proxies or redirects; TLS 1.2 or later with a verified certificate; only
the connection's platform origin (open.larksuite.com or open.feishu.cn). The app
secret travels only in the JSON body of the tenant token and long-connection endpoint
requests; the tenant token only in the Authorization header. No URL, secret, token
or server error text ever leaves this module.
"""

from __future__ import annotations

import http.client
import json
import re
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from .routing import (
    MAX_BODY_BYTES,
    ORIGINS,
    InvalidEvidence,
    app_id,
    platform,
    require_app_secret,
    strict_json,
)

TOKEN, BOT, APP, ENDPOINT, SEND = "tenant_token", "bot_info", "app_info", "endpoint", "send"
# The closed set of calls: method, and path with its fixed query. Nothing is variable.
CALLS = {
    TOKEN: ("POST", "/open-apis/auth/v3/tenant_access_token/internal"),
    BOT: ("GET", "/open-apis/bot/v3/info"),
    APP: ("GET", "/open-apis/application/v6/applications/me?lang=en_us"),
    ENDPOINT: ("POST", "/callback/ws/endpoint"),
    SEND: ("POST", "/open-apis/im/v1/messages?receive_id_type=open_id"),
}
_SIGNED = frozenset((BOT, APP, SEND))  # The calls that carry the tenant token.
MAX_RESPONSE_BYTES = 1_048_576
MAX_TIMEOUT_SECONDS = 60.0
_USER_AGENT = "Branespace-Lark-Channel/0.1"
_TOKEN = re.compile(r"[A-Za-z0-9._-]{8,512}")


class LarkUnavailable(RuntimeError):
    """Content-free transport failure; a message may or may not have been sent."""


class LarkApiError(RuntimeError):
    """A 4xx answer: the status and Lark's error code, None when the body named none."""

    def __init__(self, status: int, code: int | None):
        super().__init__(f"lark_http_{status}")
        self.status, self.code = status, code


@dataclass(frozen=True, repr=False)
class Credentials:
    """The app's platform, id and secret; checked before anything is sent."""

    platform: str
    app_id: str
    app_secret: str

    def __post_init__(self):
        platform(self.platform)
        app_id(self.app_id)
        require_app_secret(self.app_secret)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # The secret and token must never follow a redirect.


def _opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # No environment proxy or redirect can carry the secret anywhere else.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(), urllib.request.HTTPSHandler(context=context)
    )


def https_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    """(status, body). An answer cut short is never returned as whole."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with _opener().open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if response.length:
                # Content-Length promised more than arrived. Python returns the short
                # body without an error, so a 200 cut short is a failure, never a whole.
                raise LarkUnavailable("lark_response_incomplete")
            return response.status, raw
    except urllib.error.HTTPError as error:
        status = error.code
        try:
            raw = error.read(MAX_RESPONSE_BYTES + 1)
            if getattr(error.fp, "length", None):
                raw = b""  # A refusal cut short names no error code.
        except OSError, ValueError, http.client.HTTPException:
            raw = b""
        finally:
            error.close()
        return status, raw
    except urllib.error.URLError, OSError, ValueError, http.client.HTTPException:
        raise LarkUnavailable("lark_unreachable") from None


def _body(credentials: Credentials, name: str, body: object) -> bytes:
    if name == TOKEN and body is None:
        fields = {"app_id": credentials.app_id, "app_secret": credentials.app_secret}
    elif name == ENDPOINT and body is None:
        fields = {"AppID": credentials.app_id, "AppSecret": credentials.app_secret}
    elif name == SEND and type(body) is bytes and 0 < len(body) <= MAX_BODY_BYTES:
        return body
    else:
        raise ValueError("invalid_lark_body")
    return json.dumps(fields, separators=(",", ":")).encode("ascii")


def _answer(raw: object) -> object:
    if type(raw) is not bytes or len(raw) > MAX_RESPONSE_BYTES:
        return None
    try:
        return strict_json(raw.decode("utf-8"))
    except UnicodeError, InvalidEvidence:
        return None


def call(credentials, name, body=None, *, token=None, timeout=15.0, transport=None):
    """One request. LarkApiError for a 4xx refusal, LarkUnavailable otherwise.

    ValueError means nothing was sent.
    """
    transport = https_transport if transport is None else transport
    if name not in CALLS:
        raise ValueError("unsupported_lark_call")
    if type(credentials) is not Credentials:
        raise ValueError("lark_credentials_invalid")
    if type(timeout) not in (int, float) or not 0 < timeout <= MAX_TIMEOUT_SECONDS:
        raise ValueError("invalid_lark_timeout")
    method, path = CALLS[name]
    headers = {"Accept": "application/json", "User-Agent": _USER_AGENT}
    if name in _SIGNED:
        if type(token) is not str or _TOKEN.fullmatch(token) is None:
            raise ValueError("lark_token_invalid")
        headers["Authorization"] = "Bearer " + token
    elif token is not None:
        raise ValueError("lark_token_unexpected")
    data = None
    if method == "POST":
        data = _body(credentials, name, body)
        headers["Content-Type"] = "application/json; charset=utf-8"
        if name == ENDPOINT:
            headers["locale"] = "zh"  # As both SDKs send it; it only picks error text.
    elif body is not None:
        raise ValueError("invalid_lark_body")
    status, raw = transport(method, ORIGINS[credentials.platform] + path, headers, data, timeout)
    answer = _answer(raw)
    if type(status) is int and 400 <= status < 500:
        code = answer.get("code") if type(answer) is dict else None
        raise LarkApiError(status, code if type(code) is int and code != 0 else None)
    if status != 200 or type(answer) is not dict or type(answer.get("code")) is not int:
        raise LarkUnavailable("lark_response_invalid")
    if answer["code"] != 0:
        raise LarkUnavailable("lark_response_invalid")
    return answer


def tenant_token(credentials, *, transport=None) -> str:
    """A tenant access token for the app's own tenant; it is never stored."""
    token = call(credentials, TOKEN, transport=transport).get("tenant_access_token")
    if type(token) is not str or _TOKEN.fullmatch(token) is None:
        raise LarkUnavailable("lark_response_invalid")
    return token


def endpoint(credentials, *, transport=None) -> tuple[str, object]:
    """(wss URL, ClientConfig or None) for one long connection; the URL holds credentials."""
    data = call(credentials, ENDPOINT, transport=transport).get("data")
    url = data.get("URL") if type(data) is dict else None
    if type(url) is not str:
        raise LarkUnavailable("lark_response_invalid")
    return url, data.get("ClientConfig")
