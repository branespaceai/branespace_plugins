import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelInferenceToolsResponse
from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from ollama_provider.token_usage import report_token_usage
from tests.provider.support import (
    OLLAMA_INFERENCE_MODEL_ID,
    FakeEmbeddingInvocationContext,
    FakeModelInferRequest,
    FakeOllamaContext,
    embedding_provider_response,
    embedding_request,
    load_ollama_provider_module,
    model_request_payload,
    unit_vector,
    vector_space,
)
from tests.provider.test_function_tools import native_response, request_payload

METRICS = {"ai.tokens.input": 100, "ai.tokens.output": 20}


class NativeTokenUsageTests(unittest.TestCase):
    def setUp(self):
        self.provider = load_ollama_provider_module()

    def test_normal_and_streaming_handlers_report_terminal_totals_once(self):
        for streaming in (False, True):
            with self.subTest(streaming=streaming):
                context = FakeOllamaContext(settings={})
                context.activity_available = streaming
                context.emit_activity = Mock()
                context.record_native_stats = Mock()
                terminal = {
                    "model": OLLAMA_INFERENCE_MODEL_ID,
                    "done": True,
                    "done_reason": "stop",
                    "response": "Hello",
                    "prompt_eval_count": 100,
                    "eval_count": 20,
                }

                def transport(request, *, timeout, on_chunk=None, terminal=terminal):
                    raw = json.dumps(terminal).encode()
                    if on_chunk is not None:
                        on_chunk(raw + b"\n")
                    return raw

                with (
                    patch.object(
                        self.provider,
                        "_require_current_ollama_local_model",
                        return_value=("a" * 64, {}),
                    ),
                    patch.object(self.provider, "_run_ollama_http_transport_process", transport),
                ):
                    result = self.provider.handle_model_infer(
                        FakeModelInferRequest(
                            model_request_payload(("Hello",), OLLAMA_INFERENCE_MODEL_ID)
                        ),
                        context,
                    )
                self.assertEqual(result["usage"], {})
                context.record_native_stats.assert_called_once_with(METRICS)

    def test_chat_tool_handler_records_usage(self):
        context = FakeOllamaContext(settings={})
        context.record_native_stats = Mock()
        response = native_response(content="Hello") | {"prompt_eval_count": 100, "eval_count": 20}
        with (
            patch.object(
                self.provider,
                "_require_current_ollama_local_model",
                return_value=("digest", {"capabilities": ["completion", "tools"]}),
            ),
            patch.object(
                self.provider,
                "_run_ollama_http_transport_process",
                return_value=json.dumps(response).encode(),
            ),
        ):
            result = self.provider.handle_model_infer(
                FakeModelInferRequest(request_payload()), context
            )
        ModelInferenceToolsResponse.from_payload(result)
        self.assertNotIn("usage", result)
        context.record_native_stats.assert_called_once_with(METRICS)

    def test_embedding_counts_survive_later_revision_validation_failure(self):
        context = FakeEmbeddingInvocationContext(settings={}, vector_space=vector_space())
        context.record_native_stats = Mock()
        response = embedding_provider_response([unit_vector(1024)])
        for failure in (None, self.provider.OllamaProviderRuntimeError("changed revision")):
            context.record_native_stats.reset_mock()
            with (
                patch.object(
                    self.provider, "_require_current_ollama_embedding_target", return_value=8192
                ),
                patch.object(
                    self.provider, "_require_current_ollama_embedding_revision", side_effect=failure
                ),
                patch.object(self.provider, "_post_ollama_json", return_value=response),
            ):
                if failure is None:
                    result = self.provider.handle_model_embed(
                        FakeModelInferRequest(embedding_request("Hello")), context
                    )
                    ModelEmbeddingResponse.from_payload(result)
                    self.assertNotIn("usage", result)
                else:
                    with self.assertRaises(self.provider.OllamaProviderRuntimeError):
                        self.provider.handle_model_embed(
                            FakeModelInferRequest(embedding_request("Hello")), context
                        )
            context.record_native_stats.assert_called_once_with(
                {"ai.tokens.input": 1, "ai.tokens.output": 0}
            )

    def test_missing_malformed_or_duplicate_counts_are_not_reported(self):
        context = SimpleNamespace(record_native_stats=Mock())
        for response in [
            {},
            {"prompt_eval_count": 100},
            {"prompt_eval_count": True, "eval_count": 1},
            {"prompt_eval_count": -1, "eval_count": 1},
            {"prompt_eval_count": 1.5, "eval_count": 1},
            {"prompt_eval_count": 2**53 - 1, "eval_count": 1},
            b'{"prompt_eval_count":1,"prompt_eval_count":2,"eval_count":3}',
            b"not JSON",
        ]:
            report_token_usage(context, response)
        context.record_native_stats.assert_not_called()

    def test_zero_counts_and_optional_reporting_compatibility(self):
        response = {"prompt_eval_count": 0, "eval_count": 0}
        context = SimpleNamespace(record_native_stats=Mock())
        report_token_usage(context, response)
        context.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 0, "ai.tokens.output": 0}
        )
        context.record_native_stats.side_effect = RuntimeError("unavailable")
        report_token_usage(context, response)
        report_token_usage(SimpleNamespace(), response)


class ImageAccountingTests(unittest.TestCase):
    def test_encoded_length_is_not_image_token_cost_and_payload_is_preserved(self):
        import copy

        from ollama_provider.image_accounting import estimate_input_tokens

        def estimate(native, settings):
            return estimate_input_tokens(native, settings)

        def native(data):
            return {
                "model": "vision",
                "prompt": "Keep text",
                "images": [data],
                "messages": [{"role": "user", "content": "Keep tool text", "images": [data]}],
            }

        small, large = native("YQ=="), native("YQ==" * 10000)
        before = copy.deepcopy(large)
        self.assertEqual(estimate(small, {}), estimate(large, {}))
        self.assertEqual(large, before)
        self.assertEqual(
            estimate(large, {"image_token_estimate": 10000})
            - estimate(large, {"image_token_estimate": 1000}),
            18000,
        )
        self.assertEqual(
            estimate(large, {"image_token_estimates": '{"vision": 12000}'}),
            estimate(large, {"image_token_estimate": 12000}),
        )
        self.assertEqual(
            estimate(large, {"image_token_estimates": '{"other": 12000}'}), estimate(large, {})
        )

    def test_invalid_estimates_cannot_be_mistaken_for_context_facts(self):
        from ollama_provider.image_accounting import image_token_estimate

        for settings in (
            {"image_token_estimate": True},
            {"image_token_estimate": 0},
            {"image_token_estimate": 1.5},
            {"image_token_estimate": 2**53},
            {"image_token_estimates": '{"vision": 12, "vision": 14}'},
            {"image_token_estimates": '{"vision": false}'},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"vision ": 12}'},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                image_token_estimate(settings, "vision")
