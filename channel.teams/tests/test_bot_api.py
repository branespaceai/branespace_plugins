"""The outbound client over an injected transport; nothing reaches Microsoft."""

from __future__ import annotations

import json
import os
import unittest
import urllib.parse
import urllib.request
from unittest.mock import patch

from teams_channel import bot_api, bot_auth
from teams_channel.bot_api import TeamsApiError, TeamsUnavailable
from tests.doubles import CHAT, CLIENT, SECRET, SERVICE_URL, TENANT, jwks


class Microsoft:
    """A fake of the fixed Microsoft endpoints, recording every request."""

    def __init__(self, **responses):
        self.requests = []
        self.responses = {
            bot_auth.OPENID_URL: {
                "issuer": bot_auth.ISSUER,
                "jwks_uri": bot_auth.KEYS_URL,
                "id_token_signing_alg_values_supported": ["RS256"],
            },
            bot_auth.KEYS_URL: jwks(),
            "token": {
                "token_type": "Bearer",
                "access_token": "fixture.access.token",
                "expires_in": 3599,
            },
            "send": {"id": "1790000000555"},
        }
        self.responses.update(responses)

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body))
        key = (
            "token"
            if url.startswith(bot_api.LOGIN)
            else "send"
            if url.startswith("https://smba.trafficmanager.net/")
            else url
        )
        response = self.responses[key]
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            return response
        return 200, json.dumps(response).encode()


class BotApiTests(unittest.TestCase):
    def setUp(self):
        bot_api._tokens.clear()

    def test_signing_keys_come_only_from_the_fixed_metadata(self):
        fake = Microsoft()
        self.assertEqual(bot_api.signing_keys(transport=fake), jwks())
        self.assertEqual(
            [url for _, url, _, _ in fake.requests], [bot_auth.OPENID_URL, bot_auth.KEYS_URL]
        )
        for changed in (
            {"jwks_uri": "https://evil.example/keys"},
            {"issuer": "https://evil"},
            {"id_token_signing_alg_values_supported": ["HS256"]},
        ):
            with self.subTest(changed=changed), self.assertRaises(TeamsUnavailable):
                metadata = {**Microsoft().responses[bot_auth.OPENID_URL], **changed}
                bot_api.signing_keys(transport=Microsoft(**{bot_auth.OPENID_URL: metadata}))
        with self.assertRaises(TeamsUnavailable):
            bot_api.signing_keys(transport=Microsoft(**{bot_auth.KEYS_URL: {"keys": []}}))

    def test_tokens_use_the_tenant_endpoint_and_are_cached(self):
        fake = Microsoft()
        self.assertEqual(
            bot_api.access_token(TENANT, CLIENT, SECRET, transport=fake), "fixture.access.token"
        )
        self.assertEqual(
            bot_api.access_token(TENANT, CLIENT, SECRET, transport=fake), "fixture.access.token"
        )
        [(method, url, headers, body)] = fake.requests
        self.assertEqual((method, url), ("POST", f"{bot_api.LOGIN}{TENANT}/oauth2/v2.0/token"))
        self.assertEqual(
            dict(urllib.parse.parse_qsl(body.decode())),
            {
                "grant_type": "client_credentials",
                "client_id": CLIENT,
                "client_secret": SECRET,
                "scope": "https://api.botframework.com/.default",
            },
        )
        for response, error in (
            ((401, b""), TeamsApiError),
            ((500, b""), TeamsUnavailable),
            ({"token_type": "mac", "access_token": "x", "expires_in": 3600}, TeamsUnavailable),
        ):
            with self.subTest(response=response), self.assertRaises(error):
                bot_api._tokens.clear()
                bot_api.access_token(TENANT, CLIENT, SECRET, transport=Microsoft(token=response))
        with self.assertRaises(ValueError):
            bot_api.access_token("not-a-tenant", CLIENT, SECRET, transport=fake)

    def test_sends_are_plain_text_to_the_allowlisted_connector_only(self):
        fake = Microsoft()
        self.assertEqual(
            bot_api.send_text(SERVICE_URL, CHAT, "token", "[Branespace] x", transport=fake),
            "1790000000555",
        )
        [(method, url, headers, body)] = fake.requests
        self.assertEqual(
            url,
            SERVICE_URL + "v3/conversations/" + urllib.parse.quote(CHAT, safe="") + "/activities",
        )
        self.assertEqual(headers["Authorization"], "Bearer token")
        self.assertEqual(
            json.loads(body), {"type": "message", "text": "[Branespace] x", "textFormat": "plain"}
        )
        with self.assertRaises(ValueError):
            bot_api.send_text("https://evil.example/", CHAT, "token", "x", transport=fake)
        self.assertEqual(len(fake.requests), 1)
        for response, error in (
            ((403, b""), TeamsApiError),
            ((429, b""), TeamsApiError),
            ((502, b""), TeamsUnavailable),
            ({"id": 7}, TeamsUnavailable),
            (TeamsUnavailable("lost"), TeamsUnavailable),
        ):
            with self.subTest(response=str(response)), self.assertRaises(error):
                bot_api.send_text(
                    SERVICE_URL, CHAT, "token", "x", transport=Microsoft(send=response)
                )

    def test_the_opener_ignores_proxies_and_refuses_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:1"}):
            opener = bot_api._opener()
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        [redirect] = [
            h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)
        ]
        self.assertIsNone(redirect.redirect_request(None, None, 302, "Found", {}, "https://x"))


if __name__ == "__main__":
    unittest.main()
