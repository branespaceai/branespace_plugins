from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

from crm_relevance_constants import (
    CRM_SEMANTIC_FACET_DIGESTS,
    CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
    CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
    CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    CRM_SUPABASE_RELEVANCE_INDEX_GENERATION,
    CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
    CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST,
    CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = (
    REPOSITORY_ROOT / "supabase" / "migrations" / "20260904000001_add_semantic_relevance_v1.sql"
)


def migration() -> str:
    return MIGRATION_PATH.read_text(encoding="utf-8")


class SupabaseRelevanceMigrationTests(unittest.TestCase):
    def test_migration_is_additive_fenced_and_never_weakens_canonical_rls(self) -> None:
        source = migration()
        lowered = source.casefold()
        executable = [
            line.strip().casefold()
            for line in source.splitlines()
            if line.strip() and not line.lstrip().startswith("--")
        ]

        self.assertEqual(executable[0], "begin;")
        self.assertEqual(executable[-1], "commit;")
        self.assertEqual(executable.count("begin;"), 1)
        self.assertEqual(executable.count("commit;"), 1)
        self.assertIn("$baseline_fence$", source)
        self.assertIn("$semantic_fence$", source)
        self.assertIn("CRM semantic relevance baseline is incompatible", source)
        self.assertIn("CRM semantic relevance generation is incompatible", source)
        self.assertNotIn("disable row level security", lowered)
        self.assertNotIn("no force row level security", lowered)
        self.assertNotIn("drop table", lowered)
        self.assertNotIn("alter table branespace_crm_private.domain_record_", lowered)

    def test_projection_tables_are_private_rebuildable_and_queue_is_identity_only(self) -> None:
        source = migration().casefold()
        for table in (
            "semantic_facet_declarations",
            "semantic_index_generations",
            "semantic_embedding_work",
            "semantic_embeddings",
        ):
            self.assertIn(
                f"create table if not exists branespace_crm_private.{table}",
                source,
            )
            self.assertIn(
                f"alter table branespace_crm_private.{table} enable row level security",
                source,
            )
            self.assertIn(
                f"alter table branespace_crm_private.{table} force row level security",
                source,
            )

        work_table = source.split(
            "create table if not exists branespace_crm_private.semantic_embedding_work (", 1
        )[1].split("create index if not exists semantic_embedding_work_claim_order", 1)[0]
        for forbidden_column in (
            "document ",
            "document_json",
            "material_text",
            "embedding extensions.vector",
        ):
            self.assertNotIn(forbidden_column, work_table)
        for identity_column in (
            "record_id uuid not null",
            "record_type_id text not null",
            "record_revision bigint not null",
            "version_brane_id uuid not null",
            "facet_id text not null",
            "source_corpus_revision bigint not null",
            "operation_id uuid unique",
            "effect_started_at timestamptz",
            "completion_receipt_digest text",
        ):
            self.assertIn(identity_column, work_table)
        self.assertIn(
            "state in ('pending', 'leased', 'effect_unresolved', 'completed', 'failed')", work_table
        )
        self.assertNotIn("material_digest", work_table)

    def test_exact_gte_small_vector_and_hnsw_recipe_is_immutable(self) -> None:
        source = migration()
        lowered = source.casefold()

        self.assertIn("create extension if not exists vector with schema extensions", lowered)
        self.assertGreaterEqual(lowered.count("extensions.vector(384)"), 4)
        self.assertIn("using hnsw (embedding extensions.vector_cosine_ops)", lowered)
        self.assertIn("with (m = 16, ef_construction = 64)", lowered)
        self.assertIn("set hnsw.ef_search = 100", lowered)
        self.assertIn("operator(extensions.<=>)", lowered)
        self.assertIn("'gte-small'", source)
        for digest in (
            CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
            "sha256:408a39b68eefa55933aa307ab7fe34cbaaf9fc0494f5c601ae5c0314cbe32487",
            CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
            CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST,
            CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
            *(
                digest
                for facet, digest in CRM_SEMANTIC_FACET_DIGESTS.items()
                if not facet.startswith("crm.query_report.")
            ),
        ):
            self.assertIn(digest, source)
        self.assertIn("a3cd20c1e2546ace475def3b191a1d59c3329d8294bd0ef35aed76eb11da59de", source)

    def test_queue_claim_retry_checkpoint_and_stale_completion_are_durable(self) -> None:
        source = migration().casefold()

        self.assertIn("for update skip locked", source)
        self.assertIn("p_limit is null or p_limit not between 1 and 32", source)
        self.assertIn("lease_expires_at = clock_timestamp() + interval '120 seconds'", source)
        self.assertIn("attempts = work.attempts + 1", source)
        self.assertIn("work.attempts < 8", source)
        self.assertIn("make_interval(secs => least(300", source)
        self.assertIn("when work.attempts >= 8 then 'failed' else 'pending'", source)
        self.assertIn("coalesce(bool_or(work.state = 'effect_unresolved'), false)", source)
        self.assertIn("when v_effect_unresolved then 'degraded'", source)
        self.assertIn("when v_effect_unresolved then 'embedding_outcome_unknown'", source)
        self.assertIn("advance_semantic_checkpoint", source)
        self.assertIn("min(work.source_corpus_revision)", source)
        checkpoint = source.split(
            "create or replace function branespace_crm_private.advance_semantic_checkpoint", 1
        )[1].split("create or replace function branespace_crm_api.claim_semantic_work", 1)[0]
        self.assertEqual(checkpoint.count("else greatest("), 1)
        self.assertNotIn("else greatest(\n                else greatest(", checkpoint)
        self.assertIn("v_current_matches := found", source)
        self.assertIn("if v_outcome = 'embedded'\n       and v_current_matches", source)
        self.assertNotIn("if v_outcome = 'embedded'\n       and found", source)
        self.assertIn("if v_outcome is null or v_outcome not in", source)
        self.assertIn("if v_failure_code is null", source)
        self.assertGreaterEqual(source.count("if p_request is null"), 2)
        self.assertGreaterEqual(source.count("if v_job_id is null"), 4)
        self.assertGreaterEqual(
            source.count("v_lease_token::text is distinct from p_request ->> 'lease_token'"),
            4,
        )
        self.assertIn(
            "not coalesce(branespace_crm_private.has_exact_keys(",
            source,
        )
        self.assertNotIn(
            "not branespace_crm_private.has_exact_keys(",
            source,
        )
        self.assertIn("on conflict (generation, record_id, version_brane_id, facet_id)", source)
        completion = source.split(
            "create or replace function branespace_crm_api.complete_semantic_work", 1
        )[1].split("create or replace function branespace_crm_api.fail_semantic_work", 1)[0]
        current_cleanup = completion.split("if v_current_matches then", 1)[1].split("else", 1)[0]
        stale_cleanup = (
            completion.split("if v_current_matches then", 1)[1]
            .split("else", 1)[1]
            .split("end if", 1)[0]
        )
        self.assertNotIn("embedding.version_brane_id", current_cleanup)
        self.assertIn("embedding.version_brane_id = v_work.version_brane_id", stale_cleanup)

    def test_effect_dispatch_is_durably_fenced_and_never_lease_reaped(self) -> None:
        source = migration().casefold()
        claim = source.split(
            "create or replace function branespace_crm_api.claim_semantic_work", 1
        )[1].split("create or replace function branespace_crm_api.begin_semantic_effect", 1)[0]
        begin = source.split(
            "create or replace function branespace_crm_api.begin_semantic_effect", 1
        )[1].split("create or replace function branespace_crm_api.complete_semantic_work", 1)[0]
        mark = source.split(
            "create or replace function branespace_crm_api.mark_semantic_effect_unresolved", 1
        )[1].split("create or replace function branespace_crm_api.fail_semantic_work", 1)[0]

        self.assertIn("work.state in ('pending', 'failed')", claim)
        self.assertIn("work.state = 'leased' and work.lease_expires_at <=", claim)
        self.assertNotIn("effect_unresolved", claim)
        self.assertIn("v_work.state <> 'leased'", begin)
        self.assertIn("v_work.lease_expires_at <= clock_timestamp()", begin)
        self.assertIn("set state = 'effect_unresolved'", begin)
        self.assertIn("lease_expires_at = null", begin)
        self.assertIn("operation_id = v_operation_id", begin)
        self.assertIn("last_failure_code = 'embedding_outcome_unknown'", begin)
        self.assertIn("v_work.state = 'effect_unresolved'", begin)
        self.assertIn("'replayed', true", begin)
        self.assertNotIn("v_work.state = 'completed'", begin)
        self.assertIn("v_work.state not in ('effect_unresolved', 'completed')", mark)
        self.assertIn("set last_failure_code = 'embedding_outcome_unknown'", mark)
        self.assertNotIn("set state =", mark)

    def test_completion_replay_is_bound_to_server_computed_payload_digest(self) -> None:
        source = migration().casefold()
        completion = source.split(
            "create or replace function branespace_crm_api.complete_semantic_work", 1
        )[1].split(
            "create or replace function branespace_crm_api.mark_semantic_effect_unresolved", 1
        )[0]

        self.assertIn("'semantic.embedding.completion.v1'", completion)
        self.assertIn("coalesce(v_operation_id::text, '')", completion)
        self.assertIn("coalesce(v_material_digest, '')", completion)
        self.assertIn("coalesce(v_embedding::text, '')", completion)
        self.assertIn("extensions.digest(", completion)
        self.assertIn("work.completion_receipt_digest = v_completion_receipt_digest", completion)
        self.assertIn("message = 'crm semantic completion receipt conflicts'", completion)
        self.assertIn("v_work.state <> 'effect_unresolved'", completion)
        self.assertIn("v_work.operation_id is distinct from v_operation_id", completion)
        completed_branch = completion.split("if v_work.state = 'completed' then", 1)[1].split(
            "end if", 1
        )[0]
        self.assertNotIn("semantic_embeddings", completed_branch)
        self.assertIn("'replayed', true", completed_branch)

    def test_contract_identity_ordering_uses_c_collation(self) -> None:
        baseline = (
            (
                REPOSITORY_ROOT
                / "supabase"
                / "migrations"
                / "20260831100001_create_remote_domain_record_authority_v1.sql"
            )
            .read_text(encoding="utf-8")
            .casefold()
        )
        source = migration().casefold()

        self.assertIn('reference.source_record_type_id collate "c"', baseline)
        self.assertIn('reference.field_name collate "c"', baseline)
        self.assertIn('declaration.record_type_id collate "c"', baseline)
        self.assertIn('facet.facet_id collate "c"', source)
        self.assertGreaterEqual(source.count('facet_id collate "c"'), 4)

    def test_every_ascii_regular_expression_operand_uses_c_collation(self) -> None:
        lines = migration().casefold().splitlines()
        regex_lines = [index for index, line in enumerate(lines) if re.search(r"!?~\s*'", line)]

        self.assertGreaterEqual(len(regex_lines), 43)
        for index in regex_lines:
            context = " ".join(lines[max(0, index - 1) : index + 1])
            self.assertIn('collate "c"', context, msg=f"regex at SQL line {index + 1}")

    def test_query_filters_canonical_current_active_records_before_claim_publication(self) -> None:
        source = migration().casefold()
        body = source.split(
            "create or replace function branespace_crm_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_crm_private.semantic_facet_declarations", 1)[0]

        self.assertIn("join branespace_crm_private.domain_record_current", body)
        self.assertIn("current_record.current_version_brane_id = candidate.version_brane_id", body)
        self.assertIn("current_record.lifecycle_state = 'active'", body)
        self.assertIn("limit least(2048, v_max_results * 8)", body)
        self.assertIn("v_max_results is null or v_max_results not between 1 and 256", body)
        self.assertIn("v_requested_revision is null", body)
        self.assertIn("'presentable_parent', claim.brane_ref", body)
        self.assertIn("'source_lineage', jsonb_build_array", body)
        self.assertIn("'relation_type_id', claim.has_version_relation_type", body)
        self.assertNotIn("document_json", body)
        self.assertNotIn("material_text", body)

    def test_query_preflight_exactly_validates_and_binds_before_vector_use(self) -> None:
        source = migration().casefold()
        validator = source.split(
            "create or replace function branespace_crm_private.semantic_query_preflight_receipt",
            1,
        )[1].split(
            "create or replace function branespace_crm_api.preflight_semantic_relevance",
            1,
        )[0]
        query = source.split(
            "create or replace function branespace_crm_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_crm_private.semantic_facet_declarations", 1)[0]

        for field in (
            "operation_seal",
            "authority_scope",
            "focus",
            "query",
            "target_classes",
            "route",
            "deadline_unix_ms",
        ):
            self.assertIn(f"'{field}'", validator)
        self.assertIn("relevance.query.request_digest.v1", validator)
        self.assertIn("relevance.query.route_digest.v1", validator)
        self.assertIn("semantic.query.preflight.server_request_digest.v1", validator)
        self.assertIn("semantic.query.preflight.receipt_digest.v1", validator)
        self.assertIn("canonical_json(v_scope, true)", validator)
        self.assertIn('entry.key collate "c"', source)
        self.assertIn("v_scope is distinct from v_expected_scope", validator)
        self.assertIn("is_python_unpadded", validator)
        self.assertIn("v_python_whitespace integer[]", source)
        self.assertIn("(v_caller ->> 'plugin_id') collate \"c\"", validator)
        self.assertIn("(v_caller ->> 'purpose_id') collate \"c\"", validator)
        self.assertIn("(v_focus ->> 'authority_id') collate \"c\"", validator)
        self.assertIn("split_part(v_focus ->> 'authority_id', '/', 1)", validator)
        self.assertIn("split_part(v_focus ->> 'authority_id', '/', 2)", validator)
        self.assertIn("v_seal ->> 'request_digest' is distinct from v_request_digest", validator)
        self.assertIn("v_seal ->> 'route_digest' is distinct from v_route_digest", validator)
        self.assertIn("v_distinct_target_count <> v_target_count", validator)
        self.assertIn("semantic_relevance_readiness(jsonb_build_object", validator)
        self.assertIn("semantic query authority is unavailable", validator)
        self.assertGreaterEqual(validator.count("clock_timestamp()"), 2)
        receipt = validator.split("v_receipt := jsonb_build_object", 1)[1].split(
            "v_preflight_receipt_digest :=", 1
        )[0]
        self.assertNotIn("material", receipt)
        self.assertNotIn("embedding", receipt)
        self.assertIn(
            "v_expected_preflight := "
            "branespace_crm_private.semantic_query_preflight_receipt(p_request)",
            query,
        )
        self.assertIn("p_preflight is distinct from v_expected_preflight", query)
        self.assertLess(query.index("v_expected_preflight :="), query.index("v_query :="))
        self.assertIn(
            "drop function if exists branespace_crm_api.query_semantic_relevance(jsonb, jsonb)",
            source,
        )

    def test_readiness_is_content_free_and_worker_heartbeat_gates_queries(self) -> None:
        source = migration().casefold()
        readiness = source.split(
            "create or replace function branespace_crm_api.semantic_relevance_readiness", 1
        )[1].split(
            "create or replace function branespace_crm_private.semantic_query_preflight_receipt",
            1,
        )[0]
        query = source.split(
            "create or replace function branespace_crm_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_crm_private.semantic_facet_declarations", 1)[0]
        claim = source.split(
            "create or replace function branespace_crm_api.claim_semantic_work", 1
        )[1].split("create or replace function branespace_crm_api.complete_semantic_work", 1)[0]

        self.assertIn("worker_last_seen_at = clock_timestamp()", claim)
        for body in (readiness, query):
            self.assertIn("worker_last_seen_at is null", body)
            self.assertIn("current_timestamp - interval '5 minutes'", body)
        self.assertIn(
            "relevance.query.authority_local.readiness.request.v1",
            readiness,
        )
        self.assertIn(
            "relevance.query.authority_local.readiness.response.v1",
            readiness,
        )
        self.assertIn("'generation_digest', v_generation.generation_digest", readiness)
        self.assertIn("if p_request is null", readiness)
        self.assertIn("jsonb_typeof(p_request) is distinct from 'object'", readiness)
        self.assertIn("p_request ->> 'operation_id'", readiness)
        self.assertIn("p_request ->> 'operation_nonce'", readiness)
        self.assertIn("canonical_json(v_scope, true)", readiness)
        self.assertIn("is distinct from 'authority_local_provider'", readiness)
        self.assertIn("if p_request is null", query)
        self.assertIn("p_query_embedding is null", query)
        self.assertIn(
            "jsonb_typeof(p_query_embedding) is distinct from 'array'",
            query,
        )
        self.assertNotIn("p_query_embedding", readiness)
        self.assertNotIn("document_json", readiness)
        self.assertNotIn("material_text", readiness)
        self.assertNotIn("'focus'", readiness)

    def test_api_surface_is_fixed_definer_only_and_service_role_only(self) -> None:
        source = migration()
        lowered = source.casefold()
        declarations = re.findall(
            r"create or replace function branespace_crm_api\.([a-z_]+)\((.*?)\)\s*"
            r"returns jsonb\s*language plpgsql\s*(?:stable|volatile)\s*security definer",
            source,
            flags=re.IGNORECASE | re.DOTALL,
        )

        self.assertEqual(
            {name for name, _ in declarations},
            {
                "claim_semantic_work",
                "begin_semantic_effect",
                "complete_semantic_work",
                "mark_semantic_effect_unresolved",
                "fail_semantic_work",
                "semantic_relevance_readiness",
                "preflight_semantic_relevance",
                "query_semantic_relevance",
            },
        )
        self.assertEqual(lowered.count("security definer"), 9)
        self.assertEqual(lowered.count("security invoker"), 6)
        self.assertRegex(
            lowered,
            r"enqueue_semantic_record\(\)[\s\S]*?security definer",
        )
        self.assertRegex(
            lowered,
            r"advance_semantic_checkpoint\([\s\S]*?security invoker",
        )
        self.assertRegex(lowered, r"canonical_decimal\([\s\S]*?security invoker")
        self.assertIn(
            "revoke all on all functions in schema branespace_crm_api from public, anon, authenticated",
            lowered,
        )
        for name, arguments in declarations:
            self.assertIn(
                f"alter function branespace_crm_api.{name}",
                lowered,
            )
            self.assertIn("owner to postgres", lowered)
            self.assertIn(f"grant execute on function branespace_crm_api.{name}", lowered)
            self.assertIn("service_role", lowered)
            if name != "claim_semantic_work":
                self.assertIn("jsonb", arguments.casefold())
        self.assertNotRegex(
            lowered,
            r"grant\s+(?:select|insert|update|delete|all)[^;]*"
            r"branespace_crm_private\.semantic_[^;]*to\s+service_role",
        )
        self.assertNotRegex(
            lowered,
            r"grant\s+execute\s+on\s+function\s+branespace_crm_private\.[^;]*"
            r"to\s+service_role",
        )
        for role in ("public", "anon", "authenticated"):
            self.assertIsNone(re.search(rf"grant\s+.+?\s+to\s+{role}(?:\s|;)", lowered))

    def test_current_cosine_contract_upgrade_preserves_exact_seals_and_scores(self) -> None:
        from branespace.plugin_api.contracts.relevance.query_v1 import (
            RELEVANCE_QUERY_CONTRACT_DIGEST,
            RelevanceQueryRequest,
        )

        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text())
        version = manifest["version"]
        upgrade = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob("*_relevance_cosine_contract.sql")
        )
        source = upgrade.read_text()
        self.assertIn(str(upgrade.relative_to(REPOSITORY_ROOT)), manifest["runtime_artifacts"])
        self.assertIn(
            str(upgrade.relative_to(REPOSITORY_ROOT)),
            manifest["provider_runtime_artifacts"][0]["artifact_paths"],
        )
        previous = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob("*_plugin_dml_release.sql")
        ).read_text()
        old = "sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078"
        marker = "'score', jsonb_build_object("
        replacement = "'score', jsonb_build_object('metric', 'cosine_similarity',"
        for schema, name in (
            ("api", "semantic_relevance_readiness"),
            ("private", "semantic_query_preflight_receipt"),
            ("api", "query_semantic_relevance"),
        ):
            full = f"branespace_crm_{schema}.{name}"
            pattern = rf"create or replace function {re.escape(full)}\([\s\S]*?as \$function\$([\s\S]*?)\$function\$;"
            body = re.search(pattern, migration()).group(1)
            body = body.replace("'0.4.0'", "'0.6.0'")
            expected = body.replace(old, RELEVANCE_QUERY_CONTRACT_DIGEST)
            self.assertNotEqual(body, expected)
            if name == "query_semantic_relevance":
                self.assertEqual(body.count(marker), 1)
                self.assertIn("operator(extensions.<=>)", body)
                self.assertIn("canonical_decimal(1.0 - claim.distance)", body)
                expected = expected.replace(marker, replacement)
            else:
                self.assertIn(hashlib.sha256(body.encode()).hexdigest(), previous)
            self.assertIn(hashlib.sha256(body.encode()).hexdigest(), source)
            self.assertIn(hashlib.sha256(expected.encode()).hexdigest(), source)
        self.assertIn("if v_digest = v_entry.upgraded_digest then", source)
        self.assertIn("if v_digest <> v_entry.baseline_digest then", source)
        self.assertIn("pg_catalog.pg_get_functiondef(v_oid)", source)
        self.assertIn(marker, source)
        self.assertIn(replacement, source)
        self.assertTrue(source.rstrip().endswith("commit;"))
        for forbidden in ("drop ", "grant ", "revoke ", "alter table", "update ", "delete "):
            self.assertNotIn(forbidden, source.casefold())

        fixture = (REPOSITORY_ROOT / "tests/semantic_query_preflight.sql").read_text()
        match = re.search(r"\$request\$\s*(\{.*?\})\s*\$request\$", fixture, re.S)
        request = json.loads(match.group(1))
        parsed = RelevanceQueryRequest.from_payload(request)
        self.assertEqual(
            parsed.payload["route"]["contract_digest"], RELEVANCE_QUERY_CONTRACT_DIGEST
        )
        self.assertEqual(request["route"]["source_plugin_version"], version)
        self.assertEqual(request["route"]["provider_plugin_version"], version)
        self.assertEqual(
            request["route"]["ranking"]["index_generation"], CRM_SUPABASE_RELEVANCE_INDEX_GENERATION
        )
        self.assertIn(f"where generation = {CRM_SUPABASE_RELEVANCE_INDEX_GENERATION};", fixture)

        def digest(value):
            encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            return "sha256:" + hashlib.sha256(encoded.encode()).hexdigest()

        server = digest(
            {
                "digest_protocol": "semantic.query.preflight.server_request_digest.v1",
                "request": request,
            }
        )
        receipt = {
            "schema_id": "crm.semantic.query.preflight.receipt.v1",
            "schema_version": 1,
            "accepted": True,
            "operation_id": request["operation_id"],
            "request_digest": request["operation_seal"]["request_digest"],
            "operation_route_digest": request["route"]["route_digest"],
            "authority_scope_digest": request["route"]["authority_scope_digest"],
            "deadline_unix_ms": request["deadline_unix_ms"],
            "corpus_revision": request["route"]["corpus_revision"],
            "server_request_digest": server,
        }
        receipt_digest = digest(
            {
                "digest_protocol": "semantic.query.preflight.receipt_digest.v1",
                "receipt": receipt,
            }
        )
        self.assertIn(server, fixture)
        self.assertIn(receipt_digest, fixture)

    def test_report_upgrade_fences_all_six_function_bodies_and_preserves_privileges(self) -> None:
        source = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob("*_query_reports_generation_2.sql")
        ).read_text()
        prior = (
            migration()
            + (
                REPOSITORY_ROOT
                / "supabase/migrations"
                / "20260831100001_create_remote_domain_record_authority_v1.sql"
            ).read_text()
        )
        bodies = dict(
            re.findall(
                r"create or replace function (branespace_crm_[a-z]+\.[a-z_]+)\(.*?as \$function\$(.*?)\$function\$;",
                prior,
                re.S | re.I,
            )
        )
        cosine = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob("*_relevance_cosine_contract.sql")
        ).read_text()
        old_contract = "sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078"
        new_contract = "sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323"
        for name in (
            "branespace_crm_api.semantic_relevance_readiness",
            "branespace_crm_private.semantic_query_preflight_receipt",
        ):
            bodies[name] = (
                bodies[name].replace("'0.4.0'", "'0.6.0'").replace(old_contract, new_contract)
            )
        name = "branespace_crm_api.query_semantic_relevance"
        bodies[name] = (
            bodies[name]
            .replace(old_contract, new_contract)
            .replace(
                "'score', jsonb_build_object(",
                "'score', jsonb_build_object('metric', 'cosine_similarity',",
            )
        )
        migrations = REPOSITORY_ROOT / "supabase/migrations"
        typed = next(migrations.glob("*_typed_report_history_generation_3.sql")).read_text()
        release = next(migrations.glob("*_query_result_ui_release.sql")).read_text()
        version = json.loads((REPOSITORY_ROOT / "plugin.json").read_text())["version"]
        self.assertIn(f"quote_literal('0.7.4'), pg_catalog.quote_literal('{version}')", release)

        def apply_replacements(sql, body):
            replacements = sql.split(") as replacements(before, after)", 1)[0].rsplit(
                "for v_replace in select * from (values", 1
            )[1]
            for first, second in re.findall(
                r"\('((?:[^']|'')*)', '((?:[^']|'')*)'\)", replacements
            ):
                body = body.replace(first.replace("''", "'"), second.replace("''", "'"))
            return body

        entries = re.findall(
            r"\('(branespace_crm_[^']+)', '([a-f0-9]{64})', '([a-f0-9]{64})'\)", source
        )
        self.assertEqual(len(entries), 6)
        for signature, before, after in entries:
            body = bodies[signature.split("(")[0]]
            self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), before)
            if "readiness" in signature or "query_" in signature:
                self.assertIn(before, cosine)
            body = apply_replacements(source, body)
            self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), after)
            if "readiness" in signature or "preflight_receipt" in signature:
                current = apply_replacements(typed, body)
                previous = current.replace("'0.7.0'", "'0.7.4'")
                updated = current.replace("'0.7.0'", f"'{version}'")
                self.assertNotEqual(updated, previous)
                old_digest = hashlib.sha256(previous.encode()).hexdigest()
                new_digest = hashlib.sha256(updated.encode()).hexdigest()
                self.assertIn(f"('{signature}', '{old_digest}', '{new_digest}')", release)
            if "assert_fence" in signature:
                self.assertIn("metadata.plugin_version = '0.7.0'", body)
            else:
                self.assertNotIn("generation = 1", body)
                self.assertNotIn("'index_generation', 1", body)
        for forbidden in ("drop ", "grant ", "revoke ", "alter table", "delete from"):
            self.assertNotIn(forbidden, source.casefold())
        self.assertIn("pg_catalog.pg_get_functiondef(v_oid)", source)
        self.assertIn("if v_digest <> v_entry.baseline_digest then", source)
        self.assertIn("if v_digest = v_entry.upgraded_digest then continue", source)

    def test_report_declaration_facets_and_generation_match_the_manifest(self) -> None:
        source = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob(
                "*_typed_report_history_generation_3.sql"
            )
        ).read_text()
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text())

        def digest(value):
            return (
                "sha256:"
                + hashlib.sha256(
                    json.dumps(
                        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                    ).encode()
                ).hexdigest()
            )

        def normalize(value):
            if isinstance(value, dict):
                return {
                    key: sorted(item) if key in {"required", "enum"} else normalize(item)
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [normalize(item) for item in value]
            return value

        records = {
            item["record_type_id"]: digest(
                {
                    "protocol": "branespace.domain_record_declaration_digest.v1",
                    "plugin_id": manifest["id"],
                    "declaration": normalize(item),
                }
            )
            for item in manifest["domain_record_types"]
        }
        record_set = digest(
            {
                "protocol": "branespace.domain_record_declaration_set_digest.v1",
                "plugin_id": manifest["id"],
                "declarations": [
                    {"record_type_id": key, "declaration_digest": records[key]}
                    for key in sorted(records)
                ],
            }
        )
        authority = digest(
            {
                "protocol": "branespace.domain_record_authority_declaration_digest.v1",
                "plugin_id": manifest["id"],
                "declaration": manifest["domain_record_authority"],
                "record_declaration_set_digest": record_set,
            }
        )
        self.assertEqual(len(records), 6)
        for expected in (
            records["crm.query_report.v2"],
            record_set,
            authority,
            CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST,
        ):
            self.assertIn(expected, source)
        record_by_stable = {
            item["stable_brane_type"]: item for item in manifest["domain_record_types"]
        }
        rows = []
        for facet in sorted(manifest["semantic_facets"], key=lambda item: item["facet_id"]):
            record = record_by_stable[facet["stable_brane_type"]]
            facet_digest = digest(
                {
                    "protocol": "branespace.semantic_facet_declaration_digest.v1",
                    "plugin_id": manifest["id"],
                    "declaration": facet,
                }
            )
            self.assertEqual(CRM_SEMANTIC_FACET_DIGESTS[facet["facet_id"]], facet_digest)
            rows.append(
                "|".join(
                    (
                        facet["facet_id"],
                        facet_digest,
                        record["record_type_id"],
                        records[record["record_type_id"]],
                        facet["stable_brane_type"],
                        facet["version_brane_type"],
                        facet["has_version_relation_type"],
                        facet["material_selector"],
                        facet["representation_recipe_id"],
                        facet["presentable_source_relation_type"],
                        "true",
                    )
                )
            )
        self.assertEqual(len(rows), 23)
        self.assertEqual(
            "sha256:" + hashlib.sha256("\n".join(rows).encode()).hexdigest(),
            CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
        )
        self.assertIn(CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST[7:], source)

    def test_report_backfill_runs_once_and_retains_prior_generation_and_unknown_work(self) -> None:
        source = next(
            (REPOSITORY_ROOT / "supabase/migrations").glob("*_query_reports_generation_2.sql")
        ).read_text()
        self.assertIn("in share row exclusive mode", source)
        self.assertIn("do $original_generation$", source)
        self.assertIn("do $report_generation$", source)
        self.assertIn("with new_generation as (", source)
        self.assertIn(
            "on conflict (generation) do nothing\n    returning generation, backfill_revision",
            source,
        )
        self.assertIn("from new_generation as generation", source)
        self.assertIn("where current_record.lifecycle_state = 'active'", source)
        self.assertIn("advance_semantic_checkpoint(2)", source)
        self.assertNotIn("update branespace_crm_private.domain_record_current", source)
        self.assertNotIn("update branespace_crm_private.semantic_embedding_work", source)
        self.assertNotIn("update branespace_crm_private.semantic_index_generations", source)


if __name__ == "__main__":
    unittest.main()
