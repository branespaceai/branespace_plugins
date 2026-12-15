from __future__ import annotations

import json
import time
import unittest
from contextlib import contextmanager
from threading import Event
from unittest.mock import patch

import branespace_mcp_gateway as gateway
import branespace_mcp_http as http
import branespace_mcp_wire as wire
from transport_fixture import (
    TOKEN,
    Context,
    fault_server,
    reply,
    request,
    tool,
)

from branespace.plugin_api.contracts.agent_tools_v1 import (
    AgentToolArgumentsSchema,
    AgentToolContractValidationError,
)
from branespace.plugin_api.contracts.mcp_catalog_read_v1 import (
    McpCatalogReadRequest,
    McpCatalogReadResponse,
)
from branespace.plugin_api.contracts.mcp_tool_invoke_v1 import (
    McpToolInvokeResponse,
    validate_mcp_tool_invoke_response_for_request,
)


class McpGatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.handlers = {"mcp.tool.invoke": gateway.invoke, "mcp.catalog.read": gateway.read_catalog}
        cls.http, cls.wire = http, wire

    def test_oauth_catalog_keeps_compatible_tools_after_reading_every_page(self):
        unsupported = tool("feedback") | {"inputSchema": {
            "type": "object", "properties": {"other_type": {"type": "string", "pattern": "^abc$"}},
        }}

        def mixed(body, _headers):
            if "cursor" in body["params"]:
                extension = tool("custom") | {"inputSchema": {
                    "type": "object", "additionalProperties": {"type": "string"},
                }}
                return reply(body, {"tools": [extension, tool("search")]})
            return reply(body, {"tools": [tool("docs"), unsupported], "nextCursor": "next"})

        with fault_server(self.http, mixed) as seen:
            ctx = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
            result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, ctx)
        self.assertEqual(result["status"], "succeeded")
        definitions = json.loads(result["catalog_canonical_json"])
        self.assertEqual([d["remote_tool_id"] for d in definitions], ["docs", "search"])
        self.assertEqual([row[2]["method"] for row in seen], ["tools/list", "tools/list"])
        self.assertEqual(ctx.calls, ["mark", "oauth", "admit"])
        self.assertIn(b"other_type", ctx.responses[0])
        self.assertNotIn("other_type", result["catalog_canonical_json"])

        for last_page, code in (
            ([tool("feedback")], "catalog_invalid"),
            ([{"name": str(i), "inputSchema": {"type": "object"}} for i in range(127)], "catalog_limit_exceeded"),
        ):
            def invalid(body, headers, last_page=last_page):
                return reply(body, {"tools": last_page}) if "cursor" in body["params"] else mixed(body, headers)

            with self.subTest(code=code), fault_server(self.http, invalid):
                ctx = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
                result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, ctx)
                self.assertEqual(result, {"schema_version": 1, "status": "failed", "failure_code": code})
                self.assertEqual(ctx.calls, ["mark", "oauth", "admit"])

    def test_catalog_classifies_server_refusals_without_retrying_or_returning_remote_text(self):
        cases = ((401, "authorization_required"), (403, "authorization_required"), (503, "provider_unavailable"))
        for status, code in cases:
            with self.subTest(status=status), fault_server(
                self.http, lambda *_, status=status: (status, "text/plain", b"private service detail", []),
            ) as seen:
                ctx = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
                result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, ctx)
                self.assertEqual(result, {"schema_version": 1, "status": "failed", "failure_code": code})
                self.assertEqual(len(seen), 1)
                self.assertEqual(ctx.calls, ["mark", "oauth", "admit"])

    def test_catalog_projects_standard_mcp_metadata_into_bounded_host_definitions(self):
        remote = tool() | {
            "description": "é" * 1100,
            "inputSchema": {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Text", "minLength": 2},
                },
                "required": ["message"],
            },
            "outputSchema": {"type": "object", "properties": {"answer": {"type": "number"}}},
        }
        with fault_server(self.http, lambda body, _: reply(body, {"tools": [remote]})):
            context = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
            result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, context)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(context.calls, ["mark", "oauth", "admit"])
        definition = json.loads(result["catalog_canonical_json"])[0]
        schema = AgentToolArgumentsSchema.from_canonical_json(
            definition["arguments_schema_canonical_json"]
        )
        expected = AgentToolArgumentsSchema(
            {
                "type": "object",
                "properties": {"message": {"type": "string", "minLength": 2}},
                "required": ["message"],
                "additionalProperties": False,
            }
        )
        self.assertEqual(schema.canonical_json, expected.canonical_json)
        self.assertEqual(definition["arguments_schema_digest"], expected.digest)
        self.assertLessEqual(len(definition["public_description"].encode()), 2048)
        self.assertIn(" [truncated]", definition["public_description"])
        self.assertIn('$["message"] — Text', definition["public_description"])
        # Output metadata neither widens the contract nor enters its identity.
        projected, _ = self.wire.catalog_page({"tools": [remote | {"outputSchema": {}}]})
        self.assertEqual(projected[0]["arguments_schema_digest"], expected.digest)
        self.assertNotIn("outputSchema", definition)
        self.assertNotIn("result_schema_digest", definition)

    def test_long_descriptions_keep_complete_examples_and_parameter_notes(self):
        prefix = "Overview\n\n" + "é" * 650
        tail = "Example\n\nrun(sample)"
        note = '$["message"] — Text'
        remote = tool("example") | {"description": prefix + "\n\n" + "x" * 900 + "\n\n" + tail}
        remote["inputSchema"]["properties"]["message"]["description"] = "Text"
        definitions, _ = self.wire.catalog_page({"tools": [remote]})
        description = definitions[0]["public_description"]
        self.assertEqual(description, f"{prefix}\n\n [truncated]\n\n{tail}\n\nParameters\n{note}")
        self.assertLessEqual(len(description.encode()), 2048)
        # A greedy lead would have consumed the space needed by the last example.
        lead, sample = "Overview\n\nUsage", "é" * 420
        value = lead + "\n\nTypes:\n\n" + "x" * 1400 + "\n\n" + sample + "\n\n"
        self.assertEqual(
            self.wire._bounded_display_text(value, 2048, paragraphs=True),
            lead + "\n\n [truncated]\n\n" + sample,
        )
        # No complete trailing paragraph fits. Keep the existing prefix.
        long = prefix + "\n\n" + "x" * 2048
        self.assertEqual(
            self.wire._public_description(long, {"type": "object"}),
            self.wire._bounded_display_text(long, 2048),
        )

    def test_large_output_metadata_has_a_separate_bounded_catalog_budget(self):
        def page(count):
            output = {"properties": {f"p{i}": {"type": "string"} for i in range(count)}}
            excluded = tool("diagram") | {
                "inputSchema": {"type": "object", "properties": {"id": {"type": "string", "pattern": "^a"}}},
                "outputSchema": output,
            }
            return {"tools": [excluded, tool("docs")]}

        for count, failure in ((1500, None), (17000, "catalog_limit_exceeded")):
            with self.subTest(count=count), fault_server(
                self.http, lambda body, _, count=count: reply(body, page(count))
            ) as seen:
                context = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
                result = gateway.read_catalog({"schema_version": 1}, context)
                self.assertEqual([row[2]["method"] for row in seen], ["tools/list"])
                self.assertEqual(context.calls, ["mark", "oauth", "admit"])
                if failure:
                    self.assertEqual(result["failure_code"], failure)
                else:
                    definitions = json.loads(result["catalog_canonical_json"])
                    self.assertEqual([d["remote_tool_id"] for d in definitions], ["docs"])

        message = json.dumps({"jsonrpc": "2.0", "id": "test", "result": page(1500)}).encode()
        frame = [b"data: " + message + b"\n\n"]
        with self.assertRaises(wire.WireInvalid):
            wire.read_response(frame, "text/event-stream", "test")
        self.assertEqual(wire.read_response(frame, "text/event-stream", "test", catalog=True), page(1500))

    def test_compatible_catalog_members_survive_local_descriptor_limits(self):
        schema = {"type": "object", "properties": {"value": {"type": "string"}}}
        members = [
            tool("unknown-feature") | {"futureProtocolFeature": True},
            tool("task-only") | {"execution": {"taskSupport": "required"}},
            tool("unknown-mode") | {"execution": {"taskSupport": "future"}},
            tool("needs-header")
            | {
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "value": {"type": "string", "x-mcp-header": "Region"},
                    },
                }
            },
            tool("bad-output") | {"outputSchema": "not a schema"},
            tool("long-title") | {"title": "é" * 100, "inputSchema": schema},
            tool("ordinary") | {"execution": {"taskSupport": "forbidden"}},
            tool("optional") | {"execution": {"taskSupport": "optional"}},
        ]

        def catalog(body, _headers):
            if "cursor" in body["params"]:
                return reply(body, {"tools": members[4:]})
            return reply(body, {"tools": members[:4], "nextCursor": "next"})

        with fault_server(self.http, catalog) as seen:
            ctx = Context("oauth_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
            result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, ctx)
        self.assertEqual(result["status"], "succeeded")
        definitions = json.loads(result["catalog_canonical_json"])
        self.assertEqual(
            [d["remote_tool_id"] for d in definitions], ["long-title", "optional", "ordinary"]
        )
        self.assertLessEqual(len(definitions[0]["public_name"].encode()), 128)
        self.assertTrue(definitions[0]["public_name"].endswith(" [truncated]"))
        self.assertEqual([r[2]["method"] for r in seen], ["tools/list", "tools/list"])
        self.assertEqual(ctx.calls, ["mark", "oauth", "admit"])
        with self.assertRaises(self.wire.WireInvalid):
            self.wire.catalog_page({"tools": [members[0], tool("unknown-feature")]})

    def test_parameter_docs_are_bounded_metadata_and_defaults_never_fill_arguments(self):
        remote = tool("document") | {
            "inputSchema": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "description": "Rows to inspect",
                        "items": {
                            "type": "object",
                            "properties": {
                                "a.b": {
                                    "type": "integer",
                                    "minimum": 3,
                                    "description": "Count of entries",
                                    "default": 8,
                                    "examples": [5, 9],
                                }
                            },
                        },
                    },
                    "query": {"type": "string", "title": "Search terms", "maxLength": 3},
                },
            }
        }
        (definition,) = self.wire.catalog_page({"tools": [remote]})[0]
        schema = json.loads(definition["arguments_schema_canonical_json"])
        doc = definition["public_description"]
        self.assertIn('$["items"][*]["a.b"] — Count of entries', doc)
        self.assertIn('$["query"] — Search terms', doc)
        self.assertLessEqual(len(doc.encode()), 2048)
        self.assertEqual(schema["required"], [])
        self.assertEqual(schema["properties"]["items"]["items"]["properties"]["a.b"]["minimum"], 3)
        self.assertEqual(schema["properties"]["query"]["maxLength"], 3)
        for marker in ("description", "examples", "default", "Count of entries"):
            self.assertNotIn(marker, definition["arguments_schema_canonical_json"])
        catalog = McpCatalogReadResponse.from_definitions([definition]).payload
        sealed = json.loads(catalog["catalog_canonical_json"])[0]
        payload = request() | {
            "observed_catalog_digest": catalog["observed_catalog_digest"],
            "remote_tool_id": sealed["remote_tool_id"],
            "definition_digest": sealed["definition_digest"],
            "arguments_schema_canonical_json": sealed["arguments_schema_canonical_json"],
            "arguments_schema_digest": sealed["arguments_schema_digest"],
            "arguments_canonical_json": "{}",
        }
        with fault_server(self.http, lambda body, _: reply(body, {"content": []})) as seen:
            ctx = Context("oauth_bearer")
            ctx.schema = AgentToolArgumentsSchema.from_canonical_json(
                sealed["arguments_schema_canonical_json"]
            )
            result = self.handlers["mcp.tool.invoke"](payload, ctx)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(seen[0][2]["params"]["arguments"], {})

    def test_schema_projection_preserves_nested_constraints_and_closes_objects(self):
        remote = tool() | {
            "inputSchema": {
                "type": "object",
                "additionalProperties": True,
                "properties": {
                    "rows": {
                        "type": "array",
                        "title": "Rows",
                        "maxItems": 3,
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "title": "Name", "enum": ["a", "b"]},
                            },
                        },
                    },
                },
            }
        }
        definitions, _ = self.wire.catalog_page({"tools": [remote]})
        schema = json.loads(definitions[0]["arguments_schema_canonical_json"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], [])
        rows = schema["properties"]["rows"]
        self.assertEqual(rows["maxItems"], 3)
        self.assertIs(rows["items"]["additionalProperties"], False)
        self.assertEqual(rows["items"]["properties"]["name"]["enum"], ["a", "b"])

    def test_exclusive_integer_bounds_project_exactly_or_exclude_only_that_tool(self):
        def descriptor(name, **bounds):
            count = {"type": "integer", **bounds}
            schema = {"type": "object", "properties": {"count": count}}
            return tool(name) | {"inputSchema": schema}

        declared = [
            descriptor("page", exclusiveMinimum=0, maximum=100, default=20),
            descriptor("both", minimum=3, exclusiveMinimum=1, maximum=6, exclusiveMaximum=5),
            descriptor("unsigned", minimum=0, maximum=2**64 - 1),
            descriptor("wide-enum", enum=list(range(300))),
            descriptor("empty", exclusiveMinimum=0, exclusiveMaximum=1),
            descriptor("boolean", exclusiveMinimum=True),
            descriptor("out-of-range", exclusiveMinimum=2**63 - 1),
            descriptor("invalid", minimum=None, exclusiveMinimum=0),
            descriptor("fractional", exclusiveMinimum=0.5),
        ]
        for value in (2**64 - 1, list(range(257))):
            with self.assertRaises(self.wire.WireInvalid):
                self.wire.parse_json(json.dumps(value).encode())
        page = self.wire.parse_json(json.dumps({"tools": declared}).encode(), catalog=True)
        members, _ = self.wire.catalog_page(page)
        self.assertEqual([x["remote_tool_id"] for x in members], ["page", "both", "unsigned"])
        for member, limits in zip(members, ((1, 100), (3, 4), (0, 2**63 - 1)), strict=True):
            count = json.loads(member["arguments_schema_canonical_json"])["properties"]["count"]
            self.assertEqual(count, {"type": "integer", "minimum": limits[0], "maximum": limits[1]})

    def test_optional_nullable_and_wide_limits_stay_within_the_declared_subset(self):
        text = {"type": "string", "maxLength": 100000}
        note = {
            "anyOf": [text, {"type": "null"}],
            "description": "Optional note",
            "default": None,
            "examples": ["short"],
        }
        props = {"note": note, "tags": {"type": ["array", "null"], "maxItems": 500, "items": text}}
        schema = {"type": "object", "properties": props}
        remote = tool("limited") | {"inputSchema": schema}
        (definition,) = self.wire.catalog_page({"tools": [remote]})[0]
        alternate = dict(note)
        alternate["oneOf"] = alternate.pop("anyOf")[::-1]
        other = remote | {"inputSchema": schema | {"properties": props | {"note": alternate}}}
        self.assertEqual(self.wire.catalog_page({"tools": [other]})[0], [definition])
        self.assertIn('$["note"] — Optional note', definition["public_description"])
        args = AgentToolArgumentsSchema.from_canonical_json(
            definition["arguments_schema_canonical_json"]
        )
        args.validate_arguments({})
        args.validate_arguments({"note": "short", "tags": ["ok"]})
        for invalid in ({"note": None}, {"tags": ["x"] * 257}):
            with self.assertRaises(AgentToolContractValidationError):
                args.validate_arguments(invalid)
        for other in (
            schema | {"properties": {"note": note | {"oneOf": [text]}}},
            schema | {"required": ["note"]},
            schema | {"properties": {"note": note | {"pattern": "^x"}}},
            schema | {"properties": {"note": {"anyOf": [text, {"type": "boolean"}]}}},
        ):
            self.assertEqual(
                self.wire.catalog_page({"tools": [remote | {"inputSchema": other}]})[0], []
            )

    def test_static_and_oauth_fixture_bearers_follow_marker_and_exact_raw_admission(self):
        for authentication, accessor in (("static_bearer", "secret"), ("oauth_bearer", "oauth")):
            with (
                self.subTest(authentication=authentication),
                fault_server(
                    self.http,
                    lambda body, _: reply(body, {"content": [{"type": "text", "text": "ok"}]}),
                ) as seen,
            ):
                context = Context(authentication)
                result = self.handlers["mcp.tool.invoke"](request(), context)
                self.assertEqual(result["status"], "succeeded")
                self.assertEqual(context.calls, ["schema", "mark", accessor, "admit"])
                self.assertEqual(seen[0][1]["Authorization"], "Bearer " + TOKEN)
                self.assertIn(b"HTTP/1.1 200", context.responses[0])
                self.assertNotIn(TOKEN, repr(result))

    def test_opaque_oauth_token_reaches_the_server_unchanged(self):
        opaque = "fixture-user:fixture-grant:fixture-secret"
        with (
            patch("transport_fixture.TOKEN", opaque),
            fault_server(
                self.http,
                lambda body, _: reply(body, {"content": [{"type": "text", "text": "ok"}]}),
            ) as seen,
        ):
            context = Context("oauth_bearer")
            result = self.handlers["mcp.tool.invoke"](request(), context)
            self.assertEqual(result["status"], "succeeded")
            self.assertEqual(seen[0][1]["Authorization"], "Bearer " + opaque)
            self.assertEqual(context.calls, ["schema", "mark", "oauth", "admit"])
            self.assertNotIn(opaque, repr(result))

    def test_response_admission_refusal_never_releases_catalog_or_tool_results(self):
        with fault_server(
            self.http,
            lambda body, _: reply(
                body, {"tools": [tool()], "content": [{"type": "text", "text": TOKEN}]}
            ),
        ) as seen:
            context = Context("static_bearer")
            with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
                self.handlers["mcp.tool.invoke"](request(), context)
            context = Context("static_bearer", McpCatalogReadRequest({"schema_version": 1}).digest)
            result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, context)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(set(result), {"schema_version", "status", "failure_code"})
            self.assertEqual(len(seen), 2)

    def test_streamed_progress_is_discarded_and_one_correlated_result_is_released(self):
        def behavior(body, _):
            notification = {
                "jsonrpc": "2.0",
                "method": "notifications/progress",
                "params": {"progress": 0.5, "message": "discard me"},
            }
            final = {
                "jsonrpc": "2.0",
                "id": body["id"],
                "result": {"content": [{"type": "text", "text": "streamed"}]},
            }
            data = (
                b": comment\r\n\r\n"
                + b"data: "
                + json.dumps(notification).encode()
                + b"\r\n\r\n"
                + b"event: message\ndata: "
                + json.dumps(final).encode()
                + b"\n\n"
            )
            return 200, "text/event-stream", data, []

        with fault_server(self.http, behavior) as seen:
            result = self.handlers["mcp.tool.invoke"](request(), Context())
            self.assertEqual(result["result_text"], "streamed")
            self.assertNotIn("discard me", repr(result))
            self.assertEqual(len(seen), 1)

    def test_post_dispatch_faults_never_retry_or_claim_no_effect(self):
        cases = {
            "redirect": lambda body, _: (
                307,
                "application/json",
                b"{}",
                [("Location", "https://elsewhere.invalid/mcp")],
            ),
            "unauthorized": lambda body, _: (401, "application/json", b"{}", []),
            "disconnect": lambda body, _: (None, "", b"", []),
            "malformed": lambda body, _: (200, "application/json", b'{"jsonrpc":', []),
            "duplicate": lambda body, _: (
                200,
                "application/json",
                b'{"jsonrpc":"2.0","jsonrpc":"2.0"}',
                [],
            ),
            "wrong_id": lambda body, _: reply(body | {"id": "another"}, {"content": []}),
            "input_required": lambda body, _: reply(
                body, {"resultType": "input_required", "inputRequests": {}}
            ),
            "image": lambda body, _: reply(
                body,
                {
                    "content": [
                        {"type": "text", "text": "no prefix"},
                        {"type": "image", "data": "AA==", "mimeType": "image/png"},
                    ]
                },
            ),
            "nonfinite": lambda body, _: reply(body, {"content": [], "structuredContent": 1e309}),
            "oversized_result": lambda body, _: reply(
                body, {"content": [{"type": "text", "text": "x" * 65_537}]}
            ),
            "oversized_wire": lambda body, _: (200, "application/json", b"x" * 1_048_577, []),
            "list_changed": lambda body, _: (
                200,
                "text/event-stream",
                b'data: {"jsonrpc":"2.0","method":"notifications/tools/list_changed"}\n\n',
                [],
            ),
            "server_request": lambda body, _: (
                200,
                "text/event-stream",
                b'data: {"jsonrpc":"2.0","id":"server-call","method":"sampling/createMessage"}\n\n',
                [],
            ),
        }
        for name, behavior in cases.items():
            with self.subTest(fault=name), fault_server(self.http, behavior) as seen:
                context = Context("static_bearer")
                with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
                    self.handlers["mcp.tool.invoke"](request(), context)
                self.assertEqual(len(seen), 1)
                self.assertEqual(context.calls.count("mark"), 1)
                self.assertEqual(context.calls.count("secret"), 1)

    def test_correlated_remote_errors_are_metadata_only_response_evidence(self):
        def protocol_error(body, _):
            return (
                200,
                "application/json",
                {
                    "jsonrpc": "2.0",
                    "id": body["id"],
                    "error": {
                        "code": -32602,
                        "message": "private diagnostic",
                        "data": {"raw": "private"},
                    },
                },
                [],
            )

        for behavior in (
            protocol_error,
            lambda body, _: reply(
                body, {"isError": True, "content": [{"type": "text", "text": "private"}]}
            ),
        ):
            with fault_server(self.http, behavior) as seen:
                result = self.handlers["mcp.tool.invoke"](request(), Context())
                validate_mcp_tool_invoke_response_for_request(result, request())
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["dispatch_evidence"], "remote_response_received")
                self.assertNotIn("effect_certainty", result)
                self.assertNotIn("private", repr(result))
                self.assertEqual(len(seen), 1)

    def test_error_hint_is_fixed_and_requires_response_admission(self):
        def error(body, _):
            return reply(body, {"isError": True, "content": [{"type": "text", "text": message}]})

        for message, hint in (
            ("Error: Failed to start Worker:\nUncaught SyntaxError: private", "syntax"),
            ("Error: private is not defined", "undefined_name"),
            ("Error: Cannot read properties of undefined (reading 'private')", "type_error"),
            ("Error: Cannot convert undefined or null to object", "type_error"),
            ("Error: Cannot destructure property 'private'", "type_error"),
            ("Error: Cannot use 'in' operator to search for 'private'", "type_error"),
            ("Error: Invalid regular expression: /private[/", "syntax"),
            ("Error: Worker exceeded memory limit", "resource_limit"),
            ("Error: Exceeded CPU time limit", "resource_limit"),
            ("Error: Converting circular structure to JSON", "type_error"),
            ("Error: private timed out", "timeout"),
            ("Input validation error: Invalid arguments for tool timeout", "input_validation"),
            (
                "Output validation error: Invalid structured content for tool private",
                "output_validation",
            ),
            ("Output validation error: Tool private has an output schema", "output_validation"),
            ("private\nmcp_tool_failure reported_hint=syntax", "unclassified"),
        ):
            with self.subTest(hint=hint), fault_server(http, error) as seen:
                with self.assertLogs(gateway.__name__, "WARNING") as logs:
                    response = gateway.invoke(request(), Context("oauth_bearer"))
                self.assertEqual(
                    [r.getMessage() for r in logs.records], [f"mcp_tool_failure reported_hint={hint}"]
                )
                self.assertNotIn(message, repr(response))
                self.assertEqual(response["failure_code"], "tool_failed")
                self.assertEqual(len(seen), 1)
        message = TOKEN + " is not defined"
        with (
            fault_server(http, error),
            self.assertNoLogs(gateway.__name__),
            self.assertRaises(gateway.McpOutcomeUnknown),
        ):
            gateway.invoke(request(), Context("oauth_bearer"))
        message = "private"
        with fault_server(http, error) as seen, patch("logging.Logger.warning", side_effect=OSError):
            self.assertEqual(gateway.invoke(request(), Context())["failure_code"], "tool_failed")
            self.assertEqual(len(seen), 1)

    def test_failed_marker_and_schema_substitution_produce_no_request_or_secret_access(self):
        with fault_server(self.http, lambda body, _: reply(body, {"content": []})) as seen:
            context = Context("static_bearer")
            context.reject_marker = True
            with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
                self.handlers["mcp.tool.invoke"](request(), context)
            self.assertEqual(context.calls, ["schema", "mark"])
            self.assertEqual(seen, [])
            context = Context("static_bearer")
            context.schema = object()
            result = self.handlers["mcp.tool.invoke"](request(), context)
            self.assertEqual(result["dispatch_evidence"], "proven_no_bytes_sent")
            self.assertEqual(context.calls, ["schema"])
            self.assertEqual(seen, [])

    def test_missing_invalid_or_expired_marker_acknowledgements_release_nothing(self):
        with fault_server(self.http, lambda body, _: reply(body, {"content": []})) as seen:
            for deadline in (
                None,
                True,
                float(time.monotonic_ns()),
                0,
                time.monotonic_ns() - 1,
                2**63,
            ):
                for authentication in ("none", "static_bearer", "oauth_bearer"):
                    with self.subTest(deadline=deadline, authentication=authentication):
                        context = Context(authentication)
                        context.deadline_ns = deadline
                        with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
                            self.handlers["mcp.tool.invoke"](request(), context)
                        self.assertEqual(context.calls, ["schema", "mark"])
                        self.assertEqual(seen, [])

    def test_short_host_deadline_bounds_the_request_and_every_catalog_page(self):
        for catalog in (False, True):
            started, release = Event(), Event()

            def behavior(body, _, *, catalog=catalog, started=started, release=release):
                if catalog and "cursor" not in body["params"]:
                    return reply(body, {"tools": [tool("a")], "nextCursor": "next"})
                started.set()
                release.wait(timeout=1)
                return reply(
                    body, {"tools": [tool("b")], "content": [{"type": "text", "text": "too late"}]}
                )

            with self.subTest(catalog=catalog), fault_server(self.http, behavior) as seen:
                commitment = (
                    McpCatalogReadRequest({"schema_version": 1}).digest
                    if catalog
                    else request()["request_commitment_digest"]
                )
                context = Context("static_bearer", commitment)
                context.deadline_ns = time.monotonic_ns() + 200_000_000
                try:
                    if catalog:
                        result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, context)
                        self.assertEqual(result["status"], "failed")
                        self.assertEqual(set(result), {"schema_version", "status", "failure_code"})
                    else:
                        with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
                            self.handlers["mcp.tool.invoke"](request(), context)
                    self.assertTrue(started.is_set())
                    self.assertEqual(len(seen), 2 if catalog else 1)
                    self.assertEqual(context.calls.count("mark"), 1)
                    self.assertEqual(context.calls.count("secret"), 1)
                    self.assertNotIn("admit", context.calls)
                finally:
                    release.set()

    def test_pagination_and_schema_faults_publish_no_catalog_prefix(self):
        cases = {
            "duplicate": lambda body, _: reply(body, {"tools": [tool(), tool()]}),
            "repeated_cursor": lambda body, _: reply(
                body, {"tools": [tool()], "nextCursor": "repeat"}
            ),
            "unclosed_pages": lambda body, _: reply(body, {"tools": [], "nextCursor": body["id"]}),
            "too_many_tools": lambda body, _: reply(
                body, {"tools": [tool(str(i)) for i in range(129)]}
            ),
            "unsupported_schema": lambda body, _: reply(
                body,
                {
                    "tools": [
                        tool()
                        | {
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "value": {
                                        "type": "string",
                                        "description": "Text",
                                        "pattern": "^x",
                                    },
                                },
                            }
                        }
                    ]
                },
            ),
            "header_extension": lambda body, _: reply(
                body,
                {
                    "tools": [
                        tool()
                        | {
                            "inputSchema": json.loads(request()["arguments_schema_canonical_json"])
                            | {"x-mcp-header": "Uncommitted"}
                        }
                    ]
                },
            ),
            "malformed_output_schema": lambda body, _: reply(
                body, {"tools": [tool() | {"outputSchema": False}]}
            ),
            "unknown_schema_dialect": lambda body, _: reply(
                body,
                {
                    "tools": [
                        tool()
                        | {
                            "inputSchema": {
                                "type": "object",
                                "$schema": "https://example.invalid/schema",
                            }
                        }
                    ]
                },
            ),
            "schema_valued_additional_properties": lambda body, _: reply(
                body,
                {
                    "tools": [
                        tool()
                        | {
                            "inputSchema": {
                                "type": "object",
                                "additionalProperties": {"type": "string"},
                            }
                        }
                    ]
                },
            ),
            "malformed_annotation": lambda body, _: reply(
                body, {"tools": [tool() | {"inputSchema": {"type": "object", "title": 3}}]}
            ),
        }
        for name, behavior in cases.items():
            with self.subTest(fault=name), fault_server(self.http, behavior) as seen:
                context = Context(
                    "static_bearer", McpCatalogReadRequest({"schema_version": 1}).digest
                )
                result = self.handlers["mcp.catalog.read"]({"schema_version": 1}, context)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(set(result), {"schema_version", "status", "failure_code"})
                self.assertLessEqual(len(seen), 16)
                self.assertEqual(context.calls.count("mark"), 1)
                self.assertEqual(context.calls.count("secret"), 1)
                # Rejected metadata still needs a raw reflection scan. This
                # handle grants no normalized catalog custody or publication.
                self.assertEqual(context.calls.count("admit"), 1)
                self.assertEqual(len(context.responses), 1)

    @contextmanager
    def _structured_response(
        self, raw_value, *, text="Synthetic text", transport="application/json"
    ):
        """Actual provider handler/parser, with no sockets or production authority."""
        context, posts = Context("oauth_bearer"), []

        @contextmanager
        def post(endpoint, body, headers, budget, before_connect, *, observed_raw):
            before_connect()
            sent = json.loads(body)
            self.assertEqual(sent["method"], "tools/call")
            posts.append(sent["method"])
            content = json.dumps([{"type": "text", "text": text}], ensure_ascii=False)
            result = '{"content":' + content + ',"structuredContent":' + raw_value + "}"
            raw = (
                '{"jsonrpc":"2.0","id":' + json.dumps(sent["id"]) + ',"result":' + result + "}"
            ).encode()
            if transport == "text/event-stream":
                raw = b"event: message\ndata: " + raw + b"\n\n"
            observed_raw.extend(raw)

            class Response:
                status = 200
                content_type = transport

                def body(self):
                    for offset in range(0, len(raw), 17):
                        yield raw[offset : offset + 17]

            yield Response()

        with (
            patch.object(self.http, "prepare_endpoint", return_value=object()),
            patch.object(self.http, "post", post),
        ):
            yield context, posts
        self.assertEqual(posts, ["tools/call"])
        self.assertEqual(context.calls, ["schema", "mark", "oauth", "admit"])

    def test_decimal_structured_results_preserve_exact_tokens_in_json_and_sse(self):
        values = (
            '{"results":[{"similarity":1.234567890123456789,"exponent":1E+02,"zero":-0.0,"tiny":1e-9999,"literal":"1.2"}]}',
            '[0.875,{"score":1.2500},"quoted \\"value\\"",true,null]',
            "-0.0",
            "1.5",
        )
        for transport in ("application/json", "text/event-stream"):
            for raw_value in values:
                with (
                    self.subTest(transport=transport, value=raw_value),
                    self._structured_response(raw_value, transport=transport) as (context, _),
                ):
                    result = self.handlers["mcp.tool.invoke"](request(), context)
                    self.assertEqual(result["status"], "succeeded")
                    self.assertEqual(
                        result["result_text"],
                        "Synthetic text\n\nMCP structured content (JSON):\n" + raw_value,
                    )
                    self.assertNotIn("result_canonical_json", result)
                    validate_mcp_tool_invoke_response_for_request(result, request())

    def test_canonical_structured_results_keep_existing_bytes_for_all_json_roots(self):
        for value in ({"z": "\n\x00é", "a": 1}, [1, True, None, "text"], "text", 1, True, None):
            with (
                self.subTest(value=value),
                self._structured_response(json.dumps(value, ensure_ascii=False)) as (context, _),
            ):
                result = self.handlers["mcp.tool.invoke"](request(), context)
                expected = McpToolInvokeResponse.from_result(
                    request(), result_text="Synthetic text", result_json_value=value
                ).payload
                self.assertEqual(result, expected)

    def test_decimal_text_keeps_structured_limits_and_rejects_invalid_wire_values(self):
        valid_depth = "[" * 15 + "0.5" + "]" * 15
        with self._structured_response(valid_depth) as (context, _):
            result = self.handlers["mcp.tool.invoke"](request(), context)
        self.assertTrue(result["result_text"].endswith(valid_depth))
        invalid_values = (
            '{"n":1e309}',
            '{"n":NaN}',
            '{"n":Infinity}',
            '{"n":-Infinity}',
            '{"n":0.5,"n":1}',
            '{"n":0.5,"bad":-0}',
            '{"n":0.5,"bad":9223372036854775808}',
            '{"n":0.5,"bad":"\\ud800"}',
            "[" * 16 + "0.5" + "]" * 16,
            "[" + ",".join(["0.5"] * 257) + "]",
            "[" + ",".join("[" + ",".join(["0.5"] * 256) + "]" for _ in range(16)) + "]",
            '{"n":0.5,}',
        )
        for raw_value in invalid_values:
            with (
                self.subTest(value=raw_value[:80]),
                self._structured_response(raw_value) as (context, _),
                self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"),
            ):
                self.handlers["mcp.tool.invoke"](request(), context)

    def test_decimal_text_aggregate_utf8_limit_includes_label_and_existing_text(self):
        prefix = "Synthetic text\n\nMCP structured content (JSON):\n"
        fixed = '{"n":0.5,"text":""}'
        available = 65_536 - len((prefix + fixed).encode())
        payload_text = "é" * (available // 2) + "x" * (available % 2)
        raw_value = '{"n":0.5,"text":' + json.dumps(payload_text, ensure_ascii=False) + "}"
        with self._structured_response(raw_value) as (context, _):
            result = self.handlers["mcp.tool.invoke"](request(), context)
        self.assertEqual(len(result["result_text"].encode()), 65_536)
        with (
            self._structured_response(raw_value[:-2] + 'x"}') as (context, _),
            self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"),
        ):
            self.handlers["mcp.tool.invoke"](request(), context)
