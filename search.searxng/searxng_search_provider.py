from __future__ import annotations

import json
import re
import string
import urllib.parse
import urllib.request
from collections.abc import Mapping, Sequence
from ipaddress import IPv4Address, IPv6Address
from typing import Any

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
    WEB_SEARCH_CONTRACT_DIGEST,
    WEB_SEARCH_CONTRACT_ID,
    WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
    WEB_SEARCH_MAX_ANSWER_CHARACTERS,
    WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    WEB_SEARCH_MAX_SOURCE_TITLE_CHARACTERS,
    WEB_SEARCH_MAX_SOURCE_TITLE_UTF8_BYTES,
    WEB_SEARCH_REQUEST_SCHEMA_ID,
    WEB_SEARCH_RESPONSE_SCHEMA_ID,
    WebSearchContractValidationError,
    WebSearchRequest,
    WebSearchResponse,
    normalize_web_search_source_url,
    validate_web_search_response_for_request,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from branespace_searxng_http_transport import (
    SearxngHttpTransportError,
)
from branespace_searxng_http_transport import (
    run_searxng_http_transport_process as _run_searxng_http_transport_process,
)

SEARXNG_PLUGIN_ID = "ai.branespace.search.searxng"
SEARXNG_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.searxng.web_search"
SEARXNG_CONNECTION_TYPE_ID = "ai.branespace.search.searxng.connection.instance"
SEARXNG_SERVICE_TARGET_ID = "searxng-search-v1"
SEARXNG_PROVIDER_CLASS = "cloud_api"
SEARXNG_DATA_EGRESS_CLASS = "external_provider"
SEARXNG_DEFAULT_BASE_URL = "http://127.0.0.1:8888"
SEARXNG_SEARCH_PATH = "/search"
SEARXNG_SEARCH_TIMEOUT_SECONDS = 30
SEARXNG_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
SEARXNG_MAX_QUERY_CHARACTERS = 2048
SEARXNG_MAX_BASE_URL_CHARACTERS = 2048
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256

# Plain HTTP stays on this computer: localhost is pinned to numeric loopback.
_LOOPBACK_HTTP_HOSTS = {"localhost": "127.0.0.1", "127.0.0.1": "127.0.0.1", "::1": "[::1]"}
_DEFAULT_PORTS = {"http": 80, "https": 443}
_REJECTED_BASE_URL_CHARACTERS = frozenset("?#%@\\")
_PATH_SEGMENT_CHARACTERS = frozenset(string.ascii_letters + string.digits + "._~-")
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")
_ASCII_CHARACTERS = "".join(chr(code) for code in range(128))


class _SearxngSearchOperationFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("SearXNG search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _SearxngSearchOperationFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    _validate_searxng_request(search_request)

    # The connection holds only the instance address; no secret is ever resolved.
    connection = context.require_default_connection(SEARXNG_CONNECTION_TYPE_ID)
    endpoint = searxng_search_url(connection.settings)
    response = _post_searxng_search(endpoint=endpoint, query=search_request.query)
    return _translate_searxng_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _SearxngSearchOperationFailure(
            CapabilityProviderFailureCode.REQUEST_REJECTED
        ) from None


def _validate_searxng_request(request: WebSearchRequest) -> None:
    if request.requested_model_id != SEARXNG_SERVICE_TARGET_ID:
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    query = request.query
    if len(query) > SEARXNG_MAX_QUERY_CHARACTERS or not query.strip():
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)


