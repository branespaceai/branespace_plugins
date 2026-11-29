"""Atlassian's official Rovo MCP Server as an OAuth Agent tool source; inert until used.

Registration declares one pure public-metadata adapter for the generic
"MCP with OAuth" connection type that MCP Connections owns; this plugin
declares no connection type of its own. At sign-in, when chosen, the adapter
admits only Atlassian's v2 MCP resource, https://mcp.atlassian.com/v2/mcp,
read from that server's own metadata document for exactly that endpoint, and
the one Atlassian authorization server that document names, with its exact
endpoints. No customer site is pinned: the user picks the site at Atlassian.
Core also offers MCP Connections' generic adapter for the same type, which
does not pin Atlassian. Core's client setup reads metadata and registers a
client before sign-in without calling any adapter. No network, credential,
client, source, gateway, default connection or permission is supplied here.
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

PLUGIN_ID = "ai.branespace.integration.atlassian"
# The generic OAuth MCP connection type declared by MCP Connections 0.1.0.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that declaration in integration.mcp/plugin.json; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
# Atlassian's v2 server and its RFC 9728 document. The v1 server publishes no
# such document, so Core cannot discover its sign-in; this adapter refuses it.
MCP = "https://mcp.atlassian.com"
RESOURCE = MCP + "/v2/mcp"
RESOURCE_METADATA = MCP + "/.well-known/oauth-protected-resource/v2/mcp"
# The one authorization server that document names, as served on 29 November 2026.
AUTH = "https://auth.atlassian.com"
ISSUER_ID = "VCeDsk8ZHncYF1g234fKtc4lNipbBhu3"
ISSUER = AUTH + "/" + ISSUER_ID
# Core's RFC 8414 and OpenID Connect candidates for that issuer, in Core's order.
ISSUER_METADATA = (
    AUTH + "/.well-known/oauth-authorization-server/" + ISSUER_ID,
    AUTH + "/.well-known/openid-configuration/" + ISSUER_ID,
    ISSUER + "/.well-known/openid-configuration",
)
AUTHORIZATION_ENDPOINT = AUTH + "/authorize"
TOKEN_ENDPOINT = AUTH + "/oauth/token"
REGISTRATION_ENDPOINT = ISSUER + "/dcr/register"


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
    # One connection is exactly Atlassian's v2 endpoint, never a descendant path
    # or a document read from another URI. Core's sign-in always attaches this
    # discovery evidence to a protected-resource document.
    return (
        source_uri == RESOURCE_METADATA
        and isinstance(discovery, Mapping)
        and discovery.get("endpoint") == RESOURCE
        and public.get("resource") == RESOURCE
        and _strings(public.get("authorization_servers")) == (ISSUER,)
    )


def _authorization_server(public, source_uri):
    return (
        public.get("issuer") == ISSUER
        and source_uri in ISSUER_METADATA
        and public.get("authorization_endpoint") == AUTHORIZATION_ENDPOINT
        and public.get("token_endpoint") == TOKEN_ENDPOINT
        # Refuses a foreign registration endpoint when Core normalizes metadata
        # at sign-in. Core's client setup registers before this adapter runs and
        # calls no adapter.
        and public.get("registration_endpoint", REGISTRATION_ENDPOINT) == REGISTRATION_ENDPOINT
    )


def _atlassian_document(document) -> bool:
    """Atlassian's own v2 resource and issuer only; anything else fails closed."""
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
    """The standard no-quirks projection, restricted to Atlassian; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("atlassian_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or not _atlassian_document(payload.get("document"))
    ):
        raise ValueError("atlassian_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
