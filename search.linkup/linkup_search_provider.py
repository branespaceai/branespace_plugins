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

from branespace_linkup_http_transport import (
    LinkupHttpTransportError,
)
from branespace_linkup_http_transport import (
    run_linkup_http_transport_process as _run_linkup_http_transport_process,
)

LINKUP_PLUGIN_ID = "ai.branespace.search.linkup"
LINKUP_WEB_SEARCH_PROVIDER_ID = "ai.branespace.search.linkup.web_search"
LINKUP_CONNECTION_TYPE_ID = "ai.branespace.search.linkup.connection.account"
LINKUP_SERVICE_TARGET_ID = "linkup-search-fast-v1"
LINKUP_PROVIDER_CLASS = "cloud_api"
LINKUP_DATA_EGRESS_CLASS = "external_provider"
LINKUP_SEARCH_URL = "https://api.linkup.so/v1/search"
LINKUP_SEARCH_TIMEOUT_SECONDS = 30
LINKUP_SEARCH_MAX_RESPONSE_BYTES = 1024 * 1024
# "fast" passes the query to Linkup's index as written: no LLM, no query
# interpretation and no scraping of URLs named in the query.
LINKUP_SEARCH_DEPTH = "fast"
LINKUP_SEARCH_OUTPUT_TYPE = "searchResults"
# The body and the key must fit the transport's 256 KiB stdin frame after base64.
# Only an escape-heavy query can reach this bound; it is refused before the key is read.
LINKUP_SEARCH_MAX_REQUEST_BODY_BYTES = 160 * 1024
LINKUP_API_KEY_MAX_CHARACTERS = 4096
AGENT_TOOL_PROVIDER_OPTIONS_QUERY_SCHEMA_ID = "agent.tool.provider_options.query.v1"
AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID = "agent.tool.provider_options.v1"
AGENT_TOOL_PROVIDER_OPTIONS_MAX_OPTIONS = 256
# RFC 6750 section 2.1 b64token characters; trailing "=" padding is allowed.
_BEARER_TOKEN_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~+/"
)


class _LinkupSearchFailure(RuntimeError):
    def __init__(self, code: CapabilityProviderFailureCode) -> None:
        self.code = code
        super().__init__("Linkup Search operation failed")


def handle_web_search(request, context):
    try:
        return _handle_web_search(request, context)
    except _LinkupSearchFailure as exc:
        return CapabilityProviderFailure(exc.code)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _handle_web_search(request, context):
    search_request = _parse_search_request(request)
    body = _linkup_request_body(search_request)

    connection = context.require_default_connection(LINKUP_CONNECTION_TYPE_ID)
    api_key = connection.require_secret("api_key").reveal()
    if not _is_bearer_token(api_key):
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)

    response = _post_linkup_search(body=body, api_key=api_key)
    return _translate_linkup_response(response, request=search_request)


def _parse_search_request(request: Any) -> WebSearchRequest:
    try:
        payload = request.payload
        return WebSearchRequest.from_payload(payload)
    except AttributeError, WebSearchContractValidationError:
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED) from None


def _linkup_request_body(request: WebSearchRequest) -> bytes:
    if request.requested_model_id != LINKUP_SERVICE_TARGET_ID or not request.query.strip():
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    # Every option that could add cost, a generated answer, agentic search or
    # images is pinned, so a changed Linkup default cannot widen it.
    payload = {
        "q": request.query,
        "depth": LINKUP_SEARCH_DEPTH,
        "outputType": LINKUP_SEARCH_OUTPUT_TYPE,
        "maxResults": request.max_sources,
        "includeImages": False,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > LINKUP_SEARCH_MAX_REQUEST_BODY_BYTES:
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    return body


def _is_bearer_token(value: Any) -> bool:
    if type(value) is not str or len(value) > LINKUP_API_KEY_MAX_CHARACTERS:
        return False
    token = value.rstrip("=")
    return bool(token) and all(character in _BEARER_TOKEN_CHARACTERS for character in token)


def _post_linkup_search(*, body: bytes, api_key: str) -> Mapping[str, Any]:
    request = urllib.request.Request(
        LINKUP_SEARCH_URL,
        data=body,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        response = _run_linkup_http_transport_process(
            request,
            timeout=LINKUP_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=LINKUP_SEARCH_MAX_RESPONSE_BYTES,
        )
    except LinkupHttpTransportError as exc:
        raise _LinkupSearchFailure(_provider_failure_code(exc.failure_code)) from None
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
        raise _LinkupSearchFailure(code) from None
    if not isinstance(decoded, Mapping):
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return decoded


def _provider_failure_code(value: object) -> CapabilityProviderFailureCode:
    try:
        return CapabilityProviderFailureCode(value)
    except TypeError, ValueError:
        return CapabilityProviderFailureCode.PROVIDER_FAILED


def _translate_linkup_response(
    response: Mapping[str, Any],
    *,
    request: WebSearchRequest,
) -> Mapping[str, Any]:
    # Only each result's url, name and content are read. Image results,
    # favicons and publication dates are never used, even when a response
    # carries them.
    results = response.get("results")
    if not _is_sequence(results):
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)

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
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    answer = _bounded_text(
        "\n\n".join(answer_sections).strip(),
        maximum_characters=WEB_SEARCH_MAX_ANSWER_CHARACTERS,
        maximum_utf8_bytes=WEB_SEARCH_MAX_ANSWER_UTF8_BYTES,
    ).strip()
    if not answer:
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)

    payload = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": LINKUP_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": LINKUP_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        validated = WebSearchResponse.from_payload(payload)
        validate_web_search_response_for_request(request, validated)
    except WebSearchContractValidationError:
        raise _LinkupSearchFailure(CapabilityProviderFailureCode.PROVIDER_FAILED) from None
    return validated.payload


def _translate_search_result(item: Any) -> tuple[str, str, str] | None:
    # Linkup's schema types text results as "text", but one of its guides shows
    # "html"; only the documented image type is excluded by name.
    if not isinstance(item, Mapping) or item.get("type") == "image":
        return None
    try:
        normalized_url = normalize_web_search_source_url(item.get("url"))
    except WebSearchContractValidationError:
        return None
    title = _normalized_title(item.get("name"))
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


def resolve_linkup_web_search_options(query, context):
    del context
    requested_model_id, _max_options = _parse_agent_tool_options_query(query)
    options = (
        [{"model_id": LINKUP_SERVICE_TARGET_ID, "availability": "available"}]
        if requested_model_id in {None, LINKUP_SERVICE_TARGET_ID}
        else []
    )
    return {
        "schema_id": AGENT_TOOL_PROVIDER_OPTIONS_SCHEMA_ID,
        "schema_version": 1,
        "provider_id": LINKUP_WEB_SEARCH_PROVIDER_ID,
        "provider_plugin_id": LINKUP_PLUGIN_ID,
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
        provider_id=LINKUP_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_web_search,
    )
    context.declare_provider_contract(
        provider_id=LINKUP_WEB_SEARCH_PROVIDER_ID,
        steward_plugin_id=WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=WEB_SEARCH_CONTRACT_ID,
        contract_digest=WEB_SEARCH_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=LINKUP_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        provider_class=LINKUP_PROVIDER_CLASS,
        data_egress_class=LINKUP_DATA_EGRESS_CLASS,
        connection_type_id=LINKUP_CONNECTION_TYPE_ID,
    )
    context.declare_agent_tool_provider_options(
        provider_id=LINKUP_WEB_SEARCH_PROVIDER_ID,
        capability_name=WEB_SEARCH_CAPABILITY_NAME,
        resolver=resolve_linkup_web_search_options,
    )
