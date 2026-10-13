"""Strict Web API client over an injected transport; nothing reaches Slack."""

from __future__ import annotations

import json
import os
import unittest
import urllib.request
from unittest.mock import patch

from slack_channel import web_api
from slack_channel.web_api import SlackApiError, SlackUnavailable, call
from tests.doubles import BOT_TOKEN


class Recorder:
    def __init__(self, status=200, body=None):
        self.status, self.body, self.requests = status, body, []

    def __call__(self, url, headers, body, timeout):
        self.requests.append((url, headers, body, timeout))
        payload = self.body if self.body is not None else json.dumps({"ok": True, "x": 1}).encode()
        return self.status, payload


class WebApiTests(unittest.TestCase):
    def test_requests_use_the_fixed_host_bearer_and_exact_body(self):
        recorder = Recorder()
        self.assertEqual(call("users.info", BOT_TOKEN, {"user": "U1"}, transport=recorder),
                         {"ok": True, "x": 1})
        url, headers, body, timeout = recorder.requests[0]
        self.assertEqual(url, "https://slack.com/api/users.info")
        self.assertEqual(headers["Authorization"], "Bearer " + BOT_TOKEN)
        self.assertEqual(headers["Content-Type"], "application/x-www-form-urlencoded")
        self.assertEqual(body, b"user=U1")
        call("chat.postMessage", BOT_TOKEN, {"channel": "D1", "text": "é", "mrkdwn": False},
             json_body=True, transport=recorder)
        _, headers, body, _ = recorder.requests[1]
        self.assertEqual(json.loads(body), {"channel": "D1", "text": "é", "mrkdwn": False})
        self.assertTrue(headers["Content-Type"].startswith("application/json"))

    def test_only_closed_methods_and_plain_tokens_are_accepted(self):
        with self.assertRaises(ValueError):
            call("admin.users.list", BOT_TOKEN, {}, transport=Recorder())
        for token in ("", "xoxb bad", "xoxb-\nInjected: 1", "é" * 3, "x" * 513, None):
            with self.subTest(token=token), self.assertRaises(SlackUnavailable):
                call("auth.test", token, {}, transport=Recorder())

    def test_refusals_are_distinct_from_uncertain_transport(self):
        cases = (
            (Recorder(429, b""), SlackApiError, "ratelimited"),
            (Recorder(body=json.dumps({"ok": False, "error": "channel_not_found"}).encode()),
             SlackApiError, "channel_not_found"),
            (Recorder(body=json.dumps({"ok": False, "error": "Bad <script>"}).encode()),
             SlackApiError, "slack_error"),
            (Recorder(500, b""), SlackUnavailable, None),
            (Recorder(302, b""), SlackUnavailable, None),
            (Recorder(body=b"not json"), SlackUnavailable, None),
            (Recorder(body=b'{"ok":true,"ok":false}'), SlackUnavailable, None),
            (Recorder(body=b"[]"), SlackUnavailable, None),
            (Recorder(body=b'{"ok":"yes"}'), SlackUnavailable, None),
            (Recorder(body=b" " * (web_api.MAX_RESPONSE_BYTES + 1)), SlackUnavailable, None),
        )
        for recorder, error, code in cases:
            with self.subTest(status=recorder.status, body=recorder.body[:40]):
                with self.assertRaises(error) as caught:
                    call("chat.postMessage", BOT_TOKEN, {}, json_body=True, transport=recorder)
                if code is not None:
                    self.assertEqual(caught.exception.code, code)

    def test_default_opener_ignores_proxies_and_follows_no_redirects(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:8080"}):
            opener = web_api._opener()
        # An empty ProxyHandler replaces the environment default and registers nothing.
        self.assertEqual([h for h in opener.handlers if isinstance(h, urllib.request.ProxyHandler)], [])
        redirects = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
        self.assertTrue(all(isinstance(h, web_api._NoRedirect) for h in redirects))
        self.assertIsNone(web_api._NoRedirect().redirect_request(None, None, 302, "", {}, "x"))


if __name__ == "__main__":
    unittest.main()
