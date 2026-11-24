"""Google REST wire translation and exact invocation-scoped credential use."""

import json
import re
import urllib.request
from collections.abc import Mapping

from gemini_provider.transport import run_gemini_http_transport_process

PLUGIN_ID = "ai.branespace.provider.gemini"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}")


class GeminiProviderError(RuntimeError):
    def __init__(self):
        super().__init__("Gemini provider response or configuration was invalid")


def valid_model_id(value):
    return type(value) is str and MODEL_ID.fullmatch(value) is not None


def credential(connection):
    settings = connection.settings
    if not isinstance(settings, Mapping) or set(settings) - {"base_url", "image_model_ids", "reasoning_effort"}:
        raise GeminiProviderError()
    if settings.get("base_url", BASE_URL) != BASE_URL:
        raise GeminiProviderError()
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(char) < 33 or ord(char) > 126 for char in value)
    ):
        raise GeminiProviderError()
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GeminiProviderError()
        result[key] = value
    return result


def invalid_constant(_):
    raise GeminiProviderError()


def request_json(*, url, api_key, payload=None, timeout, max_response_bytes):
    try:
        body = (
            None
            if payload is None
            else json.dumps(
                payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
        )
        request = urllib.request.Request(
            url,
            data=body,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            method="GET" if payload is None else "POST",
        )
        raw = run_gemini_http_transport_process(
            request, timeout=timeout, max_response_bytes=max_response_bytes
        )
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
        if type(value) is not dict or "error" in value:
            raise GeminiProviderError()
        return value
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise GeminiProviderError() from None
