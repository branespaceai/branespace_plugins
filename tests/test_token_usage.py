import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelInferenceToolsResponse
from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from openai_contract_fixtures import (
    OPENAI_EMBEDDING_SMALL,
    ProviderOperationContext,
    RecordingTransport,
    embedding_request,
    model_request,
    openai_embedding_response,
    stream_event,
    unit_vector,
    vector_space,
)
from test_function_tools import native_message, native_response, request_payload
from test_inference_adapter import completed_response
from test_structured_outputs import native_response as structured_response
from test_structured_outputs import request_payload as structured_request

import openai_provider
from openai_token_usage import report_token_usage

USAGE = {
    "input_tokens": 100,
    "output_tokens": 20,
    "total_tokens": 120,
    "input_tokens_details": {"cached_tokens": 70},
    "output_tokens_details": {"reasoning_tokens": 10},
}
METRICS = {"ai.tokens.input": 100, "ai.tokens.output": 20}


class NativeTokenUsageTests(unittest.TestCase):
    def test_normal_and_streaming_handlers_report_terminal_totals_once(self):
        for streaming in (False, True):
            with self.subTest(streaming=streaming):
                context = ProviderOperationContext(activity_available=streaming)
                context.record_native_stats = Mock()
                response = completed_response() | {"usage": USAGE}
                transport = RecordingTransport(
                    json.dumps(response).encode(),
                    chunks=(stream_event({"type": "response.completed", "response": response}),),
                )
                with patch.object(openai_provider, "_run_openai_http_transport_process", transport):
                    result = openai_provider.handle_model_infer(
                        SimpleNamespace(payload=model_request()), context
                    )
                self.assertEqual(result["usage"], {})
                context.record_native_stats.assert_called_once_with(METRICS)

    def test_tool_and_structured_handlers_report_without_widening_responses(self):
        for payload, response in [
            (request_payload(), native_response([native_message()])),
            (structured_request(), structured_response()),
        ]:
            with self.subTest(payload=payload["model"]):
                context = ProviderOperationContext()
                context.record_native_stats = Mock()
                transport = RecordingTransport(json.dumps(response | {"usage": USAGE}).encode())
                with patch.object(openai_provider, "_run_openai_http_transport_process", transport):
                    result = openai_provider.handle_model_infer(
                        SimpleNamespace(payload=payload), context
                    )
                if "result_schema" in payload:
                    self.assertEqual(result["usage"], {})
                else:
                    ModelInferenceToolsResponse.from_payload(result)
                    self.assertNotIn("usage", result)
                context.record_native_stats.assert_called_once_with(METRICS)

    def test_embeddings_report_input_only_and_preserve_contract(self):
        context = ProviderOperationContext(embedding_vector_space=vector_space())
        context.record_native_stats = Mock()
        response = openai_embedding_response(
            model_id=OPENAI_EMBEDDING_SMALL, indexed_vectors=((0, unit_vector(1536)),)
        )
        with patch.object(openai_provider, "_post_openai_json", return_value=response):
            result = openai_provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request("Example")), context
            )
        ModelEmbeddingResponse.from_payload(result)
        self.assertNotIn("usage", result)
        context.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 1, "ai.tokens.output": 0}
        )

    def test_missing_malformed_or_duplicate_counts_are_not_reported(self):
        context = SimpleNamespace(record_native_stats=Mock())
        for response in [
            {},
            {"usage": {}},
            {"usage": USAGE | {"input_tokens": True}},
            {"usage": USAGE | {"output_tokens": -1}},
            {"usage": USAGE | {"input_tokens": 2.5}},
            {"usage": USAGE | {"total_tokens": 121}},
            {"usage": USAGE | {"input_tokens": 2**53}},
            b'{"usage":{"input_tokens":1,"input_tokens":2,"output_tokens":3}}',
            b"not JSON",
        ]:
            report_token_usage(context, response)
        context.record_native_stats.assert_not_called()

    def test_old_core_or_failed_optional_recorder_does_not_fail_generation(self):
        for supported in (False, True):
            context = ProviderOperationContext()
            if supported:
                context.record_native_stats = Mock(side_effect=RuntimeError("unavailable"))
            with patch.object(
                openai_provider,
                "_post_openai_json",
                return_value=completed_response() | {"usage": USAGE},
            ):
                result = openai_provider.handle_model_infer(
                    SimpleNamespace(payload=model_request()), context
                )
            self.assertEqual(result["usage"], {})
        report_token_usage(SimpleNamespace(), {"usage": USAGE})

    def test_zero_counts_are_reported(self):
        context = SimpleNamespace(record_native_stats=Mock())
        report_token_usage(
            context, {"usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}}
        )
        context.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 0, "ai.tokens.output": 0}
        )
