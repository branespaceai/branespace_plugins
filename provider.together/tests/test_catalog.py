"""Account model evidence and secretless options; no Together request is made."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    MODEL,
    MODELS_URL,
    PRIVATE,
    USER_AGENT,
    card,
    connection,
    context,
    models,
    transport_answer,
    wrapped_models,
)

from together_provider import api, catalog
from together_provider.api import TogetherProviderError
from together_provider.transport import TogetherHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def transported(value):
    return patch.object(
        api, "run_together_http_transport_process", return_value=transport_answer(value)
    )


class CatalogTests(unittest.TestCase):
    def test_account_catalog_uses_scoped_key_one_content_free_get_and_reported_limits(self):
        ctx = context()
        listed = models(
            card("z-lab/z-model"),
            card(MODEL, organization=" padded ", created="yesterday"),
            card("image-lab/picture-model", type="image", context_length=0),
            card("embed-lab/vectors", type="embedding"),
            card("audio-lab/no-window", context_length=None),
            card("zero-lab/zero-window", context_length=0),
            card("untyped-lab/untyped", type=None),
        )
        with transported(listed) as send:
            result = catalog.resolve_account_catalog(QUERY, ctx)
        ctx.require_bound_connection.assert_called_once_with()
        outgoing = send.call_args.args[0]
        self.assertEqual(
            (outgoing.full_url, outgoing.get_method(), outgoing.data), (MODELS_URL, "GET", None)
        )
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(outgoing.get_header("User-agent"), USER_AGENT)
        self.assertEqual(
            send.call_args.kwargs, {"timeout": 10, "max_response_bytes": 8 * 1024 * 1024}
        )
        rows = {row["model_id"]: row for row in result["models"]}
        # Only rows Together types as chat are offered for model.infer.
        self.assertEqual(
            list(rows),
            sorted(["z-lab/z-model", MODEL, "audio-lab/no-window", "zero-lab/zero-window"]),
        )
        self.assertEqual({row["classification"] for row in rows.values()}, {"account_available"})
        self.assertEqual(rows["z-lab/z-model"]["owned_by"], "Synthetic Lab")
        self.assertEqual(rows["z-lab/z-model"]["created_at"], 1733447754)
        self.assertIsNone(rows[MODEL]["owned_by"])
        self.assertIsNone(rows[MODEL]["created_at"])
        facts = rows["z-lab/z-model"]["context_facts"]
        self.assertEqual(facts["context_window_tokens"], 262144)
        # Together reports one shared window and no separate completion cap.
        self.assertIsNone(facts["output_token_limit"])
        self.assertIsNone(facts["model_revision"])
        for unknown in ("audio-lab/no-window", "zero-lab/zero-window"):
            self.assertIsNone(rows[unknown]["context_facts"]["context_window_tokens"])
        self.assertNotIn(PRIVATE, repr(result))

    def test_bare_array_and_list_envelope_are_both_read(self):
        for listed in (models(card()), wrapped_models(card())):
            with self.subTest(shape=type(listed).__name__), transported(listed):
                self.assertEqual(catalog.model_list(connection()), [card()])
                self.assertEqual(catalog.require_model(connection(), MODEL)["id"], MODEL)

    def test_catalog_is_bounded_by_the_query_limit(self):
        with transported(models(*(card(f"lab/model-{index:02}") for index in range(5)))):
            result = catalog.resolve_account_catalog(
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=2), context()
            )
        self.assertEqual(
            [row["model_id"] for row in result["models"]], ["lab/model-00", "lab/model-01"]
        )

    def test_malformed_envelopes_oversized_lists_and_failures_are_one_sanitized_error(self):
        cases = [
            {"object": "model", "data": []},
            {"data": {}},
            {"models": []},
            models(*(card(f"m{index}") for index in range(4097))),
            {"error": {"message": PRIVATE}},
        ]
        for value in cases:
            for read in (
                lambda: catalog.resolve_account_catalog(QUERY, context()),
                lambda: catalog.require_model(connection(), MODEL),
            ):
                with (
                    self.subTest(value=str(value)[:80]),
                    transported(value),
                    self.assertRaises(TogetherProviderError) as raised,
                ):
                    read()
                self.assertNotIn(PRIVATE, str(raised.exception))
        for failure in (TogetherHttpTransportError("rate_or_quota_limited"), RuntimeError(PRIVATE)):
            with (
                patch.object(
                    api, "run_together_http_transport_process", side_effect=failure
                ) as send,
                self.assertRaises(TogetherProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
            send.assert_called_once()

    def test_a_bad_row_fails_closed_for_its_own_model_only(self):
        malformed = {
            "listed twice": lambda model: [card(model), card(model)],
            "boolean window": lambda model: [card(model, context_length=True)],
            "negative window": lambda model: [card(model, context_length=-1)],
            "float window": lambda model: [card(model, context_length=262144.0)],
            "unsafe window": lambda model: [card(model, context_length=2**53)],
            "text window": lambda model: [card(model, context_length="262144")],
            "type": lambda model: [card(model, type=7)],
            "object": lambda model: [card(model, object="endpoint")],
        }
        good = (card("z-lab/z-model"), card("a-lab/a-model"))
        for name, bad in malformed.items():
            value = models(*good, *bad(MODEL))
            with self.subTest(case=name):
                # Another model's bad row changes nothing for the selected one...
                with transported(value):
                    self.assertEqual(
                        catalog.require_model(connection(), "z-lab/z-model")["id"], "z-lab/z-model"
                    )
                    listing = catalog.resolve_account_catalog(QUERY, context())["models"]
                self.assertEqual(
                    [item["model_id"] for item in listing], ["a-lab/a-model", "z-lab/z-model"]
                )
                # ...and the selected model's own bad row fails closed.
                with transported(value), self.assertRaises(TogetherProviderError):
                    catalog.require_model(connection(), MODEL)
        # Rows no valid model ID can select are left out as well.
        value = models(*good, card("model with spaces"), card("x" * 256), "not a row", {"id": [1]})
        with transported(value):
            listing = catalog.resolve_account_catalog(QUERY, context())["models"]
            self.assertEqual(
                catalog.require_model(connection(), "a-lab/a-model")["id"], "a-lab/a-model"
            )
        self.assertEqual([item["model_id"] for item in listing], ["a-lab/a-model", "z-lab/z-model"])

    def test_an_unanswered_model_list_before_dispatch_is_unavailable(self):
        # Nothing has been sent yet, so the outcome is definite, never uncertain.
        for failure, code in (
            ("timeout", "provider_unavailable"),
            ("transport_failed", "provider_unavailable"),
            ("authentication_failed", "authentication_failed"),
            ("rate_or_quota_limited", "rate_or_quota_limited"),
        ):
            with (
                self.subTest(failure=failure),
                patch.object(
                    api,
                    "run_together_http_transport_process",
                    side_effect=TogetherHttpTransportError(failure),
                ),
                self.assertRaises(TogetherHttpTransportError) as raised,
            ):
                catalog.model_list(connection())
            self.assertEqual(raised.exception.failure_code, code)

    def test_invalid_queries_and_revoked_keys_dispatch_nothing(self):
        with patch.object(api, "run_together_http_transport_process") as send:
            for query in (
                SimpleNamespace(schema_id="other", max_models=5),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
            ):
                with self.subTest(query=query), self.assertRaises(TogetherProviderError):
                    catalog.resolve_account_catalog(query, context())
            revoked = connection()
            revoked.require_secret.side_effect = RuntimeError(PRIVATE)
            with self.assertRaises(TogetherProviderError):
                catalog.resolve_account_catalog(QUERY, context(revoked))
            for key in ("", "bad key", "k\x00ey"):
                bad = connection()
                bad.require_secret.return_value = SimpleNamespace(reveal=lambda key=key: key)
                with self.subTest(key=key), self.assertRaises(TogetherProviderError):
                    catalog.resolve_account_catalog(QUERY, context(bad))
            with self.assertRaises(TogetherProviderError):
                catalog.resolve_account_catalog(
                    QUERY, context(connection(base_url="https://evil.invalid"))
                )
        send.assert_not_called()

    def test_secretless_options_have_no_default_model_list_or_connection_access(self):
        ctx = Mock()
        with patch.object(api, "run_together_http_transport_process") as send:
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
                self.assertEqual(result["provider_id"], "ai.branespace.provider.together.default")
            for query in (
                SimpleNamespace(requested_model_id=MODEL, max_options=0),
                SimpleNamespace(requested_model_id=7, max_options=3),
            ):
                with self.assertRaises(TogetherProviderError):
                    catalog.resolve_model_options(query, ctx)
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()

    def test_missing_selected_model_is_resource_unavailable(self):
        with (
            transported(models(card("other/model"))),
            self.assertRaises(TogetherHttpTransportError) as raised,
        ):
            catalog.require_model(connection(), MODEL)
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        # Listing proves availability only; the type is not second-guessed here.
        with transported(models(card(MODEL, type="language"))):
            self.assertEqual(catalog.require_model(connection(), MODEL)["id"], MODEL)

    def test_strict_json_rejects_duplicate_keys_nonfinite_values_and_scalars(self):
        for raw in (b'{"data":[],"data":[]}', b'{"value":NaN}', b'"text"', b"7", b"\xff"):
            with (
                self.subTest(raw=raw),
                patch.object(
                    api, "run_together_http_transport_process", return_value=transport_answer(raw)
                ),
                self.assertRaises(TogetherProviderError),
            ):
                catalog.model_list(connection())


if __name__ == "__main__":
    unittest.main()
