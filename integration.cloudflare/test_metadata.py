"""Cloudflare-only metadata normalization over Cloudflare's real public documents."""

import contextlib
import hashlib
import json
import unittest
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

import cloudflare_mcp as provider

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
RESOURCE = "https://mcp.cloudflare.com/mcp"
ISSUER = "https://mcp.cloudflare.com"
RESOURCE_METADATA = ISSUER + "/.well-known/oauth-protected-resource/mcp"
ISSUER_METADATA = ISSUER + "/.well-known/oauth-authorization-server"

# Captured without credentials from mcp.cloudflare.com on 5 December 2026, by
# unauthenticated GETs of the two documents Core reads. These are the exact
# served bytes, with no final newline.
PROTECTED_RESOURCE = (
    b'{"resource":"https://mcp.cloudflare.com/mcp",'
    b'"authorization_servers":["https://mcp.cloudflare.com"],"scopes_supported":["user:read",'
    b'"account:read"],"bearer_methods_supported":["header"],'
    b'"resource_name":"Cloudflare API MCP Server"}'
)
# The issuer document is served compact; json.dumps with compact separators restores
# it exactly from these values, in served order. It lists 405 scopes.
SCOPE_TEXT = (
    "offline_access user:read account:read access-acct.read access-acct.revoke "
    "access-acct.write access-app.read access-app.revoke access-app.write "
    "access-audit-log.read access-certificate.read access-certificate.write "
    "access-custom-page.read access-custom-page.write access-device-posture.read "
    "access-device-posture.write access-group.read access-group.write access-idp.read "
    "access-idp.write access-key.read access-key.write access-org.read access-org.revoke "
    "access-org.write access-policy-test.read access-policy-test.write access-policy.read "
    "access-policy.write access-population.read access-population.write "
    "access-saml-certificate.read access-saml-certificate.write access-scim-log.read "
    "access-seats.write access-service-token.read access-service-token.write "
    "access-ssh-auditing.read access-ssh-auditing.write access-tag.read access-tag.write "
    "access-users.read access-users.write access.read access.revoke access.write "
    "account-analytics.read account-api-gateway.read account-api-gateway.write "
    "account-api-tokens.write account-custom-asset.read account-custom-asset.write "
    "account-custom-error-rules.read account-custom-error-rules.write "
    "account-custom-pages.read account-custom-pages.write account-disable-esc.read "
    "account-disable-esc.write account-dns-settings.read account-dns-settings.write "
    "account-firewall-access-rules.read account-firewall-access-rules.write account-logs.read "
    "account-logs.write account-rule-lists.read account-rule-lists.write "
    "account-rulesets.read account-rulesets.write account-security-center-insights.read "
    "account-security-center-insights.write account-security-center-partner-integrations.read "
    "account-security-center-partner-integrations.write account-settings.read "
    "account-settings.write account-ssl-and-certificates.read "
    "account-ssl-and-certificates.write account-waf.read account-waf.write "
    "account-waiting-rooms.read address-maps.read address-maps.write agent-memory.write "
    "agw.read agw.run agw.write ai-model.read ai-model.write ai-search.index "
    "ai-search.metadata_read ai-search.read ai-search.run ai-search.write ai.read ai.write "
    "aiaudit.read aiaudit.write aig.metadata_read aig.read aig.run aig.write analytics.read "
    "api-gateway.read api-gateway.write apps.write argotunnel.read argotunnel.write "
    "artifacts.read artifacts.write bot-management-feedback.read "
    "bot-management-feedback.write bot-management.read bot-management.write "
    "browser-rendering.read browser-rendering.write cache-settings.read cache-settings.write "
    "cache.purge calls.read calls.write casb.read casb.write cf-agents.read cf-agents.write "
    "cfspeed.read cfspeed.write challenge-widgets.read challenge-widgets.write "
    "chinanetwork-steering.read chinanetwork-steering.write cloud-connector.read "
    "cloud-connector.write cloud-email-security.read cloud-email-security.write "
    "cloudchamber.read cloudchamber.write cloudforce-one.read cloudforce-one.write "
    "config-settings.read config-settings.write connectivity-directory.admin "
    "connectivity-directory.bind connectivity-directory.read constellation.read "
    "constellation.write containers.read containers.write custom-errors.read "
    "custom-errors.write custom-pages.read custom-pages.write cws.read cws.write "
    "d1.metadata_read d1.read d1.write ddos-botnet-feed.read ddos-botnet-feed.write "
    "ddos-protection.read ddos-protection.write dls.read dls.write dns-firewall.read "
    "dns-firewall.write dns-view.read dns-view.write dns.read dns.write "
    "domain-page-shield.read domain-page.shield dynamic-redirect.read dynamic-redirect.write "
    "email-routing-account-rule.read email-routing-address.read email-routing-address.write "
    "email-routing-rule.read email-routing-rule.write email-routing-suppression.read "
    "email-routing-suppression.write email-security-dmarcreports.read "
    "email-security-dmarcreports.write email-sending.read email-sending.write fbm.admin "
    "fbm.read fbm.write field-extractor.read field-extractor.write firewall-for-ai.read "
    "firewall-for-ai.write firewall-services.read firewall-services.write flagship.evaluate "
    "flagship.read flagship.write fraud-detection-pii.read fraud-detection.read "
    "fraud-detection.write fraud-events.write fraud-feedback.read fraud-feedback.write "
    "healthcheck.read healthcheck.write http-applications.read http-applications.write "
    "http-ddos-managed-ruleset.read http-ddos-managed-ruleset.write images.metadata_read "
    "images.read images.write integration.write intel.read intel.write iot.read iot.write "
    "ip-prefix-bgp-on-demand.read ip-prefix-bgp-on-demand.write ip-prefix.read "
    "ip-prefix.write k2.consume k2.produce k2.read k2.write l4-ddos-managed-ruleset.read "
    "l4-ddos-managed-ruleset.write load-balancers-account.read load-balancers-account.write "
    "load-balancers.read load-balancers.write load-balancing-monitors-and-pools.read "
    "load-balancing-monitors-and-pools.write logs.read logs.write magic-firewall.read "
    "magic-firewall.write magic-transit.read magic-transit.write magic-wan.read "
    "magic-wan.write managed-headers.read managed-headers.write mass-url-redirects.read "
    "mass-url-redirects.write mcp-portals.read mcp-portals.write memberships.read "
    "memberships.write messaging.edit messaging.metadata_read messaging.read moq.read "
    "moq.write notifications.read notifications.write origin.read origin.write "
    "page-rules.read page-rules.write page-shield.read page.read page.shield page.write "
    "pages.metadata_read payments-gateway.read payments-gateway.write pcaps-api.read "
    "pcaps-api.write pipelines.read pipelines.send pipelines.write precursor.read "
    "precursor.write pubsub.read pubsub.write query-cache.read query-cache.write "
    "queues.metadata_read queues.read queues.write r2-catalog-sql.read r2-catalog.read "
    "r2-catalog.write radar.read rag.read rag.run rag.write realtime.admin realtime.read "
    "realtime.write registrar-domains.admin registrar-domains.read "
    "registrar-sandbox-domains.admin registrar-sandbox-domains.read "
    "reports-application-security-report.read request-tracer.read resource-library.read "
    "resource-library.write resource-sharing.read response-compression.read "
    "response-compression.write sanitize.read sanitize.write scim-provisioning.write "
    "secrets-store.read secrets-store.write select-configuration.read "
    "select-configuration.write snippets.read snippets.write ssl-and-certificates.read "
    "ssl-and-certificates.write stream.metadata_read stream.read stream.write tag.read "
    "tag.write teams-cds-compute-account.read teams-cds-compute-account.write "
    "teams-connector-cloudflared.monitoring teams-connector-cloudflared.read "
    "teams-connector-cloudflared.write teams-connector-warp.read teams-connector-warp.write "
    "teams-connectors.read teams-connectors.write teams-dex.read teams-dex.write "
    "teams-networks.read teams-networks.write teams-pii.read teams-resilience.read "
    "teams-resilience.write teams-secure.location teams.read teams.report teams.write "
    "transform-rules.read transform-rules.write trust-and-safety.read trust-and-safety.write "
    "url-scanner.read url-scanner.write user-details.read user-details.write vectorize.read "
    "vectorize.write waiting-rooms.read waiting-rooms.write web3-hostnames.read "
    "web3-hostnames.write websearch.metadata_read websearch.read websearch.run "
    "websearch.write workers-ci.read workers-ci.write workers-kv-storage.metadata_read "
    "workers-kv-storage.read workers-kv-storage.write workers-observability-telemetry.write "
    "workers-observability.read workers-observability.write workers-r2-bucket-item.read "
    "workers-r2-bucket-item.write workers-r2.metadata_read workers-r2.read workers-r2.write "
    "workers-routes.read workers-routes.write workers-scripts.admin "
    "workers-scripts.content_read workers-scripts.edit workers-scripts.metadata_read "
    "workers-scripts.read workers-scripts.write workers-tail.read workers_ai.metadata_read "
    "zaraz.edit zaraz.read zaraz.write zone-access.read zone-access.revoke zone-access.write "
    "zone-custom-asset.read zone-custom-asset.write zone-disable-esc.read "
    "zone-disable-esc.write zone-dns-settings.read zone-dns-settings.write "
    "zone-observability.read zone-observability.write zone-security-center-insights.read "
    "zone-security-center-insights.write zone-security-center-partner-assets.read "
    "zone-settings.read zone-settings.write zone-transform-rules.read "
    "zone-transform-rules.write zone-versioning.read zone-versioning.write zone-waf.read "
    "zone-waf.write zone.read zone.write billing:read billing:write"
)
SCOPES = SCOPE_TEXT.split()
AUTHORIZATION_SERVER = json.dumps(
    {
        "issuer": "https://mcp.cloudflare.com",
        "authorization_endpoint": "https://mcp.cloudflare.com/authorize",
        "token_endpoint": "https://mcp.cloudflare.com/token",
        "protected_resources": ["https://mcp.cloudflare.com/mcp"],
        "registration_endpoint": "https://mcp.cloudflare.com/register",
        "scopes_supported": SCOPES,
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": [
            "client_secret_basic",
            "client_secret_post",
            "none",
            "private_key_jwt",
        ],
        "token_endpoint_auth_signing_alg_values_supported": ["RS256", "ES256"],
        "revocation_endpoint": "https://mcp.cloudflare.com/token",
        "code_challenge_methods_supported": ["S256"],
        "authorization_response_iss_parameter_supported": True,
        "client_id_metadata_document_supported": True,
    },
    separators=(",", ":"),
).encode()
# The sha256 of each served body, as captured.
CAPTURED = {
    PROTECTED_RESOURCE: "sha256:db5e479bb0e41f6d8ed1edf3c0215fdc48b7fc8ba7dff4af13bfc6abefce9873",
    AUTHORIZATION_SERVER: "sha256:fd114fb3f158c6c9abad3cfa33a893cf575e77e13419b9559d514d733943ee58",
}
# Cloudflare's 401 challenge on 5 December 2026, to an unauthenticated POST of an
# initialize request; Core's probe posts tools/list instead. The body is not used.
CHALLENGE = (
    'Bearer realm="OAuth", resource_metadata="' + RESOURCE_METADATA + '", '
    'scope="user:read account:read"'
)
RESOURCE_ANSWERS = {
    ("POST", RESOURCE): (401, b"", CHALLENGE),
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
    """Cloudflare's issuer document moved to another issuer, its endpoints kept in step."""
    return changed(
        AUTHORIZATION_SERVER,
        issuer=issuer,
        authorization_endpoint=issuer + "/authorize",
        token_endpoint=issuer + "/token",
        registration_endpoint=issuer + "/register",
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
            with self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"):
                provider.normalize_oauth_public_metadata(value)

    def test_cloudflares_real_exchange_passes_through_core_discovery_unchanged(self):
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
                    with self.assertRaisesRegex(
                        ValueError, "^cloudflare_oauth_metadata_unexpected$"
                    ):
                        provider.normalize_oauth_public_metadata(bare)
                else:
                    self.assert_admitted(bare)
        _, _, evidence, _ = core_discovery("protected_resource", RESOURCE, RESOURCE_ANSWERS)
        self.assertEqual(
            thawed(evidence["challenge"]),
            {"resource_metadata": RESOURCE_METADATA, "scopes": ["account:read", "user:read"]},
        )
        self.assertEqual(len(SCOPES), 405)

    def test_core_client_setup_names_only_cloudflares_challenged_scopes(self):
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
        self.assertEqual(server["authorization_endpoint"], ISSUER + "/authorize")
        self.assertEqual(server["token_endpoint"], ISSUER + "/token")
        self.assertEqual(server["registration_endpoint"], ISSUER + "/register")
        self.assertIs(server["client_metadata_document_supported"], True)
        self.assertIs(server["supports_refresh"], True)
        # Core adds offline_access to a named request when refresh is allowed.
        self.assertIs(server["offline_access_supported"], True)
        # A named request carries the two scopes Cloudflare's challenge names: reading the
        # user and the account list, nothing else.
        self.assertEqual(list(server["scopes"]), ["account:read", "user:read"])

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
                    # Core admits Cloudflare's real document, from its own location, for this
                    # Server URL ...
                    self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                    self.assertEqual(sent.payload["document"]["discovery"]["endpoint"], endpoint)
                    self.assertEqual(sent.payload["document"]["source_uri"], RESOURCE_METADATA)
                    # ... and the adapter refuses it.
                    with self.assertRaisesRegex(
                        ValueError, "^cloudflare_oauth_metadata_unexpected$"
                    ):
                        provider.normalize_oauth_public_metadata(sent)
        # Every other Server URL is refused, through Core's types where Core admits the
        # document for it, and without them.
        for endpoint in (
            RESOURCE + "/",
            RESOURCE + "/example",
            ISSUER + "/",
            ISSUER + "/sse",
            ISSUER + "/mcp-example",
            "https://bindings.mcp.cloudflare.com/mcp",
            "https://observability.mcp.cloudflare.com/mcp",
            "https://evil.example/mcp",
            "https://MCP.cloudflare.com/mcp",
            "https://mcp.cloudflare.com:443/mcp",
            "http://mcp.cloudflare.com/mcp",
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
                self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"),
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
                # Core admits Cloudflare's real document from that location ...
                self.assertEqual((status, body), (200, PROTECTED_RESOURCE))
                self.assertEqual(sent.payload["document"]["source_uri"], location)
                # ... and the adapter refuses it.
                with self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"):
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
        with self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"):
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
                self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"),
            ):
                provider.normalize_oauth_public_metadata(unvalidated(sent))

    def test_registration_endpoint_is_exact_when_advertised(self):
        signed = request(AUTHORIZATION_SERVER, "authorization_server", issuer_evidence())
        self.assertEqual(
            signed.payload["document"]["public_document"]["registration_endpoint"],
            ISSUER + "/register",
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
            ISSUER + "/register/",
            ISSUER + "/oauth/register",
            "https://bindings.mcp.cloudflare.com/register",
            "https://evil.example/register",
            "https://mcp.cloudflare.com:8443/register",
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
            "https://mcp.cloudflare.com.evil.example/mcp",
            "https://evilmcp.cloudflare.com/mcp",
            "https://bindings.mcp.cloudflare.com/mcp",
            "https://observability.mcp.cloudflare.com/mcp",
            "https://docs.mcp.cloudflare.com/mcp",
            "https://api.cloudflare.com/client/v4",
            "https://mcp.stripe.com",
            ISSUER,
            ISSUER + "/",
            ISSUER + "/sse",
            RESOURCE + "/",
            "https://MCP.cloudflare.com/mcp",
            "https://mcp.cloudflare.com:8443/mcp",
            "https://mcp.cloudflare.com:443/mcp",
            "http://mcp.cloudflare.com/mcp",
            RESOURCE + "?codemode=false",
        ):
            with self.subTest(resource=url):
                body = changed(PROTECTED_RESOURCE, resource=url)
                # Discovered from that URL and from the real one, so that the endpoint pin
                # alone cannot account for the refusal.
                for endpoint in (url, RESOURCE):
                    evidence = resource_evidence(endpoint=endpoint)
                    self.assert_refused(body, "protected_resource", evidence)
        # A product server's own document, which names its own issuer.
        product = "https://bindings.mcp.cloudflare.com"
        body = changed(
            PROTECTED_RESOURCE, resource=product + "/mcp", authorization_servers=[product]
        )
        self.assert_refused(
            body, "protected_resource", resource_evidence(endpoint=product + "/mcp")
        )

    def test_only_cloudflares_one_issuer_is_admitted_for_the_resource(self):
        for servers in (
            [],
            ["https://evil.example"],
            [ISSUER, "https://evil.example"],
            ["https://evil.example", ISSUER],
            [ISSUER, ISSUER + "/"],
            [ISSUER + "/"],
            ["https://MCP.cloudflare.com"],
            ["https://mcp.cloudflare.com:443"],
            ["https://mcp.cloudflare.com.evil.example"],
            ["https://bindings.mcp.cloudflare.com"],
            ["https://dash.cloudflare.com"],
            ["https://api.cloudflare.com"],
            ["http://mcp.cloudflare.com"],
            [RESOURCE],
        ):
            with self.subTest(servers=servers):
                body = changed(PROTECTED_RESOURCE, authorization_servers=servers)
                self.assert_refused(body, "protected_resource", resource_evidence())

    def test_only_cloudflares_issuer_and_its_exact_endpoints_are_admitted(self):
        for issuer in (
            "https://evil.example",
            "https://mcp.cloudflare.com.evil.example",
            "https://evilmcp.cloudflare.com",
            ISSUER + "/",
            "https://MCP.cloudflare.com",
            "https://mcp.cloudflare.com:443",
            "https://mcp.cloudflare.com:8443",
            "https://bindings.mcp.cloudflare.com",
            "https://dash.cloudflare.com",
            "http://mcp.cloudflare.com",
            RESOURCE,
        ):
            with self.subTest(issuer=issuer):
                # Moved with its endpoints, and alone with Cloudflare's own endpoints kept.
                for body in (moved(issuer), changed(AUTHORIZATION_SERVER, issuer=issuer)):
                    self.assert_refused(body, "authorization_server", issuer_evidence(issuer))
        for field, value in (
            ("authorization_endpoint", "https://evil.example/authorize"),
            ("authorization_endpoint", "https://mcp.cloudflare.com.evil.example/authorize"),
            ("authorization_endpoint", "https://dash.cloudflare.com/oauth2/auth"),
            ("authorization_endpoint", "https://bindings.mcp.cloudflare.com/authorize"),
            ("authorization_endpoint", ISSUER + "/oauth/authorize"),
            ("authorization_endpoint", ISSUER + "/authorize/"),
            ("authorization_endpoint", ISSUER + "/authorize?prompt=consent"),
            ("authorization_endpoint", "https://mcp.cloudflare.com:8443/authorize"),
            ("authorization_endpoint", "http://mcp.cloudflare.com/authorize"),
            ("token_endpoint", "https://evil.example/token"),
            ("token_endpoint", "https://dash.cloudflare.com/oauth2/token"),
            ("token_endpoint", ISSUER + "/authorize"),
            ("token_endpoint", ISSUER + "/token?x=1"),
            ("token_endpoint", ISSUER + "/token/"),
            ("token_endpoint", "https://mcp.cloudflare.com:8443/token"),
        ):
            with self.subTest(field=field, value=value):
                body = changed(AUTHORIZATION_SERVER, **{field: value})
                self.assert_refused(body, "authorization_server", issuer_evidence())

    def test_other_roles_connection_types_and_untyped_input_are_refused(self):
        # Other vendors' former own types and the generic non-OAuth types.
        for connection_type in (
            "ai.branespace.integration.cloudflare.mcp",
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
                self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"),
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
                    self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"),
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
                self.assertRaisesRegex(ValueError, "^cloudflare_oauth_metadata_unexpected$"),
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
            "ai.branespace.integration.cloudflare.oauth.public_metadata",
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
