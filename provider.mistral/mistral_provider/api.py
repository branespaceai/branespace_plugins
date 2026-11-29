"""Scoped account credential, fixed Mistral destinations and strict bounded JSON I/O."""

import json
import urllib.request
from collections.abc import Mapping

from mistral_provider.transport import (
    MISTRAL_CHAT_URL,
    MISTRAL_EMBEDDINGS_URL,
    MISTRAL_MODELS_URL,
    run_mistral_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.mistral"
PROVIDER_ID = PLUGIN_ID + ".default"
EMBEDDING_PROVIDER_ID = PLUGIN_ID + ".embedding"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
CHAT_URL = MISTRAL_CHAT_URL
EMBEDDINGS_URL = MISTRAL_EMBEDDINGS_URL
MODELS_URL = MISTRAL_MODELS_URL
SETTINGS = frozenset(("image_token_estimate", "image_token_estimates"))
DEFAULT_IMAGE_TOKEN_ESTIMATE = 4096
MAX_SAFE_INTEGER = 2**53 - 1


class MistralProviderError(RuntimeError):
    """A content-safe adapter failure; it never carries provider or user text."""

    def __init__(self):
        super().__init__("Mistral response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and all(33 <= ord(character) <= 126 for character in value)
    )


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("ambiguous JSON object")
        result[name] = value
    return result


def _integer(value):
    # Never turn a negative-zero token into an admitted integer zero.
    if value == "-0":
        raise ValueError("invalid JSON integer")
    return int(value)


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def parse_json(raw):
    try:
        text = raw.decode("utf-8") if type(raw) is bytes else raw
        if type(text) is not str:
            raise TypeError
        return json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_int=_integer,
            parse_constant=_invalid_constant,
        )
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise MistralProviderError() from None


def image_token_reserves(settings):
    """Validate every connection setting; return the per-image accounting reserves."""
    if not isinstance(settings, Mapping) or set(settings) - SETTINGS:
        raise MistralProviderError()
    default = settings.get("image_token_estimate", DEFAULT_IMAGE_TOKEN_ESTIMATE)
    raw = settings.get("image_token_estimates", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise MistralProviderError()
    overrides = parse_json(raw)
    if (
        type(overrides) is not dict
        or len(overrides) > 256
        or not all(valid_model_id(model) for model in overrides)
        or any(
            type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER
            for value in (default, *overrides.values())
        )
    ):
        raise MistralProviderError()
    return default, overrides


def auth_headers(connection):
    # The declared account secret is read only for this request. A missing,
    # revoked or malformed credential fails closed before anything is sent.
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise MistralProviderError()
    return {"Authorization": "Bearer " + value}


def request_json(*, connection, url, payload=None, timeout=30, max_response_bytes=4 * 1024 * 1024):
    image_token_reserves(connection.settings)
    body = (
        None
        if payload is None
        else json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
            "utf-8"
        )
    )
    headers = auth_headers(connection) | {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    raw = run_mistral_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    value = parse_json(raw)
    if type(value) is not dict:
        raise MistralProviderError()
    return value
