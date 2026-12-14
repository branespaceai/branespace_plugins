"""Intercom-only metadata normalization over Intercom's real public documents, two regions."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import intercom_mcp as provider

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
US_RESOURCE = "https://mcp.intercom.com/mcp"
US_ISSUER = "https://mcp.intercom.com"
EU_RESOURCE = "https://mcp.eu.intercom.com/mcp"
EU_ISSUER = "https://mcp.eu.intercom.com"
AU_RESOURCE = "https://mcp.au.intercom.com/mcp"
SCOPES = ["mcp", "operator"]

# Captured without credentials from both regional servers on 5 December 2026, by
# unauthenticated GETs of the two documents Core reads for each. These are the exact
# served bytes, with no final newline. Each names the scopes mcp and operator, and
# neither issuer accepts client metadata documents.
US_PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.intercom.com/mcp",'
    b'"authorization_servers":["https://mcp.intercom.com"],"scopes_supported":["mcp","operator"],'
    b'"bearer_methods_supported":["header"]}'
)
US_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.intercom.com",'
    b'"authorization_endpoint":"https://mcp.intercom.com/authorize",'
    b'"token_endpoint":"https://mcp.intercom.com/token",'
    b'"registration_endpoint":"https://mcp.intercom.com/register","scopes_supported":["mcp",'
    b'"operator"],"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post","none"],'
    b'"revocation_endpoint":"https://mcp.intercom.com/token",'
    b'"code_challenge_methods_supported":["S256"]}'
)
EU_PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.eu.intercom.com/mcp",'
    b'"authorization_servers":["https://mcp.eu.intercom.com"],"scopes_supported":["mcp",'
    b'"operator"],"bearer_methods_supported":["header"]}'
)
EU_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.eu.intercom.com",'
    b'"authorization_endpoint":"https://mcp.eu.intercom.com/authorize",'
    b'"token_endpoint":"https://mcp.eu.intercom.com/token",'
    b'"registration_endpoint":"https://mcp.eu.intercom.com/register","scopes_supported":["mcp",'
    b'"operator"],"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post","none"],'
    b'"revocation_endpoint":"https://mcp.eu.intercom.com/token",'
    b'"code_challenge_methods_supported":["S256"]}'
)
# The sha256 of each served body, as captured.
CAPTURED = {
    US_PROTECTED_RESOURCE: "sha256:6aae636271854e50e51ad7caf94f974c7e7acacb319b7885c734eafc487e0b99",
    US_AUTHORIZATION_SERVER: "sha256:0f9f6772107fe995caa4104024157b52cebd57076aac69b9e000d563aa002460",
    EU_PROTECTED_RESOURCE: "sha256:a44db5785cbb298da163384c7a7ab708c66b04d0b2f54cefdbcb4d8134543dd2",
    EU_AUTHORIZATION_SERVER: "sha256:a0a814aafc2f57abb6f8fdac84967eba0062969641be46b08e514976f8c9ce4c",
}


def metadata_uri(resource):
    """The RFC 9728 location Core reads first for a resource."""
    parts = urlsplit(resource)
    return "https://" + parts.netloc + "/.well-known/oauth-protected-resource" + parts.path


def issuer_metadata_uri(issuer):
    parts = urlsplit(issuer)
    return (
        "https://"
        + parts.netloc
        + "/.well-known/oauth-authorization-server"
        + parts.path.rstrip("/")
    )


def challenge(resource):
    """The EU server's 401 challenge on 5 December 2026, to an unauthenticated POST of an
    initialize request; Core's probe posts tools/list instead. The US server's challenge
    text was not kept, and is modeled on the EU one. The body is not used."""
    return (
        'Bearer realm="OAuth", error="invalid_token", '
        'error_description="Missing or invalid access token", '
        'resource_metadata="' + metadata_uri(resource) + '", scope="mcp operator"'
    )


# Each region: its resource, its issuer and their captured documents.
REGIONS = {
    "US": (US_RESOURCE, US_ISSUER, US_PROTECTED_RESOURCE, US_AUTHORIZATION_SERVER),
    "EU": (EU_RESOURCE, EU_ISSUER, EU_PROTECTED_RESOURCE, EU_AUTHORIZATION_SERVER),
}
OTHER = {"US": "EU", "EU": "US"}


def resource_answers(region):
    resource, _, body, _ = REGIONS[region]
    return {
        ("POST", resource): (401, b"", challenge(resource)),
        ("GET", metadata_uri(resource)): (200, body, None),
    }


def issuer_answers(region):
    _, issuer, _, body = REGIONS[region]
    return {("GET", issuer_metadata_uri(issuer)): (200, body, None)}


# Exactly what Core's reviewed registration sends with the two scopes Intercom names.
REGISTRATION = {
    "client_name": "Branespace",
    "application_type": "native",
    "redirect_uris": [CALLBACK],
    "token_endpoint_auth_method": "none",
    "grant_types": ["authorization_code", "refresh_token"],
    "response_types": ["code"],
    "scope": "mcp operator",
}


def digest(body):
    return "sha256:" + hashlib.sha256(body).hexdigest()


def core_discovery(role, identifier, answers, *, endpoint):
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


def resource_evidence(resource=US_RESOURCE, *, endpoint=None):
    """Core's sign-in evidence: an unauthenticated tools/list POST, then the RFC 9728 GET."""
    endpoint = endpoint or resource
    return {
        "identifier": resource,
        "initial_uri": metadata_uri(resource),
        "endpoint": endpoint,
        "attempts": [
            {"uri": endpoint, "method": "POST", "status": 401},
            {"uri": metadata_uri(resource), "method": "GET", "status": 200},
        ],
        "challenge": None,
    }


