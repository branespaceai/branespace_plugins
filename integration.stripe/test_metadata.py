"""Stripe-only metadata normalization over Stripe's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import stripe_mcp as provider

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

GENERIC_OAUTH = "ai.branespace.integration.mcp.oauth"
# Core's digest of that declaration in MCP Connections 0.1.0, written out independently.
GENERIC_OAUTH_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
MCP_CONNECTIONS = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"
RESOURCE = "https://mcp.stripe.com"
ISSUER = "https://access.stripe.com/mcp"
OAUTH2 = ISSUER + "/oauth2/"
RESOURCE_METADATA = RESOURCE + "/.well-known/oauth-protected-resource"
ISSUER_METADATA = "https://access.stripe.com/.well-known/oauth-authorization-server/mcp"

# Captured without credentials from mcp.stripe.com and access.stripe.com on
# 27 November 2026, by unauthenticated GETs of the two documents Core reads.
# These are the exact served bytes.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.stripe.com","scopes_supported":["mcp"],'
    b'"authorization_servers":["https://access.stripe.com/mcp"]}'
)
# The issuer document is served with two-space indentation and no final newline,
# which json.dumps(indent=2) restores exactly from these compact values. Stripe
# also serves it, plus a final newline, at the MCP origin's
# /.well-known/oauth-authorization-server; Core reads the issuer's RFC 8414 location.
AUTHORIZATION_SERVER_COMPACT = (
    b'{"issuer":"https://access.stripe.com/mcp",'
    b'"authorization_endpoint":"https://access.stripe.com/mcp/oauth2/authorize",'
    b'"token_endpoint":"https://access.stripe.com/mcp/oauth2/token",'
    b'"registration_endpoint":"https://access.stripe.com/mcp/oauth2/register",'
    b'"revocation_endpoint":"https://access.stripe.com/mcp/oauth2/revoke",'
    b'"response_types_supported":["code"],"scopes_supported":["mcp"],'
    b'"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["none"],'
    b'"code_challenge_methods_supported":["S256"]}'
)
AUTHORIZATION_SERVER = json.dumps(json.loads(AUTHORIZATION_SERVER_COMPACT), indent=2).encode()
# The sha256 of each served body, as captured.
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:eb719853257ba65fa26ae77a583231363174251d597d2776d93ff27a3caa9c9a",
    AUTHORIZATION_SERVER: "sha256:7d6cfe6178c4e00c0a4b1811c5d3a1117d1d230c6e0d25d68d2d9c9108387b83",
}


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
    """Core's sign-in evidence: the issuer's RFC 8414 path-inserted location, found first."""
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


def moved(issuer):
    """Stripe's issuer document moved to another issuer, its endpoints kept in step."""
    oauth2 = issuer + "/oauth2/"
    return changed(
        AUTHORIZATION_SERVER,
        issuer=issuer,
        authorization_endpoint=oauth2 + "authorize",
        token_endpoint=oauth2 + "token",
        registration_endpoint=oauth2 + "register",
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
            with self.assertRaisesRegex(ValueError, "^stripe_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_stripes_real_documents_pass_through_unchanged(self):
        for body, role, evidence in (
            (PROTECTED_RESOURCE, "protected_resource", resource_evidence()),
            (AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()),
        ):
            with self.subTest(source=evidence["attempts"][-1]["uri"]):
                self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)
                # The adapter does not depend on discovery evidence being present.
                document = OAuthPublicMetadataDocument.from_bytes(
                    body, metadata_role=role, source_uri=evidence["attempts"][-1]["uri"]
                )
                self.assert_admitted(OAuthPublicMetadataRequest(envelope(document.payload)))

    def test_both_documented_server_url_spellings_and_a_challenge_are_admitted(self):
        # Stripe's docs give https://mcp.stripe.com and, for one client, a trailing slash.
        for endpoint in (RESOURCE, RESOURCE + "/"):
            with self.subTest(endpoint=endpoint):
                evidence = resource_evidence(endpoint=endpoint)
                self.assert_admitted(request(PROTECTED_RESOURCE, "protected_resource", evidence))
        challenge = {
            "resource_metadata": RESOURCE_METADATA,
            "scopes": ["mcp"],
            "error": "invalid_token",
        }
        self.assert_admitted(
            request(
                PROTECTED_RESOURCE, "protected_resource", resource_evidence(challenge=challenge)
            )
        )

    def test_registration_endpoint_is_exact_when_advertised(self):
        signed = request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence())
        self.assertEqual(
            signed.payload["document"]["public_document"]["registration_endpoint"],
            "https://access.stripe.com/mcp/oauth2/register",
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
            OAUTH2 + "register/v2",
            OAUTH2 + "register/",
            RESOURCE + "/mcp/oauth2/register",
        ):
            with self.subTest(registration=address):
                self.assert_refused(
                    changed(AUTHORIZATION_SERVER, registration_endpoint=address),
                    "authorization_server",
                    issuer_evidence(),
                )

    def test_any_other_resource_is_refused(self):
        for url in (
            "https://evil.example",
            "https://mcp.stripe.com.evil.example",
            "https://evilmcp.stripe.com",
            "https://mcp.stripe.dev",
            "https://mcp.hubspot.com",
            "https://access.stripe.com/mcp",
            "https://mcp.stripe.com:8443",
            "https://mcp.stripe.com:443",
            "https://MCP.stripe.com",
            "http://mcp.stripe.com",
            RESOURCE + "/",
            RESOURCE + "/v1",
            RESOURCE + "?x=1",
        ):
            with self.subTest(resource=url):
                body = changed(PROTECTED_RESOURCE, resource=url)
                self.assert_refused(body, "protected_resource", resource_evidence(endpoint=url))

    def test_only_stripes_one_issuer_is_admitted_for_the_resource(self):
        for servers in (
            [],
            ["https://evil.example"],
            [ISSUER, "https://evil.example"],
            ["https://evil.example", ISSUER],
            [ISSUER, ISSUER + "/"],
            ["https://access.stripe.com"],
            [ISSUER + "/"],
            ["https://access.stripe.com/MCP"],
            ["https://ACCESS.stripe.com/mcp"],
            ["https://access.stripe.com:443/mcp"],
            ["https://access.stripe.com.evil.example/mcp"],
            ["https://connect.stripe.com/mcp"],
            ["https://mcp.stripe.com"],
            ["http://access.stripe.com/mcp"],
            [ISSUER + "/oauth2"],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence())

    def test_only_stripes_issuer_and_its_exact_endpoints_are_admitted(self):
        for issuer in (
            "https://evil.example/mcp",
            "https://access.stripe.com.evil.example/mcp",
            "https://evilaccess.stripe.com/mcp",
            "https://access.stripe.com",
            "https://access.stripe.com/mcp/",
            "https://access.stripe.com/MCP",
            "https://ACCESS.stripe.com/mcp",
            "https://access.stripe.com:443/mcp",
            "https://access.stripe.com:8443/mcp",
            "https://connect.stripe.com/mcp",
            "https://mcp.stripe.com",
            "http://access.stripe.com/mcp",
        ):
            with self.subTest(issuer=issuer):
                self.assert_refused(moved(issuer), "authorization_server", issuer_evidence(issuer))
        for field, value in (
            ("authorization_endpoint", "https://evil.example/mcp/oauth2/authorize"),
            (
                "authorization_endpoint",
                "https://access.stripe.com.evil.example/mcp/oauth2/authorize",
            ),
            ("authorization_endpoint", "https://access.stripe.com/oauth2/authorize"),
            ("authorization_endpoint", "https://connect.stripe.com/oauth/authorize"),
            ("authorization_endpoint", OAUTH2 + "authorize/"),
            ("authorization_endpoint", OAUTH2 + "authorize?prompt=consent"),
            ("authorization_endpoint", "https://access.stripe.com:8443/mcp/oauth2/authorize"),
            ("token_endpoint", "https://evil.example/mcp/oauth2/token"),
            ("token_endpoint", "https://connect.stripe.com/oauth/token"),
            ("token_endpoint", OAUTH2 + "authorize"),
            ("token_endpoint", OAUTH2 + "token?x=1"),
            ("token_endpoint", OAUTH2 + "token/"),
            ("token_endpoint", "https://access.stripe.com:8443/mcp/oauth2/token"),
        ):
            with self.subTest(field=field, value=value):
                body = changed(AUTHORIZATION_SERVER, **{field: value})
                self.assert_refused(body, "authorization_server", issuer_evidence())

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # The plugin's former own type, other vendors' and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.stripe.mcp",
            "ai.branespace.integration.hubspot.mcp",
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
        # The generic OAuth type under any other declaration digest, such as a changed
        # MCP Connections declaration or the plugin's former own type's.
        for digest in (
            "sha256:704983a49d477b319338307ddf40c3a33e931beba14aeb33a4fbf83e984c1ff9",
            "sha256:f462091b6d277fef24c76089dff233a04877c8e9aeaa9805061137f441784e32",
        ):
            with (
                self.subTest(digest=digest),
                self.assertRaisesRegex(ValueError, "^stripe_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    request(
                        PROTECTED_RESOURCE, "protected_resource", resource_evidence(), digest=digest
                    )
                )
        sent = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
        )
        for role in ("client", "resource_server", "Authorization_Server", ""):
            with (
                self.subTest(role=role),
                self.assertRaisesRegex(ValueError, "^stripe_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    unvalidated(replaced(sent, ("document", "metadata_role"), role))
                )
        for invalid in (None, {}, object()):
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
                ),
            ),
            (
                servers,
                (
                    public,
                    (*public, "issuer"),
                    (*public, "authorization_endpoint"),
                    (*public, "token_endpoint"),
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
            adapter.payload["adapter_id"], "ai.branespace.integration.stripe.oauth.public_metadata"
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
