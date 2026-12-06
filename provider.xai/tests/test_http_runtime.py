"""Composed rehearsal through the real transport child against a disposable loopback server."""

import json
import unittest
from types import SimpleNamespace

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.contracts.tools.image_generate_v2 import ImageGenerationResponse
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import (
    IMAGE_MODEL,
    MODEL,
    SYNTHETIC_KEY,
    UNLISTED,
    connection,
    context,
    exchange,
    function_call,
    image_response,
    loopback,
    reasoning,
    request,
    response,
    tool_request,
    vision_request,
)

from xai_provider import discovery, images, runtime
from xai_provider.context import prepare_model_request


def routes(**changes):
    value = {
        ("GET", "/v1/models/" + MODEL): (200, {"id": MODEL, "context_length": 500000}),
        ("GET", "/v1/language-models/" + MODEL): (
            200,
            {"id": MODEL, "input_modalities": ["text", "image"], "output_modalities": ["text"]},
        ),
        ("POST", "/v1/responses"): (
            200,
            response(usage={"input_tokens": 57, "output_tokens": 2}),
        ),
        ("POST", "/v1/images/generations"): (200, image_response()),
        ("GET", "/v1/language-models"): (200, {"models": [{"id": MODEL}]}),
    }
    value.update(changes)
    return value


def prepared_context(core):
    ctx = context()
    prepared = prepare_model_request(core, ctx)
    custody = NativeModelRequestCustody(prepared)
    ctx.model_request_prepared = True
    ctx.consume_prepared_model_request = custody.consume
    return ctx, prepared, custody


class ComposedHttpTests(unittest.TestCase):
    def test_unlisted_tools_use_one_stateless_prepared_responses_request(self):
        metadata = "/v1/models/" + UNLISTED
        replies = {
            ("GET", metadata): (200, {"id": UNLISTED, "context_length": 64000}),
            ("POST", "/v1/responses"): (
                200,
                response(reasoning(), function_call(), model=UNLISTED),
            ),
        }
        with loopback(replies) as server:
            core = SimpleNamespace(payload=tool_request(exchange(), model=UNLISTED))
            ctx, prepared, custody = prepared_context(core)
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(
            [row[:2] for row in server.requests], [("GET", metadata), ("POST", "/v1/responses")]
        )
        sent = server.requests[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["model"], UNLISTED)
        self.assertIs(sent["store"], False)
        # The prior exchange is assistant data, and a fixed user turn ends the round.
        self.assertEqual([item["role"] for item in sent["input"][-2:]], ["assistant", "user"])
        self.assertEqual(
            [(tool["type"], tool["name"]) for tool in sent["tools"]], [("function", "tool_0001")]
        )
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(
            result["proposal"], {"tool_alias": "tool_0001", "arguments_json": '{"count":2}'}
        )
        self.assertNotIn("private", repr(result))

    def test_preparation_and_single_dispatch_send_the_exact_prepared_body(self):
        with loopback(routes()) as server:
            core = SimpleNamespace(payload=request())
            ctx, prepared, custody = prepared_context(core)
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(prepared.facts.context_window_tokens, 500000)
        self.assertEqual(
            [row[:2] for row in server.requests],
            [("GET", "/v1/models/" + MODEL), ("POST", "/v1/responses")],
        )
        self.assertTrue(
            all(row[2]["Authorization"] == "Bearer " + SYNTHETIC_KEY for row in server.requests)
        )
        sent = server.requests[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertIs(sent["store"], False)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 57, "ai.tokens.output": 2}
        )

    def test_image_bytes_survive_preparation_and_dispatch_unchanged(self):
        with loopback(routes()) as server:
            core = SimpleNamespace(payload=vision_request())
            ctx, _, custody = prepared_context(core)
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )
        image = core.payload["input"][1]
        parts = server.requests[-1][3]["input"][0]["content"]
        self.assertEqual(parts[1]["image_url"], "data:image/png;base64," + image["data"])
        self.assertNotIn(image["display_name"], json.dumps(server.requests[-1][3]))

    def test_rate_limit_is_typed_and_the_dispatch_is_not_repeated(self):
        with loopback(routes()) as server:
            server.routes[("POST", "/v1/responses")] = (429, {"code": "private", "error": "x"})
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
        self.assertEqual(result.code.value, "rate_or_quota_limited")
        self.assertEqual([row[:2] for row in server.requests], [("POST", "/v1/responses")])

    def test_image_generation_and_catalogue_travel_through_the_real_child(self):
        with loopback(routes()) as server:
            generated = images.handle_image_generate(
                SimpleNamespace(
                    payload={
                        "schema_version": 2,
                        "prompt": "A blue circle",
                        "display_name": "circle.png",
                        "model": {"requested_model_id": IMAGE_MODEL},
                    }
                ),
                context(),
            )
            bound = SimpleNamespace(require_bound_connection=lambda: connection())
            catalog = discovery.resolve_account_catalog(
                SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=8),
                bound,
            )
        self.assertEqual(ImageGenerationResponse.from_payload(generated).media_type, "image/png")
        self.assertEqual(
            [row[:2] for row in server.requests],
            [("POST", "/v1/images/generations"), ("GET", "/v1/language-models")],
        )
        self.assertEqual(server.requests[0][3]["n"], 1)
        self.assertIn(MODEL, [row["model_id"] for row in catalog["models"]])


if __name__ == "__main__":
    unittest.main()
