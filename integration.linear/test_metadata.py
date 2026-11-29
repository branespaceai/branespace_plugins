"""Linear-only metadata normalization over Linear's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path

import linear_mcp as provider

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

LINEAR = "https://mcp.linear.app"
ENDPOINT = LINEAR + "/mcp"
WELL_KNOWN = LINEAR + "/.well-known/"
RESOURCE_METADATA = WELL_KNOWN + "oauth-protected-resource/mcp"
SERVER_METADATA = WELL_KNOWN + "oauth-authorization-server"
CALLBACK = "http://127.0.0.1:8765/api/v1/oauth/callback"

# Captured without credentials from https://mcp.linear.app/.well-known/ on
# 27 November 2026. These are the exact served bytes.
RESOURCE_DOCUMENT = (
    b'{"resource":"https://mcp.linear.app/mcp","authorization_servers":["https://mcp.linear.app"],'
    b'"scopes_supported":["read","write"],"bearer_methods_supported":["header"]}'
)
SERVER_DOCUMENT = (
    b'{"issuer":"https://mcp.linear.app",'
    b'"authorization_endpoint":"https://mcp.linear.app/authorize",'
    b'"token_endpoint":"https://mcp.linear.app/token",'
    b'"registration_endpoint":"https://mcp.linear.app/register","scopes_supported":["read","write",'
    b'"openid","email"],"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token",'
    b'"urn:ietf:params:oauth:grant-type:jwt-bearer"],'
    b'"authorization_grant_profiles_supported":["urn:ietf:params:oauth:grant-profile:id-jag"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post","none"],'
    b'"revocation_endpoint":"https://mcp.linear.app/token",'
    b'"code_challenge_methods_supported":["S256"],'
    b'"authorization_response_iss_parameter_supported":true,'
    b'"client_id_metadata_document_supported":true,"resource":"https://mcp.linear.app/mcp",'
    b'"resource_metadata":"https://mcp.linear.app/.well-known/oauth-protected-resource/mcp"}'
)
# Linear's two other protected-resource documents, both outside this version:
# the origin root and the read-only server.
ROOT_RESOURCE_DOCUMENT = (
    b'{"resource":"https://mcp.linear.app","authorization_servers":["https://mcp.linear.app"],'
    b'"scopes_supported":["read","write"],"bearer_methods_supported":["header"]}'
)
READ_ONLY_RESOURCE_DOCUMENT = (
    b'{"resource":"https://mcp.linear.app/mcp/readonly",'
    b'"authorization_servers":["https://mcp.linear.app"],"scopes_supported":["read"],'
    b'"bearer_methods_supported":["header"]}'
)
CAPTURED = {
    RESOURCE_DOCUMENT: "sha256:e3325bb8652b7855922bbe682f1ecc4a34f97dbc60895d078c188833d8e3c97a",
    SERVER_DOCUMENT: "sha256:b0697cab11526537eeb260afcf48ada801c15c0c2cd9c736edf03e5e25d0272b",
    ROOT_RESOURCE_DOCUMENT: (
        "sha256:24bb789f823e2e488ca7e07205fe734198d689840f142abff29e63155372c882"
    ),
    READ_ONLY_RESOURCE_DOCUMENT: (
        "sha256:0884032196f23a8e945cdac6c9b3493d8a7cb39dcd6b3e4cd2611176a638d0f0"
    ),
}


def resource_evidence(endpoint=ENDPOINT, *, challenge=None, root=False):
    """Core's discovery evidence shape: an unauthenticated POST, then RFC 9728 reads.

    Linear's own 401 challenge was not captured; these follow Core's validation rules.
    A challenge's resource_metadata replaces the RFC 9728 candidates, as in Core.
    """
    inserted = WELL_KNOWN + "oauth-protected-resource" + endpoint[len(LINEAR) :].rstrip("/")
    named = (challenge or {}).get("resource_metadata")
    reads = [{"uri": named or inserted, "method": "GET", "status": 200}]
    if root:
        reads = [
            dict(reads[0], status=404),
            {"uri": WELL_KNOWN + "oauth-protected-resource", "method": "GET", "status": 200},
        ]
    return {
        "identifier": endpoint,
        "initial_uri": inserted,
        "endpoint": endpoint,
        "attempts": [{"uri": endpoint, "method": "POST", "status": 401}, *reads],
        "challenge": challenge,
    }


def issuer_evidence():
    """Core's discovery evidence shape for an RFC 8414 document found at the first read."""
    return {
        "identifier": LINEAR,
        "initial_uri": SERVER_METADATA,
        "endpoint": ENDPOINT,
        "attempts": [{"uri": SERVER_METADATA, "method": "GET", "status": 200}],
        "challenge": None,
    }


def source_for(role):
    return RESOURCE_METADATA if role == "protected_resource" else SERVER_METADATA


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


