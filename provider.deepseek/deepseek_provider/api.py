"""Fixed endpoints, scoped credentials and strict bounded JSON exchange."""

import json
import urllib.request
from collections.abc import Mapping

from deepseek_provider.transport import run_deepseek_http_transport_process

PLUGIN_ID = "ai.branespace.provider.deepseek"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
# https://api-docs.deepseek.com/quick_start/pricing (OpenAI-format base URL)
CHAT_URL = "https://api.deepseek.com/chat/completions"
MODELS_URL = "https://api.deepseek.com/models"
SETTINGS = frozenset(("reasoning_effort",))
INFERENCE_TIMEOUT_SECONDS = 600.0
CATALOG_TIMEOUT_SECONDS = 10.0
CATALOG_MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class DeepSeekProviderError(ValueError):
    """A content-safe adapter failure."""

    def __init__(self, message="provider response or configuration was invalid"):
        super().__init__(message)


class DeepSeekProviderUnavailable(DeepSeekProviderError):
    """DeepSeek reported that it stopped generation for lack of resources."""


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and all(33 <= ord(character) <= 126 for character in value)
    )


def require_model_id(value):
    if not valid_model_id(value):
        raise DeepSeekProviderError("invalid model id")
    return value


def require_settings(settings):
    if not isinstance(settings, Mapping) or set(settings) - SETTINGS:
        raise DeepSeekProviderError("unsupported connection settings")
    effort = settings.get("reasoning_effort", "default")
    if type(effort) is not str:
        raise DeepSeekProviderError("unsupported connection settings")


def credential(connection):
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise DeepSeekProviderError("provider credential unavailable")
    return value


def http_request(connection, *, url, payload=None):
    require_settings(connection.settings)
    body = (
        None
        if payload is None
        else json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
            "utf-8"
        )
    )
    return urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": "Bearer " + credential(connection),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="GET" if payload is None else "POST",
    )


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise DeepSeekProviderError()
        result[name] = value
    return result


def _invalid_constant(_):
    raise DeepSeekProviderError()


def decode_json(raw):
    # Under load DeepSeek may send blank keep-alive lines before a non-streaming
    # body; JSON whitespace rules already admit them. A body carrying an error
    # object is never a successful response, whatever its HTTP status was.
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_invalid_constant
        )
    except ValueError, TypeError, UnicodeError, RecursionError, AttributeError:
        raise DeepSeekProviderError() from None
    if type(value) is not dict or "error" in value:
        raise DeepSeekProviderError()
    return value


def send_json(connection, *, url, payload=None, timeout, max_response_bytes=None):
    options = {} if max_response_bytes is None else {"max_response_bytes": max_response_bytes}
    raw = run_deepseek_http_transport_process(
        http_request(connection, url=url, payload=payload), timeout=timeout, **options
    )
    return decode_json(raw)
