"""Vercel's official remote MCP server as an OAuth Agent tool source; inert until used.

The plugin declares no connection type. Registration declares one pure
public-metadata adapter for MCP Connections' generic OAuth connection type,
ai.branespace.integration.mcp.oauth. The user selects it for sign-in. When
selected, it admits only Vercel's own protected resource,
https://mcp.vercel.com/ with its trailing slash, discovered from exactly that
Server URL and read from its RFC 9728 location, and its one issuer,
https://vercel.com, with its exact authorization and token endpoints and its
registration endpoint when advertised.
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

PLUGIN_ID = "ai.branespace.integration.vercel"
# MCP Connections owns the generic "MCP with OAuth" connection type.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that type's declaration in MCP Connections 0.1.0; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
# Vercel's metadata names the resource with a trailing slash, and Core matches the
# connection's Server URL against it, so the URL must be entered with the slash.
RESOURCE = "https://mcp.vercel.com/"
# RESOURCE's RFC 9728 metadata location, where the 5 December 2026 probe read
# Vercel's document. With the resource's path only "/", it is also the one
# location Core reads when no 401 challenge names another.
RESOURCE_METADATA = "https://mcp.vercel.com/.well-known/oauth-protected-resource"
ISSUER = "https://vercel.com"
AUTHORIZATION_ENDPOINT = ISSUER + "/oauth/authorize"
# The token and registration endpoints are on Vercel's API host, not the issuer's.
LOGIN = "https://api.vercel.com/login/oauth/"
TOKEN_ENDPOINT = LOGIN + "token"
REGISTRATION_ENDPOINT = LOGIN + "register"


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
    return _exactly(public.get("resource"), RESOURCE) and _strings(
        public.get("authorization_servers")
    ) == (ISSUER,)


def _authorization_server(public) -> bool:
    return (
        _exactly(public.get("issuer"), ISSUER)
        and _exactly(public.get("authorization_endpoint"), AUTHORIZATION_ENDPOINT)
        and _exactly(public.get("token_endpoint"), TOKEN_ENDPOINT)
        and (
            "registration_endpoint" not in public
            or _exactly(public["registration_endpoint"], REGISTRATION_ENDPOINT)
        )
    )


def _vercel_document(document) -> bool:
    """Vercel's own protected resource and issuer only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public = document.get("public_document")
    if not isinstance(public, Mapping):
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        # One connection is exactly https://mcp.vercel.com/, never another path on
        # that host: the resource's trailing slash makes Core's resource/endpoint
        # fence admit every path there. Its document is read only from
        # RESOURCE_METADATA, never from another location a 401 challenge names.
        # Core's sign-in always attaches this discovery evidence to a
        # protected-resource document.
        discovery = document.get("discovery")
        return (
            _exactly(document.get("source_uri"), RESOURCE_METADATA)
            and isinstance(discovery, Mapping)
            and _exactly(discovery.get("endpoint"), RESOURCE)
            and _protected_resource(public)
        )
    if role == "authorization_server":
        return _authorization_server(public)
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to Vercel; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("vercel_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or payload.get("connection_type_declaration_digest") != CONNECTION_TYPE_DIGEST
        or not _vercel_document(payload.get("document"))
    ):
        raise ValueError("vercel_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
