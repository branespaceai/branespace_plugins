"""Scoped credentials, fixed loopback destinations and strict bounded JSON I/O."""

import json
import urllib.parse
import urllib.request
from collections.abc import Mapping

from llamacpp_provider.transport import (
    LlamaCppHttpTransportError,
    run_llamacpp_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.llamacpp"
PROVIDER_ID = PLUGIN_ID + ".local"
EMBEDDING_PROVIDER_ID = PLUGIN_ID + ".embedding"
CONNECTION_TYPE = PLUGIN_ID + ".connection.runtime"
# llama-server's documented default listener (read 2026-12-05).
DEFAULT_BASE_URL = "http://127.0.0.1:9931"
# This plugin's own default for a second llama-server that serves embeddings.
DEFAULT_EMBEDDING_BASE_URL = "http://127.0.0.1:9932"
# One method per path. Model management, POST /props, /slots, /tools and every
# other llama-server endpoint are deliberately absent.
METHODS = {
    "v1/models": "GET",
    "props": "GET",
    "v1/chat/completions": "POST",
    "v1/embeddings": "POST",
}
# Each server has its own URL, token switch and token: the embedding server
# never inherits the inference server's address or credential.
SERVERS = {
    "inference": ("base_url", DEFAULT_BASE_URL, "authentication_required", "api_key"),
    "embedding": (
        "embedding_base_url",
        DEFAULT_EMBEDDING_BASE_URL,
        "embedding_authentication_required",
        "embedding_api_key",
    ),
}


class LlamaCppProviderError(RuntimeError):
    def __init__(self):
        super().__init__("llama.cpp server response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and value == value.strip()
        and value.isprintable()
    )


def _server(server):
    try:
        return SERVERS[server]
    except KeyError, TypeError:
        raise LlamaCppProviderError() from None


def base_url(settings, server="inference"):
    setting, default, _, _ = _server(server)
    value = settings.get(setting, default) if isinstance(settings, Mapping) else None
    if type(value) is not str or value != value.strip() or any(ord(c) < 33 for c in value):
        raise LlamaCppProviderError()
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
            raise LlamaCppProviderError()
        port = 80 if parsed.port is None else parsed.port
        if not 1 <= port <= 65535:
            raise LlamaCppProviderError()
        host = "[::1]" if parsed.hostname == "::1" else "127.0.0.1"
        return f"http://{host}:{port}"
    except ValueError, UnicodeError:
        raise LlamaCppProviderError() from None


def endpoint(connection, path, server="inference"):
    if path not in METHODS:
        raise LlamaCppProviderError()
    return base_url(connection.settings, server) + "/" + path


def authentication(settings, server="inference"):
    _, _, switch, _ = _server(server)
    value = settings.get(switch, False)
    if type(value) is not bool:
        raise LlamaCppProviderError()
    return "api_key" if value else "none"


def auth_headers(connection, server="inference"):
    if authentication(connection.settings, server) == "none":
        return {}
    # A missing, revoked, inaccessible or malformed configured token is a definite
    # access refusal before anything is sent. It never changes an authenticated
    # connection into an anonymous request and never appears in an error.
    try:
        value = connection.require_secret(_server(server)[3]).reveal()
    except Exception:
        raise PermissionError("model connection unavailable") from None
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise PermissionError("model connection unavailable")
    return {"Authorization": "Bearer " + value}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise LlamaCppProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise LlamaCppProviderError()


def parse_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise LlamaCppProviderError() from None


def request_json(
    *,
    connection,
    path,
    payload=None,
    timeout=30,
    max_response_bytes=4 * 1024 * 1024,
    server="inference",
):
    url = endpoint(connection, path, server)
    method = METHODS[path]
    if (payload is None) != (method == "GET"):
        raise LlamaCppProviderError()
    headers = auth_headers(connection, server)
    body = None
    if payload is not None:
        body = json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
        headers["Content-Type"] = "application/json"
    response = run_llamacpp_http_transport_process(
        urllib.request.Request(url, data=body, headers=headers, method=method),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = parse_json(response.body)
    except LlamaCppProviderError:
        if response.end_proven:
            raise
        # Only the connection's close ended this body, so it may have been cut and
        # the outcome is unknown. A framed body's end was marked by its framing, so
        # one that does not decode is the provider's.
        raise LlamaCppHttpTransportError("transport_failed") from None
    if type(value) is not dict or "error" in value:
        raise LlamaCppProviderError()
    return value
