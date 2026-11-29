"""Zapier MCP as an OAuth Agent tool source; inert until used.

This plugin declares no connection type. Registration declares one pure
public-metadata adapter for the generic MCP OAuth connection type,
ai.branespace.integration.mcp.oauth, which MCP Connections owns. Core offers it
at sign-in next to that plugin's own unpinned adapter, and the user chooses
one. This adapter admits exactly Zapier's single MCP endpoint,
https://mcp.zapier.com/api/v1/connect, and only Zapier's own issuer,
https://mcp.zapier.com, with its exact authorization, token and registration
endpoints; neither may advertise a scope beyond openid, profile and email.
Core's client setup registers without any adapter, and Core also requests the
scopes chosen there. No network, credential, source, gateway, default
connection or permission is supplied here.
"""

from collections.abc import Mapping, Sequence

from branespace.plugin_api.contracts.connection_authorization_oauth_v1 import (
    OAUTH_AUTHORIZATION_PROFILE_ID,
    OAUTH_PUBLIC_METADATA_ADAPTER_SCHEMA_ID,
    OAUTH_PUBLIC_METADATA_MEMBRANE_ID,
    OAUTH_PUBLIC_METADATA_MEMBRANE_REVISION,
    OAUTH_PUBLIC_METADATA_REQUEST_SCHEMA_DIGEST,
    OAUTH_PUBLIC_METADATA_RESULT_SCHEMA_DIGEST,
    STANDARD_OAUTH_AUTHORIZATION_PROFILE,
    OAuthPublicMetadataAdapter,
    OAuthPublicMetadataRequest,
    OAuthPublicMetadataResult,
    oauth_metadata_runtime_contribution_digest,
)

PLUGIN_ID = "ai.branespace.integration.zapier"
# The generic MCP OAuth type from MCP Connections 0.1.0 (owner decision 2026-11-29).
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that type's declaration; a test recomputes it from integration.mcp.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
ZAPIER = "https://mcp.zapier.com"
ENDPOINT = ZAPIER + "/api/v1/connect"
PROTECTED_RESOURCE_METADATA = ZAPIER + "/.well-known/oauth-protected-resource/api/v1/connect"
AUTHORIZATION_SERVER_METADATA = (
    ZAPIER + "/.well-known/oauth-authorization-server",
    ZAPIER + "/.well-known/openid-configuration",
)
AUTHORIZATION_ENDPOINT = ZAPIER + "/oauth/authorize"
TOKEN_ENDPOINT = ZAPIER + "/api/v1/oauth/token"
REGISTRATION_ENDPOINT = ZAPIER + "/api/v1/oauth/register"
# The ceiling for advertised scopes: what Zapier advertised on 27 November 2026 (see AGENTS.md).
SCOPES = frozenset(("openid", "profile", "email"))


def oauth_metadata_adapter():
    fields = {
        "adapter_id": PLUGIN_ID + ".oauth.public_metadata",
        "adapter_plugin_id": PLUGIN_ID,
        "connection_type_owner_plugin_id": CONNECTION_TYPE_OWNER,
        "connection_type_id": CONNECTION_TYPE,
        "connection_type_declaration_digest": CONNECTION_TYPE_DIGEST,
        "authorization_profile_id": OAUTH_AUTHORIZATION_PROFILE_ID,
        "authorization_profile_digest": STANDARD_OAUTH_AUTHORIZATION_PROFILE.digest,
        "membrane_id": OAUTH_PUBLIC_METADATA_MEMBRANE_ID,
        "membrane_revision": OAUTH_PUBLIC_METADATA_MEMBRANE_REVISION,
        "request_schema_digest": OAUTH_PUBLIC_METADATA_REQUEST_SCHEMA_DIGEST,
        "result_schema_digest": OAUTH_PUBLIC_METADATA_RESULT_SCHEMA_DIGEST,
        "runtime_contribution_id": PLUGIN_ID + ".oauth.public_metadata.runtime",
    }
    return OAuthPublicMetadataAdapter(
        {
            "schema_id": OAUTH_PUBLIC_METADATA_ADAPTER_SCHEMA_ID,
            "schema_version": 1,
            **fields,
            "runtime_contribution_digest": oauth_metadata_runtime_contribution_digest(fields),
        }
    )


def _strings(value):
    """A JSON array of strings as a tuple; None for anything else, which is refused."""
    if isinstance(value, str | bytes | bytearray) or not isinstance(value, Sequence):
        return None
    items = tuple(value)
    return items if all(type(item) is str for item in items) else None


def _protected_resource(public, source_uri, discovery):
    if not isinstance(discovery, Mapping):
        return False
    challenge = discovery.get("challenge")
    if challenge is None:
        challenge = {}
    if not isinstance(challenge, Mapping):
        return False
    advertised = _strings(public.get("scopes_supported"))
    # Core requests a challenge's scopes instead of scopes_supported when it names any.
    requested = _strings(challenge["scopes"]) if "scopes" in challenge else advertised
    return (
        source_uri == PROTECTED_RESOURCE_METADATA
        and public.get("resource") == ENDPOINT
        and _strings(public.get("authorization_servers")) == (ZAPIER,)
        # Named and within the ceiling. This limits only what the metadata asks for:
        # Core also requests the scopes chosen during client setup, unseen here.
        and all(
            scopes is not None and len(scopes) > 0 and SCOPES.issuperset(scopes)
            for scopes in (advertised, requested)
        )
        # One connection is exactly Zapier's endpoint, never a path below or above it.
        and discovery.get("endpoint") == ENDPOINT
    )


def _authorization_server(public, source_uri):
    # Core adds offline_access to a refresh-enabled sign-in when the issuer lists it.
    advertised = _strings(public.get("scopes_supported", ()))
    return (
        source_uri in AUTHORIZATION_SERVER_METADATA
        and public.get("issuer") == ZAPIER
        and public.get("authorization_endpoint") == AUTHORIZATION_ENDPOINT
        and public.get("token_endpoint") == TOKEN_ENDPOINT
        and public.get("registration_endpoint", REGISTRATION_ENDPOINT) == REGISTRATION_ENDPOINT
        and advertised is not None
        and SCOPES.issuperset(advertised)
    )


def _zapier_document(document) -> bool:
    """Zapier's own protected resource and issuer only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public, source_uri = document.get("public_document"), document.get("source_uri")
    if not isinstance(public, Mapping) or type(source_uri) is not str:
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        return _protected_resource(public, source_uri, document.get("discovery"))
    if role == "authorization_server":
        return _authorization_server(public, source_uri)
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to Zapier; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("zapier_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or payload.get("connection_type_declaration_digest") != CONNECTION_TYPE_DIGEST
        or not _zapier_document(payload.get("document"))
    ):
        raise ValueError("zapier_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
