"""Vercel-only metadata normalization over Vercel's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import vercel_mcp as provider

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
    parse_client_setup_result,
)
from branespace.plugin_api.runtime.connection_authorization_v1.discovery import (
    MCP_DISCOVERY_BODY,
    discover_metadata,
)

GENERIC_OAUTH = "ai.branespace.integration.mcp.oauth"
# Core's digest of that declaration in MCP Connections 0.1.0, written out independently.
GENERIC_OAUTH_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
MCP_CONNECTIONS = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"
CALLBACK = "http://127.0.0.1:8765/api/v1/oauth/callback"
RESOURCE = "https://mcp.vercel.com/"
UNSLASHED = "https://mcp.vercel.com"
ISSUER = "https://vercel.com"
AUTHORIZE = ISSUER + "/oauth/authorize"
LOGIN = "https://api.vercel.com/login/oauth/"
RESOURCE_METADATA = UNSLASHED + "/.well-known/oauth-protected-resource"
ISSUER_METADATA = ISSUER + "/.well-known/oauth-authorization-server"

# Captured without credentials from mcp.vercel.com and vercel.com on 5 December
# 2026, by unauthenticated GETs of the two documents Core reads. These are the
# exact served bytes, with no final newline; the description holds an em dash.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.vercel.com/","authorization_servers":["https://vercel.com"],'
    b'"scopes_supported":["openid"],"resource_name":"Vercel MCP",'
    b'"resource_documentation":"https://vercel.com/docs/mcp/vercel-mcp",'
    b'"organization_name":"Vercel","organization_uri":"https://vercel.com",'
    b'"description":"Vercel\'s official MCP server \xe2\x80\x94 Vercel platform tools,'
    b' deployment management, and documentation for AI assistants.",'
    b'"logo_uri":"https://mcp.vercel.com/icons/vercel-light.svg"}'
)
# The issuer document is served with two-space indentation and no final newline,
# which json.dumps(indent=2) restores exactly from these compact values.
AUTHORIZATION_SERVER_COMPACT = (
    b'{"issuer":"https://vercel.com","jwks_uri":"https://vercel.com/.well-known/jwks",'
    b'"subject_types_supported":["public"],"response_types_supported":["code"],'
    b'"response_modes_supported":["web_message.opener"],"claims_supported":["sub","aud","exp",'
    b'"iat","iss","jti","nbf","nonce","preferred_username","email","picture"],'
    b'"id_token_signing_alg_values_supported":["RS256"],"scopes_supported":["openid","email",'
    b'"profile","offline_access","ema_issuer:manage"],'
    b'"authorization_grant_profiles_supported":["urn:ietf:params:oauth:grant-profile:id-jag"],'
    b'"authorization_endpoint":"https://vercel.com/oauth/authorize",'
    b'"device_authorization_endpoint":"https://api.vercel.com/login/oauth/device-authorization",'
    b'"token_endpoint":"https://api.vercel.com/login/oauth/token",'
    b'"revocation_endpoint":"https://api.vercel.com/login/oauth/token/revoke",'
    b'"userinfo_endpoint":"https://api.vercel.com/login/oauth/userinfo",'
    b'"code_challenge_methods_supported":["S256"],'
    b'"authorization_response_iss_parameter_supported":true,'
    b'"revocation_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post",'
    b'"client_secret_jwt","private_key_jwt",'
    b'"urn:vercel:params:oauth:client-assertion-type:oidc-bearer","none"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post",'
    b'"client_secret_jwt","private_key_jwt",'
    b'"urn:vercel:params:oauth:client-assertion-type:oidc-bearer","none"],'
    b'"token_endpoint_auth_signing_alg_values_supported":["HS256","HS384","HS512","RS256","RS384",'
    b'"RS512","PS256","PS384","PS512","ES256","ES384","ES512","EdDSA"],'
    b'"revocation_endpoint_auth_signing_alg_values_supported":["HS256","HS384","HS512","RS256",'
    b'"RS384","RS512","PS256","PS384","PS512","ES256","ES384","ES512","EdDSA"],'
    b'"grant_types_supported":["authorization_code","client_credentials","refresh_token",'
    b'"urn:ietf:params:oauth:grant-type:device_code",'
    b'"urn:ietf:params:oauth:grant-type:jwt-bearer"],'
    b'"introspection_endpoint":"https://api.vercel.com/login/oauth/token/introspect",'
    b'"registration_endpoint":"https://api.vercel.com/login/oauth/register",'
    b'"client_id_metadata_document_supported":true}'
)
AUTHORIZATION_SERVER = json.dumps(json.loads(AUTHORIZATION_SERVER_COMPACT), indent=2).encode()
# The sha256 of each served body, as captured.
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:4d4a3df2f12152119db65cc3d46a792aa6e50944399740f879ba22bb8cfddc3a",
    AUTHORIZATION_SERVER: "sha256:a8e2afeb79c43fe4693c698aea526f1d476cb1e4b9d0fb62e83f92cdf81be481",
}
# Vercel's answer to Core's unauthenticated tools/list POST was not recorded; the
# 5 December 2026 probe read the document at RESOURCE_METADATA. These synthetic
# answers cover both shapes Core follows: a challenge naming the document, and a
# bare 401 after which Core reads the RFC 9728 location.
CHALLENGE = 'Bearer resource_metadata="' + RESOURCE_METADATA + '"'
CHALLENGED = {
    ("POST", RESOURCE): (401, b"", CHALLENGE),
    ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
}
UNCHALLENGED = {
    ("POST", RESOURCE): (401, b"", None),
    ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
}
ISSUER_ANSWERS = {("GET", ISSUER_METADATA): (200, AUTHORIZATION_SERVER, None)}


def digest(body):
    return "sha256:" + hashlib.sha256(body).hexdigest()


def core_discovery(role, identifier, answers, *, endpoint=RESOURCE):
    """Core's own discovery sequence over the stated answers; no network."""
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


