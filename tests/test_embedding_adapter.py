from __future__ import annotations

import json
import math
import unittest
from collections.abc import Mapping
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CAPABILITY_NAME,
    ModelEmbeddingRequest,
    ModelEmbeddingResponse,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CAPABILITY_NAME,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from openai_contract_fixtures import (
    NON_SECRET_TEST_VALUE,
    OPENAI_CONNECTION_TYPE_ID,
    OPENAI_EMBEDDING_LARGE,
    OPENAI_EMBEDDING_PROVIDER_ID,
    OPENAI_EMBEDDING_SMALL,
    OPENAI_INFERENCE_PROVIDER_ID,
    ProviderOperationContext,
    RecordingTransport,
    embedding_request,
    openai_embedding_response,
    resolved_target,
    translate_embedding_response,
    unit_vector,
    vector_space,
)

import openai_provider


class OpenAIEmbeddingTargetAndTranslationTests(unittest.TestCase):
    def test_static_target_resolution_is_exact_and_connection_free(self) -> None:
        self.assertEqual(
            openai_provider.resolve_openai_embedding_target(OPENAI_EMBEDDING_SMALL),
            resolved_target(model_id=OPENAI_EMBEDDING_SMALL, dimensions=1_536),
        )
        self.assertEqual(
            openai_provider.resolve_openai_embedding_target(OPENAI_EMBEDDING_LARGE),
            resolved_target(model_id=OPENAI_EMBEDDING_LARGE, dimensions=3_072),
        )
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "OpenAI embedding model is unsupported",
        ):
            openai_provider.resolve_openai_embedding_target("gpt-5.6")

    def test_exact_embeddings_payload_uses_float_output_and_native_dimensions(self) -> None:
        request = ModelEmbeddingRequest.from_payload(
            embedding_request(
                "first input",
                "second input",
                purpose="retrieval_query",
            )
        )

        payload = openai_provider._openai_embedding_request_payload(request)

        self.assertEqual(
            payload,
            {
                "model": OPENAI_EMBEDDING_SMALL,
                "input": ["first input", "second input"],
                "encoding_format": "float",
            },
        )
        self.assertNotIn("dimensions", payload)
        self.assertNotIn("purpose", payload)
        self.assertNotIn("user", payload)

    def test_shuffled_provider_indices_are_restored_to_input_order(self) -> None:
        translated = translate_embedding_response(
            response=openai_embedding_response(
                model_id=OPENAI_EMBEDDING_SMALL,
                indexed_vectors=(
                    (1, unit_vector(1_536, hot_index=1)),
                    (0, unit_vector(1_536, hot_index=0)),
                ),
            ),
            texts=("first", "second"),
        )

        response = ModelEmbeddingResponse.from_payload(translated)

        self.assertEqual(response.float_vectors[0][0:2], (1.0, 0.0))
        self.assertEqual(response.float_vectors[1][0:2], (0.0, 1.0))
        self.assertEqual(response.payload["vector_space"], vector_space().payload)

    def test_non_unit_provider_vector_is_emitted_in_declared_unit_l2_space(self) -> None:
        translated = translate_embedding_response(
            response=openai_embedding_response(
                model_id=OPENAI_EMBEDDING_SMALL,
                indexed_vectors=((0, [3.0, 4.0, *([0.0] * 1_534)]),),
            ),
            texts=("only input",),
        )

        response = ModelEmbeddingResponse.from_payload(translated)
        emitted = response.float_vectors[0]
        self.assertAlmostEqual(emitted[0], 0.6, places=6)
        self.assertAlmostEqual(emitted[1], 0.8, places=6)
        self.assertAlmostEqual(
            math.sqrt(math.fsum(component * component for component in emitted)),
            1.0,
            places=6,
        )
        self.assertEqual(response.vector_space.payload["normalization"], "unit_l2")

    def test_invalid_indices_fail_closed(self) -> None:
        vector = unit_vector(1_536)
        cases = {
            "missing": ((0, vector),),
            "duplicate": ((0, vector), (0, vector)),
            "out_of_range": ((0, vector), (2, vector)),
            "negative": ((-1, vector), (1, vector)),
            "boolean": ((True, vector), (1, vector)),
            "floating": ((0.0, vector), (1, vector)),
        }

        for name, indexed_vectors in cases.items():
            with self.subTest(name=name):
                self._assert_sanitized_translation_failure(
                    response=openai_embedding_response(
                        model_id=OPENAI_EMBEDDING_SMALL,
                        indexed_vectors=indexed_vectors,
                    ),
                    texts=("first", "second"),
                )

    def test_wrong_model_and_malformed_vector_shapes_fail_closed(self) -> None:
        valid = unit_vector(1_536)
        cases = {
            "wrong_model": openai_embedding_response(
                model_id=OPENAI_EMBEDDING_LARGE,
                indexed_vectors=((0, valid),),
            ),
            "missing_dimension": openai_embedding_response(
                model_id=OPENAI_EMBEDDING_SMALL,
                indexed_vectors=((0, valid[:-1]),),
            ),
            "extra_dimension": openai_embedding_response(
                model_id=OPENAI_EMBEDDING_SMALL,
                indexed_vectors=((0, [*valid, 0.0]),),
            ),
            "not_an_array": {
                "object": "list",
                "model": OPENAI_EMBEDDING_SMALL,
                "data": [
                    {
                        "object": "embedding",
                        "index": 0,
                        "embedding": "private provider body",
                    }
                ],
            },
            "missing_data": {"object": "list", "model": OPENAI_EMBEDDING_SMALL},
        }

        for name, response in cases.items():
            with self.subTest(name=name):
                self._assert_sanitized_translation_failure(
                    response=response,
                    texts=("only input",),
                )

    def test_nonfinite_overflow_boolean_and_zero_vectors_fail_closed(self) -> None:
        cases = {
            "nan": [math.nan, *([0.0] * 1_535)],
            "positive_infinity": [math.inf, *([0.0] * 1_535)],
            "negative_infinity": [-math.inf, *([0.0] * 1_535)],
            "float32_overflow": [1.0e40, *([0.0] * 1_535)],
            "boolean": [True, *([0.0] * 1_535)],
            "zero": [0.0] * 1_536,
        }

        for name, values in cases.items():
            with self.subTest(name=name):
                self._assert_sanitized_translation_failure(
                    response=openai_embedding_response(
                        model_id=OPENAI_EMBEDDING_SMALL,
                        indexed_vectors=((0, values),),
                    ),
                    texts=("only input",),
                )

    def test_mixed_dimensions_fail_before_contract_response_escapes(self) -> None:
        self._assert_sanitized_translation_failure(
            response=openai_embedding_response(
                model_id=OPENAI_EMBEDDING_SMALL,
                indexed_vectors=(
                    (0, unit_vector(1_536, hot_index=0)),
                    (1, unit_vector(1_535, hot_index=1)),
                ),
            ),
            texts=("first", "second"),
        )

    def _assert_sanitized_translation_failure(
        self,
        *,
        response: Mapping[str, object],
        texts: tuple[str, ...],
    ) -> None:
        with self.assertRaises(openai_provider.OpenAIProviderRuntimeError) as raised:
            translate_embedding_response(response=response, texts=texts)
        self.assertNotIn("private provider body", str(raised.exception))
        self.assertLessEqual(len(str(raised.exception)), 128)


