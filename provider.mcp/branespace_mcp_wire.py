"""Private, bounded MCP 2026-07-28 translation. No network or authority here."""

from __future__ import annotations

import base64
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from uuid import uuid4

from branespace.plugin_api.contracts.agent_tools_v1 import (
    MAX_ARGUMENT_BYTES,
    AgentToolArgumentsSchema,
    AgentToolContractValidationError,
)
from branespace.plugin_api.contracts.mcp_catalog_read_v1 import McpCatalogReadResponse
from branespace.plugin_api.contracts.mcp_tool_invoke_v1 import McpToolInvokeResponse

PROTOCOL_VERSION = "2026-07-28"
MAX_WIRE_BYTES = 1_048_576
# A tools/list page can carry many schemas. Give its 1 MiB envelope the
# same node density as a 64 KiB tool result, before schema projection.
MAX_CATALOG_NODES = 65_536
MAX_NOTIFICATIONS = 32


class WireInvalid(ValueError):
    def __init__(self):
        super().__init__("mcp_response_invalid")


class CatalogChanged(WireInvalid):
    pass


class CatalogLimitExceeded(WireInvalid):
    pass


class RemoteError:
    """A correlated remote error, with no raw message or no-effect claim."""

    __slots__ = ()


@dataclass(frozen=True, slots=True)
class _Decimal:
    """A finite wire number's exact token, never a canonical JSON scalar."""

    text: str


def header_name(value: str) -> str:
    raw = value.encode("utf-8", "strict")
    if not raw or len(raw) > 255:
        raise WireInvalid
    if (
        any(byte not in range(32, 127) for byte in raw)
        or value != value.strip(" \t")
        or (value.startswith("=?base64?") and value.endswith("?="))
    ):
        return "=?base64?" + base64.b64encode(raw).decode("ascii") + "?="
    return value


def request_message(method: str, params: Mapping) -> tuple[str, bytes, dict[str, str]]:
    if method not in {"tools/list", "tools/call"}:
        raise WireInvalid
    expected = {"name", "arguments"} if method == "tools/call" else set(params) & {"cursor"}
    if set(params) != expected:
        raise WireInvalid
    request_id = str(uuid4())
    body = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
        "params": dict(params)
        | {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
                "io.modelcontextprotocol/clientInfo": {"name": "branespace", "version": "0.1.0"},
                "io.modelcontextprotocol/clientCapabilities": {},
            }
        },
    }
    headers = {"MCP-Protocol-Version": PROTOCOL_VERSION, "Mcp-Method": method}
    if method == "tools/call":
        headers["Mcp-Name"] = header_name(params["name"])
    encoded = json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if len(encoded) > MAX_WIRE_BYTES:
        raise WireInvalid
    return request_id, encoded, headers


