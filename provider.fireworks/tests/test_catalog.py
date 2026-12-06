"""Model cards, the serverless catalog and secretless options; no Fireworks request is made."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    CATALOG_URL,
    MODEL,
    MODEL_URL_PREFIX,
    OTHER_ACCOUNT_MODEL,
    PRIVATE,
    USER_AGENT,
    card,
    connection,
    context,
    models,
    transport_answer,
)

from fireworks_provider import api, catalog
from fireworks_provider.api import FireworksProviderError
from fireworks_provider.transport import FireworksHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)
CREATOR = "private-creator@example.invalid"
REFUSED_IDS = (
    "glm-5p3",
    "auto",
    "claude-opus-5-5",
    "fireworks/glm-5p3",
    "accounts/fireworks/routers/auto",
    "accounts/fireworks/routers/kimi-k3-us",
    "accounts/fireworks/routers/glm-5p3-flex",
    "accounts/fireworks/deployments/abc123",
    "accounts/fireworks/models/glm-5p3#accounts/me/deployments/abc123",
    "accounts/Fireworks/models/glm-5p3",
    "accounts/fireworks/models/GLM-5p3",
    "accounts/fireworks/models/glm-5p3-",
    "accounts/fireworks/models/5p3",
    "accounts/fireworks/models/" + "a" * 64,
    "accounts/fireworks/models/glm-5p3/versions/1",
    "accounts/fireworks/models/glm-5p3?readMask=name",
    "accounts/fireworks/models/glm_5p3",
    "accounts/fireworks/models/glm-5p3\n",
    "",
    None,
)


def transported(value):
    return patch.object(
        api, "run_fireworks_http_transport_process", return_value=transport_answer(value)
    )


class CatalogTests(unittest.TestCase):
    def test_account_catalog_uses_scoped_key_one_content_free_get_and_reported_limits(self):
        ctx = context()
        listed = models(
            card("accounts/fireworks/models/z-model"),
            card(MODEL, createTime="yesterday"),
            card("accounts/fireworks/models/image-model", conversationConfig=None),
            card("accounts/fireworks/models/uploading", state="UPLOADING"),
            card("accounts/fireworks/models/no-window", contextLength=None),
            card("accounts/fireworks/models/zero-window", contextLength=0),
            card("accounts/fireworks/models/unspecified", state=None),
            card("accounts/fireworks/models/off-serverless", supportsServerless=False),
        )
        with transported(listed) as send:
            result = catalog.resolve_account_catalog(QUERY, ctx)
        ctx.require_bound_connection.assert_called_once_with()
        outgoing = send.call_args.args[0]
        self.assertEqual(
            (outgoing.full_url, outgoing.get_method(), outgoing.data), (CATALOG_URL, "GET", None)
        )
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(outgoing.get_header("User-agent"), USER_AGENT)
        self.assertEqual(
            send.call_args.kwargs, {"timeout": 20, "max_response_bytes": 16 * 1024 * 1024}
        )
        rows = {row["model_id"]: row for row in result["models"]}
        # Only chat-enabled, servable serverless rows are offered for model.infer.
        self.assertEqual(
            list(rows),
            sorted(
                [
                    "accounts/fireworks/models/z-model",
                    MODEL,
                    "accounts/fireworks/models/no-window",
                    "accounts/fireworks/models/zero-window",
                    "accounts/fireworks/models/unspecified",
                ]
            ),
        )
        self.assertEqual({row["classification"] for row in rows.values()}, {"account_available"})
        self.assertEqual({row["owned_by"] for row in rows.values()}, {"fireworks"})
        self.assertEqual(rows["accounts/fireworks/models/z-model"]["created_at"], 1793534400)
        self.assertIsNone(rows[MODEL]["created_at"])
        facts = rows["accounts/fireworks/models/z-model"]["context_facts"]
        self.assertEqual(facts["context_window_tokens"], 262144)
        # Fireworks reports one shared window and no separate completion cap.
        self.assertIsNone(facts["output_token_limit"])
        self.assertIsNone(facts["model_revision"])
        for unknown in ("no-window", "zero-window"):
            row = rows["accounts/fireworks/models/" + unknown]
            self.assertIsNone(row["context_facts"]["context_window_tokens"])
        self.assertNotIn(PRIVATE, repr(result))
        # The list carries creator e-mail addresses; none is ever surfaced.
        self.assertNotIn(CREATOR, repr(result))

    def test_list_pages_are_read_as_documented(self):
        full = [f"accounts/fireworks/models/m{index}" for index in range(200)]
        for page, expected in (
            ({}, []),
            (models(), []),
            (models(card(), nextPageToken="next-page"), [MODEL]),
            ({"models": [card()]}, [MODEL]),
            (models(*map(card, full)), full),
        ):
            with self.subTest(page=str(page)[:60]), transported(page):
                rows = catalog.catalog_page(connection())
                self.assertEqual(list(catalog.catalog_cards(rows)), expected)

    def test_catalog_is_bounded_by_the_query_limit(self):
        listed = models(*(card(f"accounts/fireworks/models/model-{index}") for index in range(5)))
        with transported(listed):
            result = catalog.resolve_account_catalog(
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=2), context()
            )
        self.assertEqual(
            [row["model_id"] for row in result["models"]],
            ["accounts/fireworks/models/model-0", "accounts/fireworks/models/model-1"],
        )

    def test_a_creation_time_counts_only_with_its_timezone(self):
        # A timestamp without an offset is never read as local time.
        times = {
            "accounts/fireworks/models/utc": "2026-11-01T12:00:00Z",
            "accounts/fireworks/models/offset": "2026-11-01T14:00:00+02:00",
            "accounts/fireworks/models/naive": "2026-11-01T12:00:00.123456",
        }
        listed = models(*(card(model, createTime=value) for model, value in times.items()))
        with transported(listed):
            result = catalog.resolve_account_catalog(QUERY, context())
        self.assertEqual(
            {row["model_id"]: row["created_at"] for row in result["models"]},
            {
                "accounts/fireworks/models/naive": None,
                "accounts/fireworks/models/offset": 1793534400,
                "accounts/fireworks/models/utc": 1793534400,
            },
        )

    def test_malformed_oversized_and_failed_pages_are_one_sanitized_error(self):
        # The page's shape and its 200-row bound apply to the whole page, good rows or not.
        cases = [
            {"models": {}},
            models(card(), nextPageToken=7),
            models(card(), totalSize=-1),
            models(card(), totalSize="2"),
            models(card(), totalSize=2**53),
            models(*(card(f"accounts/fireworks/models/m{index}") for index in range(201))),
            {"error": {"message": PRIVATE}},
            [card()],
        ]
        for value in cases:
            with (
                self.subTest(value=str(value)[:80]),
                transported(value),
                self.assertRaises(FireworksProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
        for failure in (
            FireworksHttpTransportError("rate_or_quota_limited"),
            RuntimeError(PRIVATE),
        ):
            with (
                patch.object(
                    api, "run_fireworks_http_transport_process", side_effect=failure
                ) as send,
                self.assertRaises(FireworksProviderError) as raised,
            ):
                catalog.resolve_account_catalog(QUERY, context())
            self.assertNotIn(PRIVATE, str(raised.exception))
            send.assert_called_once()

    def test_a_bad_or_repeated_row_is_left_out_of_the_catalog_only(self):
        malformed = {
            "boolean window": {"contextLength": True},
            "negative window": {"contextLength": -1},
            "float window": {"contextLength": 262144.0},
            "unsafe window": {"contextLength": 2**53},
            "text window": {"contextLength": "262144"},
            "state": {"state": 7},
            "tool flag": {"supportsTools": "yes"},
            "image flag": {"supportsImageInput": 1},
            "serverless flag": {"supportsServerless": "true"},
            "chat configuration": {"conversationConfig": "jinja"},
        }
        cases = {name: [card(MODEL, **fields)] for name, fields in malformed.items()}
        cases["listed twice"] = [card(MODEL), card(MODEL)]
        cases["listed twice, once malformed"] = [card(MODEL), card(MODEL, state=7)]
        # Rows no valid model resource name can select are left out as well.
        cases["not a resource name"] = [
            card("glm-5p3"),
            card("accounts/fireworks/routers/auto"),
            card(name=None),
            "not a row",
            {"name": [1]},
        ]
        names = ("accounts/fireworks/models/z-model", "accounts/fireworks/models/a-model")
        for name, bad in cases.items():
            with self.subTest(case=name):
                with transported(models(*bad, *map(card, names))):
                    listing = catalog.resolve_account_catalog(QUERY, context())["models"]
                self.assertEqual([item["model_id"] for item in listing], sorted(names))
        # Inference never reads the list: it reads the selected model's own Get
        # Model card, where the same faults still fail closed.
        for name, fields in malformed.items():
            with (
                self.subTest(card=name),
                transported(card(MODEL, **fields)),
                self.assertRaises(FireworksProviderError),
            ):
                catalog.model_card(connection(), MODEL)

    def test_get_model_reads_exactly_the_selected_resource(self):
        for model in (MODEL, OTHER_ACCOUNT_MODEL):
            with self.subTest(model=model), transported(card(model)) as send:
                self.assertEqual(catalog.model_card(connection(), model)["name"], model)
            outgoing = send.call_args.args[0]
            self.assertEqual(
                (outgoing.full_url, outgoing.get_method(), outgoing.data),
                (MODEL_URL_PREFIX + model, "GET", None),
            )
            self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
            self.assertEqual(outgoing.get_header("User-agent"), USER_AGENT)
            self.assertEqual(
                send.call_args.kwargs, {"timeout": 10, "max_response_bytes": 4 * 1024 * 1024}
            )

    def test_card_evidence_decides_readiness_and_tool_support(self):
        for state in ("UPLOADING", "VALIDATING", "FAILED", "A_FUTURE_STATE"):
            with (
                self.subTest(state=state),
                transported(card(state=state)),
                self.assertRaises(FireworksHttpTransportError) as raised,
            ):
                catalog.model_card(connection(), MODEL)
            self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        for state in ("READY", "STATE_UNSPECIFIED", None):
            with self.subTest(state=state), transported(card(state=state)):
                catalog.model_card(connection(), MODEL)
        # A tool round needs the card's own supportsTools; omitted is not a claim.
        for flag in (False, None):
            with (
                self.subTest(supports_tools=flag),
                transported(card(supportsTools=flag)),
                self.assertRaises(FireworksHttpTransportError) as raised,
            ):
                catalog.model_card(connection(), MODEL, tools=True)
            self.assertEqual(raised.exception.failure_code, "request_rejected")
        with transported(card(supportsTools=False)):
            catalog.model_card(connection(), MODEL)
        self.assertFalse(catalog.image_support(card(supportsImageInput=None)))
        self.assertFalse(catalog.image_support(card(supportsImageInput=False)))
        self.assertTrue(catalog.image_support(card(supportsImageInput=True)))
        # The card must describe the requested resource and nothing else.
        for other in (card(OTHER_ACCOUNT_MODEL), card(name=None), ["not", "a", "card"]):
            with (
                self.subTest(other=str(other)[:60]),
                transported(other),
                self.assertRaises(FireworksProviderError),
            ):
                catalog.model_card(connection(), MODEL)

    def test_an_unanswered_card_read_before_dispatch_is_unavailable(self):
        # Nothing has been sent yet, so the outcome is definite, never uncertain.
        for failure, code in (
            ("timeout", "provider_unavailable"),
            ("transport_failed", "provider_unavailable"),
            ("authentication_failed", "authentication_failed"),
            ("resource_unavailable", "resource_unavailable"),
            ("rate_or_quota_limited", "rate_or_quota_limited"),
        ):
            with (
                self.subTest(failure=failure),
                patch.object(
                    api,
                    "run_fireworks_http_transport_process",
                    side_effect=FireworksHttpTransportError(failure),
                ),
                self.assertRaises(FireworksHttpTransportError) as raised,
            ):
                catalog.model_card(connection(), MODEL)
            self.assertEqual(raised.exception.failure_code, code)

    def test_ids_other_than_one_model_resource_never_reach_the_network(self):
        with patch.object(api, "run_fireworks_http_transport_process") as send:
            for model in REFUSED_IDS:
                with self.subTest(model=model), self.assertRaises(FireworksProviderError):
                    catalog.model_card(connection(), model)
        send.assert_not_called()
        for model in (MODEL, OTHER_ACCOUNT_MODEL, "accounts/a/models/b", "accounts/x1/models/y-2"):
            self.assertTrue(api.valid_model_id(model))

    def test_invalid_queries_and_revoked_keys_dispatch_nothing(self):
        with patch.object(api, "run_fireworks_http_transport_process") as send:
            for query in (
                SimpleNamespace(schema_id="other", max_models=5),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=0),
                SimpleNamespace(schema_id=QUERY.schema_id, max_models=257),
            ):
                with self.subTest(query=query), self.assertRaises(FireworksProviderError):
                    catalog.resolve_account_catalog(query, context())
            revoked = connection()
            revoked.require_secret.side_effect = RuntimeError(PRIVATE)
            with self.assertRaises(FireworksProviderError):
                catalog.resolve_account_catalog(QUERY, context(revoked))
            for key in ("", "bad key", "k\x00ey"):
                bad = connection()
                bad.require_secret.return_value = SimpleNamespace(reveal=lambda key=key: key)
                with self.subTest(key=key), self.assertRaises(FireworksProviderError):
                    catalog.resolve_account_catalog(QUERY, context(bad))
            with self.assertRaises(FireworksProviderError):
                catalog.resolve_account_catalog(
                    QUERY, context(connection(base_url="https://evil.invalid"))
                )
        send.assert_not_called()

    def test_secretless_options_have_no_default_model_list_or_connection_access(self):
        ctx = Mock()
        with patch.object(api, "run_fireworks_http_transport_process") as send:
            for requested, expected in (
                (None, ()),
                (
                    MODEL,
                    ({"model_id": MODEL, "availability": "available", "resolved_target": None},),
                ),
                (
                    "glm-5p3",
                    (
                        {
                            "model_id": "glm-5p3",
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
                self.assertEqual(result["provider_id"], "ai.branespace.provider.fireworks.default")
            for query in (
                SimpleNamespace(requested_model_id=MODEL, max_options=0),
                SimpleNamespace(requested_model_id=7, max_options=3),
            ):
                with self.assertRaises(FireworksProviderError):
                    catalog.resolve_model_options(query, ctx)
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()

    def test_strict_json_rejects_duplicate_keys_nonfinite_values_and_scalars(self):
        for raw in (b'{"models":[],"models":[]}', b'{"value":NaN}', b'"text"', b"7", b"\xff"):
            with (
                self.subTest(raw=raw),
                patch.object(
                    api, "run_fireworks_http_transport_process", return_value=transport_answer(raw)
                ),
                self.assertRaises(FireworksProviderError),
            ):
                catalog.catalog_page(connection())


if __name__ == "__main__":
    unittest.main()
