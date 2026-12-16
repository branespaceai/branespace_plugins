from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = (
    REPOSITORY_ROOT
    / "supabase"
    / "migrations"
    / "20260831100001_create_remote_domain_record_authority_v1.sql"
)
CONTRACT_DIGEST = "sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8"
AUTHORITY_DIGEST = "sha256:dc5a5d8a7df4337e4d5cde6a1604f08c9a6f5bcbbf44480aaa734691ecb5f52a"
DECLARATION_SET_DIGEST = "sha256:0c97d9c042f91c42ff3478afb703948cdd8a92d1423d709625072ba3953249de"
BASELINE_SHA256 = "76e7d6fa4b9109adab6186a34bae8540e2ca3f2090ddd9d5811628bb9c0223bd"


def migration() -> str:
    return MIGRATION_PATH.read_text(encoding="utf-8")


class SupabaseMigrationContractTests(unittest.TestCase):
    def test_baseline_migration_remains_byte_exact_before_additive_migrations(
        self,
    ) -> None:
        source = migration()
        executable_lines = [
            line.strip().casefold()
            for line in source.splitlines()
            if line.strip() and not line.lstrip().startswith("--")
        ]

        self.assertTrue(MIGRATION_PATH.is_file())
        self.assertEqual(
            tuple(path.name for path in sorted(MIGRATION_PATH.parent.glob("*.sql"))),
            (
                "20260831100001_create_remote_domain_record_authority_v1.sql",
                "20260904000001_add_semantic_relevance_v1.sql",
                "20260925182810_contextual_views_release.sql",
                "20260926221857_plugin_dml_release.sql",
                "20260927095400_relevance_cosine_contract.sql",
                "20260927234831_query_reports_generation_2.sql",
                "20261018023713_typed_report_history_generation_3.sql",
                "20261125221414_query_result_card_release.sql",
                "20261126004106_query_result_search_release.sql",
                "20261126012703_query_result_record_names.sql",
                "20261126215159_query_result_display_names.sql",
                "20261216000002_query_result_ui_release.sql",
            ),
        )
        self.assertEqual(hashlib.sha256(MIGRATION_PATH.read_bytes()).hexdigest(), BASELINE_SHA256)
        self.assertEqual(executable_lines[0], "begin;")
        self.assertEqual(executable_lines[-1], "commit;")
        self.assertEqual(executable_lines.count("begin;"), 1)
        self.assertEqual(executable_lines.count("commit;"), 1)
        self.assertIn("create schema if not exists branespace_crm_private", source)
        self.assertIn("create schema if not exists branespace_crm_api", source)
        self.assertGreaterEqual(source.count(CONTRACT_DIGEST), 3)
        self.assertGreaterEqual(source.count(AUTHORITY_DIGEST), 3)
        self.assertGreaterEqual(source.count(DECLARATION_SET_DIGEST), 3)
        self.assertIn("on conflict (singleton) do nothing", source.casefold())
        self.assertIn("CRM remote authority metadata is incompatible", source)
        self.assertIn(
            "alter table branespace_crm_private.authority_metadata no force row level security",
            source.casefold(),
        )

    def test_exposed_rpc_surface_has_only_six_fixed_invoker_functions(self) -> None:
        source = migration()
        declarations = re.findall(
            r"create or replace function branespace_crm_api\.([a-z_]+)\((.*?)\)\s*"
            r"returns jsonb\s*language plpgsql\s*(?:stable|volatile)\s*security invoker\s*"
            r"set search_path = pg_catalog",
            source,
            flags=re.IGNORECASE | re.DOTALL,
        )

        self.assertEqual(
            {name for name, _ in declarations},
            {
                "authority_status",
                "query_records",
                "read_record",
                "semantic_snapshot",
                "apply_record_command",
                "inspect_action",
            },
        )
        by_name = {name: arguments for name, arguments in declarations}
        self.assertNotIn("p_request", by_name["authority_status"])
        for name in set(by_name) - {"authority_status"}:
            self.assertIn("p_request jsonb", by_name[name])
        self.assertNotIn("security definer", source.casefold())

    def test_remote_contract_stores_canonical_documents_without_projection_input(self) -> None:
        source = migration()
        lowered = source.casefold()

        self.assertIn("document_json text", lowered)
        self.assertIn("p_request ->> 'document_json'", lowered)
        self.assertIn("branespace_crm_private.record_content_digest(", lowered)
        self.assertIn("'{\"record_schema_id\":'", lowered)
        self.assertIn("|| ',\"value\":'", lowered)
        self.assertIn(
            "sha256:eef0f18c4fe2ecd695bd693d67041beb5c1217ce3314b27b2700d942b3a3bdfb",
            lowered,
        )
        self.assertIn(
            "CRM record content digest implementation is incompatible",
            source,
        )
        self.assertNotIn("extensions.digest(convert_to(v_document_json", lowered)
        self.assertIn("pg_catalog.gen_random_uuid()", lowered)
        self.assertNotIn("extensions.gen_random_uuid()", lowered)
        self.assertNotIn("projection", lowered)
        self.assertNotIn("p_request ->> 'content_digest'", lowered)
        self.assertNotIn("p_request -> 'document'", lowered)
        self.assertIn("jsonb_strip_nulls(jsonb_build_object(", lowered)
        self.assertGreaterEqual(lowered.count("v_payload_bytes"), 6)
        self.assertGreaterEqual(lowered.count("3900000"), 2)

    def test_mutations_are_cas_idempotent_atomic_and_inspectable(self) -> None:
        source = migration().casefold()
        apply_body = source.split(
            "create or replace function branespace_crm_api.apply_record_command", 1
        )[1].split("create or replace function branespace_crm_api.inspect_action", 1)[0]
        inspect_body = source.split(
            "create or replace function branespace_crm_api.inspect_action", 1
        )[1].split("alter table branespace_crm_private.authority_metadata", 1)[0]

        self.assertIn("pg_advisory_xact_lock", apply_body)
        self.assertIn("pg_advisory_xact_lock", inspect_body)
        self.assertIn("domain_record_command_outcomes", apply_body)
        self.assertIn("request_digest", apply_body)
        self.assertIn("expected_revision", apply_body)
        self.assertIn("for update", apply_body)
        self.assertIn("revision_conflict", apply_body)
        self.assertIn("idempotency_conflict", apply_body)
        self.assertIn("record_from_version", inspect_body)
        tombstone_body = apply_body.split("else\n        v_new_revision := v_current.revision;", 1)[
            1
        ]
        tombstone_body = tombstone_body.split("v_result_state := 'tombstoned';", 1)[0]
        self.assertIn("v_version_brane_id := v_current.current_version_brane_id", tombstone_body)
        self.assertIn("v_content_digest := v_current.content_digest", tombstone_body)
        self.assertNotIn(
            "insert into branespace_crm_private.domain_record_versions", tombstone_body
        )
        self.assertNotIn("set revision =", tombstone_body)
        self.assertNotIn("current_version_brane_id =", tombstone_body)
        self.assertNotIn("commit", apply_body)

    def test_private_foreign_keys_are_composite_and_private_tables_are_rls_forced(self) -> None:
        source = migration().casefold()

        self.assertIn("foreign key (target_record_type_id, target_declaration_digest)", source)
        self.assertIn(
            "foreign key (target_record_id, target_record_type_id, target_declaration_digest)",
            source,
        )
        self.assertIn("unique (record_id, record_type_id, declaration_digest)", source)
        private_tables = (
            "authority_metadata",
            "domain_record_declarations",
            "domain_record_reference_declarations",
            "domain_record_versions",
            "domain_record_current",
            "domain_record_version_references",
            "domain_record_lifecycle_facts",
            "domain_record_command_outcomes",
        )
        for table in private_tables:
            self.assertIn(
                f"alter table branespace_crm_private.{table} enable row level security",
                source,
            )
            self.assertIn(
                f"alter table branespace_crm_private.{table} force row level security",
                source,
            )

    def test_only_service_role_receives_schema_table_or_rpc_authority(self) -> None:
        source = migration().casefold()

        self.assertIn(
            "revoke all on schema branespace_crm_private from public, anon, authenticated",
            source,
        )
        self.assertIn(
            "revoke all on schema branespace_crm_api from public, anon, authenticated",
            source,
        )
        self.assertIn("grant usage on schema branespace_crm_api to service_role", source)
        self.assertIn("grant execute on function branespace_crm_api.authority_status", source)
        self.assertNotIn(
            "grant execute on all functions in schema branespace_crm_private",
            source,
        )
        self.assertNotIn(
            "grant execute on all functions in schema branespace_crm_api",
            source,
        )
        for role in ("anon", "authenticated", "public"):
            self.assertIsNone(re.search(rf"grant\s+.+?\s+to\s+{role}(?:\s|;)", source))
        self.assertNotIn("create role", source)
        self.assertNotIn("alter role", source)

    def test_typed_reports_enforce_private_exact_version_references(self) -> None:
        source = next(
            MIGRATION_PATH.parent.glob("*_typed_report_history_generation_3.sql")
        ).read_text()
        prior = next(MIGRATION_PATH.parent.glob("*_query_reports_generation_2.sql")).read_text()
        rows = r"\('(branespace_crm_[^']+)', '([a-f0-9]{64})', '([a-f0-9]{64})'\)"
        baselines = {name: after for name, _, after in re.findall(rows, prior)}
        upgrades = re.findall(rows, source)
        self.assertEqual({name for name, _, _ in upgrades}, set(baselines))
        for name, before, after in upgrades:
            self.assertEqual(before, baselines[name])
            self.assertNotEqual(after, before)
        for invariant in (
            "primary key (report_version_brane_id, row_ordinal)",
            "foreign key (contact_version_brane_id, contact_record_id, contact_record_type_id,",
            "(version_brane_id, record_id, record_type_id, declaration_digest, revision)",
            "row_ordinal between 1 and 50",
            "where record_id = v_record_id and revision = v_revision",
            "CRM report source version is unavailable",
            "CRM typed reports require a fresh authority",
            "query_report_contact_versions enable row level security",
            "query_report_contact_versions force row level security",
            "from public, anon, authenticated",
            "security invoker set search_path = pg_catalog",
            "after insert on branespace_crm_private.domain_record_versions",
            "on conflict (generation) do nothing",
            "from new_generation as generation",
            "advance_semantic_checkpoint(3)",
        ):
            self.assertIn(invariant, source)
        self.assertNotIn("security definer", source.casefold())
        self.assertNotIn("grant update", source.casefold())
        self.assertNotIn("grant delete", source.casefold())
        self.assertNotIn("delete from", source.casefold())
        self.assertNotIn("update branespace_crm_private.domain_record_current", source)


if __name__ == "__main__":
    unittest.main()
