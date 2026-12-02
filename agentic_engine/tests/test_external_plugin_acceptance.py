from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from scripts.engine_sources import command_output
from tests.core_runtime_mode import source_core_repository
from tests.test_agentic_engine_plugin import (
    AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
    AGENTIC_ENGINE_SETTINGS_SCHEMA,
    COMPACTION_CONTRACT_REQUIREMENT,
    MODEL_INFER_CONTRACT_REQUIREMENT,
    import_branespace_host,
    load_core_baseline,
    run_cli,
    stage_plugin,
)
from tests.test_deployment_fixture import (
    AGENT_EXECUTION_PROFILE,
    AGENT_PROVIDER_ID,
    CALLER_PLUGIN_ID,
    DOWNSTREAM_PLUGIN_ID,
    DOWNSTREAM_PROVIDER_ID,
    MODEL_ID,
    PLUGIN_ID,
    PROVIDER_ID,
    _invoke_fixture_and_inspect,
    _write_caller_fixture,
    _write_downstream_fixture,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESTART_PROBE = PROJECT_ROOT / "tests" / "external_restart_probe.py"
AGENT_RUN_RESTART_PROBE = PROJECT_ROOT / "tests" / "agent_run_restart_probe.py"


class ExternalPluginIntegrationAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_core_checkout_matches_the_single_fully_clean_baseline(self) -> None:
        from tests.test_agentic_engine_plugin import branespace_repo

        repo = branespace_repo()
        commit = command_output("-C", str(repo), "rev-parse", "--verify", "HEAD^{commit}").strip()
        status = command_output(
            "-C",
            str(repo),
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
        ).strip()
        baseline = load_core_baseline()

        self.assertEqual(baseline["adr"], "ADR-123")
        self.assertEqual(baseline["core_status"], "clean_including_untracked")
        self.assertEqual(commit, baseline["core_commit"])
        self.assertEqual(status, "")
        duplicate_pin_files = []
        for path in PROJECT_ROOT.rglob("*"):
            if (
                not path.is_file()
                or ".git" in path.parts
                or "__pycache__" in path.parts
                or path.parent == PROJECT_ROOT / "acceptance"
            ):
                continue
            try:
                source = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if baseline["core_commit"] in source:
                duplicate_pin_files.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual(duplicate_pin_files, [])

    def test_real_plugin_lifecycle_invocation_restart_and_provenance(self) -> None:
        from branespace.app.runtime.plugins.sources import discover_source_plugins
        from branespace.app.runtime.storage.selection import (
            conversation_storage_scope,
            initialize_selected_core,
        )
        from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
        from branespace.app.services.models.inference import (
            grant_model_inference_authority,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            _stage_real_agentic_plugin(source_root)
            _write_downstream_fixture(
                source_root,
                behavior="success",
                failure_detail=None,
                call_log_path=root / "downstream-calls.log",
            )
            _write_caller_fixture(source_root)
            discovery = discover_source_plugins((source_root,))
            discovered_ids = {record.manifest.id for record in discovery.records}

            app_home = ensure_home(root / ".branespace")
            initialize_selected_core(app_home, engine="sqlite")
            lifecycle_outputs = {
                plugin_id: _run_cli_lifecycle(app_home, source_root, plugin_id)
                for plugin_id in (
                    DOWNSTREAM_PLUGIN_ID,
                    "ai.branespace.context.compaction",
                    PLUGIN_ID,
                    CALLER_PLUGIN_ID,
                )
            }
            runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            self.addCleanup(runtime.close)
            with conversation_storage_scope(app_home) as storage:
                grant_model_inference_authority(
                    storage_provider=storage,
                    home=app_home,
                    caller_plugin_id=CALLER_PLUGIN_ID,
                    provider_id=PROVIDER_ID,
                    model_id=MODEL_ID,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
                grant_model_inference_authority(
                    storage_provider=storage,
                    home=app_home,
                    caller_plugin_id=PLUGIN_ID,
                    provider_id=DOWNSTREAM_PROVIDER_ID,
                    model_id=MODEL_ID,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
                grant_model_inference_authority(
                    storage_provider=storage,
                    home=app_home,
                    caller_plugin_id=CALLER_PLUGIN_ID,
                    provider_id=DOWNSTREAM_PROVIDER_ID,
                    model_id=MODEL_ID,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
            first, first_provenance = _invoke_fixture_and_inspect(
                app_home,
                source_root,
                text="before restart",
            )
            restarted = _run_restart_probe(app_home, source_root)

        self.assertEqual(discovery.errors, ())
        self.assertEqual(discovery.conflicts, ())
        self.assertEqual(
            discovered_ids,
            {
                "ai.branespace.core.agent_runtime",
                "ai.branespace.core.models",
                "ai.branespace.core.tools",
                "ai.branespace.core.context_assembly",
                "ai.branespace.context.compaction",
                DOWNSTREAM_PLUGIN_ID,
                PLUGIN_ID,
                CALLER_PLUGIN_ID,
            },
        )
        for plugin_id, output in lifecycle_outputs.items():
            self.assertIn(f"Installed plugin: {plugin_id}", output)
            self.assertIn(f"Enabled plugin: {plugin_id}", output)
            self.assertIn(f"Activated plugin: {plugin_id}", output)
        self.assertEqual(
            runtime.active_capabilities.provided_by_plugin(PLUGIN_ID),
            ("agent.run", "model.infer"),
        )
        primary_handler = next(
            handler for handler in runtime.provider_handlers if handler.provider_id == PROVIDER_ID
        )
        self.assertTrue(primary_handler.accepts_context)
        self.assertEqual(first.invocation_result.invocation_state, "succeeded")
        assert first.invocation_result.response_envelope is not None
        self.assertEqual(
            first.invocation_result.response_envelope.data["output"][0]["text"],
            "deterministic downstream: before restart",
        )
        self.assertEqual(first_provenance.relation_count, 1)
        first_relation = first_provenance.relations[0]
        self.assertIsNone(first_relation.relation_error)
        self.assertEqual(first_relation.child_trace_event.caller_plugin_id, PLUGIN_ID)
        self.assertEqual(
            first_relation.child_trace_event.selected_provider_id,
            DOWNSTREAM_PROVIDER_ID,
        )
        self.assertEqual(
            first_relation.delegation_intent_event.original_caller_plugin_id,
            CALLER_PLUGIN_ID,
        )
        self.assertEqual(
            first_relation.delegation_intent_event.delegator_plugin_id,
            PLUGIN_ID,
        )
        self.assertEqual(
            first_relation.delegation_intent_event.execution_profile,
            "model.infer.composite.single_hop.v1",
        )
        self.assertRegex(
            first_relation.delegation_intent_event.binding_digest or "",
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertFalse(first_relation.delegation_intent_event.payload_persisted)
        self.assertFalse(first_relation.delegation_intent_event.response_data_persisted)
        self.assertEqual(restarted["runtime_state"], "loaded")
        self.assertEqual(restarted["invocation_state"], "succeeded")
        self.assertEqual(
            restarted["output_text"],
            "deterministic downstream: after restart",
        )
        self.assertEqual(restarted["relation_count"], 1)
        self.assertIsNone(restarted["relation_error"])
        self.assertTrue(restarted["intent_precedes_child"])
        self.assertTrue(restarted["child_precedes_parent"])
        self.assertEqual(
            restarted["intent_original_caller_plugin_id"],
            CALLER_PLUGIN_ID,
        )
        self.assertEqual(restarted["intent_delegator_plugin_id"], PLUGIN_ID)
        self.assertEqual(
            restarted["intent_execution_profile"],
            "model.infer.composite.single_hop.v1",
        )
        self.assertRegex(
            str(restarted["intent_binding_digest"]),
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertFalse(restarted["intent_payload_persisted"])
        self.assertFalse(restarted["intent_response_data_persisted"])
        self.assertEqual(restarted["child_caller_plugin_id"], PLUGIN_ID)
        self.assertEqual(restarted["child_provider_id"], DOWNSTREAM_PROVIDER_ID)

    def test_real_agent_run_success_restart_provenance_and_content_policy(self) -> None:
        from branespace.app.runtime.storage.selection import conversation_storage_scope
        from branespace.app.services.agents.runs.core import inspect_agent_run
        from branespace.data_layer.sqlite.database.manager import (
            connect_readonly_database,
            database_path,
        )
        from branespace.data_layer.sqlite.substrate.relations.store import SQLiteRelationStore

        goal = "transient-agent-goal-adr116-success"
        expected_output = f"deterministic downstream: {goal}"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "agent-model-calls.log"
            (
                app_home,
                source_root,
                discovery,
                lifecycle_outputs,
                runtime,
                model_grant,
                agent_grant,
            ) = _prepare_real_agent_run_deployment(
                root,
                downstream_behavior="success",
                downstream_call_log_path=call_log,
                grant_agent_authority=True,
                runtime_cleanup=self.addCleanup,
            )
            result = _invoke_real_agent_run(app_home, source_root, goal=goal)
            assert result.job_id is not None
            assert result.move_id is not None
            with conversation_storage_scope(app_home) as storage:
                inspection = inspect_agent_run(
                    home=app_home, storage_provider=storage, job_id=result.job_id
                )
            with closing(connect_readonly_database(database_path(app_home))) as connection:
                relations = SQLiteRelationStore(connection).list_relations_for_target_by_types(
                    target_type="move",
                    target_id=result.move_id,
                    relation_types=("core.move.attempted_model_inference",),
                    limit=10,
                )
            restarted = _run_agent_run_restart_probe(
                app_home,
                source_root,
                job_id=result.job_id,
            )
            durable_database = database_path(app_home).read_bytes()
            call_count = call_log.read_text(encoding="utf-8").splitlines()

        self.assertEqual(discovery.errors, ())
        self.assertEqual(discovery.conflicts, ())
        self.assertEqual(
            {record.manifest.id for record in discovery.records},
            {
                "ai.branespace.core.agent_runtime",
                "ai.branespace.core.models",
                "ai.branespace.core.tools",
                "ai.branespace.core.context_assembly",
                "ai.branespace.context.compaction",
                DOWNSTREAM_PLUGIN_ID,
                PLUGIN_ID,
                CALLER_PLUGIN_ID,
            },
        )
        for plugin_id, output in lifecycle_outputs.items():
            self.assertIn(f"Installed plugin: {plugin_id}", output)
            self.assertIn(f"Enabled plugin: {plugin_id}", output)
            self.assertIn(f"Activated plugin: {plugin_id}", output)
        self.assertEqual(
            runtime.active_capabilities.provided_by_plugin(PLUGIN_ID),
            ("agent.run", "model.infer"),
        )
        agent_handler = next(
            handler
            for handler in runtime.provider_handlers
            if handler.provider_id == AGENT_PROVIDER_ID
        )
        self.assertTrue(agent_handler.accepts_context)
        agent_requirement = next(
            requirement
            for requirement in runtime.agent_run_model_requirements
            if requirement.provider_id == AGENT_PROVIDER_ID
        )
        self.assertEqual(agent_requirement.execution_profile, AGENT_EXECUTION_PROFILE)
        self.assertEqual(agent_requirement.accepted_bound_model_callback_attempts, 1)

        self.assertEqual(model_grant.caller_plugin_id, PLUGIN_ID)
        self.assertEqual(model_grant.provider_id, DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(model_grant.model_id, MODEL_ID)
        self.assertEqual(model_grant.status, "active")
        self.assertEqual(agent_grant.caller_plugin_id, CALLER_PLUGIN_ID)
        self.assertEqual(agent_grant.agent_provider_id, AGENT_PROVIDER_ID)
        self.assertEqual(agent_grant.model_provider_id, DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(agent_grant.selected_model_id, MODEL_ID)
        self.assertEqual(agent_grant.execution_profile, AGENT_EXECUTION_PROFILE)
        self.assertEqual(agent_grant.status, "active")
        self.assertEqual(agent_grant.authority_scope_schema_id, "agent.run.authority_scope.v1")
        self.assertRegex(agent_grant.binding_digest, r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(agent_grant.authority_scope_digest, r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(agent_grant.model_authority_scope_digest, r"^sha256:[0-9a-f]{64}$")

        self.assertEqual(result.invocation_state, "succeeded")
        self.assertEqual(result.invocation_reason, "agent run completed.")
        self.assertIsNotNone(result.response_envelope)
        assert result.response_envelope is not None
        self.assertEqual(result.response_envelope.text_outputs, (expected_output,))
        self.assertEqual(call_count, ["called"])
        self.assertEqual(inspection.inspection_state, "completed")
        self.assertEqual(inspection.job_state, "completed")
        self.assertEqual(inspection.run_state, "completed")
        self.assertEqual(inspection.move_state, "completed")
        self.assertIsNotNone(inspection.child_model_invocation_id)
        self.assertIsNotNone(inspection.relation_id)
        self.assertIsNotNone(inspection.outer_trace_event_id)
        self.assertIsNone(inspection.failure_closure_event_id)
        self.assertEqual(inspection.errors, ())
        self.assertEqual(len(relations), 1)
        self.assertEqual(
            tuple(participant.role for participant in relations[0].participants),
            (
                "move",
                "model_inference_intent_event",
                "model_invocation_started_event",
                "model_invocation_terminal_event",
                "model_inference_trace_event",
            ),
        )

        self.assertEqual(restarted["runtime_state"], "loaded")
        self.assertEqual(restarted["active_capabilities"], ["agent.run", "model.infer"])
        self.assertEqual(restarted["inspection_state"], "completed")
        self.assertEqual(restarted["job_state"], "completed")
        self.assertEqual(restarted["run_state"], "completed")
        self.assertEqual(restarted["move_state"], "completed")
        self.assertEqual(restarted["relation_id"], inspection.relation_id)
        self.assertEqual(restarted["errors"], [])
        self.assertNotIn(goal.encode(), durable_database)
        self.assertNotIn(expected_output.encode(), durable_database)

    def test_real_agent_run_model_failures_close_canonical_failed_lifecycle(
        self,
    ) -> None:
        from branespace.app.runtime.storage.selection import conversation_storage_scope
        from branespace.app.services.agents.runs.core import inspect_agent_run
        from branespace.data_layer.sqlite.database.manager import database_path

        cases = (
            ("provider_failure", "bound_model_failed"),
            ("invalid_response", "bound_model_response_invalid"),
        )
        for behavior, expected_reason in cases:
            with (
                self.subTest(behavior=behavior),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir)
                call_log = root / f"{behavior}-calls.log"
                private_detail = f"private-{behavior}-detail-adr116"
                app_home, source_root, _, _, _, _, _ = _prepare_real_agent_run_deployment(
                    root,
                    downstream_behavior=behavior,
                    downstream_failure_detail=private_detail,
                    downstream_call_log_path=call_log,
                    grant_agent_authority=True,
                )
                goal = f"transient-agent-goal-{behavior}"
                result = _invoke_real_agent_run(app_home, source_root, goal=goal)
                assert result.job_id is not None
                with conversation_storage_scope(app_home) as storage:
                    inspection = inspect_agent_run(
                        home=app_home, storage_provider=storage, job_id=result.job_id
                    )
                durable_database = database_path(app_home).read_bytes()

                self.assertEqual(result.invocation_state, "failed")
                self.assertEqual(result.invocation_reason, expected_reason)
                self.assertIsNone(result.response_envelope)
                self.assertEqual(call_log.read_text(encoding="utf-8").splitlines(), ["called"])
                self.assertEqual(inspection.inspection_state, "failed")
                self.assertEqual(inspection.inspection_reason, expected_reason)
                self.assertEqual(inspection.job_state, "failed")
                self.assertEqual(inspection.run_state, "failed")
                self.assertEqual(inspection.move_state, "failed")
                self.assertIsNotNone(inspection.child_model_invocation_id)
                self.assertIsNotNone(inspection.relation_id)
                self.assertIsNotNone(inspection.outer_trace_event_id)
                self.assertIsNotNone(inspection.failure_closure_event_id)
                self.assertEqual(inspection.errors, ())
                self.assertNotIn(goal.encode(), durable_database)
                self.assertNotIn(private_detail.encode(), durable_database)

    def test_real_agent_run_missing_caller_authority_denies_before_lifecycle(
        self,
    ) -> None:
        from branespace.data_layer.sqlite.database.manager import database_path
        from branespace.data_layer.sqlite.extensions.runtime.store import read_jobs

        goal = "transient-agent-goal-denied"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "denied-calls.log"
            app_home, source_root, _, _, _, _, agent_grant = _prepare_real_agent_run_deployment(
                root,
                downstream_behavior="success",
                downstream_call_log_path=call_log,
                grant_agent_authority=False,
            )
            result = _invoke_real_agent_run(app_home, source_root, goal=goal)
            jobs = read_jobs(database_path(app_home), limit=20)
            durable_database = database_path(app_home).read_bytes()

        self.assertIsNone(agent_grant)
        self.assertEqual(result.invocation_state, "admission_denied")
        self.assertEqual(result.invocation_reason, "exact agent run authority is required.")
        self.assertIsNone(result.job_id)
        self.assertIsNone(result.run_id)
        self.assertIsNone(result.move_id)
        self.assertIsNone(result.child_model_invocation_id)
        self.assertIsNone(result.response_envelope)
        self.assertEqual(jobs, ())
        self.assertFalse(call_log.exists())
        self.assertNotIn(goal.encode(), durable_database)

    def test_staged_production_surface_passes_complete_forbidden_source_audit(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            source_root = Path(tmpdir) / "plugins"
            plugin_dir = _stage_real_agentic_plugin(source_root)
            staged_files = {
                path.relative_to(plugin_dir).as_posix()
                for path in plugin_dir.rglob("*")
                if path.is_file()
            }
            manifest = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
            runtime_path = plugin_dir / "agentic_engine_runtime" / "runtime.py"
            runtime_source = runtime_path.read_text(encoding="utf-8")
            python_sources = tuple(
                path.read_text(encoding="utf-8") for path in sorted(plugin_dir.rglob("*.py"))
            )

        self.assertEqual(
            staged_files,
            {
                "plugin.json",
                "agentic_engine_runtime/__init__.py",
                "agentic_engine_runtime/runtime.py",
                "agentic_engine_runtime/sequential.py",
                "agentic_engine_runtime/model_context.py",
                "agentic_engine_runtime/function_tools.py",
                "agentic_engine_runtime/skills.py",
                "agentic_engine_runtime/unified_tools.py",
            },
        )
        self.assertEqual(
            manifest["entrypoints"],
            {"python": "agentic_engine_runtime.runtime:register"},
        )
        self.assertEqual(manifest["version"], "0.3.48")
        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "agentic_engine_runtime/__init__.py",
                "agentic_engine_runtime/runtime.py",
                "agentic_engine_runtime/sequential.py",
                "agentic_engine_runtime/model_context.py",
                "agentic_engine_runtime/function_tools.py",
                "agentic_engine_runtime/skills.py",
                "agentic_engine_runtime/unified_tools.py",
            ],
        )
        self.assertEqual(manifest["capabilities"]["requires"], ["model.infer", "context.compact"])
        self.assertEqual(
            manifest["capabilities"]["contract_requirements"],
            [MODEL_INFER_CONTRACT_REQUIREMENT, COMPACTION_CONTRACT_REQUIREMENT],
        )
        model_provider, agent_provider = manifest["capabilities"]["provides"]
        self.assertEqual(
            model_provider["contract_references"],
            [
                {
                    "steward_plugin_id": "ai.branespace.core.models",
                    "contract_id": "model.infer.v1",
                    "contract_digest": (
                        "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
                    ),
                },
            ],
        )
        self.assertEqual(
            agent_provider["contract_references"],
            [
                {
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.trusted_host.v1",
                    "contract_digest": (
                        "sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"
                    ),
                },
                {
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.contextual_trusted_host.v1",
                    "contract_digest": (
                        "sha256:b8880b2dc5ca8fd8638157dc7bab088c15cd0f673428f470394b7efb0e92a279"
                    ),
                },
                {
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": "agent.run.sequential.conversation_tools_trusted_host.v4",
                    "contract_digest": (
                        "sha256:d96b15136d82933a62cfe00199e876d365210e0ddbef7ceb85844f5a5b483454"
                    ),
                },
                {
                    "steward_plugin_id": "ai.branespace.core.agent_runtime",
                    "contract_id": (
                        "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
                    ),
                    "contract_digest": (
                        "sha256:129bdadad499982b74261eb470129c54bba1efc1dc6b3951ea5f8aab32492443"
                    ),
                },
                *AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
            ],
        )
        self.assertEqual(manifest["brane_types"], [])
        self.assertEqual(manifest["relation_types"], [])
        self.assertEqual(manifest["event_types"], [])
        self.assertEqual(manifest["projections"], [])
        self.assertEqual(manifest["streams"], [])
        self.assertEqual(manifest["migrations"], [])
        self.assertEqual(manifest["settings_schema"], AGENTIC_ENGINE_SETTINGS_SCHEMA)
        self.assertNotIn("connection_types", manifest)

        module = ast.parse(runtime_source)
        parsed_sources = tuple(ast.parse(source) for source in python_sources)
        combined_source = "\n".join(python_sources)
        imported_modules = {
            node.module
            for parsed in parsed_sources
            for node in parsed.body
            if isinstance(node, ast.ImportFrom)
        }
        imported_modules.update(
            alias.name
            for parsed in parsed_sources
            for node in parsed.body
            if isinstance(node, ast.Import)
            for alias in node.names
        )
        self.assertEqual(
            imported_modules,
            {
                "__future__",
                "base64",
                "collections.abc",
                "dataclasses",
                "json",
                "typing",
                "unicodedata",
                "urllib.parse",
                "branespace.plugin_api.contracts.model_infer_tools_v1",
                "branespace.plugin_api.runtime.agent_run_provider_context_v2",
                "branespace.plugin_api.runtime.agent_tool_execution_context_v1.unified",
                "agentic_engine_runtime.function_tools",
                "agentic_engine_runtime.sequential",
                "agentic_engine_runtime.model_context",
            },
        )
        for forbidden in (
            "agentic_engine_plugin",
            "bindings",
            "model_infer_adapter",
            "engine_contracts",
            "max_steps",
            "computer_resource",
            "socket",
            "httpx",
            "subprocess",
            "os.environ",
            "getenv",
            "open(",
            "logging",
            "telemetry",
            DOWNSTREAM_PLUGIN_ID,
            DOWNSTREAM_PROVIDER_ID,
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, combined_source)
        self.assertEqual(combined_source.count("declare_provider_contract("), 6)
        banned_calls = {"open", "exec", "eval", "compile", "__import__", "print"}
        self.assertFalse(
            {
                node.func.id
                for parsed in parsed_sources
                for node in ast.walk(parsed)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            & banned_calls
        )

        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle_agent_run"
        )
        handler_source = ast.get_source_segment(runtime_source, handler)
        assert handler_source is not None
        bound_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]
        history_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "read_bounded_conversation_history"
        ]
        self.assertEqual([argument.arg for argument in handler.args.args], ["request", "context"])
        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(history_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(len(bound_calls[0].keywords), 1)
        self.assertIn(
            bound_calls[0].keywords[0].arg,
            (None, "conversation_history_handles"),
        )
        self.assertIn("conversation_history_handles", handler_source)
        self.assertIn("operation_binding_context", handler_source)
        self.assertFalse(
            any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(handler))
        )
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "route",
            "workspace",
            "max_steps",
            "memory",
            "tool",
            "computer_resource",
            "job_id",
            "run_id",
            "move_id",
            "event",
            "relation",
            "database",
            "runtime_store",
            "connection",
            "secret",
            "vault",
            "logging",
            "telemetry",
        ):
            with self.subTest(agent_handler_forbidden=forbidden):
                self.assertNotIn(forbidden, handler_source)

        memory_handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle_memory_aware_agent_run"
        )
        memory_handler_source = ast.get_source_segment(runtime_source, memory_handler)
        assert memory_handler_source is not None
        memory_callback_calls = tuple(
            node
            for node in ast.walk(memory_handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
        )
        self.assertEqual(
            tuple(call.func.attr for call in memory_callback_calls),
            (
                "seal_base_blocks",
                "recall_bound_memory",
                "invoke_bound_model_inference",
            ),
        )
        self.assertFalse(
            any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(memory_handler))
        )
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "route",
            "operation_binding_context",
            "workspace",
            "max_steps",
            "tool",
            "computer_resource",
            "job_id",
            "run_id",
            "move_id",
            "event",
            "relation",
            "database",
            "runtime_store",
            "connection",
            "secret",
            "vault",
            "logging",
            "telemetry",
        ):
            with self.subTest(memory_handler_forbidden=forbidden):
                self.assertNotIn(forbidden, memory_handler_source)


def _stage_real_agentic_plugin(source_root: Path) -> Path:
    return stage_plugin(source_root)


def _prepare_real_agent_run_deployment(
    root: Path,
    *,
    downstream_behavior: str,
    downstream_failure_detail: str | None = None,
    downstream_call_log_path: Path | None = None,
    grant_agent_authority: bool,
    runtime_cleanup=None,
) -> tuple[Path, Path, object, dict[str, str], object, object, object | None]:
    from branespace.app.runtime.plugins.sources import discover_source_plugins
    from branespace.app.runtime.storage.selection import (
        conversation_storage_scope,
        initialize_selected_core,
    )
    from branespace.app.services.agents.runs.core import grant_agent_run_authority
    from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
    from branespace.app.services.models.inference import (
        grant_model_inference_authority,
    )
    from branespace.bootstrap.home.paths import ensure_home
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_root = root / "plugins"
    _stage_real_agentic_plugin(source_root)
    _write_downstream_fixture(
        source_root,
        behavior=downstream_behavior,
        failure_detail=downstream_failure_detail,
        call_log_path=downstream_call_log_path,
    )
    _write_caller_fixture(source_root, requires=["agent.run"])
    discovery = discover_source_plugins((source_root,))

    app_home = ensure_home(root / ".branespace")
    initialize_selected_core(app_home, engine="sqlite")
    lifecycle_outputs = {
        plugin_id: _run_cli_lifecycle(app_home, source_root, plugin_id)
        for plugin_id in (
            DOWNSTREAM_PLUGIN_ID,
            "ai.branespace.context.compaction",
            PLUGIN_ID,
            CALLER_PLUGIN_ID,
        )
    }
    runtime = None
    if runtime_cleanup is not None:
        runtime = load_plugin_runtime_providers(
            home=app_home,
            plugin_source_roots=(source_root,),
        )
        runtime_cleanup(runtime.close)
    with conversation_storage_scope(app_home) as storage:
        model_grant = grant_model_inference_authority(
            storage_provider=storage,
            home=app_home,
            caller_plugin_id=PLUGIN_ID,
            provider_id=DOWNSTREAM_PROVIDER_ID,
            model_id=MODEL_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )
        agent_grant = None
        if grant_agent_authority:
            agent_grant = grant_agent_run_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
    return (
        app_home,
        source_root,
        discovery,
        lifecycle_outputs,
        runtime,
        model_grant,
        agent_grant,
    )


def _invoke_real_agent_run(app_home: Path, source_root: Path, *, goal: str) -> object:
    from branespace.app.runtime.storage.selection import select_core_storage
    from branespace.app.services.agents.runs.core import invoke_agent_run
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    with select_core_storage(app_home) as selected:
        return invoke_agent_run(
            storage_provider=selected.conversation_storage(),
            native_stats_repository=selected.native_statistics_repository(),
            home=app_home,
            caller_plugin_id=CALLER_PLUGIN_ID,
            request_payload={
                "schema_version": 1,
                "goal": [{"type": "text", "text": goal}],
                "metadata": {},
            },
            agent_provider_id=AGENT_PROVIDER_ID,
            model_provider_id=DOWNSTREAM_PROVIDER_ID,
            model_id=MODEL_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )


def _run_cli_lifecycle(app_home: Path, source_root: Path, plugin_id: str) -> str:
    outputs: list[str] = []
    commands = (
        (
            "plugins",
            "install",
            plugin_id,
            "--home",
            str(app_home),
            "--plugin-source-root",
            str(source_root),
        ),
        ("plugins", "enable", plugin_id, "--home", str(app_home)),
        (
            "plugins",
            "activate",
            plugin_id,
            "--home",
            str(app_home),
            "--plugin-source-root",
            str(source_root),
        ),
    )
    for command in commands:
        code, stdout, stderr = run_cli(list(command))
        if code != 0 or stderr:
            raise AssertionError(
                f"CLI lifecycle failed for {plugin_id}: "
                f"code={code}; stderr={stderr!r}; stdout={stdout!r}"
            )
        outputs.append(stdout)
    return "\n".join(outputs)


def _run_restart_probe(app_home: Path, source_root: Path) -> dict[str, object]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["BRANESPACE_REPO"] = str(source_core_repository())
    completed = subprocess.run(
        [
            sys.executable,
            str(RESTART_PROBE),
            str(app_home),
            str(source_root),
        ],
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(
            "restart probe failed: "
            f"code={completed.returncode}; stderr={completed.stderr!r}; "
            f"stdout={completed.stdout!r}"
        )
    return json.loads(completed.stdout)


def _run_agent_run_restart_probe(
    app_home: Path,
    source_root: Path,
    *,
    job_id: str,
) -> dict[str, object]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["BRANESPACE_REPO"] = str(source_core_repository())
    completed = subprocess.run(
        [
            sys.executable,
            str(AGENT_RUN_RESTART_PROBE),
            str(app_home),
            str(source_root),
            job_id,
        ],
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(
            "agent run restart probe failed: "
            f"code={completed.returncode}; stderr={completed.stderr!r}; "
            f"stdout={completed.stdout!r}"
        )
    return json.loads(completed.stdout)


if __name__ == "__main__":
    unittest.main()
