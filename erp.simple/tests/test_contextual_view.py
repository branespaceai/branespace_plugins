from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_VERSION = "0.2.0"
NEW_VERSION = "0.3.0"


class ContextualViewTests(unittest.TestCase):
    def test_additive_contextual_subject_is_same_plugin_and_crud_remains(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text())
        workspace, contextual, query = manifest["view_types"]
        self.assertNotIn("bridge_version", workspace)
        self.assertNotIn("subject_access", workspace)
        self.assertEqual(contextual["bridge_version"], 3)
        self.assertEqual(contextual["placement"], "contextual")
        (subject,) = contextual["subject_access"]
        self.assertEqual(subject["kind"], "domain_record")
        self.assertEqual(subject["record_type_id"], "erp.stock_position.v1")
        self.assertEqual(
            contextual["record_access"],
            [
                {
                    "record_type_id": subject["record_type_id"],
                    "operations": ["read", "propose_update"],
                }
            ],
        )
        presentations = manifest["domain_record_presentations"]
        self.assertEqual(len(presentations), 4 * len(manifest["domain_record_types"]))
        self.assertEqual(query["bridge_version"], 4)
        self.assertEqual(query["placement"], "contextual")
        self.assertEqual((query["record_access"], query["operation_access"]), ([], []))
        self.assertNotIn("subject_access", query)
        for view in (contextual, query):
            for key in ("script_path", "style_path"):
                self.assertIn(view[key], manifest["runtime_artifacts"])
                self.assertTrue((ROOT / view[key]).is_file())

    def test_browser_component_behavior_through_exact_protocol(self) -> None:
        result = subprocess.run(
            ["node", "--test", "tests/contextual_view.test.mjs"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_contextual_component_never_receives_raw_network_or_action_authority(self) -> None:
        sources = tuple((ROOT / "ui/src/contextual").glob("*.ts*"))
        self.assertTrue(sources)
        authored = "\n".join(path.read_text() for path in sources).casefold()
        bundle = (ROOT / "web/contextual.js").read_bytes()
        style = (ROOT / "web/contextual.css").read_text().casefold()
        for forbidden in (
            "fetch(",
            "xmlhttprequest",
            "websocket",
            "eventsource",
            "sendbeacon",
            "localstorage",
            "sessionstorage",
            "indexeddb",
            "serviceworker",
            "eval(",
            "new function",
            "bearer",
            "action_id",
            "innerhtml",
        ):
            self.assertNotIn(forbidden, authored)
        self.assertIn("context.read", authored)
        self.assertIn("domain_records.propose_update", authored)
        self.assertIn("@brane-uikit", authored)
        self.assertLessEqual(len(bundle), 4 * 1024 * 1024)
        self.assertLessEqual(len(style.encode()), 1024 * 1024)
        self.assertNotIn("@import", style)
        self.assertNotRegex(style, r"url\(\s*['\"]?(?:https?:|//)")
        for path in sources:
            self.assertLessEqual(len(path.read_text().splitlines()), 1000)

    def test_release_upgrade_fences_exact_before_and_after_validator_bodies(self) -> None:
        baseline = (
            ROOT / "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql"
        ).read_text()
        migration = (
            ROOT / "supabase/migrations/20260925182810_contextual_views_release.sql"
        ).read_text()
        for schema, name in (
            ("api", "semantic_relevance_readiness"),
            ("private", "semantic_query_preflight_receipt"),
        ):
            full = f"branespace_erp_{schema}.{name}"
            pattern = rf"create or replace function {re.escape(full)}\([\s\S]*?as \$function\$([\s\S]*?)\$function\$;"
            body = re.search(pattern, baseline).group(1)
            replacement = body.replace(f"'{OLD_VERSION}'", f"'{NEW_VERSION}'")
            self.assertNotEqual(body, replacement)
            self.assertIn(hashlib.sha256(body.encode()).hexdigest(), migration)
            self.assertIn(hashlib.sha256(replacement.encode()).hexdigest(), migration)
        self.assertIn("if v_digest = v_entry.upgraded_digest then", migration)
        self.assertIn("if v_digest <> v_entry.baseline_digest then", migration)
        self.assertIn("pg_catalog.pg_get_functiondef(v_oid)", migration)
        self.assertIn("begin;", migration)
        self.assertTrue(migration.rstrip().endswith("commit;"))
        for forbidden in ("drop ", "grant ", "revoke ", "alter table", "update ", "delete "):
            self.assertNotIn(forbidden, migration.casefold())
