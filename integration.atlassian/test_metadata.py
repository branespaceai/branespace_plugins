"""Atlassian-only metadata normalization over Atlassian's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import atlassian_mcp as provider

from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.services.extensions.plugins.connection_type_catalog import (
    connection_type_digest,
)
from branespace.plugin_api.contracts.connection_authorization_oauth_v1 import (
    OAUTH_AUTHORIZATION_PROFILE_ID,
    STANDARD_OAUTH_AUTHORIZATION_PROFILE,
    OAuthPublicMetadataAdapter,
    OAuthPublicMetadataDocument,
    OAuthPublicMetadataRequest,
    OAuthPublicMetadataResult,
)
from branespace.plugin_api.runtime.connection_authorization_v1 import (
    encode_client_registration,
    parse_client_setup_result,
)
from branespace.plugin_api.runtime.connection_authorization_v1.discovery import (
    MCP_DISCOVERY_BODY,
    discover_metadata,
)

MCP = "https://mcp.atlassian.com"
V2 = MCP + "/v2/mcp"
V2_METADATA = MCP + "/.well-known/oauth-protected-resource/v2/mcp"
V1 = MCP + "/v1/mcp"
AUTH = "https://auth.atlassian.com"
ISSUER_ID = "VCeDsk8ZHncYF1g234fKtc4lNipbBhu3"
ISSUER = AUTH + "/" + ISSUER_ID
ISSUER_METADATA = AUTH + "/.well-known/oauth-authorization-server/" + ISSUER_ID
CALLBACK = "http://127.0.0.1:8765/api/v1/oauth/callback"
GENERIC_OAUTH = "ai.branespace.integration.mcp.oauth"
GENERIC_OAUTH_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
MCP_CONNECTIONS = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"

# Captured without credentials from mcp.atlassian.com and auth.atlassian.com on
# 27 and 29 November 2026, over HTTP/1.1 with Core's discovery request headers;
# byte-identical on both days. These are the exact served bytes.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.atlassian.com/v2/mcp",'
    b'"authorization_servers":["https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3"],'
    b'"bearer_methods_supported":["header"],"scopes_supported":["read:me","read:account",'
    b'"offline_access","email","read:jira:agent-interface","write:jira:agent-interface",'
    b'"search:jira:agent-interface","delete:jira:agent-interface",'
    b'"manage:jira:agent-interface","read:confluence:agent-interface",'
    b'"write:confluence:agent-interface","search:confluence:agent-interface",'
    b'"search:rovo:agent-interface","search:code:agent-interface","read:jsm:agent-interface",'
    b'"write:jsm:agent-interface","read:all:twg","write:all:twg","read:goals:agent-interface",'
    b'"write:goals:agent-interface","read:projects:agent-interface",'
    b'"write:projects:agent-interface","read:bitbucket:agent-interface",'
    b'"write:bitbucket:agent-interface","read:loom:agent-interface",'
    b'"write:loom:agent-interface","read:talent:agent-interface",'
    b'"write:talent:agent-interface","read:jira-align:agent-interface",'
    b'"write:jira-align:agent-interface","read:teams:agent-interface",'
    b'"write:teams:agent-interface","read:artifacts:agent-interface",'
    b'"write:artifacts:agent-interface","read:capacity-planning:agent-interface",'
    b'"write:capacity-planning:agent-interface","read:focus:agent-interface",'
    b'"write:focus:agent-interface","read:assets:agent-interface",'
    b'"write:assets:agent-interface"],'
    b'"resource_documentation":"https://www.atlassian.com/platform/remote-mcp-server"}'
)
AUTHORIZATION_SERVER = (
    b'{"authorization_endpoint":"https://auth.atlassian.com/authorize",'
    b'"client_id_metadata_document_supported":true,"code_challenge_methods_supported":["S256"],'
    b'"grant_types_supported":["authorization_code","client_credentials","refresh_token",'
    b'"urn:ietf:params:oauth:grant-type:token-revoke",'
    b'"urn:ietf:params:oauth:grant-type:jwt-bearer",'
    b'"urn:ietf:params:oauth:grant-type:token-exchange"],'
    b'"issuer":"https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3",'
    b'"jwks_uri":"https://auth.atlassian.com/.well-known/jwks.json",'
    b'"pushed_authorization_request_endpoint":"https://auth.atlassian.com/oauth/par",'
    b'"registration_endpoint":'
    b'"https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3/dcr/register",'
    b'"response_types_supported":["code","token"],'
    b'"revocation_endpoint":"https://auth.atlassian.com/oauth/revoke",'
    b'"token_endpoint":"https://auth.atlassian.com/oauth/token",'
    b'"token_endpoint_auth_methods_supported":["none","client_secret_post",'
    b'"client_secret_basic","private_key_jwt"]}'
)
# The v1 server's own issuer document. v1 serves no RFC 9728 document at all.
LEGACY_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.atlassian.com",'
    b'"authorization_endpoint":"https://mcp.atlassian.com/v1/authorize",'
    b'"token_endpoint":"https://mcp.atlassian.com/v1/token",'
    b'"registration_endpoint":"https://mcp.atlassian.com/v1/register",'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post",'
    b'"none"],"revocation_endpoint":"https://mcp.atlassian.com/v1/token",'
    b'"code_challenge_methods_supported":["plain","S256"]}'
)
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:d4687eded5e691a672019ff34ea3feeaef3aab895362b8061d05544d2a870d44",
    AUTHORIZATION_SERVER: "sha256:aab7a57bc585f29197f8f4f929ab94abfa60179b2dc58d17bdf6f2adef09d839",
    LEGACY_AUTHORIZATION_SERVER: (
        "sha256:c3052d4cdb5998085e01089ff913721432de18b53923ba354d0528442cbfeab3"
    ),
}
# Atlassian's answers to Core's unauthenticated tools/list probe on 27 November 2026.
PROBE_BODY = b'{"error":"invalid_token"}'
V2_CHALLENGE = 'Bearer resource_metadata="' + V2_METADATA + '"'
V1_CHALLENGE = (
    'Bearer realm="OAuth", error="invalid_token", '
    'error_description="Missing or invalid access token"'
)
NOT_FOUND = b"Not Found"
V2_ANSWERS = {
    ("POST", V2): (401, PROBE_BODY, V2_CHALLENGE),
    ("GET", V2_METADATA): (200, PROTECTED_RESOURCE, None),
}
ISSUER_ANSWERS = {("GET", ISSUER_METADATA): (200, AUTHORIZATION_SERVER, None)}
V1_ANSWERS = {
    ("POST", V1): (401, PROBE_BODY, V1_CHALLENGE),
    ("GET", MCP + "/.well-known/oauth-protected-resource/v1/mcp"): (404, NOT_FOUND, None),
    ("GET", MCP + "/.well-known/oauth-protected-resource"): (404, NOT_FOUND, None),
}

# The served header blocks, for Core's own response parser.
PROTECTED_RESOURCE_HEADERS = (
    "HTTP/1.1 200 OK",
    "Date: Sun, 29 Nov 2026 20:01:58 GMT",
    "Content-Type: application/json",
    "Content-Length: 1429",
    "Vary: Origin",
    "Access-Control-Allow-Origin: ",
    "Access-Control-Allow-Credentials: true",
    "Access-Control-Expose-Headers: WWW-Authenticate,Mcp-Protocol-Version,"
    "Mcp-Protocol-Id,Mcp-Session-Id,Retry-After,X-RateLimit-Limit,"
    "X-RateLimit-Remaining,X-RateLimit-Reset",
    "Cache-Control: public, max-age=3600",
    "Server: AtlassianEdge",
    "X-Content-Type-Options: nosniff",
    "X-Xss-Protection: 1; mode=block",
    "Atl-Traceid: 7953955e21824b70a8ef537ef9a98624",
    "Atl-Request-Id: 7953955e-2182-4b70-a8ef-537ef9a98624",
    "Strict-Transport-Security: max-age=63072000; preload",
    'Report-To: {"endpoints": [{"url": "https://dz8aopenkvv6s.cloudfront.net"}],'
    ' "group": "endpoint-1", "include_subdomains": true, "max_age": 600}',
    'Nel: {"failure_fraction": 0.01, "include_subdomains": true, "max_age": 600,'
    ' "report_to": "endpoint-1"}',
    "Server-Timing: atl-edge;dur=8,atl-edge-internal;dur=3,atl-edge-upstream;dur=5,"
    'atl-edge-pop;desc="aws-eu-central-1"',
    "Connection: close",
)
AUTHORIZATION_SERVER_HEADERS = (
    "HTTP/1.1 200 OK",
    "Content-Type: application/json;charset=UTF-8",
    "Content-Length: 969",
    "Connection: close",
    "Date: Sun, 29 Nov 2026 20:01:58 GMT",
    "Cache-Control: no-cache",
    "Access-Control-Allow-Origin: *",
    "X-Frame-Options: DENY",
    "Server: AtlassianEdge",
    "X-Content-Type-Options: nosniff",
    "X-Xss-Protection: 1; mode=block",
    "Atl-Traceid: 0398a73649a349c9af1de49edc7b34ef",
    "Atl-Request-Id: 0398a736-49a3-49c9-af1d-e49edc7b34ef",
    "Strict-Transport-Security: max-age=63072000; preload",
    'Report-To: {"endpoints": [{"url": "https://dz8aopenkvv6s.cloudfront.net"}],'
    ' "group": "endpoint-1", "include_subdomains": true, "max_age": 600}',
    'Nel: {"failure_fraction": 0.01, "include_subdomains": true, "max_age": 600,'
    ' "report_to": "endpoint-1"}',
    "X-Cache: Miss from cloudfront",
    "Via: 1.1 db15e6848c4fc4c8c6bfc799d4629b0a.cloudfront.net (CloudFront)",
    "X-Amz-Cf-Pop: WAW51-P6",
    'Alt-Svc: h3=":443"; ma=86400',
    "X-Amz-Cf-Id: IuQu--YmrzKz5OrPaZ2XTVKB7rcN_tlEO_S5rkfy7L55Nk160war5w==",
    'Server-Timing: cdn-upstream-layer;desc="EDGE",cdn-upstream-dns;dur=0,'
    "cdn-upstream-connect;dur=0,cdn-upstream-fbl;dur=115,atl-edge;dur=97,"
    "atl-edge-internal;dur=3,atl-edge-upstream;dur=94,"
    'atl-edge-pop;desc="aws-eu-central-1",cdn-cache-miss,cdn-pop;desc="WAW51-P6",'
    'cdn-rid;desc="IuQu--YmrzKz5OrPaZ2XTVKB7rcN_tlEO_S5rkfy7L55Nk160war5w==",'
    "cdn-downstream-fbl;dur=122",
)
PROBE_HEADERS = (
    "HTTP/1.1 401 Unauthorized",
    "Date: Fri, 27 Nov 2026 13:48:47 GMT",
    "Content-Type: application/json; charset=utf-8",
    "Content-Length: 25",
    "Vary: Origin",
    "Access-Control-Allow-Origin: ",
    "Access-Control-Allow-Credentials: true",
    "Access-Control-Expose-Headers: WWW-Authenticate,Mcp-Protocol-Version,"
    "Mcp-Protocol-Id,Mcp-Session-Id,Retry-After,X-RateLimit-Limit,"
    "X-RateLimit-Remaining,X-RateLimit-Reset",
    "Www-Authenticate: " + V2_CHALLENGE,
    "Server: AtlassianEdge",
    "X-Content-Type-Options: nosniff",
    "X-Xss-Protection: 1; mode=block",
    "Atl-Traceid: 95588afc75ac439eb554b3cf5194981e",
    "Atl-Request-Id: 95588afc-75ac-439e-b554-b3cf5194981e",
    "Strict-Transport-Security: max-age=63072000; preload",
    'Report-To: {"endpoints": [{"url": "https://dz8aopenkvv6s.cloudfront.net"}],'
    ' "group": "endpoint-1", "include_subdomains": true, "max_age": 600}',
    'Nel: {"failure_fraction": 0.01, "include_subdomains": true, "max_age": 600,'
    ' "report_to": "endpoint-1"}',
    "Server-Timing: atl-edge;dur=12,atl-edge-internal;dur=8,atl-edge-upstream;dur=4,"
    'atl-edge-pop;desc="aws-eu-central-1"',
    "Connection: close",
)
V1_NOT_FOUND_HEADERS = (
    "HTTP/1.1 404 Not Found",
    "Date: Sun, 29 Nov 2026 20:01:59 GMT",
    "Content-Type: text/plain; charset=utf-8",
    "Content-Length: 9",
    "Cf-Ray: a62435192d6a1e4f-FRA",
    "Cf-Cache-Status: DYNAMIC",
    "Server: AtlassianEdge",
    "Vary: Origin",
    "Access-Control-Allow-Credentials: true",
    "Access-Control-Expose-Headers: WWW-Authenticate,Mcp-Protocol-Version,"
    "Mcp-Protocol-Id,Mcp-Session-Id,Retry-After,X-RateLimit-Limit,"
    "X-RateLimit-Remaining,X-RateLimit-Reset",
    "Ge-Edge-Trusted-Cloudflare-Proxy: bWNwLWNsb3VkZmxhcmUK",
    "X-Content-Type-Options: nosniff",
    "X-Xss-Protection: 1; mode=block",
    "Atl-Traceid: 2df7aff587f54d32af65162215335313",
    "Atl-Request-Id: 2df7aff5-87f5-4d32-af65-162215335313",
    "Strict-Transport-Security: max-age=63072000; preload",
    'Report-To: {"endpoints": [{"url": "https://dz8aopenkvv6s.cloudfront.net"}],'
    ' "group": "endpoint-1", "include_subdomains": true, "max_age": 600}',
    'Nel: {"failure_fraction": 0.01, "include_subdomains": true, "max_age": 600,'
    ' "report_to": "endpoint-1"}',
    "Server-Timing: atl-edge;dur=27,atl-edge-internal;dur=3,atl-edge-upstream;dur=24,"
    'atl-edge-pop;desc="aws-eu-central-1"',
    "Connection: close",
)


def core_discovery(role, identifier, answers, *, endpoint=V2):
    """Core's own discovery sequence over Atlassian's captured answers; no network."""
    asked = []

    def exchange(method, uri, body):
        asked.append((method, uri))
        if method == "POST" and body != MCP_DISCOVERY_BODY:
            raise AssertionError("unexpected probe body")
        return answers[method, uri]

    status, body, evidence = discover_metadata(
        metadata_role=role, identifier=identifier, endpoint=endpoint, exchange=exchange
    )
    return status, body, evidence, asked


def resource_evidence(resource, *, endpoint=None, source=None):
    """Core's evidence for Atlassian's live exchange: a 401 probe whose challenge names
    the resource's document, then one GET of that document."""
    endpoint = endpoint or resource
    parts = urlsplit(resource)
    inserted = (
        "https://" + parts.netloc + "/.well-known/oauth-protected-resource" + parts.path.rstrip("/")
    )
    source = source or inserted
    return {
        "identifier": resource,
        "initial_uri": inserted,
        "endpoint": endpoint,
        "attempts": [
            {"uri": endpoint, "method": "POST", "status": 401},
            {"uri": source, "method": "GET", "status": 200},
        ],
        "challenge": {"resource_metadata": source},
    }


