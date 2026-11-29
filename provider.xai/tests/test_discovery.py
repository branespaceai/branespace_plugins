"""Secretless options and the bounded account catalogue; availability is not compatibility."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import IMAGE_MODEL, MODEL, SYNTHETIC_KEY, UNLISTED, connection

from xai_provider import api, discovery, transport
from xai_provider.api import XaiProviderError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def options(model, limit=256):
    return discovery.resolve_model_options(
        SimpleNamespace(requested_model_id=model, max_options=limit), Mock()
    )


def catalog(raw, *, query=QUERY, conn=None):
    conn = connection() if conn is None else conn
    encoded = raw if type(raw) is bytes else json.dumps(raw).encode()
    with patch.object(transport, "run_xai_http_transport_process", return_value=encoded) as send:
        result = discovery.resolve_account_catalog(
            query, SimpleNamespace(require_bound_connection=Mock(return_value=conn))
        )
    return result, send


class OptionsTests(unittest.TestCase):
    def test_options_are_pure_and_never_read_a_connection_or_network(self):
        context = Mock()
        with patch.object(api, "request_json") as send:
            result = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=UNLISTED, max_options=1), context
            )
        send.assert_not_called()
        self.assertEqual(context.mock_calls, [])
        self.assertEqual(
            result["options"],
            ({"model_id": UNLISTED, "availability": "available", "resolved_target": None},),
        )
        self.assertEqual(options(None)["options"], ())

    def test_documented_image_models_are_not_text_inference_targets(self):
        for model in (IMAGE_MODEL, "grok-imagine-image-2026-03-02", "grok-imagine-image-2.0"):
            with self.subTest(model=model):
                self.assertEqual(options(model)["options"][0]["availability"], "unavailable")
        self.assertEqual(options(MODEL)["options"][0]["availability"], "available")

    def test_invalid_queries_are_rejected(self):
        for model, limit in (("a/b", 1), ("", 1), (7, 1), (MODEL, 0), (MODEL, 257), (MODEL, True)):
            with self.subTest(model=model, limit=limit), self.assertRaises(XaiProviderError):
                options(model, limit)


class CatalogTests(unittest.TestCase):
    def test_one_scoped_read_lists_account_models_and_unconfirmed_image_targets(self):
        raw = {
            "models": [
                {
                    "id": MODEL,
                    "input_modalities": ["text", "image"],
                    "aliases": ["grok-4.7-latest"],
                },
                {"id": "grok-4.3", "input_modalities": ["text", "image"]},
            ]
        }
        result, send = catalog(raw)
        send.assert_called_once()
        outgoing = send.call_args.args[0]
        self.assertEqual(outgoing.full_url, "https://api.x.ai/v1/language-models")
        self.assertEqual(outgoing.get_method(), "GET")
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + SYNTHETIC_KEY)
        self.assertEqual(send.call_args.kwargs["timeout"], 10)
        self.assertEqual(send.call_args.kwargs["max_response_bytes"], 4 * 1024 * 1024)
        rows = {row["model_id"]: row["classification"] for row in result["models"]}
        self.assertEqual(
            rows,
            {
                "grok-imagine-image": "adapter_supported",
                "grok-imagine-image-2.0": "adapter_supported",
                "grok-4.3": "account_available",
                MODEL: "account_available",
            },
        )
        self.assertEqual(result["capability_name"], "model.infer")
        self.assertNotIn("context_facts", json.dumps(result["models"]))

    def test_bounded_catalogue_keeps_documented_image_targets(self):
        raw = {"models": [{"id": f"grok-account-{index:03d}"} for index in range(300)]}
        result, _ = catalog(raw, query=SimpleNamespace(schema_id=QUERY.schema_id, max_models=3))
        self.assertEqual(
            [row["model_id"] for row in result["models"]],
            ["grok-imagine-image", "grok-imagine-image-2.0", "grok-account-000"],
        )

    def test_malformed_catalogue_and_transport_failures_are_one_sanitized_outcome(self):
        for raw in (
            {"models": [{"id": MODEL}, {"id": MODEL}]},
            {"models": [{"id": "bad/id"}]},
            {"models": [{"name": MODEL}]},
            {"models": "private"},
            {"data": []},
            b'{"models":[],"models":[]}',
            b"private body",
        ):
            with self.subTest(raw=str(raw)[:50]), self.assertRaises(XaiProviderError) as caught:
                catalog(raw)
            self.assertNotIn("private", str(caught.exception))
        with (
            patch.object(
                transport,
                "run_xai_http_transport_process",
                side_effect=transport.XaiHttpTransportError("authentication_failed"),
            ),
            self.assertRaises(XaiProviderError),
        ):
            discovery.resolve_account_catalog(
                QUERY, SimpleNamespace(require_bound_connection=lambda: connection())
            )

    def test_invalid_query_or_missing_credential_sends_nothing(self):
        for query in (
            SimpleNamespace(schema_id="model.provider_account_catalog.query.v2", max_models=1),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
        ):
            with self.subTest(query=query), self.assertRaises(XaiProviderError):
                catalog({"models": []}, query=query)
        revoked = connection()
        revoked.require_secret.side_effect = RuntimeError("private vault detail")
        with (
            patch.object(transport, "run_xai_http_transport_process") as send,
            self.assertRaises(XaiProviderError) as caught,
        ):
            discovery.resolve_account_catalog(
                QUERY, SimpleNamespace(require_bound_connection=lambda: revoked)
            )
        send.assert_not_called()
        self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