def resource_evidence(*, endpoint=RESOURCE, challenge=None):
    """Core's sign-in evidence: an unauthenticated tools/list POST, then the RFC 9728 GET."""
    source = (challenge or {}).get("resource_metadata", RESOURCE_METADATA)
    return {
        "identifier": RESOURCE,
        "initial_uri": RESOURCE_METADATA,
        "endpoint": endpoint,
        "attempts": [
            {"uri": endpoint, "method": "POST", "status": 401},
            {"uri": source, "method": "GET", "status": 200},
        ],
        "challenge": challenge,
    }


def issuer_evidence(issuer=ISSUER):
    """Core's sign-in evidence: the issuer's RFC 8414 location, found first."""
    parts = urlsplit(issuer)
    first = (
        "https://"
        + parts.netloc
        + "/.well-known/oauth-authorization-server"
        + parts.path.rstrip("/")
    )
    return {
        "identifier": issuer,
        "initial_uri": first,
        "endpoint": RESOURCE,
        "attempts": [{"uri": first, "method": "GET", "status": 200}],
        "challenge": None,
    }


def envelope(document, *, connection_type=provider.CONNECTION_TYPE, digest=GENERIC_OAUTH_DIGEST):
    return {
        "schema_id": OAuthPublicMetadataRequest.SCHEMA_ID,
        "schema_version": 1,
        "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
        "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
        "connection_type_id": connection_type,
        "connection_type_declaration_digest": digest,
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
                "source_document_digest": digest(body),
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


def moved(issuer):
    """Vercel's issuer document moved to another issuer, its endpoints moved with it."""
    return changed(
        AUTHORIZATION_SERVER,
        issuer=issuer,
        authorization_endpoint=issuer + "/oauth/authorize",
        token_endpoint=issuer + "/login/oauth/token",
        registration_endpoint=issuer + "/login/oauth/register",
    )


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
            with self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_vercels_real_documents_pass_through_core_discovery_unchanged(self):
        probe_then_read = [("POST", RESOURCE), ("GET", RESOURCE_METADATA)]
        for label, role, identifier, answers, expected in (
            ("challenged", "protected_resource", RESOURCE, CHALLENGED, probe_then_read),
            ("unchallenged", "protected_resource", RESOURCE, UNCHALLENGED, probe_then_read),
            ("issuer", "authorization_server", ISSUER, ISSUER_ANSWERS, [("GET", ISSUER_METADATA)]),
        ):
            with self.subTest(label):
                status, body, evidence, asked = core_discovery(role, identifier, answers)
                self.assertEqual((status, asked), (200, expected))
                self.assertEqual(digest(body), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)
                # Core's sign-in always attaches discovery evidence. Without it, the
                # protected resource is refused; the issuer's document does not need it.
                document = OAuthPublicMetadataDocument.from_bytes(
                    body, metadata_role=role, source_uri=asked[-1][1]
                )
                bare = OAuthPublicMetadataRequest(envelope(document.payload))
                if role == "protected_resource":
                    with self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"):
                        provider.normalize_oauth_public_metadata(bare)
                else:
                    self.assert_admitted(bare)

    def test_core_client_setup_offers_vercels_public_client_methods(self):
        _, _, evidence, _ = core_discovery("protected_resource", RESOURCE, CHALLENGED)
        resource = parse_client_setup_result(
            role="protected_resource",
            source_uri=RESOURCE_METADATA,
            status=200,
            body=PROTECTED_RESOURCE,
            endpoint=RESOURCE,
            callback_uri=CALLBACK,
            discovery=evidence,
        )
        self.assertEqual(resource["resource"], RESOURCE)
        self.assertEqual(tuple(resource["authorization_servers"]), (ISSUER,))
        server = parse_client_setup_result(
            role="authorization_server",
            source_uri=ISSUER_METADATA,
            status=200,
            body=AUTHORIZATION_SERVER,
            endpoint=RESOURCE,
            callback_uri=CALLBACK,
            metadata={**resource, "selected_issuer": ISSUER},
        )
        self.assertEqual((server["issuer"], server["resource"]), (ISSUER, RESOURCE))
        self.assertEqual(server["authorization_endpoint"], AUTHORIZE)
        self.assertEqual(server["token_endpoint"], LOGIN + "token")
        self.assertEqual(server["registration_endpoint"], LOGIN + "register")
        # Vercel accepts Branespace's public client metadata document without a review.
        self.assertIs(server["client_metadata_document_supported"], True)
        self.assertIs(server["supports_refresh"], True)
        self.assertIs(server["offline_access_supported"], True)
        self.assertEqual(list(server["scopes"]), ["openid"])

    def test_core_refuses_the_server_url_without_its_trailing_slash(self):
        """Vercel's docs show https://mcp.vercel.com; its metadata names the slashed URL."""
        answers = {
            ("POST", UNSLASHED): (401, b"", None),
            ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
        }
        with self.assertRaisesRegex(ValueError, "^oauth_metadata_resource_mismatch$"):
            core_discovery("protected_resource", UNSLASHED, answers, endpoint=UNSLASHED)
        with self.assertRaisesRegex(ValueError, "^client_setup_resource_mismatch$"):
            parse_client_setup_result(
                role="protected_resource",
                source_uri=RESOURCE_METADATA,
                status=200,
                body=PROTECTED_RESOURCE,
                endpoint=UNSLASHED,
                callback_uri=CALLBACK,
            )
        # The adapter refuses a document naming the unslashed resource, too.
        self.assert_refused(
            changed(PROTECTED_RESOURCE, resource=UNSLASHED),
            "protected_resource",
            resource_evidence(endpoint=UNSLASHED),
        )

    def test_only_the_exact_server_url_is_admitted_though_core_admits_every_path(self):
        """Vercel's resource ends in a slash, so Core's fence admits every path on its host."""
        for endpoint in (
            RESOURCE + "cli/mcp",
            RESOURCE + "mcp",
            RESOURCE + "sse",
            RESOURCE + "example-team/example-project",
        ):
            for label, answer in (("challenged", CHALLENGE), ("unchallenged", None)):
                with self.subTest(endpoint=endpoint, probe=label):
                    answers = {
                        ("POST", endpoint): (401, b"", answer),
                        ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
                    }
                    status, body, evidence, _ = core_discovery(
                        "protected_resource", RESOURCE, answers, endpoint=endpoint
                    )
                    # Core admits Vercel's real document for this Server URL ...
                    self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                    self.assertEqual(evidence["endpoint"], endpoint)
                    # ... and the adapter refuses it.
                    with self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"):
                        provider.normalize_oauth_public_metadata(
                            request(body, "protected_resource", evidence)
                        )
        base = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        self.assert_admitted(unvalidated(base))
        evidence = {key: value for key, value in base["document"].items() if key != "discovery"}
        endless = dict(base["document"]["discovery"])
        del endless["endpoint"]
        lookalike = type("Lookalike", (str,), {})(RESOURCE)
        for label, sent in (
            ("no discovery", dict(base, document=evidence)),
            ("no endpoint", replaced(base, ("document", "discovery"), endless)),
            *(
                (repr(value), replaced(base, ("document", "discovery", "endpoint"), value))
                for value in (
                    UNSLASHED,
                    RESOURCE + "mcp",
                    "https://MCP.vercel.com/",
                    "https://mcp.vercel.com:443/",
                    lookalike,
                )
            ),
        ):
            with (
                self.subTest(label),
                self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_only_the_document_at_its_own_rfc_9728_location_is_admitted(self):
        """A 401 challenge may name any document location, and Core reads the document there."""
        for location in (
            RESOURCE_METADATA + "/",
            RESOURCE_METADATA + "/mcp",
            RESOURCE + "mcp/.well-known/oauth-protected-resource",
            ISSUER + "/.well-known/oauth-protected-resource",
            "https://api.vercel.com/.well-known/oauth-protected-resource",
            "https://evil.example/.well-known/oauth-protected-resource",
        ):
            with self.subTest(location=location):
                answers = {
                    ("POST", RESOURCE): (401, b"", 'Bearer resource_metadata="' + location + '"'),
                    ("GET", location): (200, PROTECTED_RESOURCE, None),
                }
                status, body, evidence, _ = core_discovery("protected_resource", RESOURCE, answers)
                sent = request(body, "protected_resource", evidence)
                # Core admits Vercel's real document from that location ...
                self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                self.assertEqual(sent.payload["document"]["source_uri"], location)
                # ... and the adapter refuses it.
                with self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"):
                    provider.normalize_oauth_public_metadata(sent)
        # Without a challenge, Core reads that one location alone for this resource.
        answers = {
            ("POST", RESOURCE): (401, b"", None),
            ("GET", RESOURCE_METADATA): (404, b"", None),
        }
        self.assertEqual(
            core_discovery("protected_resource", RESOURCE, answers),
            (404, b"", None, [("POST", RESOURCE), ("GET", RESOURCE_METADATA)]),
        )
        base = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        sourceless = {key: value for key, value in base["document"].items() if key != "source_uri"}
        lookalike = type("Lookalike", (str,), {})(RESOURCE_METADATA)
        for label, sent in (
            ("no source", dict(base, document=sourceless)),
            ("lookalike", replaced(base, ("document", "source_uri"), lookalike)),
        ):
            with (
                self.subTest(label),
                self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_registration_endpoint_is_exact_when_advertised(self):
        signed = request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence())
        self.assertEqual(
            signed.payload["document"]["public_document"]["registration_endpoint"],
            LOGIN + "register",
        )
        self.assert_admitted(signed)
        self.assert_admitted(
            request(
                without(AUTHORIZATION_SERVER, "registration_endpoint"),
                "authorization_server",
                issuer_evidence(),
            )
        )
        for address in (
            LOGIN + "register/",
            LOGIN + "register/v2",
            ISSUER + "/login/oauth/register",
            "https://evil.example/login/oauth/register",
            "https://api.vercel.com:8443/login/oauth/register",
        ):
            with self.subTest(registration=address):
                self.assert_refused(
                    changed(AUTHORIZATION_SERVER, registration_endpoint=address),
                    "authorization_server",
                    issuer_evidence(),
                )

    def test_any_other_resource_is_refused(self):
        for url in (
            "https://evil.example/",
            "https://mcp.vercel.com.evil.example/",
            "https://evilmcp.vercel.com/",
            "https://mcp.vercel.app/",
            "https://mcp.stripe.com",
            ISSUER + "/",
            UNSLASHED,
            RESOURCE + "mcp",
            RESOURCE + "sse",
            RESOURCE + "example-team/example-project",
            "https://MCP.vercel.com/",
            "https://mcp.vercel.com:8443/",
            "https://mcp.vercel.com:443/",
            "http://mcp.vercel.com/",
            RESOURCE + "?x=1",
        ):
            with self.subTest(resource=url):
                body = changed(PROTECTED_RESOURCE, resource=url)
                # Discovered from that URL and from the real one, so that the endpoint pin
                # alone cannot account for the refusal.
                for endpoint in (url, RESOURCE):
                    evidence = resource_evidence(endpoint=endpoint)
                    self.assert_refused(body, "protected_resource", evidence)

    def test_only_vercels_one_issuer_is_admitted_for_the_resource(self):
        for servers in (
            [],
            ["https://evil.example"],
            [ISSUER, "https://evil.example"],
            ["https://evil.example", ISSUER],
            [ISSUER, ISSUER + "/"],
            [ISSUER + "/"],
            ["https://VERCEL.com"],
            ["https://vercel.com:443"],
            ["https://vercel.com.evil.example"],
            ["https://api.vercel.com"],
            ["https://www.vercel.com"],
            ["https://mcp.vercel.com"],
            ["http://vercel.com"],
            [RESOURCE],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence())

    def test_only_vercels_issuer_and_its_exact_endpoints_are_admitted(self):
        for issuer in (
            "https://evil.example",
            "https://vercel.com.evil.example",
            "https://evilvercel.com",
            ISSUER + "/",
            "https://VERCEL.com",
            "https://vercel.com:443",
            "https://vercel.com:8443",
            "https://api.vercel.com",
            "https://www.vercel.com",
            "https://mcp.vercel.com",
            "https://vercel.app",
            "http://vercel.com",
        ):
            with self.subTest(issuer=issuer):
                # Moved with its endpoints, and alone with Vercel's own endpoints kept.
                for body in (moved(issuer), changed(AUTHORIZATION_SERVER, issuer=issuer)):
                    self.assert_refused(body, "authorization_server", issuer_evidence(issuer))
        for field, value in (
            ("authorization_endpoint", "https://evil.example/oauth/authorize"),
            ("authorization_endpoint", "https://vercel.com.evil.example/oauth/authorize"),
            ("authorization_endpoint", "https://api.vercel.com/oauth/authorize"),
            ("authorization_endpoint", LOGIN + "authorize"),
            ("authorization_endpoint", AUTHORIZE + "/"),
            ("authorization_endpoint", AUTHORIZE + "?prompt=consent"),
            ("authorization_endpoint", "https://vercel.com:8443/oauth/authorize"),
            ("authorization_endpoint", "http://vercel.com/oauth/authorize"),
            ("token_endpoint", "https://evil.example/login/oauth/token"),
            ("token_endpoint", ISSUER + "/login/oauth/token"),
            ("token_endpoint", "https://api.vercel.com/v2/oauth/access_token"),
            ("token_endpoint", LOGIN + "token/revoke"),
            ("token_endpoint", LOGIN + "token?x=1"),
            ("token_endpoint", LOGIN + "token/"),
            ("token_endpoint", "https://api.vercel.com:8443/login/oauth/token"),
        ):
            with self.subTest(field=field, value=value):
                body = changed(AUTHORIZATION_SERVER, **{field: value})
                self.assert_refused(body, "authorization_server", issuer_evidence())

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # Other vendors' former own types and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.vercel.mcp",
            "ai.branespace.integration.stripe.mcp",
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(),
                        connection_type=connection_type,
                    )
                )
        # The generic OAuth type under any other declaration digest.
        for other in (
            "sha256:704983a49d477b319338307ddf40c3a33e931beba14aeb33a4fbf83e984c1ff9",
            "sha256:f462091b6d277fef24c76089dff233a04877c8e9aeaa9805061137f441784e32",
        ):
            with (
                self.subTest(digest=other),
                self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    request(
                        PROTECTED_RESOURCE, "protected_resource", resource_evidence(), digest=other
                    )
                )
        sent = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
        )
        resource = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        for role in ("client", "resource_server", "Authorization_Server", "", None):
            for base in (resource, sent):
                with (
                    self.subTest(role=role, document=base["document"]["metadata_role"]),
                    self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(
                        unvalidated(replaced(base, ("document", "metadata_role"), role))
                    )
        # A protected-resource document presented as the issuer's, and the reverse.
        for body, role in (
            (PROTECTED_RESOURCE, "authorization_server"),
            (AUTHORIZATION_SERVER, "protected_resource"),
        ):
            with (
                self.subTest(swapped=role),
                self.assertRaisesRegex(ValueError, "^vercel_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(raw(body, role, resource_evidence()))
        for invalid in (None, {}, object(), sent):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "mcp", b"mcp", [], [0], [None], [["mcp"]], {}, object())
        junk += ([ISSUER, [ISSUER]], [ISSUER, {}], {ISSUER: True}, [RESOURCE], [ISSUER.encode()])
        resources = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        servers = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
        )
        document = ("document",)
        public = (*document, "public_document")
        for base, paths in (
            (
                resources,
                (
                    (),
                    ("connection_type_id",),
                    ("connection_type_declaration_digest",),
                    document,
                    (*document, "metadata_role"),
                    public,
                    (*public, "resource"),
                    (*public, "authorization_servers"),
                    (*document, "discovery"),
                    (*document, "discovery", "endpoint"),
                    (*document, "source_uri"),
                ),
            ),
            (
                servers,
                (
                    public,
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
                        self.assertRaises(ValueError),
                    ):
                        provider.normalize_oauth_public_metadata(
                            unvalidated(replaced(base, path, value))
                        )

    def test_the_adapter_binds_to_the_generic_mcp_oauth_type(self):
        manifest = PluginManifest.from_mapping(
            json.loads(Path(__file__).with_name("plugin.json").read_text())
        )
        self.assertEqual(manifest.connection_types, ())
        self.assertEqual(provider.CONNECTION_TYPE, GENERIC_OAUTH)
        self.assertEqual(provider.CONNECTION_TYPE_DIGEST, GENERIC_OAUTH_DIGEST)
        adapter = provider.oauth_metadata_adapter()
        self.assertIs(type(adapter), OAuthPublicMetadataAdapter)
        self.assertEqual(
            adapter.payload["adapter_id"], "ai.branespace.integration.vercel.oauth.public_metadata"
        )
        self.assertEqual(adapter.payload["adapter_plugin_id"], provider.PLUGIN_ID)
        self.assertEqual(
            adapter.payload["connection_type_owner_plugin_id"], "ai.branespace.integration.mcp"
        )
        self.assertEqual(adapter.payload["connection_type_id"], GENERIC_OAUTH)
        self.assertEqual(
            adapter.payload["connection_type_declaration_digest"], GENERIC_OAUTH_DIGEST
        )

    def test_the_pinned_digest_matches_mcp_connections_declaration(self):
        """A changed declaration in this repository's MCP Connections fails here, loudly."""
        if not MCP_CONNECTIONS.is_file():
            self.skipTest("integration.mcp is not beside this plugin")
        manifest = PluginManifest.from_mapping(json.loads(MCP_CONNECTIONS.read_text()))
        self.assertEqual(manifest.id, provider.CONNECTION_TYPE_OWNER)
        [declaration] = (item for item in manifest.connection_types if item.id == GENERIC_OAUTH)
        self.assertEqual(connection_type_digest(declaration), provider.CONNECTION_TYPE_DIGEST)
        # The generic type names no secret, which Core's public-client setup requires.
        self.assertFalse(declaration.secret_requirements)


if __name__ == "__main__":
    unittest.main()
