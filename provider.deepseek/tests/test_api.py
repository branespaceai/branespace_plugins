import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import PRIVATE, connection

from deepseek_provider import api

CJK = chr(0x4F60) + chr(0x597D)


class SettingsAndCredentialTests(unittest.TestCase):
    def test_only_declared_settings_are_accepted(self):
        for settings in ({}, {"reasoning_effort": "high"}):
            api.require_settings(settings)
        for settings in (
            None,
            {"base_url": "https://proxy.invalid"},
            {"reasoning_effort": 3},
            {"api_key": PRIVATE},
        ):
            with self.subTest(settings=settings), self.assertRaises(api.DeepSeekProviderError):
                api.require_settings(settings)

    def test_credential_is_required_bounded_and_never_echoed(self):
        self.assertEqual(api.credential(connection()), PRIVATE)
        for value in ("", "has space", "line\nbreak", chr(0xE9) + PRIVATE, "x" * 8193, None):
            bound = connection()
            bound.require_secret.return_value = SimpleNamespace(reveal=lambda value=value: value)
            with self.subTest(value=value), self.assertRaises(api.DeepSeekProviderError) as raised:
                api.credential(bound)
            self.assertNotIn(PRIVATE, str(raised.exception))
            bound.require_secret.assert_called_once_with("api_key")

    def test_revoked_credential_fails_before_any_transport(self):
        bound = connection()
        bound.require_secret.side_effect = PermissionError("revoked")
        with (
            patch.object(api, "run_deepseek_http_transport_process") as send,
            self.assertRaises(PermissionError),
        ):
            api.send_json(bound, url=api.MODELS_URL, timeout=1)
        send.assert_not_called()


class RequestTests(unittest.TestCase):
    def test_requests_carry_bearer_key_in_a_header_only(self):
        get = api.http_request(connection(), url=api.MODELS_URL)
        post = api.http_request(connection(), url=api.CHAT_URL, payload={"model": "m", "text": CJK})
        self.assertEqual((get.get_method(), get.data), ("GET", None))
        self.assertEqual(post.get_method(), "POST")
        self.assertEqual(post.data, ('{"model":"m","text":"' + CJK + '"}').encode())
        for request in (get, post):
            self.assertEqual(request.get_header("Authorization"), "Bearer " + PRIVATE)
            self.assertEqual(request.get_header("Content-type"), "application/json")
            self.assertNotIn(PRIVATE, request.full_url)
        self.assertEqual(post.full_url, "https://api.deepseek.com/chat/completions")

    def test_foreign_settings_never_build_a_request(self):
        bound = connection(base_url="https://proxy.invalid")
        with self.assertRaises(api.DeepSeekProviderError):
            api.http_request(bound, url=api.CHAT_URL, payload={})
        bound.require_secret.assert_not_called()


class DecodeTests(unittest.TestCase):
    def test_keep_alive_blank_lines_before_a_body_are_accepted(self):
        self.assertEqual(api.decode_json(b"\n\n\r\n" + b'{"object":"list"}'), {"object": "list"})

    def test_ambiguous_nonfinite_error_and_non_object_bodies_are_rejected(self):
        for raw in (
            b'{"object":"list","object":"model"}',
            b'{"value":NaN}',
            b'{"error":{"message":"private provider detail"}}',
            b"[]",
            b"\xff",
            b"",
            b'{"unterminated":',
        ):
            with self.subTest(raw=raw), self.assertRaises(api.DeepSeekProviderError) as raised:
                api.decode_json(raw)
            self.assertNotIn("private", str(raised.exception))

    def test_send_json_passes_bounds_to_the_transport(self):
        with patch.object(
            api, "run_deepseek_http_transport_process", return_value=json.dumps({"a": 1}).encode()
        ) as send:
            self.assertEqual(
                api.send_json(connection(), url=api.MODELS_URL, timeout=7, max_response_bytes=9),
                {"a": 1},
            )
        self.assertEqual(send.call_args.kwargs, {"timeout": 7, "max_response_bytes": 9})
        self.assertEqual(send.call_args.args[0].get_method(), "GET")


if __name__ == "__main__":
    unittest.main()
