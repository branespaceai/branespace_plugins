"""Embeddings on a separate server with an explicit, endpoint-bound vector identity."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import EMBEDDING_MODEL as MODEL
from fixtures import card, models, reads

from llamacpp_provider import api, embedding
from llamacpp_provider import catalog as discovery
from llamacpp_provider.api import EMBEDDING_PROVIDER_ID, PLUGIN_ID, LlamaCppProviderError


def settings(revision="local-1", dimensions=3, port=9932, model=MODEL):
    return {
        "base_url": "http://127.0.0.1:9931",
        "embedding_base_url": f"http://127.0.0.1:{port}",
        "embedding_models": json.dumps({model: {"revision": revision, "dimensions": dimensions}}),
    }


def request(model=MODEL):
    return ModelEmbeddingRequest.from_payload(
        {
            "schema_version": 1,
            "input": [{"type": "text", "text": "first"}, {"type": "text", "text": "second"}],
            "purpose": "retrieval_query",
            "model": {"requested_model_id": model},
        }
    )


def space(config, model=MODEL):
    return ModelEmbeddingVectorSpace.from_resolved_target(
        provider_id=EMBEDDING_PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        provider_artifact_digest="sha256:" + "1" * 64,
        model_id=model,
        resolved_target=embedding.resolved_target(config, model),
    )


def invocation(config, bound=None, model=MODEL):
    return SimpleNamespace(
        require_default_connection=Mock(
            return_value=SimpleNamespace(settings=config, require_secret=Mock())
        ),
        operation_binding_context=SimpleNamespace(vector_space=space(bound or config, model)),
    )


def vectors(body):
    return {
        "object": "list",
        "model": body["model"],
        "data": [
            {"object": "embedding", "index": index, "embedding": [3, 0, 4]}
            for index in range(len(body["input"]))
        ],
        "usage": {"prompt_tokens": 4, "total_tokens": 4},
    }


class EmbeddingTests(unittest.TestCase):
    def test_no_config_means_no_guessed_embedding_targets(self):
        ctx = SimpleNamespace(require_bound_connection_settings=lambda: {})
        with patch.object(discovery, "request_json") as send:
            options = embedding.resolve_embedding_options(
                SimpleNamespace(requested_model_id=None, max_options=256), ctx
            )
        self.assertEqual(options["options"], ())
        send.assert_not_called()

    def test_configured_identity_is_offered_as_written_without_reading_the_list(self):
        # Served state is checked only immediately before an embedding request.
        config = settings(model="never-served")
        ctx = SimpleNamespace(require_bound_connection_settings=lambda: config)
        with patch.object(api, "run_llamacpp_http_transport_process") as send:
            results = [
                embedding.resolve_embedding_options(
                    SimpleNamespace(requested_model_id=requested, max_options=256), ctx
                )
                for requested in (None, "never-served")
            ]
        for result in results:
            self.assertEqual(
                [(row["model_id"], row["availability"]) for row in result["options"]],
                [("never-served", "available")],
            )
        send.assert_not_called()

    def test_configured_target_is_provider_managed_and_never_a_weight_claim(self):
        target = embedding.resolved_target(settings(), MODEL)
        self.assertEqual(target["revision_kind"], "provider_managed")
        self.assertTrue(target["revision_id"].startswith("llamacpp.deployment."))
        self.assertEqual(target["dimensions"], 3)
        self.assertEqual(target["normalization"], "unit_l2")

    def test_revision_dimensions_and_embedding_endpoint_are_part_of_exact_space(self):
        original = space(settings())
        for config in (
            settings(revision="local-2"),
            settings(dimensions=4),
            settings(port=9933),
        ):
            with self.subTest(config=config):
                self.assertNotEqual(original.digest, space(config).digest)
                with self.assertRaises(LlamaCppProviderError):
                    embedding.bound_vector_space(
                        SimpleNamespace(
                            operation_binding_context=SimpleNamespace(vector_space=original)
                        ),
                        config,
                        MODEL,
                    )
        # The chat server's address is not part of the vector identity.
        moved_chat = settings() | {"base_url": "http://127.0.0.1:8080"}
        self.assertEqual(original.digest, space(moved_chat).digest)

    def test_invalid_configuration_fails_closed(self):
        for raw in (
            "[]",
            json.dumps({MODEL: {"revision": "local-1"}}),
            json.dumps({MODEL: {"revision": "local-1", "dimensions": 0}}),
            json.dumps({MODEL: {"revision": "local-1", "dimensions": 8193}}),
            json.dumps({MODEL: {"revision": " padded", "dimensions": 3}}),
            json.dumps({MODEL: {"revision": "local-1", "dimensions": 3, "extra": 1}}),
        ):
            with self.subTest(raw=raw), self.assertRaises(LlamaCppProviderError):
                embedding.configured_models({"embedding_models": raw})
        with self.assertRaises(LlamaCppProviderError):
            embedding.resolved_target(settings() | {"embedding_base_url": "http://10.0.0.5"}, MODEL)

    def test_vectors_are_index_ordered_normalized_and_validated(self):
        raw = {
            "model": MODEL,
            "data": [{"index": 1, "embedding": [0, 5, 0]}, {"index": 0, "embedding": [3, 0, 4]}],
        }
        result = embedding.translate_response(raw, request(), space(settings()))
        values = ModelEmbeddingResponse.from_payload(result).float_vectors
        self.assertAlmostEqual(values[0][0], 0.6)
        self.assertAlmostEqual(values[0][2], 0.8)
        self.assertEqual(values[1], (0, 1, 0))

    def test_malformed_or_wrong_model_embeddings_never_succeed(self):
        rows = [{"index": 0, "embedding": [3, 0, 4]}, {"index": 1, "embedding": [0, 5, 0]}]
        # The right rows are accepted only from the requested model.
        embedding.translate_response({"model": MODEL, "data": rows}, request(), space(settings()))
        for raw in (
            # The right row count and valid vectors, but another model or none.
            {"model": "other", "data": rows},
            {"model": MODEL.upper(), "data": rows},
            {"model": None, "data": rows},
            {"data": rows},
            {"model": "other", "data": []},
            {"model": MODEL, "data": [{"index": 0, "embedding": [1, 0, 0]}]},
            {
                "model": MODEL,
                "data": [
                    {"index": 0, "embedding": [0, 0, 0]},
                    {"index": 1, "embedding": [1, 0, 0]},
                ],
            },
            {
                "model": MODEL,
                "data": [
                    {"index": 0, "embedding": [1, 0, 0]},
                    {"index": 0, "embedding": [1, 0, 0]},
                ],
            },
            {
                "model": MODEL,
                "data": [
                    {"index": 0, "embedding": "AAAA"},
                    {"index": 1, "embedding": [1, 0, 0]},
                ],
            },
        ):
            with self.subTest(raw=raw), self.assertRaises(LlamaCppProviderError):
                embedding.translate_response(raw, request(), space(settings()))

    def test_served_embedding_model_receives_raw_text_on_the_embedding_server(self):
        listing = {"v1/models": models(card(MODEL))}
        with (
            patch.object(discovery, "request_json", side_effect=reads(listing)) as listed,
            patch.object(
                embedding, "request_json", side_effect=lambda **kw: vectors(kw["payload"])
            ) as send,
        ):
            result = embedding.handle_model_embed(
                SimpleNamespace(payload=request().payload), invocation(settings())
            )
        self.assertEqual(len(ModelEmbeddingResponse.from_payload(result).float_vectors), 2)
        self.assertEqual(listed.call_args.kwargs["server"], "embedding")
        self.assertEqual(send.call_args.kwargs["path"], "v1/embeddings")
        self.assertEqual(send.call_args.kwargs["server"], "embedding")
        self.assertEqual(
            send.call_args.kwargs["payload"],
            {"model": MODEL, "input": ["first", "second"], "encoding_format": "float"},
        )

    def test_unserved_or_routed_target_is_unavailable_before_any_text_is_sent(self):
        for rows in (
            [card("another-embedding")],
            [card(MODEL) | {"status": {"value": "loaded"}}],
            [card(MODEL), card("second")],
        ):
            listing = {"v1/models": models(*rows)}
            with (
                self.subTest(rows=rows),
                patch.object(discovery, "request_json", side_effect=reads(listing)),
                patch.object(embedding, "request_json") as send,
            ):
                result = embedding.handle_model_embed(
                    SimpleNamespace(payload=request().payload), invocation(settings())
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "resource_unavailable")
            send.assert_not_called()

    def test_connection_denial_foreign_settings_and_unusable_keys_send_nothing(self):
        keyed = settings() | {"embedding_authentication_required": True}
        denied = invocation(settings())
        denied.require_default_connection.side_effect = RuntimeError("synthetic-private")
        revoked = invocation(keyed)
        secret = revoked.require_default_connection.return_value.require_secret
        secret.side_effect = RuntimeError("synthetic-private")
        malformed = invocation(keyed)
        secret = malformed.require_default_connection.return_value.require_secret
        secret.return_value.reveal.return_value = "has space"
        cases = {
            "connection": denied,
            "foreign server": invocation(
                settings() | {"embedding_base_url": "http://10.0.0.5:9932"}, bound=settings()
            ),
            "invalid switch": invocation(
                settings() | {"embedding_authentication_required": "yes"}, bound=settings()
            ),
            "missing key": revoked,
            "malformed key": malformed,
        }
        for name, ctx in cases.items():
            with (
                self.subTest(case=name),
                patch.object(api, "run_llamacpp_http_transport_process") as child,
            ):
                result = embedding.handle_model_embed(
                    SimpleNamespace(payload=request().payload), ctx
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn("synthetic-private", repr(result))
            child.assert_not_called()

    def test_binding_rejects_changed_settings_before_any_read_or_embedding_network(self):
        ctx = invocation(settings(revision="changed"), bound=settings())
        with (
            patch.object(discovery, "request_json") as listed,
            patch.object(embedding, "request_json") as send,
        ):
            result = embedding.handle_model_embed(SimpleNamespace(payload=request().payload), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "provider_failed")
        listed.assert_not_called()
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
