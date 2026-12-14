"""Router model evidence, routes and secretless options; no Hugging Face request is made."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    CAPTURED,
    MIXED_MODEL,
    MODEL,
    MODELS_URL,
    PRIVATE,
    TOOL_MODEL,
    USER_AGENT,
    connection,
    context,
    entry,
    listed,
    models,
    row,
    transport_answer,
)

from huggingface_provider import api, catalog
from huggingface_provider.api import HuggingFaceProviderError, split_model_id
from huggingface_provider.transport import HuggingFaceHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def transported(value):
    return patch.object(
        api, "run_huggingface_http_transport_process", return_value=transport_answer(value)
    )


def facts(model, value=None):
    # The limits preparation reports for a routable ID: its route's.
    with transported(listed() if value is None else value):
        _, entries = catalog.model_route(connection(), model)
    payload = catalog.context_facts(entries)
    return payload["context_window_tokens"], payload["output_token_limit"]


class CatalogTests(unittest.TestCase):
    def test_the_captured_list_is_read_with_one_scoped_content_free_get(self):
        ctx = context()
        with transported(CAPTURED) as send:
            result = catalog.resolve_account_catalog(QUERY, ctx)
        ctx.require_bound_connection.assert_called_once_with()
        outgoing = send.call_args.args[0]
        self.assertEqual(
            (outgoing.full_url, outgoing.get_method(), outgoing.data), (MODELS_URL, "GET", None)
        )
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(outgoing.get_header("User-agent"), USER_AGENT)
        self.assertEqual(
            send.call_args.kwargs, {"timeout": 15, "max_response_bytes": 16 * 1024 * 1024}
        )
        rows = {item["model_id"]: item for item in result["models"]}
        self.assertEqual(list(rows), sorted(item["id"] for item in CAPTURED["data"]))
        self.assertEqual({item["classification"] for item in rows.values()}, {"account_available"})
        self.assertEqual(rows[TOOL_MODEL]["owned_by"], "deepseek-ai")
        self.assertEqual(rows[TOOL_MODEL]["created_at"], 1789006678)
        # The unpinned ID: the smallest window and completion cap any listed
        # provider reported on 2026-12-05 (every one was live).
        expected = {
            TOOL_MODEL: (1000000, 262144),
            MIXED_MODEL: (24000, 8192),
            "Gryphe/MythoMax-L2-13b": (4096, 3686),
            "Qwen/Qwen3-32B": (20000, 16384),
            "google/gemma-3-27b-it": (110000, 16384),
            "thinkingmachines/Inkling": (524288, 262144),
        }
        for model, (window, output) in expected.items():
            with self.subTest(model=model):
                reported = rows[model]["context_facts"]
                self.assertEqual(
                    (reported["context_window_tokens"], reported["output_token_limit"]),
                    (window, output),
                )
                self.assertIsNone(reported["model_revision"])
        self.assertNotIn(PRIVATE, repr(result))

    def test_unpinned_and_policy_ids_use_every_listed_provider_and_a_pin_uses_its_own(self):
        for model in (MIXED_MODEL, MIXED_MODEL + ":fastest", MIXED_MODEL + ":cheapest"):
            with self.subTest(model=model):
                self.assertEqual(facts(model), (24000, 8192))
        self.assertEqual(facts(MIXED_MODEL + ":akashml"), (131072, 128000))
        self.assertEqual(facts(MIXED_MODEL + ":cloudflare"), (24000, 21600))
        with transported(CAPTURED):
            _, entries = catalog.model_route(connection(), MIXED_MODEL)
        self.assertEqual(len(entries), 7)

    def test_an_unpinned_id_needs_a_live_provider_and_a_pin_must_be_live(self):
        value = models(
            row(
                MODEL,
                entry("big", context_length=200000, max_completion_tokens=50000),
                entry("down", status="error", context_length=8000, max_completion_tokens=1000),
                entry("staged", status="staging", context_length=4000),
            )
        )
        # Every listed provider is in the unpinned route, whatever its status.
        self.assertEqual(facts(MODEL, value), (4000, 1000))
        self.assertEqual(facts(MODEL + ":big", value), (200000, 50000))
        for model, code in (
            (MODEL + ":down", "provider_unavailable"),
            (MODEL + ":staged", "provider_unavailable"),
            (MODEL + ":absent", "resource_unavailable"),
        ):
            with (
                self.subTest(model=model),
                transported(value),
                self.assertRaises(HuggingFaceHttpTransportError) as raised,
            ):
                catalog.model_route(connection(), model)
            self.assertEqual(raised.exception.failure_code, code)
        nothing_live = models(row(MODEL, entry("down", status="error")))
        with (
            transported(nothing_live),
            self.assertRaises(HuggingFaceHttpTransportError) as raised,
        ):
            catalog.model_route(connection(), MODEL)
        self.assertEqual(raised.exception.failure_code, "provider_unavailable")
        with transported(nothing_live):
            self.assertEqual(catalog.resolve_account_catalog(QUERY, context())["models"], ())

    def test_unlisted_models_and_provider_spellings_are_never_routed(self):
        # The list spells Fireworks "fireworks-ai"; the providers page's ":fireworks"
        # and providers that do not serve the model are refused before sending.
        for model in (
            "unlisted-lab/unlisted-model",
            TOOL_MODEL + ":fireworks",
            TOOL_MODEL + ":novita",
            TOOL_MODEL + ":online",
            TOOL_MODEL.lower(),
        ):
            with (
                self.subTest(model=model),
                transported(CAPTURED),
                self.assertRaises(HuggingFaceHttpTransportError) as raised,
            ):
                catalog.model_route(connection(), model)
            self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        self.assertEqual(facts(TOOL_MODEL + ":fireworks-ai"), (1048576, 943718))

    def test_a_provider_without_a_reported_limit_is_not_counted(self):
        # The smallest limit any counted provider reports; omitted, null or 0 is no report.
        for missing in ({"context_length": None}, {"context_length": 0}):
            value = models(row(MODEL, entry("a"), entry("b", **missing)))
            with self.subTest(missing=missing):
                self.assertEqual(facts(MODEL, value), (262144, 65536))
                self.assertEqual(facts(MODEL + ":b", value), (None, 65536))
        value = models(
            row(
                MODEL,
                entry("a", context_length=100000, max_completion_tokens=None),
                entry("b", context_length=None, max_completion_tokens=8000),
                entry("c", context_length=150000, max_completion_tokens=0),
            )
        )
        self.assertEqual(facts(MODEL, value), (100000, 8000))
        # Unknown only when no counted provider reports that limit.
        sparse = entry("c")
        for name in ("context_length", "max_completion_tokens", "supports_tools"):
            del sparse[name]
        self.assertEqual(facts(MODEL, models(row(MODEL, sparse))), (None, None))
        value = models(row(MODEL, sparse, entry("d", context_length=0)))
        self.assertEqual(facts(MODEL, value), (None, 65536))

    def test_features_count_only_when_every_provider_in_the_route_reports_them(self):
        with transported(CAPTURED):
            rows = catalog.catalog_rows(catalog.model_list(connection()))
        mixed = rows[MIXED_MODEL]
        everything = catalog.route(mixed, None)
        self.assertFalse(catalog.route_supports(everything, "supports_tools"))
        self.assertFalse(catalog.route_supports(everything, "supports_structured_output"))
        pinned = catalog.route(mixed, "akashml")
        self.assertTrue(catalog.route_supports(pinned, "supports_tools"))
        self.assertTrue(catalog.route_supports(pinned, "supports_structured_output"))
        tool_route = catalog.route(rows[TOOL_MODEL], None)
        self.assertEqual(len(tool_route), 18)
        self.assertTrue(catalog.route_supports(tool_route, "supports_tools"))
        self.assertFalse(catalog.route_supports([entry(supports_tools=None)], "supports_tools"))
        self.assertFalse(catalog.route_supports([], "supports_tools"))
        self.assertTrue(catalog.image_input(rows[TOOL_MODEL]))
        self.assertFalse(catalog.image_input(mixed))
        self.assertFalse(catalog.image_input(row(MODEL, architecture={})))

    def test_catalog_is_bounded_by_the_query_limit(self):
        with transported(models(*(row(f"lab/model-{index:02}") for index in range(5)))):
            result = catalog.resolve_account_catalog(
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=2), context()
            )
        self.assertEqual(
            [item["model_id"] for item in result["models"]], ["lab/model-00", "lab/model-01"]
        )

    def test_malformed_envelopes_oversized_lists_and_failures_are_one_sanitized_error(self):
        cases = [
            models(row(), object="model"),
            {"data": {}},
            {"object": "list"},
            [row()],
            models(*(row(f"lab/m{index}") for index in range(4097))),
            {"error": {"message": PRIVATE}},
            {"error": "Chat completion model not found"},
        ]
        for value in cases:
            for read in (
                lambda: catalog.resolve_account_catalog(QUERY, context()),
                lambda: catalog.model_route(connection(), MODEL),
            ):
                with (
                    self.subTest(value=str(value)[:80]),
                    transported(value),
                    self.assertRaises(HuggingFaceProviderError) as raised,
                ):
                    read()
                self.assertNotIn(PRIVATE, str(raised.exception))
        for failure in (
            HuggingFaceHttpTransportError("rate_or_quota_limited"),
            RuntimeError(PRIVATE),
        ):
            with (
                patch.object(
                    api, "run_huggingface_http_transport_process", side_effect=failure
                ) as send,
                self.assertRaises(HuggingFaceProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
            send.assert_called_once()

    def test_a_bad_row_fails_closed_for_its_own_model_only(self):
        many = [entry(f"p{index}") for index in range(257)]
        malformed = {
            "listed twice": lambda model: [row(model), row(model)],
            "provider listed twice": lambda model: [row(model, entry("a"), entry("a"))],
            "uppercase provider": lambda model: [row(model, entry("Upper"))],
            "underscore provider": lambda model: [row(model, entry("fire_works"))],
            "slash provider": lambda model: [row(model, entry("lab/provider"))],
            "status": lambda model: [row(model, entry("a", status=None))],
            "boolean window": lambda model: [row(model, entry("a", context_length=True))],
            "negative window": lambda model: [row(model, entry("a", context_length=-1))],
            "float window": lambda model: [row(model, entry("a", context_length=262144.0))],
            "unsafe window": lambda model: [row(model, entry("a", context_length=2**53))],
            "text window": lambda model: [row(model, entry("a", context_length="262144"))],
            "float cap": lambda model: [row(model, entry("a", max_completion_tokens=1.5))],
            "text flag": lambda model: [row(model, entry("a", supports_tools="true"))],
            "too many providers": lambda model: [row(model, *many)],
            "architecture": lambda model: [row(model, architecture="text")],
            "modalities": lambda model: [row(model, architecture={"input_modalities": "x"})],
            "providers": lambda model: [row(model, providers={})],
            "object": lambda model: [row(model, object="endpoint")],
        }
        expected = sorted(item["id"] for item in CAPTURED["data"])
        for name, bad in malformed.items():
            value = models(*CAPTURED["data"], *bad(MODEL))
            with self.subTest(case=name):
                # Another model's bad row changes nothing for the selected one...
                self.assertEqual(facts(MIXED_MODEL, value), (24000, 8192))
                with transported(value):
                    listing = catalog.resolve_account_catalog(QUERY, context())["models"]
                self.assertEqual([item["model_id"] for item in listing], expected)
                # ...and the selected model's own bad row sends nothing.
                with transported(value), self.assertRaises(HuggingFaceProviderError):
                    catalog.model_route(connection(), MODEL)
        # Rows no model ID can select: a :free variant, a 97-character namespace.
        unselectable = (
            row(TOOL_MODEL + ":free"),
            row("n" * 97 + "/model"),
            row("model with spaces"),
            row("no-namespace"),
            "not a row",
            {"id": ["not", "text"]},
        )
        value = models(*CAPTURED["data"], *unselectable)
        self.assertEqual(facts(TOOL_MODEL, value), (1000000, 262144))
        with transported(value):
            listing = catalog.resolve_account_catalog(QUERY, context())["models"]
        self.assertEqual([item["model_id"] for item in listing], expected)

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
                    "run_huggingface_http_transport_process",
                    side_effect=HuggingFaceHttpTransportError(failure),
                ),
                self.assertRaises(HuggingFaceHttpTransportError) as raised,
            ):
                catalog.model_list(connection())
            self.assertEqual(raised.exception.failure_code, code)

    def test_invalid_queries_and_revoked_tokens_dispatch_nothing(self):
        with patch.object(api, "run_huggingface_http_transport_process") as send:
            for query in (
                SimpleNamespace(schema_id="other", max_models=5),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
            ):
                with self.subTest(query=query), self.assertRaises(HuggingFaceProviderError):
                    catalog.resolve_account_catalog(query, context())
            revoked = connection()
            revoked.require_secret.side_effect = RuntimeError(PRIVATE)
            with self.assertRaises(HuggingFaceProviderError):
                catalog.resolve_account_catalog(QUERY, context(revoked))
            for token in ("", "bad token", "t\x00ken"):
                bad = connection()
                bad.require_secret.return_value = SimpleNamespace(reveal=lambda token=token: token)
                with self.subTest(token=token), self.assertRaises(HuggingFaceProviderError):
                    catalog.resolve_account_catalog(QUERY, context(bad))
            with self.assertRaises(HuggingFaceProviderError):
                catalog.resolve_account_catalog(
                    QUERY, context(connection(base_url="https://evil.invalid"))
                )
            with self.assertRaises(HuggingFaceProviderError):
                catalog.model_route(connection(), "bad model")
        send.assert_not_called()

    def test_model_id_forms(self):
        for value, expected in (
            (TOOL_MODEL, (TOOL_MODEL, None)),
            (TOOL_MODEL + ":fastest", (TOOL_MODEL, "fastest")),
            (TOOL_MODEL + ":cheapest", (TOOL_MODEL, "cheapest")),
            (TOOL_MODEL + ":fireworks-ai", (TOOL_MODEL, "fireworks-ai")),
            ("Qwen/Qwen3-32B:together", ("Qwen/Qwen3-32B", "together")),
            ("a_b/c.d-e_9", ("a_b/c.d-e_9", None)),
        ):
            with self.subTest(value=value):
                self.assertEqual(split_model_id(value), expected)
        for value in (
            None,
            7,
            "",
            "no-namespace",
            "a/b/c",
            "/model",
            "lab/",
            "-lab/model",
            "lab/model-",
            "lab/model.",
            "lab/mo del",
            "lab/model:",
            "lab/model:Fireworks",
            "lab/model:fire_works",
            "lab/model:-x",
            "lab/model:x-",
            "lab/model:fastest:together",
            "lab/model:together:fastest",
            "lab/model@main",
            "lab/" + "m" * 97,
            "lab/model:" + "p" * 65,
            "lab/model\u00e9",
            "lab/*",
        ):
            with self.subTest(value=value):
                self.assertIsNone(split_model_id(value))

    def test_secretless_options_have_no_default_model_list_or_connection_access(self):
        ctx = Mock()
        with patch.object(api, "run_huggingface_http_transport_process") as send:
            for requested, availability in (
                (MODEL, "available"),
                (TOOL_MODEL + ":together", "available"),
                (TOOL_MODEL + ":cheapest", "available"),
                ("bad model", "unavailable"),
                ("lab/model:Upper", "unavailable"),
            ):
                result = catalog.resolve_model_options(
                    SimpleNamespace(requested_model_id=requested, max_options=3), ctx
                )
                self.assertEqual(
                    result["options"],
                    (
                        {
                            "model_id": requested,
                            "availability": availability,
                            "resolved_target": None,
                        },
                    ),
                )
                self.assertEqual(
                    result["provider_id"], "ai.branespace.provider.huggingface.default"
                )
            empty = catalog.resolve_model_options(
                SimpleNamespace(requested_model_id=None, max_options=3), ctx
            )
            self.assertEqual(empty["options"], ())
            for query in (
                SimpleNamespace(requested_model_id=MODEL, max_options=0),
                SimpleNamespace(requested_model_id=7, max_options=3),
            ):
                with self.assertRaises(HuggingFaceProviderError):
                    catalog.resolve_model_options(query, ctx)
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()

    def test_strict_json_rejects_duplicate_keys_nonfinite_values_and_scalars(self):
        for raw in (b'{"data":[],"data":[]}', b'{"value":NaN}', b'"text"', b"7", b"\xff"):
            with (
                self.subTest(raw=raw),
                patch.object(
                    api,
                    "run_huggingface_http_transport_process",
                    return_value=transport_answer(raw),
                ),
                self.assertRaises(HuggingFaceProviderError),
            ):
                catalog.model_list(connection())


if __name__ == "__main__":
    unittest.main()
