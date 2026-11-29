"""Model cards, secretless options and the scoped account catalogue; no network."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from fixtures import (
    CANONICAL,
    KEY,
    MODEL,
    MODEL_URL,
    PRIVATE,
    card,
    connection,
    context,
    fake_transport,
    text_only_card,
)

from openrouter_provider import api, catalog
from openrouter_provider.transport import OpenRouterHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def listing(*rows):
    return {"data": list(rows), "total_count": len(rows), "links": {"next": None}}


class ModelCardTests(unittest.TestCase):
    def test_lookup_is_one_exact_bounded_get_with_the_scoped_key(self):
        with fake_transport({MODEL_URL: {"data": card()}}) as fake:
            result = catalog.model_card(connection(), MODEL)
        self.assertEqual(result["canonical_slug"], CANONICAL)
        (call,) = fake.calls
        self.assertEqual((call.method, call.url, call.body), ("GET", MODEL_URL, None))
        self.assertEqual((call.timeout, call.max_response_bytes), (10, 1024 * 1024))
        self.assertEqual(call.headers["authorization"], "Bearer " + KEY)

    def test_routers_and_non_chat_models_are_refused_by_card_evidence(self):
        for changed in (
            card(architecture=card()["architecture"] | {"tokenizer": "Router"}),
            card(pricing={"prompt": "-1", "completion": "-1"}),
            card(endpoints=["/api/v1/responses"]),
        ):
            with (
                self.subTest(changed=changed["pricing"], endpoints=changed["endpoints"]),
                fake_transport({MODEL_URL: {"data": changed}}),
                self.assertRaises(OpenRouterHttpTransportError) as raised,
            ):
                catalog.model_card(connection(), MODEL)
            self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_optional_web_search_fields_never_refuse_a_model(self):
        # Shaped like OpenRouter's documented cards: openai/gpt-4o lists
        # web_search_options, anthropic/claude-sonnet-4.5 prices web_search.
        # Both describe a search that runs only when requested, which this
        # plugin never does.
        searchable = card()["supported_parameters"] + ["web_search_options"]
        priced = card()["pricing"] | {"web_search": "0.01"}
        for changed in (
            card(supported_parameters=searchable),
            card(pricing=priced),
            card(supported_parameters=searchable, pricing=priced),
        ):
            with self.subTest(changed=changed), fake_transport({MODEL_URL: {"data": changed}}):
                self.assertEqual(catalog.model_card(connection(), MODEL)["id"], MODEL)
                listed = catalog.catalog_payload({"data": [changed]}, maximum=8)["models"]
                self.assertEqual([row["model_id"] for row in listed], [MODEL])

    def test_unexpected_evidence_shapes_are_unknown_rather_than_refusals(self):
        for changed in (
            card(endpoints=None),
            card(endpoints=[]),
            card(endpoints=[{"path": "/api/v1/responses"}]),
            card(endpoints=["https://openrouter.ai/api/v1/chat/completions"]),
        ):
            with self.subTest(changed=changed), fake_transport({MODEL_URL: {"data": changed}}):
                self.assertEqual(catalog.model_card(connection(), MODEL)["id"], MODEL)

    def test_malformed_cards_fail_closed(self):
        for data in (
            None,
            [],
            card(id="openrouter/auto"),
            card(id=None),
            card(context_length=0),
            card(context_length=True),
            card(context_length="131072"),
            card(canonical_slug=""),
            card(canonical_slug="has space"),
        ):
            with (
                self.subTest(data=data if not isinstance(data, dict) else data.get("id")),
                fake_transport({MODEL_URL: {"data": data}}),
                self.assertRaises(api.OpenRouterProviderError),
            ):
                catalog.model_card(connection(), MODEL)

    def test_context_facts_report_the_routed_envelope_and_canonical_revision_only(self):
        facts = catalog.context_facts(card())
        self.assertEqual(facts["context_window_tokens"], 131072)
        self.assertEqual(facts["model_revision"], CANONICAL)
        self.assertIsNone(facts["output_token_limit"])
        self.assertIsNone(facts["input_token_limit"])
        unknown = catalog.context_facts(card(context_length=None, canonical_slug=None))
        self.assertIsNone(unknown["context_window_tokens"])
        self.assertIsNone(unknown["model_revision"])

    def test_image_support_comes_only_from_declared_input_modalities(self):
        self.assertIs(catalog.image_support(card()), True)
        self.assertIs(catalog.image_support(text_only_card()), False)
        for architecture in (None, {}, {"input_modalities": "image"}, {"input_modalities": [1]}):
            with self.subTest(architecture=architecture):
                self.assertIsNone(catalog.image_support(card(architecture=architecture)))

    def test_response_names_are_bounded_to_this_cards_aliases(self):
        resolved = card(id="example-author/example-model-7b-resolved")
        names = catalog.response_model_ids(resolved, MODEL)
        self.assertEqual(names, {MODEL, "example-author/example-model-7b-resolved", CANONICAL})
        free = catalog.response_model_ids(card(id=MODEL + ":free"), MODEL + ":free")
        self.assertIn(MODEL, free)
        self.assertIn(MODEL + ":free", free)
        self.assertNotIn("example-author/another-model", free)

    def test_effort_is_sent_only_for_an_exact_listed_level(self):
        for effort, reasoning, expected in (
            ("high", card()["reasoning"], {"effort": "high"}),
            ("max", card()["reasoning"], None),
            (None, card()["reasoning"], None),
            ("high", card()["reasoning"] | {"supported_efforts": None}, None),
            ("high", None, None),
        ):
            native = {"model": MODEL}
            with self.subTest(effort=effort, reasoning=reasoning):
                catalog.apply_effort(native, card(reasoning=reasoning), effort)
                self.assertEqual(native.get("reasoning"), expected)


class OptionsTests(unittest.TestCase):
    def test_options_are_pure_with_no_bundled_list_or_default(self):
        ctx = Mock()
        query = SimpleNamespace(requested_model_id=None, max_options=8)
        self.assertEqual(catalog.resolve_model_options(query, ctx)["options"], ())
        for model, availability in (
            (MODEL, "available"),
            ("a-future/model-with-no-plugin-update", "available"),
            ("openrouter/auto", "unavailable"),
            ("@preset/email-copywriter", "unavailable"),
            ("openai/gpt-4o:online", "unavailable"),
            ("perplexity/sonar", "unavailable"),
        ):
            query = SimpleNamespace(requested_model_id=model, max_options=8)
            (option,) = catalog.resolve_model_options(query, ctx)["options"]
            self.assertEqual(
                option, {"model_id": model, "availability": availability, "resolved_target": None}
            )
        self.assertEqual(ctx.mock_calls, [])

    def test_invalid_option_queries_are_rejected(self):
        for query in (
            SimpleNamespace(requested_model_id=None, max_options=0),
            SimpleNamespace(requested_model_id=None, max_options=257),
            SimpleNamespace(requested_model_id=7, max_options=8),
            SimpleNamespace(),
        ):
            with self.subTest(query=query), self.assertRaises(api.OpenRouterProviderError):
                catalog.resolve_model_options(query, Mock())


class AccountCatalogTests(unittest.TestCase):
    def test_one_scoped_bounded_get_returns_only_routable_chat_models(self):
        rows = listing(
            card(),
            card(id="openrouter/auto", pricing={"prompt": "-1", "completion": "-1"}),
            card(id="example-author/router-like", architecture={"tokenizer": "Router"}),
            card(id="example-author/responses-only", endpoints=["/api/v1/responses"]),
            card(id="example-author/odd-capacity", context_length=-5),
            card(id="example-author/odd:batch"),
            card(id="perplexity/sonar", pricing=card()["pricing"] | {"web_search": "0.005"}),
            card(id="example-author/searchable", supported_parameters=["web_search_options"]),
            card(id="example-author/non" + chr(0xE9) + "ascii"),
            card(id="example-author/free-model:free", created=None, context_length=None),
        )
        ctx = context()
        with fake_transport({api.CATALOG_URL: rows}) as fake:
            result = catalog.resolve_account_catalog(QUERY, ctx)
        (call,) = fake.calls
        self.assertEqual((call.method, call.url, call.body), ("GET", api.CATALOG_URL, None))
        self.assertEqual((call.timeout, call.max_response_bytes), (10, 4 * 1024 * 1024))
        ctx.require_bound_connection.assert_called_once_with()
        self.assertEqual(result["provider_id"], api.PROVIDER_ID)
        models = {row["model_id"]: row for row in result["models"]}
        self.assertEqual(
            set(models),
            {MODEL, "example-author/searchable", "example-author/free-model:free"},
        )
        self.assertEqual(models[MODEL]["classification"], "account_available")
        self.assertEqual(models[MODEL]["created_at"], 1764000000)
        self.assertEqual(models[MODEL]["context_facts"]["context_window_tokens"], 131072)
        self.assertIsNone(models["example-author/free-model:free"]["created_at"])
        self.assertNotIn(KEY, repr(result))

    def test_record_limit_is_respected_in_provider_order(self):
        rows = listing(*(card(id=f"example-author/model-{index}") for index in range(300)))
        query = SimpleNamespace(schema_id=QUERY.schema_id, max_models=5)
        with fake_transport({api.CATALOG_URL: rows}):
            result = catalog.resolve_account_catalog(query, context())
        self.assertEqual(
            [row["model_id"] for row in result["models"]],
            [f"example-author/model-{index}" for index in range(5)],
        )

    def test_malformed_catalogues_and_failures_become_one_fixed_unavailable_error(self):
        duplicate = listing(card(), card())
        for answer in (
            duplicate,
            listing("not-an-object"),
            listing(card(id=None)),
            {"data": {}},
            {"data": [card()] * 1001},
            {"error": {"code": 401, "message": PRIVATE}},
            OpenRouterHttpTransportError("timeout"),
            RuntimeError(PRIVATE),
        ):
            with (
                self.subTest(answer=repr(answer)[:40]),
                fake_transport({api.CATALOG_URL: answer}) as fake,
                self.assertRaises(api.OpenRouterProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertEqual(len(fake.calls), 1)
            self.assertNotIn(PRIVATE, str(raised.exception))

    def test_wrong_query_shape_reads_nothing(self):
        ctx = context()
        for query in (
            SimpleNamespace(schema_id="model.provider_options.v1", max_models=8),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
        ):
            with (
                self.subTest(query=query),
                fake_transport({}) as fake,
                self.assertRaises(api.OpenRouterProviderError),
            ):
                catalog.resolve_account_catalog(query, ctx)
            self.assertEqual(fake.calls, [])
        ctx.require_bound_connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
