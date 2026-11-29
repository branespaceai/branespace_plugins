import unittest
from copy import deepcopy
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    PRIVATE,
    TEXT_MODEL,
    UNLISTED_MODEL,
    VISION_MODEL,
    context,
    encoded,
    models_list,
)

from deepseek_provider import api, catalog

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def options(model=None, maximum=8):
    return catalog.resolve_model_options(
        SimpleNamespace(requested_model_id=model, max_options=maximum), Mock()
    )


class OptionsTests(unittest.TestCase):
    def test_secretless_options_list_documented_models_or_one_exact_entry(self):
        self.assertEqual(
            [row["model_id"] for row in options()["options"]], [VISION_MODEL, TEXT_MODEL]
        )
        self.assertEqual([row["model_id"] for row in options(maximum=1)["options"]], [VISION_MODEL])
        for model in (UNLISTED_MODEL, "deepseek-v4-flash"):
            rows = options(model)["options"]
            self.assertEqual(
                rows, ({"model_id": model, "availability": "available", "resolved_target": None},)
            )

    def test_options_never_touch_connection_or_vault_and_reject_bad_queries(self):
        resolver_context = Mock()
        catalog.resolve_model_options(
            SimpleNamespace(requested_model_id=None, max_options=3), resolver_context
        )
        self.assertEqual(resolver_context.mock_calls, [])
        for query in (
            SimpleNamespace(requested_model_id=None, max_options=0),
            SimpleNamespace(requested_model_id=None, max_options=True),
            SimpleNamespace(requested_model_id=" padded", max_options=3),
            SimpleNamespace(max_options=3),
        ):
            with self.subTest(query=query), self.assertRaises(api.DeepSeekProviderError):
                catalog.resolve_model_options(query, Mock())


class AccountCatalogTests(unittest.TestCase):
    def resolve(self, listing, query=QUERY):
        ctx = context()
        with patch.object(
            api, "run_deepseek_http_transport_process", return_value=encoded(listing)
        ) as send:
            result = catalog.resolve_account_catalog(query, ctx)
        return result, send, ctx

    def test_scoped_listing_reports_capacity_and_classification_without_compatibility(self):
        listing = models_list()
        listing["data"].insert(0, {"id": "a-newer-model", "object": "model", "owned_by": "x"})
        result, send, ctx = self.resolve(listing)
        rows = {row["model_id"]: row for row in result["models"]}
        self.assertEqual([row["model_id"] for row in result["models"]][-1], "a-newer-model")
        self.assertEqual(rows[VISION_MODEL]["classification"], "recommended")
        self.assertEqual(rows["a-newer-model"]["classification"], "account_available")
        facts = rows[VISION_MODEL]["context_facts"]
        self.assertEqual(facts["context_window_tokens"], 1048576)
        self.assertEqual(facts["output_token_limit"], 393216)
        self.assertIsNone(facts["model_revision"])
        self.assertIsNone(rows["a-newer-model"]["context_facts"]["context_window_tokens"])
        request = send.call_args.args[0]
        self.assertEqual((request.get_method(), request.full_url), ("GET", api.MODELS_URL))
        self.assertEqual(request.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(
            send.call_args.kwargs, {"timeout": 10.0, "max_response_bytes": 4 * 1024 * 1024}
        )
        ctx.require_bound_connection.assert_called_once_with()
        self.assertNotIn(PRIVATE, repr(result))

    def test_listing_is_bounded_by_the_query(self):
        query = SimpleNamespace(schema_id=QUERY.schema_id, max_models=1)
        result, send, _ = self.resolve(models_list(), query)
        self.assertEqual([row["model_id"] for row in result["models"]], [VISION_MODEL])
        send.assert_called_once()

    def test_malformed_listings_fail_with_one_fixed_sanitized_error(self):
        cases = []
        for change in (
            lambda data: data.update(object="models"),
            lambda data: data["data"].append(deepcopy(data["data"][0])),
            lambda data: data["data"][0].update(object="other"),
            lambda data: data["data"][0].update(context_window=True),
            lambda data: data["data"][0].update(max_output_tokens=0),
            lambda data: data["data"][0].update(input_modalities="text"),
            lambda data: data["data"][0].update(effort={"default_level": "high"}),
            lambda data: data["data"][0].update(id="has space"),
            lambda data: data.update(
                data=[{"id": f"m{i}", "object": "model"} for i in range(1025)]
            ),
        ):
            value = models_list()
            change(value)
            cases.append(value)
        for listing in cases:
            with self.assertRaises(api.DeepSeekProviderError) as raised:
                self.resolve(listing)
            self.assertEqual(str(raised.exception), "provider catalog unavailable")

    def test_transport_failure_and_bad_queries_are_sanitized_and_not_retried(self):
        with (
            patch.object(
                api, "run_deepseek_http_transport_process", side_effect=RuntimeError(PRIVATE)
            ) as send,
            self.assertRaises(api.DeepSeekProviderError) as raised,
        ):
            catalog.resolve_account_catalog(QUERY, context())
        self.assertNotIn(PRIVATE, str(raised.exception))
        send.assert_called_once()
        for query in (
            SimpleNamespace(schema_id="other", max_models=3),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
        ):
            with self.assertRaises(api.DeepSeekProviderError):
                catalog.resolve_account_catalog(query, context())


class EvidenceTests(unittest.TestCase):
    def test_image_support_is_known_only_from_listed_modalities(self):
        vision, text = models_list()["data"]
        self.assertIs(catalog.image_support(vision), True)
        self.assertIs(catalog.image_support(text), False)
        self.assertIsNone(catalog.image_support({"id": "x", "object": "model"}))
        self.assertIsNone(catalog.image_support(None))

    def test_effort_is_sent_only_where_the_listing_covers_the_level(self):
        card = models_list()["data"][0]
        fields = partial(catalog.effort_fields, VISION_MODEL)
        self.assertEqual(fields(card, "high"), {"reasoning_effort": "high"})
        self.assertEqual(fields(card, "max"), {"reasoning_effort": "max"})
        self.assertEqual(fields(card, "none"), {"thinking": {"type": "disabled"}})
        for effort in ("minimal", "medium", "xhigh", None):
            self.assertEqual(fields(card, effort), {})
        for unknown in (None, {"id": VISION_MODEL, "object": "model"}):
            self.assertEqual(fields(unknown, "high"), {})

    def test_none_turns_thinking_off_only_where_evidence_covers_the_model(self):
        disabled = {"thinking": {"type": "disabled"}}
        bare = {"id": UNLISTED_MODEL, "object": "model"}
        listed = bare | {"effort": {"supported_levels": ["high"]}}
        for model, card, expected in (
            # DeepSeek's models page documents both thinking modes for these IDs.
            (VISION_MODEL, None, disabled),
            (TEXT_MODEL, {"id": TEXT_MODEL, "object": "model"}, disabled),
            # A listed effort object marks a thinking model; none is never listed.
            (UNLISTED_MODEL, listed, disabled),
            # No evidence: send nothing and leave the model's own default.
            (UNLISTED_MODEL, None, {}),
            (UNLISTED_MODEL, bare, {}),
        ):
            with self.subTest(model=model, card=card):
                self.assertEqual(catalog.effort_fields(model, card, "none"), expected)


if __name__ == "__main__":
    unittest.main()
