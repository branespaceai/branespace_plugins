import unittest
from unittest.mock import patch

from fixtures import connection

from lmstudio_provider import api


class ConfigurationTests(unittest.TestCase):
    def test_default_and_local_url_normalization(self):
        self.assertEqual(api.base_url({}), "http://127.0.0.1:1234")
        for value, expected in (
            ("http://localhost:1234/v1", "http://127.0.0.1:1234"),
            ("http://localhost:1234/v1/", "http://127.0.0.1:1234"),
            ("http://[::1]:1235", "http://[::1]:1235"),
            ("http://127.0.0.1", "http://127.0.0.1:80"),
        ):
            self.assertEqual(api.base_url({"base_url": value}), expected)

    def test_other_machines_and_ambiguous_destinations_are_rejected(self):
        for value in (
            "http://192.168.1.20:1234",
            "http://10.0.0.5:1234",
            "http://my-desktop.local:1234",
            "http://0.0.0.0:1234",
            "http://example.com:1234",
            "http://127.1:1234",
            "http://2130706433:1234",
            "https://127.0.0.1:1234",
            "http://127.0.0.1:1234/api/v1",
            "http://user:token@localhost:1234",
            "http://localhost:1234/?token=secret",
            "http://localhost:1234/#fragment",
            "http://localhost:99999",
            " http://localhost:1234",
            "http://localhost%00.example:1234",
            "http://localhost:0",
        ):
            with self.subTest(value=value), self.assertRaises(api.LmStudioProviderError):
                api.base_url({"base_url": value})

    def test_token_is_explicit_and_never_falls_back(self):
        item = connection()
        self.assertEqual(api.auth_headers(item), {})
        item.require_secret.assert_not_called()
        item.settings["authentication_required"] = True
        item.require_secret.return_value.reveal.return_value = "synthetic-token"
        self.assertEqual(api.auth_headers(item), {"Authorization": "Bearer synthetic-token"})
        item.require_secret.assert_called_with("api_key")
        for value in ("", "has space", "x" * 8193, None):
            item.require_secret.return_value.reveal.return_value = value
            with self.subTest(value=value), self.assertRaises(api.LmStudioProviderError):
                api.auth_headers(item)
        item.require_secret.side_effect = RuntimeError("revoked")
        with (
            patch.object(api, "run_lmstudio_http_transport_process") as send,
            self.assertRaises(RuntimeError),
        ):
            api.request_json(connection=item, path="api/v1/models")
        send.assert_not_called()
        item.settings["authentication_required"] = "yes"
        with self.assertRaises(api.LmStudioProviderError):
            api.auth_headers(item)

    def test_only_fixed_paths_with_their_own_method_are_reachable(self):
        with patch.object(api, "run_lmstudio_http_transport_process", return_value=b"{}") as send:
            api.request_json(connection=connection(), path="api/v1/models")
            api.request_json(connection=connection(), path="v1/embeddings", payload={"input": []})
        get, post = (call.args[0] for call in send.call_args_list)
        self.assertEqual((get.get_method(), get.data), ("GET", None))
        self.assertIsNone(get.get_header("Content-type"))
        self.assertEqual(post.get_method(), "POST")
        self.assertEqual(post.get_header("Content-type"), "application/json")
        with patch.object(api, "run_lmstudio_http_transport_process") as send:
            for path, payload in (
                ("api/v1/models", {"model": "x"}),
                ("v1/chat/completions", None),
                ("api/v1/models/load", {"model": "x"}),
                ("api/v1/models/unload", {"instance_id": "x"}),
                ("api/v1/models/download", {"model": "x"}),
                ("v1/models", None),
            ):
                with self.subTest(path=path), self.assertRaises(api.LmStudioProviderError):
                    api.request_json(connection=connection(), path=path, payload=payload)
            send.assert_not_called()

    def test_duplicate_keys_nonfinite_and_private_errors_are_rejected(self):
        for raw in (b'{"models":[],"models":[]}', b'{"value":NaN}', b'{"error":"private"}'):
            with (
                patch.object(api, "run_lmstudio_http_transport_process", return_value=raw),
                self.assertRaises(api.LmStudioProviderError) as failure,
            ):
                api.request_json(connection=connection(), path="api/v1/models")
            self.assertNotIn("private", str(failure.exception))
