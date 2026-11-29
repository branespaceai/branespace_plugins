"""Zapier-only metadata normalization over Zapier's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import zapier_mcp as provider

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

ZAPIER = "https://mcp.zapier.com"
ENDPOINT = ZAPIER + "/api/v1/connect"
RESOURCE_METADATA = ZAPIER + "/.well-known/oauth-protected-resource/api/v1/connect"
OPENID = ZAPIER + "/.well-known/openid-configuration"
# The generic MCP OAuth type's owner, declared in this repository's integration.mcp.
GENERIC_MANIFEST = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"

# Captured without credentials from mcp.zapier.com on 27 November 2026 by
# unauthenticated GETs of its two public .well-known documents, over HTTP/2 and
# again over HTTP/1.1 with identical bodies. These are the exact served bytes.
# The origin's root protected-resource document and its OpenID Connect
# configuration both answered 404.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.zapier.com/api/v1/connect",'
    b'"authorization_servers":["https://mcp.zapier.com"],'
    b'"scopes_supported":["openid","profile","email"]}'
)
AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.zapier.com",'
    b'"authorization_endpoint":"https://mcp.zapier.com/oauth/authorize",'
    b'"token_endpoint":"https://mcp.zapier.com/api/v1/oauth/token",'
    b'"registration_endpoint":"https://mcp.zapier.com/api/v1/oauth/register",'
    b'"revocation_endpoint":"https://mcp.zapier.com/api/v1/oauth/revoke",'
    b'"userinfo_endpoint":"https://mcp.zapier.com/api/v1/oauth/userinfo",'
    b'"scopes_supported":["openid","profile","email"],"response_types_supported":["code"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["none","client_secret_post",'
    b'"client_secret_basic"],"code_challenge_methods_supported":["S256"]}'
)
# The sha256 of each served body, recorded at capture.
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:1efc0aefc722e35d288fc1879dc6a64cbdca16bbf95ef897d65f990178b6ad3e",
    AUTHORIZATION_SERVER: "sha256:7b50d3c60cac3bb1c4760341d12ba27365afe41c5bc491ac409f8edd63ec98a8",
}


def resource_evidence(resource=ENDPOINT, *, endpoint=None, challenge=None, source=None):
    """Core's discovery evidence: one unauthenticated MCP probe, then RFC 9728.

    Zapier's real probe status and challenge are unverified; a 401 is one probe
    result Core admits. A challenge's resource_metadata replaces the candidates,
    exactly as Core's discovery does.
    """
    endpoint = endpoint or resource
    parts = urlsplit(resource)
    inserted = (
        "https://" + parts.netloc + "/.well-known/oauth-protected-resource" + parts.path.rstrip("/")
    )
    if challenge and "resource_metadata" in challenge:
        reads = [{"uri": challenge["resource_metadata"], "method": "GET", "status": 200}]
    else:
        reads = [{"uri": inserted, "method": "GET", "status": 200}]
        if source is not None:
            reads = [dict(reads[0], status=404), {"uri": source, "method": "GET", "status": 200}]
    return {
        "identifier": resource,
        "initial_uri": inserted,
        "endpoint": endpoint,
        "attempts": [{"uri": endpoint, "method": "POST", "status": 401}, *reads],
        "challenge": challenge,
    }


def issuer_evidence(issuer=ZAPIER, *, source=None):
    """Core's evidence for Zapier's issuer: RFC 8414, which answered 200 at capture."""
    first = issuer + "/.well-known/oauth-authorization-server"
    source = source or first
    reads = [] if source == first else [{"uri": first, "method": "GET", "status": 404}]
    return {
        "identifier": issuer,
        "initial_uri": first,
        "endpoint": ENDPOINT,
        "attempts": [*reads, {"uri": source, "method": "GET", "status": 200}],
        "challenge": None,
    }


def envelope(
    document, *, connection_type=provider.CONNECTION_TYPE, digest=provider.CONNECTION_TYPE_DIGEST
):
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


def server(issuer):
    """Zapier's authorization-server metadata moved to another issuer, endpoints in step."""
    return changed(
        AUTHORIZATION_SERVER,
        issuer=issuer,
        authorization_endpoint=issuer + "/oauth/authorize",
        token_endpoint=issuer + "/api/v1/oauth/token",
        registration_endpoint=issuer + "/api/v1/oauth/register",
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
            with self.assertRaisesRegex(ValueError, "^zapier_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_zapiers_real_documents_pass_through_unchanged(self):
        for body, role, evidence in (
            (PROTECTED_RESOURCE, "protected_resource", resource_evidence()),
            (AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()),
        ):
            with self.subTest(role=role):
                self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)
        # The registration endpoint crosses Core's membrane, so sign-in refuses a moved one.
        # Client setup registers before and without the adapter; this pin cannot stop that.
        sent = request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence())
        self.assertEqual(
            sent.payload["document"]["public_document"]["registration_endpoint"],
            provider.REGISTRATION_ENDPOINT,
        )

    def test_zapiers_discovery_variants_are_admitted(self):
        for challenge in (
            {},
            {"error": "invalid_token"},
            {"scopes": ["openid"], "error": "invalid_token"},
            {"scopes": ["email", "openid", "profile"], "error": "insufficient_scope"},
            {"resource_metadata": RESOURCE_METADATA},
        ):
            with self.subTest(challenge=challenge):
                self.assert_admitted(
                    request(
                        PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(challenge=challenge),
                    )
                )
        narrower = changed(PROTECTED_RESOURCE, scopes_supported=["openid"])
        self.assert_admitted(request(narrower, "protected_resource", resource_evidence()))
        # OpenID Connect discovery after an RFC 8414 404, and metadata without registration.
        for body, evidence in (
            (AUTHORIZATION_SERVER, issuer_evidence(source=OPENID)),
            (without(AUTHORIZATION_SERVER, "registration_endpoint"), issuer_evidence()),
        ):
            with self.subTest(source=evidence["attempts"][-1]["uri"]):
                self.assert_admitted(request(body, "authorization_server", evidence))

    def test_look_alike_and_foreign_resources_are_refused(self):
        for url in (
            "https://mcp.zapier.com.evil.example/api/v1/connect",
            "https://evilmcp.zapier.com/api/v1/connect",
            "https://zapier.com/api/v1/connect",
            "https://actions.zapier.com/api/v1/connect",
            "https://mcp.zapier.com:8443/api/v1/connect",
            "https://mcp.zapier.com:443/api/v1/connect",
            "https://MCP.zapier.com/api/v1/connect",
            "http://mcp.zapier.com/api/v1/connect",
            "https://mcp.zapier.com/api/v1/Connect",
            "https://mcp.zapier.com/api/v2/connect",
            "https://mcp.zapier.com/api/mcp/mcp",
            ENDPOINT + "/",
            ENDPOINT + "?token=example",
            ENDPOINT + "#fragment",
            ENDPOINT + "/extra",
            ENDPOINT + "%2F",
            ZAPIER + "/api/v1/connec%74",
            ZAPIER + "/api/v1/./connect",
            ZAPIER + "/api/v1/other/../connect",
        ):
            body = changed(PROTECTED_RESOURCE, resource=url)
            # Discovered at that URL, and served at Zapier's own URL for Zapier's endpoint.
            for evidence in (resource_evidence(url), resource_evidence()):
                with self.subTest(resource=url, endpoint=evidence["endpoint"]):
                    self.assert_refused(body, "protected_resource", evidence)

    def test_only_zapiers_issuer_is_admitted(self):
        for servers in (
            ["https://mcp.zapier.com.evil.example"],
            ["https://evil.example"],
            ["https://zapier.com"],
            ["https://auth.zapier.com"],
            ["https://MCP.zapier.com"],
            ["https://mcp.zapier.com:443"],
            ["https://mcp.zapier.com/"],
            ["https://mcp.zapier.com/api/v1"],
            ["http://mcp.zapier.com"],
            [ZAPIER, "https://evil.example"],
            ["https://evil.example", ZAPIER],
            [ZAPIER, ZAPIER],
            [],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence())

    def test_the_resource_names_only_zapiers_advertised_scopes(self):
        # The adapter limits the scopes the metadata asks for; Core also requests the
        # scopes chosen during client setup, which the adapter never sees.
        for body, challenge in (
            (changed(PROTECTED_RESOURCE, scopes_supported=[]), None),
            (without(PROTECTED_RESOURCE, "scopes_supported"), None),
            (
                changed(
                    PROTECTED_RESOURCE,
                    scopes_supported=["openid", "profile", "email", "offline_access"],
                ),
                None,
            ),
            (changed(PROTECTED_RESOURCE, scopes_supported=["mcp:tools"]), None),
            (changed(PROTECTED_RESOURCE, scopes_supported=["openid", "zap:write"]), None),
            (changed(PROTECTED_RESOURCE, scopes_supported=["OpenID"]), None),
            (PROTECTED_RESOURCE, {"scopes": ["openid", "admin"], "error": "insufficient_scope"}),
            (PROTECTED_RESOURCE, {"scopes": ["offline_access"]}),
            (PROTECTED_RESOURCE, {"scopes": []}),
            (without(PROTECTED_RESOURCE, "scopes_supported"), {"scopes": ["openid"]}),
        ):
            with self.subTest(body=body[-60:], challenge=challenge):
                self.assert_refused(
                    body, "protected_resource", resource_evidence(challenge=challenge)
                )

    def test_the_issuer_advertises_no_scope_beyond_zapiers(self):
        # Core adds offline_access to a refresh-enabled sign-in when the issuer lists it.
        for body in (
            without(AUTHORIZATION_SERVER, "scopes_supported"),
            changed(AUTHORIZATION_SERVER, scopes_supported=[]),
            changed(AUTHORIZATION_SERVER, scopes_supported=["openid"]),
        ):
            with self.subTest(body=body[-80:]):
                self.assert_admitted(request(body, "authorization_server", issuer_evidence()))
        for scopes in (
            ["openid", "profile", "email", "offline_access"],
            ["offline_access"],
            ["openid", "zap:write"],
            ["mcp:tools"],
            ["OpenID"],
        ):
            with self.subTest(scopes=scopes):
                body = changed(AUTHORIZATION_SERVER, scopes_supported=scopes)
                self.assert_refused(body, "authorization_server", issuer_evidence())

    def test_one_connection_is_exactly_zapiers_endpoint(self):
        # Core admits a resource above the saved endpoint; this connection type does not.
        for resource, endpoint in (
            (ZAPIER + "/api/v1", ENDPOINT),
            (ZAPIER, ENDPOINT),
            (ENDPOINT, ENDPOINT + "/extra"),
        ):
            with self.subTest(resource=resource, endpoint=endpoint):
                evidence = resource_evidence(resource, endpoint=endpoint)
                body = changed(PROTECTED_RESOURCE, resource=resource)
                self.assert_refused(body, "protected_resource", evidence)
        # Core also admits an ancestor resource served at Zapier's own metadata URL.
        for resource in (ZAPIER + "/api/v1", ZAPIER, ZAPIER + "/api"):
            with self.subTest(resource=resource, source=RESOURCE_METADATA):
                body = changed(PROTECTED_RESOURCE, resource=resource)
                sent = request(body, "protected_resource", resource_evidence())
                with self.assertRaisesRegex(ValueError, "^zapier_oauth_metadata_unexpected$"):
                    provider.normalize_oauth_public_metadata(sent)
        # The origin's root document is not this endpoint's own RFC 9728 document.
        root = ZAPIER + "/.well-known/oauth-protected-resource"
        self.assert_refused(
            PROTECTED_RESOURCE, "protected_resource", resource_evidence(source=root)
        )
        # A challenge cannot move the document off Zapier's own metadata URL.
        elsewhere = {
            "resource_metadata": "https://evil.example/.well-known/oauth-protected-resource"
        }
        self.assert_refused(
            PROTECTED_RESOURCE, "protected_resource", resource_evidence(challenge=elsewhere)
        )
        # Without discovery evidence the endpoint cannot be compared.
        document = OAuthPublicMetadataDocument.from_bytes(
            PROTECTED_RESOURCE, metadata_role="protected_resource", source_uri=RESOURCE_METADATA
        )
        with self.assertRaises(ValueError):
            provider.normalize_oauth_public_metadata(
                OAuthPublicMetadataRequest(envelope(document.payload))
            )

    def test_only_zapiers_issuer_and_its_exact_endpoints_are_admitted(self):
        authorize, token = provider.AUTHORIZATION_ENDPOINT, provider.TOKEN_ENDPOINT
        for issuer in (
            "https://mcp.zapier.com.evil.example",
            "https://evilmcp.zapier.com",
            "https://zapier.com",
            "https://auth.zapier.com",
            "https://MCP.zapier.com",
            "https://mcp.zapier.com:443",
            "https://mcp.zapier.com:8443",
            "https://mcp.zapier.com/",
            "http://mcp.zapier.com",
        ):
            # Moved wholesale to that issuer, and only the issuer changed at Zapier's URL.
            for body, evidence in (
                (server(issuer), issuer_evidence(issuer)),
                (changed(AUTHORIZATION_SERVER, issuer=issuer), issuer_evidence()),
            ):
                with self.subTest(issuer=issuer, source=evidence["attempts"][-1]["uri"]):
                    self.assert_refused(body, "authorization_server", evidence)
        for field, value in (
            ("token_endpoint", "https://evil.example/api/v1/oauth/token"),
            ("token_endpoint", ZAPIER + ".evil.example/api/v1/oauth/token"),
            ("token_endpoint", ZAPIER + ":8443/api/v1/oauth/token"),
            ("token_endpoint", ZAPIER + "/oauth/token"),
            ("token_endpoint", token + "?x=1"),
            ("token_endpoint", token + "/"),
            ("authorization_endpoint", "https://evil.example/oauth/authorize"),
            ("authorization_endpoint", "https://zapier.com/oauth/authorize"),
            ("authorization_endpoint", ZAPIER + "/api/v1/oauth/authorize"),
            ("authorization_endpoint", authorize + "?prompt=consent"),
            ("authorization_endpoint", authorize + "/"),
            ("registration_endpoint", "https://evil.example/api/v1/oauth/register"),
            ("registration_endpoint", ZAPIER + "/oauth/register"),
            ("registration_endpoint", provider.REGISTRATION_ENDPOINT + "/"),
        ):
            with self.subTest(field=field, value=value):
                body = changed(AUTHORIZATION_SERVER, **{field: value})
                self.assert_refused(body, "authorization_server", issuer_evidence())
        elsewhere = issuer_evidence(source=OPENID + "/x")
        self.assert_refused(AUTHORIZATION_SERVER, "authorization_server", elsewhere)

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        refused = "^zapier_oauth_metadata_unexpected$"
        for connection_type in (
            "ai.branespace.integration.zapier.mcp",  # This plugin's retired own type.
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
            "ai.branespace.integration.hubspot.mcp",
            "ai.branespace.integration.salesforce.mcp",
        ):
            with (
                self.subTest(connection_type=connection_type),
                self.assertRaisesRegex(ValueError, refused),
            ):
                provider.normalize_oauth_public_metadata(
                    request(
                        PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(),
                        connection_type=connection_type,
                    )
                )
        # The generic type under any other declaration is not the reviewed one.
        for digest in (
            "sha256:3912171333adeb6777051287499c18ab7ba0e0aeb8b6118fefa41fe09b9137be",
            "sha256:8cb867fc033ab3871ffc0a524357155e99f4cf586a96713b75b9bceafd446ed9",
            "sha256:" + "0" * 64,
        ):
            with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, refused):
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
                self.assertRaisesRegex(ValueError, "^zapier_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    unvalidated(replaced(sent, ("document", "metadata_role"), role))
                )
        for invalid in (None, {}, object()):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "openid", b"openid", [], [0], [None], [["openid"]], {})
        junk += (["openid", ["openid"]], ["openid", {}], {"openid": True}, object())
        challenge = {"scopes": ["openid"], "error": "invalid_token"}
        evidence = resource_evidence(challenge=challenge)
        resources = thawed(request(PROTECTED_RESOURCE, "protected_resource", evidence).payload)
        servers = thawed(
            request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
        )
        document = ("document",)
        public, discovery = (*document, "public_document"), (*document, "discovery")
        for base, paths, legitimate in (
            (
                resources,
                (
                    (),
                    ("connection_type_id",),
                    ("connection_type_declaration_digest",),
                    document,
                    (*document, "metadata_role"),
                    (*document, "source_uri"),
                    public,
                    discovery,
                    (*public, "resource"),
                    (*public, "authorization_servers"),
                    (*public, "scopes_supported"),
                    (*discovery, "endpoint"),
                    (*discovery, "challenge"),
                    (*discovery, "challenge", "scopes"),
                ),
                # An absent or empty challenge is legitimate evidence, not junk.
                {"challenge": (None, {})},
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
                    (*public, "scopes_supported"),
                ),
                # An issuer may list no scope at all; Core then adds none.
                {"scopes_supported": ([],)},
            ),
        ):
            self.assertIs(
                type(provider.normalize_oauth_public_metadata(unvalidated(base))),
                OAuthPublicMetadataResult,
            )
            for path in paths:
                values = [v for v in junk if not path or v not in legitimate.get(path[-1], ())]
                for value in values:
                    with (
                        self.subTest(path=path, value=repr(value)[:30]),
                        self.assertRaises(ValueError),
                    ):
                        provider.normalize_oauth_public_metadata(
                            unvalidated(replaced(base, path, value))
                        )

    def test_the_adapter_names_the_generic_oauth_type(self):
        adapter = provider.oauth_metadata_adapter()
        self.assertIs(type(adapter), OAuthPublicMetadataAdapter)
        names = (
            "adapter_id",
            "adapter_plugin_id",
            "connection_type_owner_plugin_id",
            "connection_type_id",
            "connection_type_declaration_digest",
            "runtime_contribution_id",
        )
        self.assertEqual(
            {name: adapter.payload[name] for name in names},
            {
                "adapter_id": "ai.branespace.integration.zapier.oauth.public_metadata",
                "adapter_plugin_id": "ai.branespace.integration.zapier",
                "connection_type_owner_plugin_id": "ai.branespace.integration.mcp",
                "connection_type_id": "ai.branespace.integration.mcp.oauth",
                "connection_type_declaration_digest": (
                    "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
                ),
                "runtime_contribution_id": (
                    "ai.branespace.integration.zapier.oauth.public_metadata.runtime"
                ),
            },
        )

    @unittest.skipUnless(GENERIC_MANIFEST.is_file(), "integration.mcp is not in this checkout")
    def test_the_generic_oauth_type_keeps_the_declaration_this_adapter_names(self):
        # Core offers the adapter only while this digest matches, so a changed
        # integration.mcp declaration fails here instead of silently at sign-in.
        manifest = PluginManifest.from_mapping(json.loads(GENERIC_MANIFEST.read_text()))
        self.assertEqual(manifest.id, provider.CONNECTION_TYPE_OWNER)
        [declaration] = [
            item for item in manifest.connection_types if item.id == provider.CONNECTION_TYPE
        ]
        self.assertEqual(connection_type_digest(declaration), provider.CONNECTION_TYPE_DIGEST)
        self.assertEqual(declaration.display_name, "MCP with OAuth")
        # Core's dynamic public-client registration refuses a type that names a secret.
        self.assertEqual(dict(declaration.secret_requirements), {})


if __name__ == "__main__":
    unittest.main()
