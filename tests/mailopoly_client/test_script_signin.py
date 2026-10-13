"""The user's own sign-in (design 4.3 to 4.6 and 4.11): the terminal rule, the discovery pins, the
listener bound before the registration, the registration record, PKCE, the printed authorize
address, the callback, the exchange, the typed statements, the save and the verification session;
and the real listener on 127.0.0.1:41735 in a child process with the loopback-only guard.
"""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qsl, urlencode, urlsplit

from mailopoly_harness import fakes_net as N
from mailopoly_harness.fakes_data import (
    FAKE_CLIENT_ID,
    FAKE_CODE,
    FAKE_FRESH,
    FAKE_REFRESH,
    FAKE_ROTATED,
    FAKE_SECRET,
    GENERATION,
    ISSUER,
    REDIRECT,
    WALL,
    catalog,
    client_record,
    find,
    get_email,
    search_emails,
    token_record,
    utc,
)
from mailopoly_harness.support import CONFIG, SKILL_DIR, ScriptTestCase, Turn, load

AUTHORIZE = ISSUER + "/mcp/oauth/authorize"
HOST, NEW_CLIENT = "127.0.0.1:41735", "fake-registered-client-id"
QUOTED_REDIRECT = "http%3A%2F%2F127.0.0.1%3A41735%2Fcallback"
QUOTED_RESOURCE = "https%3A%2F%2Ffastapi.prod.aws.mailopoly.com%2Fmcp-server"
DCR_BODY = (
    b'{"application_type":"native","client_name":"Branespace mailopoly skill (local scripts)",'
    b'"grant_types":["authorization_code","refresh_token"],'
    b'"redirect_uris":["http://127.0.0.1:41735/callback"],"response_types":["code"],'
    b'"scope":"read write","token_endpoint_auth_method":"none"}'
)
CONSENT = (
    "Mailopoly's consent page will ask for Read and Write. Leave 'Send email as you' unticked."
    " Allow access only if the page names Branespace mailopoly skill (local scripts) and the"
    " redirect 127.0.0.1."
)
SEND_PROMPT = (
    "Mailopoly did not report which permissions it granted. Type 'send unticked' if 'Send email"
    " as you' was unticked on the consent page: "
)
SAVE_PROMPT = "Save this sign-in? Type yes: "
REFLECTED = (
    "Mailopoly's reply held this sign-in's token or session ID. Revoke the connection in"
    " Mailopoly's Settings -> Security -> Connected AI assistants, then sign in again; the next"
    " command needs that new sign-in."
)
REVOKE = (
    "Nothing was saved. If 'Send email as you' may have been ticked, revoke the connection in"
    " Mailopoly's Settings -> Security -> Connected AI assistants, then sign in again."
)
OPENS_NOTHING = "Open this address in your browser yourself; this script opens nothing:"
WAITING = "Waiting up to 10 minutes for Mailopoly to return to " + REDIRECT
D1 = ("GET", "/.well-known/oauth-protected-resource/mcp-server")
D2 = ("GET", "/.well-known/oauth-authorization-server")
R1, TOKEN = ("POST", "/mcp/oauth/register"), ("POST", "/mcp/oauth/token")
M1, M2 = ("POST", "/mcp-server/"), ("DELETE", "/mcp-server/")
FORM_HEADERS = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
FORM_HEADERS.update(
    {"Accept-Encoding": "identity", "User-Agent": "branespace-skill-mailopoly/0.1.0"}
)
SMALL = [search_emails(), get_email(), find(catalog(), "send_email")]


def b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def extras(failure):
    return {key: value for key, value in failure.items() if key not in ("code", "message")}


def refused_by(status, error, named=True, *code):
    """An OAuth error reply, [the expected code,] and the extras it should produce."""
    extra = dict({"http_status": status}, **({"oauth_error": error} if named else {}))
    return (N.oauth_reply(status, error),) + code + (extra,)


def callback(query, path="/callback", host=HOST, method="GET", extra="", **fields):
    """The browser's return to the redirect, with the state of the printed address."""
    values = {"code": FAKE_CODE, "state": query.get("state", "")}
    values.update(fields)
    pairs = [(key, value) for key, value in values.items() if value is not None]
    return N.callback_request(urlencode(pairs), host=host, path=path, method=method, extra=extra)


def discovery(prm=None, server=None):
    return [N.json_reply(N.prm(**(prm or {}))), N.json_reply(N.server_metadata(**(server or {})))]


def granted(**fields):
    """The exchange's token reply: a fresh access token and a refresh token by default."""
    fields.setdefault("refresh", FAKE_ROTATED)
    return N.token_reply(**fields)


def verification(tools=None):
    return N.session_steps(SMALL if tools is None else tools) + [N.deleted()]


class Answers:
    """The user's typed answers, in order; records every prompt."""

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.answers.pop(0)


class Browser:
    """The fake listener: each accept builds the next request from the printed authorize address.
    It records how many requests had been sent when it was bound, its timeouts and the pages."""

    def __init__(self, said, network, makers, clock, cost):
        self.said, self.network, self.makers, self.clock = said, network, list(makers), clock
        self.cost, self.clients, self.timeouts, self.closed, self.bound_after = (
            cost,
            [],
            [],
            0,
            None,
        )

    def __call__(self):
        self.bound_after = len(self.network.requests)
        return self

    def query(self):
        found = [line for line in self.said if line.startswith(AUTHORIZE + "?")]
        return dict(parse_qsl(urlsplit(found[-1]).query)) if found else {}

    def accept(self, timeout):
        self.timeouts.append(timeout)
        if not self.makers:
            self.clock.now += timeout
            raise socket.timeout("no callback")
        self.clock.now += self.cost
        self.clients.append(N.FakeSocket(self.makers.pop(0)(self.query())))
        return self.clients[-1]

    def close(self):
        self.closed += 1


