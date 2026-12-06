"""Webflow-only metadata normalization over Webflow's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import webflow_mcp as provider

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

GENERIC_OAUTH = "ai.branespace.integration.mcp.oauth"
# Core's digest of that declaration in MCP Connections 0.1.0, written out independently.
GENERIC_OAUTH_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
MCP_CONNECTIONS = Path(__file__).resolve().parent.parent / "integration.mcp" / "plugin.json"
CALLBACK = "http://127.0.0.1:8765/api/v1/oauth/callback"
RESOURCE = "https://mcp.webflow.com/mcp"
ISSUER = "https://mcp.webflow.com"
OAUTH = ISSUER + "/oauth/"
RESOURCE_METADATA = ISSUER + "/.well-known/oauth-protected-resource/mcp"
ISSUER_METADATA = ISSUER + "/.well-known/oauth-authorization-server"
EU_RESOURCE = "https://mcp.eu.webflow.com/mcp"
EU_ISSUER = "https://mcp.eu.webflow.com"
BETA_RESOURCE = ISSUER + "/beta/mcp"

# Captured without credentials from mcp.webflow.com on 5 December 2026, by
# unauthenticated GETs of the two documents Core reads. These are the exact
# served bytes, with no final newline. Neither names a scope, and the issuer
# does not accept client metadata documents.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.webflow.com/mcp",'
    b'"authorization_servers":["https://mcp.webflow.com"],"bearer_methods_supported":["header"]}'
)
AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.webflow.com",'
    b'"authorization_endpoint":"https://mcp.webflow.com/oauth/authorize",'
    b'"token_endpoint":"https://mcp.webflow.com/oauth/token",'
    b'"registration_endpoint":"https://mcp.webflow.com/oauth/register",'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post","none"],'
    b'"revocation_endpoint":"https://mcp.webflow.com/oauth/token",'
    b'"code_challenge_methods_supported":["plain","S256"],'
    b'"client_id_metadata_document_supported":false}'
)
# Webflow's EU server's two documents, captured the same way on the same day. This
# plugin refuses them.
EU_PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.eu.webflow.com/mcp",'
    b'"authorization_servers":["https://mcp.eu.webflow.com"],'
    b'"bearer_methods_supported":["header"]}'
)
EU_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.eu.webflow.com",'
    b'"authorization_endpoint":"https://mcp.eu.webflow.com/oauth/authorize",'
    b'"token_endpoint":"https://mcp.eu.webflow.com/oauth/token",'
    b'"registration_endpoint":"https://mcp.eu.webflow.com/oauth/register",'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post","none"],'
    b'"revocation_endpoint":"https://mcp.eu.webflow.com/oauth/token",'
    b'"code_challenge_methods_supported":["plain","S256"],'
    b'"client_id_metadata_document_supported":false}'
)
# The sha256 of each served body, as captured.
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:aa3ec75f6b7ec6f7076822c84141b273ac3fe7a17f6e06d5c7648d7714f13c26",
    AUTHORIZATION_SERVER: "sha256:2dc1f7845f3ba3c784724e4fef4144dddbd0f01008dd522cdf7ebf99cad53dcd",
    EU_PROTECTED_RESOURCE: "sha256:9ab904f1a53b2cd0ed725a3a7cf25c70239550ae19b1ffa2d1e8ab145af0c36e",
    EU_AUTHORIZATION_SERVER: "sha256:707b6ceaff0247929633d5e434a545306919395c9092d7e21b17b327ab91377e",
}
# Webflow's 401 challenge on 5 December 2026, to an unauthenticated POST of an initialize
# request; Core's probe posts tools/list instead. It names no scope. The body is not used.
CHALLENGE = (
    'Bearer realm="OAuth", resource_metadata="' + RESOURCE_METADATA + '", '
    'error="invalid_token", error_description="Missing or invalid access token"'
)
RESOURCE_ANSWERS = {
    ("POST", RESOURCE): (401, b"", CHALLENGE),
    ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
}
ISSUER_ANSWERS = {("GET", ISSUER_METADATA): (200, AUTHORIZATION_SERVER, None)}
# Exactly what Core's reviewed registration sends to Webflow when permissions are chosen
# on Webflow's page: public metadata only, no scope.
REGISTRATION = {
    "client_name": "Branespace",
    "application_type": "native",
    "redirect_uris": [CALLBACK],
    "token_endpoint_auth_method": "none",
    "grant_types": ["authorization_code", "refresh_token"],
    "response_types": ["code"],
}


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
    """Webflow's issuer document moved to another issuer, its endpoints kept in step."""
    oauth = issuer + "/oauth/"
    return changed(
        AUTHORIZATION_SERVER,
        issuer=issuer,
        authorization_endpoint=oauth + "authorize",
        token_endpoint=oauth + "token",
        registration_endpoint=oauth + "register",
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
            with self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_webflows_real_exchange_passes_through_core_discovery_unchanged(self):
        for role, identifier, answers, expected in (
            (
                "protected_resource",
                RESOURCE,
                RESOURCE_ANSWERS,
                [("POST", RESOURCE), ("GET", RESOURCE_METADATA)],
            ),
            ("authorization_server", ISSUER, ISSUER_ANSWERS, [("GET", ISSUER_METADATA)]),
        ):
            with self.subTest(role=role):
                status, body, evidence, asked = core_discovery(role, identifier, answers)
                self.assertEqual((status, asked), (200, expected))
                self.assertEqual(digest(body), CAPTURED[body])
                sent = request(body, role, evidence)
                self.assertEqual(sent.payload["document"]["source_document_digest"], CAPTURED[body])
                self.assert_admitted(sent)
                # Without discovery evidence only the issuer's document is admitted.
                document = OAuthPublicMetadataDocument.from_bytes(
                    body, metadata_role=role, source_uri=asked[-1][1]
                )
                bare = OAuthPublicMetadataRequest(envelope(document.payload))
                if role == "protected_resource":
                    with self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"):
                        provider.normalize_oauth_public_metadata(bare)
                else:
                    self.assert_admitted(bare)
        _, _, evidence, _ = core_discovery("protected_resource", RESOURCE, RESOURCE_ANSWERS)
        self.assertEqual(
            thawed(evidence["challenge"]),
            {"resource_metadata": RESOURCE_METADATA, "error": "invalid_token"},
        )

    def test_core_client_setup_offers_only_native_registration_and_names_no_scope(self):
        _, _, evidence, _ = core_discovery("protected_resource", RESOURCE, RESOURCE_ANSWERS)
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
        # The adapter admits the document client setup read, with its discovery evidence.
        self.assert_admitted(OAuthPublicMetadataRequest(envelope(resource["discovery_document"])))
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
        self.assertEqual(server["authorization_endpoint"], OAUTH + "authorize")
        self.assertEqual(server["token_endpoint"], OAUTH + "token")
        self.assertEqual(server["registration_endpoint"], OAUTH + "register")
        # No public client metadata document: Branespace registers a native client instead.
        self.assertIs(server["client_metadata_document_supported"], False)
        self.assertIs(server["supports_refresh"], True)
        self.assertIs(server["offline_access_supported"], False)
        # Nothing names a scope, so the README leaves permissions to Webflow's page.
        self.assertEqual(list(server["scopes"]), [])
        body = encode_client_registration(CALLBACK, [])
        self.assertEqual(json.loads(body), REGISTRATION)

    def test_core_refuses_a_registration_response_beyond_its_request(self):
        """Core's own registration-response rules, applied after the POST; synthetic responses.

        With permissions chosen on Webflow's page Core requests no scope, so an echoed
        scope is refused. What Webflow answers is not known: its issuer also lists
        client_secret_basic and client_secret_post, and a secret in the answer is refused.
        """
        client = {"client_id": "example-public-client-id"}
        for response, refusal in (
            (client, None),
            (dict(client, **REGISTRATION), None),
            (dict(client, scope="sites:read"), "client_setup_registration_scope_mismatch"),
            (dict(client, client_secret="placeholder"), "client_setup_public_response_required"),
            (
                dict(client, registration_access_token="placeholder"),
                "client_setup_public_response_required",
            ),
            (dict(client, application_type="web"), "client_setup_registration_mismatch"),
            (dict(client, redirect_uris=[CALLBACK + "x"]), "client_setup_registration_mismatch"),
            (
                dict(client, token_endpoint_auth_method="client_secret_basic"),
                "client_setup_registration_mismatch",
            ),
        ):
            with self.subTest(response=sorted(response)):

                def parse(response=response):
                    return parse_client_setup_result(
                        role="registration",
                        source_uri=OAUTH + "register",
                        status=201,
                        body=json.dumps(response).encode(),
                        endpoint=RESOURCE,
                        callback_uri=CALLBACK,
                        metadata={"scopes": [], "supports_refresh": True},
                    )

                if refusal is None:
                    self.assertEqual(parse()["client_id"], client["client_id"])
                else:
                    with self.assertRaisesRegex(ValueError, "^" + refusal + "$"):
                        parse()

    def test_webflows_eu_and_beta_servers_are_refused(self):
        eu_metadata = EU_ISSUER + "/.well-known/oauth-protected-resource/mcp"
        eu_answers = {
            ("POST", EU_RESOURCE): (401, b"", None),
            ("GET", eu_metadata): (200, EU_PROTECTED_RESOURCE, None),
        }
        status, served, evidence, _ = core_discovery(
            "protected_resource", EU_RESOURCE, eu_answers, endpoint=EU_RESOURCE
        )
        # Core admits the EU documents for their own server; this adapter does not.
        self.assertEqual((status, digest(served)), (200, CAPTURED[EU_PROTECTED_RESOURCE]))
        self.assert_refused(EU_PROTECTED_RESOURCE, "protected_resource", thawed(evidence))
        eu_issuer_metadata = EU_ISSUER + "/.well-known/oauth-authorization-server"
        status, served, evidence, _ = core_discovery(
            "authorization_server",
            EU_ISSUER,
            {("GET", eu_issuer_metadata): (200, EU_AUTHORIZATION_SERVER, None)},
            endpoint=EU_RESOURCE,
        )
        self.assertEqual((status, digest(served)), (200, CAPTURED[EU_AUTHORIZATION_SERVER]))
        self.assert_refused(EU_AUTHORIZATION_SERVER, "authorization_server", thawed(evidence))
        # Neither region's issuer may stand for the other's resource.
        for body in (
            changed(PROTECTED_RESOURCE, authorization_servers=[EU_ISSUER]),
            changed(EU_PROTECTED_RESOURCE, authorization_servers=[ISSUER]),
        ):
            with self.subTest(resource=json.loads(body)["resource"]):
                self.assert_refused(body, "protected_resource", resource_evidence())
        # The beta server is on Webflow's host; its documents were not captured. One naming
        # the beta resource with Webflow's own issuer is refused.
        self.assert_refused(
            changed(PROTECTED_RESOURCE, resource=BETA_RESOURCE),
            "protected_resource",
            resource_evidence(endpoint=BETA_RESOURCE),
        )
        # And Core does not accept the main server's resource for the beta server's URL.
        beta_answers = {
            ("POST", BETA_RESOURCE): (401, b"", CHALLENGE),
            ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
        }
        with self.assertRaisesRegex(ValueError, "^oauth_metadata_resource_mismatch$"):
            core_discovery(
                "protected_resource", BETA_RESOURCE, beta_answers, endpoint=BETA_RESOURCE
            )

    def test_only_the_exact_server_url_is_admitted_though_core_admits_paths_below_it(self):
        """Core's resource/endpoint fence admits the Server URL with a trailing slash and
        every path below it, at client setup and at sign-in."""
        for endpoint in (RESOURCE + "/", RESOURCE + "/example"):
            for label, identifier, answer in (
                ("setup, challenged", endpoint, CHALLENGE),
                ("sign-in, challenged", RESOURCE, CHALLENGE),
                ("sign-in, unchallenged", RESOURCE, None),
            ):
                with self.subTest(endpoint=endpoint, probe=label):
                    answers = {
                        ("POST", endpoint): (401, b"", answer),
                        ("GET", RESOURCE_METADATA): (200, PROTECTED_RESOURCE, None),
                    }
                    status, body, evidence, _ = core_discovery(
                        "protected_resource", identifier, answers, endpoint=endpoint
                    )
                    sent = request(body, "protected_resource", evidence)
                    # Core admits Webflow's real document, from its own location, for this
                    # Server URL ...
                    self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                    self.assertEqual(sent.payload["document"]["discovery"]["endpoint"], endpoint)
                    self.assertEqual(sent.payload["document"]["source_uri"], RESOURCE_METADATA)
                    # ... and the adapter refuses it.
                    with self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"):
                        provider.normalize_oauth_public_metadata(sent)
        # Every other Server URL is refused, through Core's types where Core admits the
        # document for it, and without them.
        for endpoint in (
            RESOURCE + "/",
            RESOURCE + "/example",
            ISSUER + "/",
            ISSUER + "/sse",
            BETA_RESOURCE,
            EU_RESOURCE,
            "https://evil.example/mcp",
            "https://MCP.webflow.com/mcp",
            "https://mcp.webflow.com:443/mcp",
            "http://mcp.webflow.com/mcp",
        ):
            with self.subTest(endpoint=endpoint):
                evidence = resource_evidence(endpoint=endpoint)
                self.assert_refused(PROTECTED_RESOURCE, "protected_resource", evidence)
        base = thawed(
            request(PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        self.assert_admitted(unvalidated(base))
        bare = {key: value for key, value in base["document"].items() if key != "discovery"}
        endless = dict(base["document"]["discovery"])
        del endless["endpoint"]
        lookalike = type("Lookalike", (str,), {})(RESOURCE)
        for label, sent in (
            ("no discovery", dict(base, document=bare)),
            ("no endpoint", replaced(base, ("document", "discovery"), endless)),
            ("lookalike", replaced(base, ("document", "discovery", "endpoint"), lookalike)),
        ):
            with (
                self.subTest(label),
                self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_only_the_document_at_its_own_rfc_9728_location_is_admitted(self):
        """A 401 challenge may name any document location, and Core reads the document there."""
        for location in (
            ISSUER + "/.well-known/oauth-protected-resource",
            RESOURCE_METADATA + "/",
            ISSUER + "/.well-known/oauth-protected-resource/sse",
            RESOURCE + "/.well-known/oauth-protected-resource",
            "https://evil.example/.well-known/oauth-protected-resource/mcp",
        ):
            with self.subTest(location=location):
                answers = {
                    ("POST", RESOURCE): (401, b"", 'Bearer resource_metadata="' + location + '"'),
                    ("GET", location): (200, PROTECTED_RESOURCE, None),
                }
                status, body, evidence, _ = core_discovery("protected_resource", RESOURCE, answers)
                sent = request(body, "protected_resource", evidence)
                # Core admits Webflow's real document from that location ...
                self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                self.assertEqual(sent.payload["document"]["source_uri"], location)
                # ... and the adapter refuses it.
                with self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"):
                    provider.normalize_oauth_public_metadata(sent)
        # A bare 401, then the document only at the host's own RFC 9728 location.
        root = ISSUER + "/.well-known/oauth-protected-resource"
        answers = {
            ("POST", RESOURCE): (401, b"", None),
            ("GET", RESOURCE_METADATA): (404, b"", None),
            ("GET", root): (200, PROTECTED_RESOURCE, None),
        }
        status, body, evidence, asked = core_discovery("protected_resource", RESOURCE, answers)
        self.assertEqual((status, asked[-1]), (200, ("GET", root)))
        with self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"):
            provider.normalize_oauth_public_metadata(request(body, "protected_resource", evidence))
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
                self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_registration_endpoint_is_exact_when_advertised(self):
        signed = request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence())
        self.assertEqual(
            signed.payload["document"]["public_document"]["registration_endpoint"],
            OAUTH + "register",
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
            OAUTH + "register/",
            ISSUER + "/register",
            EU_ISSUER + "/oauth/register",
            "https://api.webflow.com/oauth/register",
            "https://evil.example/oauth/register",
            "https://mcp.webflow.com:8443/oauth/register",
        ):
            with self.subTest(registration=address):
                self.assert_refused(
                    changed(AUTHORIZATION_SERVER, registration_endpoint=address),
                    "authorization_server",
                    issuer_evidence(),
                )

    def test_any_other_resource_is_refused(self):
        for url in (
            "https://evil.example/mcp",
            "https://mcp.webflow.com.evil.example/mcp",
            "https://evilmcp.webflow.com/mcp",
            "https://mcp.webflow.io/mcp",
            "https://api.webflow.com/mcp",
            "https://webflow.com/mcp",
            "https://developers.webflow.com/_mcp/server",
            "https://mcp.stripe.com",
            EU_RESOURCE,
            BETA_RESOURCE,
            ISSUER,
            ISSUER + "/",
            ISSUER + "/sse",
            RESOURCE + "/",
            "https://MCP.webflow.com/mcp",
            "https://mcp.webflow.com:8443/mcp",
            "https://mcp.webflow.com:443/mcp",
            "http://mcp.webflow.com/mcp",
        ):
            with self.subTest(resource=url):
                body = changed(PROTECTED_RESOURCE, resource=url)
                # Discovered from that URL and from the real one, so that the endpoint pin
                # alone cannot account for the refusal.
                for endpoint in (url, RESOURCE):
                    evidence = resource_evidence(endpoint=endpoint)
                    self.assert_refused(body, "protected_resource", evidence)

    def test_only_webflows_one_issuer_is_admitted_for_the_resource(self):
        for servers in (
            [],
            ["https://evil.example"],
            [ISSUER, "https://evil.example"],
            ["https://evil.example", ISSUER],
            [ISSUER, ISSUER + "/"],
            [ISSUER + "/"],
            ["https://MCP.webflow.com"],
            ["https://mcp.webflow.com:443"],
            ["https://mcp.webflow.com.evil.example"],
            [EU_ISSUER],
            [ISSUER, EU_ISSUER],
            ["https://webflow.com"],
            ["https://api.webflow.com"],
            ["http://mcp.webflow.com"],
            [ISSUER + "/oauth"],
            [RESOURCE],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence())

    def test_only_webflows_issuer_and_its_exact_endpoints_are_admitted(self):
        for issuer in (
            "https://evil.example",
            "https://mcp.webflow.com.evil.example",
            "https://evilmcp.webflow.com",
            ISSUER + "/",
            "https://MCP.webflow.com",
            "https://mcp.webflow.com:443",
            "https://mcp.webflow.com:8443",
            EU_ISSUER,
            "https://webflow.com",
            "https://api.webflow.com",
            "http://mcp.webflow.com",
            RESOURCE,
        ):
            with self.subTest(issuer=issuer):
                # Moved with its endpoints, and alone with Webflow's own endpoints kept.
                for body in (moved(issuer), changed(AUTHORIZATION_SERVER, issuer=issuer)):
                    self.assert_refused(body, "authorization_server", issuer_evidence(issuer))
        for field, value in (
            ("authorization_endpoint", "https://evil.example/oauth/authorize"),
            ("authorization_endpoint", "https://mcp.webflow.com.evil.example/oauth/authorize"),
            ("authorization_endpoint", "https://webflow.com/oauth/authorize"),
            ("authorization_endpoint", EU_ISSUER + "/oauth/authorize"),
            ("authorization_endpoint", ISSUER + "/authorize"),
            ("authorization_endpoint", OAUTH + "authorize/"),
            ("authorization_endpoint", OAUTH + "authorize?prompt=consent"),
            ("authorization_endpoint", "https://mcp.webflow.com:8443/oauth/authorize"),
            ("authorization_endpoint", "http://mcp.webflow.com/oauth/authorize"),
            ("token_endpoint", "https://evil.example/oauth/token"),
            ("token_endpoint", "https://api.webflow.com/oauth/access_token"),
            ("token_endpoint", EU_ISSUER + "/oauth/token"),
            ("token_endpoint", OAUTH + "authorize"),
            ("token_endpoint", OAUTH + "register"),
            ("token_endpoint", OAUTH + "token?x=1"),
            ("token_endpoint", OAUTH + "token/"),
            ("token_endpoint", "https://mcp.webflow.com:8443/oauth/token"),
        ):
            with self.subTest(field=field, value=value):
                body = changed(AUTHORIZATION_SERVER, **{field: value})
                self.assert_refused(body, "authorization_server", issuer_evidence())

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # Other vendors' former own types and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.webflow.mcp",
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
                self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"),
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
                    self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"),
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
                self.assertRaisesRegex(ValueError, "^webflow_oauth_metadata_unexpected$"),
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
                    (*document, "source_uri"),
                    (*document, "discovery"),
                    (*document, "discovery", "endpoint"),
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
            adapter.payload["adapter_id"],
            "ai.branespace.integration.webflow.oauth.public_metadata",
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
