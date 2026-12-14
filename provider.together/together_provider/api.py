"""Fixed Together AI destinations, scoped API-key use and strict bounded JSON I/O."""

import json
import urllib.request
from collections.abc import Mapping

from together_provider.transport import (
    HTTP_DEFAULT_MAX_RESPONSE_BYTES,
    TogetherHttpTransportError,
    run_together_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.together"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
API_ROOT = "https://api.together.ai/v1"
CHAT_URL = API_ROOT + "/chat/completions"
MODELS_URL = API_ROOT + "/models"
# Together's edge refused Python's default urllib User-Agent with HTTP 403
# (Cloudflare error 1010) on 2026-12-05. This fixed product token names the
# plugin only; it carries no user, host or account detail.
USER_AGENT = "Branespace-Together-Provider/0.1"
SETTING_NAMES = frozenset(("image_token_estimate", "image_token_estimates"))
MAX_SAFE_INTEGER = 2**53 - 1


class TogetherProviderError(RuntimeError):
    """A fixed, content-safe adapter failure."""

    def __init__(self):
        super().__init__("Together AI response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and all(33 <= ord(character) <= 126 for character in value)
    )


def require_settings(settings):
    """Only the declared accounting settings exist; there is no endpoint setting."""
    if not isinstance(settings, Mapping) or set(settings) - SETTING_NAMES:
        raise TogetherProviderError()
    return settings


def auth_headers(connection):
    # Read by requirement name for each request. A missing, revoked or malformed
    # key fails closed; it is never logged, echoed or placed in a URL.
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise TogetherProviderError()
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise TogetherProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise TogetherProviderError()


def parse_json(raw):
    try:
        if type(raw) is bytes:
            raw = raw.decode("utf-8")
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise TogetherProviderError() from None


def request_json(
    *,
    connection,
    url,
    payload=None,
    timeout,
    max_response_bytes=HTTP_DEFAULT_MAX_RESPONSE_BYTES,
    allow_array=False,
):
    require_settings(connection.settings)
    try:
        headers = auth_headers(connection)
    except Exception:
        raise PermissionError("model connection unavailable") from None
    headers["Accept"] = "application/json"
    headers["User-Agent"] = USER_AGENT
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    response = run_together_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = parse_json(response.body)
    except TogetherProviderError:
        # Only the connection's close ended an unframed body, and a cut one
        # looks the same: one that does not decode may never have arrived
        # whole, so the outcome is unknown. A framed body's framing marked its
        # end, so one that does not decode is the provider's.
        if not response.end_proven:
            raise TogetherHttpTransportError("transport_failed") from None
        raise
    # Together's model list may be a bare JSON array; every other reply is an object.
    if allow_array and type(value) is list:
        return value
    if type(value) is not dict or "error" in value:
        raise TogetherProviderError()
    return value
