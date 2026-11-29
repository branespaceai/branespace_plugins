"""Account model evidence and secretless options; no Groq request is made."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import MODEL, MODELS_URL, PRIVATE, card, connection, context, models

from groq_provider import api, catalog
from groq_provider.api import GroqProviderError
from groq_provider.transport import GroqHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def transported(value):
    return patch.object(
        api, "run_groq_http_transport_process", return_value=json.dumps(value).encode()
    )


class CatalogTests(unittest.TestCase):
    def test_account_catalog_uses_scoped_key_one_content_free_get_and_reported_limits(self):
        ctx = context()
        listed = models(
            card("z-model"),
            card(MODEL, owned_by=" padded ", created="yesterday"),
            card("retired", active=False),
            card("audio-model", context_window=None, max_completion_tokens=None),
        )
        with transported(listed) as send:
            result = catalog.resolve_account_catalog(QUERY, ctx)
        ctx.require_bound_connection.assert_called_once_with()
        outgoing = send.call_args.args[0]
        self.assertEqual(
            (outgoing.full_url, outgoing.get_method(), outgoing.data), (MODELS_URL, "GET", None)
        )
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(
            send.call_args.kwargs, {"timeout": 10, "max_response_bytes": 4 * 1024 * 1024}
        )
        rows = {row["model_id"]: row for row in result["models"]}
        self.assertEqual(list(rows), sorted(["audio-model", MODEL, "z-model"]))
        self.assertEqual({row["classification"] for row in rows.values()}, {"account_available"})
        self.assertEqual(rows["z-model"]["owned_by"], "Synthetic Lab")
        self.assertEqual(rows["z-model"]["created_at"], 1733447754)
        self.assertIsNone(rows[MODEL]["owned_by"])
        self.assertIsNone(rows[MODEL]["created_at"])
        facts = rows["z-model"]["context_facts"]
        self.assertEqual(
            (facts["context_window_tokens"], facts["output_token_limit"]), (131072, 32768)
        )
        self.assertIsNone(facts["model_revision"])
        self.assertIsNone(rows["audio-model"]["context_facts"]["context_window_tokens"])
        self.assertNotIn(PRIVATE, repr(result))

    def test_catalog_is_bounded_by_the_query_limit(self):
        with transported(models(*(card(f"model-{index:02}") for index in range(5)))):
            result = catalog.resolve_account_catalog(
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=2), context()
            )
        self.assertEqual([row["model_id"] for row in result["models"]], ["model-00", "model-01"])

    def test_malformed_duplicate_oversized_and_failed_catalogs_are_one_sanitized_error(self):
        cases = [
            models(card(), card()),
            models(card(context_window=True)),
            models(card(max_completion_tokens=0)),
            models(card(active="yes")),
            models(card("model with spaces")),
            {"object": "model", "data": []},
            {"data": {}},
            models(*(card(f"m{index}") for index in range(1025))),
            {"error": {"message": PRIVATE}},
        ]
        for value in cases:
            with (
                self.subTest(value=str(value)[:80]),
                transported(value),
                self.assertRaises(GroqProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
        for failure in (GroqHttpTransportError("rate_or_quota_limited"), RuntimeError(PRIVATE)):
            with (
                patch.object(api, "run_groq_http_transport_process", side_effect=failure) as send,
                self.assertRaises(GroqProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
            send.assert_called_once()

    def test_invalid_queries_and_revoked_keys_dispatch_nothing(self):
        with patch.object(api, "run_groq_http_transport_process") as send:
            for query in (
                SimpleNamespace(schema_id="other", max_models=5),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
            ):
                with self.subTest(query=query), self.assertRaises(GroqProviderError):
                    catalog.resolve_account_catalog(query, context())
            revoked = connection()
            revoked.require_secret.side_effect = RuntimeError(PRIVATE)
            with self.assertRaises(GroqProviderError):
                catalog.resolve_account_catalog(QUERY, context(revoked))
            for key in ("", "bad key", "k\x00ey"):
                bad = connection()
                bad.require_secret.return_value = SimpleNamespace(reveal=lambda key=key: key)
                with self.subTest(key=key), self.assertRaises(GroqProviderError):
                    catalog.resolve_account_catalog(QUERY, context(bad))
            with self.assertRaises(GroqProviderError):
                catalog.resolve_account_catalog(
                    QUERY, context(connection(base_url="https://evil.invalid"))
                )
        send.assert_not_called()

    def test_secretless_options_have_no_default_model_list_or_connection_access(self):
        ctx = Mock()
        with patch.object(api, "run_groq_http_transport_process") as send:
            for requested, expected in (
                (None, ()),
                (
                    MODEL,
                    ({"model_id": MODEL, "availability": "available", "resolved_target": None},),
                ),
                (
                    "bad model",
                    (
                        {
                            "model_id": "bad model",
                            "availability": "unavailable",
                            "resolved_target": None,
                        },
                    ),
                ),
            ):
                result = catalog.resolve_model_options(
                    SimpleNamespace(requested_model_id=requested, max_options=3), ctx
                )
                self.assertEqual(result["options"], expected)
                self.assertEqual(result["provider_id"], "ai.branespace.provider.groq.default")
            for query in (
                SimpleNamespace(requested_model_id=MODEL, max_options=0),
                SimpleNamespace(requested_model_id=7, max_options=3),
            ):
                with self.assertRaises(GroqProviderError):
                    catalog.resolve_model_options(query, ctx)
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()

    def test_missing_or_inactive_selected_model_is_resource_unavailable(self):
        for listed in (models(card("other")), models(card(MODEL, active=False))):
            with transported(listed), self.assertRaises(GroqHttpTransportError) as raised:
                catalog.require_model(connection(), MODEL)
            self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        with transported(models(card(MODEL))):
            self.assertEqual(catalog.require_model(connection(), MODEL)["id"], MODEL)

    def test_strict_json_rejects_duplicate_keys_nonfinite_values_and_non_objects(self):
        for raw in (b'{"data":[],"data":[]}', b'{"value":NaN}', b"[]", b"\xff"):
            with (
                self.subTest(raw=raw),
                patch.object(api, "run_groq_http_transport_process", return_value=raw),
                self.assertRaises(GroqProviderError),
            ):
                catalog.model_cards(connection())


if __name__ == "__main__":
    unittest.main()
