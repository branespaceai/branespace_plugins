"""Runtime registration: the external record authority and the ``ha_records`` read tool."""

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

from ha_runtime.authority import HomeAssistantAuthority
from ha_runtime.contracts import register as register_tool_contract
from ha_runtime.records import AUTHORITY_MODE_ID, CONNECTION_TYPE_ID, PROVIDER_ID
from ha_runtime.tool import handle as handle_records_tool
from ha_runtime.transport import HomeAssistantError


def handle_home_assistant_authority(request: Any, context: Any) -> Any:
    """One read-only authority operation; every failure is a fixed provider code."""
    try:
        exact = DomainRecordExternalAuthorityRequest.from_payload(request.payload)
    except AttributeError, DomainRecordExternalAuthorityContractValidationError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    if type(context) is not DomainRecordExternalAuthorityProviderContext:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    try:
        payload = HomeAssistantAuthority().execute(exact.payload, context)
        response = DomainRecordExternalAuthorityResponse.from_payload(payload)
        validate_domain_record_external_authority_response_for_request(exact, response)
    except HomeAssistantError as failure:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(failure.code))
    except Exception:
        # No exception text may leave: it could carry Home Assistant content.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    return response.payload


def register(context: Any) -> None:
    register_tool_contract(context, handle_records_tool)
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CAPABILITY_NAME,
        risk_class=DOMAIN_RECORD_EXTERNAL_AUTHORITY_REQUIRED_RISK_CLASS,
        handler=handle_home_assistant_authority,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_ID,
        contract_digest=DOMAIN_RECORD_EXTERNAL_AUTHORITY_CONTRACT_DIGEST,
    )
    context.declare_domain_record_external_authority(
        mode_id=AUTHORITY_MODE_ID,
        provider_id=PROVIDER_ID,
        connection_type_id=CONNECTION_TYPE_ID,
    )


__all__ = ("handle_home_assistant_authority", "register")
