"""Salesforce-only metadata normalization over Salesforce's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import salesforce_mcp as provider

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

V1 = "https://api.salesforce.com/platform/mcp/v1/"
LOGIN = "https://login.salesforce.com"
TEST = "https://test.salesforce.com"
READS = V1 + "platform/sobject-reads"
SANDBOX_READS = V1 + "sandbox/platform/sobject-reads"

# Captured without credentials from api.salesforce.com, login.salesforce.com and
# test.salesforce.com on 29 September 2026. These are the exact served bytes.
PRODUCTION_RESOURCE = (
    b'{\n  "resource": "https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads",\n'
    b'  "authorization_servers": [\n    "https://login.salesforce.com"\n  ],\n'
    b'  "scopes_supported": [\n    "mcp_api", "refresh_token"\n  ]\n}'
)
SANDBOX_RESOURCE = (
    b'{\n  "resource": '
    b'"https://api.salesforce.com/platform/mcp/v1/sandbox/platform/sobject-reads",\n'
    b'  "authorization_servers": [\n    "https://test.salesforce.com"\n  ],\n'
    b'  "scopes_supported": [\n    "mcp_api", "refresh_token"\n  ]\n}'
)
# The OpenID configurations are served with two-space indentation, which
# json.dumps(indent=2) restores exactly from these compact values.
LOGIN_OPENID_COMPACT = (
    b'{"issuer":"https://login.salesforce.com",'
    b'"authorization_endpoint":"https://login.salesforce.com/services/oauth2/authorize",'
    b'"token_endpoint":"https://login.salesforce.com/services/oauth2/token",'
    b'"revocation_endpoint":"https://login.salesforce.com/services/oauth2/revoke",'
    b'"userinfo_endpoint":"https://login.salesforce.com/services/oauth2/userinfo",'
    b'"jwks_uri":"https://login.salesforce.com/id/keys",'
    b'"registration_endpoint":"https://login.salesforce.com/services/oauth2/register",'
    b'"introspection_endpoint":"https://login.salesforce.com/services/oauth2/introspect",'
    b'"scopes_supported":["cdp_ingest_api","custom_permissions","cdp_segment_api","content",'
    b'"cdp_api","chatbot_api","cdp_identityresolution_api","interaction_api","wave_api","web",'
    b'"cdp_calculated_insight_api","einstein_gpt_api","offline_access","id","api",'
    b'"data_cloud_user_claims","eclair_api","email","pardot_api","lightning","visualforce",'
    b'"cdp_query_api","sfap_api","address","openid","profile","scrt_api","cdp_profile_api",'
    b'"refresh_token","phone","user_registration_api","pwdless_login_api","chatter_api",'
    b'"mcp_api","full","forgot_password"],"response_types_supported":["code","token",'
    b'"token id_token"],"subject_types_supported":["public"],'
    b'"id_token_signing_alg_values_supported":["RS256"],'
    b'"dpop_signing_alg_values_supported":["RS256","RS384","RS512","ES256","ES384","ES512",'
    b'"EdDSA"],"display_values_supported":["page","popup","touch"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_post","client_secret_basic",'
    b'"private_key_jwt"],"claims_supported":["active","address","email","email_verified",'
    b'"family_name","given_name","is_app_installed","language","locale","name","nickname",'
    b'"organization_id","phone_number","phone_number_verified","photos","picture",'
    b'"preferred_username","profile","sub","updated_at","urls","user_id","user_type",'
    b'"zoneinfo"],"code_challenge_methods_supported":["S256"],'
    b'"grant_types_supported":["authorization_code","refresh_token"]}'
)
TEST_OPENID_COMPACT = (
    b'{"issuer":"https://test.salesforce.com",'
    b'"authorization_endpoint":"https://test.salesforce.com/services/oauth2/authorize",'
    b'"token_endpoint":"https://test.salesforce.com/services/oauth2/token",'
    b'"revocation_endpoint":"https://test.salesforce.com/services/oauth2/revoke",'
    b'"userinfo_endpoint":"https://test.salesforce.com/services/oauth2/userinfo",'
    b'"jwks_uri":"https://test.salesforce.com/id/keys",'
    b'"registration_endpoint":"https://test.salesforce.com/services/oauth2/register",'
    b'"introspection_endpoint":"https://test.salesforce.com/services/oauth2/introspect",'
    b'"scopes_supported":["cdp_ingest_api","custom_permissions","cdp_segment_api","content",'
    b'"cdp_api","chatbot_api","cdp_identityresolution_api","interaction_api","wave_api","web",'
    b'"cdp_calculated_insight_api","einstein_gpt_api","offline_access","id","api",'
    b'"data_cloud_user_claims","eclair_api","email","pardot_api","lightning","visualforce",'
    b'"cdp_query_api","sfap_api","address","openid","profile","cmdb_discovery_api","scrt_api",'
    b'"cdp_profile_api","refresh_token","phone","user_registration_api","pwdless_login_api",'
    b'"chatter_api","mcp_api","a2a_api","full","forgot_password"],'
    b'"response_types_supported":["code","token","token id_token"],'
    b'"subject_types_supported":["public"],"id_token_signing_alg_values_supported":["RS256"],'
    b'"dpop_signing_alg_values_supported":["RS256","RS384","RS512","ES256","ES384","ES512",'
    b'"EdDSA"],"display_values_supported":["page","popup","touch"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_post","client_secret_basic",'
    b'"private_key_jwt","tls_client_auth"],"tls_client_certificate_bound_access_tokens":true,'
    b'"mtls_endpoint_aliases":{'
    b'"token_endpoint":"https://test.salesforce.com:8443/services/oauth2/token",'
    b'"revocation_endpoint":"https://test.salesforce.com:8443/services/oauth2/revoke",'
    b'"introspection_endpoint":"https://test.salesforce.com:8443/services/oauth2/introspect"},'
    b'"claims_supported":["active","address","email","email_verified","family_name",'
    b'"given_name","is_app_installed","language","locale","name","nickname","organization_id",'
    b'"phone_number","phone_number_verified","photos","picture","preferred_username",'
    b'"profile","sub","updated_at","urls","user_id","user_type","zoneinfo"],'
    b'"code_challenge_methods_supported":["S256"],'
    b'"grant_types_supported":["authorization_code","refresh_token"]}'
)
LOGIN_OPENID = json.dumps(json.loads(LOGIN_OPENID_COMPACT), indent=2).encode()
TEST_OPENID = json.dumps(json.loads(TEST_OPENID_COMPACT), indent=2).encode()
# The sha256 of each served body, as Core's own live discovery recorded it.
CAPTURED = {
    PRODUCTION_RESOURCE: "sha256:ad0afeccd8470fa3398db281f2e6183a819b79279016b0e34bb96608da7e3ed7",
    SANDBOX_RESOURCE: "sha256:a95b0f4bef51fb4fdb5f58c1393e558f744af8f524767a9ea2907ebb552c66a3",
    LOGIN_OPENID: "sha256:38d3ba10c852bfb175a9fd9049dcac24c365c6a5f6c09899c265fd8a09ba8d84",
    TEST_OPENID: "sha256:86d9fa862be7662f6df84b0e1c50fc7978cf4d32c745f818f0d65c55a09af623",
}


def resource_evidence(resource, *, endpoint=None, challenge=None, source=None):
    """Core's evidence for Salesforce's live exchange: a 401 probe, then RFC 9728."""
    endpoint = endpoint or resource
    parts = urlsplit(resource)
    inserted = (
        "https://" + parts.netloc + "/.well-known/oauth-protected-resource" + parts.path.rstrip("/")
    )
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


def issuer_evidence(issuer, *, source=None):
    """Core's evidence for Salesforce's live exchange: RFC 8414 404, then OpenID Connect."""
    first = issuer + "/.well-known/oauth-authorization-server"
    source = source or issuer + "/.well-known/openid-configuration"
    reads = [] if source == first else [{"uri": first, "method": "GET", "status": 404}]
    return {
        "identifier": issuer,
        "initial_uri": first,
        "endpoint": READS,
        "attempts": [*reads, {"uri": source, "method": "GET", "status": 200}],
        "challenge": None,
    }


def envelope(document, *, connection_type=provider.CONNECTION_TYPE):
    return {
        "schema_id": OAuthPublicMetadataRequest.SCHEMA_ID,
        "schema_version": 1,
        "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
        "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
        "connection_type_id": connection_type,
        "connection_type_declaration_digest": provider.CONNECTION_TYPE_DIGEST,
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


def resource(path, issuer):
    """Salesforce's served protected-resource fields for another hosted server URL."""
    return changed(PRODUCTION_RESOURCE, resource=V1 + path, authorization_servers=[issuer])