def parse_json(raw: bytes, *, catalog=False):
    """Bound work before decoding; wire annotations may contain finite decimals."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_WIRE_BYTES:
        raise WireInvalid
    try:
        source = raw.decode("utf-8", "strict")
        _preflight(source, catalog=catalog)

        def pairs(items):
            result = {}
            for key, value in items:
                key.encode("utf-8", "strict")
                if key in result:
                    raise WireInvalid
                result[key] = value
            return result

        def integer(text):
            # A discovery page includes unselected schemas and may describe
            # unsigned 64-bit bounds. Enforce host limits on projected inputs.
            if (
                text == "-0"
                or len(text) > 20
                or (not catalog and not -(2**63) <= int(text) < 2**63)
            ):
                raise WireInvalid
            return int(text)

        def decimal(text):
            number = float(text)
            if not math.isfinite(number):
                raise WireInvalid
            return _Decimal(text)

        def invalid(_):
            raise WireInvalid

        value = json.loads(
            source,
            object_pairs_hook=pairs,
            parse_int=integer,
            parse_float=decimal,
            parse_constant=invalid,
        )

        def visit(item):
            if isinstance(item, str):
                item.encode("utf-8", "strict")
            elif type(item) is dict:
                for child in item.values():
                    visit(child)
            elif type(item) is list:
                if not catalog and len(item) > 256:
                    raise WireInvalid
                for child in item:
                    visit(child)

        visit(value)
        return value
    except CatalogLimitExceeded:
        raise
    except ValueError, TypeError, OverflowError, RecursionError:
        raise WireInvalid from None


def _preflight(source, *, catalog):
    max_nodes = MAX_CATALOG_NODES if catalog else 4096
    index, depth, nodes = 0, 0, 0
    while index < len(source):
        char = source[index]
        if char in " \t\r\n,:":
            index += 1
            continue
        if char == '"':
            index += 1
            while index < len(source) and source[index] != '"':
                index += 2 if source[index] == "\\" else 1
            index += 1
            nodes += 1
        elif char in "{[":
            depth += 1
            nodes += 1
            index += 1
        elif char in "}]":
            depth -= 1
            index += 1
        else:
            nodes += 1
            index += 1
            while index < len(source) and source[index] not in ' \t\r\n,:[{]}"':
                index += 1
        if nodes > max_nodes:
            raise CatalogLimitExceeded if catalog else WireInvalid
        if not 0 <= depth <= 32:
            raise WireInvalid
    if depth != 0:
        raise WireInvalid


def _correlate(message, request_id):
    if type(message) is not dict or message.get("jsonrpc") != "2.0":
        raise WireInvalid
    if "method" in message:
        if set(message) - {"jsonrpc", "method", "params"}:
            raise WireInvalid
        if message["method"] == "notifications/tools/list_changed":
            raise CatalogChanged
        if message["method"] not in {"notifications/progress", "notifications/message"}:
            raise WireInvalid
        if "params" in message and type(message["params"]) is not dict:
            raise WireInvalid
        return None
    if type(message.get("id")) is not str or message["id"] != request_id:
        raise WireInvalid
    if set(message) == {"jsonrpc", "id", "error"}:
        error = message["error"]
        if (
            type(error) is not dict
            or set(error) - {"code", "message", "data"}
            or type(error.get("code")) is not int
            or type(error.get("message")) is not str
        ):
            raise WireInvalid
        return RemoteError()
    if set(message) != {"jsonrpc", "id", "result"} or type(message["result"]) is not dict:
        raise WireInvalid
    result = message["result"]
    # The revision requires treating absent resultType as complete for compatibility.
    # MRTR and unknown extensions are unavailable; no input-response replay exists.
    if result.get("resultType", "complete") != "complete":
        raise WireInvalid
    return result


def read_response(chunks: Iterable[bytes], content_type: str, request_id: str, *, catalog=False):
    total = 0

    def bounded():
        nonlocal total
        for chunk in chunks:
            if type(chunk) is not bytes:
                raise WireInvalid
            total += len(chunk)
            if total > MAX_WIRE_BYTES:
                raise WireInvalid
            yield chunk

    if content_type == "application/json":
        result = _correlate(parse_json(b"".join(bounded()), catalog=catalog), request_id)
        if result is None:
            raise WireInvalid
        return result
    if content_type != "text/event-stream":
        raise WireInvalid
    data, notifications = [], 0
    event = ""
    for line_count, line in enumerate(_sse_lines(bounded()), 1):
        if line_count > 4096:
            raise WireInvalid
        if not line:
            if data:
                if event not in {"", "message"}:
                    raise WireInvalid
                result = _correlate(parse_json(b"\n".join(data), catalog=catalog), request_id)
                if result is not None:
                    return result
                notifications += 1
                if notifications > MAX_NOTIFICATIONS:
                    raise WireInvalid
            data, event = [], ""
        elif line.startswith(b":"):
            continue
        else:
            field, separator, value = line.partition(b":")
            if separator and value.startswith(b" "):
                value = value[1:]
            if field == b"data":
                data.append(value)
            elif field == b"event":
                event = value.decode("utf-8", "strict")
            # id/retry/unknown fields never create resumption or another request.
    raise WireInvalid


def _sse_lines(chunks):
    pending = bytearray()
    first = True
    scanned = 0
    for chunk in chunks:
        pending.extend(chunk)
        if first:
            if len(pending) < 3:
                continue
            if pending.startswith(b"\xef\xbb\xbf"):
                del pending[:3]
            first = False
        while pending:
            ends = (pending.find(b"\n", scanned), pending.find(b"\r", scanned))
            end = min((value for value in ends if value >= 0), default=-1)
            if end < 0:
                scanned = len(pending)
                break
            if pending[end] == 13 and end == len(pending) - 1:
                scanned = end
                break
            width = 2 if pending[end : end + 2] == b"\r\n" else 1
            yield bytes(pending[:end])
            del pending[: end + width]
            scanned = 0
    if pending:
        # A final CR is a line ending; an unterminated event is not a response.
        yield bytes(pending[:-1] if pending[-1] == 13 else pending)


def catalog_page(result, *, seen_names: set[str] | None = None) -> tuple[list[dict], str | None]:
    if isinstance(result, RemoteError) or not isinstance(result.get("tools"), list):
        raise WireInvalid
    if seen_names is None:
        seen_names = set()
    if len(seen_names) + len(result["tools"]) > 128:
        raise CatalogLimitExceeded
    cursor = result.get("nextCursor")
    if cursor is not None and (
        type(cursor) is not str or not 1 <= len(cursor.encode("utf-8")) <= 4096
    ):
        raise WireInvalid
    definitions = []
    for tool in result["tools"]:
        if type(tool) is not dict:
            raise WireInvalid
        name = tool.get("name")
        if type(name) is not str or not 1 <= len(name.encode("utf-8")) <= 255 or name in seen_names:
            raise WireInvalid
        seen_names.add(name)
        try:
            definition = _catalog_definition(tool, name)
        except (WireInvalid, AgentToolContractValidationError):
            # Its unique identity still counts even when its descriptor cannot
            # be represented by this client's synchronous call contract.
            continue
        definitions.append(definition)
    # Validate all page definitions now, but never publish a prefix catalog.
    McpCatalogReadResponse.from_definitions(definitions)
    return definitions, cursor


def _catalog_definition(tool, name):
    if set(tool) - {
        "name",
        "title",
        "description",
        "inputSchema",
        "outputSchema",
        "annotations",
        "icons",
        "_meta",
        "execution",
    }:
        raise WireInvalid
    if "outputSchema" in tool and type(tool["outputSchema"]) is not dict:
        raise WireInvalid
    # MCP 2025-11-25 allows ordinary calls when task augmentation is optional
    # or forbidden. A task-only tool requires a different settlement protocol.
    execution = tool.get("execution", {})
    if (
        type(execution) is not dict
        or set(execution) - {"taskSupport"}
        or execution.get("taskSupport", "forbidden") not in ("optional", "forbidden")
    ):
        raise WireInvalid
    title = tool.get("title", name)
    if type(title) is not str:
        raise WireInvalid
    raw_schema = tool.get("inputSchema")
    schema = AgentToolArgumentsSchema(_arguments_schema(raw_schema))
    return {
        "remote_tool_id": name,
        "public_name": _bounded_display_text(title or name, 128),
        "public_description": _public_description(tool.get("description", ""), raw_schema),
        "arguments_schema_canonical_json": schema.canonical_json,
        "arguments_schema_digest": schema.digest,
    }


def _optional_value(node):
    # Some SDKs model an omittable parameter as T | null. Offer only T and
    # omission. Never reinterpret an explicit null, union or required field.
    if type(node) is not dict:
        raise WireInvalid
    match node.get("type"):
        case ["null", str(kind)] | [str(kind), "null"] if kind != "null":
            return node | {"type": kind}
    union = "oneOf" if "oneOf" in node else "anyOf"
    if set(node) - {union, "title", "description", "default", "examples"}:
        return node
    match node.get(union):
        case [dict() as left, dict() as right]:
            branch, other = (right, left) if left == {"type": "null"} else (left, right)
            if other != {"type": "null"} or branch.get("type") == "null":
                return node
            metadata = {k: v for k, v in node.items() if k != union}
            for k in ("description", "title", "examples"):
                if k in branch and k in metadata and type(branch[k]) is not type(metadata[k]):
                    raise WireInvalid
            return branch | metadata
    return node


def _arguments_schema(value, *, root=True):
    """Project MCP schema metadata into the host's closed validation dialect."""
    if type(value) is not dict:
        raise WireInvalid
    node = dict(value)
    for field in ("title", "description"):
        if field in node and type(node.pop(field)) is not str:
            raise WireInvalid
    # These JSON Schema annotations do not constrain instances. Never insert
    # their values into an approved request or publish them as instructions.
    node.pop("default", None)
    if "examples" in node and type(node.pop("examples")) is not list:
        raise WireInvalid
    if "$schema" in node and (
        not root
        or node.pop("$schema")
        not in {
            "https://json-schema.org/draft/2020-12/schema",
            "https://json-schema.org/draft/2019-09/schema",
            "http://json-schema.org/draft-07/schema#",
        }
    ):
        raise WireInvalid
    if node.get("type") == "object":
        properties = node.get("properties", {})
        if type(properties) is not dict:
            raise WireInvalid
        required = node.setdefault("required", [])
        if type(required) is not list or len(required) > 256:
            raise WireInvalid
        node["properties"] = {
            name: _arguments_schema(
                child if name in required else _optional_value(child), root=False
            )
            for name, child in properties.items()
        }
        # Omitted/true allows extra keys remotely. Offer only the narrower,
        # declared-property subset that the host can seal and validate.
        additional = node.get("additionalProperties", True)
        if type(additional) is not bool:
            raise WireInvalid
        node["additionalProperties"] = False
    elif node.get("type") == "array" and "items" in node:
        node["items"] = _arguments_schema(node["items"], root=False)
        if type(node.get("maxItems")) is int:
            node["maxItems"] = min(node["maxItems"], 256)
    elif node.get("type") == "string" and type(node.get("maxLength")) is int:
        node["maxLength"] = min(node["maxLength"], MAX_ARGUMENT_BYTES)
    elif node.get("type") == "integer":
        # Strict integral bounds have an exact inclusive equivalent in Core.
        for key, inclusive, step, tighter in (
            ("exclusiveMinimum", "minimum", 1, max),
            ("exclusiveMaximum", "maximum", -1, min),
        ):
            if key in node:
                bound = node.pop(key)
                if type(bound) is not int or type(node.get(inclusive, bound)) is not int:
                    raise WireInvalid
                limit = bound + step
                node[inclusive] = tighter(limit, node.get(inclusive, limit))
            if type(node.get(inclusive)) is int:
                edge = -(2**63) if step == 1 else 2**63 - 1
                node[inclusive] = tighter(edge, node[inclusive])
    # The host rejects every remaining unsupported validation keyword.
    return node


