"""Loopback-only addresses, per-server keys and the fixed route table."""

import unittest
from unittest.mock import patch

from fixtures import connection, reply

from llamacpp_provider import api


class ConfigurationTests(unittest.TestCase):
    def test_defaults_and_local_url_normalization(self):
        self.assertEqual(api.base_url({}), "http://127.0.0.1:9931")
        self.assertEqual(api.base_url({}, "embedding"), "http://127.0.0.1:9932")
        for value, expected in (
            ("http://localhost:9931/v1", "http://127.0.0.1:9931"),
            ("http://localhost:9931/v1/", "http://127.0.0.1:9931"),
            ("http://[::1]:8080", "http://[::1]:8080"),
            ("http://127.0.0.1", "http://127.0.0.1:80"),
        ):
            self.assertEqual(api.base_url({"base_url": value}), expected)
            self.assertEqual(api.base_url({"embedding_base_url": value}, "embedding"), expected)

    def test_the_two_servers_never_share_an_address_setting(self):
        settings = {"base_url": "http://127.0.0.1:1111", "embedding_base_url": "http://[::1]:2222"}
        self.assertEqual(api.base_url(settings), "http://127.0.0.1:1111")
        self.assertEqual(api.base_url(settings, "embedding"), "http://[::1]:2222")
        self.assertEqual(
            api.base_url({"base_url": "http://127.0.0.1:1111"}, "embedding"),
            ("http://127.0.0.1:9932"),
        )
        with self.assertRaises(api.LlamaCppProviderError):
            api.base_url(settings, "other")

    def test_other_machines_and_ambiguous_destinations_are_rejected(self):
        for value in (
            "http://192.168.1.20:9931",
            "http://10.0.0.5:9931",
            "http://my-desktop.local:9931",
            "http://0.0.0.0:9931",
            "http://example.com:9931",
            "http://127.1:9931",
            "http://2130706433:9931",
            "https://127.0.0.1:9931",
            "http://127.0.0.1:9931/api/v1",
            "http://user:token@localhost:9931",
            "http://localhost:9931/?model=other",
            "http://localhost:9931/#fragment",
            "http://localhost:99999",
            " http://localhost:9931",
            "http://localhost%00.example:9931",
            "http://localhost:0",
            "unix:///tmp/llama.sock",
        ):
            for server, name in (("inference", "base_url"), ("embedding", "embedding_base_url")):
                with (
                    self.subTest(value=value, server=server),
                    self.assertRaises(api.LlamaCppProviderError),
                ):
                    api.base_url({name: value}, server)

    def test_each_key_is_explicit_scoped_to_its_server_and_never_falls_back(self):
        item = connection()
        self.assertEqual(api.auth_headers(item), {})
        self.assertEqual(api.auth_headers(item, "embedding"), {})
        item.require_secret.assert_not_called()
        item.settings["authentication_required"] = True
        item.require_secret.return_value.reveal.return_value = "synthetic-token"
        self.assertEqual(api.auth_headers(item), {"Authorization": "Bearer synthetic-token"})
        item.require_secret.assert_called_with("api_key")
        # The chat key is never sent to the embedding server.
        self.assertEqual(api.auth_headers(item, "embedding"), {})
        item.settings["embedding_authentication_required"] = True
        api.auth_headers(item, "embedding")
        item.require_secret.assert_called_with("embedding_api_key")
        # A malformed, missing or revoked key is an access refusal before sending.
        for value in ("", "has space", "x" * 8193, None):
            item.require_secret.return_value.reveal.return_value = value
            with (
                self.subTest(value=value),
                self.assertRaises(PermissionError) as caught,
            ):
                api.auth_headers(item)
            # A refused key never appears in the error.
            self.assertNotIn("space", repr(caught.exception.args))
            self.assertNotIn("xxxx", repr(caught.exception.args))
        item.require_secret.side_effect = RuntimeError("revoked")
        with (
            patch.object(api, "run_llamacpp_http_transport_process") as send,
            self.assertRaises(PermissionError) as caught,
        ):
            api.request_json(connection=item, path="v1/models")
        send.assert_not_called()
        self.assertNotIn("revoked", repr(caught.exception.args))
        item.settings["authentication_required"] = "yes"
        with self.assertRaises(api.LlamaCppProviderError):
            api.auth_headers(item)

    def test_only_fixed_paths_with_their_own_method_are_reachable(self):
        with patch.object(
            api, "run_llamacpp_http_transport_process", return_value=reply(b"{}")
        ) as send:
            api.request_json(connection=connection(), path="v1/models")
            api.request_json(connection=connection(), path="props")
            api.request_json(
                connection=connection(),
                path="v1/embeddings",
                payload={"input": []},
                server="embedding",
            )
        models, props, embed = (call.args[0] for call in send.call_args_list)
        self.assertEqual((models.get_method(), models.data), ("GET", None))
        self.assertEqual(models.full_url, "http://127.0.0.1:9931/v1/models")
        self.assertEqual(props.full_url, "http://127.0.0.1:9931/props")
        self.assertIsNone(models.get_header("Content-type"))
        self.assertEqual(embed.get_method(), "POST")
        self.assertEqual(embed.full_url, "http://127.0.0.1:9932/v1/embeddings")
        self.assertEqual(embed.get_header("Content-type"), "application/json")
        with patch.object(api, "run_llamacpp_http_transport_process") as send:
            for path, payload in (
                ("v1/models", {"model": "x"}),
                ("props", {"n_ctx": 1}),
                ("v1/chat/completions", None),
                ("models/load", {"model": "x"}),
                ("models/unload", {"model": "x"}),
                ("models", None),
                ("tools", None),
                ("slots", None),
                ("v1/chat/completions/input_tokens", {"messages": []}),
                ("completion", {"prompt": "x"}),
            ):
                with self.subTest(path=path), self.assertRaises(api.LlamaCppProviderError):
                    api.request_json(connection=connection(), path=path, payload=payload)
            send.assert_not_called()

    def test_duplicate_keys_nonfinite_and_private_errors_are_rejected(self):
        for raw in (b'{"data":[],"data":[]}', b'{"value":NaN}', b'{"error":"private"}'):
            with (
                patch.object(api, "run_llamacpp_http_transport_process", return_value=reply(raw)),
                self.assertRaises(api.LlamaCppProviderError) as failure,
            ):
                api.request_json(connection=connection(), path="v1/models")
            self.assertNotIn("private", str(failure.exception))


if __name__ == "__main__":
    unittest.main()
