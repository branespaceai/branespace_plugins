from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

_ROOT = Path(__file__).resolve().parents[1]
_CORE_ROOT_VALUE = os.environ.get("BRANESPACE_CORE_ROOT")
if _CORE_ROOT_VALUE is not None:
    _CORE_ROOT = Path(_CORE_ROOT_VALUE).expanduser().resolve(strict=True)
    if str(_CORE_ROOT) not in sys.path:
        sys.path.insert(0, str(_CORE_ROOT))

from branespace.app.services.memory_operations.active_generation_pin_values import (  # noqa: E402
    _MemoryActiveGenerationPinState,
    _MemoryObservePrebindingPlan,
    _MemoryObservePrebindingSelection,
    _MemoryRecallPrebindingPlan,
    _MemoryRecallPrebindingSelection,
)
from branespace.app.services.memory_operations.active_generation_pins import (  # noqa: E402
    _admit_memory_observe_plan,
    _admit_memory_recall_plan,
)
from branespace.app.services.memory_operations.authority_commands import (  # noqa: E402
    grant_memory_observe_authority,
    grant_memory_recall_authority,
)
from branespace.app.services.memory_operations.bindings import (  # noqa: E402
    MemoryRetentionInferenceDependency,
)
from branespace.app.services.memory_operations.coordinator import (  # noqa: E402
    _coordinate_memory_observe_plan,
    _coordinate_memory_recall_plan,
)
from branespace.app.services.memory_operations.dtos import (  # noqa: E402
    MemoryDownstreamFlowProfile,
    MemoryLimitsProfile,
    MemoryPolicyProfile,
    MemoryRecipientProfile,
    MemoryScopeProfile,
)
from branespace.app.services.memory_operations.observations import (  # noqa: E402
    _seal_memory_observe_envelope,
)
from branespace.app.services.model_embedding.authority_commands import (  # noqa: E402
    grant_model_embedding_authority,
)
from branespace.app.services.model_inference.authority_commands import (  # noqa: E402
    grant_model_inference_authority,
)
from branespace.app.services.model_inference.bindings import (  # noqa: E402
    model_inference_provider_binding_context_from_plan,
    plan_model_inference_provider_bindings,
)
from branespace.app.services.plugin_runtime import (  # noqa: E402
    handler_ready_active_capabilities,
    load_plugin_runtime_providers,
    mount_plugin_runtime,
)
from branespace.app.services.plugin_settings import replace_plugin_settings  # noqa: E402
from branespace.data_layer.sqlite.database.manager import database_path  # noqa: E402
from branespace.data_layer.sqlite.plugins.migrations import (  # noqa: E402
    connect_plugin_database,
    plugin_database_path,
)
from branespace.kernel.domain.commands import LOCAL_CLI_COMMAND_ORIGIN  # noqa: E402
from branespace.kernel.domain.model_inference import (  # noqa: E402
    MODEL_INFER_CAPABILITY_NAME,
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.kernel.domain.model_inference_authority import (  # noqa: E402
    ModelInferenceAuthorityScope,
)
from tests.model_embedding_provider_fixture import (  # noqa: E402
    FIXTURE_MODEL_ID as EMBEDDING_MODEL_ID,
)
from tests.model_embedding_provider_fixture import (  # noqa: E402
    FIXTURE_PROVIDER_ID as EMBEDDING_PROVIDER_ID,
)
from tests.model_embedding_provider_fixture import (  # noqa: E402
    FIXTURE_PROVIDER_PLUGIN_ID as EMBEDDING_PROVIDER_PLUGIN_ID,
)
from tests.model_embedding_provider_fixture import (  # noqa: E402
    _copy_contract_steward,
    _write_provider_plugin,
)
from tests.test_capability_admission_inspection import (  # noqa: E402
    initialized_home,
    install_enable_activate_plugin,
)
from tests.test_memory_active_generation_pin_materialization import (  # noqa: E402
    CORE_MEMORY_MANIFEST,
    _make_steward_activatable,
)

_MEMORY_PLUGIN_ID = "ai.branespace.memory.local_vector"
_OBSERVE_PROVIDER_ID = f"{_MEMORY_PLUGIN_ID}.observe"
_RECALL_PROVIDER_ID = f"{_MEMORY_PLUGIN_ID}.recall"
_CALLER_PLUGIN_ID = "ai.branespace.fixture.local_vector_memory_caller"
_INFERENCE_PLUGIN_ID = "ai.branespace.fixture.local_vector_memory_inference"
_INFERENCE_PROVIDER_ID = f"{_INFERENCE_PLUGIN_ID}.deterministic"
_RETENTION_MODEL_ID = "fixture.memory.retention.json.v1"
_SCOPE_ID = "fixture.memory.scope.production_acceptance.v1"
_PROMPT = "Private prompt sentinel production-memory-6f31"
_PROPOSITION = "Ivan lives in Warsaw."


class LocalVectorMemoryCoreAcceptanceTests(unittest.TestCase):
    def test_real_core_observe_then_recall_keeps_semantics_private(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = _build_fixture(Path(temporary))
            self.addCleanup(lambda: asyncio.run(fixture[3].stop()))
            app_home, source_root, runtime, mounted = fixture
            retention = _retention_dependency(runtime)

            observe_selection = _MemoryObservePrebindingSelection(
                provider_id=_OBSERVE_PROVIDER_ID,
                participant_ordinal=0,
                participant_required=True,
                memory_scope=MemoryScopeProfile(_SCOPE_ID),
                recipient=MemoryRecipientProfile("fixture.memory.recipient.agent.v1"),
                downstream_flow=MemoryDownstreamFlowProfile(
                    "fixture.memory.flow.agent_model.v1"
                ),
                policy=MemoryPolicyProfile(
                    "agent.memory_policy.persistence_admitted.v1"
                ),
                limits=MemoryLimitsProfile("agent.memory_limits.bounded.v1"),
                dependency_id="fixture.memory.dependencies.production_observe.v1",
                retention_inference=retention,
            )
            observe_prebinding = _MemoryObservePrebindingPlan(
                caller_plugin_id=_CALLER_PLUGIN_ID,
                selections=(observe_selection,),
            )
            admitted_observe = _admit_memory_observe_plan(
                home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
                prebinding_plan=observe_prebinding,
            )
            try:
                self.assertIs(
                    admitted_observe.lanes[0].pin_state,
                    _MemoryActiveGenerationPinState.EMPTY,
                )
                grant_memory_observe_authority(
                    home=app_home,
                    caller_plugin_id=_CALLER_PLUGIN_ID,
                    selection=admitted_observe.plan.participants[0].selection,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
            finally:
                admitted_observe._revoke()
            _grant_children(app_home, source_root)
            envelope = _seal_memory_observe_envelope(
                text_inputs=(_PROMPT,),
                causal_exclusion_id=str(uuid4()),
            )

            observed = _coordinate_memory_observe_plan(
                app_home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
                prebinding_plan=observe_prebinding,
                envelope=envelope,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                vault=None,
                revalidate_outer_flow=lambda: None,
            )

            self.assertEqual(observed.fanout_state, "completed")
            self.assertEqual(len(observed.lanes), 1)
            self.assertEqual(observed.lanes[0].lane_state, "observed")
            self.assertEqual(observed.lanes[0].invocation_state, "succeeded")
            self.assertEqual(observed.lanes[0].disposition, "retained")
            private_path = plugin_database_path(app_home, plugin_id=_MEMORY_PLUGIN_ID)
            connection = connect_plugin_database(private_path)
            try:
                self.assertEqual(
                    tuple(
                        tuple(row)
                        for row in connection.execute(
                            "SELECT proposition_text FROM memory_revisions"
                        ).fetchall()
                    ),
                    ((_PROPOSITION,),),
                )
                self.assertEqual(
                    tuple(
                        connection.execute(
                            "SELECT COUNT(*) FROM memory_vectors"
                        ).fetchone()
                    ),
                    (1,),
                )
                generation_pin = connection.execute(
                    "SELECT generation_pin FROM memory_generations WHERE state = 'active'"
                ).fetchone()[0]
            finally:
                connection.close()

            recall_selection = _MemoryRecallPrebindingSelection(
                provider_id=_RECALL_PROVIDER_ID,
                participant_ordinal=0,
                participant_required=True,
                memory_scope=MemoryScopeProfile(_SCOPE_ID),
                recipient=MemoryRecipientProfile("fixture.memory.recipient.agent.v1"),
                downstream_flow=MemoryDownstreamFlowProfile(
                    "fixture.memory.flow.agent_model.v1"
                ),
                policy=MemoryPolicyProfile(
                    "agent.memory_policy.persistence_admitted.v1"
                ),
                limits=MemoryLimitsProfile("agent.memory_limits.bounded.v1"),
                dependency_id="fixture.memory.dependencies.production_recall.v1",
            )
            recall_prebinding = _MemoryRecallPrebindingPlan(
                caller_plugin_id=_CALLER_PLUGIN_ID,
                selections=(recall_selection,),
            )
            admitted_recall = _admit_memory_recall_plan(
                home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
                prebinding_plan=recall_prebinding,
            )
            try:
                recall_lane = admitted_recall.lanes[0]
                self.assertIs(
                    recall_lane.pin_state, _MemoryActiveGenerationPinState.ACTIVE
                )
                assert recall_lane._active_pin is not None
                self.assertEqual(
                    recall_lane._active_pin._reveal_for_same_provider_context(),
                    generation_pin,
                )
                grant_memory_recall_authority(
                    home=app_home,
                    caller_plugin_id=_CALLER_PLUGIN_ID,
                    selection=admitted_recall.plan.participants[0].selection,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
            finally:
                admitted_recall._revoke()

            recalled = _coordinate_memory_recall_plan(
                app_home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
                prebinding_plan=recall_prebinding,
                text_inputs=(_PROMPT,),
                parent_operation_id=str(uuid4()),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                vault=None,
                revalidate_outer_flow=lambda: None,
            )

            self.assertEqual(recalled.fanout_state, "succeeded")
            self.assertEqual(len(recalled.lanes), 1)
            self.assertEqual(recalled.lanes[0].lane_state, "contributed")
            self.assertEqual(recalled.lanes[0].invocation_state, "succeeded")
            self.assertEqual(recalled.lanes[0].item_count, 1)
            self.assertEqual(
                tuple(item.text for item in recalled.items), (_PROPOSITION,)
            )
            self.assertEqual(recalled.items[0].provider_id, _RECALL_PROVIDER_ID)
            self.assertEqual(recalled.items[0].provider_plugin_id, _MEMORY_PLUGIN_ID)
            self.assertEqual(recalled.items[0].participant_ordinal, 0)
            self.assertEqual(recalled.items[0].item_ordinal, 0)
            kernel_bytes = database_path(app_home).read_bytes()
            self.assertNotIn(_PROMPT.encode(), kernel_bytes)
            self.assertNotIn(_PROPOSITION.encode(), kernel_bytes)
            self.assertNotIn(_PROMPT, repr(observed))
            self.assertNotIn(_PROMPT, repr(recalled))

            asyncio.run(mounted.stop())
            restarted = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(_ROOT / "tests" / "production_recall_restart_probe.py"),
                ],
                input=json.dumps(
                    {
                        "app_home": str(app_home),
                        "source_root": str(source_root),
                        "caller_plugin_id": _CALLER_PLUGIN_ID,
                        "provider_id": _RECALL_PROVIDER_ID,
                        "scope_id": _SCOPE_ID,
                        "prompt": _PROMPT,
                    },
                    separators=(",", ":"),
                ),
                text=True,
                capture_output=True,
                cwd=_ROOT,
                env={
                    "PATH": os.environ.get("PATH", ""),
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(CORE_MEMORY_MANIFEST.parents[2]),
                },
                timeout=30,
                check=False,
            )
            self.assertEqual(restarted.returncode, 0, restarted.stderr)
            self.assertEqual(restarted.stderr, "")
            self.assertEqual(
                json.loads(restarted.stdout),
                {"state": "succeeded", "items": [_PROPOSITION]},
            )
            restarted_kernel_bytes = database_path(app_home).read_bytes()
            self.assertNotIn(_PROMPT.encode(), restarted_kernel_bytes)
            self.assertNotIn(_PROPOSITION.encode(), restarted_kernel_bytes)


def _build_fixture(root: Path):
    app_home = initialized_home(root)
    source_root = root / "plugins"
    source_root.mkdir(parents=True, exist_ok=True)

    memory_steward = source_root / "core.memory"
    memory_steward.mkdir()
    shutil.copy2(CORE_MEMORY_MANIFEST, memory_steward / "plugin.json")
    _make_steward_activatable(memory_steward)
    _copy_contract_steward(source_root)
    _make_steward_activatable(source_root / "core.models")
    _copy_production_memory(source_root)
    _write_inference_provider(source_root)
    _write_caller(source_root)
    _write_provider_plugin(
        source_root,
        provider_call_log_path=root / "embedding-calls.log",
        behavior="valid",
    )

    for plugin_id in (
        MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        EMBEDDING_PROVIDER_PLUGIN_ID,
        _INFERENCE_PLUGIN_ID,
        "ai.branespace.core.memory",
        _MEMORY_PLUGIN_ID,
        _CALLER_PLUGIN_ID,
    ):
        install_enable_activate_plugin(app_home, plugin_id, source_root)

    runtime = load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    replace_plugin_settings(
        home=app_home,
        plugin_source_roots=(source_root,),
        plugin_id=_MEMORY_PLUGIN_ID,
        settings={
            "retention_target": {
                "provider_id": _INFERENCE_PROVIDER_ID,
                "model_id": _RETENTION_MODEL_ID,
            },
            "embedding_target": {
                "provider_id": EMBEDDING_PROVIDER_ID,
                "model_id": EMBEDDING_MODEL_ID,
            },
        },
        expected_revision=None,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        runtime_snapshot=runtime,
    )
    mounted = mount_plugin_runtime(
        home=app_home,
        loading_result=runtime,
        source_roots=(source_root,),
    )
    return app_home, source_root, runtime, mounted


def _copy_production_memory(source_root: Path) -> None:
    destination = source_root / "local_vector_memory"
    destination.mkdir()
    shutil.copy2(_ROOT / "plugin.json", destination / "plugin.json")
    shutil.copytree(_ROOT / "memory_runtime", destination / "memory_runtime")
    shutil.copytree(_ROOT / "migrations", destination / "migrations")


def _write_inference_provider(source_root: Path) -> None:
    plugin_dir = source_root / "local_vector_memory_inference"
    plugin_dir.mkdir()
    manifest = _base_manifest(
        plugin_id=_INFERENCE_PLUGIN_ID,
        plugin_type="provider",
        entrypoints={"python": "runtime:register"},
        capabilities={
            "provides": [
                {
                    "name": MODEL_INFER_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTRACT_DIGEST,
                        }
                    ],
                }
            ],
            "requires": [],
        },
        runtime_artifacts=["runtime.py"],
    )
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    retention_json = json.dumps(
        {"decision": "retain", "propositions": [_PROPOSITION]},
        separators=(",", ":"),
    )
    (plugin_dir / "runtime.py").write_text(
        f"""def handle_model_infer(_request):
    return {{
        "schema_version": 1,
        "output": [{{"type": "text", "text": {retention_json!r}}}],
        "stop_reason": "complete",
    }}


def register(context):
    context.provide_capability(
        provider_id={_INFERENCE_PROVIDER_ID!r},
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
    )
    context.declare_provider_contract(
        provider_id={_INFERENCE_PROVIDER_ID!r},
        steward_plugin_id={MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID!r},
        contract_id={MODEL_INFER_CONTRACT_ID!r},
        contract_digest={MODEL_INFER_CONTRACT_DIGEST!r},
    )
    context.declare_model_inference_authority(
        provider_id={_INFERENCE_PROVIDER_ID!r},
        provider_class="deterministic_test",
        data_egress_class="none",
        connection_type_id=None,
    )
""",
        encoding="utf-8",
    )