def request(body, role, evidence=None, **values):
    """A request exactly as Core builds it, through Core's own parsing and validation."""
    source = source_for(role) if evidence is None else evidence["attempts"][-1]["uri"]
    document = OAuthPublicMetadataDocument.from_bytes(
        body, metadata_role=role, source_uri=source, discovery=evidence
    )
    return OAuthPublicMetadataRequest(envelope(document.payload, **values))


def unvalidated(payload):
    """A request that skips Core's validation, as if Core's parser had let the value through."""
    value = object.__new__(OAuthPublicMetadataRequest)
    object.__setattr__(value, "payload", payload)
    return value


def raw(body, role, evidence=None):
    """The same document fields without Core's parsing, filtering or freezing."""
    document = {
        "metadata_role": role,
        "source_uri": source_for(role) if evidence is None else evidence["attempts"][-1]["uri"],
        "source_document_digest": "sha256:" + hashlib.sha256(body).hexdigest(),
        "public_document": json.loads(body),
    }
    if evidence is not None:
        document["discovery"] = evidence
    return unvalidated(envelope(document))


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

    def assert_refused(self, body, role, evidence=None):
        """The adapter itself refuses, through Core's types when Core admits the bytes, and
        without them, so Core's own result validation cannot mask an adapter admission."""
        sent = [raw(body, role, evidence)]
        with contextlib.suppress(ValueError):  # Core's own parser may refuse the bytes first.
            sent.append(request(body, role, evidence))
        for value in sent:
            with self.assertRaisesRegex(ValueError, "^linear_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_linears_real_documents_pass_through_unchanged(self):
        challenge = {"resource_metadata": RESOURCE_METADATA, "error": "invalid_token"}
        for body, role, evidence in (
            (RESOURCE_DOCUMENT, "protected_resource", resource_evidence()),
            (RESOURCE_DOCUMENT, "protected_resource", resource_evidence(challenge=challenge)),
            (SERVER_DOCUMENT, "authorization_server", None),
            (SERVER_DOCUMENT, "authorization_server", issuer_evidence()),
        ):
            with self.subTest(role=role, evidence=evidence):
                self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)

    def test_linears_endpoints_may_move_within_its_own_origin(self):
        for body in (
            without(SERVER_DOCUMENT, "registration_endpoint"),
            changed(
                SERVER_DOCUMENT,
                authorization_endpoint=LINEAR + "/oauth/authorize",
                token_endpoint=LINEAR + "/oauth/token",
                registration_endpoint=LINEAR + "/oauth/register",
            ),
        ):
            with self.subTest(body=body[-90:]):
                self.assert_admitted(request(body, "authorization_server"))

    def test_one_connection_is_exactly_linears_mcp_endpoint(self):
        named = {"resource_metadata": RESOURCE_METADATA, "error": "invalid_token"}
        root_uri = WELL_KNOWN + "oauth-protected-resource"
        for evidence in (
            # Core itself admits Linear's /mcp document for these endpoints: through a
            # challenge naming it, or a trailing slash the RFC 9728 candidate drops.
            resource_evidence(ENDPOINT + "/readonly", challenge=named),
            resource_evidence(ENDPOINT + "/"),
            resource_evidence(ENDPOINT + "/anything", challenge=named),
            # The /mcp document read from another URI that a challenge could name.
            resource_evidence(challenge={"resource_metadata": root_uri}),
            # No discovery evidence; Core's sign-in always attaches it.
            None,
        ):
            with self.subTest(evidence=evidence):
                sent = request(RESOURCE_DOCUMENT, "protected_resource", evidence)
                with self.assertRaisesRegex(ValueError, "^linear_oauth_metadata_unexpected$"):
                    provider.normalize_oauth_public_metadata(sent)
                self.assert_refused(RESOURCE_DOCUMENT, "protected_resource", evidence)
        # Core refuses the /mcp document for /sse first; the adapter refuses it as well.
        self.assert_refused(
            RESOURCE_DOCUMENT,
            "protected_resource",
            resource_evidence(LINEAR + "/sse", challenge=named),
        )

    def test_only_linears_mcp_resource_is_admitted(self):
        for body in (ROOT_RESOURCE_DOCUMENT, READ_ONLY_RESOURCE_DOCUMENT):
            self.assertEqual("sha256:" + hashlib.sha256(body).hexdigest(), CAPTURED[body])
        # Linear's own origin-root and read-only documents are outside this version.
        self.assert_refused(
            ROOT_RESOURCE_DOCUMENT, "protected_resource", resource_evidence(root=True)
        )
        self.assert_refused(
            READ_ONLY_RESOURCE_DOCUMENT,
            "protected_resource",
            resource_evidence(ENDPOINT + "/readonly"),
        )
        for url in (
            "https://evil.example/mcp",
            "https://mcp.linear.app.evil.example/mcp",
            "https://evilmcp.linear.app/mcp",
            "https://linear.app/mcp",
            "https://api.linear.app/mcp",
            "https://MCP.linear.app/mcp",
            "https://mcp.linear.app:443/mcp",
            "https://mcp.linear.app:8443/mcp",
            "http://mcp.linear.app/mcp",
            LINEAR,
            LINEAR + "/",
            ENDPOINT + "/",
            ENDPOINT + "/readonly",
            ENDPOINT + "/extra",
            LINEAR + "/MCP",
            LINEAR + "/sse",
        ):
            with self.subTest(resource=url):
                self.assert_refused(
                    changed(RESOURCE_DOCUMENT, resource=url),
                    "protected_resource",
                    resource_evidence(),
                )

    def test_only_linears_issuer_may_be_named(self):
        for servers in (
            ["https://evil.example"],
            [LINEAR, "https://evil.example"],
            ["https://evil.example", LINEAR],
            [LINEAR, LINEAR],
            ["https://mcp.linear.app.evil.example"],
            ["https://linear.app"],
            ["https://api.linear.app"],
            [LINEAR + "/"],
            ["https://MCP.linear.app"],
            ["https://mcp.linear.app:443"],
            [],
        ):
            with self.subTest(servers=servers):
                self.assert_refused(
                    changed(RESOURCE_DOCUMENT, authorization_servers=servers),
                    "protected_resource",
                    resource_evidence(),
                )

    def test_only_linears_issuer_and_its_own_endpoints_are_admitted(self):
        evil, look_alike = "https://evil.example", "https://mcp.linear.app.evil.example"
        for body in (
            changed(SERVER_DOCUMENT, issuer=evil),
            changed(SERVER_DOCUMENT, issuer=look_alike),
            changed(SERVER_DOCUMENT, issuer="https://linear.app"),
            changed(SERVER_DOCUMENT, issuer=LINEAR + "/"),
            changed(SERVER_DOCUMENT, issuer="https://MCP.linear.app"),
            changed(SERVER_DOCUMENT, issuer="https://mcp.linear.app:443"),
            changed(SERVER_DOCUMENT, issuer="http://mcp.linear.app"),
            changed(SERVER_DOCUMENT, authorization_endpoint=evil + "/authorize"),
            changed(SERVER_DOCUMENT, authorization_endpoint=look_alike + "/authorize"),
            changed(SERVER_DOCUMENT, authorization_endpoint="https://linear.app/oauth/authorize"),
            changed(
                SERVER_DOCUMENT, authorization_endpoint="https://mcp.linear.app:8443/authorize"
            ),
            changed(SERVER_DOCUMENT, authorization_endpoint="http://mcp.linear.app/authorize"),
            changed(SERVER_DOCUMENT, authorization_endpoint=LINEAR),
            changed(SERVER_DOCUMENT, token_endpoint=evil + "/token"),
            changed(SERVER_DOCUMENT, token_endpoint=look_alike + "/token"),
            changed(SERVER_DOCUMENT, token_endpoint="https://api.linear.app/oauth/token"),
            changed(SERVER_DOCUMENT, registration_endpoint=evil + "/register"),
            changed(SERVER_DOCUMENT, registration_endpoint=look_alike + "/register"),
            changed(SERVER_DOCUMENT, registration_endpoint="https://mcp.linear.app:8443/register"),
            changed(SERVER_DOCUMENT, registration_endpoint="http://mcp.linear.app/register"),
        ):
            with self.subTest(body=body[:160]):
                self.assert_refused(body, "authorization_server")

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        for connection_type in (
            "ai.branespace.integration.linear.mcp",
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
            "ai.branespace.integration.hubspot.mcp",
            "ai.branespace.integration.linear",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        RESOURCE_DOCUMENT,
                        "protected_resource",
                        resource_evidence(),
                        connection_type=connection_type,
                    )
                )
        sent = thawed(request(SERVER_DOCUMENT, "authorization_server").payload)
        for role in ("client", "resource_server", "Authorization_Server", "", None):
            with (
                self.subTest(role=role),
                self.assertRaisesRegex(ValueError, "^linear_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    unvalidated(replaced(sent, ("document", "metadata_role"), role))
                )
        for invalid in (None, {}, object(), sent):
            with (
                self.subTest(value=type(invalid)),
                self.assertRaisesRegex(ValueError, "^linear_oauth_metadata_request_invalid$"),
            ):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", b"https://mcp.linear.app", [], [None], [[LINEAR]], {}, object())
        resources = thawed(
            request(RESOURCE_DOCUMENT, "protected_resource", resource_evidence()).payload
        )
        servers = thawed(
            request(SERVER_DOCUMENT, "authorization_server", issuer_evidence()).payload
        )
        document = ("document",)
        public = (*document, "public_document")
        for base, paths in (
            (
                resources,
                (
                    (),
                    ("connection_type_id",),
                    document,
                    (*document, "metadata_role"),
                    (*document, "source_uri"),
                    (*document, "discovery"),
                    (*document, "discovery", "endpoint"),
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

    def test_core_can_register_a_public_native_client_with_linear(self):
        """Core's own public-client setup parsing of Linear's real documents; no I/O.

        Linear passes Core's PKCE S256 and public-client checks, advertises dynamic
        registration, and names read and write. It also advertises Client ID
        Metadata Documents, which the Shell prefers unless the client is customized.
        """
        resource = parse_client_setup_result(
            role="protected_resource",
            source_uri=RESOURCE_METADATA,
            status=200,
            body=RESOURCE_DOCUMENT,
            endpoint=ENDPOINT,
            callback_uri=CALLBACK,
        )
        server = parse_client_setup_result(
            role="authorization_server",
            source_uri=SERVER_METADATA,
            status=200,
            body=SERVER_DOCUMENT,
            endpoint=ENDPOINT,
            callback_uri=CALLBACK,
            metadata=resource,
        )
        self.assertEqual(server["issuer"], LINEAR)
        self.assertEqual(server["resource"], ENDPOINT)
        self.assertEqual(server["registration_endpoint"], LINEAR + "/register")
        self.assertEqual(list(server["scopes"]), ["read", "write"])
        self.assertIs(server["client_metadata_document_supported"], True)
        self.assertIs(server["supports_refresh"], True)
        self.assertIs(server["offline_access_supported"], False)
        # Exactly what the reviewed registration sends to Linear: public metadata only.
        sent = {
            "client_name": "Branespace",
            "application_type": "native",
            "redirect_uris": [CALLBACK],
            "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
        }
        for scopes, expected in (((), sent), (("read", "write"), dict(sent, scope="read write"))):
            with self.subTest(scopes=scopes):
                self.assertEqual(json.loads(encode_client_registration(CALLBACK, scopes)), expected)

    def test_core_refuses_a_registration_response_beyond_its_request(self):
        """Core's own registration-response rules, applied after the POST; synthetic responses.

        With permissions chosen on Linear's page Core requests no scope, so an echoed
        scope is refused; whether Linear echoes one is not known.
        """
        client = {"client_id": "example-public-client-id"}
        for scopes, response, refusal in (
            ([], client, None),
            (["read", "write"], dict(client, scope="read write"), None),
            ([], dict(client, scope="read write"), "client_setup_registration_scope_mismatch"),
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
        ):
            with self.subTest(scopes=scopes, response=sorted(response)):

                def parse(scopes=scopes, response=response):
                    return parse_client_setup_result(
                        role="registration",
                        source_uri=LINEAR + "/register",
                        status=201,
                        body=json.dumps(response).encode(),
                        endpoint=ENDPOINT,
                        callback_uri=CALLBACK,
                        metadata={"scopes": scopes, "supports_refresh": True},
                    )

                if refusal is None:
                    self.assertEqual(parse()["client_id"], client["client_id"])
                else:
                    with self.assertRaisesRegex(ValueError, "^" + refusal + "$"):
                        parse()

    def test_the_adapter_binds_the_generic_mcp_oauth_type_and_declares_none(self):
        manifest = PluginManifest.from_mapping(
            json.loads(Path(__file__).with_name("plugin.json").read_text())
        )
        self.assertEqual(tuple(manifest.connection_types), ())
        adapter = provider.oauth_metadata_adapter()
        self.assertIs(type(adapter), OAuthPublicMetadataAdapter)
        for name, expected in (
            ("adapter_id", "ai.branespace.integration.linear.oauth.public_metadata"),
            ("adapter_plugin_id", "ai.branespace.integration.linear"),
            ("connection_type_owner_plugin_id", "ai.branespace.integration.mcp"),
            ("connection_type_id", "ai.branespace.integration.mcp.oauth"),
            ("connection_type_declaration_digest", provider.CONNECTION_TYPE_DIGEST),
        ):
            with self.subTest(field=name):
                self.assertEqual(adapter.payload[name], expected)

    def test_the_generic_mcp_oauth_declaration_digest_is_current(self):
        """Recompute the pinned digest from MCP Connections' manifest with Core's own code."""
        owner = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"
        if not owner.is_file():
            self.skipTest("integration.mcp is not beside this plugin")
        manifest = PluginManifest.from_mapping(json.loads(owner.read_text()))
        self.assertEqual(manifest.id, provider.CONNECTION_TYPE_OWNER)
        [declared] = [
            item for item in manifest.connection_types if item.id == provider.CONNECTION_TYPE
        ]
        self.assertEqual(connection_type_digest(declared), provider.CONNECTION_TYPE_DIGEST)


if __name__ == "__main__":
    unittest.main()
