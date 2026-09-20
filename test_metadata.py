import json
import unittest

import branespace_oauth_connections as provider

from branespace.plugin_api.contracts.connection_authorization_oauth_v1 import (
    OAUTH_AUTHORIZATION_PROFILE_ID,
    STANDARD_OAUTH_AUTHORIZATION_PROFILE,
    OAuthPublicMetadataDocument,
    OAuthPublicMetadataRequest,
    OAuthPublicMetadataResult,
)


class PublicMetadataTests(unittest.TestCase):
    def test_normalization_preserves_the_complete_public_document(self):
        document = OAuthPublicMetadataDocument.from_bytes(
            json.dumps(
                {
                    "resource": "https://resource.example/workspace",
                    "authorization_servers": ["https://issuer.example/tenant"],
                }
            ).encode(),
            metadata_role="protected_resource",
            source_uri="https://resource.example/.well-known/oauth-protected-resource/workspace",
        )
        sent = OAuthPublicMetadataRequest(
            {
                "schema_id": OAuthPublicMetadataRequest.SCHEMA_ID,
                "schema_version": 1,
                "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
                "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
                "connection_type_id": "ai.branespace.integration.mcp.oauth",
                "connection_type_declaration_digest": "sha256:" + "2" * 64,
                "document": document.payload,
            }
        )
        result = provider.normalize_public_metadata(sent)
        self.assertIs(type(result), OAuthPublicMetadataResult)
        self.assertEqual(result.payload, dict(sent.payload, schema_id=result.SCHEMA_ID))

    def test_normalization_rejects_untyped_input(self):
        for invalid in (None, {}, object()):
            with (
                self.subTest(value=type(invalid)),
                self.assertRaises(provider.OAuthMetadataUnavailable),
            ):
                provider.normalize_public_metadata(invalid)
