"""Connection settings, scoped credentials and strict JSON; no network is used."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import PRIVATE, connection

from mistral_provider import api


class SettingsTests(unittest.TestCase):
    def test_settings_are_closed_and_image_reserves_validated(self):
        self.assertEqual(api.image_token_reserves({}), (4096, {}))
        self.assertEqual(
            api.image_token_reserves(
                {"image_token_estimate": 10, "image_token_estimates": '{"mistral-large-latest":20}'}
            ),
            (10, {"mistral-large-latest": 20}),
        )
        for settings in (
            None,
            {"base_url": "https://proxy.invalid/v1"},
            {"region": "eu"},
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": '{"model":0}'},
            {"image_token_estimates": '{"model":1,"model":2}'},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{" padded":1}'},
            {"image_token_estimates": "{" * 70000},
        ):
            with self.subTest(settings=settings), self.assertRaises(api.MistralProviderError):
                api.image_token_reserves(settings)

    def test_model_ids_are_bounded_printable_ascii(self):
        for value in ("mistral-small-latest", "ft:open-mistral-7b:abc123:20260101:xyz", "a" * 255):
            self.assertTrue(api.valid_model_id(value))
        for value in ("", " model", "model ", "two words", "a" * 256, "caf" + chr(233), None, 7):
            self.assertFalse(api.valid_model_id(value))


class RequestTests(unittest.TestCase):
    def test_request_uses_fixed_destination_bearer_key_and_exact_body(self):
        conn = connection()
        payload = {"model": "mistral-small-latest", "messages": [], "stream": False}
        with patch.object(
            api, "run_mistral_http_transport_process", return_value=b'{"ok":true}'
        ) as send:
            self.assertEqual(
                api.request_json(connection=conn, url=api.CHAT_URL, payload=payload, timeout=5),
                {"ok": True},
            )
        outgoing = send.call_args.args[0]
        self.assertEqual(outgoing.full_url, "https://api.mistral.ai/v1/chat/completions")
        self.assertEqual(outgoing.get_method(), "POST")
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(outgoing.get_header("Accept"), "application/json")
        self.assertEqual(outgoing.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(outgoing.data), payload)
        self.assertEqual(send.call_args.kwargs, {"timeout": 5, "max_response_bytes": 4194304})
        conn.require_secret.assert_called_once_with("api_key")

    def test_catalog_read_is_a_bodiless_get(self):
        with patch.object(api, "run_mistral_http_transport_process", return_value=b"{}") as send:
            api.request_json(connection=connection(), url=api.MODELS_URL)
        self.assertEqual(send.call_args.args[0].get_method(), "GET")
        self.assertIsNone(send.call_args.args[0].data)

    def test_missing_revoked_or_malformed_credentials_send_nothing(self):
        for failure in (RuntimeError("revoked"), PermissionError("denied")):
            conn = connection()
            conn.require_secret.side_effect = failure
            with (
                self.subTest(failure=failure),
                patch.object(api, "run_mistral_http_transport_process") as send,
                self.assertRaises(type(failure)),
            ):
                api.request_json(connection=conn, url=api.MODELS_URL)
            send.assert_not_called()
        for secret in ("", "two words", "key\n", None, "x" * 8193, "caf" + chr(233)):
            conn = connection()
            conn.require_secret.return_value = SimpleNamespace(reveal=lambda value=secret: value)
            with (
                self.subTest(secret=secret),
                patch.object(api, "run_mistral_http_transport_process") as send,
                self.assertRaises(api.MistralProviderError),
            ):
                api.request_json(connection=conn, url=api.MODELS_URL)
            send.assert_not_called()

    def test_invalid_settings_fail_before_credential_or_network(self):
        conn = connection(base_url="https://proxy.invalid/v1")
        with (
            patch.object(api, "run_mistral_http_transport_process") as send,
            self.assertRaises(api.MistralProviderError),
        ):
            api.request_json(connection=conn, url=api.MODELS_URL)
        send.assert_not_called()
        conn.require_secret.assert_not_called()

    def test_duplicate_nonfinite_negative_zero_and_non_objects_are_rejected(self):
        for raw in (
            b'{"a":1,"a":2}',
            b'{"value":NaN}',
            b'{"value":Infinity}',
            b'{"value":-0}',
            b"[]",
            b'"private text"',
            b"\xff",
            b'{"unterminated":',
        ):
            with (
                self.subTest(raw=raw),
                patch.object(api, "run_mistral_http_transport_process", return_value=raw),
                self.assertRaises(api.MistralProviderError) as caught,
            ):
                api.request_json(connection=connection(), url=api.MODELS_URL)
            self.assertNotIn("private", str(caught.exception))
        self.assertEqual(api.parse_json(b'{"v":-0.0,"w":0}'), {"v": -0.0, "w": 0})

    def test_errors_never_carry_the_credential(self):
        conn = connection()
        with (
            patch.object(api, "run_mistral_http_transport_process", return_value=b"[]"),
            self.assertRaises(api.MistralProviderError) as caught,
        ):
            api.request_json(connection=conn, url=api.MODELS_URL)
        self.assertNotIn(PRIVATE, repr(caught.exception))
        self.assertIsNone(caught.exception.__cause__)


if __name__ == "__main__":
    unittest.main()
