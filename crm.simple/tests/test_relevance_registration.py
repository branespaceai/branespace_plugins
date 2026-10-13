from __future__ import annotations

import unittest

from crm_relevance_constants import (
    CRM_SUPABASE_RELEVANCE_CORPUS_ID,
    CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
)
from crm_remote_authority import (
    handle_crm_supabase_relevance,
    handle_crm_supabase_relevance_readiness,
    register,
)
from crm_supabase_adapter import CRM_SUPABASE_CONNECTION_TYPE_ID


class _RegistrationContext:
    def __init__(self) -> None:
        self.tool_families = []
        self.tool_policies = []
        self.tool_projections = []
        self.capabilities: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []
        self.authorities: list[dict[str, object]] = []
        self.relevance_runtimes: list[dict[str, object]] = []
        self.readiness: list[dict[str, object]] = []

    def declare_agent_tool_contract(self, **values: object) -> None:
        self.tool_families.append(values)

    def declare_agent_tool_policy(self, **values: object) -> None:
        self.tool_policies.append(values)

    def declare_agent_tool_projection(self, **values: object) -> None:
        self.tool_projections.append(values)

    def provide_capability(self, **values: object) -> None:
        self.capabilities.append(values)

    def declare_provider_contract(self, **values: object) -> None:
        self.contracts.append(values)

    def declare_domain_record_external_authority(self, **values: object) -> None:
        self.authorities.append(values)

    def declare_relevance_provider_runtime(self, **values: object) -> None:
        self.relevance_runtimes.append(values)

    def declare_relevance_authority_local_readiness(self, **values: object) -> None:
        self.readiness.append(values)


class RelevanceRegistrationTests(unittest.TestCase):
    def test_readiness_is_dedicated_and_bound_to_the_same_cloud_provider(self) -> None:
        context = _RegistrationContext()

        register(context)

        relevance = next(
            item
            for item in context.capabilities
            if item["provider_id"] == CRM_SUPABASE_RELEVANCE_PROVIDER_ID
        )
        self.assertIs(relevance["handler"], handle_crm_supabase_relevance)
        self.assertEqual(
            context.relevance_runtimes,
            [
                {
                    "provider_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
                    "authority_kind": "external_provider",
                    "route_kind": "authority_local_provider",
                    "query_mode": "authority_query",
                    "provider_class": "cloud_api",
                    "connection_type_id": CRM_SUPABASE_CONNECTION_TYPE_ID,
                    "destination_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
                    "data_egress_class": "user_owned_remote",
                }
            ],
        )
        self.assertEqual(
            context.readiness,
            [
                {
                    "provider_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
                    "corpus_id": CRM_SUPABASE_RELEVANCE_CORPUS_ID,
                    "handler": handle_crm_supabase_relevance_readiness,
                }
            ],
        )
        self.assertIsNot(
            context.readiness[0]["handler"],
            relevance["handler"],
        )


if __name__ == "__main__":
    unittest.main()
