"""Scoped credentials, fixed local destinations and strict bounded JSON I/O."""

import json
import urllib.parse
import urllib.request
from collections.abc import Mapping

from vllm_provider.transport import run_vllm_http_transport_process

PLUGIN_ID = "ai.branespace.provider.vllm"
PROVIDER_ID = PLUGIN_ID + ".local"
EMBEDDING_PROVIDER_ID = PLUGIN_ID + ".embedding"
CONNECTION_TYPE = PLUGIN_ID + ".connection.runtime"
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
PATHS = frozenset(("v1/models", "v1/chat/completions", "v1/embeddings", "tokenize"))


class VllmProviderError(RuntimeError):
    def __init__(self):
        super().__init__("vLLM response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and value == value.strip()
        and value.isprintable()
    )


def base_url(settings):
    value = settings.get("base_url", DEFAULT_BASE_URL) if isinstance(settings, Mapping) else None
    if type(value) is not str or value != value.strip() or any(ord(c) < 33 for c in value):
        raise VllmProviderError()
    try:
        parsed = urllib.parse.urlsplit(value)
        if (
            parsed.scheme != "http"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.hostname not in ("localhost", "127.0.0.1", "::1")
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/", "/v1", "/v1/")
            or "%" in parsed.netloc
        ):
            raise VllmProviderError()
        port = 80 if parsed.port is None else parsed.port
        if not 1 <= port <= 65535:
            raise VllmProviderError()
        host = "[::1]" if parsed.hostname == "::1" else "127.0.0.1"
        return f"http://{host}:{port}"
    except ValueError, UnicodeError:
        raise VllmProviderError() from None


def endpoint(connection, path):
    if path not in PATHS:
        raise VllmProviderError()
    return base_url(connection.settings) + "/" + path


def authentication(settings):
    value = settings.get("authentication_required", False)
    if type(value) is not bool:
        raise VllmProviderError()
    return "api_key" if value else "none"


def auth_headers(connection):
    if authentication(connection.settings) == "none":
        return {}
    # A missing, revoked or inaccessible configured credential must fail closed;
    # it never changes an authenticated connection into an anonymous request.
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise VllmProviderError()
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise VllmProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise VllmProviderError()


def parse_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise VllmProviderError() from None


def request_json(*, connection, path, payload=None, timeout=30, max_response_bytes=4 * 1024 * 1024):
    url = endpoint(connection, path)
    body = (
        None
        if payload is None
        else json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
    )
    headers = auth_headers(connection)
    headers["Content-Type"] = "application/json"
    raw = run_vllm_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    value = parse_json(raw)
    if type(value) is not dict or "error" in value:
        raise VllmProviderError()
    return value
