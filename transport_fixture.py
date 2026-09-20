"""Synthetic operation context and loopback transport for provider-owned tests."""

import json
import socket
import time
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

from branespace.plugin_api.contracts.agent_tools_v1 import (
    AgentToolArgumentsSchema,
    AgentToolRemoteEndpointProjection,
)
from branespace.plugin_api.contracts.mcp_catalog_read_v1 import McpCatalogReadResponse

DIGEST = "sha256:" + "1" * 64
TOKEN = "fictional-development-token"


def request():
    schema = AgentToolArgumentsSchema(
        {
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
            "additionalProperties": False,
        }
    )
    catalog = McpCatalogReadResponse.from_definitions(
        [
            {
                "remote_tool_id": "echo",
                "public_name": "Echo",
                "public_description": "",
                "arguments_schema_canonical_json": schema.canonical_json,
                "arguments_schema_digest": schema.digest,
            }
        ]
    ).payload
    definition = json.loads(catalog["catalog_canonical_json"])[0]
    return {
        "schema_version": 1,
        "observed_catalog_digest": catalog["observed_catalog_digest"],
        "remote_tool_id": definition["remote_tool_id"],
        "definition_digest": definition["definition_digest"],
        "arguments_schema_digest": schema.digest,
        "arguments_schema_canonical_json": schema.canonical_json,
        "arguments_canonical_json": '{"message":"hello"}',
        "request_commitment_digest": DIGEST,
    }


def projection(authentication="none"):
    return AgentToolRemoteEndpointProjection(
        {
            "schema_version": 1,
            "connection_type_id": "ai.branespace.fixture.mcp.connection",
            "connection_type_declaration_digest": DIGEST,
            "endpoint_field_projection_digest": DIGEST,
            "transport_class": "streamable_http",
            "authentication_class": authentication,
            "endpoint": "https://mcp.example/endpoint",
        }
    )


class Context:
    """Fixture consent/currentness only; no claim of production grant or vault joins."""

    def __init__(self, authentication="none", commitment=None):
        self.endpoint_projection = projection(authentication)
        self.schema = AgentToolArgumentsSchema.from_canonical_json(
            request()["arguments_schema_canonical_json"]
        )
        self.commitment = (
            request()["request_commitment_digest"] if commitment is None else commitment
        )
        self.calls, self.responses = [], []
        self.marked = False
        self.reject_marker = False
        self.reject_admission = False
        self.deadline_ns = time.monotonic_ns() + 60_000_000_000

    def require_arguments_schema(self):
        self.calls.append("schema")
        return self.schema

    def mark_dispatch_started(self, commitment):
        self.calls.append("mark")
        if self.marked or commitment != self.commitment:
            raise AssertionError("fixture marker mismatch")
        self.marked = True
        if self.reject_marker:
            raise RuntimeError("fixture marker readback unavailable")
        return self.deadline_ns

    def require_secret(self, name):
        assert self.marked and name == "bearer_token"
        assert self.endpoint_projection.payload["authentication_class"] == "static_bearer"
        self.calls.append("secret")
        return TOKEN

    def require_oauth_access_token(self):
        assert (
            self.marked
            and self.endpoint_projection.payload["authentication_class"] == "oauth_bearer"
        )
        self.calls.append("oauth")
        return TOKEN

    def admit_bearer_response(self, raw):
        assert self.marked and type(raw) is bytes
        self.calls.append("admit")
        if self.reject_admission or TOKEN.encode() in raw:
            raise RuntimeError("fixture response admission refused")
        self.responses.append(raw)
        return object()


def public_dns(host, port, family=socket.AF_UNSPEC, kind=socket.SOCK_STREAM):
    return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("8.8.8.8", port))]


@contextmanager
def fault_server(http, behavior):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, dict(self.headers), body))
            status, content_type, content, extra = behavior(body, self.headers)
            if status is None:
                self.close_connection = True
                return
            if isinstance(content, dict):
                content = json.dumps(content, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            for key, value in extra:
                self.send_header(key, value)
            self.end_headers()
            # Deliberate timeout/size-limit fixtures close their client early.
            with suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(content)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()

    def connect(endpoint, budget):
        # This replacement exists only in tests. No production setting can select it.
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(budget.remaining())
        connection.connect(server.server_address)
        return connection

    try:
        with (
            patch.object(http, "_open_connection", connect),
            patch.object(http.socket, "getaddrinfo", public_dns),
        ):
            yield requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)


def reply(body, result):
    return 200, "application/json", {"jsonrpc": "2.0", "id": body["id"], "result": result}, []


def tool(name="echo"):
    return {
        "name": name,
        "title": "Echo",
        "description": "A synthetic fixture tool.",
        "inputSchema": json.loads(request()["arguments_schema_canonical_json"]),
        "annotations": {"readOnlyHint": True},
        "icons": [{"src": "https://never-fetched.invalid/icon"}],
    }
