from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

from branespace.plugin_api.runtime.agent_tool_contributions_v1 import AgentToolContractFamily

from erp_dml.contracts import CAPABILITY, CONTRACT_DIGEST, PLUGIN_ID, RECORD_TYPES, declaration

ROOT = Path(__file__).resolve().parents[1]


class DmlReleaseTests(unittest.TestCase):
    def test_manifest_and_real_sdk_family_bind_one_general_tool_to_own_records(self):
        manifest = json.loads((ROOT / "plugin.json").read_text())
        family = AgentToolContractFamily.from_declaration(
            declaration(), steward_plugin_id=PLUGIN_ID
        )
        self.assertEqual(family.policy.payload["contract_digest"], CONTRACT_DIGEST)
        self.assertEqual(manifest["capabilities"]["contracts"], [declaration()["package"]])
        dml = next(
            item for item in manifest["capabilities"]["provides"] if item["name"] == CAPABILITY
        )
        self.assertEqual(dml["risk_class"], "high")
        (reference,) = dml["contract_references"]
        self.assertEqual(reference["contract_digest"], CONTRACT_DIGEST)
        self.assertEqual(reference["contract_id"], family.policy.payload["contract_id"])
        self.assertEqual(
            family.response_projection.payload["model_disclosable_fields"], ["result_json"]
        )
        self.assertEqual(
            manifest["view_types"][-1]["tool_result_access"],
            {
                "provider_id": PLUGIN_ID + ".dml",
                "capability_name": CAPABILITY,
                "contract_reference": reference,
                "response_field": "presentation_json",
            },
        )
        self.assertEqual(
            set(RECORD_TYPES), {item["record_type_id"] for item in manifest["domain_record_types"]}
        )
        self.assertEqual(family.policy.payload["operation_approval_class"], "per_operation")
        self.assertEqual(family.policy.payload["retry_class"], "none")
        self.assertEqual(len(family.execution_context["host_services"]), 1)
        self.assertEqual(
            family.execution_context["host_services"][0]["service_id"], "domain.records.service.v1"
        )
        self.assertEqual(len(manifest["domain_record_presentations"]), 4 * len(RECORD_TYPES))
        for path in (ROOT / "erp_dml").glob("*.py"):
            self.assertIn(path.relative_to(ROOT).as_posix(), manifest["runtime_artifacts"])
            source = path.read_text()
            self.assertLessEqual(len(source.splitlines()), 1000)
            for private in (
                "branespace.app",
                "branespace.kernel",
                "branespace.data_layer",
                "sqlite3",
                "psycopg",
                "subprocess",
            ):
                self.assertNotIn(private, source)

    def test_version_upgrade_only_changes_exact_previous_function_bodies(self):
        baseline = (
            ROOT / "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql"
        ).read_text()
        migration = next(
            (ROOT / "supabase/migrations").glob("*_plugin_dml_release.sql")
        ).read_text()
        for schema, name in (
            ("api", "semantic_relevance_readiness"),
            ("private", "semantic_query_preflight_receipt"),
        ):
            full = f"branespace_erp_{schema}.{name}"
            pattern = rf"create or replace function {re.escape(full)}\([\s\S]*?as \$function\$([\s\S]*?)\$function\$;"
            original = re.search(pattern, baseline).group(1)
            previous = original.replace("'0.2.0'", "'0.3.0'")
            current = previous.replace("'0.3.0'", "'0.4.0'")
            self.assertNotEqual(previous, current)
            self.assertIn(hashlib.sha256(previous.encode()).hexdigest(), migration)
            self.assertIn(hashlib.sha256(current.encode()).hexdigest(), migration)
        self.assertIn("if v_digest = v_entry.upgraded_digest then", migration)
        self.assertIn("if v_digest <> v_entry.baseline_digest then", migration)
        self.assertTrue(migration.rstrip().endswith("commit;"))
        for forbidden in ("drop ", "grant ", "revoke ", "alter table", "update ", "delete "):
            self.assertNotIn(forbidden, migration.casefold())
