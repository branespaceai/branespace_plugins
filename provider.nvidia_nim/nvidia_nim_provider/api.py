"""Fixed NVIDIA API catalog destinations, scoped API-key use and strict bounded JSON I/O."""

import json
import urllib.request
from collections.abc import Mapping

from nvidia_nim_provider.transport import (
    HTTP_DEFAULT_MAX_RESPONSE_BYTES,
    NvidiaNimHttpTransportError,
    run_nvidia_nim_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.nvidia_nim"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
API_ROOT = "https://integrate.api.nvidia.com/v1"
CHAT_URL = API_ROOT + "/chat/completions"
MODELS_URL = API_ROOT + "/models"
SETTING_NAMES = frozenset(("image_token_estimate", "image_token_estimates"))
MAX_SAFE_INTEGER = 2**53 - 1


class NvidiaNimProviderError(RuntimeError):
    """A fixed, content-safe adapter failure."""

    def __init__(self):
        super().__init__("NVIDIA NIM response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and all(33 <= ord(character) <= 126 for character in value)
    )


def require_settings(settings):
    """Only the declared accounting settings exist; there is no endpoint setting."""
    if not isinstance(settings, Mapping) or set(settings) - SETTING_NAMES:
        raise NvidiaNimProviderError()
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
        raise NvidiaNimProviderError()
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise NvidiaNimProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise NvidiaNimProviderError()


def parse_json(raw):
    try:
        if type(raw) is bytes:
            raw = raw.decode("utf-8")
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise NvidiaNimProviderError() from None


def request_json(
    *, connection, url, payload=None, timeout, max_response_bytes=HTTP_DEFAULT_MAX_RESPONSE_BYTES
):
    require_settings(connection.settings)
    try:
        headers = auth_headers(connection)
    except Exception:
        raise PermissionError("model connection unavailable") from None
    headers["Accept"] = "application/json"
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    response = run_nvidia_nim_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = parse_json(response.body)
    except NvidiaNimProviderError:
        if response.end_proven:
            raise
        # Only the connection's close ended this body, so it may have been cut and
        # the outcome is unknown. A framed body's end was marked by its framing, so
        # one that does not decode is the provider's.
        raise NvidiaNimHttpTransportError("transport_failed") from None
    if type(value) is not dict or "error" in value:
        raise NvidiaNimProviderError()
    return value
