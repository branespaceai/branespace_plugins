"""Source-only selected-database integration, using Core's disposable fixtures.

These checks load this plugin's actual runtime. They are not an installed-artifact
or fresh-process release rehearsal; those remain in Core's release workflow.
"""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]


class LocalVectorMemoryCoreAcceptanceTests(unittest.TestCase):
    def run_core_cases(self, module, class_name, methods):
        names = [f"{module}.{class_name}.{method}" for method in methods]
        result = unittest.TestResult()
        with patch.dict(os.environ, {"BRANESPACE_MEMORY_PLUGIN_SOURCE": str(_ROOT)}):
            unittest.defaultTestLoader.loadTestsFromNames(names).run(result)
        self.assertEqual(result.testsRun, len(names))
        self.assertEqual(result.skipped, [])
        self.assertEqual(result.expectedFailures, [])
        self.assertEqual(result.unexpectedSuccesses, [])
        self.assertTrue(result.wasSuccessful(), result.errors + result.failures)

    def test_actual_manifest_retains_recalls_and_forgets_across_remount(self):
        self.run_core_cases(
            "tests.integration.memory.provider_database.test_selected_actual_plugin",
            "SelectedActualPluginTests",
            ["test_installed_plugin_retains_recalls_and_forgets_after_remount"],
        )

    def test_actual_plugin_still_requires_memory_authority_after_activation(self):
        self.run_core_cases(
            "tests.integration.memory.provider_database.test_selected_actual_plugin",
            "SelectedActualPluginTests",
            ["test_installed_plugin_requires_memory_authority_before_retaining"],
        )

    def test_rebuild_promotion_and_committed_batches_survive_remount_and_lost_ack(self):
        self.run_core_cases(
            "tests.integration.memory.revectorization_execution.test_selected_actual_rebuild",
            "SelectedActualRebuildTests",
            [
                "test_actual_plugin_rebuild_promotes_and_reconciles_without_private_database",
                "test_restart_after_committed_batch_uses_checkpoint_without_reembedding_it",
                "test_lost_batch_acknowledgement_reconciles_without_reembedding",
            ],
        )

    def test_rebuild_cancellation_and_promotion_remain_host_authorized(self):
        self.run_core_cases(
            "tests.integration.memory.revectorization_execution.test_selected_actual_rebuild",
            "SelectedActualRebuildTests",
            [
                "test_cancelled_http_job_reconciles_without_embedding_or_shadow_generation",
                "test_cancel_after_committed_batch_keeps_source_and_releases_write_fence",
                "test_provider_cannot_promote_before_host_reserves_cutover",
            ],
        )