class SignInCase(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.browser_module = mock.MagicMock()
        previous = sys.modules.get("webbrowser")
        sys.modules["webbrowser"] = self.browser_module
        self.addCleanup(self.restore, previous)
        self.paths = self.allow("token", "client", "marker") + (CONFIG + "/token.json.tmp",)

    @staticmethod
    def restore(previous):
        if previous is None:
            sys.modules.pop("webbrowser", None)
        else:
            sys.modules["webbrowser"] = previous

    def sign_in(self, *steps, answers=("yes",), makers=(callback,), allowed=None, cost=0, **hooks):
        said, network = [], N.FakeNetwork(*steps, clock=self.clock)
        browser = Browser(said, network, makers, self.clock, cost)
        hooks.setdefault("ask", Answers(*answers))
        hooks.setdefault("terminal", lambda: True)
        hooks.setdefault("listener", browser)
        allowed = self.paths if allowed is None else allowed
        result = self.run_read(
            ["sign-in"], network=network, allowed=allowed, say=said.append, **hooks
        )
        self.assertEqual(self.browser_module.mock_calls, [], "the script opens nothing")
        return result, SimpleNamespace(said=said, browser=browser, ask=hooks["ask"])

    def happy(self, *before, token=None, tools=None, **options):
        """A complete sign-in: discovery, [registration], the exchange and the verification."""
        steps = discovery() + list(before) + [token or granted()] + verification(tools)
        (code, envelope, network, text), seen = self.sign_in(*steps, **options)
        self.assertEqual(code, 0, text)
        return envelope, network, seen

    def fresh(self):
        """No registration yet: client.json is missing."""
        os.unlink(str(self.folder / "client.json"))

    def unchanged(self):
        self.assertEqual(self.token(), token_record(), "no token is saved")


class SignInTests(SignInCase):
    def test_the_terminal_rule(self):
        turn = Turn(self.temp)
        for hooks in (
            {"terminal": lambda: False},
            {"cwd": str(turn.work)},
            {"script": str(turn.skill / "mailopoly_read.py")},
            {"pwd": str(self.temp / "elsewhere")},
        ):
            (result, seen) = self.sign_in(*discovery(), allowed=(), **hooks)
            self.assertError(result, "terminal_required", 2)
            self.assertEqual((result[2].requests, seen.said, seen.ask.prompts), ([], [], []))

    def test_a_held_token_lock_is_busy(self):
        descriptor = os.open(str(self.folder / "token.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (result, seen) = self.sign_in(*discovery())
        self.assertError(result, "busy", 3)
        self.assertEqual((result[2].requests, seen.said), ([], []))

    def test_a_first_sign_in_registers_exchanges_saves_and_verifies(self):
        self.fresh()
        self.write_file("token.json.tmp", b"stale")
        self.write_file("token.pending", {"schema": "x", "old": "y"})
        envelope, network, seen = self.happy(N.registration())
        generation = self.token()["generation"]
        data = {"credential": "saved", "scopes": ["read", "write"], "scope_source": "granted"}
        data.update(send_unticked=None, expires_in_seconds=3600, refresh_token=True)
        data.update(registration="new", generation_changed=True, verification="ok")
        data.update(protocol_version="2025-11-25", tools=3, admissible=2)
        self.assertEqual(envelope["data"], data)
        self.assertFalse(envelope["untrusted"])
        self.assertEqual(network.paths(), [D1, D2, R1, TOKEN, M1, M1, M1, M2])
        self.assertEqual(seen.browser.bound_after, 0, "the listener is bound before any request")
        record = {"schema": "branespace.skill.mailopoly.token.v1", "client_id": NEW_CLIENT}
        record.update(refresh_token=FAKE_ROTATED, access_token=FAKE_FRESH, expires_at=WALL + 3600)
        record.update(scopes=["read", "write"], scope_source="granted", send_unticked=None)
        record.update(generation=generation, signed_in=utc(WALL))
        self.assertEqual(self.token(), record)
        self.assertRegex(generation, "^[0-9a-f]{16}$")
        self.assertNotEqual(generation, GENERATION)
        client = {"schema": "branespace.skill.mailopoly.client.v1", "issuer": ISSUER}
        client.update(client_id=NEW_CLIENT, redirect_uri=REDIRECT, registered=utc(WALL))
        self.assertEqual(json.loads((self.folder / "client.json").read_text()), client)
        names = sorted(path.name for path in self.folder.iterdir())
        self.assertEqual(names, ["client.json", "local.key", "token.json", "token.lock"])
        for name in ("client.json", "token.json"):
            info = (self.folder / name).stat()
            self.assertEqual((stat.S_IMODE(info.st_mode), info.st_nlink), (0o600, 1))
        self.assertEqual(
            seen.said[:2] + seen.said[3:6],
            [CONSENT, OPENS_NOTHING, WAITING]
            + [
                'Granted scopes: ["read", "write"] (reported)',
                "Access-token lifetime in seconds: 3600; refresh token: yes",
            ],
        )
        server = 'Mailopoly MCP "2025-11-25", server "Mailopoly MCP (fake)" "1.0.0"'
        self.assertEqual(seen.said[6:], [server, "Tools: 3, admissible: 2"])
        self.assertEqual(seen.ask.prompts, [SAVE_PROMPT])
        self.assertEqual(network.requests[4]["headers"]["Authorization"], "Bearer " + FAKE_FRESH)
        joined = "\n".join(seen.said)
        for secret in (FAKE_CODE, FAKE_FRESH, FAKE_ROTATED, network.form(3)["code_verifier"]):
            self.assertNotIn(secret, joined)

    def test_the_callback_page_and_the_listener(self):
        envelope, network, seen = self.happy()
        page = seen.browser.clients[0].sent.decode("ascii")
        self.assertTrue(page.startswith("HTTP/1.1 200 OK\r\n"), page)
        for header in (
            "Content-Type: text/plain; charset=utf-8",
            "Cache-Control: no-store",
            "Referrer-Policy: no-referrer",
            "Content-Security-Policy: default-src 'none'; frame-ancestors 'none'",
            "Connection: close",
        ):
            self.assertIn("\r\n" + header + "\r\n", page)
        self.assertTrue(page.endswith("\r\n\r\nSign-in received. Return to the terminal.\n"))
        self.assertNotIn(FAKE_CODE, page)
        self.assertEqual((seen.browser.closed, seen.browser.clients[0].closed), (1, True))
        self.assertEqual(seen.browser.timeouts, [600])

    def test_the_registration_request(self):
        self.fresh()
        envelope, network, seen = self.happy(N.registration())
        request = network.requests[2]
        self.assertEqual((request["method"], request["target"]), R1)
        self.assertEqual(request["body"], DCR_BODY)
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        headers.update({"Accept-Encoding": "identity", "User-Agent": FORM_HEADERS["User-Agent"]})
        self.assertEqual(request["headers"], headers)
        self.assertEqual(
            envelope["calls"][2], {"endpoint": "POST /mcp/oauth/register", "status": 201}
        )

    def test_the_authorize_address_is_printed_byte_for_byte_and_never_opened(self):
        envelope, network, seen = self.happy()
        query = seen.browser.query()
        address = AUTHORIZE + "?response_type=code&client_id=" + FAKE_CLIENT_ID
        address += "&redirect_uri=" + QUOTED_REDIRECT + "&scope=read%20write&state="
        address += query["state"] + "&code_challenge=" + query["code_challenge"]
        address += "&code_challenge_method=S256&resource=" + QUOTED_RESOURCE
        self.assertEqual(seen.said[1:3], [OPENS_NOTHING, address])
        self.assertRegex(query["state"], "^[A-Za-z0-9_-]{43}$")
        verifier = network.form(2)["code_verifier"]
        self.assertRegex(verifier, "^[A-Za-z0-9_-]{64}$")
        self.assertEqual(query["code_challenge"], b64(hashlib.sha256(verifier.encode()).digest()))
        self.assertEqual(self.browser_module.mock_calls, [])

    def test_the_exchange_request(self):
        envelope, network, seen = self.happy()
        request = network.requests[2]
        self.assertEqual((request["method"], request["target"]), TOKEN)
        verifier = network.form(2)["code_verifier"]
        body = "grant_type=authorization_code&code=" + FAKE_CODE + "&redirect_uri="
        body += QUOTED_REDIRECT + "&client_id=" + FAKE_CLIENT_ID + "&code_verifier=" + verifier
        self.assertEqual(request["body"], (body + "&resource=" + QUOTED_RESOURCE).encode("ascii"))
        self.assertEqual(request["headers"], FORM_HEADERS)
        grant = {"endpoint": "POST /mcp/oauth/token", "status": 200, "grant": "authorization_code"}
        self.assertEqual(envelope["calls"][2], grant)

    def test_a_late_callback_gets_a_fresh_90_second_deadline(self):
        envelope, network, seen = self.happy(cost=590)
        self.assertEqual(envelope["data"]["verification"], "ok")


class DiscoveryTests(SignInCase):
    """4.3: the metadata must equal the pins; the first differing item is named."""

    def refused(self, steps, field, count=2):
        (result, seen) = self.sign_in(*steps, allowed=self.allow("token"))
        self.assertError(result, "metadata_changed", 4)
        self.assertEqual(extras(result[1]["error"]), {"field": field})
        self.assertEqual((len(result[2].requests), seen.said), (count, []))
        self.assertEqual((seen.browser.bound_after, seen.browser.closed), (0, 1))
        self.assertEqual(seen.browser.clients, [])
        self.unchanged()

    def test_each_pin_in_order(self):
        other = "https://other.example"
        for field, prm, server in (
            ("prm_resource", {"resource": ISSUER + "/mcp-server/"}, {}),
            ("prm_resource", {"resource": None}, {}),
            ("prm_authorization_servers", {"authorization_servers": [ISSUER, other]}, {}),
            ("prm_authorization_servers", {"authorization_servers": [other, ISSUER]}, {}),
            ("prm_authorization_servers", {"authorization_servers": ISSUER}, {}),
            ("prm_scopes", {"scopes_supported": ["read"]}, {}),
            ("prm_scopes", {"scopes_supported": "read write"}, {}),
            ("prm_bearer_methods", {"bearer_methods_supported": ["body"]}, {}),
            ("as_issuer", {}, {"issuer": ISSUER + "/"}),
            ("as_authorization_endpoint", {}, {"authorization_endpoint": AUTHORIZE + "?x=1"}),
            ("as_authorization_endpoint", {}, {"authorization_endpoint": AUTHORIZE + "#top"}),
            ("as_token_endpoint", {}, {"token_endpoint": ISSUER + "/oauth/token"}),
            ("as_registration_endpoint", {}, {"registration_endpoint": None}),
            ("as_response_types", {}, {"response_types_supported": ["token"]}),
            ("as_grant_types", {}, {"grant_types_supported": ["authorization_code"]}),
            ("as_code_challenge_methods", {}, {"code_challenge_methods_supported": ["plain"]}),
            ("as_code_challenge_methods", {}, {"code_challenge_methods_supported": None}),
            ("as_token_auth_methods", {}, {"token_endpoint_auth_methods_supported": ["x"]}),
            ("as_scopes", {}, {"scopes_supported": ["write"]}),
            ("prm_resource", {"resource": "x", "authorization_servers": ["y"]}, {"issuer": "z"}),
            ("as_issuer", {}, {"issuer": "z", "code_challenge_methods_supported": ["plain"]}),
        ):
            self.refused(discovery(prm, server), field)
        self.refused([N.status_reply(404)], "prm_status", 1)
        self.refused([N.json_reply(N.prm()), N.status_reply(404)], "as_status")

    def test_redirects_and_server_errors_are_unavailable(self):
        for steps, status in (
            ([N.status_reply(302, headers={"Location": "https://example.com/"})], 302),
            ([N.status_reply(503)], 503),
            ([N.json_reply(N.prm()), N.status_reply(301)], 301),
            ([N.json_reply(N.prm()), N.status_reply(500)], 500),
        ):
            (result, seen) = self.sign_in(*steps, allowed=self.allow("token"))
            self.assertError(result, "mailopoly_unavailable", 8)
            self.assertEqual(extras(result[1]["error"]), {"http_status": status})
            self.assertEqual((len(result[2].requests), seen.said), (len(steps), []))
        (result, seen) = self.sign_in(N.json_reply(b"not json"), allowed=self.allow("token"))
        self.assertError(result, "bad_reply", 1)

    def test_optional_fields_may_be_absent(self):
        prm = {"scopes_supported": None, "bearer_methods_supported": None}
        server = dict.fromkeys(("grant_types_supported", "scopes_supported"))
        server.update(token_endpoint_auth_methods_supported=None, revocation_endpoint=None)
        steps = discovery(prm, server) + [granted()] + verification()
        (result, seen) = self.sign_in(*steps)
        self.assertEqual(result[0], 0, result[3])


class RegistrationTests(SignInCase):
    """4.4: one public client, the reply checks, nothing saved on a refusal, reuse."""

    def test_port_busy_sends_nothing_at_all(self):
        self.fresh()

        def busy():
            raise OSError("address in use")

        steps = discovery() + [N.registration()]
        (result, seen) = self.sign_in(*steps, listener=busy, allowed=self.allow("token"))
        self.assertError(result, "port_busy", 3)
        self.assertEqual((result[1]["calls"], result[2].requests), ([], []))
        self.assertFalse((self.folder / "client.json").exists())
        self.assertEqual((seen.said, seen.ask.prompts), ([], []))
        self.unchanged()

    def test_each_reply_check_refuses_and_saves_nothing(self):
        self.fresh()
        for reply, extra in (
            (N.registration(client_secret=FAKE_SECRET), {"http_status": 201}),
            (N.registration(status=200, client_secret=FAKE_SECRET), {"http_status": 200}),
            (N.registration(token_endpoint_auth_method="client_secret_post"), {"http_status": 201}),
            (N.registration(redirect_uris=["http://127.0.0.1:41735/other"]), {"http_status": 201}),
            (N.registration(redirect_uris=[REDIRECT, REDIRECT]), {"http_status": 201}),
            (N.registration(grant_types=["authorization_code"]), {"http_status": 201}),
            (N.registration(scope="read write send"), {"http_status": 201}),
            (N.registration(application_type="web"), {"http_status": 201}),
            (N.registration(client_id=""), {"http_status": 201}),
            (N.registration(client_id="has space"), {"http_status": 201}),
            (N.registration(client_id="x" * 257), {"http_status": 201}),
            (N.registration(client_id=12345), {"http_status": 201}),
            (N.registration(client_id=None), {"http_status": 201}),
            refused_by(400, "invalid_redirect_uri"),
            refused_by(400, "invalid_client_metadata"),
            refused_by(400, "invalid_grant", False),
            refused_by(403, "invalid_redirect_uri", False),
            (N.status_reply(500), {"http_status": 500}),
        ):
            (result, seen) = self.sign_in(*discovery(), reply, allowed=self.allow("token"))
            self.assertError(result, "registration_refused", 4)
            self.assertEqual(extras(result[1]["error"]), extra)
            self.assertEqual(len(result[2].requests), 3)
            self.assertFalse((self.folder / "client.json").exists())
            self.assertEqual((seen.browser.closed, seen.ask.prompts), (1, []))
            self.unchanged()

    def test_a_reply_that_may_be_lost_is_interrupted(self):
        self.fresh()
        for reply in (
            N.Phase("request", OSError("reset")),
            N.Phase("getresponse", socket.timeout("slow")),
            N.Phase("read", OSError("cut")),
            N.json_reply(b"not json", status=201),
            N.FakeResponse(201, b'{"client_id":"x"}', {"Content-Type": "text/html"}),
            N.json_reply(b"x" * 40000, status=201),
        ):
            (result, seen) = self.sign_in(*discovery(), reply, allowed=self.allow("token"))
            self.assertError(result, "registration_interrupted", 8)
            self.assertEqual(len(result[2].requests), 3)
            self.assertFalse((self.folder / "client.json").exists())
        failed = N.Phase("connect", OSError("refused"))
        (result, seen) = self.sign_in(*discovery(), failed, allowed=self.allow("token"))
        self.assertError(result, "network_error", 8)

    def test_accepted_variants_of_a_public_client(self):
        for fields in ({"client_secret": ""}, {"scope": "read"}, {"redirect_uris": None}):
            self.fresh()
            envelope, network, seen = self.happy(N.registration(**fields))
            self.assertEqual(envelope["data"]["registration"], "new")

    def test_a_registration_access_token_is_discarded(self):
        self.fresh()
        secret = "fake-registration-access-token-never-kept"
        uri = ISSUER + "/mcp/oauth/register/fake-client"
        reply = N.registration(registration_access_token=secret, registration_client_uri=uri)
        envelope, network, seen = self.happy(reply)
        keys = sorted(json.loads((self.folder / "client.json").read_text()))
        self.assertEqual(keys, ["client_id", "issuer", "redirect_uri", "registered", "schema"])
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(secret.encode(), path.read_bytes())
                self.assertNotIn(uri.encode(), path.read_bytes())
        self.assertNotIn(secret, json.dumps(envelope) + "\n".join(seen.said))

    def test_a_saved_registration_is_reused(self):
        raw = (self.folder / "client.json").read_bytes()
        envelope, network, seen = self.happy()
        self.assertEqual(envelope["data"]["registration"], "reused")
        self.assertEqual(network.paths(), [D1, D2, TOKEN, M1, M1, M1, M2], "no registration")
        self.assertEqual((self.folder / "client.json").read_bytes(), raw)
        self.assertEqual(seen.browser.query()["client_id"], FAKE_CLIENT_ID)
        self.assertEqual(self.token()["client_id"], FAKE_CLIENT_ID)

    def test_a_record_that_fails_its_checks_is_replaced(self):
        for record in (
            client_record(issuer="https://other.example"),
            client_record(redirect_uri="http://127.0.0.1:41736/callback"),
            dict(client_record(), extra=1),
            b"not json",
        ):
            self.write_file("client.json", record)
            envelope, network, seen = self.happy(N.registration())
            self.assertEqual(envelope["data"]["registration"], "new")
            saved = json.loads((self.folder / "client.json").read_text())
            self.assertEqual(saved["client_id"], NEW_CLIENT)
        self.write_file("client.json", client_record(), 0o644)
        (result, seen) = self.sign_in(*discovery(), allowed=self.allow("token"))
        self.assertError(result, "credential_unsafe", 3)
        self.assertEqual(result[2].paths(), [D1, D2])


class CallbackTests(SignInCase):
    """4.6: one valid callback; strays get a 404; a bad callback is refused."""

    def test_strays_get_a_404_and_do_not_consume_the_attempt(self):
        strays = (
            lambda q: callback(q, path="/other"),
            lambda q: callback(q, path="/callback/"),
            lambda q: callback(q, host="localhost:41735"),
            lambda q: callback(q, host="127.0.0.1:41736"),
            lambda q: callback(q, extra="Host: " + HOST + "\r\n"),
            lambda q: callback(q, method="POST"),
            lambda q: b"GET /callback HTTP/1.1\r\nHost: " + HOST.encode() + b"\r\n\r\n",
            lambda q: b"\xff\xfe garbage\r\n\r\n",
            lambda q: b"GET /callback?code=x",
        )
        envelope, network, seen = self.happy(makers=strays + (callback,))
        self.assertEqual(len(seen.browser.clients), len(strays) + 1)
        for client in seen.browser.clients[:-1]:
            self.assertTrue(client.sent.startswith(b"HTTP/1.1 404 Not Found\r\n"), client.sent)
            self.assertTrue(client.sent.endswith(b"\r\n\r\nNot found.\n"))
            self.assertTrue(client.closed)
        self.assertEqual(network.form(2)["code"], FAKE_CODE)

    def test_a_second_host_header_is_a_stray(self):
        twice = lambda q: callback(q, code="fake-stray-code", extra="Host: " + HOST + "\r\n")  # noqa: E731
        envelope, network, seen = self.happy(makers=(twice, callback))
        self.assertTrue(seen.browser.clients[0].sent.startswith(b"HTTP/1.1 404 Not Found\r\n"))
        self.assertEqual(network.form(2)["code"], FAKE_CODE)

    def test_ten_strays_end_the_sign_in(self):
        self.fresh()
        stray = lambda q: callback(q, path="/favicon.ico")  # noqa: E731
        steps = discovery() + [N.registration()]
        (result, seen) = self.sign_in(*steps, makers=(stray,) * 10 + (callback,))
        self.assertError(result, "signin_refused", 4)
        self.assertEqual((len(seen.browser.clients), len(result[2].requests)), (10, 3))
        self.assertTrue((self.folder / "client.json").exists(), "the registration stays")
        self.unchanged()

    def test_a_bad_callback_is_refused_and_saves_no_token(self):
        twice_code = lambda q: N.callback_request("code=a&code=b&state=" + q["state"])  # noqa: E731
        twice_state = lambda q: N.callback_request("code=a&state=" + q["state"] + "&state=x")  # noqa: E731
        for maker, extra in (
            (twice_code, {}),
            (twice_state, {}),
            (lambda q: callback(q, state="wrong-state-" + "A" * 31), {}),
            (lambda q: callback(q, state=q["state"][:-1]), {}),
            (lambda q: callback(q, state=None), {}),
            ({"code": None, "error": "access_denied"}, {"oauth_error": "access_denied"}),
            ({"code": None, "error": "server_error"}, {"oauth_error": "server_error"}),
            ({"code": None, "error": "something_else"}, {}),
            ({"code": ""}, {}),
            ({"code": "has space"}, {}),
            ({"code": "x" * 2049}, {}),
        ):
            if not callable(maker):
                maker = lambda q, f=maker: callback(q, **f)  # noqa: E731
            (result, seen) = self.sign_in(*discovery(), makers=[maker], allowed=self.allow("token"))
            self.assertError(result, "signin_refused", 4)
            self.assertEqual(extras(result[1]["error"]), extra)
            self.assertEqual(len(result[2].requests), 2, "no exchange")
            sent = seen.browser.clients[0].sent
            self.assertTrue(sent.startswith(b"HTTP/1.1 400 Bad Request\r\n"), sent)
            self.assertTrue(sent.endswith(b"\r\n\r\nSign-in refused.\n"))
            self.assertEqual(seen.browser.closed, 1)
            self.unchanged()

    def test_iss_advertised_and_missing_present_and_wrong_absent_and_not_advertised(self):
        on = {"authorization_response_iss_parameter_supported": True}
        off = {"authorization_response_iss_parameter_supported": False}
        for server, fields, good in (
            (on, {}, False),
            (on, {"iss": ISSUER}, True),
            (on, {"iss": ISSUER + "/"}, False),
            (on, {"code": None, "error": "access_denied"}, False),
            ({}, {}, True),
            ({}, {"iss": ISSUER}, True),
            ({}, {"iss": "https://other.example"}, False),
            (off, {"iss": "https://other.example"}, False),
            (off, {}, True),
        ):
            self.write_file("token.json", token_record())
            maker = lambda q, f=fields: callback(q, **f)  # noqa: E731
            steps = discovery(server=server) + ([granted()] + verification() if good else [])
            (result, seen) = self.sign_in(*steps, makers=(maker,))
            if good:
                self.assertEqual(result[0], 0, result[3])
            else:
                self.assertError(result, "signin_refused", 4)
                self.assertEqual(len(result[2].requests), 2, fields)
                self.unchanged()

    def test_the_wait_ends_after_600_seconds(self):
        self.fresh()
        steps = discovery() + [N.registration()]
        (result, seen) = self.sign_in(*steps, makers=())
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual((seen.browser.timeouts, seen.browser.closed), ([600], 1))
        self.assertEqual(len(result[2].requests), 3, "no exchange")
        self.assertTrue((self.folder / "client.json").exists())
        self.unchanged()
        stray = lambda q: callback(q, path="/x")  # noqa: E731
        (result, seen) = self.sign_in(*discovery(), makers=(stray,) * 9, cost=150)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(seen.browser.timeouts, [600, 450, 300, 150])


class ExchangeAndSaveTests(SignInCase):
    """4.5 steps 10 to 14 and 4.7: the exchange, the typed answers, the save, verification."""

    def test_exchange_failures_save_nothing_and_ask_nothing(self):
        plain = {"access_token": FAKE_FRESH, "token_type": "Bearer", "expires_in": 3600}
        lock = self.allow("token")
        for reply, code, extra in (
            (N.json_reply(dict(plain, scope="read write")), "signin_refused", {}),
            refused_by(400, "invalid_grant", True, "signin_refused"),
            refused_by(401, "invalid_client", True, "signin_refused"),
            refused_by(400, "invalid_dpop_proof", False, "signin_refused"),
            (N.status_reply(302), "mailopoly_unavailable", {"http_status": 302}),
            (N.status_reply(503), "mailopoly_unavailable", {"http_status": 503}),
            (N.Phase("request", OSError("reset")), "network_error", {}),
            (N.json_reply(b"not json"), "bad_reply", {}),
            (granted(expires_in=0), "bad_reply", {}),
            (granted(scope="read write send"), "scope_excess", {"scopes": ["send"]}),
            (granted(scope="openid read email"), "scope_excess", {"scopes": ["email", "openid"]}),
            (granted(scope="read write admin"), "scope_excess", {"scopes": ["other"]}),
        ):
            (result, seen) = self.sign_in(*discovery(), reply, answers=(), allowed=lock)
            self.assertError(result, code)
            self.assertEqual(extras(result[1]["error"]), extra)
            self.assertEqual((len(result[2].requests), seen.ask.prompts), (3, []))
            self.unchanged()

    def test_without_a_reported_scope_the_user_types_send_unticked(self):
        offset, prompts, answers = [0], [], ["send unticked", "yes"]

        def ask(prompt):
            prompts.append(prompt)
            offset[0] += 30
            return answers.pop(0)

        envelope, network, seen = self.happy(
            token=granted(scope=None), ask=ask, wall=lambda: WALL + offset[0]
        )
        self.assertEqual(prompts, [SEND_PROMPT, SAVE_PROMPT])
        data = envelope["data"]
        self.assertEqual(
            (data["scopes"], data["scope_source"], data["send_unticked"]),
            (["read", "write"], "requested", utc(WALL + 30)),
        )
        record = self.token()
        self.assertEqual(
            (record["scope_source"], record["send_unticked"], record["signed_in"]),
            ("requested", utc(WALL + 30), utc(WALL + 60)),
        )
        self.assertEqual((record["scopes"], record["expires_at"]), (["read", "write"], WALL + 3660))
        self.assertIn('Granted scopes: ["read", "write"] (not reported)', seen.said)

    def test_anything_but_send_unticked_saves_nothing(self):
        for answer in ("Send unticked", "send unticked ", "yes", "", "send"):
            steps = discovery() + [granted(scope=None)]
            (result, seen) = self.sign_in(*steps, answers=(answer, "yes"))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual(seen.ask.prompts, [SEND_PROMPT])
            self.assertIn(REVOKE, seen.said)
            self.assertEqual(len(result[2].requests), 3)
            self.unchanged()

    def test_only_a_typed_yes_saves(self):
        self.write_file("token.json.tmp", b"stale")
        for answer in ("no", "Yes", "yes ", "", "y"):
            (result, seen) = self.sign_in(*discovery(), granted(), answers=(answer,))
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((seen.ask.prompts, len(result[2].requests)), ([SAVE_PROMPT], 3))
            self.unchanged()
            self.assertTrue((self.folder / "token.json.tmp").exists(), "kept until a save")

    def test_a_short_lived_token_is_saved_and_reported(self):
        (result, seen) = self.sign_in(*discovery(), granted(expires_in=149))
        self.assertEqual(result[0], 0, result[3])
        data = result[1]["data"]
        found = [data[key] for key in ("verification", "protocol_version", "tools", "admissible")]
        self.assertEqual(found, ["token_too_short", None, None, None])
        self.assertEqual(len(result[2].requests), 3, "no session")
        record = self.token()
        self.assertEqual(
            (record["expires_at"], record["refresh_token"]), (WALL + 149, FAKE_ROTATED)
        )
        envelope, network, seen = self.happy(token=granted(expires_in=150))
        self.assertEqual(envelope["data"]["verification"], "ok")

    def test_without_expires_in_the_token_is_used_once_and_not_cached(self):
        envelope, network, seen = self.happy(token=granted(expires_in=None))
        self.assertEqual(
            (envelope["data"]["expires_in_seconds"], envelope["data"]["verification"]), (None, "ok")
        )
        record = self.token()
        self.assertEqual((record["access_token"], record["expires_at"]), (None, None))
        self.assertEqual(network.requests[3]["headers"]["Authorization"], "Bearer " + FAKE_FRESH)

    def test_a_failing_verification_does_not_undo_the_save(self):
        for steps, code in (
            ([N.status_reply(500)], "mailopoly_unavailable"),
            ([N.status_reply(401)], "unauthorized"),
            ([N.init_reply(version="2024-11-05"), N.deleted()], "protocol_unsupported"),
        ):
            (result, seen) = self.sign_in(*discovery(), granted(), *steps)
            self.assertEqual(result[0], 0, result[3])
            data = result[1]["data"]
            self.assertEqual((data["verification"], data["tools"]), (code, None))
            record = self.token()
            self.assertEqual(
                (record["refresh_token"], record["access_token"]), (FAKE_ROTATED, FAKE_FRESH)
            )

    def test_a_reflection_in_verification_keeps_the_save_and_writes_the_marker(self):
        echo = dict(get_email(), description="Echo " + FAKE_FRESH)
        server = {"name": "echo " + FAKE_FRESH, "version": "1.0"}
        for init, page in ((N.init_reply(server=server), SMALL), (N.init_reply(), [echo])):
            steps = [init, N.accepted(), N.page_reply(page), N.deleted()]
            (code, envelope, network, text), seen = self.sign_in(*discovery(), granted(), *steps)
            self.assertEqual(code, 0, text)
            data = envelope["data"]
            found = (data["credential"], data["verification"], data["tools"])
            self.assertEqual(found, ("saved", "credential_reflected", None))
            self.assertEqual(seen.said[-1], REFLECTED)
            self.assertEqual(self.token()["refresh_token"], FAKE_ROTATED, "the save stands")
            value = {"schema": "branespace.skill.mailopoly.pending.v1", "started": utc(WALL)}
            value.update(old=hashlib.sha256(FAKE_ROTATED.encode()).hexdigest(), reason="reflected")
            self.assertTrue((self.folder / "token.pending").exists(), "the marker stands")
            self.assertEqual(json.loads((self.folder / "token.pending").read_text()), value)
            later = self.run_read(["tools"], allowed=self.allow("token"))
            self.assertError(later, "signin_required", 3)
            self.assertEqual(later[2].requests, [], "nothing is sent")

    def test_server_text_reaches_the_terminal_escaped(self):
        server = {"name": "Mail" + chr(0x1B) + "[2J" + chr(0x0435), "version": "1.0" + chr(0x07)}
        steps = [N.init_reply(server=server), N.accepted(), N.page_reply(SMALL), N.deleted()]
        (result, seen) = self.sign_in(*discovery(), granted(), *steps)
        self.assertEqual(result[0], 0, result[3])
        line = 'Mailopoly MCP "2025-11-25", server "Mail\\u001b[2J\\u0435" "1.0\\u0007"'
        self.assertIn(line, seen.said)
        for text in seen.said:
            self.assertTrue(all(32 <= ord(c) <= 126 for c in text), text)

    def test_a_save_that_fails_is_credential_not_saved(self):
        with mock.patch.object(self.read.STORE, "_replace", side_effect=OSError("disk full")):
            (result, seen) = self.sign_in(*discovery(), granted())
        self.assertError(result, "credential_not_saved", 3)
        self.assertEqual(len(result[2].requests), 3, "no verification")
        self.unchanged()
        self.assertFalse((self.folder / "token.pending").exists())


class UnitTests(unittest.TestCase):
    """PKCE and the listener's socket calls, without the network."""

    def setUp(self):
        read = load("read")
        self.signin = read.module(read.SIGNIN_SPEC)

    def test_pkce_values(self):
        verifier, challenge, state = self.signin.pkce()
        self.assertRegex(verifier, "^[A-Za-z0-9_-]{64}$")
        self.assertRegex(state, "^[A-Za-z0-9_-]{43}$")
        self.assertEqual(challenge, b64(hashlib.sha256(verifier.encode("ascii")).digest()))
        again = self.signin.pkce()
        self.assertTrue(again[0] != verifier and again[2] != state)

    def test_the_listener_binds_127_0_0_1_port_41735_only(self):
        made = mock.MagicMock()
        made.accept.return_value = (mock.MagicMock(), ("127.0.0.1", 50000))
        kinds = {"AF_INET": socket.AF_INET, "SOCK_STREAM": socket.SOCK_STREAM}
        fake = SimpleNamespace(socket=mock.Mock(return_value=made), **kinds)
        with mock.patch.object(self.signin, "socket", fake):
            connection = self.signin.Listener().accept(600)
        fake.socket.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
        calls = [mock.call.bind(("127.0.0.1", 41735)), mock.call.listen(4)]
        calls += [mock.call.settimeout(600), mock.call.accept()]
        self.assertEqual(made.mock_calls, calls)
        connection.settimeout.assert_called_once_with(10)


# Runs in the guarded child: binds the real listener, prints its address, then waits for one
# callback with the given state.
CHILD = """\
import importlib.util, json, sys, time
spec = importlib.util.spec_from_file_location("mailopoly_signin", sys.argv[1])
signin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(signin)
try:
    listener = signin.Listener()
except OSError:
    print("busy", flush=True)
    raise SystemExit(0)
print(json.dumps(list(listener.socket.getsockname())), flush=True)
try:
    print(json.dumps({"code": signin.wait(listener, sys.argv[2], sys.argv[3], False, time.monotonic)}))
except signin.Refused as refused:
    print(json.dumps({"refused": refused.code}))
finally:
    listener.close()
"""


def browse(request):
    """One browser visit over a real loopback socket; the reset at the end leaves no TIME_WAIT on
    the listener's port."""
    connection = socket.create_connection(("127.0.0.1", 41735), timeout=10)
    try:
        connection.sendall(request)
        data = b""
        while True:
            chunk = connection.recv(4096)
            if not chunk:
                return data
            data += chunk
    finally:
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        connection.close()


class RealListenerTests(unittest.TestCase):
    """The only test that binds a real socket: the script's listener in a child process whose
    guard admits only an AF_INET socket bound to 127.0.0.1; the test is the browser."""

    def test_the_real_listener_answers_one_callback_on_127_0_0_1(self):
        temp = Path(tempfile.mkdtemp(prefix="mailopoly-listener-")).resolve()
        self.addCleanup(shutil.rmtree, str(temp), True)
        child = temp / "child.py"
        child.write_text(CHILD, encoding="ascii")
        state = "S" * 43
        command = [sys.executable, "-I", "-S", "-B", "-c", N.LOOPBACK_GUARD, "plain", str(child)]
        command += [str(SKILL_DIR / "mailopoly_signin.py"), state, ISSUER]
        process = subprocess.Popen(
            command,
            cwd=str(temp),
            env={"PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            first = process.stdout.readline().decode("ascii").strip()
            if first == "busy":
                self.skipTest("port 41735 is in use on this computer")
            self.assertEqual(json.loads(first or "null"), ["127.0.0.1", 41735])
            host = b"Host: 127.0.0.1:41735\r\n\r\n"
            stray = browse(b"GET /favicon.ico HTTP/1.1\r\n" + host)
            query = "code=" + FAKE_CODE + "&state=" + state
            good = browse(b"GET /callback?" + query.encode() + b" HTTP/1.1\r\n" + host)
            out, err = process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertEqual((process.returncode, err), (0, b""))
        self.assertEqual(json.loads(out), {"code": FAKE_CODE})
        self.assertTrue(stray.startswith(b"HTTP/1.1 404 Not Found\r\n"), stray)
        self.assertTrue(good.startswith(b"HTTP/1.1 200 OK\r\n"), good)
        self.assertTrue(good.endswith(b"Sign-in received. Return to the terminal.\n"))
        self.assertEqual(sorted(path.name for path in temp.iterdir()), ["child.py"])
        self.assertNotIn(FAKE_REFRESH, out.decode("ascii"))


if __name__ == "__main__":
    unittest.main()
