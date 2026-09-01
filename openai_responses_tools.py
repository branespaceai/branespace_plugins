"""OpenAI Responses API translation for explicit Agent-selectable tools."""

from __future__ import annotations

import base64
import binascii
import hashlib
import urllib.parse
from collections.abc import Mapping, Sequence

from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_MAX_CONTENT_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES,
    IMAGE_GENERATE_REQUEST_SCHEMA_ID,
    IMAGE_GENERATE_RESPONSE_SCHEMA_ID,
    ImageGenerationContractValidationError,
    ImageGenerationRequest,
    ImageGenerationResponse,
    validate_image_generate_response_for_request,
)
from branespace.plugin_api.contracts.tools.web_search_v1 import (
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

OPENAI_PLUGIN_ID = "ai.branespace.provider.openai"
OPENAI_IMAGE_GENERATION_PROVIDER_ID = "ai.branespace.provider.openai.image_generation"
OPENAI_WEB_SEARCH_PROVIDER_ID = "ai.branespace.provider.openai.web_search"

_IMAGE_OUTPUT_FORMATS = {
    ".png": ("png", "image/png", None),
    ".jpg": ("jpeg", "image/jpeg", 75),
    ".jpeg": ("jpeg", "image/jpeg", 75),
    ".webp": ("webp", "image/webp", 75),
}
_WEB_SEARCH_TOOL_INCLUDE = "web_search_call.action.sources"
_WEB_SEARCH_MAX_TOOL_CALLS = 8
_WEB_SEARCH_INSTRUCTIONS = (
    "Use public HTTP(S) webpages as evidence for the answer. Search the web and include at "
    "least one valid URL citation in the final answer. Specialized real-time or proprietary "
    "API feeds may supplement, but must not replace, cited public webpages. Never fabricate a "
    "URL or citation."
)
_OPENAI_IMAGE_SIZE = "1024x1024"
_OPENAI_IMAGE_MAX_BASE64_CHARACTERS = 4 * ((IMAGE_GENERATE_MAX_CONTENT_BYTES + 2) // 3)


class OpenAINativeToolTranslationError(ValueError):
    """Raised when a native-tool request or provider response is invalid."""


def parse_image_generation_request(payload) -> ImageGenerationRequest:
    try:
        return ImageGenerationRequest.from_payload(payload)
    except ImageGenerationContractValidationError:
        raise OpenAINativeToolTranslationError("invalid image generation request") from None


def image_generation_request_payload(
    request: ImageGenerationRequest,
) -> dict[str, object]:
    if type(request) is not ImageGenerationRequest:
        raise OpenAINativeToolTranslationError("invalid image generation request")
    output_format, _media_type, compression = _image_output_settings(request.display_name)
    tool: dict[str, object] = {
        "type": "image_generation",
        "output_format": output_format,
        "size": _OPENAI_IMAGE_SIZE,
    }
    if compression is not None:
        tool["output_compression"] = compression
    return {
        "model": request.requested_model_id,
        "input": request.prompt,
        "store": False,
        "tools": [tool],
        "tool_choice": {"type": "image_generation"},
        "max_tool_calls": 1,
        "parallel_tool_calls": False,
    }


def image_generation_response_payload(
    response: Mapping[str, object],
    *,
    request: ImageGenerationRequest,
) -> Mapping[str, object]:
    if type(request) is not ImageGenerationRequest:
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    _require_completed_response(response, "provider image response translation failed")
    output_items = response.get("output")
    if type(output_items) is not list:
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    image_calls = [
        item
        for item in output_items
        if type(item) is dict and item.get("type") == "image_generation_call"
    ]
    if len(image_calls) != 1 or image_calls[0].get("status") != "completed":
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    encoded = image_calls[0].get("result")
    content = _canonical_base64_content(encoded)
    if not content or len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES:
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    chunks = [
        base64.b64encode(content[offset : offset + IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES]).decode(
            "ascii"
        )
        for offset in range(0, len(content), IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES)
    ]
    _output_format, media_type, _compression = _image_output_settings(request.display_name)
    translated = {
        "schema_version": 2,
        "image": {
            "display_name": request.display_name,
            "media_type": media_type,
            "encoding": "base64_chunks",
            "data_base64_chunks": chunks,
            "size_bytes": len(content),
            "sha256": f"sha256:{hashlib.sha256(content).hexdigest()}",
        },
        "provider_trace": {
            "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
            "provider_plugin_id": OPENAI_PLUGIN_ID,
            "request_schema": IMAGE_GENERATE_REQUEST_SCHEMA_ID,
            "response_schema": IMAGE_GENERATE_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        contract_response = ImageGenerationResponse.from_payload(translated)
        validate_image_generate_response_for_request(request, contract_response)
    except ImageGenerationContractValidationError:
        raise OpenAINativeToolTranslationError(
            "provider image response translation failed"
        ) from None
    return contract_response.payload


def parse_web_search_request(payload) -> WebSearchRequest:
    try:
        return WebSearchRequest.from_payload(payload)
    except WebSearchContractValidationError:
        raise OpenAINativeToolTranslationError("invalid web search request") from None


def web_search_request_payload(request: WebSearchRequest) -> dict[str, object]:
    if type(request) is not WebSearchRequest:
        raise OpenAINativeToolTranslationError("invalid web search request")
    return {
        "model": request.requested_model_id,
        "input": request.query,
        "instructions": _WEB_SEARCH_INSTRUCTIONS,
        "store": False,
        "tools": [{"type": "web_search"}],
        "tool_choice": "required",
        "max_tool_calls": _WEB_SEARCH_MAX_TOOL_CALLS,
        "include": [_WEB_SEARCH_TOOL_INCLUDE],
        "parallel_tool_calls": False,
    }


def web_search_response_payload(
    response: Mapping[str, object],
    *,
    request: WebSearchRequest,
) -> Mapping[str, object]:
    if type(request) is not WebSearchRequest:
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    _require_completed_response(response, "provider web response translation failed")
    output_items = response.get("output")
    if type(output_items) is not list:
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    search_calls = [
        item
        for item in output_items
        if type(item) is dict and item.get("type") == "web_search_call"
    ]
    if (
        not search_calls
        or len(search_calls) > _WEB_SEARCH_MAX_TOOL_CALLS
        or any(call.get("status") != "completed" for call in search_calls)
    ):
        raise OpenAINativeToolTranslationError("provider web response translation failed")

    message_items = [
        item for item in output_items if type(item) is dict and item.get("type") == "message"
    ]
    if not message_items:
        raise OpenAINativeToolTranslationError("provider web response translation failed")

    answer_parts: list[str] = []
    citation_candidates: list[object] = []
    for item in message_items:
        if item.get("status") != "completed" or item.get("role") != "assistant":
            raise OpenAINativeToolTranslationError("provider web response translation failed")
        content = item.get("content")
        if type(content) is not list or not content:
            raise OpenAINativeToolTranslationError("provider web response translation failed")
        for part in content:
            if type(part) is not dict or part.get("type") != "output_text":
                raise OpenAINativeToolTranslationError("provider web response translation failed")
            text = part.get("text")
            if type(text) is not str or not text:
                raise OpenAINativeToolTranslationError("provider web response translation failed")
            answer_parts.append(text)
            annotations = part.get("annotations")
            if type(annotations) is not list:
                raise OpenAINativeToolTranslationError("provider web response translation failed")
            citation_candidates.extend(annotations)

    for search_call in search_calls:
        action = search_call.get("action")
        if type(action) is not dict:
            continue
        action_sources = action.get("sources")
        if isinstance(action_sources, Sequence) and not isinstance(
            action_sources, str | bytes | bytearray
        ):
            citation_candidates.extend(action_sources)
        if action.get("type") in ("open_page", "find_in_page"):
            citation_candidates.append({"type": "url", "url": action.get("url")})

    answer = _bounded_answer("\n".join(answer_parts))
    sources = _normalized_sources(citation_candidates, maximum=request.max_sources)
    translated = {
        "schema_version": 1,
        "answer": answer,
        "sources": sources,
        "provider_trace": {
            "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
            "provider_plugin_id": OPENAI_PLUGIN_ID,
            "request_schema": WEB_SEARCH_REQUEST_SCHEMA_ID,
            "response_schema": WEB_SEARCH_RESPONSE_SCHEMA_ID,
        },
    }
    try:
        contract_response = WebSearchResponse.from_payload(translated)
        validate_web_search_response_for_request(request, contract_response)
    except WebSearchContractValidationError:
        raise OpenAINativeToolTranslationError("provider web response translation failed") from None
    return contract_response.payload


def _image_output_settings(display_name: str) -> tuple[str, str, int | None]:
    casefolded = display_name.casefold()
    for extension, settings in _IMAGE_OUTPUT_FORMATS.items():
        if casefolded.endswith(extension):
            return settings
    raise OpenAINativeToolTranslationError("unsupported image output extension")


def _canonical_base64_content(value: object) -> bytes:
    if (
        type(value) is not str
        or not value
        or len(value) > _OPENAI_IMAGE_MAX_BASE64_CHARACTERS
        or any(ord(character) > 0x7F for character in value)
    ):
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    try:
        content = base64.b64decode(value, validate=True)
    except binascii.Error, ValueError:
        raise OpenAINativeToolTranslationError(
            "provider image response translation failed"
        ) from None
    if base64.b64encode(content).decode("ascii") != value:
        raise OpenAINativeToolTranslationError("provider image response translation failed")
    return content


def _require_completed_response(response: object, failure_message: str) -> None:
    if type(response) is not dict or response.get("status") != "completed":
        raise OpenAINativeToolTranslationError(failure_message)


def _bounded_answer(value: str) -> str:
    if not value:
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError:
        raise OpenAINativeToolTranslationError("provider web response translation failed") from None
    if (
        len(value) > WEB_SEARCH_MAX_ANSWER_CHARACTERS
        or len(encoded) > WEB_SEARCH_MAX_ANSWER_UTF8_BYTES
    ):
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    return value


def _normalized_sources(
    candidates: Sequence[object],
    *,
    maximum: int,
) -> list[dict[str, str]]:
    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for candidate in candidates:
        if type(candidate) is not dict:
            continue
        nested = candidate.get("url_citation")
        if type(nested) is dict:
            candidate = nested
        if candidate.get("type") not in (None, "url", "url_citation"):
            continue
        try:
            normalized_url = normalize_web_search_source_url(
                _without_fragment(candidate.get("url"))
            )
        except WebSearchContractValidationError:
            continue
        if normalized_url in seen:
            continue
        title = _bounded_source_title(candidate.get("title"), fallback=normalized_url)
        seen.add(normalized_url)
        sources.append({"url": normalized_url, "title": title})
        if len(sources) == maximum:
            break
    if not sources:
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    return sources


def _without_fragment(value: object) -> object:
    if type(value) is not str:
        return value
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return value
    if not parts.fragment:
        return value
    return urllib.parse.urlunsplit(parts._replace(fragment=""))


def _bounded_source_title(value: object, *, fallback: str) -> str:
    selected = fallback if type(value) is not str or not value.strip() else value
    title = " ".join(selected.split())
    if not title:
        raise OpenAINativeToolTranslationError("provider web response translation failed")
    try:
        title.encode("utf-8")
    except UnicodeEncodeError:
        raise OpenAINativeToolTranslationError("provider web response translation failed") from None
    bounded: list[str] = []
    encoded_bytes = 0
    for character in title:
        if len(bounded) == WEB_SEARCH_MAX_SOURCE_TITLE_CHARACTERS:
            break
        character_bytes = len(character.encode("utf-8"))
        if encoded_bytes + character_bytes > WEB_SEARCH_MAX_SOURCE_TITLE_UTF8_BYTES:
            break
        bounded.append(character)
        encoded_bytes += character_bytes
    return "".join(bounded)


__all__ = (
    "OPENAI_IMAGE_GENERATION_PROVIDER_ID",
    "OPENAI_WEB_SEARCH_PROVIDER_ID",
    "OpenAINativeToolTranslationError",
    "image_generation_request_payload",
    "image_generation_response_payload",
    "parse_image_generation_request",
    "parse_web_search_request",
    "web_search_request_payload",
    "web_search_response_payload",
)