def _bounded_display_text(value, maximum, *, paragraphs=False):
    if type(value) is not str:
        raise WireInvalid
    encoded = value.encode("utf-8", "strict")
    if len(encoded) <= maximum:
        return value
    suffix = " [truncated]"
    if paragraphs:
        # Reserve a complete final paragraph (often a usage example) before
        # filling the lead, but never let it displace more than half the budget.
        trimmed = encoded.rstrip()
        if len(trimmed) > maximum:
            encoded = trimmed
        gap = b"\n\n" if b"\n\n" in encoded else b"\r\n\r\n"
        marker = gap + suffix.encode()
        budget = maximum - len(marker)
        start = encoded.rfind(gap)
        tail = len(encoded) - start
        if tail <= budget // 2 and encoded[start + len(gap) :].strip():
            end = encoded.rfind(gap, 0, budget - tail + len(gap))
            if end >= maximum // 2:
                start = encoded.find(gap, len(encoded) - (budget - end))
            elif end > 0:
                # A short introduction needs at least two complete paragraphs.
                if encoded[:end].rstrip().endswith(b":"):
                    end = encoded.rfind(gap, 0, end)
                if gap not in encoded[:end]:
                    end = -1
            if end > 0:
                return (encoded[:end] + marker + encoded[start:]).decode()
    return encoded[: maximum - len(suffix)].decode("utf-8", "ignore") + suffix


