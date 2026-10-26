"""Provider-owned endpoint construction, scoped credentials and bounded JSON I/O."""

import json
import re
import urllib.request

from cloudflare_provider.transport import run_cloudflare_http_transport_process

PLUGIN_ID = "ai.branespace.provider.cloudflare"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
MODEL_ID = re.compile("@[a-z0-9_-]+/[A-Za-z0-9._/-]{1,220}")


class CloudflareProviderError(RuntimeError):
    def __init__(self):
        super().__init__("Provider response or configuration was invalid")


def valid_model_id(value):
    return (
        type(value) is str
        and MODEL_ID.fullmatch(value) is not None
        and not any(part in {"", ".", ".."} for part in value.split("/"))
    )


def credential(connection):
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise CloudflareProviderError()
    return value


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise CloudflareProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise CloudflareProviderError()


def _request_bytes(
    *, connection, path, payload=None, timeout=30, max_response_bytes=4 * 1024 * 1024
):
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
    raw = run_cloudflare_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    return raw


def request_json(*, connection, path, payload=None, timeout=30):
    return decode_json(
        _request_bytes(connection=connection, path=path, payload=payload, timeout=timeout)
    )


def request_image(*, connection, path, payload):
    raw = _request_bytes(
        connection=connection,
        path=path,
        payload=payload,
        timeout=300,
        max_response_bytes=16 * 1024 * 1024,
    )
    if raw.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")):
        return raw
    return decode_json(raw)


def decode_json(raw):
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
        if type(value) is not dict or "error" in value or value.get("success") is False:
            raise CloudflareProviderError()
        return value
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise CloudflareProviderError() from None


def endpoint(connection, path):
    account = connection.settings.get("account_id")
    if type(account) is not str or not re.fullmatch(r"[a-f0-9]{32}", account):
        raise CloudflareProviderError()
    return "https://api.cloudflare.com/client/v4/accounts/" + account + "/ai/" + path


def auth_headers(connection):
    return {"Authorization": "Bearer " + credential(connection)}
