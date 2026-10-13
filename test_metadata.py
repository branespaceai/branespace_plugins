"""HubSpot-only metadata normalization over HubSpot's real public documents."""

import json
import unittest
from pathlib import Path

import hubspot_mcp as provider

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

# Captured from https://mcp.hubspot.com/.well-known/ on 28 September 2026.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.hubspot.com","authorization_servers":["https://mcp.hubspot.com"],'
    b'"scopes_supported":[],"resource_documentation":"https://developers.hubspot.com/mcp"}'
)
AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.hubspot.com","authorization_endpoint":'
    b'"https://mcp.hubspot.com/oauth/authorize/user","token_endpoint":'
    b'"https://mcp.hubspot.com/oauth/v3/token","scopes_supported":[],'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token","client_credentials"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_post"],"service_documentation":'
    b'"https://developers.hubspot.com/docs/guides/apps/authentication/oauth-quickstart-guide",'
    b'"introspection_endpoint":"https://mcp.hubspot.com/oauth/v3/token/introspect",'
    b'"introspection_endpoint_auth_methods_supported":["client_secret_post"],'
    b'"introspection_endpoint_token_types_supported":["access_token","refresh_token",'
    b'"client_credentials"],"code_challenge_methods_supported":["S256"]}'
)
WELL_KNOWN = "https://mcp.hubspot.com/.well-known/"


def request(body, role, *, source=None, connection_type=provider.CONNECTION_TYPE):
    uri = source or WELL_KNOWN + (
        "oauth-protected-resource" if role == "protected_resource" else "oauth-authorization-server"
    )
    document = OAuthPublicMetadataDocument.from_bytes(body, metadata_role=role, source_uri=uri)
    return OAuthPublicMetadataRequest(
        {
            "schema_id": OAuthPublicMetadataRequest.SCHEMA_ID,
            "schema_version": 1,
            "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
            "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
            "connection_type_id": connection_type,
            "connection_type_declaration_digest": provider.CONNECTION_TYPE_DIGEST,
            "document": document.payload,
        }
    )


def changed(body, **fields):
    value = json.loads(body)
    value.update(fields)
    return json.dumps(value).encode()


class MetadataTests(unittest.TestCase):
    def test_hubspots_real_documents_pass_through_unchanged(self):
        for body, role in (
            (PROTECTED_RESOURCE, "protected_resource"),
            (AUTHORIZATION_SERVER, "authorization_server"),
        ):
            with self.subTest(role=role):
                sent = request(body, role)
                result = provider.normalize_oauth_public_metadata(sent)
                self.assertIs(type(result), OAuthPublicMetadataResult)
                self.assertEqual(result.payload, dict(sent.payload, schema_id=result.SCHEMA_ID))

    def test_any_other_server_is_refused(self):
        cases = (
            (changed(PROTECTED_RESOURCE, resource="https://evil.example"), "protected_resource"),
            (
                changed(PROTECTED_RESOURCE, authorization_servers=["https://evil.example"]),
                "protected_resource",
            ),
            (
                changed(
                    PROTECTED_RESOURCE,
                    authorization_servers=["https://mcp.hubspot.com", "https://evil.example"],
                ),
                "protected_resource",
            ),
            (changed(AUTHORIZATION_SERVER, issuer="https://evil.example"), "authorization_server"),
            (
                changed(AUTHORIZATION_SERVER, token_endpoint="https://evil.example/token"),
                "authorization_server",
            ),
            (
                changed(
                    AUTHORIZATION_SERVER,
                    authorization_endpoint="https://mcp.hubspot.com.evil.example/authorize",
                ),
                "authorization_server",
            ),
        )
        for body, role in cases:
            with self.subTest(body=body[:70]), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(request(body, role))

    def test_other_connection_types_and_untyped_input_are_refused(self):
        with self.assertRaises(ValueError):
            provider.normalize_oauth_public_metadata(
                request(
                    PROTECTED_RESOURCE,
                    "protected_resource",
                    connection_type="ai.branespace.integration.mcp.oauth",
                )
            )
        for invalid in (None, {}, object()):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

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


if __name__ == "__main__":
    unittest.main()
