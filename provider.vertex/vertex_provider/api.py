"""Provider-owned endpoint construction, scoped credentials and bounded JSON I/O."""

import json
import re
import urllib.request
from time import monotonic

from vertex_provider.transport import VertexHttpTransportError, run_vertex_http_transport_process

PLUGIN_ID = "ai.branespace.provider.vertex"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
MODEL_ID = re.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,254}")


class VertexProviderError(RuntimeError):
    def __init__(self):
        super().__init__("Provider response or configuration was invalid")


def valid_model_id(value):
    return type(value) is str and MODEL_ID.fullmatch(value) is not None


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise VertexProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise VertexProviderError()


def request_json(*, connection, path, payload=None, timeout=30, max_response_bytes=4 * 1024 * 1024):
    deadline = monotonic() + timeout
    url = endpoint(connection, path)
    body = (
        None
        if payload is None
        else json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
    )
    left = deadline - monotonic()
    if left <= 0:
        raise VertexHttpTransportError("timeout")
    headers = auth_headers(connection, timeout=min(30, left))
    headers["Content-Type"] = "application/json"
    left = deadline - monotonic()
    if left <= 0:
        raise VertexHttpTransportError("timeout")
    raw = run_vertex_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=left,
        max_response_bytes=max_response_bytes,
    )
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
        if type(value) is not dict or "error" in value or value.get("success") is False:
            raise VertexProviderError()
        return value
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise VertexProviderError() from None


def endpoint(connection, path):
    project, location = (
        connection.settings.get("project_id"),
        connection.settings.get("location", "global"),
    )
    if type(project) is not str or not re.fullmatch(r"[a-z][a-z0-9-]{4,61}[a-z0-9]", project):
        raise VertexProviderError()
    if type(location) is not str or not re.fullmatch(r"global|[a-z]+[0-9]*-[a-z]+[0-9]+", location):
        raise VertexProviderError()
    host = (
        "aiplatform.googleapis.com"
        if location == "global"
        else location + "-aiplatform.googleapis.com"
    )
    return (
        "https://"
        + host
        + "/v1/projects/"
        + project
        + "/locations/"
        + location
        + "/publishers/google/models/"
        + path
    )


def auth_headers(connection, *, timeout=30):
    from vertex_provider.auth import access_token

    return {"Authorization": "Bearer " + access_token(connection, timeout=timeout)}