def _write_caller(source_root: Path) -> None:
    plugin_dir = source_root / "local_vector_memory_caller"
    plugin_dir.mkdir()
    manifest = _base_manifest(
        plugin_id=_CALLER_PLUGIN_ID,
        plugin_type="feature",
        entrypoints={},
        capabilities={
            "provides": [],
            "requires": ["memory.observe", "memory.recall"],
            "contract_requirements": [
                {
                    "name": "memory.observe",
                    "accepts": [
                        {
                            "steward_plugin_id": "ai.branespace.core.memory",
                            "contract_id": "memory.observe.v1",
                            "contract_digest": (
                                "sha256:2f1a14b811a5c8f20643c658260d7e383e6a9bd21eeb0541a28bb0aa0fd741b5"
                            ),
                        }
                    ],
                },
                {
                    "name": "memory.recall",
                    "accepts": [
                        {
                            "steward_plugin_id": "ai.branespace.core.memory",
                            "contract_id": "memory.recall.v1",
                            "contract_digest": (
                                "sha256:0d88def57056d52f3c71d3534054882422849303cd2be73d9bfab4299a163ba9"
                            ),
                        }
                    ],
                },
            ],
        },
    )
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _base_manifest(
    *,
    plugin_id: str,
    plugin_type: str,
    entrypoints: dict[str, str],
    capabilities: dict[str, object],
    runtime_artifacts: list[str] | None = None,
) -> dict[str, object]:
    manifest: dict[str, object] = {
        "id": plugin_id,
        "name": plugin_id,
        "version": "0.1.0",
        "type": plugin_type,
        "entrypoints": entrypoints,
        "capabilities": capabilities,
        "brane_types": [],
        "relation_types": [],
        "event_types": [],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {},
    }
    if runtime_artifacts is not None:
        manifest["runtime_artifacts"] = runtime_artifacts
    return manifest


