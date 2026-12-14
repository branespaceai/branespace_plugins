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

from branespace_exa_http_transport import (
    ExaHttpTransportError,
)
from branespace_exa_http_transport import (
    run_exa_http_transport_process as _run_exa_http_transport_process,
)

EXA_PLUGIN_ID = "ai.branespace.search.exa"
EXA_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.exa.web_search"
EXA_CONNECTION_TYPE_ID = "ai.branespace.search.exa.connection.account"
EXA_SERVICE_TARGET_ID = "exa-search-auto-v1"
EXA_PROVIDER_CLASS = "cloud_api"
EXA_DATA_EGRESS_CLASS = "external_provider"
EXA_SEARCH_URL = "https://api.exa.ai/search"
EXA_SEARCH_TIMEOUT_SECONDS = 30
EXA_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
EXA_SEARCH_TYPE = "auto"
# Highlight characters Exa is asked for per result. While Exa keeps to this budget,
# eight results with their titles fit the contract's 65,536-character answer. The
# plugin enforces no per-source budget; it only cuts the whole answer to the bound.
EXA_SEARCH_HIGHLIGHT_CHARACTERS = 4000
# The body and the key must fit the transport's 256 KiB stdin frame after base64.
# Only an escape-heavy query can reach this bound; it is refused before the key is read.
EXA_SEARCH_MAX_REQUEST_BODY_BYTES = 160 * 1024
EXA_API_KEY_MAX_CHARACTERS = 4096
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256
_PASSAGE_SEPARATOR = "\n...\n"


class _ExaSearchFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("Exa Search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _ExaSearchFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    body = _exa_request_body(search_request)

    connection = context.require_default_connection(EXA_CONNECTION_TYPE_ID)
    api_key = connection.require_secret("api_key").reveal()
    if not _is_header_credential(api_key):
        raise _ExaSearchFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)

    response = _post_exa_search(body=body, api_key=api_key)
    return _translate_exa_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _ExaSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED) from None


def _exa_request_body(request: WebSearchRequest) -> bytes:
    if request.requested_model_id != EXA_SERVICE_TARGET_ID or not request.query.strip():
        raise _ExaSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    # Every option that could add cost, full page text, a generated summary or a
    # different search type is pinned, so a changed Exa default cannot widen it.
    payload = {
        "query": request.query,
        "type": EXA_SEARCH_TYPE,
        "numResults": request.max_sources,
        "contents": {
            "text": False,
            "highlights": {"maxCharacters": EXA_SEARCH_HIGHLIGHT_CHARACTERS},
        },
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > EXA_SEARCH_MAX_REQUEST_BODY_BYTES:
        raise _ExaSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    return body


def _is_header_credential(value: Any) -> bool:
    # One visible-ASCII token: no space, line break or control byte can reach the header.
    return (
        type(value) is str
        and 0 < len(value) <= EXA_API_KEY_MAX_CHARACTERS
        and all("!" <= character <= "~" for character in value)
    )


def _post_exa_search(*, body: bytes, api_key: str) -> Mapping[str, Any]:
    request = urllib.request.Request(
        EXA_SEARCH_URL,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-api-key": api_key,
        },
        method="POST",
    )
    try:
        response = _run_exa_http_transport_process(
            request,
            timeout=EXA_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=EXA_SEARCH_MAX_RESPONSE_BYTES,
        )
    except ExaHttpTransportError as exc:
        raise _ExaSearchFailure(_provider_failure_code(exc.failure_code)) from None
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
        raise _ExaSearchFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _ExaSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_exa_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    # Only the ranked results' url, title and highlights are read. Full text,
    # summaries, dates, authors, images, favicons, costs, warnings, notices and
    # request ids are never used, even when a response carries them.
    results = response.get("results")
    if not _is_sequence(results):
        raise _ExaSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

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
        raise _ExaSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _ExaSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": EXA_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": EXA_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _ExaSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED) from None
    return validated.payload


def _translate_search_result(item: Any) -> tuple[str, str, str] | None:
    if not isinstance(item, Mapping):
        return None
    try:
        normalized_url = normalize_web_search_source_url(item.get("url"))
    except WebSearchContractValidationError:
        return None
    title = _normalized_title(item.get("title"))
    passage = _joined_highlights(item.get("highlights"))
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


def _joined_highlights(value: Any) -> str | None:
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


def resolve_exa_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": EXA_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, EXA_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": EXA_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": EXA_PLUGIN_ID,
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
        provider_id=EXA_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=EXA_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=EXA_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=EXA_PROVIDER_CLASS,
        data_egress_class=EXA_DATA_EGRESS_CLASS,
        connection_type_id=EXA_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=EXA_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_exa_web_search_options,
    )
