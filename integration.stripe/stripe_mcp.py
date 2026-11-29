"""Stripe's official remote MCP server as an OAuth Agent tool source; inert until used.

The plugin declares no connection type. Registration declares one pure
public-metadata adapter for MCP Connections' generic OAuth connection type,
ai.branespace.integration.mcp.oauth. Core offers it at sign-in beside MCP
Connections' own adapter, and the user chooses one. Once chosen, it admits only
Stripe's own protected resource, https://mcp.stripe.com, and its one issuer,
https://access.stripe.com/mcp, with that issuer's exact authorization and token
endpoints, so no sign-in or token request reaches another server. Core's client
setup (registration) calls no adapter. No network, credential, source, gateway,
default connection or permission is supplied here.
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

PLUGIN_ID = "ai.branespace.integration.stripe"
# MCP Connections owns the generic "MCP with OAuth" connection type.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that type's declaration in MCP Connections 0.1.0; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
RESOURCE = "https://mcp.stripe.com"
ISSUER = "https://access.stripe.com/mcp"
OAUTH2 = ISSUER + "/oauth2/"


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
    # Only the endpoints sign-in uses. Core reads registration_endpoint during client
    # setup alone, which never calls this adapter, so checking it here would guard nothing.
    return (
        _exactly(public.get("issuer"), ISSUER)
        and _exactly(public.get("authorization_endpoint"), OAUTH2 + "authorize")
        and _exactly(public.get("token_endpoint"), OAUTH2 + "token")
    )


def _stripe_document(document) -> bool:
    """Stripe's own protected resource and issuer only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public = document.get("public_document")
    if not isinstance(public, Mapping):
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        return _protected_resource(public)
    if role == "authorization_server":
        return _authorization_server(public)
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to Stripe; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("stripe_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or payload.get("connection_type_declaration_digest") != CONNECTION_TYPE_DIGEST
        or not _stripe_document(payload.get("document"))
    ):
        raise ValueError("stripe_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
