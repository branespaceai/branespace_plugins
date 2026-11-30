"""Disposable skill lifecycle and real Engine IPC; model replies are synthetic."""

from __future__ import annotations

import base64
import json
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from tests.test_sequential_runtime_provider import (
    PROJECT_ROOT,
    _conversation_turn_metadata,
    _core_sequential_runtime_support,
)


class SkillRealWorkerTests(unittest.TestCase):
    def test_import_explicit_and_automatic_reads_reach_the_real_engine(self):
        _core_sequential_runtime_support()
        from fastapi.testclient import TestClient

        from branespace.app.runtime.agent_worker.semantic_protocol import (
            AgentRunSequentialWorkerSemanticInput,
        )
        from branespace.app.runtime.agent_worker.session import launch_agent_run_sequential_worker
        from branespace.app.runtime.storage.selection import (
            initialize_selected_core,
            select_core_storage,
        )
        from branespace.app.server.features.extensions.plugin_management.skills import (
            AppSkillManagementEndpoint,
        )
        from branespace.app.services.extensions.management.skills.catalog import installed_skills
        from branespace.app.services.extensions.management.skills.provenance import (
            skill_provenance_recorder,
        )
        from branespace.app.services.extensions.management.skills.run_resources import (
            RunSkillResources,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import (
            connect_database,
            database_path,
        )
        from branespace.data_layer.sqlite.substrate.events.store import SQLiteEventStore
        from branespace.kernel.domain.substrate.json_values import to_json_compatible
        from branespace.surfaces.http.application.asgi import create_asgi_app
        from tests.integration.extensions.lifecycle.test_http_plugin_lifecycle import (
            AUTHORIZATION,
            lifecycle_http_services,
        )
        from tests.integration.extensions.runtime_agents.test_sequential_agent_worker_protocol import (
            RecordingHostCallbacks,
            _semantic_input,
        )
        from tests.support.agents.sequential.worker import stage_sequential_worker_recipe

        manifest = json.loads((PROJECT_ROOT / "plugin.json").read_text())
        sources = {
            path: (PROJECT_ROOT / path).read_text() for path in manifest["runtime_artifacts"]
        }
        for explicit in (True, False):
            with self.subTest(explicit=explicit), tempfile.TemporaryDirectory() as temporary:
                home, recipe = stage_sequential_worker_recipe(
                    Path(temporary), sources, module_name="agentic_engine_runtime.sequential"
                )
                home = ensure_home(home)
                initialize_selected_core(home, engine="sqlite")
                storage = select_core_storage(home).conversation_storage()
                endpoint = AppSkillManagementEndpoint(home=home, roots=(), storage_provider=storage)
                services = replace(
                    lifecycle_http_services(command=None, requester=lambda: True),
                    skill_management_endpoint=endpoint,
                )
                files = {
                    "review/SKILL.md": b"---\nname: review\ndescription: Review synthetic code\n---\nSKILL_MARKER\n",
                    "review/references/check.md": b"REFERENCE_MARKER",
                    "review/scripts/check.py": b"raise SystemExit(99)",
                }
                with TestClient(create_asgi_app(services=services)) as client:
                    response = client.post(
                        "/api/v1/skills",
                        headers=AUTHORIZATION,
                        json={
                            "files": {
                                path: base64.b64encode(data).decode()
                                for path, data in files.items()
                            }
                        },
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    identity = client.get("/api/v1/skills", headers=AUTHORIZATION).json()["skills"][
                        0
                    ]["id"]
                goal = ("$review " if explicit else "") + "Review the synthetic example."
                inputs = home / "workspace" / "inputs"
                inputs.mkdir(parents=True)
                original = _semantic_input()
                profile = "agent.run.sequential.conversation_tools_trusted_host.v4"
                recipe = type(recipe)(
                    provider_id=recipe.provider_id,
                    provider_plugin_id=recipe.provider_plugin_id,
                    activated_manifest_digest=recipe.activated_manifest_digest,
                    runtime_artifact_revision=recipe.runtime_artifact_revision,
                    runtime_artifact_paths=recipe.runtime_artifact_paths,
                    staged_module_name=recipe.staged_module_name,
                    handler_name=recipe.handler_name,
                    execution_profile=profile,
                )
                semantic = AgentRunSequentialWorkerSemanticInput(
                    request={
                        "schema_version": 1,
                        "goal": [{"type": "text", "text": goal}],
                        "metadata": {
                            "branespace.conversation_turn.v1": _conversation_turn_metadata(),
                            "branespace.conversation_context.v2": {
                                "schema_version": 2,
                                "message_count": 0,
                                "coverage_digest": "sha256:" + "a" * 64,
                            },
                            "branespace.operation_workspace.v1": {
                                "schema_version": 1,
                                "working_directory": str(home / "workspace" / "work"),
                                "input_directory": str(inputs),
                                "output_directory": str(home / "workspace" / "outputs"),
                                "input_files": [],
                                "output_limits": {
                                    "max_files": 4,
                                    "max_file_bytes": 786432,
                                    "max_aggregate_bytes": 2097152,
                                },
                            },
                        },
                    },
                    provider_context=to_json_compatible(original.provider_context)
                    | {
                        "execution_profile": profile,
                        "image_generation_available": False,
                        "web_search_available": False,
                    },
                    run_id=original.run_id,
                    session_id=original.session_id,
                )
                with (
                    storage.session() as session,
                    closing(connect_database(database_path(home))) as connection,
                ):
                    with session.read_snapshot():
                        history = session.history.current()
                    resources = RunSkillResources(
                        home=home,
                        skills=installed_skills(home, (), storage_provider=storage),
                        goal=(goal,),
                        workspace=SimpleNamespace(inputs=inputs),
                        record=skill_provenance_recorder(
                            storage=session,
                            expected_history=history,
                            run_id=original.run_id,
                            actor_id=manifest["id"],
                        ),
                    )

                    class Host(RecordingHostCallbacks):
                        def __init__(self, resources, explicit, case, identity):
                            super().__init__()
                            self.resources, self.explicit = resources, explicit
                            self.case, self.identity = case, identity

                        def skill_catalog(self, *, operation_ordinal, payload):
                            self._record("skill_catalog", operation_ordinal, payload)
                            return self.resources.catalog(payload)

                        def read_skill_resource(self, *, operation_ordinal, payload):
                            self._record("skill_read", operation_ordinal, payload)
                            return self.resources.read(payload)

                        def invoke_bound_model_inference(self, *, operation_ordinal, payload):
                            self.model_count += 1
                            self.case.assertEqual(
                                payload["layout"][-1], {"kind": "base", "handle_ordinal": 0}
                            )
                            sealed = str(
                                [
                                    data
                                    for name, _, data in self.operations
                                    if name == "seal_transient"
                                ]
                            )
                            if self.model_count == 1 and not self.explicit:
                                self.case.assertNotIn("SKILL_MARKER", sealed)
                                path = "SKILL.md"
                            elif self.model_count == (2 if not self.explicit else 1):
                                self.case.assertIn("SKILL_MARKER", sealed)
                                path = "references/check.md"
                            else:
                                self.case.assertIn("REFERENCE_MARKER", sealed)
                                path = None
                            action = {"schema_id": "agentic_engine.action.v1", "schema_version": 1}
                            action.update(
                                {"action": "skill.read", "skill_id": self.identity, "path": path}
                                if path
                                else {
                                    "action": "final",
                                    "output": [{"type": "text", "text": "Review applied."}],
                                }
                            )
                            return {
                                "schema_id": "agent.run.sequential.model_callback_result.v1",
                                "schema_version": 1,
                                "output": [{"type": "text", "text": json.dumps(action)}],
                                "stop_reason": None,
                            }

                    host = Host(resources, explicit, self, identity)
                    worker = launch_agent_run_sequential_worker(app_home=home, recipe=recipe)
                    try:
                        result = worker.execute(semantic_input=semantic, host_callbacks=host)
                        self.assertEqual(result.text_outputs, ("Review applied.",))
                        self.assertEqual(host.computer_materializations, 0)
                    finally:
                        worker.close()
                    events = [
                        event
                        for event in SQLiteEventStore(connection).list_events()
                        if event.event_type.startswith("agent_run.skill_")
                    ]
                    self.assertEqual(len(events), 3)
                    self.assertNotIn("SKILL_MARKER", str(events))
                    self.assertNotIn("REFERENCE_MARKER", str(events))
