"""Pinned Fireworks AI destinations, scoped API-key use and strict bounded JSON I/O."""

import json
import re
import urllib.request
from collections.abc import Mapping

from fireworks_provider.transport import (
    HTTP_DEFAULT_MAX_RESPONSE_BYTES,
    MODEL_PATH_PATTERN,
    FireworksHttpTransportError,
    run_fireworks_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.fireworks"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
# Inference and the model registry share one host; nothing else is reachable.
CHAT_URL = "https://api.fireworks.ai/inference/v1/chat/completions"
MODEL_URL_PREFIX = "https://api.fireworks.ai/v1/"
# Fireworks' serverless FAQ: List Models in the "fireworks" account filtered by
# supports_serverless=true. 200 is the documented page-size maximum.
CATALOG_URL = (
    MODEL_URL_PREFIX + "accounts/fireworks/models?filter=supports_serverless%3Dtrue&pageSize=200"
)
# A fixed product token naming the plugin only; it carries no user, host or
# account detail and replaces Python's default urllib agent.
USER_AGENT = "Branespace-Fireworks-Provider/0.1"
SETTING_NAMES = frozenset(("image_token_estimate", "image_token_estimates"))
MAX_SAFE_INTEGER = 2**53 - 1
_MODEL_ID = re.compile(MODEL_PATH_PATTERN)


class FireworksProviderError(RuntimeError):
    """A fixed, content-safe adapter failure."""

    def __init__(self):
        super().__init__("Fireworks AI response or configuration was invalid")


def valid_model_id(value):
    """Accept one model resource name, accounts/<account>/models/<model>, only.

    Routers (Fast, Ultra-fast, Flex and US-only IDs), deployments, "#" deployment
    suffixes, Nexus "auto" and short or closed-model IDs, which Fireworks may
    forward to Anthropic or OpenAI, never match.
    """
    return type(value) is str and _MODEL_ID.fullmatch(value) is not None


def model_url(model):
    """Get Model for exactly the selected resource; the transport pins the same rule."""
    if not valid_model_id(model):
        raise FireworksProviderError()
    return MODEL_URL_PREFIX + model


def require_settings(settings):
    """Only the declared accounting settings exist; there is no endpoint setting."""
    if not isinstance(settings, Mapping) or set(settings) - SETTING_NAMES:
        raise FireworksProviderError()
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
        raise FireworksProviderError()
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise FireworksProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise FireworksProviderError()


def parse_json(raw):
    try:
        if type(raw) is bytes:
            raw = raw.decode("utf-8")
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise FireworksProviderError() from None


def request_json(
    *,
    connection,
    url,
    payload=None,
    timeout,
    max_response_bytes=HTTP_DEFAULT_MAX_RESPONSE_BYTES,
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
    response = run_fireworks_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = parse_json(response.body)
    except FireworksProviderError:
        # Only the connection's close ended an unframed body, and a cut one
        # looks the same: one that does not decode may never have arrived
        # whole, so the outcome is unknown. A framed body's framing marked its
        # end, so one that does not decode is the provider's.
        if not response.end_proven:
            raise FireworksHttpTransportError("transport_failed") from None
        raise
    if type(value) is not dict or "error" in value:
        raise FireworksProviderError()
    return value
