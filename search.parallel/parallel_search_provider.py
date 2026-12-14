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

from branespace_parallel_http_transport import (
    ParallelHttpTransportError,
)
from branespace_parallel_http_transport import (
    run_parallel_http_transport_process as _run_parallel_http_transport_process,
)

PARALLEL_PLUGIN_ID = "ai.branespace.search.parallel"
PARALLEL_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.parallel.web_search"
PARALLEL_CONNECTION_TYPE_ID = "ai.branespace.search.parallel.connection.account"
PARALLEL_SERVICE_TARGET_ID = "parallel-search-fast-v1"
PARALLEL_PROVIDER_CLASS = "cloud_api"
PARALLEL_DATA_EGRESS_CLASS = "external_provider"
PARALLEL_SEARCH_URL = "https://api.parallel.ai/v1/search"
PARALLEL_SEARCH_TIMEOUT_SECONDS = 30
PARALLEL_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
PARALLEL_SEARCH_MODE = "fast"
# Parallel documents each keyword query as at most 200 characters. A longer query
# is refused before the key is read rather than shortened or rewritten.
PARALLEL_SEARCH_QUERY_MAX_CHARACTERS = 200
# Excerpt characters Parallel is asked for per requested source. While Parallel keeps
# to this budget, eight sources with their titles fit the contract's 65,536-character
# answer. The plugin enforces no per-source budget; it only cuts the whole answer.
PARALLEL_SEARCH_EXCERPT_CHARACTERS_PER_SOURCE = 4000
PARALLEL_API_KEY_MAX_CHARACTERS = 4096
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256
_PASSAGE_SEPARATOR = "\n...\n"


class _ParallelSearchFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("Parallel Search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _ParallelSearchFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    body = _parallel_request_body(search_request)

    connection = context.require_default_connection(PARALLEL_CONNECTION_TYPE_ID)
    api_key = connection.require_secret("api_key").reveal()
    if not _is_header_credential(api_key):
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)

    response = _post_parallel_search(body=body, api_key=api_key)
    return _translate_parallel_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED) from None


def _parallel_request_body(request: WebSearchRequest) -> bytes:
    if (
        request.requested_model_id != PARALLEL_SERVICE_TARGET_ID
        or not request.query.strip()
        or len(request.query) > PARALLEL_SEARCH_QUERY_MAX_CHARACTERS
    ):
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    # Every option that could add cost, a slower mode, live page fetches or more
    # results is pinned, so a changed Parallel default cannot widen it. No
    # objective, session, client model, source policy or fetch policy is sent.
    payload = {
        "search_queries": [request.query],
        "mode": PARALLEL_SEARCH_MODE,
        "max_chars_total": PARALLEL_SEARCH_EXCERPT_CHARACTERS_PER_SOURCE * request.max_sources,
        "advanced_settings": {"max_results": request.max_sources},
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _is_header_credential(value: Any) -> bool:
    # One visible-ASCII token: no space, line break or control byte can reach the header.
    return (
        type(value) is str
        and 0 < len(value) <= PARALLEL_API_KEY_MAX_CHARACTERS
        and all("!" <= character <= "~" for character in value)
    )


def _post_parallel_search(*, body: bytes, api_key: str) -> Mapping[str, Any]:
    request = urllib.request.Request(
        PARALLEL_SEARCH_URL,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-api-key": api_key,
        },
        method="POST",
    )
    try:
        response = _run_parallel_http_transport_process(
            request,
            timeout=PARALLEL_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=PARALLEL_SEARCH_MAX_RESPONSE_BYTES,
        )
    except ParallelHttpTransportError as exc:
        raise _ParallelSearchFailure(_provider_failure_code(exc.failure_code)) from None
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
        raise _ParallelSearchFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_parallel_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    # Only the ranked results' url, title and excerpts are read. Publish dates,
    # warnings, usage, search ids and session ids are never used, even when a
    # response carries them.
    results = response.get("results")
    if not _is_sequence(results):
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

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
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": PARALLEL_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": PARALLEL_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _ParallelSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED) from None
    return validated.payload


def _translate_search_result(item: Any) -> tuple[str, str, str] | None:
    if not isinstance(item, Mapping):
        return None
    try:
        normalized_url = normalize_web_search_source_url(item.get("url"))
    except WebSearchContractValidationError:
        return None
    title = _normalized_title(item.get("title"))
    passage = _joined_excerpts(item.get("excerpts"))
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


def _joined_excerpts(value: Any) -> str | None:
    if not _is_sequence(value):
        return None
    passages = [passage for passage in map(_normalized_passage, value) if passage is not None]
    return _PASSAGE_SEPARATOR.join(passages) or None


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


def resolve_parallel_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": PARALLEL_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, PARALLEL_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": PARALLEL_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": PARALLEL_PLUGIN_ID,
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
        provider_id=PARALLEL_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=PARALLEL_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=PARALLEL_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=PARALLEL_PROVIDER_CLASS,
        data_egress_class=PARALLEL_DATA_EGRESS_CLASS,
        connection_type_id=PARALLEL_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=PARALLEL_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_parallel_web_search_options,
    )
