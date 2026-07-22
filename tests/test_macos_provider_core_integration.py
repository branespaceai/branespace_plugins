from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORE_REPO = "/Users/ivansivak/dev/projects/branespace"
CORE_REPO = Path(os.environ.get("BRANESPACE_REPO", DEFAULT_CORE_REPO)).resolve()
PLUGIN_SOURCE_ROOT = PROJECT_ROOT / "plugins"
CORE_PLUGIN_SOURCE_ROOT = CORE_REPO / "plugins"

STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"
PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"
CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"
CONTRACT_DIGEST = (
    "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
)


def import_pinned_core() -> None:
    resolved = str(CORE_REPO)
    if resolved not in sys.path:
        sys.path.insert(0, resolved)


class MacOSProviderCoreIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_pinned_core()

    def test_real_core_lifecycle_loads_exact_sidecar_without_handler(self) -> None:
        from branespace.app.runtime.plugin_sources import discover_source_plugins
        from branespace.app.services.capability_invocation_preflights import (
            inspect_capability_invocation_preflight,
        )
        from branespace.app.services.plugin_runtime import (
            load_plugin_runtime_providers,
            runtime_inspection_from_loading_result,
        )
        from branespace.app.services.plugins import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import initialize_database
        from branespace.kernel.domain.commands import LOCAL_CLI_COMMAND_ORIGIN
        from branespace.kernel.domain.computer_resources import (
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )

        source_roots = (CORE_PLUGIN_SOURCE_ROOT, PLUGIN_SOURCE_ROOT)
        self.assertEqual(
            CONTRACT_ID,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
        self.assertEqual(
            CONTRACT_DIGEST,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
        )
        discovery = discover_source_plugins(source_roots)
        records_by_id = {record.manifest.id: record for record in discovery.records}
        self.assertEqual((), discovery.errors)
        self.assertEqual((), discovery.conflicts)
        self.assertIn(STEWARD_PLUGIN_ID, records_by_id)
        self.assertIn(PLUGIN_ID, records_by_id)

        with tempfile.TemporaryDirectory() as tmpdir:
            app_home = ensure_home(Path(tmpdir) / ".branespace")
            initialize_database(app_home)
            installed = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=source_roots,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            self.assertEqual(PLUGIN_ID, installed.plugin_id)
            enable_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            activation = activate_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=source_roots,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )

            runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=source_roots,
            )
            inspection = runtime_inspection_from_loading_result(
                runtime,
                source_roots=source_roots,
            )
            generic_preflight = inspect_capability_invocation_preflight(
                home=app_home,
                caller_plugin_id="ai.branespace.test.caller",
                capability_name="computer.execute",
                provider_id=PROVIDER_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=source_roots,
                runtime_loading_result=runtime,
            )

        self.assertTrue(activation.activated)
        self.assertRegex(
            activation.runtime_artifact_revision or "",
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(
            ("computer.execute",),
            runtime.active_capabilities.provided_by_plugin(PLUGIN_ID),
        )
        descriptors = runtime.active_capabilities.descriptors_for("computer.execute")
        self.assertEqual(1, len(descriptors))
        self.assertEqual(PROVIDER_ID, descriptors[0].provider_id)
        self.assertEqual(PLUGIN_ID, descriptors[0].provider_plugin_id)
        self.assertEqual("critical", descriptors[0].risk_class.value)
        self.assertEqual(0, runtime.provider_handler_count)
        self.assertEqual((), runtime.provider_handlers)
        self.assertEqual(1, runtime.provider_contract_sidecar_count)
        sidecar = runtime.provider_contract_sidecars[0]
        self.assertEqual(PROVIDER_ID, sidecar.provider_id)
        self.assertEqual(PLUGIN_ID, sidecar.provider_plugin_id)
        self.assertEqual(STEWARD_PLUGIN_ID, sidecar.steward_plugin_id)
        self.assertEqual(CONTRACT_ID, sidecar.contract_id)
        self.assertEqual(CONTRACT_DIGEST, sidecar.contract_digest)
        self.assertEqual(
            activation.runtime_artifact_revision,
            sidecar.runtime_artifact_revision,
        )

        matching_inspections = tuple(
            item
            for item in inspection.active_providers
            if item.provider_id == PROVIDER_ID
        )
        self.assertEqual(1, len(matching_inspections))
        self.assertEqual("critical", matching_inspections[0].risk_class)
        self.assertFalse(matching_inspections[0].handler_registered)
        self.assertFalse(matching_inspections[0].handler_accepts_context)
        self.assertEqual(1, inspection.provider_contract_sidecar_count)
        self.assertFalse(generic_preflight.command_allowed)
        self.assertEqual(
            "computer.execute is not available through generic capability invocation.",
            generic_preflight.preflight_reason,
        )


if __name__ == "__main__":
    unittest.main()