def _activation(runtime, plugin_id: str):
    return next(
        activation
        for activation in runtime.activated_manifest_digests
        if activation.plugin_id == plugin_id
    )


def _retention_dependency(runtime) -> MemoryRetentionInferenceDependency:
    provider = next(
        descriptor
        for descriptor in runtime.active_capabilities.descriptors_for(
            MODEL_INFER_CAPABILITY_NAME
        )
        if descriptor.provider_id == _INFERENCE_PROVIDER_ID
    )
    provider_contract = next(
        sidecar
        for sidecar in runtime.provider_contract_sidecars
        if sidecar.provider_id == _INFERENCE_PROVIDER_ID
    )
    authority = next(
        descriptor
        for descriptor in runtime.model_inference_authorities
        if descriptor.provider_id == _INFERENCE_PROVIDER_ID
    )
    plan = plan_model_inference_provider_bindings(
        active_capabilities=handler_ready_active_capabilities(
            runtime,
            capability_name=MODEL_INFER_CAPABILITY_NAME,
        ),
        primary_provider_id=_INFERENCE_PROVIDER_ID,
        downstream_provider_id=None,
        downstream_requirements=runtime.model_inference_downstream_requirements,
    )
    binding = model_inference_provider_binding_context_from_plan(plan)
    if binding is None:
        raise AssertionError("retention inference binding did not resolve")
    return MemoryRetentionInferenceDependency(
        caller_activation=_activation(runtime, _MEMORY_PLUGIN_ID),
        provider=provider,
        provider_activation=_activation(runtime, _INFERENCE_PLUGIN_ID),
        provider_contract=provider_contract,
        authority_scope=ModelInferenceAuthorityScope.from_parts(
            provider_id=_INFERENCE_PROVIDER_ID,
            provider_plugin_id=_INFERENCE_PLUGIN_ID,
            provider_class=authority.provider_class,
            model_id=_RETENTION_MODEL_ID,
            data_egress_class=authority.data_egress_class,
            connection_type_id=authority.connection_type_id,
        ),
        binding_context=binding,
    )


def _grant_children(app_home: Path, source_root: Path) -> None:
    grant_model_inference_authority(
        home=app_home,
        caller_plugin_id=_MEMORY_PLUGIN_ID,
        provider_id=_INFERENCE_PROVIDER_ID,
        model_id=_RETENTION_MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
        actor_id="test-user",
    )
    grant_model_embedding_authority(
        home=app_home,
        caller_plugin_id=_MEMORY_PLUGIN_ID,
        provider_id=EMBEDDING_PROVIDER_ID,
        model_id=EMBEDDING_MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
        actor_id="test-user",
    )


if __name__ == "__main__":
    unittest.main()