def server(issuer):
    """The login OpenID configuration moved to another issuer, its endpoints kept in step."""
    oauth2 = issuer + "/services/oauth2/"
    return changed(
        LOGIN_OPENID,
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
            with self.assertRaisesRegex(ValueError, "^salesforce_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_salesforces_real_documents_pass_through_unchanged(self):
        for body, role, evidence in (
            (PRODUCTION_RESOURCE, "protected_resource", resource_evidence(READS)),
            (SANDBOX_RESOURCE, "protected_resource", resource_evidence(SANDBOX_READS)),
            (LOGIN_OPENID, "authorization_server", issuer_evidence(LOGIN)),
            (TEST_OPENID, "authorization_server", issuer_evidence(TEST)),
        ):
            with self.subTest(source=evidence["attempts"][-1]["uri"]):
                self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)

    def test_each_hosted_server_url_pairs_with_its_one_issuer(self):
        for path, issuer in (
            ("platform/sobject-reads", LOGIN),
            ("platform/sobject-mutations", LOGIN),
            ("platform/sobject-deletes", LOGIN),
            ("platform/sobject-all", LOGIN),
            ("data360", LOGIN),
            ("analytics/tableau-next", LOGIN),
            ("custom/Example_Server", LOGIN),
            ("sandbox/platform/sobject-reads", TEST),
            ("sandbox/platform/sobject-all", TEST),
            ("sandbox/custom/Example_Server", TEST),
            ("sandbox/data360", TEST),
            # Only the exact lowercase segment means sandbox; Salesforce's own
            # metadata for this case variant also names the production issuer.
            ("Sandbox/sobject-reads", LOGIN),
        ):
            with self.subTest(path=path):
                self.assert_admitted(
                    request(
                        resource(path, issuer), "protected_resource", resource_evidence(V1 + path)
                    )
                )
        rfc8414 = issuer_evidence(LOGIN, source=LOGIN + "/.well-known/oauth-authorization-server")
        self.assert_admitted(request(LOGIN_OPENID, "authorization_server", rfc8414))
        challenge = {"scopes": ["mcp_api"], "error": "invalid_token"}
        self.assert_admitted(
            request(
                PRODUCTION_RESOURCE,
                "protected_resource",
                resource_evidence(READS, challenge=challenge),
            )
        )

    def test_look_alike_foreign_and_my_domain_resources_are_refused(self):
        for url, issuer in (
            (
                "https://api.salesforce.com.evil.example/platform/mcp/v1/platform/sobject-reads",
                LOGIN,
            ),
            ("https://evilapi.salesforce.com/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://api.salesforce.com:8443/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://api.salesforce.com:443/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://API.salesforce.com/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("http://api.salesforce.com/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://acme.my.site.com/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://acme.my.salesforce.com/platform/mcp/v1/platform/sobject-reads", LOGIN),
            ("https://api.salesforce.com/platform/mcp/v2/platform/sobject-reads", LOGIN),
            ("https://api.salesforce.com/platform/mcp/v1", LOGIN),
            (READS + "/", LOGIN),
            (READS + "?prompt=select_account", LOGIN),
            (READS + "/extra", LOGIN),
            (V1 + "platform/sobject%2Dreads", LOGIN),
            (V1 + "platform/sobject.reads", LOGIN),
            (V1 + "platform/sobject~reads", LOGIN),
            (V1 + "platform/sobject:reads", LOGIN),
            (V1 + "platform/sobject@reads", LOGIN),
            (V1 + "platform/" + "a" * 129, LOGIN),
            (V1 + "platform/../custom/Any_Server", LOGIN),
            (V1 + "sandbox", TEST),
            (V1 + "sandbox/sandbox/sobject-reads", TEST),
            (V1 + "d/acme", LOGIN),
            (V1 + "d/acme/platform/sobject-reads", "https://acme.my.salesforce.com"),
            (V1 + "sandbox/d/acme", TEST),
        ):
            with self.subTest(resource=url):
                body = changed(PRODUCTION_RESOURCE, resource=url, authorization_servers=[issuer])
                self.assert_refused(body, "protected_resource", resource_evidence(url))

    def test_only_the_paired_salesforce_issuer_is_admitted(self):
        for url, servers in (
            (READS, [TEST]),
            (SANDBOX_READS, [LOGIN]),
            (READS, ["https://acme.my.salesforce.com"]),
            (READS, ["https://acme.my.site.com"]),
            (READS, ["https://acme.lightning.force.com"]),
            (READS, ["https://acme.my.salesforce-sites.com"]),
            (READS, ["https://login.salesforce.com.evil.example"]),
            (READS, ["https://LOGIN.salesforce.com"]),
            (READS, ["https://login.salesforce.com:443"]),
            (READS, ["https://login.salesforce.com/"]),
            (READS, [LOGIN, TEST]),
            (READS, [LOGIN, "https://evil.example"]),
            (READS, []),
        ):
            with self.subTest(resource=url, servers=servers):
                body = changed(PRODUCTION_RESOURCE, resource=url, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence(url))

    def test_every_request_names_mcp_api_and_nothing_beyond_the_pinned_scopes(self):
        for body, challenge in (
            (changed(PRODUCTION_RESOURCE, scopes_supported=[]), None),
            (without(PRODUCTION_RESOURCE, "scopes_supported"), None),
            (changed(PRODUCTION_RESOURCE, scopes_supported=["refresh_token"]), None),
            (
                changed(PRODUCTION_RESOURCE, scopes_supported=["mcp_api", "refresh_token", "api"]),
                None,
            ),
            (changed(PRODUCTION_RESOURCE, scopes_supported=["mcp_api", "full"]), None),
            (
                PRODUCTION_RESOURCE,
                {"scopes": ["api", "full", "refresh_token"], "error": "invalid_token"},
            ),
            (PRODUCTION_RESOURCE, {"scopes": ["mcp_api", "api"], "error": "insufficient_scope"}),
            (PRODUCTION_RESOURCE, {"scopes": ["refresh_token"]}),
            (PRODUCTION_RESOURCE, {"scopes": []}),
        ):
            with self.subTest(body=body[-60:], challenge=challenge):
                self.assert_refused(
                    body, "protected_resource", resource_evidence(READS, challenge=challenge)
                )

    def test_one_connection_is_exactly_one_hosted_server(self):
        for ancestor, endpoint, issuer in (
            ("platform", "platform/sobject-deletes", LOGIN),
            ("custom", "custom/Any_Server", LOGIN),
            ("sandbox/platform", "sandbox/platform/sobject-all", TEST),
        ):
            with self.subTest(ancestor=ancestor):
                evidence = resource_evidence(V1 + ancestor, endpoint=V1 + endpoint)
                self.assert_refused(resource(ancestor, issuer), "protected_resource", evidence)
        # The origin's root document is not this server's own RFC 9728 document.
        root = "https://api.salesforce.com/.well-known/oauth-protected-resource"
        self.assert_refused(
            PRODUCTION_RESOURCE, "protected_resource", resource_evidence(READS, source=root)
        )
        # Without discovery evidence the endpoint cannot be compared.
        document = OAuthPublicMetadataDocument.from_bytes(
            PRODUCTION_RESOURCE,
            metadata_role="protected_resource",
            source_uri=resource_evidence(READS)["initial_uri"],
        )
        with self.assertRaises(ValueError):
            provider.normalize_oauth_public_metadata(
                OAuthPublicMetadataRequest(envelope(document.payload))
            )

    def test_only_salesforces_login_issuers_and_their_exact_endpoints_are_admitted(self):
        oauth2 = LOGIN + "/services/oauth2/"
        for body in (
            server("https://login.salesforce.com.evil.example"),
            server("https://evillogin.salesforce.com"),
            server("https://acme.my.site.com"),
            server("https://acme.my.salesforce.com"),
            server("https://acme.lightning.force.com"),
            server("https://api.salesforce.com"),
            server("https://LOGIN.salesforce.com"),
            server("https://login.salesforce.com:443"),
            server("https://login.salesforce.com:8443"),
            server("https://login.salesforce.com/"),
            server("http://login.salesforce.com"),
            changed(LOGIN_OPENID, token_endpoint="https://evil.example/services/oauth2/token"),
            changed(LOGIN_OPENID, token_endpoint=TEST + "/services/oauth2/token"),
            changed(LOGIN_OPENID, token_endpoint=LOGIN + ":8443/services/oauth2/token"),
            changed(LOGIN_OPENID, token_endpoint=oauth2 + "token?x=1"),
            changed(LOGIN_OPENID, authorization_endpoint="https://evil.example/oauth2/authorize"),
            changed(
                LOGIN_OPENID, authorization_endpoint=oauth2 + "authorize?prompt=select_account"
            ),
            changed(LOGIN_OPENID, authorization_endpoint=oauth2 + "authorize/"),
            changed(LOGIN_OPENID, registration_endpoint="https://evil.example/register"),
            changed(TEST_OPENID, issuer=LOGIN),
        ):
            issuer = json.loads(body)["issuer"]
            with self.subTest(body=body[:120]):
                self.assert_refused(body, "authorization_server", issuer_evidence(issuer))
        elsewhere = issuer_evidence(LOGIN, source=LOGIN + "/.well-known/openid-configuration/x")
        self.assert_refused(LOGIN_OPENID, "authorization_server", elsewhere)

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        for connection_type in (
            "ai.branespace.integration.mcp.oauth",
            "ai.branespace.integration.hubspot.mcp",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        PRODUCTION_RESOURCE,
                        "protected_resource",
                        resource_evidence(READS),
                        connection_type=connection_type,
                    )
                )
        sent = thawed(request(LOGIN_OPENID, "authorization_server", issuer_evidence(LOGIN)).payload)
        for role in ("client", "resource_server", "Authorization_Server", ""):
            with (
                self.subTest(role=role),
                self.assertRaisesRegex(ValueError, "^salesforce_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    unvalidated(replaced(sent, ("document", "metadata_role"), role))
                )
        for invalid in (None, {}, object()):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "mcp_api", b"mcp_api", [], [0], [None], [["mcp_api"]], {})
        junk += (["mcp_api", ["mcp_api"]], ["mcp_api", {}], {"mcp_api": True}, object())
        challenge = {"scopes": ["mcp_api"], "error": "invalid_token"}
        evidence = resource_evidence(READS, challenge=challenge)
        resources = thawed(request(PRODUCTION_RESOURCE, "protected_resource", evidence).payload)
        servers = thawed(
            request(LOGIN_OPENID, "authorization_server", issuer_evidence(LOGIN)).payload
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
                    (*public, "scopes_supported"),
                    (*discovery, "endpoint"),
                    (*discovery, "challenge"),
                    (*discovery, "challenge", "scopes"),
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
                # An absent or empty challenge is legitimate evidence, not junk.
                values = [v for v in junk if path[-1:] != ("challenge",) or v not in (None, {})]
                for value in values:
                    with (
                        self.subTest(path=path, value=repr(value)[:30]),
                        self.assertRaises(ValueError),
                    ):
                        provider.normalize_oauth_public_metadata(
                            unvalidated(replaced(base, path, value))
                        )

    def test_the_adapter_names_the_exact_declared_connection_type(self):
        manifest = PluginManifest.from_mapping(
            json.loads(Path(__file__).with_name("plugin.json").read_text())
        )
        [connection_type] = manifest.connection_types
        self.assertEqual(connection_type.id, provider.CONNECTION_TYPE)
        self.assertEqual(connection_type_digest(connection_type), provider.CONNECTION_TYPE_DIGEST)
        adapter = provider.oauth_metadata_adapter()
        self.assertIs(type(adapter), OAuthPublicMetadataAdapter)
        self.assertEqual(adapter.payload["connection_type_id"], provider.CONNECTION_TYPE)
        self.assertEqual(adapter.payload["adapter_plugin_id"], provider.PLUGIN_ID)
        self.assertEqual(
            adapter.payload["adapter_id"],
            "ai.branespace.integration.salesforce.oauth.public_metadata",
        )


if __name__ == "__main__":
    unittest.main()
