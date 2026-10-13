from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS_ROOT = REPOSITORY_ROOT / "supabase" / "functions"


class SupabaseSemanticEdgeFunctionTests(unittest.TestCase):
    def test_edge_auth_is_secret_only_with_one_narrow_legacy_bridge(self) -> None:
        config = (REPOSITORY_ROOT / "supabase" / "config.toml").read_text(encoding="utf-8")
        runtime = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_runtime.ts").read_text(
            encoding="utf-8"
        )

        self.assertEqual(config.count("verify_jwt = false"), 3)
        self.assertIn('from "npm:@supabase/server@1.5.3"', runtime)
        self.assertIn('from "npm:@supabase/supabase-js@2.105.4"', runtime)
        self.assertIn('createSupabaseContext(req, { auth: "secret:*" })', runtime)
        self.assertIn('req.headers.get("apikey")', runtime)
        self.assertIn("authorization !== `Bearer ${provided}`", runtime)
        self.assertIn('Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")', runtime)
        self.assertIn("secretMatches(provided, expected)", runtime)
        self.assertIn('const API_SCHEMA = "branespace_crm_api"', runtime)
        self.assertNotIn("console.", runtime)

    def test_rpc_surface_and_request_bodies_are_closed_and_bounded(self) -> None:
        runtime = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_runtime.ts").read_text(
            encoding="utf-8"
        )
        query = (FUNCTIONS_ROOT / "crm-semantic-query" / "index.ts").read_text(encoding="utf-8")
        worker = (FUNCTIONS_ROOT / "crm-semantic-worker" / "index.ts").read_text(encoding="utf-8")
        readiness = (FUNCTIONS_ROOT / "crm-semantic-readiness" / "index.ts").read_text(
            encoding="utf-8"
        )

        for rpc_name in (
            "claim_semantic_work",
            "begin_semantic_effect",
            "complete_semantic_work",
            "mark_semantic_effect_unresolved",
            "fail_semantic_work",
            "semantic_relevance_readiness",
            "preflight_semantic_relevance",
            "query_semantic_relevance",
        ):
            self.assertIn(f'| "{rpc_name}"', runtime)
        self.assertIn("const MAX_BODY_BYTES = 1_048_576", runtime)
        self.assertIn("const MAX_RPC_RESPONSE_BYTES = 4_194_304", runtime)
        self.assertIn('req.method !== "POST"', query)
        self.assertIn('req.method !== "POST"', worker)
        self.assertIn('req.method !== "POST"', readiness)
        self.assertIn("Object.keys(body).length !== 0", worker)
        self.assertIn("await drainSemanticWork({", worker)
        self.assertNotIn("fetch(", query)
        self.assertNotIn("fetch(", worker)
        self.assertNotIn("fetch(", readiness)
        self.assertNotIn("console.", query)
        self.assertNotIn("console.", worker)
        self.assertNotIn("console.", readiness)

    def test_readiness_is_a_content_free_same_authority_observation(self) -> None:
        readiness = (FUNCTIONS_ROOT / "crm-semantic-readiness" / "index.ts").read_text(
            encoding="utf-8"
        )

        for field in (
            "operation_id",
            "operation_nonce",
            "operation_route_digest",
            "authority_scope",
            "authority_scope_digest",
            "deadline_unix_ms",
        ):
            self.assertIn(f'"{field}"', readiness)
        self.assertIn('rpc(client, "semantic_relevance_readiness"', readiness)
        self.assertIn("Number.isSafeInteger(value.deadline_unix_ms)", readiness)
        self.assertNotIn('"query"', readiness)
        self.assertNotIn('"focus"', readiness)
        self.assertNotIn('"vector"', readiness)

    def test_document_and_query_embeddings_use_the_same_exact_recipe(self) -> None:
        query = (FUNCTIONS_ROOT / "crm-semantic-query" / "index.ts").read_text(encoding="utf-8")
        query_flow = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_query_flow.ts").read_text(
            encoding="utf-8"
        )
        worker = (FUNCTIONS_ROOT / "crm-semantic-worker" / "index.ts").read_text(encoding="utf-8")
        work_loop = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_work_loop.ts").read_text(
            encoding="utf-8"
        )

        for source in (query + query_flow, worker + work_loop):
            self.assertIn('new Supabase.ai.Session("gte-small")', source)
            self.assertIn("mean_pool: true, normalize: true", source)
            self.assertIn('normalize("NFKC").trim()', source)
            self.assertIn("items.length !== 384", source)
            self.assertIn("Number.isFinite(item)", source)
        self.assertIn('texts.join("\\n\\n")', query_flow)
        self.assertIn('rpc(client, "preflight_semantic_relevance"', query)
        self.assertIn('rpc(client, "query_semantic_relevance"', query)
        for maintenance_rpc in (
            "claim_semantic_work",
            "begin_semantic_effect",
            "complete_semantic_work",
            "mark_semantic_effect_unresolved",
            "fail_semantic_work",
        ):
            self.assertNotIn(maintenance_rpc, query)
        self.assertIn('rpc(client, "claim_semantic_work"', worker)
        self.assertIn('rpc(client, "begin_semantic_effect"', worker)
        self.assertIn('rpc(client, "complete_semantic_work"', worker)
        self.assertIn('"mark_semantic_effect_unresolved"', worker)
        self.assertIn('rpc(client, "fail_semantic_work"', worker)

    def test_query_never_sends_material_to_the_model_before_exact_preflight(self) -> None:
        query = (FUNCTIONS_ROOT / "crm-semantic-query" / "index.ts").read_text(encoding="utf-8")
        query_flow = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_query_flow.ts").read_text(
            encoding="utf-8"
        )

        self.assertLess(
            query.index('rpc(client, "preflight_semantic_relevance"'),
            query.index("session.run(material"),
        )
        self.assertLess(
            query_flow.index("await dependencies.preflight(request)"),
            query_flow.index("await dependencies.embed(material)"),
        )
        self.assertLess(
            query_flow.index("dependencies.nowUnixMs()"),
            query_flow.index("await dependencies.embed(material)"),
        )
        for binding in (
            "request_digest",
            "operation_route_digest",
            "authority_scope_digest",
            "deadline_unix_ms",
            "corpus_revision",
            "server_request_digest",
            "preflight_receipt_digest",
        ):
            self.assertIn(f'"{binding}"', query_flow)
        self.assertIn("semantic.query.preflight.server_request_digest.v1", query_flow)
        self.assertIn("semantic.query.preflight.receipt_digest.v1", query_flow)
        self.assertNotIn("console.", query_flow)

    def test_query_preflight_state_machine_is_executable(self) -> None:
        completed = subprocess.run(
            [
                "node",
                "--no-warnings",
                "--test",
                "tests/crm_semantic_query_flow.test.mjs",
            ],
            cwd=REPOSITORY_ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_worker_never_dispatches_or_retries_a_model_effect_without_durable_custody(
        self,
    ) -> None:
        work_loop = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_work_loop.ts").read_text(
            encoding="utf-8"
        )

        begin_index = work_loop.index("await dependencies.beginEffect(identity)")
        dispatch_index = work_loop.index("await dependencies.embed(material)")
        self.assertLess(begin_index, dispatch_index)
        post_dispatch = work_loop[dispatch_index:]
        self.assertIn("preserveEffectUnresolved", post_dispatch)
        self.assertNotIn("failBeforeEffect", post_dispatch)
        self.assertIn("no path may return the job to retryable", post_dispatch)

    def test_worker_binds_completion_to_one_exact_operation_and_validates_receipts(
        self,
    ) -> None:
        work_loop = (FUNCTIONS_ROOT / "_shared" / "crm_semantic_work_loop.ts").read_text(
            encoding="utf-8"
        )

        self.assertIn("operation_id: dependencies.randomUuid()", work_loop)
        self.assertIn(
            'keys.join("|") !== "accepted|replayed|schema_version|state"',
            work_loop,
        )
        self.assertIn("receipt.accepted !== true", work_loop)
        self.assertIn("for (let attempt = 0; attempt < 2; attempt += 1)", work_loop)
        self.assertIn("await dependencies.completeWork(request)", work_loop)
        self.assertNotIn("console.", work_loop)

    def test_worker_uncertain_effect_state_machine_is_executable(self) -> None:
        completed = subprocess.run(
            (
                "node",
                "--no-warnings",
                "--test",
                str(REPOSITORY_ROOT / "tests" / "crm_semantic_worker_effect.test.mjs"),
            ),
            cwd=REPOSITORY_ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()
