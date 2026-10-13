"""Fixed requests, opener hardening, caps, version pin, status mapping and GraphQL errors."""

from __future__ import annotations

import http.client
import json
import os
import socket
import ssl
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest import mock

from tests.fakes import (
    COST,
    FAKE_TOKEN,
    GRAPHQL_URL,
    SHOP,
    TOKEN_URL,
    FakeClock,
    FakeOpener,
    FakeResponse,
    ScriptTestCase,
    graphql,
    http_error,
    identity,
    identity_data,
    product_node,
    respond,
    sent,
    token_reply,
)

PRIVATE = "private-error-body-text"
PRODUCTS = ["products", "--shop=" + SHOP]
DATA = {"products": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}}


class OpenerTests(ScriptTestCase):
    def test_environment_proxies_are_ignored(self):
        proxies = {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}
        proxies.update({"http_proxy": "http://127.0.0.1:9", "ALL_PROXY": "http://127.0.0.1:9"})
        with mock.patch.dict(os.environ, proxies):
            opener, default = self.shopify.build_opener(), urllib.request.build_opener()
        proxy = urllib.request.ProxyHandler
        self.assertTrue(any(isinstance(h, proxy) for h in default.handlers))
        self.assertFalse(any(isinstance(h, proxy) for h in opener.handlers))
        self.assertFalse(any(hasattr(h, "proxy_open") for h in opener.handlers))

    def test_redirects_are_never_followed(self):
        handlers = self.shopify.build_opener().handlers
        redirects = [h for h in handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
        self.assertEqual([type(h) for h in redirects], [self.shopify.NoRedirect])
        request = urllib.request.Request(GRAPHQL_URL)
        for code in (301, 302, 303, 307, 308):
            target = "https://evil.example/"
            self.assertIsNone(redirects[0].redirect_request(request, None, code, "", {}, target))

    def test_tls_verifies_certificates_and_host_names_with_tls_1_2_or_later(self):
        handlers = self.shopify.build_opener().handlers
        (https,) = [h for h in handlers if isinstance(h, urllib.request.HTTPSHandler)]
        context = getattr(https, "_context", None)
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_the_tls_minimum_is_set_explicitly(self):
        """Python 3.10 and later default to TLS 1.2 already; the script must not rely on it."""
        lenient = SimpleNamespace(minimum_version=None)
        with mock.patch.object(ssl, "create_default_context", return_value=lenient):
            self.assertIs(self.shopify.tls_context(), lenient)
        self.assertEqual(lenient.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_building_the_opener_opens_no_socket(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("socket")):
            self.shopify.build_opener()


class RequestShapeTests(ScriptTestCase):
    def test_token_and_graphql_requests(self):
        code, _, opener, _ = self.execute(PRODUCTS, token_reply(), identity(), graphql(DATA))
        self.assertEqual((code, sent(opener)), (0, ["token", "Identity", "Products"]))
        token, *queries = opener.requests
        self.assertEqual((token["url"], token["method"], token["timeout"]), (TOKEN_URL, "POST", 25))
        self.assertEqual(
            token["headers"],
            {
                "Accept": "application/json",
                "Content-type": "application/x-www-form-urlencoded",
                "User-agent": "BranespaceShopifySkill/0.1.0",
            },
        )
        for request in queries:
            self.assertEqual((request["url"], request["method"]), (GRAPHQL_URL, "POST"))
            self.assertEqual(
                request["headers"],
                {
                    "Accept": "application/json",
                    "Content-type": "application/json",
                    "User-agent": "BranespaceShopifySkill/0.1.0",
                    "X-shopify-access-token": FAKE_TOKEN,
                },
            )
            body = json.loads(request["data"].decode("ascii"))
            self.assertEqual(sorted(body), ["operationName", "query", "variables"])
            self.assertEqual(body["query"], self.model.DOCUMENTS[body["operationName"]])
            self.assertTrue(request["data"].isascii() and b" " not in request["data"][:9])

    def test_only_the_fixed_paths_documents_and_variables_are_sent(self):
        ctx = self.shopify._Context(FakeOpener(), FakeClock(), lambda: 0, None, SHOP, "products", 1)
        ctx.token = FAKE_TOKEN
        for operation, variables in (
            ("NoteSet", {"metafields": []}),
            ("Products", {"after": None}),
            ("Products", {"after": None, "query": None, "first": 50}),
            ("Identity", {"id": "x"}),
        ):
            with self.assertRaises(self.shopify.Failure) as caught:
                self.shopify.graphql(ctx, operation, variables)
            self.assertEqual(caught.exception.code, "request_refused")
        for path, body in (
            ("/admin/api/2026-10/graphql.json/", b"{}"),
            ("/admin/oauth/authorize", b"{}"),
            ("/admin/api/2026-07/graphql.json", b"{}"),
            (self.shopify.GRAPHQL_PATH, b"x" * 100001),
            (self.shopify.GRAPHQL_PATH, "text"),
        ):
            with self.assertRaises(self.shopify.Failure) as caught:
                self.shopify._post(ctx, {}, path, body, "application/json")
            self.assertEqual(caught.exception.code, "request_refused")
        ctx.token = FAKE_TOKEN + "\n"
        with self.assertRaises(self.shopify.Failure) as caught:
            self.shopify._post(ctx, {}, self.shopify.GRAPHQL_PATH, b"{}", "application/json")
        self.assertEqual(caught.exception.code, "request_refused")
        self.assertEqual(ctx.opener.requests, [])

    def test_at_most_seven_requests_per_command(self):
        ctx = self.shopify._Context(FakeOpener(), FakeClock(), lambda: 0, None, SHOP, "orders", 1)
        ctx.token, ctx.calls = FAKE_TOKEN, [{}] * 7
        with self.assertRaises(self.shopify.Failure) as caught:
            self.shopify._post(ctx, {}, self.shopify.GRAPHQL_PATH, b"{}", "application/json")
        self.assertEqual((caught.exception.code, ctx.opener.requests), ("request_refused", []))


class VersionPinTests(ScriptTestCase):
    def test_a_missing_or_other_api_version_keeps_nothing(self):
        for version in ("2026-07", None, "2027-01", " 2026-10", "2026-10, 2026-07"):
            reply = respond({"data": DATA}, version=version)
            result = self.execute(PRODUCTS, token_reply(), identity(), reply)
            self.assertError(result, "version_mismatch", 2)
            self.assertEqual(reply.read1_calls, 0, "the body is never read")
        stale = respond({"data": identity_data()}, version="2026-07")
        self.assertError(self.execute(PRODUCTS, token_reply(), stale), "version_mismatch", 2)
        for second in ("2026-07", "2026-10"):
            repeated = respond({"data": identity_data()})
            repeated.headers["X-Shopify-API-Version"] = second  # adds a second header line
            result = self.execute(PRODUCTS, token_reply(), repeated)
            self.assertError(result, "version_mismatch", 2)


class StatusMappingTests(ScriptTestCase):
    def failed(self, steps, code, exit_code):
        result = self.execute(PRODUCTS, *steps)
        self.assertError(result, code, exit_code)
        self.assertNotIn(PRIVATE, result[3])
        return result[1]["error"], result[2]

    def test_token_endpoint_statuses(self):
        for status, code, exit_code in (
            (400, "credentials_refused", 4),
            (401, "credentials_refused", 4),
            (403, "credentials_refused", 4),
            (404, "credentials_refused", 4),
            (422, "credentials_refused", 4),
            (418, "credentials_refused", 4),
            (402, "shop_frozen", 4),
            (423, "shop_locked", 4),
            (429, "rate_limited", 7),
            (430, "security_rejected", 4),
            (302, "shopify_unavailable", 8),
            (500, "shopify_unavailable", 8),
            (503, "shopify_unavailable", 8),
        ):
            error, opener = self.failed([http_error(status, url=TOKEN_URL)], code, exit_code)
            self.assertEqual((error["http_status"], len(opener.requests)), (status, 1))

    def test_oauth_error_names_only_the_documented_ones(self):
        for body, expected in (
            (b'{"error": "shop_not_permitted"}', "shop_not_permitted"),
            (
                b'{"error": "invalid_client", "error_description": "private-error-body-text"}',
                "invalid_client",
            ),
            (b'{"error": "private-error-body-text"}', None),
            (b'{"error": ["invalid_client"]}', None),
            (b"Oauth error shop_not_permitted", None),
            (b'{"error": "invalid_client", "error": "x"}', None),
        ):
            error, _ = self.failed(
                [http_error(400, body=body, url=TOKEN_URL)], "credentials_refused", 4
            )
            self.assertEqual(error.get("oauth_error"), expected, body)

    def test_graphql_endpoint_statuses(self):
        for status, code, exit_code in (
            (401, "unauthorized", 4),
            (402, "shop_frozen", 4),
            (403, "shop_forbidden", 4),
            (404, "route_not_found", 4),
            (400, "graphql_error", 1),
            (422, "graphql_error", 1),
            (423, "shop_locked", 4),
            (429, "rate_limited", 7),
            (430, "security_rejected", 4),
            (301, "shopify_unavailable", 8),
            (500, "shopify_unavailable", 8),
        ):
            error, opener = self.failed([token_reply(), http_error(status)], code, exit_code)
            self.assertEqual((error["http_status"], sent(opener)), (status, ["token", "Identity"]))

    def test_error_bodies_of_graphql_are_never_read(self):
        error = http_error(403)
        self.failed([token_reply(), error], "shop_forbidden", 4)
        self.assertTrue(error.fp is None or error.fp.closed)

    def test_retry_after_is_reported_only_when_it_is_digits(self):
        for value, expected in (("2", 2), ("1234567890", 1234567890), ("1e3", None), ("-1", None)):
            for value_case in (value, ""):
                headers = {"Retry-After": value_case} if value_case else {}
                steps = [token_reply(), http_error(429, headers)]
                error, _ = self.failed(steps, "rate_limited", 7)
                self.assertEqual(error.get("retry_after_seconds"), expected if value_case else None)

    def test_a_reply_other_than_200_is_not_success(self):
        for status in (201, 204, 299):
            reply = respond({"data": DATA}, status=status)
            error, _ = self.failed([token_reply(), identity(), reply], "shopify_unavailable", 8)
            self.assertEqual(error["http_status"], status)

    def test_network_failures_are_not_retried(self):
        verification = ssl.SSLCertVerificationError("certificate verify failed")
        for failure, code in (
            (urllib.error.URLError("refused"), "network_error"),
            (socket.timeout("timed out"), "network_error"),
            (ConnectionResetError("reset"), "network_error"),
            (http.client.RemoteDisconnected("gone"), "network_error"),
            (ssl.SSLError("handshake"), "network_error"),
            (verification, "tls_failed"),
            (urllib.error.URLError(verification), "tls_failed"),
        ):
            error, opener = self.failed([token_reply(), identity(), failure], code, 8)
            self.assertEqual((sorted(error), len(opener.requests)), (["code", "message"], 3))

    def test_failure_while_reading_the_body(self):
        def broken(response):
            raise http.client.IncompleteRead(b"partial")

        reply = FakeResponse(b'{"data":', {"X-Shopify-API-Version": "2026-10"}, on_read=broken)
        self.failed([token_reply(), identity(), reply], "network_error", 8)


class CapsTests(ScriptTestCase):
    limit = 4 * 1024 * 1024

    def test_content_length_over_the_cap_is_refused_unread(self):
        headers = {"Content-Length": str(self.limit + 1)}
        reply = respond({"data": DATA}, headers=headers)
        self.assertError(
            self.execute(PRODUCTS, token_reply(), identity(), reply), "bad_response", 1
        )
        self.assertEqual((reply.read1_calls, reply.closed), (0, True))

    def test_a_streamed_body_over_the_cap_is_refused(self):
        over = b'{"data": {}, "x": "' + b"a" * self.limit + b'"}'
        self.assertError(
            self.execute(PRODUCTS, token_reply(), identity(), respond(over)), "bad_response", 1
        )

    def test_json_must_be_a_strict_object(self):
        for body in (
            b"[]",
            b"null",
            b'{"data": NaN}',
            b'{"data": 1e400}',
            b'{"data": "\xff"}',
            b'{"data": {}, "data": {}}',
            b"",
            b'{"a":' * 100000 + b"1" + b"}" * 100000,
        ):
            result = self.execute(PRODUCTS, token_reply(), identity(), respond(body))
            self.assertError(result, "bad_response", 1)

    def test_token_replies_are_checked(self):
        for fields in (
            {"expires_in": 60},
            {"expires_in": 86401},
            {"expires_in": True},
            {"expires_in": "86399"},
            {"access_token": "has space"},
            {"access_token": ""},
            {"scope": 1},
        ):
            reply = token_reply(**fields)
            self.assertError(self.execute(PRODUCTS, reply), "bad_response", 1)
        self.assertEqual(self.execute(PRODUCTS, token_reply(61), identity(), graphql(DATA))[0], 0)

    def test_bodies_are_read_in_bounded_chunks(self):
        reply = respond({"data": DATA}, chunk=3)
        self.assertEqual(self.execute(PRODUCTS, token_reply(), identity(), reply)[0], 0)
        self.assertGreater(reply.read1_calls, 10)
        self.assertTrue(reply.closed)


class DeadlineTests(ScriptTestCase):
    def test_a_trickling_body_stops_at_the_command_deadline(self):
        reply = respond({"data": DATA, "pad": "a" * 200}, chunk=1)
        clock = FakeClock(step=1.0)
        result = self.execute(PRODUCTS, token_reply(), identity(), reply, clock=clock)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertTrue(reply.closed)

    def test_no_request_starts_with_less_than_20_seconds_left(self):
        result = self.execute(PRODUCTS, token_reply(), clock=FakeClock(step=61.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[1]["calls"], [])

    def test_the_socket_timeout_is_at_most_25_seconds(self):
        _, _, opener, _ = self.execute(PRODUCTS, token_reply(), identity(), graphql(DATA))
        self.assertEqual([request["timeout"] for request in opener.requests], [25, 25, 25])

    def test_the_socket_timeout_never_passes_the_command_deadline(self):
        for left in (22.0, 20.5):
            # The first reading sets the 80-second deadline; every later one leaves `left`.
            readings = iter([1000.0] + [1080.0 - left] * 50)
            steps = (token_reply(), identity(), graphql(DATA))
            result = self.execute(PRODUCTS, *steps, clock=lambda readings=readings: next(readings))
            self.assertEqual(result[0], 0)
            self.assertEqual([request["timeout"] for request in result[2].requests], [left] * 3)


class GraphQLErrorTests(ScriptTestCase):
    def failed(self, reply, code, exit_code, argv=PRODUCTS):
        result = self.execute(argv, token_reply(), identity(), reply)
        self.assertError(result, code, exit_code)
        self.assertNotIn("Secret message", result[3])
        self.assertEqual(len(result[2].requests), 3, "no second attempt")
        return result[1]

    def test_errors_discard_all_data(self):
        data = {"products": {"pageInfo": {"hasNextPage": False, "endCursor": None}}}
        data["products"]["nodes"] = [product_node(1, title="Kept title")]
        errors = [{"message": "Secret message", "extensions": {"code": "SOMETHING_ELSE"}}]
        envelope = self.failed(graphql(data, errors=errors), "graphql_error", 1)
        self.assertEqual(envelope["error"]["codes"], ["SOMETHING_ELSE"])
        self.assertNotIn("Kept title", json.dumps(envelope))

    def test_throttled_computes_the_wait_and_never_sleeps(self):
        errors = [{"message": "Secret message", "extensions": {"code": "THROTTLED"}}]
        envelope = self.failed(graphql(None, errors=errors), "throttled", 7)
        self.assertEqual(envelope["error"]["retry_after_seconds"], 1)
        cost = {
            "requestedQueryCost": 101,
            "throttleStatus": {"currentlyAvailable": 1, "restoreRate": 50},
        }
        envelope = self.failed(graphql(None, errors=errors, cost=cost), "throttled", 7)
        self.assertEqual(envelope["error"]["retry_after_seconds"], 2)
        self.assertEqual(
            envelope["error"]["throttle"], {"currentlyAvailable": 1, "restoreRate": 50}
        )
        for spent, expected in (
            (
                {
                    "requestedQueryCost": 5000,
                    "throttleStatus": {"currentlyAvailable": 0, "restoreRate": 50},
                },
                60,
            ),
            (
                {
                    "requestedQueryCost": 10,
                    "throttleStatus": {"currentlyAvailable": 900, "restoreRate": 50},
                },
                1,
            ),
            (
                {
                    "requestedQueryCost": 101,
                    "throttleStatus": {"currentlyAvailable": 0, "restoreRate": 0},
                },
                1,
            ),
            ({"requestedQueryCost": 101}, 1),
            (None, 1),
        ):
            self.assertEqual(self.model.wait(spent), expected, spent)
        mixed = errors + [{"message": "Secret message", "extensions": {"code": "ACCESS_DENIED"}}]
        self.failed(graphql(None, errors=mixed), "access_denied", 4)

    def test_a_null_cost_number_counts_as_absent(self):
        """A throttled query never ran, so Shopify may report its actual cost as null."""
        throttle = {"maximumAvailable": 2000.0, "currentlyAvailable": 1, "restoreRate": 50.0}
        cost = {"requestedQueryCost": 101, "actualQueryCost": None, "throttleStatus": throttle}
        errors = [{"message": "Secret message", "extensions": {"code": "THROTTLED"}}]
        envelope = self.failed(graphql(None, errors=errors, cost=cost), "throttled", 7)
        self.assertEqual(envelope["error"]["retry_after_seconds"], 2)
        self.assertEqual(envelope["error"]["throttle"], throttle)
        expected = {"requestedQueryCost": 101, "throttleStatus": throttle}
        self.assertEqual(envelope["calls"][2], {"endpoint": "Products", "cost": expected})
        costly = [{"message": "Secret message", "extensions": {"code": "MAX_COST_EXCEEDED"}}]
        self.failed(graphql(None, errors=costly, cost=cost), "request_too_costly", 1)
        nulls = {"requestedQueryCost": None, "throttleStatus": dict(throttle, restoreRate=None)}
        code, envelope, _, _ = self.execute(
            PRODUCTS, token_reply(), identity(), graphql(DATA, cost=nulls)
        )
        expected = {"throttleStatus": {"maximumAvailable": 2000.0, "currentlyAvailable": 1}}
        self.assertEqual((code, envelope["calls"][2]["cost"]), (0, expected))

    def test_codes_map_to_their_errors(self):
        for code, error, exit_code in (
            ("ACCESS_DENIED", "access_denied", 4),
            ("SHOP_INACTIVE", "shop_inactive", 4),
            ("MAX_COST_EXCEEDED", "request_too_costly", 1),
            ("INTERNAL_SERVER_ERROR", "shopify_unavailable", 8),
        ):
            errors = [{"message": "Secret message", "extensions": {"code": code, "cost": 1500}}]
            self.failed(graphql(None, errors=errors), error, exit_code)

    def test_unknown_and_code_less_errors_are_graphql_errors_outside_orders(self):
        errors = [{"message": "Secret message", "locations": [{"line": 1, "column": 2}]}]
        errors += [{"message": "x", "extensions": {"code": "lower_case"}}]
        errors += [{"message": "x", "extensions": {"code": "CODE_" + c}} for c in "ABCDEFG"]
        envelope = self.failed(graphql(None, errors=errors), "graphql_error", 1)
        self.assertEqual(envelope["error"]["codes"], ["CODE_" + c for c in "ABCDE"])

    def test_malformed_replies_are_bad_responses(self):
        for value in (
            {"data": DATA, "errors": "Secret message"},
            {"data": DATA, "errors": ["Secret message"]},
            {"data": DATA, "errors": None},
            {"data": None},
            {"data": []},
            {},
            {"data": DATA, "extensions": []},
            {"data": DATA, "extensions": {"cost": None}},
            {"data": DATA, "extensions": {"cost": {"requestedQueryCost": "101"}}},
            {"data": DATA, "extensions": {"cost": {"actualQueryCost": True}}},
            {"data": DATA, "extensions": {"cost": {"throttleStatus": []}}},
            {"data": DATA, "extensions": {"cost": {"throttleStatus": {"restoreRate": "50"}}}},
        ):
            self.failed(respond(value), "bad_response", 1)

    def test_the_documented_cost_shape_is_accepted_and_printed(self):
        reply = graphql(DATA, extra_key="ignored")
        reply.body = json.dumps(
            {"data": DATA, "extensions": {"cost": dict(COST, unknown=1)}}
        ).encode()
        code, envelope, _, _ = self.execute(PRODUCTS, token_reply(), identity(), reply)
        self.assertEqual(code, 0)
        self.assertEqual(envelope["calls"][0], {"endpoint": "token", "cost": None})
        expected = [{"endpoint": name, "cost": COST} for name in ("Identity", "Products")]
        self.assertEqual(envelope["calls"][1:], expected)
        empty = respond({"data": DATA, "errors": [], "extensions": {"other": 1}})
        code, envelope, _, _ = self.execute(PRODUCTS, token_reply(), identity(), empty)
        self.assertEqual((code, envelope["calls"][2]), (0, {"endpoint": "Products", "cost": None}))


class OutputContractTests(ScriptTestCase):
    def test_the_last_output_guard_refuses_what_cannot_be_trimmed(self):
        with mock.patch.object(self.shopify, "STDOUT_BUDGET", 900):
            result = self.execute(["whoami", "--shop=" + SHOP], token_reply(), identity())
        self.assertError(result, "output_too_large", 1)
        self.assertNotIn("Acme Store", result[3])

    def test_an_unexpected_error_names_only_its_type(self):
        def broken(ctx, command, options):
            raise FileNotFoundError(2, "No such file", "/Users/someone/private/path")

        with mock.patch.dict(self.shopify.HANDLERS, {"whoami": broken}):
            code, envelope, _, text = self.execute(["whoami", "--shop=" + SHOP])
        self.assertEqual((code, envelope["error"]["type"]), (1, "FileNotFoundError"))
        self.assertNotIn("someone", text)

    def test_every_error_code_has_one_fixed_ascii_message(self):
        for code, (exit_code, message) in self.shopify.ERRORS.items():
            self.assertIn(exit_code, (1, 2, 3, 4, 6, 7, 8), code)
            self.assertTrue(message and all(32 <= ord(c) <= 126 for c in message), code)
            self.assertNotIn("://", message)
        for code in ("network_error", "tls_failed", "deadline_exceeded", "shopify_unavailable"):
            self.assertTrue(self.shopify.ERRORS[code][1].endswith("no retry was made."), code)


if __name__ == "__main__":
    unittest.main()
