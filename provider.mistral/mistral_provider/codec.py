"""Select the exact contract codec for one request and for its native response."""

from collections.abc import Mapping

from mistral_provider import protocol, structured, tools
from mistral_provider.api import MistralProviderError


def native_request(payload):
    """Return the request kind, its exact validated form and the complete native body."""
    try:
        if not isinstance(payload, Mapping):
            raise MistralProviderError()
        if "result_schema" in payload:
            parsed = structured.parse_request(payload)
            return "structured", parsed, structured.native_request(parsed)
        if tools.is_tool_request(payload):
            validated, base = tools.parse_request(payload)
            native = protocol.base_native(protocol.parse_base(base).payload)
            return "tools", validated, tools.chat_payload(validated, native)
        parsed = protocol.parse_base(payload)
        return "text", parsed, protocol.base_native(parsed.payload)
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise MistralProviderError() from None


def translate_response(kind, raw, parsed, aliases):
    try:
        if kind == "tools":
            return tools.decode_response(
                raw, aliases=aliases, request_schema_version=parsed["schema_version"]
            )
        if kind == "structured":
            return structured.response(raw, parsed, aliases)
        return protocol.text_response(raw, parsed, aliases)
    except ValueError, TypeError, KeyError, RecursionError:
        raise MistralProviderError() from None
