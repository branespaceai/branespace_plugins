from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.engine_sources import command_bytes, project_source
from tests.test_agentic_engine_plugin import (
    AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
    AGENTIC_ENGINE_RUNTIME_ARTIFACT_REVISION,
    COMPACTION_CONTRACT_REQUIREMENT,
    MODEL_INFER_CONTRACT_REQUIREMENT,
    PROJECT_ROOT,
    branespace_repo,
    import_branespace_host,
    stage_plugin,
)
from tests.test_deployment_fixture import (
    CALLER_PLUGIN_ID,
    DOWNSTREAM_PLUGIN_ID,
    DOWNSTREAM_PROVIDER_ID,
    MODEL_ID,
    _fixture_store,
    _install_enable_activate,
    _write_caller_fixture,
    _write_downstream_fixture,
)

PLUGIN_ID = "ai.branespace.core.agentic_engine"
COMPACTION_PLUGIN_ID = "ai.branespace.context.compaction"
COMPOSITE_PROVIDER_ID = f"{PLUGIN_ID}.default"
AGENT_PROVIDER_ID = f"{PLUGIN_ID}.agent_run"
MEMORY_AWARE_AGENT_PROVIDER_ID = f"{AGENT_PROVIDER_ID}.memory_aware"
SEQUENTIAL_AGENT_PROVIDER_ID = f"{AGENT_PROVIDER_ID}.sequential_trusted_host"
PREDECESSOR_RELEASE_COMMIT = "c1bb9d2a6e127def7b5c12bf68a89ef481f5cbf5"
MODEL_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.models"
MODEL_CONTRACT_ID = "model.infer.v1"
MODEL_CONTRACT_DIGEST = "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
MODEL_CONTEXTUAL_CONTRACT_ID = "model.infer.contextual.v1"
MODEL_CONTEXTUAL_CONTRACT_DIGEST = (
    "sha256:40b02e8518d103cf3fd3a879f8c52c6f96093ef61f065347c6bcd4f871df1147"
)
MEMORY_AWARE_REQUIREMENT_DIGEST = (
    "sha256:76aeb106be46b8d0b41445aaedc3e5b4f33f867bd5747a6d9bfa6ba0686c588e"
)
AGENT_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.agent_runtime"
AGENT_CONTRACT_ID = "agent.run.sequential.trusted_host.v1"
AGENT_CONTRACT_DIGEST = "sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"
AGENT_CONTEXTUAL_CONTRACT_ID = "agent.run.sequential.contextual_trusted_host.v1"
AGENT_CONTEXTUAL_CONTRACT_DIGEST = (
    "sha256:b8880b2dc5ca8fd8638157dc7bab088c15cd0f673428f470394b7efb0e92a279"
)
AGENT_CONVERSATION_TOOLS_CONTRACT_ID = "agent.run.sequential.conversation_tools_trusted_host.v4"
AGENT_CONVERSATION_TOOLS_CONTRACT_DIGEST = (
    "sha256:d96b15136d82933a62cfe00199e876d365210e0ddbef7ceb85844f5a5b483454"
)
AGENT_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_ID = (
    "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
)
AGENT_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_DIGEST = (
    "sha256:129bdadad499982b74261eb470129c54bba1efc1dc6b3951ea5f8aab32492443"
)
SEQUENTIAL_AGENT_CONTRACTS = (
    (AGENT_CONTRACT_ID, AGENT_CONTRACT_DIGEST),
    (AGENT_CONTEXTUAL_CONTRACT_ID, AGENT_CONTEXTUAL_CONTRACT_DIGEST),
    (
        AGENT_CONVERSATION_TOOLS_CONTRACT_ID,
        AGENT_CONVERSATION_TOOLS_CONTRACT_DIGEST,
    ),
    (
        AGENT_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_ID,
        AGENT_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
    ),
    *(
        (item["contract_id"], item["contract_digest"])
        for item in AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES
    ),
)
RESTART_PROBE = PROJECT_ROOT / "tests" / "provider_contract_restart_probe.py"


class ProviderContractReleaseAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_release_replacement_reauthorizes_and_republishes_identity_after_restart(
        self,
    ) -> None:
        from branespace.app.services.agents.runs.core.authority_commands import (
            grant_agent_run_authority,
        )
        from branespace.app.services.extensions.management.contract_inspection.queries import (
            list_plugin_contracts,
        )
        from branespace.app.services.extensions.management.lifecycle.commands import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.app.services.extensions.runtime import (
            inspect_plugin_runtime_loading,
            load_plugin_runtime_providers,
        )
        from branespace.app.services.models.inference.authority_commands import (
            grant_model_inference_authority,
        )
        from branespace.kernel.domain.extensions.plugins import PluginLifecycleState
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _fixture_store(Path(tmpdir)) as (app_home, storage),
        ):
            root = Path(tmpdir)
            source_root = root / "plugins"
            call_log = root / "release-model-calls.log"
            stage_release_from_commit(source_root, PREDECESSOR_RELEASE_COMMIT)
            _write_downstream_fixture(
                source_root,
                behavior="success",
                failure_detail=None,
                call_log_path=call_log,
            )
            _write_caller_fixture(source_root, requires=["agent.run"])
            _install_enable_activate(app_home, source_root, DOWNSTREAM_PLUGIN_ID)

            old_install = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            old_enable = enable_plugin(
                plugin_source_roots=(source_root,),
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
            _install_enable_activate(app_home, source_root, CALLER_PLUGIN_ID)
            old_contracts = list_plugin_contracts(plugin_source_roots=(source_root,))
            old_runtime = load_plugin_runtime_providers(
                storage_provider=storage,
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            old_identity = _only_identity(old_runtime, PLUGIN_ID)
            old_sidecar = _only_sidecar(
                old_runtime,
                COMPOSITE_PROVIDER_ID,
                MODEL_CONTRACT_ID,
            )
            old_sequential_sidecar = _only_sidecar(
                old_runtime,
                SEQUENTIAL_AGENT_PROVIDER_ID,
                AGENT_CONTRACT_ID,
            )
            model_grant = grant_model_inference_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=PLUGIN_ID,
                provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
                actor_id="external-release-test",
            )
            old_agent_grant = grant_agent_run_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
                actor_id="external-release-test",
            )
            old_invocation = _invoke_agent_run(app_home, source_root, "old-release")

            stage_plugin(source_root)
            new_contracts = list_plugin_contracts(plugin_source_roots=(source_root,))
            replacement = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                actor_id="external-release-test",
            )
            inactive_runtime = load_plugin_runtime_providers(
                storage_provider=storage,
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            inactive_plugin = next(
                result
                for result in inactive_runtime.plugin_results
                if result.plugin_id == PLUGIN_ID
            )

            _install_enable_activate(app_home, source_root, COMPACTION_PLUGIN_ID)
            new_enable = enable_plugin(
                plugin_source_roots=(source_root,),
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
            self.assertTrue(new_activation.activated, new_activation.failure_detail)
            new_runtime = load_plugin_runtime_providers(
                storage_provider=storage,
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            new_identity = _only_identity(new_runtime, PLUGIN_ID)
            sidecar = _only_sidecar(
                new_runtime,
                COMPOSITE_PROVIDER_ID,
                MODEL_CONTRACT_ID,
            )
            stale_grant_invocation = _invoke_agent_run(
                app_home,
                source_root,
                "stale-grant",
            )
            new_agent_grant = grant_agent_run_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
                actor_id="external-release-test",
            )
            new_invocation = _invoke_agent_run(app_home, source_root, "new-release")
            inspection = inspect_plugin_runtime_loading(
                storage_provider=storage,
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            fresh = _run_fresh_process_inspection(app_home, source_root)
            call_lines = call_log.read_text(encoding="utf-8").splitlines()

        self.assertEqual(old_install.state, PluginLifecycleState.INSTALLED.value)
        self.assertEqual(old_install.version, "0.2.0")
        self.assertFalse(old_install.release_replaced)
        self.assertEqual(old_enable.state, PluginLifecycleState.ENABLED.value)
        self.assertTrue(old_activation.activated)
        self.assertRegex(
            old_identity.runtime_artifact_revision or "",
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(
            old_sidecar.activated_manifest_digest,
            old_identity.manifest_digest,
        )
        self.assertEqual(
            old_sidecar.runtime_artifact_revision,
            old_identity.runtime_artifact_revision,
        )
        self.assertEqual(len(old_runtime.provider_contract_sidecars), 2)
        self.assertEqual(
            (
                old_sequential_sidecar.provider_plugin_id,
                old_sequential_sidecar.capability_name,
                old_sequential_sidecar.steward_plugin_id,
                old_sequential_sidecar.contract_id,
                old_sequential_sidecar.contract_digest,
                old_sequential_sidecar.activated_manifest_digest,
                old_sequential_sidecar.runtime_artifact_revision,
            ),
            (
                PLUGIN_ID,
                "agent.run",
                AGENT_CONTRACT_STEWARD_PLUGIN_ID,
                AGENT_CONTRACT_ID,
                AGENT_CONTRACT_DIGEST,
                old_identity.manifest_digest,
                old_identity.runtime_artifact_revision,
            ),
        )
        self.assertEqual(
            _contract_reference_identity(
                _only_plugin_contract_reference(old_contracts, direction="requires")
            ),
            _expected_contract_reference_identity(),
        )
        self.assertEqual(
            _contract_reference_identity(
                _only_plugin_contract_reference(old_contracts, direction="provides")
            ),
            _expected_contract_reference_identity(),
        )
        self.assertEqual(
            {
                descriptor.provider_id
                for descriptor in old_runtime.active_capabilities.descriptors()
                if descriptor.provider_plugin_id == PLUGIN_ID
            },
            {
                AGENT_PROVIDER_ID,
                MEMORY_AWARE_AGENT_PROVIDER_ID,
                SEQUENTIAL_AGENT_PROVIDER_ID,
                COMPOSITE_PROVIDER_ID,
            },
        )
        self.assertFalse(model_grant.already_granted)
        self.assertFalse(old_agent_grant.already_granted)
        self.assertEqual(old_invocation.invocation_state, "succeeded")

        self.assertTrue(replacement.release_replaced)
        self.assertEqual(replacement.version, "0.3.49")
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
        self.assertFalse(new_activation.already_activated)
        self.assertRegex(
            new_identity.runtime_artifact_revision or "",
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(
            new_identity.runtime_artifact_revision,
            AGENTIC_ENGINE_RUNTIME_ARTIFACT_REVISION,
        )
        self.assertNotEqual(old_identity.manifest_digest, new_identity.manifest_digest)
        self.assertNotEqual(
            old_identity.runtime_artifact_revision,
            new_identity.runtime_artifact_revision,
        )
        self.assertEqual(new_identity.manifest_digest, new_activation.manifest_digest)
        self.assertEqual(
            _contract_reference_identity(
                _only_plugin_contract_reference(
                    new_contracts,
                    direction="provides",
                    contract_id=MODEL_CONTRACT_ID,
                )
            ),
            _expected_contract_reference_identity(),
        )
        self.assertEqual(
            _contract_reference_identity(
                _only_plugin_contract_reference(
                    new_contracts,
                    direction="requires",
                    contract_id=MODEL_CONTEXTUAL_CONTRACT_ID,
                )
            ),
            (
                "model.infer",
                MODEL_CONTRACT_STEWARD_PLUGIN_ID,
                MODEL_CONTEXTUAL_CONTRACT_ID,
                MODEL_CONTEXTUAL_CONTRACT_DIGEST,
                MODEL_CONTEXTUAL_CONTRACT_DIGEST,
                True,
                (),
            ),
        )
        for contract_id, contract_digest in SEQUENTIAL_AGENT_CONTRACTS:
            with self.subTest(contract_id=contract_id):
                self.assertEqual(
                    _contract_reference_identity(
                        _only_plugin_contract_reference(
                            new_contracts,
                            direction="provides",
                            capability_name="agent.run",
                            contract_id=contract_id,
                        )
                    ),
                    (
                        "agent.run",
                        AGENT_CONTRACT_STEWARD_PLUGIN_ID,
                        contract_id,
                        contract_digest,
                        contract_digest,
                        True,
                        (),
                    ),
                )
        self.assertEqual(
            _contract_reference_identity(
                _only_plugin_contract_reference(
                    new_contracts,
                    direction="requires",
                    contract_id=MODEL_CONTRACT_ID,
                )
            ),
            _expected_contract_reference_identity(),
        )
        self.assertEqual(
            len(new_runtime.provider_contract_sidecars), 2 + len(SEQUENTIAL_AGENT_CONTRACTS)
        )
        compaction_reference = COMPACTION_CONTRACT_REQUIREMENT["accepts"][0]
        compaction_sidecar = _only_sidecar(
            new_runtime, f"{COMPACTION_PLUGIN_ID}.default", compaction_reference["contract_id"]
        )
        self.assertEqual(compaction_sidecar.provider_plugin_id, COMPACTION_PLUGIN_ID)
        self.assertEqual(
            compaction_sidecar.capability_name, COMPACTION_CONTRACT_REQUIREMENT["name"]
        )
        self.assertEqual(
            compaction_sidecar.steward_plugin_id, compaction_reference["steward_plugin_id"]
        )
        self.assertEqual(
            compaction_sidecar.contract_digest, compaction_reference["contract_digest"]
        )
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
            MEMORY_AWARE_AGENT_PROVIDER_ID,
            {item.provider_id for item in new_runtime.provider_contract_sidecars},
        )
        for contract_id, contract_digest in SEQUENTIAL_AGENT_CONTRACTS:
            sequential_sidecar = _only_sidecar(
                new_runtime,
                SEQUENTIAL_AGENT_PROVIDER_ID,
                contract_id,
            )
            with self.subTest(sidecar_contract_id=contract_id):
                self.assertEqual(
                    (
                        sequential_sidecar.provider_plugin_id,
                        sequential_sidecar.capability_name,
                        sequential_sidecar.steward_plugin_id,
                        sequential_sidecar.contract_id,
                        sequential_sidecar.contract_digest,
                    ),
                    (
                        PLUGIN_ID,
                        "agent.run",
                        AGENT_CONTRACT_STEWARD_PLUGIN_ID,
                        contract_id,
                        contract_digest,
                    ),
                )
        self.assertEqual(stale_grant_invocation.invocation_state, "admission_denied")
        self.assertEqual(
            stale_grant_invocation.invocation_reason,
            "exact agent run authority is required.",
        )
        self.assertIsNone(stale_grant_invocation.job_id)
        self.assertNotEqual(
            old_agent_grant.authority_scope_digest,
            new_agent_grant.authority_scope_digest,
        )
        self.assertNotEqual(
            old_agent_grant.binding_digest,
            new_agent_grant.binding_digest,
        )
        self.assertFalse(new_agent_grant.already_granted)
        self.assertEqual(new_invocation.invocation_state, "succeeded")
        self.assertEqual(call_lines, ["called", "called"])

        self.assertEqual(
            inspection.provider_contract_sidecar_count, 2 + len(SEQUENTIAL_AGENT_CONTRACTS)
        )
        self.assertEqual(inspection.provider_contract_sidecar_omitted_count, 0)
        self.assertEqual(
            {
                item.provider_id
                for item in inspection.active_providers
                if item.provider_plugin_id == PLUGIN_ID
            },
            {
                AGENT_PROVIDER_ID,
                MEMORY_AWARE_AGENT_PROVIDER_ID,
                SEQUENTIAL_AGENT_PROVIDER_ID,
                COMPOSITE_PROVIDER_ID,
            },
        )
        self.assertTrue(
            all(not result.provider_contract_sidecars for result in inspection.plugin_results)
        )
        self.assertEqual(
            fresh["active_provider_ids"],
            [
                AGENT_PROVIDER_ID,
                MEMORY_AWARE_AGENT_PROVIDER_ID,
                SEQUENTIAL_AGENT_PROVIDER_ID,
                COMPOSITE_PROVIDER_ID,
            ],
        )
        self.assertEqual(fresh["manifest_digest"], new_identity.manifest_digest)
        self.assertEqual(
            fresh["runtime_artifact_revision"],
            new_identity.runtime_artifact_revision,
        )
        fresh_sidecars = {
            (item["provider_id"], item["contract_id"]): item for item in fresh["sidecars"]
        }
        self.assertEqual(len(fresh_sidecars), len(fresh["sidecars"]))
        expected_fresh_sidecars = {
            (COMPOSITE_PROVIDER_ID, MODEL_CONTRACT_ID): {
                "provider_id": COMPOSITE_PROVIDER_ID,
                "provider_plugin_id": PLUGIN_ID,
                "capability_name": "model.infer",
                "activated_manifest_digest": new_identity.manifest_digest,
                "runtime_artifact_revision": new_identity.runtime_artifact_revision,
                "steward_plugin_id": MODEL_CONTRACT_STEWARD_PLUGIN_ID,
                "contract_id": MODEL_CONTRACT_ID,
                "contract_digest": MODEL_CONTRACT_DIGEST,
            },
        }
        expected_fresh_sidecars.update(
            {
                (SEQUENTIAL_AGENT_PROVIDER_ID, contract_id): {
                    "provider_id": SEQUENTIAL_AGENT_PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "capability_name": "agent.run",
                    "activated_manifest_digest": new_identity.manifest_digest,
                    "runtime_artifact_revision": new_identity.runtime_artifact_revision,
                    "steward_plugin_id": AGENT_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": contract_id,
                    "contract_digest": contract_digest,
                }
                for contract_id, contract_digest in SEQUENTIAL_AGENT_CONTRACTS
            }
        )
        self.assertEqual(fresh_sidecars, expected_fresh_sidecars)
        expected_requirements = [
            {
                "capability_name": requirement["name"],
                "steward_plugin_id": reference["steward_plugin_id"],
                "contract_id": reference["contract_id"],
                "declared_contract_digest": reference["contract_digest"],
                "available_contract_digest": reference["contract_digest"],
                "reference_resolved": True,
                "failure_codes": [],
            }
            for requirement in (COMPACTION_CONTRACT_REQUIREMENT, MODEL_INFER_CONTRACT_REQUIREMENT)
            for reference in sorted(requirement["accepts"], key=lambda row: row["contract_id"])
        ]
        self.assertEqual(fresh["contract_requirements"], expected_requirements)
        self.assertEqual(
            fresh["memory_aware_requirements"],
            [
                {
                    "provider_id": MEMORY_AWARE_AGENT_PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "execution_profile": "agent.run.single_move.memory_aware.v1",
                    "digest": MEMORY_AWARE_REQUIREMENT_DIGEST,
                    "accepted_base_block_registration_attempts": 1,
                    "accepted_bound_recall_callback_attempts": 1,
                    "accepted_bound_model_callback_attempts": 1,
                }
            ],
        )


def _invoke_agent_run(app_home: Path, source_root: Path, text: str):
    from branespace.app.services.agents.runs.core.commands import invoke_agent_run
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    return invoke_agent_run(
        home=app_home,
        caller_plugin_id=CALLER_PLUGIN_ID,
        request_payload={
            "schema_version": 1,
            "goal": [{"type": "text", "text": text}],
            "metadata": {},
        },
        agent_provider_id=AGENT_PROVIDER_ID,
        model_provider_id=DOWNSTREAM_PROVIDER_ID,
        model_id=MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
    )


def _plugin_contract_references(catalog, *, direction: str):
    return tuple(
        reference
        for reference in catalog.capability_contract_references
        if reference.declaring_plugin_id == PLUGIN_ID and reference.direction == direction
    )


def _only_plugin_contract_reference(
    catalog,
    *,
    direction: str,
    capability_name: str = "model.infer",
    contract_id: str | None = None,
):
    matches = tuple(
        reference
        for reference in _plugin_contract_references(catalog, direction=direction)
        if reference.capability_name == capability_name
        and (contract_id is None or reference.contract_id == contract_id)
    )
    if len(matches) != 1:
        raise AssertionError(f"expected one {direction} contract reference, got {len(matches)}")
    return matches[0]


def _contract_reference_identity(reference) -> tuple[object, ...]:
    return (
        reference.capability_name,
        reference.declared_steward_plugin_id,
        reference.contract_id,
        reference.declared_contract_digest,
        reference.available_contract_digest,
        reference.reference_resolved,
        reference.failure_codes,
    )


def _expected_contract_reference_identity() -> tuple[object, ...]:
    return (
        "model.infer",
        MODEL_CONTRACT_STEWARD_PLUGIN_ID,
        MODEL_CONTRACT_ID,
        MODEL_CONTRACT_DIGEST,
        MODEL_CONTRACT_DIGEST,
        True,
        (),
    )


def stage_release_from_commit(source_root: Path, commit: str) -> Path:
    for steward_dirname in ("core.models", "core.agent_runtime"):
        shutil.copytree(
            branespace_repo() / "plugins" / steward_dirname,
            source_root / steward_dirname,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    plugin_dir = source_root / "agentic_engine"
    repository = project_source(
        PROJECT_ROOT, project_name="agentic_engine", label="Engine"
    ).repository_root
    # The predecessor commit predates the monorepo import and stores the plugin at its root.
    for relative_path in (
        "plugin.json",
        "agentic_engine_runtime/__init__.py",
        "agentic_engine_runtime/runtime.py",
        "agentic_engine_runtime/sequential.py",
    ):
        destination = plugin_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = command_bytes(
            "-C",
            str(repository),
            "show",
            f"{commit}:{relative_path}",
        )
        destination.write_bytes(content)
    return plugin_dir


def _only_identity(runtime, plugin_id: str):
    matches = tuple(
        identity
        for identity in runtime.activated_manifest_digests
        if identity.plugin_id == plugin_id
    )
    if len(matches) != 1:
        result = next(row for row in runtime.plugin_results if row.plugin_id == plugin_id)
        raise AssertionError(
            f"expected one activated identity for {plugin_id}, got {len(matches)}: {result.state.value}"
        )
    return matches[0]


def _only_sidecar(runtime, provider_id: str, contract_id: str):
    matches = tuple(
        sidecar
        for sidecar in runtime.provider_contract_sidecars
        if sidecar.provider_id == provider_id and sidecar.contract_id == contract_id
    )
    if len(matches) != 1:
        raise AssertionError(
            f"expected one sidecar for {provider_id}/{contract_id}, got {len(matches)}"
        )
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
