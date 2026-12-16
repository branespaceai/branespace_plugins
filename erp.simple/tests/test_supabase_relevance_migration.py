from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

from erp_relevance_constants import (
    ERP_SEMANTIC_FACET_DIGESTS,
    ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
    ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
    ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
    ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST,
    ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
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
        self.assertIn("ERP semantic relevance baseline is incompatible", source)
        self.assertIn("ERP semantic relevance generation is incompatible", source)
        self.assertNotIn("disable row level security", lowered)
        self.assertNotIn("no force row level security", lowered)
        self.assertNotIn("drop table", lowered)
        self.assertNotIn("alter table branespace_erp_private.domain_record_", lowered)

    def test_projection_tables_are_private_rebuildable_and_queue_is_identity_only(self) -> None:
        source = migration().casefold()
        for table in (
            "semantic_facet_declarations",
            "semantic_index_generations",
            "semantic_embedding_work",
            "semantic_embeddings",
        ):
            self.assertIn(
                f"create table if not exists branespace_erp_private.{table}",
                source,
            )
            self.assertIn(
                f"alter table branespace_erp_private.{table} enable row level security",
                source,
            )
            self.assertIn(
                f"alter table branespace_erp_private.{table} force row level security",
                source,
            )

        work_table = source.split(
            "create table if not exists branespace_erp_private.semantic_embedding_work (", 1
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
        self.assertRegex(
            source,
            r"string_agg\([\s\S]+?order by facet\.facet_id collate \"C\"\),\s*"
            r"'utf8'\),\s*'sha256'",
        )
        query = source.split(
            "create or replace function branespace_erp_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_erp_private.semantic_facet_declarations", 1)[0]
        self.assertEqual(query.count('candidate.facet_id collate "C"'), 2)
        self.assertIn('embedding.facet_id collate "C"', query)
        for digest in (
            ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST,
            ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
            ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST,
            ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST,
            ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST,
            *ERP_SEMANTIC_FACET_DIGESTS.values(),
        ):
            self.assertIn(digest, source)
        self.assertIn(ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST.removeprefix("sha256:"), source)

    def test_queue_claim_retry_checkpoint_and_stale_completion_are_durable(self) -> None:
        source = migration().casefold()

        self.assertIn("for update skip locked", source)
        self.assertIn("p_limit is null or p_limit not between 1 and 32", source)
        self.assertIn("lease_expires_at = clock_timestamp() + interval '120 seconds'", source)
        self.assertIn("attempts = work.attempts + 1", source)
        self.assertIn("work.attempts < 8", source)
        self.assertIn("make_interval(secs => least(300", source)
        self.assertIn("when work.attempts >= 8 then 'failed' else 'pending'", source)
        self.assertIn("advance_semantic_checkpoint", source)
        self.assertIn("min(work.source_corpus_revision)", source)
        checkpoint = source.split(
            "create or replace function branespace_erp_private.advance_semantic_checkpoint", 1
        )[1].split("create or replace function branespace_erp_api.claim_semantic_work", 1)[0]
        self.assertEqual(checkpoint.count("else greatest("), 1)
        self.assertNotIn("else greatest(\n                else greatest(", checkpoint)
        self.assertIn("v_current_matches := found", source)
        self.assertIn("if v_outcome = 'embedded'\n       and v_current_matches", source)
        self.assertNotIn("if v_outcome = 'embedded'\n       and found", source)
        self.assertIn("if v_outcome is null or v_outcome not in", source)
        self.assertIn("if v_failure_code is null", source)
        self.assertIn("on conflict (generation, record_id, version_brane_id, facet_id)", source)
        completion = source.split(
            "create or replace function branespace_erp_api.complete_semantic_work", 1
        )[1].split(
            "create or replace function branespace_erp_api.mark_semantic_effect_unresolved", 1
        )[0]
        current_cleanup = completion.split("if v_current_matches then", 1)[1].split("else", 1)[0]
        stale_cleanup = (
            completion.split("if v_current_matches then", 1)[1]
            .split("else", 1)[1]
            .split("end if", 1)[0]
        )
        self.assertNotIn("embedding.version_brane_id", current_cleanup)
        self.assertIn("embedding.version_brane_id = v_work.version_brane_id", stale_cleanup)

    def test_remote_embedding_effect_is_durably_fenced_before_dispatch(self) -> None:
        source = migration().casefold()
        claim = source.split(
            "create or replace function branespace_erp_api.claim_semantic_work", 1
        )[1].split("create or replace function branespace_erp_api.begin_semantic_effect", 1)[0]
        begin = source.split(
            "create or replace function branespace_erp_api.begin_semantic_effect", 1
        )[1].split("create or replace function branespace_erp_api.complete_semantic_work", 1)[0]
        completion = source.split(
            "create or replace function branespace_erp_api.complete_semantic_work", 1
        )[1].split(
            "create or replace function branespace_erp_api.mark_semantic_effect_unresolved", 1
        )[0]
        marker = source.split(
            "create or replace function branespace_erp_api.mark_semantic_effect_unresolved", 1
        )[1].split("create or replace function branespace_erp_api.fail_semantic_work", 1)[0]
        failure = source.split(
            "create or replace function branespace_erp_api.fail_semantic_work", 1
        )[1].split("create or replace function branespace_erp_private.canonical_decimal", 1)[0]
        checkpoint = source.split(
            "create or replace function branespace_erp_private.advance_semantic_checkpoint", 1
        )[1].split("create or replace function branespace_erp_api.claim_semantic_work", 1)[0]
        enqueue = source.split(
            "create or replace function branespace_erp_private.enqueue_semantic_record", 1
        )[1].split("drop trigger if exists domain_record_current_semantic_enqueue", 1)[0]

        self.assertIn("'effect_unresolved'", source)
        self.assertNotIn("effect_unresolved", claim)
        self.assertIn("v_work.state = 'effect_unresolved'", begin)
        self.assertIn("v_work.state <> 'leased'", begin)
        self.assertIn("v_work.lease_expires_at <= clock_timestamp()", begin)
        self.assertIn("set state = 'effect_unresolved'", begin)
        self.assertIn("lease_expires_at = null", begin)
        self.assertIn("operation_id = v_operation_id", begin)
        self.assertIn("perform branespace_erp_private.advance_semantic_checkpoint", begin)
        self.assertIn("work.state = 'effect_unresolved'", checkpoint)
        self.assertIn("when v_effect_unresolved then 'embedding_outcome_unknown'", checkpoint)
        self.assertIn(
            "generation.state in ('unavailable', 'degraded') then generation.state",
            enqueue,
        )
        self.assertIn("v_work.state <> 'effect_unresolved'", completion)
        self.assertIn("v_work.operation_id is distinct from v_operation_id", completion)
        self.assertIn("'semantic.embedding.completion.v1'", completion)
        self.assertIn("completion_receipt_digest = v_completion_receipt_digest", completion)
        self.assertIn("'replayed', true", completion)
        self.assertIn("v_work.state not in ('effect_unresolved', 'completed')", marker)
        self.assertIn("v_work.state = 'effect_unresolved'", marker)
        self.assertIn("work.state = 'leased'", failure)
        self.assertNotIn("embedding_failed", failure)
        self.assertNotIn("effect_unresolved", failure)

    def test_query_filters_canonical_current_active_records_before_claim_publication(self) -> None:
        source = migration().casefold()
        body = source.split(
            "create or replace function branespace_erp_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_erp_private.semantic_facet_declarations", 1)[0]

        self.assertIn("join branespace_erp_private.domain_record_current", body)
        self.assertIn("current_record.current_version_brane_id = candidate.version_brane_id", body)
        self.assertIn("current_record.lifecycle_state = 'active'", body)
        self.assertIn("limit least(2048, v_max_results * 8)", body)
        self.assertIn("v_max_results is null or v_max_results not between 1 and 256", body)
        self.assertIn("v_requested_revision is null", body)
        self.assertIn("'presentable_parent', claim.brane_ref", body)
        self.assertIn("'source_lineage', jsonb_build_array", body)
        self.assertIn("'relation_type_id', claim.has_version_relation_type", body)
        self.assertNotIn("candidate.rank,\n                jsonb_build_object", body)
        self.assertNotIn("document_json", body)
        self.assertNotIn("material_text", body)

    def test_query_requires_exact_full_preflight_before_embedding_dispatch(self) -> None:
        source = migration().casefold()
        validator = source.split(
            "create or replace function branespace_erp_private.semantic_query_preflight_receipt",
            1,
        )[1].split("create or replace function branespace_erp_api.preflight_semantic_relevance", 1)[
            0
        ]
        query = source.split(
            "create or replace function branespace_erp_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_erp_private.semantic_facet_declarations", 1)[0]

        self.assertIn("canonical_query_json(p_request, false)", validator)
        self.assertIn("relevance.query.request_digest.v1", validator)
        self.assertIn("relevance.query.route_digest.v1", validator)
        self.assertIn("semantic.query.preflight.server_request_digest.v1", validator)
        self.assertIn("semantic.query.preflight.receipt_digest.v1", validator)
        self.assertIn("canonical_query_json(v_scope, true)", validator)
        self.assertIn("is_core_unpadded_string", validator)
        self.assertIn(
            "jsonb_typeof(v_route -> 'corpus_revision') is distinct from 'number'", validator
        )
        self.assertIn("v_scope is distinct from v_expected_scope", validator)
        self.assertIn("v_seal is distinct from v_expected_seal", validator)
        self.assertIn("v_requested_revision <> v_corpus_revision", validator)
        self.assertIn("v_deadline_unix_ms <= floor(extract(epoch", validator)
        self.assertIn("v_generation.worker_last_seen_at is null", validator)
        self.assertIn("current_timestamp - interval '5 minutes'", validator)
        self.assertIn("v_generation.state = 'unavailable'", validator)
        self.assertEqual(
            len(re.findall(r"\s~\s", validator)),
            validator.count('collate "c"'),
            "every sealed-query regex must use bytewise C collation",
        )
        self.assertIn(
            "((v_caller ->> 'plugin_id') collate \"c\") ~",
            validator,
        )
        self.assertIn(
            "((v_focus ->> 'authority_id') collate \"c\") ~",
            validator,
        )
        self.assertIn("p_preflight_receipt jsonb", query)
        self.assertIn(
            "drop function if exists branespace_erp_api.query_semantic_relevance(jsonb, jsonb)",
            source,
        )
        self.assertIn(
            "semantic_query_preflight_receipt(p_request)",
            query,
        )
        self.assertIn(
            "p_preflight_receipt is distinct from v_expected_preflight_receipt",
            query,
        )

    def test_readiness_is_content_free_and_worker_heartbeat_gates_queries(self) -> None:
        source = migration().casefold()
        readiness = source.split(
            "create or replace function branespace_erp_api.semantic_relevance_readiness", 1
        )[1].split("create or replace function branespace_erp_api.query_semantic_relevance", 1)[0]
        query = source.split(
            "create or replace function branespace_erp_api.query_semantic_relevance", 1
        )[1].split("alter table branespace_erp_private.semantic_facet_declarations", 1)[0]
        claim = source.split(
            "create or replace function branespace_erp_api.claim_semantic_work", 1
        )[1].split("create or replace function branespace_erp_api.complete_semantic_work", 1)[0]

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
        self.assertEqual(
            len(re.findall(r"\s~\s", readiness)),
            readiness.count('collate "c"'),
            "every readiness regex must use bytewise C collation",
        )
        self.assertNotIn("p_query_embedding", readiness)
        self.assertNotIn("document_json", readiness)
        self.assertNotIn("material_text", readiness)
        self.assertNotIn("'focus'", readiness)

    def test_api_surface_is_fixed_definer_only_and_service_role_only(self) -> None:
        source = migration()
        lowered = source.casefold()
        declarations = re.findall(
            r"create or replace function branespace_erp_api\.([a-z_]+)\((.*?)\)\s*"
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
        self.assertEqual(lowered.count("security invoker"), 5)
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
            "revoke all on all functions in schema branespace_erp_api from public, anon, authenticated",
            lowered,
        )
        for name, arguments in declarations:
            self.assertIn(
                f"alter function branespace_erp_api.{name}",
                lowered,
            )
            self.assertIn("owner to postgres", lowered)
            self.assertIn(f"grant execute on function branespace_erp_api.{name}", lowered)
            self.assertIn("service_role", lowered)
            if name != "claim_semantic_work":
                self.assertIn("jsonb", arguments.casefold())
        self.assertNotRegex(
            lowered,
            r"grant\s+(?:select|insert|update|delete|all)[^;]*"
            r"branespace_erp_private\.semantic_[^;]*to\s+service_role",
        )
        self.assertNotRegex(
            lowered,
            r"grant\s+execute\s+on\s+function\s+branespace_erp_private\.[^;]*"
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
        release = next(upgrade.parent.glob("*_query_result_release.sql")).read_text()
        self.assertIn(f"quote_literal('0.4.0'), pg_catalog.quote_literal('{version}')", release)
        old = "sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078"
        marker = "'score', jsonb_build_object("
        replacement = "'score', jsonb_build_object('metric', 'cosine_similarity',"
        for schema, name in (
            ("api", "semantic_relevance_readiness"),
            ("private", "semantic_query_preflight_receipt"),
            ("api", "query_semantic_relevance"),
        ):
            full = f"branespace_erp_{schema}.{name}"
            pattern = rf"create or replace function {re.escape(full)}\([\s\S]*?as \$function\$([\s\S]*?)\$function\$;"
            body = re.search(pattern, migration()).group(1)
            body = body.replace("'0.2.0'", "'0.4.0'")
            expected = body.replace(old, RELEVANCE_QUERY_CONTRACT_DIGEST)
            self.assertNotEqual(body, expected)
            if name == "query_semantic_relevance":
                self.assertEqual(body.count(marker), 1)
                self.assertIn("operator(extensions.<=>)", body)
                self.assertIn("canonical_decimal(1.0 - claim.distance)", body)
                expected = expected.replace(marker, replacement)
            else:
                self.assertIn(hashlib.sha256(body.encode()).hexdigest(), previous)
                updated = expected.replace("'0.4.0'", f"'{version}'")
                self.assertNotEqual(updated, expected)
                before = hashlib.sha256(expected.encode()).hexdigest()
                after = hashlib.sha256(updated.encode()).hexdigest()
                self.assertIn(f"('{full}(jsonb)', '{before}', '{after}')", release)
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
            "schema_id": "erp.semantic.query.preflight.receipt.v1",
            "schema_version": 1,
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


if __name__ == "__main__":
    unittest.main()
