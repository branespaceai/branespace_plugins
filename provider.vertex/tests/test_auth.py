import base64
import json
import unittest
import urllib.parse
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from vertex_provider import auth
from vertex_provider.api import VertexProviderError


class ServiceAccountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.pem = cls.key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()

    def connection(self, **overrides):
        value = {
            "type": "service_account",
            "client_email": "service@example-project.iam.gserviceaccount.com",
            "private_key": self.pem,
            "token_uri": auth.TOKEN_URL,
            **overrides,
        }
        return SimpleNamespace(
            require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: json.dumps(value)))
        )

    def test_signed_assertion_uses_pinned_audience_and_no_ambient_credentials(self):
        def send(request, **kwargs):
            self.assertEqual(request.full_url, "https://oauth2.googleapis.com/token")
            self.assertEqual(request.get_method(), "POST")
            form = urllib.parse.parse_qs(request.data.decode())
            parts = form["assertion"][0].split(".")

            def decode(value):
                return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

            claims = json.loads(decode(parts[1]))
            self.assertEqual(
                claims,
                {
                    "iss": "service@example-project.iam.gserviceaccount.com",
                    "scope": "https://www.googleapis.com/auth/cloud-platform",
                    "aud": auth.TOKEN_URL,
                    "iat": 1000,
                    "exp": 4600,
                },
            )
            self.key.public_key().verify(
                decode(parts[2]),
                (parts[0] + "." + parts[1]).encode(),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            return (
                b'{"access_token":"synthetic-access-token","token_type":"Bearer","expires_in":3600}'
            )

        with (
            patch.object(auth.time, "time", return_value=1000),
            patch.object(auth, "run_vertex_http_transport_process", side_effect=send) as transport,
        ):
            self.assertEqual(auth.access_token(self.connection()), "synthetic-access-token")
        self.assertEqual(transport.call_count, 1)

    def test_untrusted_token_destination_never_sends_private_key(self):
        with (
            patch.object(auth, "run_vertex_http_transport_process") as send,
            self.assertRaises(VertexProviderError),
        ):
            auth.access_token(self.connection(token_uri="https://evil.example/token"))
        send.assert_not_called()

    def test_invalid_expired_or_malformed_token_never_released_or_retried(self):
        for raw in (
            b"{}",
            b"[]",
            b'{"access_token":"secret","token_type":"Bearer","expires_in":0}',
            b'{"access_token":"secret\\nheader","token_type":"Bearer","expires_in":3600}',
        ):
            with (
                self.subTest(raw=raw),
                patch.object(auth, "run_vertex_http_transport_process", return_value=raw) as send,
            ):
                with self.assertRaises(VertexProviderError) as caught:
                    auth.access_token(self.connection())
                self.assertNotIn("secret", str(caught.exception))
                self.assertEqual(send.call_count, 1)
