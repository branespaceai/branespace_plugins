from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_agentic_engine_plugin import (
    PROJECT_ROOT,
    branespace_repo,
    import_branespace_host,
    stage_plugin,
)

PLUGIN_ID = "ai.branespace.core.agentic_engine"
COMPOSITE_PROVIDER_ID = f"{PLUGIN_ID}.default"
AGENT_PROVIDER_ID = f"{PLUGIN_ID}.agent_run"
LEGACY_RELEASE_COMMIT = "a6c2c596e9857c272990d7e3569cc16b86909e1f"
MODEL_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.models"
MODEL_CONTRACT_ID = "model.infer.v1"
MODEL_CONTRACT_DIGEST = (
    "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
)
RESTART_PROBE = PROJECT_ROOT / "tests" / "provider_contract_restart_probe.py"


class ProviderContractReleaseAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_release_replacement_republishes_exact_model_identity_after_restart(
        self,
    ) -> None:
        from branespace.app.services.plugin_runtime import (
            inspect_plugin_runtime_loading,
            load_plugin_runtime_providers,
        )
        from branespace.app.services.plugins.commands import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import initialize_database
        from branespace.kernel.domain.commands import LOCAL_CLI_COMMAND_ORIGIN
        from branespace.kernel.domain.plugins import PluginLifecycleState

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            stage_release_from_commit(source_root, LEGACY_RELEASE_COMMIT)
            app_home = ensure_home(root / ".branespace")
            initialize_database(app_home)

            old_install = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            old_enable = enable_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            old_activation = activate_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            old_runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            old_identity = _only_identity(old_runtime, PLUGIN_ID)

            stage_plugin(source_root)
            replacement = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            inactive_runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            inactive_plugin = next(
                result
                for result in inactive_runtime.plugin_results
                if result.plugin_id == PLUGIN_ID
            )

            new_enable = enable_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            new_activation = activate_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            new_runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            new_identity = _only_identity(new_runtime, PLUGIN_ID)
            sidecar = _only_sidecar(new_runtime, COMPOSITE_PROVIDER_ID)
            inspection = inspect_plugin_runtime_loading(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            fresh = _run_fresh_process_inspection(app_home, source_root)

        self.assertEqual(old_install.state, PluginLifecycleState.INSTALLED.value)
        self.assertFalse(old_install.release_replaced)
        self.assertEqual(old_enable.state, PluginLifecycleState.ENABLED.value)
        self.assertTrue(old_activation.activated)
        self.assertEqual(old_runtime.provider_contract_sidecars, ())
        self.assertIsNone(old_identity.runtime_artifact_revision)
        self.assertEqual(
            {
                descriptor.provider_id
                for descriptor in old_runtime.active_capabilities.descriptors()
                if descriptor.provider_plugin_id == PLUGIN_ID
            },
            {AGENT_PROVIDER_ID, COMPOSITE_PROVIDER_ID},
        )

        self.assertTrue(replacement.release_replaced)
        self.assertEqual(replacement.state, PluginLifecycleState.INSTALLED.value)
        self.assertEqual(inactive_plugin.state.value, "skipped_not_activated")
        self.assertEqual(inactive_runtime.provider_contract_sidecars, ())
        self.assertNotIn(
            COMPOSITE_PROVIDER_ID,
            {
                descriptor.provider_id
                for descriptor in inactive_runtime.active_capabilities.descriptors()
            },
        )

        self.assertEqual(new_enable.state, PluginLifecycleState.ENABLED.value)
        self.assertTrue(new_activation.activated)
        self.assertFalse(new_activation.already_activated)
        self.assertRegex(new_identity.runtime_artifact_revision or "", r"^sha256:[0-9a-f]{64}$")
        self.assertNotEqual(old_identity.manifest_digest, new_identity.manifest_digest)
        self.assertEqual(new_identity.manifest_digest, new_activation.manifest_digest)
        self.assertEqual(len(new_runtime.provider_contract_sidecars), 1)
        self.assertEqual(sidecar.provider_id, COMPOSITE_PROVIDER_ID)
        self.assertEqual(sidecar.provider_plugin_id, PLUGIN_ID)
        self.assertEqual(sidecar.capability_name, "model.infer")
        self.assertEqual(sidecar.steward_plugin_id, MODEL_CONTRACT_STEWARD_PLUGIN_ID)
        self.assertEqual(sidecar.contract_id, MODEL_CONTRACT_ID)
        self.assertEqual(sidecar.contract_digest, MODEL_CONTRACT_DIGEST)
        self.assertEqual(sidecar.activated_manifest_digest, new_identity.manifest_digest)
        self.assertEqual(
            sidecar.runtime_artifact_revision,
            new_identity.runtime_artifact_revision,
        )
        self.assertNotIn(
            AGENT_PROVIDER_ID,
            {item.provider_id for item in new_runtime.provider_contract_sidecars},
        )

        self.assertEqual(inspection.provider_contract_sidecar_count, 1)
        self.assertEqual(inspection.provider_contract_sidecar_omitted_count, 0)
        self.assertEqual(
            {item.provider_id for item in inspection.active_providers},
            {AGENT_PROVIDER_ID, COMPOSITE_PROVIDER_ID},
        )
        self.assertTrue(
            all(not result.provider_contract_sidecars for result in inspection.plugin_results)
        )
        self.assertEqual(
            fresh["active_provider_ids"],
            [AGENT_PROVIDER_ID, COMPOSITE_PROVIDER_ID],
        )
        self.assertEqual(fresh["manifest_digest"], new_identity.manifest_digest)
        self.assertEqual(
            fresh["runtime_artifact_revision"],
            new_identity.runtime_artifact_revision,
        )
        self.assertEqual(
            fresh["sidecars"],
            [
                {
                    "provider_id": COMPOSITE_PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "capability_name": "model.infer",
                    "activated_manifest_digest": new_identity.manifest_digest,
                    "runtime_artifact_revision": new_identity.runtime_artifact_revision,
                    "steward_plugin_id": MODEL_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_CONTRACT_ID,
                    "contract_digest": MODEL_CONTRACT_DIGEST,
                }
            ],
        )


def stage_release_from_commit(source_root: Path, commit: str) -> Path:
    shutil.copytree(
        branespace_repo() / "plugins" / "core.models",
        source_root / "core.models",
        dirs_exist_ok=True,
    )
    plugin_dir = source_root / "agentic_engine"
    for relative_path in (
        "plugin.json",
        "agentic_engine_runtime/__init__.py",
        "agentic_engine_runtime/runtime.py",
    ):
        destination = plugin_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = subprocess.run(
            ["git", "show", f"{commit}:{relative_path}"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=True,
        ).stdout
        destination.write_bytes(content)
    return plugin_dir


def _only_identity(runtime, plugin_id: str):
    matches = tuple(
        identity
        for identity in runtime.activated_manifest_digests
        if identity.plugin_id == plugin_id
    )
    if len(matches) != 1:
        raise AssertionError(f"expected one identity for {plugin_id}, got {len(matches)}")
    return matches[0]


def _only_sidecar(runtime, provider_id: str):
    matches = tuple(
        sidecar
        for sidecar in runtime.provider_contract_sidecars
        if sidecar.provider_id == provider_id
    )
    if len(matches) != 1:
        raise AssertionError(f"expected one sidecar for {provider_id}, got {len(matches)}")
    return matches[0]


def _run_fresh_process_inspection(
    app_home: Path,
    source_root: Path,
) -> dict[str, object]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, str(RESTART_PROBE), str(app_home), str(source_root)],
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(
            "provider contract restart probe failed: "
            f"code={completed.returncode}; stderr={completed.stderr!r}; "
            f"stdout={completed.stdout!r}"
        )
    return json.loads(completed.stdout)


if __name__ == "__main__":
    unittest.main()
