"""PayPal-only metadata normalization over PayPal's real public documents, two environments."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import paypal_mcp as provider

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
# PayPal documents /http (Streamable HTTP) and /sse on each host; only /http is admitted.
SANDBOX_RESOURCE = "https://mcp.sandbox.paypal.com/http"
SANDBOX_ISSUER = "https://mcp.sandbox.paypal.com"
PRODUCTION_RESOURCE = "https://mcp.paypal.com/http"
PRODUCTION_ISSUER = "https://mcp.paypal.com"

# Captured without credentials from both environments on 5 December 2026, by
# unauthenticated GETs of the two documents Core reads for each, served as
# application/json. These are the exact served bytes, with no final newline. They
# name no scope, and both issuers say they do not accept client metadata documents.
SANDBOX_PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.sandbox.paypal.com/http",'
    b'"authorization_servers":["https://mcp.sandbox.paypal.com"],'
    b'"bearer_methods_supported":["header"]}'
)
SANDBOX_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.sandbox.paypal.com",'
    b'"authorization_endpoint":"https://mcp.sandbox.paypal.com/authorize",'
    b'"token_endpoint":"https://mcp.sandbox.paypal.com/token",'
    b'"registration_endpoint":"https://mcp.sandbox.paypal.com/register",'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post",'
    b'"none"],"revocation_endpoint":"https://mcp.sandbox.paypal.com/token",'
    b'"code_challenge_methods_supported":["S256"],'
    b'"client_id_metadata_document_supported":false}'
)
PRODUCTION_PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.paypal.com/http",'
    b'"authorization_servers":["https://mcp.paypal.com"],'
    b'"bearer_methods_supported":["header"]}'
)
PRODUCTION_AUTHORIZATION_SERVER = (
    b'{"issuer":"https://mcp.paypal.com",'
    b'"authorization_endpoint":"https://mcp.paypal.com/authorize",'
    b'"token_endpoint":"https://mcp.paypal.com/token",'
    b'"registration_endpoint":"https://mcp.paypal.com/register",'
    b'"response_types_supported":["code"],"response_modes_supported":["query"],'
    b'"grant_types_supported":["authorization_code","refresh_token"],'
    b'"token_endpoint_auth_methods_supported":["client_secret_basic","client_secret_post",'
    b'"none"],"revocation_endpoint":"https://mcp.paypal.com/token",'
    b'"code_challenge_methods_supported":["S256"],'
    b'"client_id_metadata_document_supported":false}'
)
# The sha256 of each served body, as captured.
CAPTURED = {
    SANDBOX_PROTECTED_RESOURCE: (
        "sha256:c0ab3def22647c55ea9dec3dd1d312b8175c5c5983cd0848fc5c3695123b4cdc"
    ),
    SANDBOX_AUTHORIZATION_SERVER: (
        "sha256:8aae8f2fc0e520f37183c3cb9d5ffe2947e899dcea28270b6948cc80ce09119d"
    ),
    PRODUCTION_PROTECTED_RESOURCE: (
        "sha256:15839932a9b8c79d0e683d9ed69be3c040d2502decb8deb593abd36e79d0e074"
    ),
    PRODUCTION_AUTHORIZATION_SERVER: (
        "sha256:9d3bbd96ead67756a7889e040d420a8468414a9109a286f07ddbb10c8f477706"
    ),
}
# The same day, PayPal also served protected-resource documents for its legacy /sse
# endpoint and for an undocumented /mcp path on each host, each naming its own host's
# issuer. They are PayPal's, and Core's own checks would pass them, but the adapter
# admits only the documented Streamable HTTP endpoint. Exact served bytes.
OTHER_PAYPAL_RESOURCES = {
    "https://mcp.paypal.com/mcp": (
        b'{"resource":"https://mcp.paypal.com/mcp",'
        b'"authorization_servers":["https://mcp.paypal.com"],'
        b'"bearer_methods_supported":["header"]}'
    ),
    "https://mcp.paypal.com/sse": (
        b'{"resource":"https://mcp.paypal.com/sse",'
        b'"authorization_servers":["https://mcp.paypal.com"],'
        b'"bearer_methods_supported":["header"]}'
    ),
    "https://mcp.sandbox.paypal.com/mcp": (
        b'{"resource":"https://mcp.sandbox.paypal.com/mcp",'
        b'"authorization_servers":["https://mcp.sandbox.paypal.com"],'
        b'"bearer_methods_supported":["header"]}'
    ),
    "https://mcp.sandbox.paypal.com/sse": (
        b'{"resource":"https://mcp.sandbox.paypal.com/sse",'
        b'"authorization_servers":["https://mcp.sandbox.paypal.com"],'
        b'"bearer_methods_supported":["header"]}'
    ),
}
OTHER_CAPTURED = {
    "https://mcp.paypal.com/mcp": (
        "sha256:18d55538944c7d2452b10d1565f4fe84b4690a9ab9603d57a352625bdb809093"
    ),
    "https://mcp.paypal.com/sse": (
        "sha256:9a9c9e06ba85296a752b8900c2bac8c587fc5f00f2ab8371524ff7e8fc8c93f5"
    ),
    "https://mcp.sandbox.paypal.com/mcp": (
        "sha256:3994acc9e2031c3fe93782c5c7e80b8ca9958f1d0dabb84586ffcccb5a5d7653"
    ),
    "https://mcp.sandbox.paypal.com/sse": (
        "sha256:5a87592be68880a949e21d32b5d04b1db104181f4f6f50bf2d1beeaab31527c1"
    ),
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
    """PayPal's 401 challenge on 5 December 2026, recorded for an unauthenticated POST of an
    initialize request to /mcp on each host; Core's probe posts tools/list to /http instead.
    The /http challenge was not recorded and is modeled on it. It names no scope."""
    return (
        'Bearer realm="OAuth", resource_metadata="' + metadata_uri(resource) + '", '
        'error="invalid_token", error_description="Missing or invalid access token"'
    )


# Each environment: its resource, its issuer and their captured documents.
ENVIRONMENTS = {
    "sandbox": (
        SANDBOX_RESOURCE,
        SANDBOX_ISSUER,
        SANDBOX_PROTECTED_RESOURCE,
        SANDBOX_AUTHORIZATION_SERVER,
    ),
    "production": (
        PRODUCTION_RESOURCE,
        PRODUCTION_ISSUER,
        PRODUCTION_PROTECTED_RESOURCE,
        PRODUCTION_AUTHORIZATION_SERVER,
    ),
}
OTHER = {"sandbox": "production", "production": "sandbox"}


def resource_answers(environment, *, challenged=True):
    resource, _, body, _ = ENVIRONMENTS[environment]
    return {
        ("POST", resource): (401, b"", challenge(resource) if challenged else None),
        ("GET", metadata_uri(resource)): (200, body, None),
    }


def issuer_answers(environment):
    _, issuer, _, body = ENVIRONMENTS[environment]
    return {("GET", issuer_metadata_uri(issuer)): (200, body, None)}


# Exactly what Core's reviewed registration sends when no scope is named.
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


def resource_evidence(resource=SANDBOX_RESOURCE, *, endpoint=None):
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


def issuer_evidence(issuer=SANDBOX_ISSUER, *, endpoint=SANDBOX_RESOURCE):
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
            with self.assertRaisesRegex(ValueError, "^paypal_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_both_environments_real_exchanges_pass_through_core_discovery_unchanged(self):
        for environment, (resource, issuer, _, _) in ENVIRONMENTS.items():
            # With the modeled challenge, and with a bare 401: Core reads the same
            # RFC 9728 location either way.
            for challenged in (True, False):
                for role, identifier, answers, expected in (
                    (
                        "protected_resource",
                        resource,
                        resource_answers(environment, challenged=challenged),
                        [("POST", resource), ("GET", metadata_uri(resource))],
                    ),
                    (
                        "authorization_server",
                        issuer,
                        issuer_answers(environment),
                        [("GET", issuer_metadata_uri(issuer))],
                    ),
                ):
                    with self.subTest(environment=environment, role=role, challenged=challenged):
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
                                ValueError, "^paypal_oauth_metadata_unexpected$"
                            ):
                                provider.normalize_oauth_public_metadata(bare)
                        else:
                            self.assert_admitted(bare)
            _, _, evidence, _ = core_discovery(
                "protected_resource", resource, resource_answers(environment), endpoint=resource
            )
            self.assertEqual(
                thawed(evidence["challenge"]),
                {"resource_metadata": metadata_uri(resource), "error": "invalid_token"},
            )

    def test_core_client_setup_offers_native_registration_with_no_named_scope(self):
        for environment, (resource, issuer, resource_body, issuer_body) in ENVIRONMENTS.items():
            with self.subTest(environment=environment):
                _, _, evidence, _ = core_discovery(
                    "protected_resource",
                    resource,
                    resource_answers(environment),
                    endpoint=resource,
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
                # PayPal names no scope, so permissions are chosen on PayPal's page.
                self.assertEqual(list(server["scopes"]), [])
        body = encode_client_registration(CALLBACK, [])
        self.assertEqual(json.loads(body), REGISTRATION)

    def test_core_refuses_a_registration_response_beyond_its_request(self):
        """Core's own registration-response rules, applied after the POST; synthetic responses.

        No scope is requested, so an echoed scope is refused. What PayPal answers is not
        known: its issuers also list client_secret_basic and client_secret_post, and a
        secret in the answer is refused.
        """
        client = {"client_id": "example-public-client-id"}
        for response, refusal in (
            (client, None),
            (dict(client, grant_types=["authorization_code"]), None),
            (dict(client, scope="openid"), "client_setup_registration_scope_mismatch"),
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
            for environment, (resource, issuer, _, _) in ENVIRONMENTS.items():
                with self.subTest(environment=environment, response=sorted(response)):

                    def parse(response=response, resource=resource, issuer=issuer):
                        return parse_client_setup_result(
                            role="registration",
                            source_uri=issuer + "/register",
                            status=201,
                            body=json.dumps(response).encode(),
                            endpoint=resource,
                            callback_uri=CALLBACK,
                            metadata={"scopes": [], "supports_refresh": True},
                        )

                    if refusal is None:
                        self.assertEqual(parse()["client_id"], client["client_id"])
                    else:
                        with self.assertRaisesRegex(ValueError, "^" + refusal + "$"):
                            parse()

    def test_core_refuses_one_environments_documents_for_the_other(self):
        for environment, (resource, issuer, resource_body, _) in ENVIRONMENTS.items():
            _, other_issuer, other_resource_body, other_issuer_body = ENVIRONMENTS[
                OTHER[environment]
            ]
            with self.subTest(environment=environment, role="protected_resource"):
                answers = {
                    ("POST", resource): (401, b"", None),
                    ("GET", metadata_uri(resource)): (200, other_resource_body, None),
                }
                with self.assertRaisesRegex(ValueError, "^oauth_metadata_resource_mismatch$"):
                    core_discovery("protected_resource", resource, answers, endpoint=resource)
            with self.subTest(environment=environment, role="authorization_server"):
                answers = {("GET", issuer_metadata_uri(issuer)): (200, other_issuer_body, None)}
                with self.assertRaisesRegex(ValueError, "^oauth_metadata_issuer_mismatch$"):
                    core_discovery("authorization_server", issuer, answers, endpoint=resource)
            with self.subTest(environment=environment, role="client_setup"):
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

    def test_the_adapter_refuses_every_cross_environment_mix(self):
        for environment, (resource, issuer, resource_body, issuer_body) in ENVIRONMENTS.items():
            other_resource, other_issuer, _, _ = ENVIRONMENTS[OTHER[environment]]
            with self.subTest(environment=environment):
                # A resource naming the other environment's issuer, or both issuers.
                for servers in ([other_issuer], [issuer, other_issuer], [other_issuer, issuer]):
                    self.assert_refused(
                        changed(resource_body, authorization_servers=servers),
                        "protected_resource",
                        resource_evidence(resource),
                    )
                # The other environment's resource with this environment's issuer.
                self.assert_refused(
                    changed(resource_body, resource=other_resource),
                    "protected_resource",
                    resource_evidence(other_resource),
                )
                # This environment's issuer with any one of the other environment's endpoints.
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
                # The other environment's issuer with this environment's endpoints.
                self.assert_refused(
                    changed(issuer_body, issuer=other_issuer),
                    "authorization_server",
                    issuer_evidence(other_issuer, endpoint=resource),
                )

    def test_paypals_other_served_paths_are_refused(self):
        for url, body in OTHER_PAYPAL_RESOURCES.items():
            with self.subTest(resource=url):
                self.assertEqual(digest(body), OTHER_CAPTURED[url])
                answers = {
                    ("POST", url): (401, b"", challenge(url)),
                    ("GET", metadata_uri(url)): (200, body, None),
                }
                # Core's own discovery accepts PayPal's document for its own URL ...
                _, _, evidence, _ = core_discovery("protected_resource", url, answers, endpoint=url)
                # ... and the adapter refuses it.
                self.assert_refused(body, "protected_resource", evidence)

    def test_only_each_environments_exact_server_url_is_admitted(self):
        """Core's resource/endpoint fence admits each Server URL with a trailing slash and
        every path below it, at client setup and at sign-in."""
        for environment, (resource, issuer, body, _) in ENVIRONMENTS.items():
            other_resource, other_issuer, _, _ = ENVIRONMENTS[OTHER[environment]]
            for endpoint in (resource + "/", resource + "/example"):
                for label, identifier, answer in (
                    ("setup, challenged", endpoint, challenge(resource)),
                    ("sign-in, challenged", resource, challenge(resource)),
                    ("sign-in, unchallenged", resource, None),
                ):
                    with self.subTest(environment=environment, endpoint=endpoint, probe=label):
                        answers = {
                            ("POST", endpoint): (401, b"", answer),
                            ("GET", metadata_uri(resource)): (200, body, None),
                        }
                        status, served, evidence, _ = core_discovery(
                            "protected_resource", identifier, answers, endpoint=endpoint
                        )
                        sent = request(served, "protected_resource", evidence)
                        # Core admits the environment's real document for this Server URL ...
                        self.assertEqual((status, served), (200, body))
                        self.assertEqual(
                            sent.payload["document"]["discovery"]["endpoint"], endpoint
                        )
                        # ... and the adapter refuses it.
                        with self.assertRaisesRegex(
                            ValueError, "^paypal_oauth_metadata_unexpected$"
                        ):
                            provider.normalize_oauth_public_metadata(sent)
            # Every other Server URL is refused, through Core's types where Core admits the
            # document for it, and without them; the other environment's among them.
            host = urlsplit(resource).netloc
            for endpoint in (
                resource + "/",
                resource + "/example",
                issuer + "/",
                issuer + "/mcp",
                issuer + "/sse",
                issuer + "/http-example",
                other_resource,
                other_issuer + "/",
                "https://evil.example/http",
                "https://" + host.upper() + "/http",
                "https://" + host + ":443/http",
                "http://" + host + "/http",
            ):
                with self.subTest(environment=environment, endpoint=endpoint):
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
                    "other environment",
                    replaced(base, ("document", "discovery", "endpoint"), other_resource),
                ),
            ):
                with (
                    self.subTest(environment=environment, label=label),
                    self.assertRaisesRegex(ValueError, "^paypal_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_registration_endpoint_is_exact_when_advertised(self):
        for environment, (resource, issuer, _, issuer_body) in ENVIRONMENTS.items():
            evidence = issuer_evidence(issuer, endpoint=resource)
            with self.subTest(environment=environment):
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
                issuer + "/v1/register",
                "https://api-m.paypal.com/register",
                "https://evil.example/register",
                "https://" + urlsplit(issuer).netloc + ":8443/register",
            ):
                with self.subTest(environment=environment, registration=address):
                    self.assert_refused(
                        changed(issuer_body, registration_endpoint=address),
                        "authorization_server",
                        evidence,
                    )

    def test_any_other_resource_is_refused(self):
        for url in (
            "https://evil.example/http",
            "https://mcp.paypal.com.evil.example/http",
            "https://mcp.sandbox.paypal.com.evil.example/http",
            "https://evilmcp.paypal.com/http",
            "https://mcp.paypal.com.example/http",
            "https://api-m.paypal.com/http",
            "https://api-m.sandbox.paypal.com/http",
            "https://www.paypal.com/http",
            "https://www.sandbox.paypal.com/http",
            "https://mcp.stripe.com",
            PRODUCTION_ISSUER,
            PRODUCTION_ISSUER + "/",
            PRODUCTION_ISSUER + "/mcp",
            PRODUCTION_ISSUER + "/sse",
            SANDBOX_ISSUER,
            SANDBOX_ISSUER + "/mcp",
            SANDBOX_ISSUER + "/sse",
            PRODUCTION_RESOURCE + "/",
            SANDBOX_RESOURCE + "/",
            PRODUCTION_RESOURCE + "?x=1",
            "https://MCP.paypal.com/http",
            "https://mcp.SANDBOX.paypal.com/http",
            "https://mcp.paypal.com/HTTP",
            "https://mcp.paypal.com:8443/http",
            "https://mcp.paypal.com:443/http",
            "http://mcp.paypal.com/http",
            "http://mcp.sandbox.paypal.com/http",
        ):
            for environment, (resource, _, resource_body, _) in ENVIRONMENTS.items():
                with self.subTest(resource=url, environment=environment):
                    body = changed(resource_body, resource=url)
                    # Discovered from that URL and from the environment's real one, so that
                    # the endpoint pin alone cannot account for the refusal.
                    for evidence in (
                        resource_evidence(url, endpoint=url),
                        resource_evidence(resource),
                    ):
                        self.assert_refused(body, "protected_resource", evidence)

    def test_only_each_environments_one_issuer_is_admitted_for_its_resource(self):
        for environment, (resource, issuer, resource_body, _) in ENVIRONMENTS.items():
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
                ["https://api-m.paypal.com"],
                ["https://www.paypal.com"],
                ["http://" + netloc],
                [issuer + "/oauth"],
                [resource],
            ):
                with self.subTest(environment=environment, servers=servers):
                    body = changed(resource_body, authorization_servers=servers)
                    self.assert_refused(body, "protected_resource", resource_evidence(resource))

    def test_only_paypals_two_issuers_and_their_exact_endpoints_are_admitted(self):
        for environment, (resource, issuer, _, issuer_body) in ENVIRONMENTS.items():
            netloc = urlsplit(issuer).netloc
            for other in (
                "https://evil.example",
                "https://" + netloc + ".evil.example",
                "https://evil" + netloc,
                issuer + "/",
                "https://" + netloc.upper(),
                "https://" + netloc + ":443",
                "https://" + netloc + ":8443",
                "https://api-m.paypal.com",
                "https://www.paypal.com",
                "http://" + netloc,
                resource,
            ):
                with self.subTest(environment=environment, issuer=other):
                    # Moved with its endpoints, and alone with PayPal's own endpoints kept.
                    for body in (moved(issuer_body, other), changed(issuer_body, issuer=other)):
                        self.assert_refused(
                            body, "authorization_server", issuer_evidence(other, endpoint=resource)
                        )
            for field, value in (
                ("authorization_endpoint", "https://evil.example/authorize"),
                ("authorization_endpoint", "https://" + netloc + ".evil.example/authorize"),
                ("authorization_endpoint", "https://www.paypal.com/signin/authorize"),
                ("authorization_endpoint", issuer + "/oauth/authorize"),
                ("authorization_endpoint", issuer + "/authorize/"),
                ("authorization_endpoint", issuer + "/authorize?prompt=consent"),
                ("authorization_endpoint", "https://" + netloc + ":8443/authorize"),
                ("authorization_endpoint", "http://" + netloc + "/authorize"),
                ("token_endpoint", "https://evil.example/token"),
                ("token_endpoint", "https://api-m.paypal.com/v1/oauth2/token"),
                ("token_endpoint", issuer + "/authorize"),
                ("token_endpoint", issuer + "/register"),
                ("token_endpoint", issuer + "/token?x=1"),
                ("token_endpoint", issuer + "/token/"),
                ("token_endpoint", "https://" + netloc + ":8443/token"),
            ):
                with self.subTest(environment=environment, field=field, value=value):
                    body = changed(issuer_body, **{field: value})
                    self.assert_refused(
                        body, "authorization_server", issuer_evidence(issuer, endpoint=resource)
                    )

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # Other vendors' former own types and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.paypal.mcp",
            "ai.branespace.integration.stripe.mcp",
            "ai.branespace.integration.mcp.public",
            "ai.branespace.integration.mcp.static_bearer",
        ):
            with self.subTest(connection_type=connection_type), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(
                    request(
                        SANDBOX_PROTECTED_RESOURCE,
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
                self.assertRaisesRegex(ValueError, "^paypal_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(
                    request(
                        SANDBOX_PROTECTED_RESOURCE,
                        "protected_resource",
                        resource_evidence(),
                        digest=other,
                    )
                )
        for environment, (resource, issuer, resource_body, issuer_body) in ENVIRONMENTS.items():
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
                            environment=environment,
                            role=role,
                            document=base["document"]["metadata_role"],
                        ),
                        self.assertRaisesRegex(ValueError, "^paypal_oauth_metadata_unexpected$"),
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
                    self.subTest(environment=environment, swapped=role),
                    self.assertRaisesRegex(ValueError, "^paypal_oauth_metadata_unexpected$"),
                ):
                    provider.normalize_oauth_public_metadata(
                        raw(body, role, resource_evidence(resource))
                    )
        for invalid in (None, {}, object(), sent):
            with self.subTest(value=type(invalid)), self.assertRaises(ValueError):
                provider.normalize_oauth_public_metadata(invalid)

    def test_malformed_values_raise_value_error_only(self):
        junk = (None, True, 0, "", "http", b"http", [], [0], [None], [["http"]], {}, object())
        junk += (
            [SANDBOX_ISSUER, [SANDBOX_ISSUER]],
            [SANDBOX_ISSUER, {}],
            {SANDBOX_ISSUER: True},
            {SANDBOX_RESOURCE: SANDBOX_ISSUER},
            [SANDBOX_RESOURCE],
            [SANDBOX_ISSUER.encode()],
            (SANDBOX_ISSUER,),
        )
        resources = thawed(
            request(SANDBOX_PROTECTED_RESOURCE, "protected_resource", resource_evidence()).payload
        )
        servers = thawed(
            request(SANDBOX_AUTHORIZATION_SERVER, "authorization_server", issuer_evidence()).payload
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
            adapter.payload["adapter_id"], "ai.branespace.integration.paypal.oauth.public_metadata"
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
