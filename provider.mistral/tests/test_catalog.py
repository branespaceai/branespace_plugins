"""Account model cards and secretless options; synthetic responses only."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import CANONICAL, MODEL, PRIVATE, card, catalog, connection, context

from mistral_provider import api
from mistral_provider import catalog as discovery
from mistral_provider.transport import MistralHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def cards_from(raw):
    with patch.object(discovery, "request_json", return_value=raw):
        return discovery.model_cards(connection())


class ModelCardTests(unittest.TestCase):
    def test_cards_are_validated_and_duplicates_fail_closed(self):
        cards = cards_from(catalog(card(), card("mistral-embed", aliases=(), chat=False)))
        self.assertEqual(sorted(cards), ["mistral-embed", CANONICAL])
        malformed = []
        for change in (
            {"capabilities": None},
            {"capabilities": {"vision": "yes"}},
            {"aliases": "mistral-small-latest"},
            {"aliases": [" padded"]},
            {"max_context_length": 0},
            {"max_context_length": True},
            {"id": "two words"},
            {"object": "file"},
        ):
            malformed.append(catalog(card() | change))
        malformed += [
            catalog(card(), card()),
            {"object": "list", "data": {}},
            {"object": "page", "data": []},
            {"data": [None]},
        ]
        for raw in malformed:
            with self.subTest(raw=raw), self.assertRaises(api.MistralProviderError):
                cards_from(raw)

    def test_exact_card_wins_then_one_unambiguous_alias(self):
        exact = card(MODEL, aliases=(CANONICAL,))
        dated = card()
        self.assertIs(discovery.resolve_card({MODEL: exact, CANONICAL: dated}, MODEL), exact)
        self.assertIs(discovery.resolve_card({CANONICAL: dated}, MODEL), dated)
        twice = {CANONICAL: dated, "mistral-small-2701": card("mistral-small-2701")}
        for cards, model in ((twice, MODEL), ({CANONICAL: dated}, "unlisted-model")):
            with self.assertRaises(MistralHttpTransportError) as raised:
                discovery.resolve_card(cards, model)
            self.assertEqual(raised.exception.failure_code, "resource_unavailable")

    def test_live_capability_flags_gate_chat_and_tools(self):
        for value, tools, allowed in (
            (card(), True, True),
            (card(tools=False), False, True),
            (card(tools=False), True, False),
            (card(chat=False), False, False),
            (card() | {"capabilities": {}}, False, False),
        ):
            with (
                self.subTest(value=value, tools=tools),
                patch.object(discovery, "model_cards", return_value={CANONICAL: value}),
            ):
                if allowed:
                    self.assertIs(discovery.require_card(connection(), MODEL, tools=tools), value)
                else:
                    with self.assertRaises(MistralHttpTransportError) as raised:
                        discovery.require_card(connection(), MODEL, tools=tools)
                    self.assertEqual(raised.exception.failure_code, "resource_unavailable")

    def test_response_aliases_cover_only_the_selected_card(self):
        self.assertEqual(discovery.response_model_ids(card(), MODEL), {MODEL, CANONICAL})
        self.assertEqual(
            discovery.response_model_ids(card("codestral-2508", aliases=()), "codestral-2508"),
            {"codestral-2508"},
        )

    def test_reported_window_is_the_only_context_fact(self):
        facts = discovery.context_facts(card(context=131072))
        self.assertEqual(facts["context_window_tokens"], 131072)
        self.assertIsNone(facts["model_revision"])
        self.assertIsNone(facts["output_token_limit"])
        self.assertIsNone(discovery.context_facts(card(context=None))["context_window_tokens"])


class AccountCatalogTests(unittest.TestCase):
    def test_scoped_catalog_lists_chat_models_without_compatibility_claims(self):
        ctx = context()
        raw = catalog(
            card(),
            card("mistral-embed", aliases=(), chat=False, vision=False, tools=False),
            card("codestral-2508", aliases=("codestral-latest",), context=None),
        )
        with patch.object(
            api, "run_mistral_http_transport_process", return_value=json.dumps(raw).encode()
        ) as send:
            result = discovery.resolve_account_catalog(QUERY, ctx)
            limited = discovery.resolve_account_catalog(
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=1), ctx
            )
        models = result["models"]
        self.assertEqual([row["model_id"] for row in models], ["codestral-2508", CANONICAL])
        self.assertEqual({row["classification"] for row in models}, {"account_available"})
        self.assertEqual(models[1]["context_facts"]["context_window_tokens"], 262144)
        self.assertIsNone(models[0]["context_facts"]["context_window_tokens"])
        self.assertTrue(
            all(row["owned_by"] is None and row["created_at"] is None for row in models)
        )
        self.assertEqual(len(limited["models"]), 1)
        outgoing = send.call_args.args[0]
        self.assertEqual(outgoing.full_url, "https://api.mistral.ai/v1/models")
        self.assertEqual(outgoing.get_method(), "GET")
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(send.call_args.kwargs, {"timeout": 10, "max_response_bytes": 4194304})
        self.assertEqual(ctx.require_bound_connection.call_count, 2)
        self.assertEqual(send.call_count, 2)
        self.assertNotIn(PRIVATE, repr(result))

    def test_failure_is_sanitized_and_never_retried(self):
        for failure in (RuntimeError(PRIVATE), MistralHttpTransportError("rate_or_quota_limited")):
            with (
                self.subTest(failure=failure),
                patch.object(
                    api, "run_mistral_http_transport_process", side_effect=failure
                ) as send,
                self.assertRaises(api.MistralProviderError) as raised,
            ):
                discovery.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
            self.assertIsNone(raised.exception.__cause__)
            self.assertEqual(send.call_count, 1)

    def test_invalid_query_touches_no_connection(self):
        for query in (
            SimpleNamespace(schema_id="other", max_models=5),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
            SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
            SimpleNamespace(),
        ):
            ctx = context()
            with self.subTest(query=query), self.assertRaises(api.MistralProviderError):
                discovery.resolve_account_catalog(query, ctx)
            ctx.require_bound_connection.assert_not_called()


class OptionsTests(unittest.TestCase):
    def test_secretless_options_have_no_bundled_list_and_never_touch_a_connection(self):
        ctx = Mock()
        empty = discovery.resolve_model_options(
            SimpleNamespace(requested_model_id=None, max_options=3), ctx
        )
        self.assertEqual(empty["options"], ())
        explicit = discovery.resolve_model_options(
            SimpleNamespace(requested_model_id="future-model-2701", max_options=3), ctx
        )
        self.assertEqual(
            explicit["options"],
            (
                {
                    "model_id": "future-model-2701",
                    "availability": "available",
                    "resolved_target": None,
                },
            ),
        )
        padded = discovery.resolve_model_options(
            SimpleNamespace(requested_model_id=" padded", max_options=3), ctx
        )
        self.assertEqual(padded["options"][0]["availability"], "unavailable")
        self.assertEqual(ctx.mock_calls, [])
        for query in (
            SimpleNamespace(requested_model_id=None, max_options=0),
            SimpleNamespace(requested_model_id=7, max_options=3),
        ):
            with self.assertRaises(api.MistralProviderError):
                discovery.resolve_model_options(query, ctx)


if __name__ == "__main__":
    unittest.main()
