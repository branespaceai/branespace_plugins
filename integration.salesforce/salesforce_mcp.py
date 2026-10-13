"""Salesforce Hosted MCP Servers as an OAuth Agent tool source; inert until used.

Registration declares one pure public-metadata adapter for the Salesforce MCP
connection type. One connection is exactly one hosted server under
https://api.salesforce.com/platform/mcp/v1/, and only Salesforce's two login
issuers are admitted, paired: a /v1/sandbox/ server names
https://test.salesforce.com and every other server names
https://login.salesforce.com. No network, credential, source, gateway, default
connection or permission is supplied here.
"""

import re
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

PLUGIN_ID = "ai.branespace.integration.salesforce"
CONNECTION_TYPE = PLUGIN_ID + ".mcp"
# Core's digest of the plugin.json connection-type declaration; a test recomputes it.
CONNECTION_TYPE_DIGEST = "sha256:bdc8ae73555bdb20c9e3baf64d138f12e3788f237d041afbf87cf2139bc16c19"
API = "https://api.salesforce.com"
SERVERS = API + "/platform/mcp/v1/"
PROTECTED_RESOURCE_METADATA = API + "/.well-known/oauth-protected-resource"
PRODUCTION = "https://login.salesforce.com"
SANDBOX = "https://test.salesforce.com"
SCOPES = frozenset(("mcp_api", "refresh_token"))
_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,128}")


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


def _strings(value):
    """A JSON array of strings as a tuple; None for anything else, which is refused."""
    if isinstance(value, str | bytes | bytearray) or not isinstance(value, Sequence):
        return None
    items = tuple(value)
    return items if all(type(item) is str for item in items) else None


def _issuer_for(resource):
    """The one issuer an exact hosted-server URL pairs with; None outside the grammar."""
    if type(resource) is not str or not resource.startswith(SERVERS):
        return None
    parts = resource[len(SERVERS) :].split("/")
    sandbox = parts[0] == "sandbox"
    server = parts[1:] if sandbox else parts
    if (
        not 1 <= len(server) <= 2
        or server[0] in ("d", "sandbox")
        or any(_SEGMENT.fullmatch(part) is None for part in server)
    ):
        return None
    return SANDBOX if sandbox else PRODUCTION


def _protected_resource(public, source_uri, discovery):
    resource = public.get("resource")
    issuer = _issuer_for(resource)
    if issuer is None or not isinstance(discovery, Mapping):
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
        source_uri == PROTECTED_RESOURCE_METADATA + resource[len(API) :]
        and _strings(public.get("authorization_servers")) == (issuer,)
        # Always a named request: mcp_api present and nothing beyond the pinned set.
        and all(
            scopes is not None and "mcp_api" in scopes and SCOPES.issuperset(scopes)
            for scopes in (advertised, requested)
        )
        # One connection is exactly one hosted server, never a namespace ancestor.
        and discovery.get("endpoint") == resource
    )


def _authorization_server(public, source_uri):
    issuer = public.get("issuer")
    if type(issuer) is not str or issuer not in (PRODUCTION, SANDBOX):
        return False
    oauth2 = issuer + "/services/oauth2/"
    return (
        source_uri
        in (
            issuer + "/.well-known/openid-configuration",
            issuer + "/.well-known/oauth-authorization-server",
        )
        and public.get("authorization_endpoint") == oauth2 + "authorize"
        and public.get("token_endpoint") == oauth2 + "token"
        and public.get("registration_endpoint", oauth2 + "register") == oauth2 + "register"
    )


def _salesforce_document(document) -> bool:
    """Salesforce's own hosted server and login issuers only; anything else fails closed."""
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
    """The standard no-quirks projection, restricted to Salesforce; no host context or I/O."""
    if type(request) is not OAuthPublicMetadataRequest:
        raise ValueError("salesforce_oauth_metadata_request_invalid")
    payload = request.payload
    if (
        not isinstance(payload, Mapping)
        or payload.get("connection_type_id") != CONNECTION_TYPE
        or not _salesforce_document(payload.get("document"))
    ):
        raise ValueError("salesforce_oauth_metadata_unexpected")
    return OAuthPublicMetadataResult(dict(payload, schema_id=OAuthPublicMetadataResult.SCHEMA_ID))


def register(context):
    context.declare_oauth_public_metadata_adapter(
        descriptor=oauth_metadata_adapter(), normalizer=normalize_oauth_public_metadata
    )
