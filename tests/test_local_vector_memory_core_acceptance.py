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

from branespace.app.services.memory.operation_contracts.active_generation_pin_values import (  # noqa: E402
    _MemoryActiveGenerationPinState,
    _MemoryObservePrebindingPlan,
    _MemoryObservePrebindingSelection,
    _MemoryRecallPrebindingPlan,
    _MemoryRecallPrebindingSelection,
)
from branespace.app.services.memory.operation_coordination.active_generation.plan_admission import (  # noqa: E402
    _admit_memory_observe_plan,
    _admit_memory_recall_plan,
)
from branespace.app.services.memory.operation_authority.authority_commands import (  # noqa: E402
    grant_memory_observe_authority,
    grant_memory_recall_authority,
)
from branespace.app.services.memory.operation_contracts.bindings import (  # noqa: E402
    MemoryRetentionInferenceDependency,
)
from branespace.app.services.memory.operation_invocations.coordinator import (  # noqa: E402
    _coordinate_memory_observe_plan,
    _coordinate_memory_recall_plan,
)
from branespace.app.services.memory.operation_contracts.dtos import (  # noqa: E402
    MemoryDownstreamFlowProfile,
    MemoryLimitsProfile,
    MemoryPolicyProfile,
    MemoryRecipientProfile,
    MemoryScopeProfile,
)
from branespace.app.services.memory.operation_contracts.observations import (  # noqa: E402
    _seal_memory_observe_envelope,
)
from branespace.app.services.memory.management import (  # noqa: E402
    MemoryManagerService,
)
from branespace.app.services.memory.revectorizations.commands import (  # noqa: E402
    start_memory_revectorization_from_local_operator,
)
from branespace.app.services.memory.revectorizations.driver import (  # noqa: E402
    _MemoryRevectorizationDriver,
)
from branespace.app.services.memory.revectorizations.queries import (  # noqa: E402
    get_memory_revectorization_status,
)
from branespace.app.services.models.embedding.authority_commands import (  # noqa: E402
    grant_model_embedding_authority,
)
from branespace.app.services.models.inference.authority_commands import (  # noqa: E402
    grant_model_inference_authority,
)
from branespace.app.services.models.inference.bindings import (  # noqa: E402
    model_inference_provider_binding_context_from_plan,
    plan_model_inference_provider_bindings,
)
from branespace.app.services.plugin_runtime import (  # noqa: E402
    handler_ready_active_capabilities,
    load_plugin_runtime_providers,
    mount_plugin_runtime,
)
from branespace.app.services.plugin_management.settings import (  # noqa: E402
    get_plugin_settings,
    replace_plugin_settings,
)
from branespace.data_layer.sqlite.database.manager import database_path  # noqa: E402
from branespace.data_layer.sqlite.plugins.migrations import (  # noqa: E402
    connect_plugin_database,
    plugin_database_path,
)
from branespace.kernel.domain.governance.commands import (  # noqa: E402
    LOCAL_CLI_COMMAND_ORIGIN,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (  # noqa: E402
    MODEL_INFER_CAPABILITY_NAME,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    canonicalize_model_result_json,
)
from branespace.kernel.domain.models.model_inference_authority import (  # noqa: E402
    ModelInferenceAuthorityScope,
)
from branespace.kernel.domain.memory.memory_management import (  # noqa: E402
    MemoryItemForgetRequest,
    MemoryItemsQueryRequest,
)
from tests.support.models.embedding_provider import (  # noqa: E402
    FIXTURE_MODEL_ID as EMBEDDING_MODEL_ID,
)
from tests.support.models.embedding_provider import (  # noqa: E402
    FIXTURE_PROVIDER_ID as EMBEDDING_PROVIDER_ID,
)
from tests.support.models.embedding_provider import (  # noqa: E402
    FIXTURE_PROVIDER_PLUGIN_ID as EMBEDDING_PROVIDER_PLUGIN_ID,
)
from tests.support.models.embedding_provider import (  # noqa: E402
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
)
from tests.support.models.embedding_provider import (  # noqa: E402
    _copy_contract_steward,
    _write_provider_plugin,
)
from tests.support.plugins.lifecycle import install_enable_activate_plugin  # noqa: E402
from tests.support.substrate.home import initialized_home  # noqa: E402
from tests.support.memory.plugin import (  # noqa: E402
    CORE_MEMORY_MANIFEST,
)

_MEMORY_PLUGIN_ID = "ai.branespace.memory.local_vector"
_MEMORY_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.memory"
_OBSERVE_PROVIDER_ID = f"{_MEMORY_PLUGIN_ID}.observe"
_RECALL_PROVIDER_ID = f"{_MEMORY_PLUGIN_ID}.recall"
_REVECTORIZE_PROVIDER_ID = f"{_MEMORY_PLUGIN_ID}.revectorize"
_CALLER_PLUGIN_ID = "ai.branespace.fixture.local_vector_memory_caller"
_INFERENCE_PLUGIN_ID = "ai.branespace.fixture.local_vector_memory_inference"
_INFERENCE_PROVIDER_ID = f"{_INFERENCE_PLUGIN_ID}.deterministic"
_RETENTION_MODEL_ID = "fixture.memory.retention.json.v1"
_SCOPE_ID = "fixture.memory.scope.production_acceptance.v1"
_PROMPT = "Private prompt sentinel production-memory-6f31"
_PROPOSITION = "Ivan lives in Warsaw."
_RECOVERY_PROMPT_ONE = "Private recovery prompt one 6f31"
_RECOVERY_PROMPT_TWO = "Private recovery prompt two 6f31"
_RECOVERY_PROPOSITIONS = tuple(
    f"Private durable recovery proposition {index} 6f31." for index in range(10)
)
_TARGET_PLUGIN_ID = "ai.branespace.fixture.local_vector_memory_target"
_TARGET_PROVIDER_ID = f"{_TARGET_PLUGIN_ID}.embedding"
_TARGET_CONNECTION_TYPE_ID = f"{_TARGET_PLUGIN_ID}.connection.runtime"
_TARGET_MODEL_ID = "fixture.local_vector_memory.target.embed.v2"
_TARGET_CALL_LOG_NAME = "target-embedding-calls.jsonl"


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

    def test_real_core_memory_manager_queries_and_forgets_real_provider_item(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = _build_fixture(Path(temporary))
            self.addCleanup(lambda: asyncio.run(fixture[3].stop()))
            app_home, source_root, _runtime, mounted = fixture
            _grant_children(app_home, source_root)

            observed = _observe_with_real_core(fixture, prompt=_PROMPT)
            self.assertEqual(observed.fanout_state, "completed")
            self.assertEqual(observed.lanes[0].disposition, "retained")

            manager = MemoryManagerService(
                app_home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
            )
            before = manager.query(
                MemoryItemsQueryRequest.from_payload({"schema_version": 1, "limit": 50})
            )
            self.assertEqual(len(before.items), 1)
            item = before.items[0]
            self.assertEqual(item["memory_scope_id"], _SCOPE_ID)
            self.assertEqual(item["text"], _PROPOSITION)

            forgotten = manager.forget(
                MemoryItemForgetRequest.from_payload(
                    {
                        "schema_version": 1,
                        "action_id": str(uuid4()),
                        "memory_id": item["memory_id"],
                        "memory_scope_id": item["memory_scope_id"],
                        "expected_revision": item["revision"],
                    }
                )
            )
            self.assertEqual(forgotten.outcome, "forgotten")

            after = manager.query(
                MemoryItemsQueryRequest.from_payload({"schema_version": 1, "limit": 50})
            )
            self.assertEqual(after.items, ())

            private_path = plugin_database_path(app_home, plugin_id=_MEMORY_PLUGIN_ID)
            connection = connect_plugin_database(private_path)
            try:
                self.assertEqual(
                    tuple(
                        connection.execute(
                            "SELECT COUNT(*) FROM memory_revisions"
                        ).fetchone()
                    ),
                    (1,),
                )
                self.assertEqual(
                    tuple(
                        connection.execute(
                            """
                            SELECT memory_scope_id, memory_id, forgotten_revision
                            FROM memory_item_tombstones
                            """.strip()
                        ).fetchone()
                    ),
                    (_SCOPE_ID, item["memory_id"], item["revision"]),
                )
            finally:
                connection.close()

    def test_real_core_revectorization_promotes_and_recall_uses_target_space(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = _build_fixture(root, target_behavior="valid")
            self.addCleanup(lambda: asyncio.run(fixture[3].stop()))
            app_home, source_root, runtime, mounted = fixture
            _grant_children(app_home, source_root)

            observed = _observe_with_real_core(fixture, prompt=_PROMPT)
            self.assertEqual(observed.fanout_state, "completed")
            self.assertEqual(observed.lanes[0].disposition, "retained")

            settings_revision = _select_revectorization_target(fixture)
            _grant_target_child(app_home, source_root)
            started = start_memory_revectorization_from_local_operator(
                home=app_home,
                mounted_runtime=mounted,
                memory_provider_id=_REVECTORIZE_PROVIDER_ID,
                memory_scope_id=_SCOPE_ID,
                expected_settings_revision=settings_revision,
                plugin_source_roots=(source_root,),
                actor_id="fixture.local.operator",
            )
            self.assertEqual(started.result_state, "queued")
            self.assertEqual(started.job_state, "queued")
            self.assertIsNotNone(started.job_id)
            assert started.job_id is not None

            drive = _MemoryRevectorizationDriver(
                app_home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
            ).wake_job(job_id=started.job_id)
            self.assertEqual(drive.state.value, "terminal")
            self.assertEqual(drive.terminal_job_state.value, "completed")
            status = get_memory_revectorization_status(
                app_home=app_home,
                job_id=started.job_id,
            )
            self.assertEqual(status.result_state, "found")
            self.assertEqual(status.job_state, "completed")
            self.assertEqual(status.authorization_state, "invalidated")
            self.assertEqual(status.target_embedding_provider_id, _TARGET_PROVIDER_ID)
            self.assertEqual(status.target_embedding_model_id, _TARGET_MODEL_ID)

            private_path = plugin_database_path(app_home, plugin_id=_MEMORY_PLUGIN_ID)
            connection = connect_plugin_database(private_path)
            try:
                self.assertEqual(
                    tuple(
                        connection.execute(
                            "SELECT state FROM memory_revectorizations WHERE core_job_id = ?",
                            (started.job_id,),
                        ).fetchone()
                    ),
                    ("promoted",),
                )
                generation_rows = connection.execute(
                    """
                    SELECT embedding_provider_id, embedding_model_id, state
                    FROM memory_generations
                    WHERE memory_scope_id = ?
                    ORDER BY embedding_provider_id
                    """.strip(),
                    (_SCOPE_ID,),
                ).fetchall()
                self.assertEqual(
                    {tuple(row) for row in generation_rows},
                    {
                        (EMBEDDING_PROVIDER_ID, EMBEDDING_MODEL_ID, "superseded"),
                        (_TARGET_PROVIDER_ID, _TARGET_MODEL_ID, "active"),
                    },
                )
                self.assertEqual(
                    tuple(
                        connection.execute(
                            """
                            SELECT COUNT(*)
                            FROM memory_vectors AS vector
                            JOIN memory_generations AS generation
                              ON generation.generation_pin = vector.generation_pin
                            WHERE generation.embedding_provider_id = ?
                            """.strip(),
                            (_TARGET_PROVIDER_ID,),
                        ).fetchone()
                    ),
                    (1,),
                )
            finally:
                connection.close()

            recalled = _recall_with_real_core(fixture, prompt=_PROMPT)
            self.assertEqual(recalled.fanout_state, "succeeded")
            self.assertEqual(
                tuple(item.text for item in recalled.items), (_PROPOSITION,)
            )
            target_calls = _read_target_calls(root)
            self.assertEqual(
                tuple(call["purpose"] for call in target_calls),
                ("retrieval_document", "retrieval_query"),
            )
            self.assertEqual(target_calls[0]["texts"], [_PROPOSITION])
            self.assertEqual(target_calls[1]["texts"], [_PROMPT])
            kernel_bytes = database_path(app_home).read_bytes()
            self.assertNotIn(_PROMPT.encode(), kernel_bytes)
            self.assertNotIn(_PROPOSITION.encode(), kernel_bytes)

    def test_real_core_revectorization_recovers_committed_page_after_fresh_process(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = _build_fixture(
                root,
                retention_by_prompt={
                    _RECOVERY_PROMPT_ONE: _RECOVERY_PROPOSITIONS[:8],
                    _RECOVERY_PROMPT_TWO: _RECOVERY_PROPOSITIONS[8:],
                },
                target_behavior="fail_second_document_twice",
            )
            self.addCleanup(lambda: asyncio.run(fixture[3].stop()))
            app_home, source_root, _runtime, mounted = fixture
            _grant_children(app_home, source_root)
            first_observe = _observe_with_real_core(
                fixture,
                prompt=_RECOVERY_PROMPT_ONE,
            )
            second_observe = _observe_with_real_core(
                fixture,
                prompt=_RECOVERY_PROMPT_TWO,
            )
            self.assertEqual(first_observe.lanes[0].disposition, "retained")
            self.assertEqual(second_observe.lanes[0].disposition, "retained")

            settings_revision = _select_revectorization_target(fixture)
            _grant_target_child(app_home, source_root)
            started = start_memory_revectorization_from_local_operator(
                home=app_home,
                mounted_runtime=mounted,
                memory_provider_id=_REVECTORIZE_PROVIDER_ID,
                memory_scope_id=_SCOPE_ID,
                expected_settings_revision=settings_revision,
                plugin_source_roots=(source_root,),
                actor_id="fixture.local.operator",
            )
            self.assertEqual(started.result_state, "queued")
            self.assertIsNotNone(started.job_id)
            assert started.job_id is not None
            first_drive = _MemoryRevectorizationDriver(
                app_home=app_home,
                plugin_source_roots=(source_root,),
                mounted_runtime=mounted,
            ).wake_job(job_id=started.job_id)
            self.assertEqual(first_drive.state.value, "outcome_unknown")
            self.assertEqual(first_drive.runner_attempt_count, 2)
            first_status = get_memory_revectorization_status(
                app_home=app_home,
                job_id=started.job_id,
            )
            self.assertEqual(first_status.result_state, "found")
            self.assertEqual(first_status.job_state, "running")
            self.assertEqual(first_status.authorization_state, "active")

            private_path = plugin_database_path(app_home, plugin_id=_MEMORY_PLUGIN_ID)
            connection = connect_plugin_database(private_path)
            try:
                action = connection.execute(
                    """
                    SELECT state, target_generation_pin
                    FROM memory_revectorizations
                    WHERE core_job_id = ?
                    """.strip(),
                    (started.job_id,),
                ).fetchone()
                self.assertIsNotNone(action)
                assert action is not None
                self.assertEqual(action[0], "building")
                self.assertEqual(
                    tuple(
                        connection.execute(
                            "SELECT COUNT(*) FROM memory_vectors WHERE generation_pin = ?",
                            (action[1],),
                        ).fetchone()
                    ),
                    (8,),
                )
            finally:
                connection.close()
            self.assertEqual(
                tuple(len(call["texts"]) for call in _read_target_calls(root)),
                (8, 2, 2),
            )

            asyncio.run(mounted.stop())
            restarted = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(
                        _ROOT / "tests" / "production_revectorization_restart_probe.py"
                    ),
                ],
                input=json.dumps(
                    {
                        "app_home": str(app_home),
                        "source_root": str(source_root),
                        "job_id": started.job_id,
                        "target_call_log": str(root / _TARGET_CALL_LOG_NAME),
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
                timeout=60,
                check=False,
            )
            self.assertEqual(restarted.returncode, 0, restarted.stderr)
            self.assertEqual(restarted.stderr, "")
            self.assertEqual(
                json.loads(restarted.stdout),
                {
                    "action_state": "promoted",
                    "authorization_state": "invalidated",
                    "candidate_count": 1,
                    "generation_states": ["active", "superseded"],
                    "job_state": "completed",
                    "recovery_state": "completed",
                    "target_call_batch_sizes": [8, 2, 2, 2],
                    "target_vector_count": 10,
                    "terminal_count": 1,
                },
            )
            target_calls = _read_target_calls(root)
            first_page = target_calls[0]["texts"]
            pending_page = target_calls[1]["texts"]
            self.assertEqual(
                set(first_page),
                set(_RECOVERY_PROPOSITIONS[:8]),
            )
            self.assertEqual(set(pending_page), set(_RECOVERY_PROPOSITIONS[8:]))
            self.assertEqual(target_calls[2]["texts"], pending_page)
            self.assertEqual(target_calls[3]["texts"], pending_page)
            kernel_bytes = database_path(app_home).read_bytes()
            for semantic in (
                _RECOVERY_PROMPT_ONE,
                _RECOVERY_PROMPT_TWO,
                *_RECOVERY_PROPOSITIONS,
            ):
                self.assertNotIn(semantic.encode(), kernel_bytes)


def _build_fixture(
    root: Path,
    *,
    retention_by_prompt: dict[str, tuple[str, ...]] | None = None,
    target_behavior: str | None = None,
):
    app_home = initialized_home(root)
    source_root = root / "plugins"
    source_root.mkdir(parents=True, exist_ok=True)

    memory_steward = source_root / "core.memory"
    memory_steward.mkdir()
    shutil.copy2(CORE_MEMORY_MANIFEST, memory_steward / "plugin.json")
    _copy_contract_steward(source_root)
    for steward_dir in (memory_steward, source_root / "core.models"):
        steward_manifest = json.loads(
            (steward_dir / "plugin.json").read_text(encoding="utf-8")
        )
        if (
            steward_manifest["entrypoints"] != {}
            or steward_manifest.get("runtime_artifacts", []) != []
        ):
            raise AssertionError("contract steward fixture must remain source-only")
    _copy_production_memory(source_root)
    _write_inference_provider(
        source_root,
        retention_by_prompt=(
            {_PROMPT: (_PROPOSITION,)}
            if retention_by_prompt is None
            else retention_by_prompt
        ),
    )
    _write_caller(source_root)
    _write_provider_plugin(
        source_root,
        provider_call_log_path=root / "embedding-calls.log",
        behavior="valid",
    )
    if target_behavior is not None:
        _write_revectorization_target_provider(
            source_root,
            call_log_path=root / _TARGET_CALL_LOG_NAME,
            behavior=target_behavior,
        )

    plugin_ids = [
        EMBEDDING_PROVIDER_PLUGIN_ID,
        _INFERENCE_PLUGIN_ID,
        _MEMORY_PLUGIN_ID,
        _CALLER_PLUGIN_ID,
    ]
    if target_behavior is not None:
        plugin_ids.insert(2, _TARGET_PLUGIN_ID)
    for plugin_id in plugin_ids:
        install_enable_activate_plugin(app_home, plugin_id, source_root)

    runtime = load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    activated_plugin_ids = {
        activation.plugin_id for activation in runtime.activated_manifest_digests
    }
    if activated_plugin_ids & {
        MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
        _MEMORY_CONTRACT_STEWARD_PLUGIN_ID,
    }:
        raise AssertionError(
            "source-only contract steward acquired lifecycle authority"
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


def _write_inference_provider(
    source_root: Path,
    *,
    retention_by_prompt: dict[str, tuple[str, ...]],
) -> None:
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
                            "contract_id": MODEL_INFER_STRUCTURED_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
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
    retention_payloads = {
        prompt: canonicalize_model_result_json(
            json.dumps({"decision": "retain", "propositions": list(propositions)})
        )
        for prompt, propositions in retention_by_prompt.items()
    }
    (plugin_dir / "runtime.py").write_text(
        f"""RETENTION_PAYLOADS = {retention_payloads!r}


def handle_model_infer_structured(request):
    text_inputs = tuple(block["text"] for block in request.payload["input"])
    matched_prompts = tuple(text for text in text_inputs if text in RETENTION_PAYLOADS)
    if len(matched_prompts) != 1:
        raise AssertionError("unexpected retention inference input")
    return {{
        "schema_version": 1,
        "outcome": "complete",
        "value_canonical_json": RETENTION_PAYLOADS[matched_prompts[0]],
    }}


def register(context):
    context.provide_capability(
        provider_id={_INFERENCE_PROVIDER_ID!r},
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer_structured,
    )
    context.declare_provider_contract(
        provider_id={_INFERENCE_PROVIDER_ID!r},
        steward_plugin_id={MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID!r},
        contract_id={MODEL_INFER_STRUCTURED_CONTRACT_ID!r},
        contract_digest={MODEL_INFER_STRUCTURED_CONTRACT_DIGEST!r},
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


def _write_revectorization_target_provider(
    source_root: Path,
    *,
    call_log_path: Path,
    behavior: str,
) -> None:
    if behavior not in {"valid", "fail_second_document_twice"}:
        raise ValueError("unsupported revectorization target behavior")
    plugin_dir = source_root / "local_vector_memory_target"
    plugin_dir.mkdir()
    manifest = _base_manifest(
        plugin_id=_TARGET_PLUGIN_ID,
        plugin_type="provider",
        entrypoints={"python": "runtime:register"},
        capabilities={
            "provides": [
                {
                    "name": "model.embed",
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_EMBED_CONTRACT_ID,
                            "contract_digest": MODEL_EMBED_CONTRACT_DIGEST,
                        }
                    ],
                }
            ],
            "requires": [],
        },
        runtime_artifacts=["runtime.py"],
    )
    manifest["connection_types"] = [
        {
            "id": _TARGET_CONNECTION_TYPE_ID,
            "display_name": "Fixture local vector Memory target",
            "aliases": ["fixture.local_vector_memory_target"],
            "settings_schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {},
                "required": [],
            },
            "secret_requirements": {},
            "advertised_roles": ["model.embed"],
            "default_recommended": True,
        }
    ]
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    failure_logic = ""
    if behavior == "fail_second_document_twice":
        failure_logic = """    if (
        request.payload["purpose"] == "retrieval_document"
        and previous_call_count in {1, 2}
    ):
        raise RuntimeError("deterministic target temporarily unavailable")
"""
    (plugin_dir / "runtime.py").write_text(
        f"""from __future__ import annotations

import base64
import json
import struct
from pathlib import Path

PROVIDER_ID = {_TARGET_PROVIDER_ID!r}
MODEL_ID = {_TARGET_MODEL_ID!r}
CALL_LOG_PATH = Path({str(call_log_path)!r})


def resolve_model_provider_options(query, context):
    requested_model_id = query.requested_model_id
    options = []
    if requested_model_id is None or requested_model_id == MODEL_ID:
        options.append({{
            "model_id": MODEL_ID,
            "availability": "available",
            "resolved_target": {{
                "revision_kind": "immutable",
                "revision_id": "fixture.local_vector_memory.target.weights.v2",
                "dimensions": 4,
                "query_preprocessing_id": "fixture.local_vector_memory.query.v2",
                "document_preprocessing_id": "fixture.local_vector_memory.document.v2",
                "normalization": "none",
            }},
        }})
    return {{
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.embed",
        "options": options,
    }}


def handle_model_embed(request, context):
    previous_call_count = (
        len(CALL_LOG_PATH.read_text(encoding="utf-8").splitlines())
        if CALL_LOG_PATH.exists()
        else 0
    )
    texts = [block["text"] for block in request.payload["input"]]
    with CALL_LOG_PATH.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({{
            "purpose": request.payload["purpose"],
            "texts": texts,
        }}, separators=(",", ":")) + "\\n")
{failure_logic}    purpose_value = (
        1.0 if request.payload["purpose"] == "retrieval_query" else 2.0
    )
    vectors = []
    for index, text in enumerate(texts):
        values = (float(index + 1), float(len(text)), purpose_value, 1.0)
        encoded = base64.b64encode(struct.pack("<ffff", *values)).decode("ascii")
        vectors.append({{"data": encoded}})
    return {{
        "schema_version": 1,
        "vectors": vectors,
        "vector_space": dict(context.operation_binding_context.vector_space.payload),
    }}


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.embed",
        risk_class="high",
        handler=handle_model_embed,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id={MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID!r},
        contract_id={MODEL_EMBED_CONTRACT_ID!r},
        contract_digest={MODEL_EMBED_CONTRACT_DIGEST!r},
    )
    context.declare_model_embedding_authority(
        provider_id=PROVIDER_ID,
        provider_class="local_runtime",
        data_egress_class="local_process",
        connection_type_id={_TARGET_CONNECTION_TYPE_ID!r},
    )
    context.declare_model_provider_options(
        provider_id=PROVIDER_ID,
        resolver=resolve_model_provider_options,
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


def _observe_with_real_core(fixture, *, prompt: str):
    app_home, source_root, runtime, mounted = fixture
    selection = _MemoryObservePrebindingSelection(
        provider_id=_OBSERVE_PROVIDER_ID,
        participant_ordinal=0,
        participant_required=True,
        memory_scope=MemoryScopeProfile(_SCOPE_ID),
        recipient=MemoryRecipientProfile("fixture.memory.recipient.agent.v1"),
        downstream_flow=MemoryDownstreamFlowProfile(
            "fixture.memory.flow.agent_model.v1"
        ),
        policy=MemoryPolicyProfile("agent.memory_policy.persistence_admitted.v1"),
        limits=MemoryLimitsProfile("agent.memory_limits.bounded.v1"),
        dependency_id="fixture.memory.dependencies.production_observe.v1",
        retention_inference=_retention_dependency(runtime),
    )
    prebinding = _MemoryObservePrebindingPlan(
        caller_plugin_id=_CALLER_PLUGIN_ID,
        selections=(selection,),
    )
    admitted = _admit_memory_observe_plan(
        home=app_home,
        plugin_source_roots=(source_root,),
        mounted_runtime=mounted,
        prebinding_plan=prebinding,
    )
    try:
        grant_memory_observe_authority(
            home=app_home,
            caller_plugin_id=_CALLER_PLUGIN_ID,
            selection=admitted.plan.participants[0].selection,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )
    finally:
        admitted._revoke()
    return _coordinate_memory_observe_plan(
        app_home=app_home,
        plugin_source_roots=(source_root,),
        mounted_runtime=mounted,
        prebinding_plan=prebinding,
        envelope=_seal_memory_observe_envelope(
            text_inputs=(prompt,),
            causal_exclusion_id=str(uuid4()),
        ),
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        vault=None,
        revalidate_outer_flow=lambda: None,
    )


def _recall_with_real_core(fixture, *, prompt: str):
    app_home, source_root, _runtime, mounted = fixture
    selection = _MemoryRecallPrebindingSelection(
        provider_id=_RECALL_PROVIDER_ID,
        participant_ordinal=0,
        participant_required=True,
        memory_scope=MemoryScopeProfile(_SCOPE_ID),
        recipient=MemoryRecipientProfile("fixture.memory.recipient.agent.v1"),
        downstream_flow=MemoryDownstreamFlowProfile(
            "fixture.memory.flow.agent_model.v1"
        ),
        policy=MemoryPolicyProfile("agent.memory_policy.persistence_admitted.v1"),
        limits=MemoryLimitsProfile("agent.memory_limits.bounded.v1"),
        dependency_id="fixture.memory.dependencies.production_recall.v1",
    )
    prebinding = _MemoryRecallPrebindingPlan(
        caller_plugin_id=_CALLER_PLUGIN_ID,
        selections=(selection,),
    )
    admitted = _admit_memory_recall_plan(
        home=app_home,
        plugin_source_roots=(source_root,),
        mounted_runtime=mounted,
        prebinding_plan=prebinding,
    )
    try:
        admitted_selection = admitted.plan.participants[0].selection
        grant_memory_recall_authority(
            home=app_home,
            caller_plugin_id=_CALLER_PLUGIN_ID,
            selection=admitted_selection,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )
    finally:
        admitted._revoke()
    return _coordinate_memory_recall_plan(
        app_home=app_home,
        plugin_source_roots=(source_root,),
        mounted_runtime=mounted,
        prebinding_plan=prebinding,
        text_inputs=(prompt,),
        parent_operation_id=str(uuid4()),
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        vault=None,
        revalidate_outer_flow=lambda: None,
    )


def _select_revectorization_target(fixture) -> str:
    app_home, source_root, runtime, _mounted = fixture
    current = get_plugin_settings(
        home=app_home,
        plugin_id=_MEMORY_PLUGIN_ID,
    ).snapshot
    updated = replace_plugin_settings(
        home=app_home,
        plugin_source_roots=(source_root,),
        plugin_id=_MEMORY_PLUGIN_ID,
        settings={
            "retention_target": {
                "provider_id": _INFERENCE_PROVIDER_ID,
                "model_id": _RETENTION_MODEL_ID,
            },
            "embedding_target": {
                "provider_id": _TARGET_PROVIDER_ID,
                "model_id": _TARGET_MODEL_ID,
            },
        },
        expected_revision=current.revision,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        runtime_snapshot=runtime,
    )
    return updated.revision


def _grant_target_child(app_home: Path, source_root: Path) -> None:
    grant_model_embedding_authority(
        home=app_home,
        caller_plugin_id=_MEMORY_PLUGIN_ID,
        provider_id=_TARGET_PROVIDER_ID,
        model_id=_TARGET_MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
        actor_id="test-user",
    )


def _read_target_calls(root: Path) -> list[dict[str, object]]:
    path = root / _TARGET_CALL_LOG_NAME
    if not path.is_file():
        return []
    calls = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if any(
        type(call) is not dict
        or set(call) != {"purpose", "texts"}
        or type(call["purpose"]) is not str
        or type(call["texts"]) is not list
        or any(type(text) is not str for text in call["texts"])
        for call in calls
    ):
        raise AssertionError("target embedding call log is malformed")
    return calls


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