def issuer_evidence(issuer, *, source=None):
    """Core's evidence for an issuer: its RFC 8414 and OpenID Connect candidates in Core's
    order, each earlier candidate answering 404."""
    parts = urlsplit(issuer)
    origin, path = "https://" + parts.netloc, parts.path.rstrip("/")
    candidates = [
        origin + "/.well-known/oauth-authorization-server" + path,
        origin + "/.well-known/openid-configuration" + path,
    ]
    if path:
        candidates.append(issuer.rstrip("/") + "/.well-known/openid-configuration")
    source = source or candidates[0]
    earlier = candidates[: candidates.index(source)] if source in candidates else []
    return {
        "identifier": issuer,
        "initial_uri": candidates[0],
        "endpoint": V2,
        "attempts": [
            *({"uri": uri, "method": "GET", "status": 404} for uri in earlier),
            {"uri": source, "method": "GET", "status": 200},
        ],
        "challenge": None,
    }


def envelope(document, *, connection_type=GENERIC_OAUTH):
    return {
        "schema_id": OAuthPublicMetadataRequest.SCHEMA_ID,
        "schema_version": 1,
        "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
        "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
        "connection_type_id": connection_type,
        "connection_type_declaration_digest": GENERIC_OAUTH_DIGEST,
        "document": document,
    }