class OpenAIProviderOptionsTests(unittest.TestCase):
    def test_inference_and_embedding_options_are_separate_deterministic_envelopes(self) -> None:
        query = SimpleNamespace(requested_model_id=None, max_options=64)

        inference = openai_provider.resolve_openai_inference_options(query, object())
        embedding = openai_provider.resolve_openai_embedding_options(query, object())

        self._assert_options_envelope(
            inference,
            provider_id=OPENAI_INFERENCE_PROVIDER_ID,
            capability_name=MODEL_INFER_CAPABILITY_NAME,
        )
        self._assert_options_envelope(
            embedding,
            provider_id=OPENAI_EMBEDDING_PROVIDER_ID,
            capability_name=MODEL_EMBED_CAPABILITY_NAME,
        )
        self.assertEqual(
            [option["model_id"] for option in inference["options"]],
            [
                "gpt-6-sol",
                "gpt-5.6",
                "gpt-5.6-luna",
                "gpt-5.6-sol",
                "gpt-5.6-terra",
                "gpt-5.5",
            ],
        )
        self.assertEqual(
            [option["model_id"] for option in embedding["options"]],
            [OPENAI_EMBEDDING_SMALL, OPENAI_EMBEDDING_LARGE],
        )
        self.assertEqual(
            [option["resolved_target"] for option in embedding["options"]],
            [
                resolved_target(model_id=OPENAI_EMBEDDING_SMALL, dimensions=1_536),
                resolved_target(model_id=OPENAI_EMBEDDING_LARGE, dimensions=3_072),
            ],
        )
        self.assertEqual(
            openai_provider.resolve_openai_inference_options(query, object()),
            inference,
        )
        self.assertEqual(
            openai_provider.resolve_openai_embedding_options(query, object()),
            embedding,
        )
        serialized = json.dumps([inference, embedding], sort_keys=True)
        self.assertNotIn("api_key", serialized)
        self.assertNotIn("credential", serialized.casefold())

    def test_explicit_inference_ids_are_supported_but_embeddings_remain_closed(self) -> None:
        query = SimpleNamespace(requested_model_id="gpt-4.1", max_options=1)

        inference = openai_provider.resolve_openai_inference_options(query, object())
        embedding = openai_provider.resolve_openai_embedding_options(query, object())

        self.assertEqual(
            inference["options"],
            (
                {
                    "model_id": "gpt-4.1",
                    "availability": "available",
                    "resolved_target": None,
                },
            ),
        )
        self.assertEqual(
            embedding["options"],
            (
                {
                    "model_id": "gpt-4.1",
                    "availability": "unavailable",
                    "resolved_target": None,
                },
            ),
        )

    def test_image_audio_and_realtime_model_ids_are_not_inference_compatible(self) -> None:
        for model_id in (
            "gpt-image-1",
            "gpt-audio-1",
            "gpt-realtime-1",
            "gpt-4o-audio-preview",
            "gpt-4o-realtime-preview",
            "gpt-4o-transcribe",
            "gpt-4o-mini-tts",
        ):
            with self.subTest(model_id=model_id):
                envelope = openai_provider.resolve_openai_inference_options(
                    SimpleNamespace(requested_model_id=model_id, max_options=1),
                    object(),
                )
                self.assertEqual(envelope["options"][0]["availability"], "unavailable")

    def _assert_options_envelope(
        self,
        envelope: Mapping[str, object],
        *,
        provider_id: str,
        capability_name: str,
    ) -> None:
        self.assertEqual(envelope["schema_id"], "model.provider_options.v1")
        self.assertEqual(envelope["provider_id"], provider_id)
        self.assertEqual(envelope["capability_name"], capability_name)
        self.assertIsInstance(envelope["options"], tuple)


