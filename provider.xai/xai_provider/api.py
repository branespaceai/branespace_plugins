"""Fixed xAI destinations, scoped API-key use and strict bounded JSON I/O."""

import json
import re
import urllib.request
from collections.abc import Mapping

from xai_provider import transport

PLUGIN_ID = "ai.branespace.provider.xai"
PROVIDER_ID = PLUGIN_ID + ".default"
IMAGE_PROVIDER_ID = PLUGIN_ID + ".image_generation"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
SETTING_NAMES = frozenset(("image_token_estimate", "image_token_estimates"))
INFERENCE_TIMEOUT_SECONDS = 300
METADATA_TIMEOUT_SECONDS = 10
METADATA_MAX_RESPONSE_BYTES = 1024 * 1024
_MODEL_ID = re.compile(transport.MODEL_PATH_SEGMENT)


class XaiProviderError(ValueError):
    """A content-safe request, response or configuration failure."""

    def __init__(self):
        super().__init__("xAI request, response or configuration was invalid")


def valid_model_id(value):
    # xAI model ids and aliases use this character set. Restricting it keeps a
    # model id usable as one fixed URL path segment without escaping.
    return type(value) is str and _MODEL_ID.fullmatch(value) is not None


def require_settings(settings):
    if not isinstance(settings, Mapping) or set(settings) - SETTING_NAMES:
        raise XaiProviderError()
    return settings


def api_key(connection):
    require_settings(connection.settings)
    try:
        value = connection.require_secret("api_key").reveal()
    except Exception:
        # A missing, revoked or unreadable credential fails closed; there is no
        # anonymous fallback and no secret detail leaves this function.
        raise PermissionError("xAI credential unavailable") from None
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise PermissionError("xAI credential unavailable")
    return value


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise XaiProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise XaiProviderError()


def parse_json(raw):
    try:
        if type(raw) is not bytes and type(raw) is not str:
            raise XaiProviderError()
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise XaiProviderError() from None


def request_json(
    *,
    connection,
    path,
    payload=None,
    timeout,
    max_response_bytes=transport.HTTP_DEFAULT_MAX_RESPONSE_BYTES,
):
    body = (
        None
        if payload is None
        else json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
    )
    headers = {"Authorization": "Bearer " + api_key(connection), "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    raw = transport.run_xai_http_transport_process(
        urllib.request.Request(
            transport.API_BASE + path,
            data=body,
            headers=headers,
            method="GET" if body is None else "POST",
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    value = parse_json(raw)
    if type(value) is not dict:
        raise XaiProviderError()
    return value


def model_path(prefix, model):
    if prefix not in ("/language-models/", "/models/") or not valid_model_id(model):
        raise XaiProviderError()
    return prefix + model


def language_model(connection, model, timeout=METADATA_TIMEOUT_SECONDS):
    """Content-free account metadata for one exact language model or alias."""
    raw = request_json(
        connection=connection,
        path=model_path("/language-models/", model),
        timeout=timeout,
        max_response_bytes=METADATA_MAX_RESPONSE_BYTES,
    )
    if not valid_model_id(raw.get("id")):
        raise XaiProviderError()
    return raw


def image_input_support(metadata):
    """True or False only from explicit account modality metadata, otherwise unknown."""
    modalities = metadata.get("input_modalities") if isinstance(metadata, Mapping) else None
    if type(modalities) is not list or any(type(item) is not str for item in modalities):
        return None
    return "image" in modalities


def context_window(connection, model, timeout=METADATA_TIMEOUT_SECONDS):
    """The account's reported context length; absent stays unknown, never guessed."""
    raw = request_json(
        connection=connection,
        path=model_path("/models/", model),
        timeout=timeout,
        max_response_bytes=METADATA_MAX_RESPONSE_BYTES,
    )
    if not valid_model_id(raw.get("id")):
        raise XaiProviderError()
    value = raw.get("context_length")
    if value is None:
        return None
    if type(value) is not int or not 1 <= value <= 2**53 - 1:
        raise XaiProviderError()
    return value
