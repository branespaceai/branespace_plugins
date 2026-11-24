"""Provider-owned endpoint construction, scoped credentials and bounded JSON I/O."""

import json
import re
import urllib.request

from bedrock_provider.transport import run_bedrock_http_transport_process

PLUGIN_ID = "ai.branespace.provider.bedrock"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
MODEL_ID = re.compile("[A-Za-z0-9][A-Za-z0-9._:/-]{0,254}")


class BedrockProviderError(RuntimeError):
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
        raise BedrockProviderError()
    return value


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise BedrockProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise BedrockProviderError()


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
    raw = run_bedrock_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
        if type(value) is not dict or "error" in value or value.get("success") is False:
            raise BedrockProviderError()
        return value
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise BedrockProviderError() from None


def endpoint(connection, path):
    region = connection.settings.get("region")
    if type(region) is not str or not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[0-9]", region):
        raise BedrockProviderError()
    service = "bedrock" if path == "foundation-models" or path.startswith("foundation-models/") else "bedrock-runtime"
    return "https://" + service + "." + region + ".amazonaws.com/" + path


def auth_headers(connection):
    return {"Authorization": "Bearer " + credential(connection)}