class OpenAIEmbeddingHandlerTests(unittest.TestCase):
    def test_handler_uses_bound_vector_space_account_connection_and_exact_wire_payload(
        self,
    ) -> None:
        transport = RecordingTransport(
            json.dumps(
                openai_embedding_response(
                    model_id=OPENAI_EMBEDDING_SMALL,
                    indexed_vectors=(
                        (1, unit_vector(1_536, hot_index=1)),
                        (0, unit_vector(1_536, hot_index=0)),
                    ),
                )
            ).encode("utf-8")
        )
        context = ProviderOperationContext(
            settings={"organization_id": "org_embedding_test"},
            embedding_vector_space=vector_space(),
        )

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            result = openai_provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request("first input", "second input")),
                context,
            )

        response = ModelEmbeddingResponse.from_payload(result)
        self.assertEqual(response.float_vectors[0][0:2], (1.0, 0.0))
        self.assertEqual(response.float_vectors[1][0:2], (0.0, 1.0))
        self.assertEqual(
            context.default_connection_requests,
            [OPENAI_CONNECTION_TYPE_ID],
        )
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(
            transport.calls[0]["url"],
            "https://api.openai.com/v1/embeddings",
        )
        self.assertEqual(transport.calls[0]["timeout"], 30)
        self.assertEqual(
            transport.calls[0]["headers"]["authorization"],
            f"Bearer {NON_SECRET_TEST_VALUE}",
        )
        self.assertEqual(
            transport.calls[0]["body"],
            {
                "model": OPENAI_EMBEDDING_SMALL,
                "input": ["first input", "second input"],
                "encoding_format": "float",
            },
        )

    def test_vector_space_mismatch_fails_before_connection_or_transport(self) -> None:
        transport = RecordingTransport()
        context = ProviderOperationContext(
            embedding_vector_space=vector_space(model_id=OPENAI_EMBEDDING_LARGE)
        )

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            result = openai_provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request("private embedding input")),
                context,
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertEqual(context.default_connection_requests, [])
        self.assertEqual(transport.calls, [])

    def test_transport_failure_returns_exact_content_free_public_outcome(self) -> None:
        def fail_transport(*args, **kwargs):
            del args, kwargs
            raise openai_provider.OpenAIHttpTransportError("authentication_failed")

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            side_effect=fail_transport,
        ):
            result = openai_provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request("private embedding input")),
                ProviderOperationContext(embedding_vector_space=vector_space()),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
        self.assertNotIn("private embedding input", repr(result))
        self.assertNotIn(NON_SECRET_TEST_VALUE, repr(result))


if __name__ == "__main__":
    unittest.main()
