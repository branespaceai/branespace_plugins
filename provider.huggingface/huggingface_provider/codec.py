"""Select the exact admitted contract codec for one Core request, without any I/O."""

from collections.abc import Mapping

from huggingface_provider import protocol, structured, tools
from huggingface_provider.api import HuggingFaceProviderError
from huggingface_provider.catalog import image_input, route_supports
from huggingface_provider.transport import HuggingFaceHttpTransportError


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
    except HuggingFaceProviderError:
        raise
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise HuggingFaceProviderError() from None


def routed_request(kind, native, row, entries):
    """Apply the router's evidence for this model and route before anything is sent.

    Image bytes go only to a model the list marks as taking images; a tool round
    needs every provider in the route to report tool support; a structured
    response_format stays only if every provider reports structured output.
    """
    if protocol.has_images(native) and not image_input(row):
        reduced = protocol.without_images(native)
        if reduced is None:
            # Only images would remain for a text-only model: refuse before sending.
            raise HuggingFaceHttpTransportError("request_rejected")
        native = reduced
    if kind == "tools" and not route_supports(entries, "supports_tools"):
        raise HuggingFaceHttpTransportError("request_rejected")
    if (
        kind == "structured"
        and "response_format" in native
        and not route_supports(entries, "supports_structured_output")
    ):
        native = {name: value for name, value in native.items() if name != "response_format"}
    return native


def translate_response(kind, parsed, raw):
    if kind == "structured":
        return structured.response_payload(raw, request=parsed)
    if kind == "tools":
        return tools.decode_response(raw, request_schema_version=parsed["schema_version"])
    return protocol.translate_response(raw, parsed)
