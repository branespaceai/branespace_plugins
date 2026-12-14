"""Fixed Hugging Face router destinations, scoped token use and strict bounded JSON I/O."""

import json
import re
import urllib.request
from collections.abc import Mapping

from huggingface_provider.transport import (
    HTTP_DEFAULT_MAX_RESPONSE_BYTES,
    HuggingFaceHttpTransportError,
    run_huggingface_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.huggingface"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
# The Inference Providers router: chat completions and its model list share one
# host. Hugging Face's MCP server, Responses API and per-provider routes are not used.
API_ROOT = "https://router.huggingface.co/v1"
CHAT_URL = API_ROOT + "/chat/completions"
MODELS_URL = API_ROOT + "/models"
# A fixed product token naming the plugin only; it carries no user, host or
# account detail and replaces Python's default urllib agent.
USER_AGENT = "Branespace-HuggingFace-Provider/0.1"
SETTING_NAMES = frozenset(("image_token_estimate", "image_token_estimates"))
MAX_SAFE_INTEGER = 2**53 - 1
# Hugging Face's routing page documents these two policy suffixes for language
# models; any other suffix names one provider.
ROUTING_POLICIES = frozenset(("fastest", "cheapest"))
# The plugin's own conservative shapes, checked against the router's model list
# of 2026-12-05: a namespace/name repository ID and a lowercase provider ID.
_SEGMENT = r"[A-Za-z0-9_](?:[A-Za-z0-9_.-]{0,94}[A-Za-z0-9_])?"
_REPOSITORY = re.compile(_SEGMENT + "/" + _SEGMENT)
_PROVIDER = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?")


class HuggingFaceProviderError(RuntimeError):
    """A fixed, content-safe adapter failure."""

    def __init__(self):
        super().__init__("Hugging Face response or configuration was invalid")


def valid_repository_id(value):
    return type(value) is str and _REPOSITORY.fullmatch(value) is not None


def valid_provider_id(value):
    return type(value) is str and _PROVIDER.fullmatch(value) is not None


def split_model_id(value):
    """Return (repository ID, suffix or None) for an accepted model ID, else None.

    Accepted: "namespace/name", "namespace/name:fastest", "namespace/name:cheapest"
    and "namespace/name:<provider>". Whether a provider serves the model is
    decided from the router's model list, never from the ID alone.
    """
    if type(value) is not str or len(value) > 255:
        return None
    repository, colon, suffix = value.partition(":")
    if not valid_repository_id(repository):
        return None
    if not colon:
        return repository, None
    if suffix in ROUTING_POLICIES or valid_provider_id(suffix):
        return repository, suffix
    return None


def valid_model_id(value):
    return split_model_id(value) is not None


def require_settings(settings):
    """Only the declared accounting settings exist; there is no endpoint setting."""
    if not isinstance(settings, Mapping) or set(settings) - SETTING_NAMES:
        raise HuggingFaceProviderError()
    return settings


def auth_headers(connection):
    # Read by requirement name for each request. A missing, revoked or malformed
    # token fails closed; it is never logged, echoed or placed in a URL.
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise HuggingFaceProviderError()
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise HuggingFaceProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise HuggingFaceProviderError()


def parse_json(raw):
    try:
        if type(raw) is bytes:
            raw = raw.decode("utf-8")
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise HuggingFaceProviderError() from None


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
    response = run_huggingface_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = parse_json(response.body)
    except HuggingFaceProviderError:
        # Only the connection's close ended an unframed body, and a cut one
        # looks the same: one that does not decode may never have arrived
        # whole, so the outcome is unknown. A framed body's framing marked its
        # end, so one that does not decode is the provider's.
        if not response.end_proven:
            raise HuggingFaceHttpTransportError("transport_failed") from None
        raise
    if type(value) is not dict or "error" in value:
        raise HuggingFaceProviderError()
    return value
