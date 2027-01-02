from __future__ import annotations

import json
import threading
import unittest
from collections.abc import Mapping
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from ollama_provider.structured_outputs import (
    StructuredTranslationError,
    decode_response,
    generate_payload,
    parse_request,
)
from tests.provider.support import (
    FakeOllamaContext,
    RecordingOllamaHTTP,
    RecordingOllamaOpener,
    RecordingRegistrationContext,
    load_ollama_provider_module,
    model_request_payload,
)


def schema():
    return {
        "type": "object",
        "properties": {
            "decision": {"type": "string", "enum": ["retain", "decline"]},
            "propositions": {
                "type": "array",
                "items": {"type": "string", "minLength": 1, "maxLength": 8192},
                "minItems": 0,
                "maxItems": 8,
            },
        },
        "required": ["decision", "propositions"],
        "additionalProperties": False,
    }


def request_payload(result_schema=None, *, max_bytes=524288):
    payload = model_request_payload(("First block", "Second block"), "llama3.2:test", 768)
    payload["result_schema"] = {
        "schema_language": "model.result_schema.v1",
        "schema_canonical_json": json.dumps(
            schema() if result_schema is None else result_schema,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "max_result_bytes": max_bytes,
    }
    return payload


def native_response(text=' {"propositions": [], "decision": "decline"} '):
    return {
        "model": "llama3.2:test",
        "response": text,
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": 8,
        "eval_count": 12,
    }


class StructuredOutputsTests(unittest.TestCase):
    def test_schema_instruction_and_fenced_result_need_no_native_schema_api(self):
        payload = request_payload()
        payload["model"]["requested_model_id"] = "future-family:unlisted-model"
        request = parse_request(payload)
        wire = generate_payload(request, settings={})
        self.assertNotIn("format", wire)
        self.assertEqual(wire["model"], "future-family:unlisted-model")
        self.assertIn(payload["result_schema"]["schema_canonical_json"], wire["system"])
        response = native_response('```json\n{"decision":"decline","propositions":[]}\n```')
        response["model"] = wire["model"]
        result = decode_response(json.dumps(response).encode(), request=request)
        self.assertEqual(result.payload["outcome"], "complete")

    def test_complete_handler_preserves_schema_input_and_non_streaming_boundary(self):
        module = load_ollama_provider_module()
        http = RecordingOllamaHTTP(native_response())
        context = FakeOllamaContext(settings={})
        payload = request_payload()
        with patch("urllib.request.build_opener", return_value=RecordingOllamaOpener(http)):
            result = module.handle_model_infer(SimpleNamespace(payload=payload), context)
        self.assertIsInstance(result, Mapping)
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"decline","propositions":[]}')
        generated = [call for call in http.calls if call["url"].endswith("/generate")]
        self.assertEqual(len(generated), 1)
        self.assertEqual(
            generated[0]["body"],
            {
                "model": "llama3.2:test",
                "prompt": "First block\n\nSecond block",
                "truncate": False,
                "shift": False,
                "stream": False,
                "system": generated[0]["body"]["system"],
                "options": {"num_predict": 768},
            },
        )
        self.assertEqual(
            generated[0]["body"]["system"].split("\n", 1)[1],
            payload["result_schema"]["schema_canonical_json"],
        )
        self.assertEqual(payload, request_payload())

    def test_registration_binds_the_existing_provider_to_the_exact_structured_contract(self):
        context = RecordingRegistrationContext()
        load_ollama_provider_module().register(context)
        contracts = [
            call
            for call in context.contract_calls
            if call["contract_id"] == MODEL_INFER_STRUCTURED_CONTRACT_ID
        ]
        self.assertEqual(
            contracts,
            [
                {
                    "provider_id": "ai.branespace.provider.ollama.local",
                    "steward_plugin_id": "ai.branespace.core.models",
                    "contract_id": MODEL_INFER_STRUCTURED_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
                }
            ],
        )

    def test_whole_json_framing_preserves_one_value(self):
        value = '{"decision":"decline","propositions":[]}'
        for text in (
            value,
            " \r\n" + value + "\t ",
            "```json\n" + value + "\n```",
            "```\n" + value + "\n```",
            "```JSON\r\n" + value + "\r\n```\r\n",
        ):
            with self.subTest(framing=text[:10]):
                result = decode_response(
                    json.dumps(native_response(text)).encode(),
                    request=parse_request(request_payload()),
                )
                self.assertEqual(result.payload["value_canonical_json"], value)

    def test_prose_multiple_values_and_broken_fences_are_never_repaired(self):
        value = '{"decision":"decline","propositions":[]}'
        for text in (
            "Here is the result:\n" + value,
            value + "\nExplanation",
            value + value,
            "```json\n" + value + "\n```\n```json\n" + value + "\n```",
            "```yaml\n" + value + "\n```",
            "```json\n" + value,
            "```json\n" + value + "```",
            "```json\n" + value + "\n``` commentary",
            "```json\n" + value[:-1] + "\n```",
            '```json\n{"decision":"decline","decision":"retain","propositions":[]}\n```',
        ):
            with self.subTest(framing=text[:20]), self.assertRaises(StructuredTranslationError):
                decode_response(
                    json.dumps(native_response(text)).encode(),
                    request=parse_request(request_payload()),
                )

    def test_framing_cannot_expand_value_budget_and_backticks_inside_json_are_data(self):
        request = parse_request(request_payload({"type": "string"}, max_bytes=4))
        result = decode_response(
            json.dumps(native_response('```json\n"é"\n```')).encode(), request=request
        )
        self.assertEqual(result.payload["value_canonical_json"], '"é"')
        for text in ('```json\n"éé"\n```', " " * 40 + '"é"'):
            with self.assertRaises(StructuredTranslationError):
                decode_response(json.dumps(native_response(text)).encode(), request=request)
        request = parse_request(request_payload({"type": "string"}))
        result = decode_response(
            json.dumps(native_response('```json\n"literal ``` text"\n```')).encode(),
            request=request,
        )
        self.assertEqual(result.payload["value_canonical_json"], '"literal ``` text"')

    def test_incomplete_responses_never_expose_even_a_valid_json_prefix(self):
        for reason, outcome in (("length", "max_output_tokens"), ("cancelled", "provider_stopped")):
            with self.subTest(reason=reason):
                native = native_response()
                native["done_reason"] = reason
                result = decode_response(
                    json.dumps(native).encode(), request=parse_request(request_payload())
                )
                self.assertEqual(result.payload["outcome"], outcome)
                self.assertNotIn("value_canonical_json", result.payload)
                self.assertNotIn("decline", str(result.payload))

    def test_result_validation_rejects_malformed_or_schema_invalid_complete_output(self):
        results = (
            "",
            "I cannot help with that.",
            "```json\n{}\n```",
            "{} trailing",
            '{"decision":"decline", "propositions":[]',
            '{"decision":"decline","decision":"retain","propositions":[]}',
            '{"decision":"unexpected","propositions":[]}',
            '{"decision":"decline","propositions":[],"secret":"private"}',
            '{"decision":"decline"}',
            '{"decision":"retain","propositions":[""]}',
            '{"decision":"retain","propositions":[1]}',
            '{"decision":"decline","propositions":["\\ud800"]}',
        )
        for result in results:
            with (
                self.subTest(result=result),
                self.assertRaisesRegex(StructuredTranslationError, "^invalid structured response$"),
            ):
                decode_response(
                    json.dumps(native_response(result)).encode(),
                    request=parse_request(request_payload()),
                )

    def test_all_contract_schema_shapes_are_forwarded_without_relaxation(self):
        cases = (
            ({"type": "integer", "minimum": -2, "maximum": 2}, "2"),
            ({"type": "integer", "const": 1}, "1"),
            ({"type": "boolean", "enum": [True]}, "true"),
            ({"type": "null"}, "null"),
            ({"type": "string", "minLength": 1, "maxLength": 3}, '"é"'),
            (
                {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 2},
                "[1,2]",
            ),
            (
                {
                    "type": "object",
                    "properties": {"x": {"type": "null"}},
                    "required": [],
                    "additionalProperties": False,
                },
                "{}",
            ),
            ({"anyOf": [{"type": "null"}, {"type": "string", "const": "yes"}]}, '"yes"'),
        )
        for schema_value, text_value in cases:
            with self.subTest(schema=schema_value):
                request = parse_request(request_payload(schema_value))
                payload = generate_payload(request, settings={"temperature": 0.2, "top_p": 0.9})
                self.assertEqual(json.loads(payload["system"].split("\n", 1)[1]), schema_value)
                self.assertEqual(
                    payload["options"], {"num_predict": 768, "temperature": 0.2, "top_p": 0.9}
                )
                result = decode_response(
                    json.dumps(native_response(text_value)).encode(), request=request
                )
                self.assertEqual(result.payload["value_canonical_json"], text_value)

    def test_numeric_constraints_and_result_byte_limits_are_enforced(self):
        request = parse_request(request_payload({"type": "integer", "minimum": 0, "maximum": 2}))
        for value in ("3", "-1", "true", "1.0", "1e0", "-0", "NaN", "Infinity", str(1 << 63)):
            with self.subTest(value=value), self.assertRaises(StructuredTranslationError):
                decode_response(json.dumps(native_response(value)).encode(), request=request)
        bounded = parse_request(request_payload({"type": "string"}, max_bytes=4))
        self.assertEqual(
            decode_response(json.dumps(native_response('"é"')).encode(), request=bounded).payload[
                "value_canonical_json"
            ],
            '"é"',
        )
        with self.assertRaises(StructuredTranslationError):
            decode_response(json.dumps(native_response('"éé"')).encode(), request=bounded)

    def test_wire_metadata_must_confirm_the_exact_local_terminal_response(self):
        for changes in (
            {"model": "other"},
            {"done": False},
            {"done": 1},
            {"done_reason": None},
            {"done_reason": ""},
            {"done_reason": " stop"},
            {"done_reason": "\ud800"},
            {"remote_host": "https://private.example"},
            {"remote_model": "cloud"},
            {"error": "private failure"},
            {"response": None},
            {"tool_calls": [{}]},
            {"message": {"role": "assistant", "content": "ambiguous"}},
        ):
            with (
                self.subTest(fields=list(changes)),
                self.assertRaisesRegex(StructuredTranslationError, "^invalid structured response$"),
            ):
                decode_response(
                    json.dumps(native_response() | changes).encode(),
                    request=parse_request(request_payload()),
                )

    def test_wire_parser_rejects_ambiguity_unbounded_nesting_and_size(self):
        original = json.dumps(native_response()).encode()
        cases = (
            b"\xff",
            b"[]",
            b"null",
            original[:-1],
            original + b"{}",
            original[:-1] + b',"done":true}',
            original[:-1] + b',"metadata":' + b"[" * 17 + b"0" + b"]" * 17 + b"}",
            original[:-1] + b',"metadata":NaN}',
            b" " * (16 * 1024 * 1024 + 1),
        )
        for index, raw in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(StructuredTranslationError):
                decode_response(raw, request=parse_request(request_payload()))

    def test_invalid_request_is_rejected_before_connection_or_model_access(self):
        base = request_payload()
        cases = []
        for changes in (
            {"metadata": {"private": "value"}},
            {"tool_definitions": []},
            {"generation": {"max_output_tokens": 0}},
            {"model": {"requested_model_id": ""}},
            {"input": [{"type": "image", "data": "private"}]},
            {"result_schema": {}},
        ):
            cases.append(base | changes)
        invalid_schema = deepcopy(base)
        invalid_schema["result_schema"]["schema_canonical_json"] = (
            '{"type":"object","$ref":"https://private.example"}'
        )
        cases.append(invalid_schema)
        module = load_ollama_provider_module()
        for payload in cases:
            with self.subTest(fields=list(payload)):
                context = FakeOllamaContext(settings={})
                with patch.object(module, "_run_ollama_http_transport_process") as transport:
                    result = module.handle_model_infer(SimpleNamespace(payload=payload), context)
                self.assertEqual(
                    result,
                    CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED),
                )
                self.assertEqual(context.requested_connection_type_ids, [])
                transport.assert_not_called()

    def test_remote_or_missing_model_never_dispatches_generation(self):
        module = load_ollama_provider_module()
        for kwargs, code in (
            ({"tags_response": {"models": []}}, CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (
                {"show_response": {"capabilities": ["embedding"]}},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (
                {
                    "show_response": {
                        "capabilities": ["completion"],
                        "remote_host": "https://private.example",
                    }
                },
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
        ):
            with self.subTest(kwargs=kwargs):
                http = RecordingOllamaHTTP(native_response(), **kwargs)
                with patch("urllib.request.build_opener", return_value=RecordingOllamaOpener(http)):
                    result = module.handle_model_infer(
                        SimpleNamespace(payload=request_payload()), FakeOllamaContext(settings={})
                    )
                self.assertEqual(
                    result,
                    CapabilityProviderFailure(code),
                )
                self.assertFalse(any(call["url"].endswith("/generate") for call in http.calls))

    def test_invalid_response_is_a_typed_failure_without_fallback_or_activity(self):
        module = load_ollama_provider_module()
        http = RecordingOllamaHTTP(native_response("private malformed response"))
        context = FakeOllamaContext(settings={})
        context.activity_available = True
        context.emit_activity = lambda *_args: self.fail("structured output must not stream")
        with patch("urllib.request.build_opener", return_value=RecordingOllamaOpener(http)):
            result = module.handle_model_infer(SimpleNamespace(payload=request_payload()), context)
        self.assertEqual(
            result, CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
        )
        generated = [call for call in http.calls if call["url"].endswith("/generate")]
        self.assertEqual(len(generated), 1)
        self.assertIs(generated[0]["body"]["stream"], False)
        self.assertNotIn("format", generated[0]["body"])
        self.assertIn("system", generated[0]["body"])

    def test_explicit_http_error_returns_one_closed_failure(self):
        module = load_ollama_provider_module()
        with (
            patch.object(
                module, "_require_current_ollama_local_model", return_value=("a" * 64, {})
            ),
            patch.object(
                module,
                "_run_ollama_http_transport_process",
                side_effect=module.OllamaHttpErrorResponse,
            ) as send,
        ):
            result = module.handle_model_infer(
                SimpleNamespace(payload=request_payload()), FakeOllamaContext(settings={})
            )
        self.assertEqual(
            result, CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
        )
        send.assert_called_once()

    def test_transport_failure_is_sanitized_and_never_retried(self):
        module = load_ollama_provider_module()
        with (
            patch.object(
                module, "_require_current_ollama_local_model", return_value=("a" * 64, {})
            ),
            patch.object(
                module,
                "_run_ollama_http_transport_process",
                side_effect=module.OllamaHttpTransportError("private response"),
            ) as transport,
            self.assertRaisesRegex(
                module.OllamaProviderRuntimeError,
                "^provider structured inference transport failure$",
            ),
        ):
            module.handle_model_infer(
                SimpleNamespace(payload=request_payload()), FakeOllamaContext(settings={})
            )
        self.assertEqual(transport.call_count, 1)

    def test_real_child_transport_preserves_schema_and_request_isolation(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                self.reply(
                    {
                        "models": [
                            {"name": "llama3.2:test", "model": "llama3.2:test", "digest": "a" * 64}
                        ]
                    }
                )

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":
                    self.reply({"capabilities": ["completion"]})
                elif self.path == "/api/generate":
                    requests.append(payload)
                    self.reply(
                        native_response()
                        if len(requests) == 1
                        else native_response("ordinary answer")
                    )
                else:
                    self.send_error(404)

            def reply(self, payload):
                raw = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            module = load_ollama_provider_module(use_process_transport=True)
            context = FakeOllamaContext(
                settings={"base_url": f"http://127.0.0.1:{server.server_port}/api"}
            )
            result = module.handle_model_infer(SimpleNamespace(payload=request_payload()), context)
            ordinary = module.handle_model_infer(
                SimpleNamespace(payload=model_request_payload(("Next",), "llama3.2:test")), context
            )
            self.assertEqual(result["outcome"], "complete")
            self.assertEqual(ordinary["output"][0]["text"], "ordinary answer")
            self.assertEqual(len(requests), 2)
            self.assertEqual(json.loads(requests[0]["system"].split("\n", 1)[1]), schema())
            self.assertNotIn("format", requests[0])
            self.assertIs(requests[0]["truncate"], False)
            self.assertIs(requests[0]["shift"], False)
            self.assertNotIn("system", requests[1])
            self.assertNotIn("format", requests[1])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_structured_inference_disables_unrequested_thinking_without_changing_ordinary_calls(
        self,
    ):
        module = load_ollama_provider_module()
        show_thinking = {
            "capabilities": ["completion", "thinking"],
            "thinking": {"values": [False, True]},
        }
        http_structured = RecordingOllamaHTTP(native_response(), show_response=show_thinking)
        with patch(
            "urllib.request.build_opener", return_value=RecordingOllamaOpener(http_structured)
        ):
            result = module.handle_model_infer(
                SimpleNamespace(payload=request_payload()), FakeOllamaContext(settings={})
            )
        with (
            patch(
                "ollama_provider.runtime._require_current_ollama_local_model",
                return_value=("a" * 64, show_thinking),
            ),
            patch("ollama_provider.runtime._get_ollama_json", return_value={"models": []}),
        ):
            prepared = module.prepare_model_request(
                SimpleNamespace(payload=request_payload()), FakeOllamaContext(settings={})
            )
        self.assertEqual(result["outcome"], "complete")
        generated = [call for call in http_structured.calls if call["url"].endswith("/generate")]
        self.assertEqual(len(generated), 1)
        self.assertIs(generated[0]["body"].get("think"), False)
        self.assertIs(prepared.native_request.get("think"), False)

        http_explicit = RecordingOllamaHTTP(native_response(), show_response=show_thinking)
        with patch(
            "urllib.request.build_opener", return_value=RecordingOllamaOpener(http_explicit)
        ):
            module.handle_model_infer(
                SimpleNamespace(payload=request_payload()),
                FakeOllamaContext(settings={"reasoning_effort": "none"}),
            )
        explicit_gen = [call for call in http_explicit.calls if call["url"].endswith("/generate")]
        self.assertIs(explicit_gen[0]["body"].get("think"), False)

        http_ordinary = RecordingOllamaHTTP(
            native_response("ordinary answer"), show_response=show_thinking
        )
        with patch(
            "urllib.request.build_opener", return_value=RecordingOllamaOpener(http_ordinary)
        ):
            ordinary = module.handle_model_infer(
                SimpleNamespace(payload=model_request_payload(("Hello",), "llama3.2:test")),
                FakeOllamaContext(settings={}),
            )
        self.assertEqual(ordinary["output"][0]["text"], "ordinary answer")
        ordinary_gen = [call for call in http_ordinary.calls if call["url"].endswith("/generate")]
        self.assertNotIn("think", ordinary_gen[0]["body"])


if __name__ == "__main__":
    unittest.main()
