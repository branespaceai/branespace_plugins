"""Registered handlers through the real private child against a loopback peer."""

import json
import unittest
from types import SimpleNamespace

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import (
    PRIVATE,
    REASONING,
    TEXT_MODEL,
    UNLISTED_MODEL,
    VISION_MODEL,
    artifact,
    chat_response,
    context,
    deepseek_server,
    dumps,
    exchange,
    loopback_pins,
    models_list,
    request,
    tools_request,
)
from test_tools import call

from deepseek_provider import catalog, runtime

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def answer(method, path, headers, body):
    if headers.get("authorization") != "Bearer " + PRIVATE:
        return 401, {"error": {"message": "fixture authentication"}}
    if (method, path) == ("GET", "/models"):
        return 200, models_list()
    if (method, path) == ("POST", "/chat/completions"):
        if "tools" in body:
            if body["model"] == UNLISTED_MODEL:
                return 200, chat_response(
                    "", "tool_calls", model=UNLISTED_MODEL, tool_calls=[call()]
                )
            return 200, chat_response("Notes found.")
        # Blank keep-alive lines may precede a body under load.
        return 200, b"\n\n" + json.dumps(chat_response("fixture answer")).encode()
    return 404, {"error": {"message": "fixture route"}}


class WireTests(unittest.TestCase):
    def test_unlisted_tool_model_dispatches_the_exact_prepared_request_once(self):
        with deepseek_server(answer) as (origin, received), loopback_pins(origin):
            core = SimpleNamespace(payload=tools_request(UNLISTED_MODEL))
            ctx = context()
            prepared = runtime.prepare_model_request(core, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(
            [row[:2] for row in received], [("GET", "/models"), ("POST", "/chat/completions")]
        )
        sent = received[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["model"], UNLISTED_MODEL)
        self.assertEqual(sent["thinking"], {"type": "disabled"})
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(
            result["proposal"], {"tool_alias": "tool_0001", "arguments_json": '{"count":1}'}
        )
        self.assertNotIn(REASONING, dumps(result))

    def test_catalog_preparation_and_inference_cross_the_real_child(self):
        with deepseek_server(answer) as (origin, received), loopback_pins(origin):
            ctx = context(reasoning_effort="high")
            models = catalog.resolve_account_catalog(QUERY, ctx)
            payload = request(VISION_MODEL)
            payload["input"].append(artifact())
            core = SimpleNamespace(payload=payload)
            prepared = runtime.prepare_model_request(core, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(models["models"][0]["model_id"], VISION_MODEL)
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        self.assertEqual(
            [row[:2] for row in received],
            [("GET", "/models"), ("GET", "/models"), ("POST", "/chat/completions")],
        )
        sent = received[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["reasoning_effort"], "high")
        self.assertEqual(sent["messages"][0]["content"][-1]["type"], "image_url")
        for _, _, headers, _ in received:
            self.assertEqual(headers["authorization"], "Bearer " + PRIVATE)
            self.assertNotIn("x-api-key", headers)
        self.assertNotIn(REASONING, dumps(result))
        self.assertNotIn(PRIVATE, repr((models, result)))

    def test_tool_round_and_http_failures_cross_the_real_child(self):
        with deepseek_server(answer) as (origin, received), loopback_pins(origin):
            result = runtime.handle_model_infer(
                SimpleNamespace(payload=tools_request(TEXT_MODEL, exchange())), context()
            )
            unauthenticated = context()
            unauthenticated.require_default_connection.return_value.require_secret.return_value = (
                SimpleNamespace(reveal=lambda: "wrong-fixture-key")
            )
            denied = runtime.handle_model_infer(SimpleNamespace(payload=request()), unauthenticated)
        self.assertEqual(result["response_kind"], "assistant")
        self.assertEqual(result["assistant_text"], "Notes found.")
        tool_body = received[0][3]
        self.assertEqual(tool_body["thinking"], {"type": "disabled"})
        self.assertEqual(
            [message["role"] for message in tool_body["messages"]],
            ["user", "assistant", "tool", "assistant", "user"],
        )
        self.assertEqual(denied.code.value, "authentication_failed")
        self.assertEqual(len(received), 2)


if __name__ == "__main__":
    unittest.main()
