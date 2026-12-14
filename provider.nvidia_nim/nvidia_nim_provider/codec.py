"""Select the exact admitted contract codec for one Core request, without any I/O."""

from collections.abc import Mapping

from nvidia_nim_provider import protocol, structured, tools
from nvidia_nim_provider.api import NvidiaNimProviderError


def native_request(payload):
    """Return (kind, validated request, complete native body)."""
    try:
        if isinstance(payload, Mapping) and "result_schema" in payload:
            parsed = structured.parse_request(payload)
            return "structured", parsed, structured.request_payload(parsed)
        if tools.is_tool_request(payload):
            request, base = tools.parse_request(payload)
            _, native = protocol.native_request(base)
            return "tools", request, tools.chat_payload(request, native)
        parsed, native = protocol.native_request(payload)
        return "text", parsed, native
    except NvidiaNimProviderError:
        raise
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise NvidiaNimProviderError() from None


def translate_response(kind, parsed, raw):
    if kind == "structured":
        return structured.response_payload(raw, request=parsed)
    if kind == "tools":
        return tools.decode_response(
            raw,
            expected_model=parsed["model"]["requested_model_id"],
            request_schema_version=parsed["schema_version"],
        )
    return protocol.translate_response(raw, parsed)
