import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vllm_provider import api, discovery


def connection(**settings):
    return SimpleNamespace(settings=settings, require_secret=Mock())


class ConfigurationTests(unittest.TestCase):
    def test_local_url_normalization_and_rejected_destinations(self):
        for value, expected in (
            ("http://localhost:8000/v1/", "http://127.0.0.1:8000"),
            ("http://[::1]:8001", "http://[::1]:8001"),
            ("http://127.0.0.1", "http://127.0.0.1:80"),
        ):
            self.assertEqual(api.base_url({"base_url": value}), expected)
        for value in (
            "http://example.com:8000",
            "http://127.1:8000",
            "http://2130706433:8000",
            "https://127.0.0.1:8000",
            "http://127.0.0.1:8000/other",
            "http://user:key@localhost:8000",
            "http://localhost:8000/?key=secret",
            "http://localhost:8000/#fragment",
            "http://localhost:99999",
            " http://localhost:8000",
            "http://localhost%00.example:8000",
            "http://localhost:0",
        ):
            with self.subTest(value=value), self.assertRaises(api.VllmProviderError):
                api.base_url({"base_url": value})

    def test_authentication_is_explicit_and_never_falls_back(self):
        item = connection()
        self.assertEqual(api.auth_headers(item), {})
        item.require_secret.assert_not_called()
        item.settings["authentication_required"] = True
        item.require_secret.return_value.reveal.return_value = "synthetic-key"
        self.assertEqual(api.auth_headers(item), {"Authorization": "Bearer synthetic-key"})
        item.require_secret.side_effect = RuntimeError("revoked")
        with (
            patch.object(api, "run_vllm_http_transport_process") as send,
            self.assertRaises(RuntimeError),
        ):
            api.request_json(connection=item, path="v1/models")
        send.assert_not_called()

    def test_duplicate_keys_nonfinite_and_private_errors_are_rejected(self):
        for raw in (b'{"data":[],"data":[]}', b'{"value":NaN}', b'{"error":"private"}'):
            with (
                patch.object(api, "run_vllm_http_transport_process", return_value=raw),
                self.assertRaises(api.VllmProviderError) as failure,
            ):
                api.request_json(connection=connection(), path="v1/models")
            self.assertNotIn("private", str(failure.exception))

    def test_account_catalog_uses_scoped_credentials_and_actual_capacity(self):
        conn = connection(authentication_required=True)
        conn.require_secret.return_value.reveal.return_value = "synthetic-key"
        raw = {
            "data": [
                {"id": "org/model", "max_model_len": 131072, "created": 12},
                {"id": "org/lora", "parent": "org/model"},
            ]
        }
        with patch.object(
            api, "run_vllm_http_transport_process", return_value=json.dumps(raw).encode()
        ) as send:
            result = discovery.resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                SimpleNamespace(require_bound_connection=Mock(return_value=conn)),
            )
        models = {row["model_id"]: row for row in result["models"]}
        self.assertEqual(models["org/model"]["context_facts"]["context_window_tokens"], 131072)
        self.assertIsNone(models["org/lora"]["context_facts"]["context_window_tokens"])
        self.assertIsNone(models["org/model"]["context_facts"]["model_revision"])
        self.assertEqual(send.call_args.args[0].get_header("Authorization"), "Bearer synthetic-key")

    def test_keyed_secretless_options_do_not_enumerate_or_access_secrets(self):
        context = SimpleNamespace(
            require_bound_connection_settings=lambda: {"authentication_required": True}
        )
        with patch.object(discovery, "request_json") as send:
            result = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=None, max_options=256), context
            )
        self.assertEqual(result["options"], ())
        send.assert_not_called()

    def test_invalid_capacity_and_duplicate_models_fail_closed(self):
        for raw in (
            {"data": [{"id": "model", "max_model_len": True}]},
            {"data": [{"id": "model", "max_model_len": 0}]},
            {"data": [{"id": "model"}, {"id": "model"}]},
        ):
            with (
                patch.object(discovery, "request_json", return_value=raw),
                self.assertRaises(api.VllmProviderError),
            ):
                discovery.model_cards(connection())

    def test_only_same_base_deployment_aliases_share_response_identity(self):
        cards = {
            "first": {"root": "/models/weights", "max_model_len": 4096},
            "second": {"root": "/models/weights", "max_model_len": 4096},
            "other": {"root": "/other/weights", "max_model_len": 4096},
            "lora": {"root": "/models/weights", "parent": "first", "max_model_len": 4096},
            "different-limit": {"root": "/models/weights", "max_model_len": 2048},
        }
        self.assertEqual(
            discovery.response_model_ids(cards, "second"), frozenset(("first", "second"))
        )
        self.assertEqual(discovery.response_model_ids(cards, "lora"), frozenset(("lora",)))
