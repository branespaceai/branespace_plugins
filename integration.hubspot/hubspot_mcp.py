"""HubSpot's official remote MCP server as an OAuth Agent tool source; inert until used.

Registration declares one pure public-metadata adapter for the HubSpot MCP
connection type. It admits only HubSpot's own issuer and protected resource, so
this connection type cannot be pointed at another server's sign-in. No network,
credential, source, gateway, default connection or permission is supplied here.
"""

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

PLUGIN_ID = "ai.branespace.integration.hubspot"
CONNECTION_TYPE = PLUGIN_ID + ".mcp"
# Core's digest of the plugin.json connection-type declaration; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:0595d854b69d2203290afc71ecddc14182a23cc644b8ac1faa6b73a5e62e10f4"
HUBSPOT = "https://mcp.hubspot.com"


def oauth_metadata_adapter():
    fields = {
        "adapter_id": PLUGIN_ID + ".oauth.public_metadata",
        "adapter_plugin_id": PLUGIN_ID,
        "connection_type_owner_plugin_id": PLUGIN_ID,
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


def _within_hubspot(value) -> bool:
    return type(value) is str and value.startswith(HUBSPOT + "/")


def _hubspot_document(document) -> bool:
    """HubSpot's own protected resource and issuer only; anything else fails closed."""
    public = document["public_document"]
    if document["metadata_role"] == "protected_resource":
        servers = public.get("authorization_servers")
        return (
            public.get("resource") == HUBSPOT
            and servers is not None
            and tuple(servers) == (HUBSPOT,)
        )
    if document["metadata_role"] == "authorization_server":
        return (
            public.get("issuer") == HUBSPOT
            and _within_hubspot(public.get("authorization_endpoint"))
            and _within_hubspot(public.get("token_endpoint"))
        )
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to HubSpot; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("hubspot_oauth_metadata_request_invalid")
    if request.payload["connection_type_id"] != CONNECTION_TYPE or not _hubspot_document(
        request.payload["document"]
    ):
        raise ValueError("hubspot_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(
        dict(request.payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID)
    )


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
