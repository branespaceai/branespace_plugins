from __future__ import annotations

import json
import urllib.request
from collections.abc import Mapping, Sequence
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

from branespace_tavily_http_transport import (
    TavilyHttpTransportError,
)
from branespace_tavily_http_transport import (
    run_tavily_http_transport_process as _run_tavily_http_transport_process,
)

TAVILY_PLUGIN_ID = "ai.branespace.search.tavily"
TAVILY_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.tavily.web_search"
TAVILY_CONNECTION_TYPE_ID = "ai.branespace.search.tavily.connection.account"
TAVILY_SERVICE_TARGET_ID = "tavily-search-basic-v1"
TAVILY_PROVIDER_CLASS = "cloud_api"
TAVILY_DATA_EGRESS_CLASS = "external_provider"
TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_SEARCH_TIMEOUT_SECONDS = 30
TAVILY_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
# Tavily's search best practices keep queries under 1,500 characters.
TAVILY_SEARCH_QUERY_CHARACTER_LIMIT = 1500
TAVILY_SEARCH_DEPTH = "basic"
TAVILY_SEARCH_CHUNKS_PER_SOURCE = 3
TAVILY_SEARCH_TOPIC = "general"
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256
# RFC 6750 section 2.1 b64token characters; trailing "=" padding is allowed.
_BEARER_TOKEN_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~+/"
)


class _TavilySearchOperationFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("Tavily Search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _TavilySearchOperationFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    _validate_tavily_request(search_request)

    connection = context.require_default_connection(TAVILY_CONNECTION_TYPE_ID)
    api_key = connection.require_secret("api_key").reveal()
    if not _is_bearer_token(api_key):
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)

    response = _post_tavily_search(
        query=search_request.query,
        max_sources=search_request.max_sources,
        api_key=api_key,
    )
    return _translate_tavily_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _TavilySearchOperationFailure(
            CapabilityProviderFailureCode.REQUEST_REJECTED
        ) from None


def _validate_tavily_request(request: WebSearchRequest) -> None:
    if request.requested_model_id != TAVILY_SERVICE_TARGET_ID:
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    query = request.query
    if len(query) >= TAVILY_SEARCH_QUERY_CHARACTER_LIMIT or not query.strip():
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)


def _is_bearer_token(value: Any) -> bool:
    if type(value) is not str:
        return False
    token = value.rstrip("=")
    return bool(token) and all(character in _BEARER_TOKEN_CHARACTERS for character in token)


def _post_tavily_search(
    *,
    query: str,
    max_sources: int,
    api_key: str,
) -> Mapping[str, Any]:
    # Every option that could add cost, raw page text, a generated answer or
    # media is pinned explicitly, so a changed Tavily default cannot widen it.
    payload = {
        "query": query,
        "search_depth": TAVILY_SEARCH_DEPTH,
        "chunks_per_source": TAVILY_SEARCH_CHUNKS_PER_SOURCE,
        "max_results": max_sources,
        "topic": TAVILY_SEARCH_TOPIC,
        "auto_parameters": False,
        "include_answer": False,
        "include_raw_content": False,
        "include_images": False,
        "include_favicon": False,
    }
    request = urllib.request.Request(
        TAVILY_SEARCH_URL,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        response = _run_tavily_http_transport_process(
            request,
            timeout=TAVILY_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=TAVILY_SEARCH_MAX_RESPONSE_BYTES,
        )
    except TavilyHttpTransportError as exc:
        raise _TavilySearchOperationFailure(_provider_failure_code(exc.failure_code)) from None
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
        raise _TavilySearchOperationFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_tavily_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    # Only the ranked results are read. Tavily's generated "answer", raw page
    # content, images, favicons, scores, usage and request ids are never used.
    results = response.get("results")
    if not _is_sequence(results):
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

    sources: list[dict[str, str]] = []
    answer_sections: list[str] = []
    seen_urls: set[str] = set()
    for item in results:
        translated = _translate_search_result(item)
        if translated is None:
            continue
        normalized_url, title, passage = translated
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        sources.append({"url": normalized_url, "title": title})
        answer_sections.append(f"{title}\n{passage}")
        if len(sources) == request.max_sources:
            break

    if not sources:
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": TAVILY_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": TAVILY_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _TavilySearchOperationFailure(CapabilityProviderFailureCode.PROVIDER_FAILED) from None
    return validated.payload


def _translate_search_result(item: Any) -> tuple[str, str, str] | None:
    if not isinstance(item, Mapping):
        return None
    try:
        normalized_url = normalize_web_search_source_url(item.get("url"))
    except WebSearchContractValidationError:
        return None
    title = _normalized_title(item.get("title"))
    passage = _normalized_passage(item.get("content"))
    if title is None or passage is None:
        return None
    return normalized_url, title, passage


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


def _normalized_passage(value: Any) -> str | None:
    if type(value) is not str or _contains_surrogate(value):
        return None
    passage = value.strip()
    return passage or None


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


def resolve_tavily_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": TAVILY_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, TAVILY_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": TAVILY_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": TAVILY_PLUGIN_ID,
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
        provider_id=TAVILY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=TAVILY_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=TAVILY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=TAVILY_PROVIDER_CLASS,
        data_egress_class=TAVILY_DATA_EGRESS_CLASS,
        connection_type_id=TAVILY_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=TAVILY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_tavily_web_search_options,
    )
