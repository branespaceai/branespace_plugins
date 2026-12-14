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

from branespace_perplexity_http_transport import (
    PerplexityHttpTransportError,
)
from branespace_perplexity_http_transport import (
    run_perplexity_http_transport_process as _run_perplexity_http_transport_process,
)

PERPLEXITY_PLUGIN_ID = "ai.branespace.search.perplexity"
PERPLEXITY_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.perplexity.web_search"
PERPLEXITY_CONNECTION_TYPE_ID = "ai.branespace.search.perplexity.connection.account"
PERPLEXITY_SERVICE_TARGET_ID = "perplexity-search-web-v1"
PERPLEXITY_PROVIDER_CLASS = "cloud_api"
PERPLEXITY_DATA_EGRESS_CLASS = "external_provider"
PERPLEXITY_SEARCH_URL = "https://api.perplexity.ai/search"
PERPLEXITY_SEARCH_TYPE = "web"
PERPLEXITY_SEARCH_TIMEOUT_SECONDS = 30
PERPLEXITY_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
PERPLEXITY_SEARCH_MAX_QUERY_UTF8_BYTES = 8192
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256


class _PerplexitySearchFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("Perplexity Search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _PerplexitySearchFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    _validate_perplexity_request(search_request)

    connection = context.require_default_connection(PERPLEXITY_CONNECTION_TYPE_ID)
    api_key = connection.require_secret("api_key").reveal()
    if not _is_bearer_credential(api_key):
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)

    response = _post_perplexity_search(
        query=search_request.query,
        max_sources=search_request.max_sources,
        api_key=api_key,
    )
    return _translate_perplexity_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED) from None


def _validate_perplexity_request(request: WebSearchRequest) -> None:
    if request.requested_model_id != PERPLEXITY_SERVICE_TARGET_ID:
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    query = request.query
    # Perplexity counts the query limit in UTF-8 bytes, not characters.
    if len(query.encode("utf-8")) > PERPLEXITY_SEARCH_MAX_QUERY_UTF8_BYTES or not query.strip():
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)


def _is_bearer_credential(value: Any) -> bool:
    # A Bearer header value is one visible-ASCII token: no space, line break or control byte.
    return (
        type(value) is str and bool(value) and all("!" <= character <= "~" for character in value)
    )


def _post_perplexity_search(
    *,
    query: str,
    max_sources: int,
    api_key: str,
) -> Mapping[str, Any]:
    payload = {
        "query": query,
        "max_results": max_sources,
        "search_type": PERPLEXITY_SEARCH_TYPE,
    }
    request = urllib.request.Request(
        PERPLEXITY_SEARCH_URL,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        response = _run_perplexity_http_transport_process(
            request,
            timeout=PERPLEXITY_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=PERPLEXITY_SEARCH_MAX_RESPONSE_BYTES,
        )
    except PerplexityHttpTransportError as exc:
        raise _PerplexitySearchFailure(_provider_failure_code(exc.failure_code)) from None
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
        raise _PerplexitySearchFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_perplexity_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    results = response.get("results")
    if not _is_sequence(results):
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

    sources: list[dict[str, str]] = []
    answer_sections: list[str] = []
    seen_urls: set[str] = set()
    for item in results:
        translated = _translate_search_result(item)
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
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": PERPLEXITY_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _PerplexitySearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED) from None
    return validated.payload


def _translate_search_result(item: Any) -> tuple[str, str, str] | None:
    if not isinstance(item, Mapping):
        return None
    try:
        normalized_url = normalize_web_search_source_url(item.get("url"))
    except WebSearchContractValidationError:
        return None
    title = _normalized_title(item.get("title"))
    snippet = _normalized_snippet(item.get("snippet"))
    if title is None or snippet is None:
        return None
    return normalized_url, title, snippet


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


def resolve_perplexity_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": PERPLEXITY_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, PERPLEXITY_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": PERPLEXITY_PLUGIN_ID,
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
        provider_id=PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=PERPLEXITY_PROVIDER_CLASS,
        data_egress_class=PERPLEXITY_DATA_EGRESS_CLASS,
        connection_type_id=PERPLEXITY_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_perplexity_web_search_options,
    )