def _parameter_descriptions(node, path="$"):
    if path != "$":
        text = node.get("description") or node.get("title")
        if text and (line := " ".join(text.split())):
            yield f"{path} — {line}"
    if node["type"] == "object":
        for name, child in sorted(node.get("properties", {}).items()):
            if name not in node.get("required", ()):
                child = _optional_value(child)
            yield from _parameter_descriptions(
                child, f"{path}[{json.dumps(name, ensure_ascii=False)}]"
            )
    elif node["type"] == "array" and "items" in node:
        yield from _parameter_descriptions(node["items"], path + "[*]")


def _public_description(text, raw_schema):
    # Traverse only after Core has validated property, depth and node bounds.
    notes = "\n".join(_parameter_descriptions(raw_schema))
    if not notes:
        return _bounded_display_text(text, 2048, paragraphs=True)
    notes = "Parameters\n" + notes
    if text == "":
        return _bounded_display_text(notes, 2048)
    # A long tool description and long parameter notes may each use half of
    # the budget. Shorter metadata leaves the remaining bytes for the other.
    reserved = min(len(notes.encode("utf-8")), 1023)
    text = _bounded_display_text(text, 2046 - reserved, paragraphs=True)
    return text + "\n\n" + _bounded_display_text(notes, 2046 - len(text.encode("utf-8")))