def request(body, role, evidence, **values):
    """A request exactly as Core builds it, through Core's own parsing and validation."""
    document = OAuthPublicMetadataDocument.from_bytes(
        body, metadata_role=role, source_uri=evidence["attempts"][-1]["uri"], discovery=evidence
    )
    return OAuthPublicMetadataRequest(envelope(document.payload, **values))


def unvalidated(payload):
    """A request that skips Core's validation, as if Core's parser had let the value through."""
    value = object.__new__(OAuthPublicMetadataRequest)
    object.__setattr__(value, "payload", payload)
    return value


def raw(body, role, evidence):
    """The same document fields without Core's parsing, filtering or freezing."""
    return unvalidated(
        envelope(
            {
                "metadata_role": role,
                "source_uri": evidence["attempts"][-1]["uri"],
                "source_document_digest": "sha256:" + hashlib.sha256(body).hexdigest(),
                "public_document": json.loads(body),
                "discovery": evidence,
            }
        )
    )


def thawed(value):
    """Plain dicts and lists from Core's frozen JSON values."""
    if isinstance(value, Mapping):
        return {key: thawed(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, str):
        return [thawed(item) for item in value]
    return value


def replaced(value, path, junk):
    if not path:
        return junk
    return dict(value, **{path[0]: replaced(value[path[0]], path[1:], junk)})


def changed(body, **fields):
    value = json.loads(body)
    value.update(fields)
    return json.dumps(value).encode()


def without(body, field):
    value = json.loads(body)
    del value[field]
    return json.dumps(value).encode()


class MetadataTests(unittest.TestCase):
    def assert_admitted(self, sent):
        result = provider.normalize_oauth_public_metadata(sent)
        self.assertIs(type(result), OAuthPublicMetadataResult)
        self.assertEqual(result.payload, dict(sent.payload, schema_id=result.SCHEMA_ID))

    def assert_refused(self, body, role, evidence):
        """The adapter itself refuses, through Core's types when Core admits the bytes, and
        without them, so Core's own result validation cannot mask an adapter admission."""
        sent = [raw(body, role, evidence)]
        with contextlib.suppress(ValueError):  # Core's own parser may refuse the bytes first.
            sent.append(request(body, role, evidence))
        for value in sent:
            with self.assertRaisesRegex(ValueError, "^atlassian_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_atlassians_real_exchange_passes_through_unchanged(self):
        for role, identifier, answers, expected in (
            ("protected_resource", V2, V2_ANSWERS, [("POST", V2), ("GET", V2_METADATA)]),
            ("authorization_server", ISSUER, ISSUER_ANSWERS, [("GET", ISSUER_METADATA)]),
        ):
            with self.subTest(role=role):
                status, body, evidence, asked = core_discovery(role, identifier, answers)
                self.assertEqual((status, asked), (200, expected))
                self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)
        _, _, evidence, _ = core_discovery("protected_resource", V2, V2_ANSWERS)
        self.assertEqual(thawed(evidence["challenge"]), {"resource_metadata": V2_METADATA})

    def test_core_client_setup_offers_native_registration_for_atlassian(self):
        resource = parse_client_setup_result(
            role="protected_resource",
            source_uri=V2_METADATA,
            status=200,
            body=PROTECTED_RESOURCE,
            endpoint=V2,
            callback_uri=CALLBACK,
        )
        self.assertEqual(resource["resource"], V2)
        self.assertEqual(tuple(resource["authorization_servers"]), (ISSUER,))
        server = parse_client_setup_result(
            role="authorization_server",
            source_uri=ISSUER_METADATA,
            status=200,
            body=AUTHORIZATION_SERVER,
            endpoint=V2,
            callback_uri=CALLBACK,
            metadata={**resource, "selected_issuer": ISSUER},
        )
        self.assertEqual((server["issuer"], server["resource"]), (ISSUER, V2))
        self.assertEqual(server["registration_endpoint"], ISSUER + "/dcr/register")
        self.assertEqual(server["authorization_endpoint"], AUTH + "/authorize")
        self.assertEqual(server["token_endpoint"], AUTH + "/oauth/token")
        self.assertIs(server["client_metadata_document_supported"], True)
        self.assertIs(server["supports_refresh"], True)
        # The issuer document lists no scopes, so Core adds no offline_access of its own.
        self.assertIs(server["offline_access_supported"], False)
        # Core requests every scope the resource advertises: 40, offline_access among them.
        scopes = list(server["scopes"])
        self.assertEqual(len(scopes), 40)
        self.assertIn("offline_access", scopes)
        self.assertIn("delete:jira:agent-interface", scopes)
        # Exactly what the reviewed registration sends to Atlassian: public metadata only.
        sent = {
            "client_name": "Branespace",
            "application_type": "native",
            "redirect_uris": [CALLBACK],
            "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
        }
        for named, expected in (((), sent), (scopes, dict(sent, scope=" ".join(scopes)))):
            with self.subTest(scopes=len(named)):
                body = encode_client_registration(CALLBACK, named)
                self.assertEqual(json.loads(body), expected)

    def test_core_refuses_a_registration_response_beyond_its_request(self):
        """Core's own registration-response rules, applied after the POST; synthetic responses.

        With permissions chosen on Atlassian's page Core requests no scope, so an echoed
        scope is refused; whether Atlassian echoes one is not known.
        """
        named = ["read:jira:agent-interface", "write:jira:agent-interface"]
        client = {"client_id": "example-public-client-id"}
        for scopes, response, refusal in (
            ([], client, None),
            (named, dict(client, scope=" ".join(named)), None),
            (named, dict(client, scope=named[0]), None),
            ([], dict(client, scope=named[0]), "client_setup_registration_scope_mismatch"),
            (named, dict(client, scope="read:me"), "client_setup_registration_scope_mismatch"),
            (
                [],
                dict(client, client_secret="placeholder"),
                "client_setup_public_response_required",
            ),
            (
                [],
                dict(client, registration_access_token="placeholder"),
                "client_setup_public_response_required",
            ),
            ([], dict(client, application_type="web"), "client_setup_registration_mismatch"),
            (
                [],
                dict(client, redirect_uris=[CALLBACK + "x"]),
                "client_setup_registration_mismatch",
            ),
            (
                [],
                dict(client, token_endpoint_auth_method="client_secret_post"),
                "client_setup_registration_mismatch",
            ),
        ):
            with self.subTest(scopes=scopes, response=sorted(response)):

                def parse(scopes=scopes, response=response):
                    return parse_client_setup_result(
                        role="registration",
                        source_uri=ISSUER + "/dcr/register",
                        status=201,
                        body=json.dumps(response).encode(),
                        endpoint=V2,
                        callback_uri=CALLBACK,
                        metadata={"scopes": scopes, "supports_refresh": True},
                    )

                if refusal is None:
                    self.assertEqual(parse()["client_id"], client["client_id"])
                else:
                    with self.assertRaisesRegex(ValueError, "^" + refusal + "$"):
                        parse()

    def test_the_v1_server_gives_core_no_protected_resource_document(self):
        status, body, evidence, asked = core_discovery(
            "protected_resource", V1, V1_ANSWERS, endpoint=V1
        )
        self.assertEqual((status, body, evidence), (404, b"", None))
        self.assertEqual([uri for _, uri in asked], [uri for _, uri in V1_ANSWERS])
        body = LEGACY_AUTHORIZATION_SERVER
        self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
        # Atlassian's own v1 issuer, but not the issuer the v2 resource names.
        self.assert_refused(body, "authorization_server", issuer_evidence(MCP))

    def test_look_alike_foreign_and_other_atlassian_resources_are_refused(self):
        for url in (
            "https://mcp.atlassian.com.evil.example/v2/mcp",
            "https://evilmcp.atlassian.com/v2/mcp",
            "https://mcp.atlassian.com:8443/v2/mcp",
            "https://mcp.atlassian.com:443/v2/mcp",
            "https://MCP.atlassian.com/v2/mcp",
            "http://mcp.atlassian.com/v2/mcp",
            "https://api.atlassian.com/v2/mcp",
            "https://acme.atlassian.net/v2/mcp",
            "https://acme.atlassian.net",
            V1,
            MCP + "/v1/sse",
            MCP + "/v3/mcp",
            MCP + "/V2/mcp",
            MCP + "/v2/%6Dcp",
            MCP + "/v2",
            MCP,
            V2 + "/",
            V2 + "/extra",
        ):
            with self.subTest(resource=url):
                body = changed(PROTECTED_RESOURCE, resource=url)
                self.assert_refused(body, "protected_resource", resource_evidence(url))

    def test_only_atlassians_one_authorization_server_is_admitted(self):
        for servers in (
            [MCP],
            [AUTH],
            [AUTH + "/AnotherAuthorizationServer000000"],
            [ISSUER + "/"],
            [AUTH + "/" + ISSUER_ID.lower()],
            ["https://AUTH.atlassian.com/" + ISSUER_ID],
            ["https://auth.atlassian.com:443/" + ISSUER_ID],
            ["https://auth.atlassian.com.evil.example/" + ISSUER_ID],
            ["https://evil.example/" + ISSUER_ID],
            ["https://acme.atlassian.net"],
            [ISSUER, MCP],
            [MCP, ISSUER],
            [ISSUER, "https://evil.example"],
            [ISSUER, ISSUER],
            [],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence(V2))

    def test_one_connection_is_exactly_the_v2_server(self):
        for endpoint in (V2 + "/", V2 + "/extra"):
            with self.subTest(endpoint=endpoint):
                evidence = resource_evidence(V2, endpoint=endpoint)
                self.assert_refused(PROTECTED_RESOURCE, "protected_resource", evidence)
        # The origin's root document is not this server's own RFC 9728 document.
        root = MCP + "/.well-known/oauth-protected-resource"
        evidence = {
            "identifier": V2,
            "initial_uri": V2_METADATA,
            "endpoint": V2,
            "attempts": [
                {"uri": V2, "method": "POST", "status": 401},
                {"uri": V2_METADATA, "method": "GET", "status": 404},
                {"uri": root, "method": "GET", "status": 200},
            ],
            "challenge": None,
        }
        self.assert_refused(PROTECTED_RESOURCE, "protected_resource", evidence)
        # Without discovery evidence the endpoint cannot be compared.
        document = OAuthPublicMetadataDocument.from_bytes(
            PROTECTED_RESOURCE, metadata_role="protected_resource", source_uri=V2_METADATA
        )
        with self.assertRaisesRegex(ValueError, "^atlassian_oauth_metadata_unexpected$"):
            provider.normalize_oauth_public_metadata(
                OAuthPublicMetadataRequest(envelope(document.payload))
            )

    def test_scopes_challenges_and_the_inserted_candidate_pass_through(self):
        challenge = {
            "resource_metadata": V2_METADATA,
            "scopes": ["read:jira:agent-interface"],
            "error": "insufficient_scope",
        }
        for body, evidence in (
            (PROTECTED_RESOURCE, dict(resource_evidence(V2), challenge=None)),
            (PROTECTED_RESOURCE, dict(resource_evidence(V2), challenge=challenge)),
            (changed(PROTECTED_RESOURCE, scopes_supported=["read:me"]), resource_evidence(V2)),
            (without(PROTECTED_RESOURCE, "scopes_supported"), resource_evidence(V2)),
        ):
            with self.subTest(challenge=evidence["challenge"], body=body[-60:]):
                self.assert_admitted(request(body, "protected_resource", evidence))

    def test_only_atlassians_issuer_and_its_exact_endpoints_are_admitted(self):
        for body in (
            changed(AUTHORIZATION_SERVER, issuer="https://auth.atlassian.com.evil.example/x"),
            changed(AUTHORIZATION_SERVER, issuer="https://evilauth.atlassian.com/" + ISSUER_ID),
            changed(AUTHORIZATION_SERVER, issuer=AUTH),
            changed(AUTHORIZATION_SERVER, issuer=AUTH + "/AnotherAuthorizationServer000000"),
            changed(AUTHORIZATION_SERVER, issuer=ISSUER + "/"),
            changed(AUTHORIZATION_SERVER, issuer="https://AUTH.atlassian.com/" + ISSUER_ID),
            changed(AUTHORIZATION_SERVER, issuer="https://auth.atlassian.com:443/" + ISSUER_ID),
            changed(AUTHORIZATION_SERVER, issuer="http://auth.atlassian.com/" + ISSUER_ID),
            changed(AUTHORIZATION_SERVER, issuer=MCP),
            changed(AUTHORIZATION_SERVER, issuer="https://acme.atlassian.net"),
            changed(AUTHORIZATION_SERVER, token_endpoint="https://evil.example/oauth/token"),
            changed(AUTHORIZATION_SERVER, token_endpoint=MCP + "/v1/token"),
            changed(AUTHORIZATION_SERVER, token_endpoint=AUTH + ":8443/oauth/token"),
            changed(AUTHORIZATION_SERVER, token_endpoint=AUTH + "/oauth/token/"),
            changed(AUTHORIZATION_SERVER, token_endpoint=AUTH + "/oauth/token?audience=x"),
            changed(AUTHORIZATION_SERVER, token_endpoint=ISSUER + "/oauth/token"),
            changed(AUTHORIZATION_SERVER, authorization_endpoint="https://evil.example/authorize"),
            changed(AUTHORIZATION_SERVER, authorization_endpoint=MCP + "/v1/authorize"),
            changed(AUTHORIZATION_SERVER, authorization_endpoint=AUTH + "/authorize/"),
            changed(AUTHORIZATION_SERVER, authorization_endpoint=AUTH + "/authorize?prompt=none"),
            changed(
                AUTHORIZATION_SERVER,
                authorization_endpoint="https://auth.atlassian.com.evil.example/authorize",
            ),
            changed(AUTHORIZATION_SERVER, registration_endpoint="https://evil.example/register"),
            changed(AUTHORIZATION_SERVER, registration_endpoint=MCP + "/v1/register"),
            changed(AUTHORIZATION_SERVER, registration_endpoint=AUTH + "/dcr/register"),
            changed(AUTHORIZATION_SERVER, registration_endpoint=ISSUER + "/dcr/register/"),
            changed(AUTHORIZATION_SERVER, registration_endpoint=AUTH + "/oauth/register"),
        ):
            issuer = json.loads(body)["issuer"]
            with self.subTest(body=body[:110]):
                self.assert_refused(body, "authorization_server", issuer_evidence(issuer))
        # RFC 8414 appended to the issuer path is not one of Core's candidates.
        elsewhere = issuer_evidence(
            ISSUER, source=ISSUER + "/.well-known/oauth-authorization-server"
        )
        self.assert_refused(AUTHORIZATION_SERVER, "authorization_server", elsewhere)

    def test_each_issuer_candidate_and_an_absent_registration_endpoint_are_admitted(self):
        for source in (
            ISSUER_METADATA,
            AUTH + "/.well-known/openid-configuration/" + ISSUER_ID,
            ISSUER + "/.well-known/openid-configuration",
        ):
            with self.subTest(source=source):
                evidence = issuer_evidence(ISSUER, source=source)
                self.assert_admitted(
                    request(AUTHORIZATION_SERVER, "authorization_server", evidence)
                )
        body = without(AUTHORIZATION_SERVER, "registration_endpoint")
        self.assert_admitted(request(body, "authorization_server", issuer_evidence(ISSUER)))

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        for connection_type in (
            "ai.branespace.integration.atlassian.mcp",
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
            "ai.branespace.integration.hubspot.mcp",
            "ai.branespace.integration.salesforce.mcp",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(V2),
                        connection_type=connection_type,
                    )
                )
        sent = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence(ISSUER)).payload
        )
        for role in ("client", "resource_server", "Authorization_Server", "protected-resource", ""):
            with (
                self.subTest(role=role),
                self.assertRaisesRegex(ValueError, "^atlassian_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    unvalidated(replaced(sent, ("document", "metadata_role"), role))
                )
        for invalid in (None, {}, object()):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "x", b"x", [], [0], [None], [[ISSUER]], {}, object())
        junk += ([ISSUER, [ISSUER]], [ISSUER, {}], {ISSUER: True})
        resources = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence(V2)).payload
        )
        servers = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence(ISSUER)).payload
        )
        document = ("document",)
        public, discovery = (*document, "public_document"), (*document, "discovery")
        for base, paths in (
            (
                resources,
                (
                    (),
                    ("connection_type_id",),
                    document,
                    (*document, "metadata_role"),
                    (*document, "source_uri"),
                    public,
                    discovery,
                    (*public, "resource"),
                    (*public, "authorization_servers"),
                    (*discovery, "endpoint"),
                ),
            ),
            (
                servers,
                (
                    public,
                    (*document, "source_uri"),
                    (*public, "issuer"),
                    (*public, "authorization_endpoint"),
                    (*public, "token_endpoint"),
                    (*public, "registration_endpoint"),
                ),
            ),
        ):
            self.assertIs(
                type(provider.normalize_oauth_public_metadata(unvalidated(base))),
                OAuthPublicMetadataResult,
            )
            for path in paths:
                for value in junk:
                    with (
                        self.subTest(path=path, value=repr(value)[:30]),
                        self.assertRaisesRegex(ValueError, "^atlassian_oauth_metadata_"),
                    ):
                        provider.normalize_oauth_public_metadata(
                            unvalidated(replaced(base, path, value))
                        )

    def test_the_adapter_names_the_generic_mcp_oauth_type(self):
        manifest = PluginManifest.from_mapping(
            json.loads(Path(__file__).with_name("plugin.json").read_text())
        )
        self.assertEqual(manifest.connection_types, ())
        adapter = provider.oauth_metadata_adapter()
        self.assertIs(type(adapter), OAuthPublicMetadataAdapter)
        payload = adapter.payload
        self.assertEqual(
            payload["adapter_id"], "ai.branespace.integration.atlassian.oauth.public_metadata"
        )
        self.assertEqual(payload["adapter_plugin_id"], "ai.branespace.integration.atlassian")
        self.assertEqual(
            payload["connection_type_owner_plugin_id"], "ai.branespace.integration.mcp"
        )
        self.assertEqual(payload["connection_type_id"], GENERIC_OAUTH)
        self.assertEqual(payload["connection_type_declaration_digest"], GENERIC_OAUTH_DIGEST)

    @unittest.skipUnless(MCP_CONNECTIONS.is_file(), "integration.mcp is not beside this plugin")
    def test_the_generic_type_digest_matches_mcp_connections(self):
        declared = json.loads(MCP_CONNECTIONS.read_text())
        manifest = PluginManifest.from_mapping(declared)
        self.assertEqual(manifest.id, provider.CONNECTION_TYPE_OWNER)
        [oauth] = [item for item in manifest.connection_types if item.id == GENERIC_OAUTH]
        self.assertEqual(connection_type_digest(oauth), provider.CONNECTION_TYPE_DIGEST)
        # A public client: Core's native registration refuses a type that names a secret.
        [entry] = [item for item in declared["connection_types"] if item["id"] == GENERIC_OAUTH]
        self.assertEqual(entry["secret_requirements"], {})


