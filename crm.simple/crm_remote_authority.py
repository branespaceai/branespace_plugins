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
from branespace.plugin_api.contracts.relevance.query_v1 import (
    RELEVANCE_QUERY_CAPABILITY_NAME,
    RELEVANCE_QUERY_CONTRACT_DIGEST,
    RELEVANCE_QUERY_CONTRACT_ID,
    RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID,
    RELEVANCE_QUERY_REQUIRED_RISK_CLASS,
)
from branespace.plugin_api.runtime.domain_records.external_authority_v1 import (
    DomainRecordExternalAuthorityProviderContext,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from crm_dml import register as register_dml
from crm_relevance_constants import (
    CRM_SUPABASE_RELEVANCE_CORPUS_ID,
    CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
)
from crm_supabase_adapter import (
    CRM_SUPABASE_CONNECTION_TYPE_ID,
    CRM_SUPABASE_PROVIDER_ID,
    CrmSupabaseAdapter,
    CrmSupabaseAdapterRejected,
    CrmSupabaseAuthorityUnavailable,
)
from crm_supabase_relevance import (
    CrmSupabaseRelevanceAdapter,
    CrmSupabaseRelevanceReadinessAdapter,
    CrmSupabaseRelevanceRejected,
    CrmSupabaseRelevanceUnavailable,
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


def handle_crm_supabase_relevance_readiness(request: Any, context: Any):  # noqa: ANN201
    return CrmSupabaseRelevanceReadinessAdapter().execute(
        request_payload=request,
        context=context,
    )


def handle_crm_supabase_relevance(request_envelope: Any, context: Any):  # noqa: ANN201
    try:
        return CrmSupabaseRelevanceAdapter().execute(
            request_payload=request_envelope.payload,
            context=context,
        )
    except AttributeError, CrmSupabaseRelevanceRejected, SupabaseTransportRejected:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    except SupabaseAuthenticationRejected:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
    except SupabaseRateLimited:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED)
    except SupabaseSchemaUnavailable:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE)
    except CrmSupabaseRelevanceUnavailable, SupabaseTransportUnavailable:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE)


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
    register_dml(context)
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
    context.provide_capability(
        provider_id=CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        capability_name=RELEVANCE_QUERY_CAPABILITY_NAME,
        risk_class=RELEVANCE_QUERY_REQUIRED_RISK_CLASS,
        handler=handle_crm_supabase_relevance,
    )
    context.declare_provider_contract(
        provider_id=CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        steward_plugin_id=RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=RELEVANCE_QUERY_CONTRACT_ID,
        contract_digest=RELEVANCE_QUERY_CONTRACT_DIGEST,
    )
    context.declare_relevance_provider_runtime(
        provider_id=CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        authority_kind="external_provider",
        route_kind="authority_local_provider",
        query_mode="authority_query",
        provider_class="cloud_api",
        connection_type_id=CRM_SUPABASE_CONNECTION_TYPE_ID,
        destination_id=CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        data_egress_class="user_owned_remote",
    )
    context.declare_relevance_authority_local_readiness(
        provider_id=CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
        corpus_id=CRM_SUPABASE_RELEVANCE_CORPUS_ID,
        handler=handle_crm_supabase_relevance_readiness,
    )


__all__ = (
    "CRM_SUPABASE_AUTHORITY_MODE_ID",
    "handle_crm_remote_authority",
    "handle_crm_supabase_relevance",
    "handle_crm_supabase_relevance_readiness",
    "register",
)
