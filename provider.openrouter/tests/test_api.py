"""Connection settings, model ids, credentials and JSON bodies; no network."""

import unittest
from unittest.mock import patch

from fixtures import ATTRIBUTION_HEADERS, KEY, MODEL, MODEL_URL, PRIVATE, connection, fake_transport

from openrouter_provider import api
from openrouter_provider.transport import OpenRouterHttpTransportError


class SettingsTests(unittest.TestCase):
    def test_defaults_ask_for_no_data_collection_and_zero_retention(self):
        settings = api.require_settings({})
        self.assertEqual(settings, api.SETTINGS_DEFAULTS)
        self.assertEqual(
            api.provider_preferences(settings), {"data_collection": "deny", "zdr": True}
        )
        relaxed = api.require_settings({"data_collection": "allow", "zero_data_retention": False})
        self.assertEqual(api.provider_preferences(relaxed), {})
        only_zdr = api.require_settings({"data_collection": "allow"})
        self.assertEqual(api.provider_preferences(only_zdr), {"zdr": True})

    def test_unknown_or_mistyped_settings_fail_closed(self):
        for value in (
            None,
            [],
            {"base_url": "https://proxy.invalid/api/v1"},
            {"data_collection": "sometimes"},
            {"data_collection": ["deny"]},
            {"zero_data_retention": "yes"},
            {"reasoning_effort": "turbo"},
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": 7},
            {"image_token_estimates": " " * 65537},
        ):
            with self.subTest(value=value), self.assertRaises(api.OpenRouterProviderError):
                api.require_settings(value)


class ModelIdTests(unittest.TestCase):
    def test_exact_author_slug_ids_and_catalogue_variants_are_routable(self):
        for value in (
            MODEL,
            "openai/gpt-4o",
            "anthropic/claude-sonnet-4.5",
            "meta-llama/llama-3.3-70b-instruct:free",
            "qwen/qwen3-235b-a22b:nitro",
            "deepseek/deepseek-r1:thinking",
            "x" * 100 + "/" + "y" * 150,
        ):
            with self.subTest(value=value):
                self.assertTrue(api.routable_model_id(value))
                self.assertEqual(api.model_url(value), api.MODEL_URL_PREFIX + value)

    def test_presets_aliases_routers_web_search_and_odd_forms_are_refused(self):
        for value in (
            None,
            42,
            "",
            "gpt-4o",
            "openrouter/auto",
            "OpenRouter/fusion",
            "openrouter/cloaked-model-alpha",
            "perplexity/sonar",
            "perplexity/sonar-pro-search:nitro",
            "Perplexity/sonar-deep-research",
            "@preset/email-copywriter",
            "openai/gpt-4o@preset/email-copywriter",
            "~anthropic/claude-sonnet-latest",
            "openai/gpt-4o:online",
            "openai/gpt-4o:batch",
            "openai/gpt-4o:future-suffix",
            "openai/gpt-4o:free:nitro",
            "a/b/c",
            "a/../b",
            "/openai/gpt-4o",
            " openai/gpt-4o",
            "openai/gpt-4o ",
            "openai/gpt 4o",
            "openai/gpt-4o?x=1",
            "openai/gpt-4o#x",
            "x" * 101 + "/model",
            "openai/" + "y" * 250,
            "openai/gpt" + chr(0x2010) + "4o",
        ):
            with self.subTest(value=value):
                self.assertFalse(api.routable_model_id(value))
                with self.assertRaises(api.OpenRouterProviderError):
                    api.model_url(value)


class RequestTests(unittest.TestCase):
    def test_bearer_key_only_and_no_app_attribution_headers(self):
        with fake_transport({MODEL_URL: {"data": {}}, api.CHAT_URL: {"ok": True}}) as fake:
            api.request_json(connection=connection(), url=MODEL_URL, timeout=10)
            api.request_json(connection=connection(), url=api.CHAT_URL, payload={}, timeout=10)
        get, post = fake.calls
        for call in (get, post):
            self.assertEqual(call.headers["authorization"], "Bearer " + KEY)
            self.assertEqual(call.headers["accept"], "application/json")
            for name in ATTRIBUTION_HEADERS:
                self.assertNotIn(name, call.headers)
        self.assertEqual((get.method, get.body), ("GET", None))
        self.assertNotIn("content-type", get.headers)
        self.assertEqual((post.method, post.headers["content-type"]), ("POST", "application/json"))

    def test_revoked_credential_never_becomes_an_anonymous_request(self):
        item = connection()
        item.require_secret.side_effect = RuntimeError("revoked")
        with (
            patch.object(api, "run_openrouter_http_transport_process") as send,
            self.assertRaises(RuntimeError),
        ):
            api.request_json(connection=item, url=MODEL_URL, timeout=10)
        send.assert_not_called()

    def test_unusable_key_text_is_rejected_without_echo_or_request(self):
        for secret in ("key with space", "key\nline", "", "k" * 8193, None):
            item = connection()
            item.require_secret.return_value.reveal = lambda value=secret: value
            with (
                self.subTest(secret=repr(secret)[:20]),
                patch.object(api, "run_openrouter_http_transport_process") as send,
                self.assertRaises(api.OpenRouterProviderError) as raised,
            ):
                api.request_json(connection=item, url=MODEL_URL, timeout=10)
            send.assert_not_called()
            self.assertNotIn("key", str(raised.exception))

    def test_invalid_settings_stop_before_credentials_are_read(self):
        item = connection(base_url="https://proxy.invalid")
        with (
            patch.object(api, "run_openrouter_http_transport_process") as send,
            self.assertRaises(api.OpenRouterProviderError),
        ):
            api.request_json(connection=item, url=MODEL_URL, timeout=10)
        item.require_secret.assert_not_called()
        send.assert_not_called()

    def test_error_in_a_200_body_is_classified_by_numeric_code_only(self):
        for code, expected in (
            (402, "rate_or_quota_limited"),
            (429, "rate_or_quota_limited"),
            (403, "access_denied"),
            (404, "resource_unavailable"),
            (503, "provider_unavailable"),
            (524, "timeout"),
            ("429", "provider_failed"),
            (None, "provider_failed"),
        ):
            body = {"error": {"code": code, "message": PRIVATE, "metadata": {"raw": PRIVATE}}}
            with (
                self.subTest(code=code),
                fake_transport({MODEL_URL: body}),
                self.assertRaises(OpenRouterHttpTransportError) as raised,
            ):
                api.request_json(connection=connection(), url=MODEL_URL, timeout=10)
            self.assertEqual(raised.exception.failure_code, expected)
            self.assertNotIn(PRIVATE, str(raised.exception))
        with fake_transport({MODEL_URL: {"data": {}, "error": None}}):
            value = api.request_json(connection=connection(), url=MODEL_URL, timeout=10)
        self.assertEqual(value, {"data": {}, "error": None})

    def test_duplicate_keys_nonfinite_values_and_non_objects_are_rejected(self):
        for raw in (b'{"data":{},"data":{}}', b'{"value":NaN}', b"[]", b'"text"', b"\xff"):
            with (
                self.subTest(raw=raw),
                fake_transport({MODEL_URL: raw}),
                self.assertRaises(api.OpenRouterProviderError),
            ):
                api.request_json(connection=connection(), url=MODEL_URL, timeout=10)


if __name__ == "__main__":
    unittest.main()