class Replay:
    """A connection that serves captured bytes to Core's response parser; no network."""

    def __init__(self, data):
        self.data, self.position = data, 0

    def settimeout(self, _seconds):
        pass

    def recv(self, size):
        chunk = self.data[self.position : self.position + size]
        self.position += len(chunk)
        return chunk


def served(headers, body):
    return ("\r\n".join(headers) + "\r\n\r\n").encode("ascii") + body


class ResponseTests(unittest.TestCase):
    """Exercise Core's bounded HTTP/1.1 parser on captured public replies."""

    def test_core_parses_atlassians_captured_responses(self):
        from branespace.app.runtime.oauth.metadata_http import _MetadataResponse

        for headers, body, status, media in (
            (PROTECTED_RESOURCE_HEADERS, PROTECTED_RESOURCE, 200, "application/json"),
            (AUTHORIZATION_SERVER_HEADERS, AUTHORIZATION_SERVER, 200, "application/json"),
            (PROBE_HEADERS, PROBE_BODY, 401, "application/json"),
            (V1_NOT_FOUND_HEADERS, NOT_FOUND, 404, "text/plain"),
        ):
            with self.subTest(status=headers[0]):
                response = _MetadataResponse(Replay(served(headers, body)), lambda: 10.0)
                self.assertEqual((response.status, response.content_type), (status, media))
                self.assertEqual(response.body(), body)
        response = _MetadataResponse(Replay(served(PROBE_HEADERS, PROBE_BODY)), lambda: 10.0)
        self.assertEqual(response.headers["www-authenticate"], V2_CHALLENGE)

    def test_repeated_vary_preserves_the_body_and_a_repeated_content_type_is_refused(self):
        from branespace.app.runtime.oauth.metadata_http import (
            OAuthMetadataTransportUnavailable,
            _MetadataResponse,
        )

        repeated_vary = served(PROTECTED_RESOURCE_HEADERS + ("Vary: Origin",), PROTECTED_RESOURCE)
        response = _MetadataResponse(Replay(repeated_vary), lambda: 10.0)
        self.assertEqual(response.body(), PROTECTED_RESOURCE)
        duplicate_type = served(
            PROTECTED_RESOURCE_HEADERS + ("Content-Type: application/json",), PROTECTED_RESOURCE
        )
        with self.assertRaises(OAuthMetadataTransportUnavailable):
            _MetadataResponse(Replay(duplicate_type), lambda: 10.0)


if __name__ == "__main__":
    unittest.main()