def searxng_search_url(settings: object) -> str:
    """Return the exact search endpoint for the configured instance base URL."""

    value = (
        settings.get("base_url", SEARXNG_DEFAULT_BASE_URL)
        if isinstance(settings, Mapping)
        else None
    )
    if (
        type(value) is not str
        or not 1 <= len(value) <= SEARXNG_MAX_BASE_URL_CHARACTERS
        or any(not 33 <= ord(character) <= 126 for character in value)
        or any(character in _REJECTED_BASE_URL_CHARACTERS for character in value)
    ):
        raise _invalid_configuration()
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError:
        raise _invalid_configuration() from None
    host = _instance_host(parsed.scheme, parsed.hostname, bracketed="[" in parsed.netloc)
    prefix = _instance_path_prefix(parsed.path)
    if (
        host is None
        or prefix is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise _invalid_configuration()
    netloc = host if port in (None, _DEFAULT_PORTS[parsed.scheme]) else f"{host}:{port}"
    return f"{parsed.scheme}://{netloc}{prefix}{SEARXNG_SEARCH_PATH}"


def _invalid_configuration() -> _SearxngSearchOperationFailure:
    # Nothing has been sent; Core's closed codes have no settings-specific value.
    return _SearxngSearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _instance_host(scheme: str, hostname: str | None, *, bracketed: bool) -> str | None:
    # Brackets may hold only an IPv6 address, never an IPvFuture or a name.
    if not hostname or (":" in hostname) != bracketed:
        return None
    if scheme == "http":
        return _LOOPBACK_HTTP_HOSTS.get(hostname)
    if scheme != "https":
        return None
    if ":" in hostname:
        try:
            IPv6Address(hostname)
        except ValueError:
            return None
        return f"[{hostname}]"
    labels = hostname.split(".")
    if _NUMERIC_LABEL.fullmatch(labels[-1]):
        try:
            return hostname if str(IPv4Address(hostname)) == hostname else None
        except ValueError:
            return None
    if len(hostname) > 253 or not all(_DNS_LABEL.fullmatch(label) for label in labels):
        return None
    return hostname


def _instance_path_prefix(path: str) -> str | None:
    if path in ("", "/"):
        return ""
    trimmed = path.removesuffix("/")
    segments = trimmed.split("/")
    if segments[0] or any(
        not segment or segment in (".", "..") or not set(segment) <= _PATH_SEGMENT_CHARACTERS
        for segment in segments[1:]
    ):
        return None
    if segments[-1] == SEARXNG_SEARCH_PATH.removeprefix("/"):
        # An optional trailing /search names the same instance.
        trimmed = "/".join(segments[:-1])
    return trimmed


def _post_searxng_search(*, endpoint: str, query: str) -> Mapping[str, Any]:
    # A form body keeps the query out of the request URL that servers often log.
    request = urllib.request.Request(
        endpoint,
        data=urllib.parse.urlencode({"q": query, "format": "json"}).encode("ascii"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        response = _run_searxng_http_transport_process(
            request,
            timeout=SEARXNG_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=SEARXNG_SEARCH_MAX_RESPONSE_BYTES,
        )
    except SearxngHttpTransportError as exc:
        raise _SearxngSearchOperationFailure(_provider_failure_code(exc.failure_code)) from None
    try:
        decoded = json.loads(response.body.decode("utf-8"))
    except ValueError, RecursionError:
        # Not UTF-8 JSON, an integer past Python's digit limit, or nesting too deep
        # to decode. A body that only the connection's close ended may have been
        # cut, so the outcome is unknown. A framed body's end was marked by its
        # framing, so one that does not decode is the provider's.
        code = (
            CapabilityProviderFailureCode.PROVIDER_FAILED
            if response.end_proven
            else CapabilityProviderFailureCode.TRANSPORT_FAILED
        )
        raise _SearxngSearchOperationFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_searxng_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    results = response.get("results")
    if not _is_sequence(results):
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

    sources: list[dict[str, str]] = []
    answer_sections: list[str] = []
    seen_urls: set[str] = set()
    for item in results:
        translated = _translate_result(item)
        if translated is None:
            continue
        normalized_url, title, snippet = translated
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        sources.append({"url": normalized_url, "title": title})
        answer_sections.append(f"{title}\n{snippet}")
        if len(sources) == request.max_sources:
            break

    if not sources:
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _SearxngSearchOperationFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": SEARXNG_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": SEARXNG_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _SearxngSearchOperationFailure(
            CapabilityProviderFailureCode.PROVIDER_FAILED
        ) from None
    return validated.payload


def _translate_result(item: Any) -> tuple[str, str, str] | None:
    if not isinstance(item, Mapping):
        return None
    try:
        normalized_url = normalize_web_search_source_url(_ascii_source_url(item.get("url")))
    except ValueError:  # Includes WebSearchContractValidationError.
        return None
    title = _normalized_title(item.get("title"))
    snippet = _normalized_snippet(item.get("content"))
    if title is None or snippet is None:
        return None
    return normalized_url, title, snippet


def _ascii_source_url(value: Any) -> Any:
    if type(value) is not str or value.isascii() or _contains_surrogate(value):
        return value
    # RFC 3987 mapping outside an ASCII host: UTF-8 percent-encode only the
    # non-ASCII characters; ASCII whitespace stays for the normalizer to refuse.
    if not urllib.parse.urlsplit(value).netloc.isascii():
        return None
    return urllib.parse.quote(value, safe=_ASCII_CHARACTERS)


def _normalized_title(value: Any) -> str | None:
    if type(value) is not str or _contains_surrogate(value):
        return None
    title = value.strip()
    if not title:
        return None
    return _bounded_text(
        title,
        maximum_characters=WEB_SEARCH_MAX_SOURCE_TITLE_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_SOURCE_TITLE_UTF8_BYTES,
    ).strip()


def _normalized_snippet(value: Any) -> str | None:
    if type(value) is not str or _contains_surrogate(value):
        return None
    snippet = value.strip()
    return snippet or None


def _bounded_text(
    value: str,
    *,
    maximum_characters: int,
    maximum_utf8_bytes: int,
) -> str:
    bounded = value[:maximum_characters]
    encoded = bounded.encode("utf-8")
    if len(encoded) <= maximum_utf8_bytes:
        return bounded
    return encoded[:maximum_utf8_bytes].decode("utf-8", errors="ignore")


def _contains_surrogate(value: str) -> bool:
    return any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def _is_sequence(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))


def resolve_searxng_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": SEARXNG_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, SEARXNG_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": SEARXNG_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": SEARXNG_PLUGIN_ID,
        "capability_name": WEB_SEARCH_CAPABILITY_NAME,
        "options": options,
    }


def _parse_agent_tool_options_query(query: Any) -> tuple[str | None, int]:
    if not isinstance(query, Mapping):
        raise ValueError("invalid Agent tool provider options query")
    value = dict(query)
    if set(value) != {
        "schema_id",
        "schema_version",
        "requested_model_id",
        "max_options",
    }:
        raise ValueError("invalid Agent tool provider options query")
    requested_model_id = value["requested_model_id"]
    max_options = value["max_options"]
    if (
        value["schema_id"] != AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or type(max_options) is not int
        or not 1 <= max_options <= AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS
        or (
            requested_model_id is not None
            and (
                type(requested_model_id) is not str
                or not requested_model_id
                or requested_model_id != requested_model_id.strip()
                or len(requested_model_id) > 255
                or _contains_surrogate(requested_model_id)
            )
        )
    ):
        raise ValueError("invalid Agent tool provider options query")
    return requested_model_id, max_options


def register(context) -> None:
    context.provide_capability(
        provider_id=SEARXNG_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=SEARXNG_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=SEARXNG_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=SEARXNG_PROVIDER_CLASS,
        data_egress_class=SEARXNG_DATA_EGRESS_CLASS,
        connection_type_id=SEARXNG_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=SEARXNG_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_searxng_web_search_options,
    )
