from __future__ import annotations

from typing import Any

from branespace.plugin_api.contracts.domain_records.external_authority_v1 import (
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_CAPABILITY_NAME,
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_DIGEST,
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_ID,
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_STEWARD_PLUGIN_ID,
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_REQUIRED_RISK_CLASS,
    DomainRecordExternalAuthorityContractValidationError,
    DomainRecordExternalAuthorityRequest,
    DomainRecordExternalAuthorityResponse,
    validate_domain_record_external_authority_response_for_request,
)
from branespace.plugin_api.runtime.domain_records.external_authority_v1 import (
    DomainRecordExternalAuthorityProviderContext,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from crm_supabase_adapter import (
    CRM_SUPABASE_CONNECTION_TYPE_ID,
    CRM_SUPABASE_PROVIDER_ID,
    CrmSupabaseAdapter,
    CrmSupabaseAdapterRejected,
    CrmSupabaseAuthorityUnavailable,
)
from crm_supabase_transport import (
    SupabaseAuthenticationRejected,
    SupabaseMutationOutcomeUnknown,
    SupabaseRateLimited,
    SupabaseSchemaUnavailable,
    SupabaseTransportRejected,
    SupabaseTransportUnavailable,
)

CRM_SUPABASE_AUTHORITY_MODE_ID = "supabase"


def handle_crm_remote_authority(request_envelope: Any, context: Any):  # noqa: ANN201
    try:
        request = DomainRecordExternalAuthorityRequest.from_payload(request_envelope.payload)
    except AttributeError, DomainRecordExternalAuthorityContractValidationError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    if type(context) is not DomainRecordExternalAuthorityProviderContext:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)

    adapter = CrmSupabaseAdapter(contract_digest=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_DIGEST)
    try:
        response_payload = adapter.execute(payload=request.payload, context=context)
    except CrmSupabaseAdapterRejected, SupabaseTransportRejected:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    except SupabaseMutationOutcomeUnknown:
        # The host maps an exception after mutation dispatch to outcome_unknown.
        # Returning a generic failure here would erase that uncertainty.
        raise
    except SupabaseAuthenticationRejected:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
    except SupabaseRateLimited:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED)
    except SupabaseSchemaUnavailable:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    except CrmSupabaseAuthorityUnavailable, SupabaseTransportUnavailable:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE)

    response = DomainRecordExternalAuthorityResponse.from_payload(response_payload)
    validate_domain_record_external_authority_response_for_request(request, response)
    return response.payload


def register(context) -> None:  # noqa: ANN001
    context.provide_capability(
        provider_id=CRM_SUPABASE_PROVIDER_ID,
        capability_name=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CAPABILITY_NAME,
        risk_class=DOMAIN_RECORD_EXTERNAL_AUTHORITY_REQUIRED_RISK_CLASS,
        handler=handle_crm_remote_authority,
    )
    context.declare_provider_contract(
        provider_id=CRM_SUPABASE_PROVIDER_ID,
        steward_plugin_id=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_ID,
        contract_digest=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_DIGEST,
    )
    context.declare_domain_record_external_authority(
        mode_id=CRM_SUPABASE_AUTHORITY_MODE_ID,
        provider_id=CRM_SUPABASE_PROVIDER_ID,
        connection_type_id=CRM_SUPABASE_CONNECTION_TYPE_ID,
    )


__all__ = (
    "CRM_SUPABASE_AUTHORITY_MODE_ID",
    "handle_crm_remote_authority",
    "register",
)
