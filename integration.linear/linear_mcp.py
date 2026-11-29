"""Linear's official remote MCP server as an OAuth Agent tool source; inert until used.

Registration declares one pure public-metadata adapter for the generic
"MCP with OAuth" connection type that MCP Connections owns; this plugin
declares no connection type of its own. At sign-in, when chosen, the adapter
admits only Linear's own MCP resource, https://mcp.linear.app/mcp, read from
that server's own metadata document for exactly that endpoint, and its issuer,
https://mcp.linear.app. Core also offers MCP Connections' generic adapter for
the same type, which does not pin Linear. Core's client setup reads metadata
and registers a client before sign-in without calling any adapter. No network,
credential, client, source, gateway, default connection or permission is
supplied here.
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

PLUGIN_ID = "ai.branespace.integration.linear"
# The generic OAuth MCP connection type declared by MCP Connections 0.1.0.
CONNECTION_TYPE_OWNER = "ai.branespace.integration.mcp"
CONNECTION_TYPE = CONNECTION_TYPE_OWNER + ".oauth"
# Core's digest of that declaration in integration.mcp/plugin.json; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:cdb8e236a1e3c0d6f78bd1077beabddcd835d50a1c5e9b67033391ac5bdea3ac"
LINEAR = "https://mcp.linear.app"
RESOURCE = LINEAR + "/mcp"
RESOURCE_METADATA = LINEAR + "/.well-known/oauth-protected-resource/mcp"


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


def _within_linear(value) -> bool:
    return type(value) is str and value.startswith(LINEAR + "/")


def _strings(value):
    """A JSON array of strings as a tuple; None for anything else, which is refused."""
    if isinstance(value, str | bytes | bytearray) or not isinstance(value, Sequence):
        return None
    items = tuple(value)
    return items if all(type(item) is str for item in items) else None


def _linear_document(document) -> bool:
    """Linear's own MCP resource and issuer only; anything else fails closed."""
    if not isinstance(document, Mapping):
        return False
    public = document.get("public_document")
    if not isinstance(public, Mapping):
        return False
    role = document.get("metadata_role")
    if role == "protected_resource":
        # One connection is exactly Linear's /mcp endpoint, never a descendant
        # path or a document read from another URI. Core's sign-in always
        # attaches this discovery evidence to a protected-resource document.
        discovery = document.get("discovery")
        servers = _strings(public.get("authorization_servers"))
        return (
            document.get("source_uri") == RESOURCE_METADATA
            and isinstance(discovery, Mapping)
            and discovery.get("endpoint") == RESOURCE
            and public.get("resource") == RESOURCE
            and servers == (LINEAR,)
        )
    if role == "authorization_server":
        return (
            public.get("issuer") == LINEAR
            and _within_linear(public.get("authorization_endpoint"))
            and _within_linear(public.get("token_endpoint"))
            # Refuses a foreign registration endpoint when Core normalizes
            # metadata at sign-in. Core's client setup registers before this
            # adapter runs and calls no adapter.
            and (
                "registration_endpoint" not in public
                or _within_linear(public["registration_endpoint"])
            )
        )
    return False


def normalize_oauth_public_metadata(request):
    """The standard no-quirks projection, restricted to Linear; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("linear_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or not _linear_document(payload.get("document"))
    ):
        raise ValueError("linear_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
