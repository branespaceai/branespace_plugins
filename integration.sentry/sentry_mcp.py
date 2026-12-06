"""Sentry's official remote MCP server as an OAuth Agent tool source; inert until used.

The plugin declares no connection type. Registration declares one pure
public-metadata adapter for MCP Connections' generic OAuth connection type,
ai.branespace.integration.mcp.oauth. The user selects it for sign-in, and for
dynamic client registration when that client setup method is chosen. When
selected, it admits only Sentry's own protected resource,
https://mcp.sentry.dev/mcp, discovered from exactly that Server URL and read
from its RFC 9728 location, and its one issuer, https://mcp.sentry.dev, with
its exact authorization and token endpoints and its registration endpoint when
advertised. Sentry's organization- and project-scoped URLs are refused.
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

PLUGIN_ID = "ai.branespace.integration.sentry"
# MCP Connections owns the generic "MCP with OAuth" connection type.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that type's declaration in MCP Connections 0.1.0; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
# The unscoped server only. Sentry's organization and project URLs,
# /mcp/{organization}[/{project}], are distinct resources and are refused.
RESOURCE = "https://mcp.sentry.dev/mcp"
ISSUER = "https://mcp.sentry.dev"
# RESOURCE's RFC 9728 metadata location, where the 5 December 2026 probe read
# Sentry's document. Sentry's published server source names this location in
# its 401 challenge to a POST of exactly RESOURCE.
RESOURCE_METADATA = ISSUER + "/.well-known/oauth-protected-resource/mcp"
OAUTH = ISSUER + "/oauth/"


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
        and _exactly(public.get("authorization_endpoint"), OAUTH + "authorize")
        and _exactly(public.get("token_endpoint"), OAUTH + "token")
        and (
            "registration_endpoint" not in public
            or _exactly(public["registration_endpoint"], OAUTH + "register")
        )
    )


def _sentry_document(document) -> bool:
    """Sentry's own protected resource and issuer only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public = document.get("public_document")
    if not isinstance(public, Mapping):
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        # One connection is exactly RESOURCE, never a path below it, which Core's
        # resource/endpoint fence would admit; the organization and project URLs
        # are such paths. Its document is read only from RESOURCE_METADATA, never
        # from another location a 401 challenge names. Core attaches this
        # discovery evidence to every protected-resource document, at client
        # setup and at sign-in.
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
    """The standard no-quirks projection, restricted to Sentry; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("sentry_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or payload.get("connection_type_declaration_digest") != CONNECTION_TYPE_DIGEST
        or not _sentry_document(payload.get("document"))
    ):
        raise ValueError("sentry_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