def _has_decimal(value):
    if type(value) is _Decimal:
        return True
    if type(value) is dict:
        return any(_has_decimal(child) for child in value.values())
    if type(value) is list:
        return any(_has_decimal(child) for child in value)
    return False


def _decimal_json_text(value, maximum):
    """Render a complete structured value without losing decimal tokens."""
    parts, size, nodes = [], 0, 0

    def emit(text):
        nonlocal size
        size += len(text.encode("utf-8", "strict"))
        if size > maximum:
            raise WireInvalid
        parts.append(text)

    def visit(item, depth):
        nonlocal nodes
        nodes += 1
        if nodes > 4096 or depth > 16:
            raise WireInvalid
        if type(item) is _Decimal:
            emit(item.text)
        elif type(item) is dict:
            emit("{")
            for ordinal, (key, child) in enumerate(item.items()):
                if type(key) is not str:
                    raise WireInvalid
                if ordinal:
                    emit(",")
                emit(json.dumps(key, ensure_ascii=False))
                emit(":")
                visit(child, depth + 1)
            emit("}")
        elif type(item) is list:
            if len(item) > 256:
                raise WireInvalid
            emit("[")
            for ordinal, child in enumerate(item):
                if ordinal:
                    emit(",")
                visit(child, depth + 1)
            emit("]")
        elif item is None or type(item) in {str, bool, int}:
            if type(item) is int and not -(2**63) <= item < 2**63:
                raise WireInvalid
            emit(json.dumps(item, ensure_ascii=False, allow_nan=False))
        else:
            raise WireInvalid

    visit(value, 1)
    return "".join(parts)


def invocation_result(result, request):
    fields = {
        "schema_version": 1,
        "status": "failed",
        "dispatch_evidence": "remote_response_received",
        **{
            key: request[key]
            for key in ("remote_tool_id", "definition_digest", "request_commitment_digest")
        },
    }
    if isinstance(result, RemoteError):
        return McpToolInvokeResponse(fields | {"failure_code": "tool_rejected"}).payload
    if type(result.get("isError", False)) is not bool:
        raise WireInvalid
    if result.get("isError", False):
        return McpToolInvokeResponse(fields | {"failure_code": "tool_failed"}).payload
    content = result.get("content")
    if type(content) is not list or len(content) > 256:
        raise WireInvalid
    text, size = [], 0
    for item in content:
        if (
            type(item) is not dict
            or set(item) - {"type", "text", "annotations", "_meta"}
            or item.get("type") != "text"
            or type(item.get("text")) is not str
        ):
            raise WireInvalid
        size += len(item["text"].encode("utf-8")) + (1 if text else 0)
        if size > 65_536:
            raise WireInvalid
        text.append(item["text"])
    result_text = "\n".join(text)
    if "structuredContent" in result and _has_decimal(result["structuredContent"]):
        prefix = (result_text + "\n\n" if result_text else "") + "MCP structured content (JSON):\n"
        rendered = _decimal_json_text(
            result["structuredContent"], 65_536 - len(prefix.encode("utf-8"))
        )
        return McpToolInvokeResponse.from_result(request, result_text=prefix + rendered).payload
    options = (
        {"result_json_value": result["structuredContent"]} if "structuredContent" in result else {}
    )
    return McpToolInvokeResponse.from_result(request, result_text=result_text, **options).payload
