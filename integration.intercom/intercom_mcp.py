"""Intercom's official remote MCP servers as an OAuth Agent tool source; inert until used.

The plugin declares no connection type. Registration declares one pure
public-metadata adapter for MCP Connections' generic OAuth connection type,
ai.branespace.integration.mcp.oauth. The user selects it for sign-in, and for
dynamic client registration when that client setup method is chosen. When
selected, it admits exactly two servers, each with its own issuer: the US server
https://mcp.intercom.com/mcp with https://mcp.intercom.com, and the EU server
https://mcp.eu.intercom.com/mcp with https://mcp.eu.intercom.com. Each server is
discovered from exactly its own Server URL and read from its RFC 9728 location.
Each issuer must name its own exact authorization and token endpoints, and its
registration endpoint when advertised. A resource naming the other region's
issuer, a document discovered from the other region's Server URL, or an
issuer naming the other region's endpoints, is refused, as are Intercom's older
/sse endpoints.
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

PLUGIN_ID = "ai.branespace.integration.intercom"
# MCP Connections owns the generic "MCP with OAuth" connection type.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that type's declaration in MCP Connections 0.1.0; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
# Each region's protected resource and the one issuer it must name.
SERVERS = {
    "https://mcp.intercom.com/mcp": "https://mcp.intercom.com",
    "https://mcp.eu.intercom.com/mcp": "https://mcp.eu.intercom.com",
}
# Each resource's RFC 9728 metadata location, where the 5 December 2026 probe read
# its document; the EU server's recorded 401 challenge named its own.
RESOURCE_METADATA = {
    "https://mcp.intercom.com/mcp": (
        "https://mcp.intercom.com/.well-known/oauth-protected-resource/mcp"
    ),
    "https://mcp.eu.intercom.com/mcp": (
        "https://mcp.eu.intercom.com/.well-known/oauth-protected-resource/mcp"
    ),
}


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


def _exactly(value, expected) -> bool:
    return type(value) is str and value == expected


def _protected_resource(public) -> bool:
    resource = public.get("resource")
    if type(resource) is not str or resource not in SERVERS:
        return False
    return _strings(public.get("authorization_servers")) == (SERVERS[resource],)


def _authorization_server(public) -> bool:
    issuer = public.get("issuer")
    if type(issuer) is not str or issuer not in SERVERS.values():
        return False
    endpoints = issuer + "/"
    return (
        _exactly(public.get("authorization_endpoint"), endpoints + "authorize")
        and _exactly(public.get("token_endpoint"), endpoints + "token")
        and (
            "registration_endpoint" not in public
            or _exactly(public["registration_endpoint"], endpoints + "register")
        )
    )


def _intercom_document(document) -> bool:
    """Intercom's two regional resources and issuers only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public = document.get("public_document")
    if not isinstance(public, Mapping):
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        # One connection is exactly the resource its document names, never a path
        # below it, which Core's resource/endpoint fence would admit, nor the other
        # region's server. Its document is read only from that resource's
        # RFC 9728 location, never from another location a 401 challenge names.
        # Core attaches this discovery evidence to every protected-resource
        # document, at client setup and at sign-in.
        resource, discovery = public.get("resource"), document.get("discovery")
        return (
            _protected_resource(public)
            and _exactly(document.get("source_uri"), RESOURCE_METADATA[resource])
            and isinstance(discovery, Mapping)
            and _exactly(discovery.get("endpoint"), resource)
        )
    if role == "authorization_server":
        return _authorization_server(public)
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to Intercom; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("intercom_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or payload.get("connection_type_declaration_digest") != CONNECTION_TYPE_DIGEST
        or not _intercom_document(payload.get("document"))
    ):
        raise ValueError("intercom_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