def issuer_evidence(issuer=US_ISSUER, *, endpoint=US_RESOURCE):
    """Core's sign-in evidence: the issuer's RFC 8414 location, found first."""
    first = issuer_metadata_uri(issuer)
    return {
        "identifier": issuer,
        "initial_uri": first,
        "endpoint": endpoint,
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


def moved(body, issuer):
    """An issuer document moved to another issuer, its endpoints kept in step."""
    endpoints = issuer + "/"
    return changed(
        body,
        issuer=issuer,
        authorization_endpoint=endpoints + "authorize",
        token_endpoint=endpoints + "token",
        registration_endpoint=endpoints + "register",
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
            with self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_both_regions_real_exchanges_pass_through_core_discovery_unchanged(self):
        for region, (resource, issuer, _, _) in REGIONS.items():
            for role, identifier, answers, expected in (
                (
                    "protected_resource",
                    resource,
                    resource_answers(region),
                    [("POST", resource), ("GET", metadata_uri(resource))],
                ),
                (
                    "authorization_server",
                    issuer,
                    issuer_answers(region),
                    [("GET", issuer_metadata_uri(issuer))],
                ),
            ):
                with self.subTest(region=region, role=role):
                    status, body, evidence, asked = core_discovery(
                        role, identifier, answers, endpoint=resource
                    )
                    self.assertEqual((status, asked), (200, expected))
                    self.assertEqual(digest(body), CAPTURED[body])
                    sent = request(body, role, evidence)
                    self.assertEqual(
                        sent.payload["document"]["source_document_digest"], CAPTURED[body]
                    )
                    self.assert_admitted(sent)
                    # Without discovery evidence only the issuer's document is admitted.
                    document = OAuthPublicMetadataDocument.from_bytes(
                        body, metadata_role=role, source_uri=asked[-1][1]
                    )
                    bare = OAuthPublicMetadataRequest(envelope(document.payload))
                    if role == "protected_resource":
                        with self.assertRaisesRegex(
                            ValueError, "^intercom_oauth_metadata_unexpected$"
                        ):
                            provider.normalize_oauth_public_metadata(bare)
                    else:
                        self.assert_admitted(bare)
            _, _, evidence, _ = core_discovery(
                "protected_resource", resource, resource_answers(region), endpoint=resource
            )
            self.assertEqual(
                thawed(evidence["challenge"]),
                {
                    "resource_metadata": metadata_uri(resource),
                    "scopes": SCOPES,
                    "error": "invalid_token",
                },
            )

    def test_core_client_setup_offers_native_registration_with_intercoms_two_scopes(self):
        for region, (resource, issuer, resource_body, issuer_body) in REGIONS.items():
            with self.subTest(region=region):
                _, _, evidence, _ = core_discovery(
                    "protected_resource", resource, resource_answers(region), endpoint=resource
                )
                setup = parse_client_setup_result(
                    role="protected_resource",
                    source_uri=metadata_uri(resource),
                    status=200,
                    body=resource_body,
                    endpoint=resource,
                    callback_uri=CALLBACK,
                    discovery=evidence,
                )
                self.assertEqual(tuple(setup["authorization_servers"]), (issuer,))
                # The adapter admits the document client setup read, with its discovery evidence.
                self.assert_admitted(
                    OAuthPublicMetadataRequest(envelope(setup["discovery_document"]))
                )
                server = parse_client_setup_result(
                    role="authorization_server",
                    source_uri=issuer_metadata_uri(issuer),
                    status=200,
                    body=issuer_body,
                    endpoint=resource,
                    callback_uri=CALLBACK,
                    metadata={**setup, "selected_issuer": issuer},
                )
                self.assertEqual((server["issuer"], server["resource"]), (issuer, resource))
                self.assertEqual(server["authorization_endpoint"], issuer + "/authorize")
                self.assertEqual(server["token_endpoint"], issuer + "/token")
                self.assertEqual(server["registration_endpoint"], issuer + "/register")
                # No public client metadata document: Branespace registers a native client.
                self.assertIs(server["client_metadata_document_supported"], False)
                self.assertIs(server["supports_refresh"], True)
                self.assertIs(server["offline_access_supported"], False)
                # The challenge's two scopes prefill a named request; operator among them.
                self.assertEqual(list(server["scopes"]), SCOPES)
        body = encode_client_registration(CALLBACK, SCOPES)
        self.assertEqual(json.loads(body), REGISTRATION)

    def test_core_refuses_a_registration_response_beyond_its_request(self):
        """Core's own registration-response rules, applied after the POST; synthetic responses.

        With no scope requested, an echoed scope is refused; the README therefore names
        Intercom's two scopes. What Intercom answers is not known: its issuers also list
        client_secret_basic and client_secret_post, and a secret in the answer is refused.
        """
        client = {"client_id": "example-public-client-id"}
        for scopes, response, refusal in (
            (SCOPES, client, None),
            (SCOPES, dict(client, scope="mcp operator"), None),
            (SCOPES, dict(client, scope="mcp"), None),
            ([], dict(client, scope="mcp operator"), "client_setup_registration_scope_mismatch"),
            (
                SCOPES,
                dict(client, scope="mcp operator admin"),
                "client_setup_registration_scope_mismatch",
            ),
            (
                SCOPES,
                dict(client, client_secret="placeholder"),
                "client_setup_public_response_required",
            ),
            (
                SCOPES,
                dict(client, registration_access_token="placeholder"),
                "client_setup_public_response_required",
            ),
            (SCOPES, dict(client, application_type="web"), "client_setup_registration_mismatch"),
            (
                SCOPES,
                dict(client, redirect_uris=[CALLBACK + "x"]),
                "client_setup_registration_mismatch",
            ),
            (
                SCOPES,
                dict(client, token_endpoint_auth_method="client_secret_basic"),
                "client_setup_registration_mismatch",
            ),
        ):
            with self.subTest(scopes=scopes, response=sorted(response)):

                def parse(scopes=scopes, response=response):
                    return parse_client_setup_result(
                        role="registration",
                        source_uri=US_ISSUER + "/register",
                        status=201,
                        body=json.dumps(response).encode(),
                        endpoint=US_RESOURCE,
                        callback_uri=CALLBACK,
                        metadata={"scopes": scopes, "supports_refresh": True},
                    )

                if refusal is None:
                    self.assertEqual(parse()["client_id"], client["client_id"])
                else:
                    with self.assertRaisesRegex(ValueError, "^" + refusal + "$"):
                        parse()

    def test_core_refuses_one_regions_documents_for_the_other(self):
        for region, (resource, issuer, _, _) in REGIONS.items():
            _, other_issuer, other_resource_body, other_issuer_body = REGIONS[OTHER[region]]
            with self.subTest(region=region, role="protected_resource"):
                answers = {
                    ("POST", resource): (401, b"", None),
                    ("GET", metadata_uri(resource)): (200, other_resource_body, None),
                }
                with self.assertRaisesRegex(ValueError, "^oauth_metadata_resource_mismatch$"):
                    core_discovery("protected_resource", resource, answers, endpoint=resource)
            with self.subTest(region=region, role="authorization_server"):
                answers = {("GET", issuer_metadata_uri(issuer)): (200, other_issuer_body, None)}
                with self.assertRaisesRegex(ValueError, "^oauth_metadata_issuer_mismatch$"):
                    core_discovery("authorization_server", issuer, answers, endpoint=resource)
            with self.subTest(region=region, role="client_setup"):
                _, _, resource_body, _ = REGIONS[region]
                setup = parse_client_setup_result(
                    role="protected_resource",
                    source_uri=metadata_uri(resource),
                    status=200,
                    body=resource_body,
                    endpoint=resource,
                    callback_uri=CALLBACK,
                )
                with self.assertRaisesRegex(ValueError, "^client_setup_profile_unsupported$"):
                    parse_client_setup_result(
                        role="authorization_server",
                        source_uri=issuer_metadata_uri(issuer),
                        status=200,
                        body=other_issuer_body,
                        endpoint=resource,
                        callback_uri=CALLBACK,
                        metadata={**setup, "selected_issuer": issuer},
                    )
                with self.assertRaisesRegex(ValueError, "^client_setup_profile_unsupported$"):
                    parse_client_setup_result(
                        role="authorization_server",
                        source_uri=issuer_metadata_uri(other_issuer),
                        status=200,
                        body=other_issuer_body,
                        endpoint=resource,
                        callback_uri=CALLBACK,
                        metadata={**setup, "selected_issuer": other_issuer},
                    )

    def test_the_adapter_refuses_every_cross_region_mix(self):
        for region, (resource, issuer, resource_body, issuer_body) in REGIONS.items():
            other_resource, other_issuer, _, _ = REGIONS[OTHER[region]]
            with self.subTest(region=region):
                # A resource naming the other region's issuer, or both issuers.
                for servers in ([other_issuer], [issuer, other_issuer], [other_issuer, issuer]):
                    self.assert_refused(
                        changed(resource_body, authorization_servers=servers),
                        "protected_resource",
                        resource_evidence(resource),
                    )
                # The other region's resource with this region's issuer.
                self.assert_refused(
                    changed(resource_body, resource=other_resource),
                    "protected_resource",
                    resource_evidence(other_resource),
                )
                # This region's issuer with any one of the other region's endpoints.
                for field, name in (
                    ("authorization_endpoint", "authorize"),
                    ("token_endpoint", "token"),
                    ("registration_endpoint", "register"),
                ):
                    self.assert_refused(
                        changed(issuer_body, **{field: other_issuer + "/" + name}),
                        "authorization_server",
                        issuer_evidence(issuer, endpoint=resource),
                    )
                # The other region's issuer with this region's endpoints.
                self.assert_refused(
                    changed(issuer_body, issuer=other_issuer),
                    "authorization_server",
                    issuer_evidence(other_issuer, endpoint=resource),
                )

    def test_only_each_regions_exact_server_url_is_admitted(self):
        """Core's resource/endpoint fence admits each Server URL with a trailing slash and
        every path below it, at client setup and at sign-in."""
        for region, (resource, issuer, body, _) in REGIONS.items():
            other_resource, other_issuer, _, _ = REGIONS[OTHER[region]]
            for endpoint in (resource + "/", resource + "/example"):
                for label, identifier, answer in (
                    ("setup, challenged", endpoint, challenge(resource)),
                    ("sign-in, challenged", resource, challenge(resource)),
                    ("sign-in, unchallenged", resource, None),
                ):
                    with self.subTest(region=region, endpoint=endpoint, probe=label):
                        answers = {
                            ("POST", endpoint): (401, b"", answer),
                            ("GET", metadata_uri(resource)): (200, body, None),
                        }
                        status, served, evidence, _ = core_discovery(
                            "protected_resource", identifier, answers, endpoint=endpoint
                        )
                        sent = request(served, "protected_resource", evidence)
                        # Core admits the region's real document, from its own location, for
                        # this Server URL ...
                        self.assertEqual((status, served), (200, body))
                        self.assertEqual(
                            sent.payload["document"]["discovery"]["endpoint"], endpoint
                        )
                        self.assertEqual(
                            sent.payload["document"]["source_uri"], metadata_uri(resource)
                        )
                        # ... and the adapter refuses it.
                        with self.assertRaisesRegex(
                            ValueError, "^intercom_oauth_metadata_unexpected$"
                        ):
                            provider.normalize_oauth_public_metadata(sent)
            # Every other Server URL is refused, through Core's types where Core admits the
            # document for it, and without them; the other region's among them.
            host = urlsplit(resource).netloc
            for endpoint in (
                resource + "/",
                resource + "/example",
                issuer + "/",
                issuer + "/sse",
                issuer + "/mcp-example",
                other_resource,
                other_issuer + "/",
                AU_RESOURCE,
                "https://evil.example/mcp",
                "https://" + host.upper() + "/mcp",
                "https://" + host + ":443/mcp",
                "http://" + host + "/mcp",
            ):
                with self.subTest(region=region, endpoint=endpoint):
                    evidence = resource_evidence(resource, endpoint=endpoint)
                    self.assert_refused(body, "protected_resource", evidence)
            base = thawed(request(body, "protected_resource", resource_evidence(resource)).payload)
            self.assert_admitted(unvalidated(base))
            bare = {key: value for key, value in base["document"].items() if key != "discovery"}
            endless = dict(base["document"]["discovery"])
            del endless["endpoint"]
            lookalike = type("Lookalike", (str,), {})(resource)
            for label, sent in (
                ("no discovery", dict(base, document=bare)),
                ("no endpoint", replaced(base, ("document", "discovery"), endless)),
                ("lookalike", replaced(base, ("document", "discovery", "endpoint"), lookalike)),
                (
                    "other region",
                    replaced(base, ("document", "discovery", "endpoint"), other_resource),
                ),
            ):
                with (
                    self.subTest(region=region, label=label),
                    self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_only_each_document_at_its_own_rfc_9728_location_is_admitted(self):
        """A 401 challenge may name any document location, and Core reads the document there."""
        for region, (resource, issuer, body, _) in REGIONS.items():
            other_resource, _, _, _ = REGIONS[OTHER[region]]
            root = issuer + "/.well-known/oauth-protected-resource"
            for location in (
                root,
                metadata_uri(resource) + "/",
                root + "/sse",
                resource + "/.well-known/oauth-protected-resource",
                metadata_uri(other_resource),
                "https://evil.example/.well-known/oauth-protected-resource/mcp",
            ):
                with self.subTest(region=region, location=location):
                    named = 'Bearer resource_metadata="' + location + '"'
                    answers = {
                        ("POST", resource): (401, b"", named),
                        ("GET", location): (200, body, None),
                    }
                    status, served, evidence, _ = core_discovery(
                        "protected_resource", resource, answers, endpoint=resource
                    )
                    sent = request(served, "protected_resource", evidence)
                    # Core admits the region's real document from that location ...
                    self.assertEqual((status, served), (200, body))
                    self.assertEqual(sent.payload["document"]["source_uri"], location)
                    # ... and the adapter refuses it.
                    with self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"):
                        provider.normalize_oauth_public_metadata(sent)
            with self.subTest(region=region, location="host's own"):
                # A bare 401, then the document only at the host's own RFC 9728 location.
                answers = {
                    ("POST", resource): (401, b"", None),
                    ("GET", metadata_uri(resource)): (404, b"", None),
                    ("GET", root): (200, body, None),
                }
                status, served, evidence, asked = core_discovery(
                    "protected_resource", resource, answers, endpoint=resource
                )
                self.assertEqual((status, asked[-1]), (200, ("GET", root)))
                with self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"):
                    provider.normalize_oauth_public_metadata(
                        request(served, "protected_resource", evidence)
                    )
            base = thawed(request(body, "protected_resource", resource_evidence(resource)).payload)
            sourceless = {
                key: value for key, value in base["document"].items() if key != "source_uri"
            }
            lookalike = type("Lookalike", (str,), {})(metadata_uri(resource))
            for label, sent in (
                ("no source", dict(base, document=sourceless)),
                ("lookalike", replaced(base, ("document", "source_uri"), lookalike)),
                (
                    "other region",
                    replaced(base, ("document", "source_uri"), metadata_uri(other_resource)),
                ),
            ):
                with (
                    self.subTest(region=region, label=label),
                    self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_registration_endpoint_is_exact_when_advertised(self):
        for region, (resource, issuer, _, issuer_body) in REGIONS.items():
            evidence = issuer_evidence(issuer, endpoint=resource)
            with self.subTest(region=region):
                signed = request(issuer_body, "authorization_server", evidence)
                self.assertEqual(
                    signed.payload["document"]["public_document"]["registration_endpoint"],
                    issuer + "/register",
                )
                self.assert_admitted(signed)
                self.assert_admitted(
                    request(
                        without(issuer_body, "registration_endpoint"),
                        "authorization_server",
                        evidence,
                    )
                )
            for address in (
                issuer + "/register/",
                issuer + "/oauth/register",
                "https://api.intercom.io/register",
                "https://evil.example/register",
                "https://" + urlsplit(issuer).netloc + ":8443/register",
            ):
                with self.subTest(region=region, registration=address):
                    self.assert_refused(
                        changed(issuer_body, registration_endpoint=address),
                        "authorization_server",
                        evidence,
                    )

    def test_any_other_resource_is_refused(self):
        for url in (
            "https://evil.example/mcp",
            "https://mcp.intercom.com.evil.example/mcp",
            "https://mcp.eu.intercom.com.evil.example/mcp",
            "https://evilmcp.intercom.com/mcp",
            "https://mcp.intercom.io/mcp",
            "https://api.intercom.io/mcp",
            "https://app.intercom.com/mcp",
            "https://mcp.eu.intercom.io/mcp",
            "https://mcp.stripe.com",
            AU_RESOURCE,
            US_ISSUER,
            US_ISSUER + "/",
            US_ISSUER + "/sse",
            EU_ISSUER,
            EU_ISSUER + "/sse",
            US_RESOURCE + "/",
            EU_RESOURCE + "/",
            "https://MCP.intercom.com/mcp",
            "https://mcp.EU.intercom.com/mcp",
            "https://mcp.intercom.com:8443/mcp",
            "https://mcp.intercom.com:443/mcp",
            "http://mcp.intercom.com/mcp",
            "http://mcp.eu.intercom.com/mcp",
        ):
            for region, (resource, _, resource_body, _) in REGIONS.items():
                with self.subTest(resource=url, region=region):
                    body = changed(resource_body, resource=url)
                    # Discovered from that URL and from the region's real one, so that the
                    # endpoint pin alone cannot account for the refusal.
                    for evidence in (
                        resource_evidence(url, endpoint=url),
                        resource_evidence(resource),
                    ):
                        self.assert_refused(body, "protected_resource", evidence)

    def test_only_each_regions_one_issuer_is_admitted_for_its_resource(self):
        for region, (resource, issuer, resource_body, _) in REGIONS.items():
            netloc = urlsplit(issuer).netloc
            for servers in (
                [],
                ["https://evil.example"],
                [issuer, "https://evil.example"],
                ["https://evil.example", issuer],
                [issuer, issuer],
                [issuer, issuer + "/"],
                [issuer + "/"],
                ["https://" + netloc.upper()],
                ["https://" + netloc + ":443"],
                ["https://" + netloc + ".evil.example"],
                ["https://mcp.au.intercom.com"],
                ["https://app.intercom.com"],
                ["https://api.intercom.io"],
                ["http://" + netloc],
                [issuer + "/oauth"],
                [resource],
            ):
                with self.subTest(region=region, servers=servers):
                    body = changed(resource_body, authorization_servers=servers)
                    self.assert_refused(body, "protected_resource", resource_evidence(resource))

    def test_only_intercoms_two_issuers_and_their_exact_endpoints_are_admitted(self):
        for region, (resource, issuer, _, issuer_body) in REGIONS.items():
            netloc = urlsplit(issuer).netloc
            for other in (
                "https://evil.example",
                "https://" + netloc + ".evil.example",
                "https://evil" + netloc,
                issuer + "/",
                "https://" + netloc.upper(),
                "https://" + netloc + ":443",
                "https://" + netloc + ":8443",
                "https://mcp.au.intercom.com",
                "https://app.intercom.com",
                "https://api.intercom.io",
                "http://" + netloc,
                resource,
            ):
                with self.subTest(region=region, issuer=other):
                    # Moved with its endpoints, and alone with Intercom's own endpoints kept.
                    for body in (moved(issuer_body, other), changed(issuer_body, issuer=other)):
                        self.assert_refused(
                            body, "authorization_server", issuer_evidence(other, endpoint=resource)
                        )
            for field, value in (
                ("authorization_endpoint", "https://evil.example/authorize"),
                ("authorization_endpoint", "https://" + netloc + ".evil.example/authorize"),
                ("authorization_endpoint", "https://app.intercom.com/oauth"),
                ("authorization_endpoint", issuer + "/oauth/authorize"),
                ("authorization_endpoint", issuer + "/authorize/"),
                ("authorization_endpoint", issuer + "/authorize?prompt=consent"),
                ("authorization_endpoint", "https://" + netloc + ":8443/authorize"),
                ("authorization_endpoint", "http://" + netloc + "/authorize"),
                ("token_endpoint", "https://evil.example/token"),
                ("token_endpoint", "https://api.intercom.io/auth/eagle/token"),
                ("token_endpoint", issuer + "/authorize"),
                ("token_endpoint", issuer + "/register"),
                ("token_endpoint", issuer + "/token?x=1"),
                ("token_endpoint", issuer + "/token/"),
                ("token_endpoint", "https://" + netloc + ":8443/token"),
            ):
                with self.subTest(region=region, field=field, value=value):
                    body = changed(issuer_body, **{field: value})
                    self.assert_refused(
                        body, "authorization_server", issuer_evidence(issuer, endpoint=resource)
                    )

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # Other vendors' former own types and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.intercom.mcp",
            "ai.branespace.integration.stripe.mcp",
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        US_PROTECTED_RESOURCE,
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
                self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    request(
                        US_PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(),
                        digest=other,
                    )
                )
        for region, (resource, issuer, resource_body, issuer_body) in REGIONS.items():
            sent = thawed(
                request(
                    issuer_body,
                    "authorization_server",
                    issuer_evidence(issuer, endpoint=resource),
                ).payload
            )
            resources = thawed(
                request(resource_body, "protected_resource", resource_evidence(resource)).payload
            )
            for role in ("client", "resource_server", "Authorization_Server", "", None):
                for base in (resources, sent):
                    with (
                        self.subTest(
                            region=region, role=role, document=base["document"]["metadata_role"]
                        ),
                        self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"),
                    ):
                        provider.normalize_oauth_public_metadata(
                            unvalidated(replaced(base, ("document", "metadata_role"), role))
                        )
            # A protected-resource document presented as the issuer's, and the reverse.
            for body, role in (
                (resource_body, "authorization_server"),
                (issuer_body, "protected_resource"),
            ):
                with (
                    self.subTest(region=region, swapped=role),
                    self.assertRaisesRegex(ValueError, "^intercom_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(
                        raw(body, role, resource_evidence(resource))
                    )
        for invalid in (None, {}, object(), sent):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "mcp", b"mcp", [], [0], [None], [["mcp"]], {}, object())
        junk += (
            [US_ISSUER, [US_ISSUER]],
            [US_ISSUER, {}],
            {US_ISSUER: True},
            {US_RESOURCE: US_ISSUER},
            [US_RESOURCE],
            [US_ISSUER.encode()],
            (US_ISSUER,),
        )
        resources = thawed(
            request(US_PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        servers = thawed(
            request(US_AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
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
            "ai.branespace.integration.intercom.oauth.public_metadata",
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
