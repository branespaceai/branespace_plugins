from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.agent_run_test_storage import initialize_run_home, on_run_storage, run_jobs, run_storage
from tests.core_runtime_mode import (
    CORE_IMPORT_ROOT_ENV,
    CORE_MODE_ENV,
    INSTALLED_CORE_MODE,
    core_mode,
    source_core_repository,
)
from tests.test_agentic_engine_plugin import import_branespace_host, run_cli
from tests.test_deployment_fixture import (
    AGENT_PROVIDER_ID,
    CALLER_PLUGIN_ID,
    DOWNSTREAM_PLUGIN_ID,
    DOWNSTREAM_PROVIDER_ID,
    MODEL_ID,
    PLUGIN_ID,
    _write_downstream_fixture,
)
from tests.test_external_plugin_acceptance import (
    _run_cli_lifecycle,
    _stage_real_agentic_plugin,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESTART_PROBE = PROJECT_ROOT / "tests" / "direct_agent_run_restart_probe.py"
CORE_MODELS_PLUGIN_ID = "ai.branespace.core.models"
CORE_AGENT_RUNTIME_PLUGIN_ID = "ai.branespace.core.agent_runtime"
AUTHORIZATION = {"Authorization": "Bearer external-direct-agent-secret"}
IDEMPOTENCY_KEY = "external-direct-agent-run-1"
IDEMPOTENCY = {"Idempotency-Key": IDEMPOTENCY_KEY}
AGENT_RUN_PATH = "/api/v1/agent-runs"
GENERIC_INVOCATION_PATH = "/api/v1/capability-invocations"


class DirectAgentRunExternalAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_cli_direct_operator_without_caller_plugin_runs_once_and_is_durable(
        self,
    ) -> None:
        goal = "transient-direct-cli-agent-goal"
        expected_output = f"deterministic downstream: {goal}"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "direct-cli-model-calls.log"
            app_home, source_root, deployment = _prepare_direct_deployment(
                root,
                call_log=call_log,
                grant_model_authority=True,
            )
            argv = _direct_cli_args(app_home, source_root, goal=goal)

            self.assertNotIn("--caller-plugin-id", argv)
            code, stdout, stderr = run_cli(argv)

            self.assertEqual(code, 0, stdout + stderr)
            self.assertEqual(stderr, "")
            self.assertIn("Agent run: succeeded", stdout)
            self.assertIn("initiator_kind: local_operator", stdout)
            self.assertIn("initiator_id: local.node.operator", stdout)
            self.assertIn("caller_plugin_id: none", stdout)
            self.assertIn(expected_output, stdout)
            job_id = _output_value(stdout, "job_id")
            restarted = _run_direct_restart_probe(
                app_home,
                source_root,
                job_id=job_id,
            )
            call_lines = call_log.read_text(encoding="utf-8").splitlines()

        self._assert_direct_deployment(deployment)
        self.assertEqual(call_lines, ["called"])
        self._assert_direct_restart_facts(
            restarted,
            command_origin="local.cli",
            job_id=job_id,
        )

    def test_http_direct_operator_requires_model_grant_and_is_idempotent(
        self,
    ) -> None:
        from fastapi.testclient import TestClient

        from branespace.app.server.application.main import create_server_app
        from branespace.app.services.models.inference import (
            grant_model_inference_authority,
        )
        from branespace.data_layer.sqlite.database.manager import (
            connect_readonly_database,
            database_path,
        )
        from branespace.data_layer.sqlite.governance.permissions.scoped_store import (
            read_scoped_permission_grants,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        goal = "transient-direct-http-agent-goal"
        expected_output = f"deterministic downstream: {goal}"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "direct-http-model-calls.log"
            app_home, source_root, deployment = _prepare_direct_deployment(
                root,
                call_log=call_log,
                grant_model_authority=False,
            )
            request_body = _http_agent_run_body(goal=goal)
            with patch(
                "branespace.app.server.application.main._generate_http_command_authority_secret",
                return_value="external-direct-agent-secret",
            ):
                app = create_server_app(
                    app_home=app_home,
                    plugin_source_roots=(source_root,),
                )

            with TestClient(app) as client:
                unauthorized = client.post(
                    AGENT_RUN_PATH,
                    headers=IDEMPOTENCY,
                    json=request_body,
                )
                denied = client.post(
                    AGENT_RUN_PATH,
                    headers={**AUTHORIZATION, **IDEMPOTENCY},
                    json=request_body,
                )

                self.assertEqual(unauthorized.status_code, 401)
                self.assertEqual(denied.status_code, 200, denied.text)
                self.assertEqual(denied.json()["result_state"], "admission_denied")
                self.assertIsNone(denied.json()["agent_run_invocation_id"])
                self.assertIsNone(denied.json()["response"])
                self.assertEqual(run_jobs(app_home), ())
                self.assertEqual(
                    read_scoped_permission_grants(
                        database_path(app_home),
                        capability_name="model.infer",
                    ),
                    (),
                )
                self.assertFalse(call_log.exists())

                model_grant = on_run_storage(
                    grant_model_inference_authority,
                    home=app_home,
                    caller_plugin_id=PLUGIN_ID,
                    provider_id=DOWNSTREAM_PROVIDER_ID,
                    model_id=MODEL_ID,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )
                first = client.post(
                    AGENT_RUN_PATH,
                    headers={**AUTHORIZATION, **IDEMPOTENCY},
                    json=request_body,
                )
                duplicate = client.post(
                    AGENT_RUN_PATH,
                    headers={**AUTHORIZATION, **IDEMPOTENCY},
                    json=request_body,
                )
                generic_agent = client.post(
                    GENERIC_INVOCATION_PATH,
                    headers={
                        **AUTHORIZATION,
                        "Idempotency-Key": "generic-agent-run-rejected",
                    },
                    json={
                        "caller_plugin_id": PLUGIN_ID,
                        "capability_name": "agent.run",
                        "provider_id": AGENT_PROVIDER_ID,
                        "payload": request_body["request"],
                    },
                )
                generic_model = client.post(
                    GENERIC_INVOCATION_PATH,
                    headers={
                        **AUTHORIZATION,
                        "Idempotency-Key": "generic-model-infer-rejected",
                    },
                    json={
                        "caller_plugin_id": PLUGIN_ID,
                        "capability_name": "model.infer",
                        "provider_id": DOWNSTREAM_PROVIDER_ID,
                        "payload": {
                            "schema_version": 1,
                            "input": [{"type": "text", "text": goal}],
                            "generation": {},
                            "metadata": {},
                        },
                    },
                )

            self.assertEqual(first.status_code, 200, first.text)
            first_body = first.json()
            self.assertEqual(first_body["result_state"], "completed")
            self.assertEqual(first_body["invocation_state"], "succeeded")
            self.assertEqual(first_body["command_origin"], "local.http")
            self.assertEqual(first_body["initiator_kind"], "local_operator")
            self.assertEqual(first_body["initiator_id"], "local.node.operator")
            self.assertNotIn("caller_plugin_id", first_body)
            self.assertEqual(first_body["response"]["output"][0]["text"], expected_output)

            self.assertEqual(duplicate.status_code, 200, duplicate.text)
            duplicate_body = duplicate.json()
            self.assertEqual(duplicate_body["result_state"], "duplicate_completed")
            self.assertEqual(
                duplicate_body["agent_run_invocation_id"],
                first_body["agent_run_invocation_id"],
            )
            self.assertIsNone(duplicate_body["response"])
            self.assertIsNone(duplicate_body["invocation_state"])
            self.assertNotIn(expected_output, duplicate.text)

            self.assertEqual(generic_agent.status_code, 200, generic_agent.text)
            self.assertEqual(generic_agent.json()["result_state"], "command_denied")
            self.assertEqual(generic_model.status_code, 200, generic_model.text)
            self.assertEqual(generic_model.json()["result_state"], "command_denied")

            jobs = run_jobs(app_home)
            self.assertEqual(len(jobs), 1)
            with closing(connect_readonly_database(database_path(app_home))) as connection:
                idempotency_count = connection.execute(
                    "SELECT COUNT(*) AS count FROM command_idempotency"
                ).fetchone()["count"]
            model_grants = read_scoped_permission_grants(
                database_path(app_home),
                capability_name="model.infer",
            )
            agent_grants = read_scoped_permission_grants(
                database_path(app_home),
                capability_name="agent.run",
            )
            restarted = _run_direct_restart_probe(
                app_home,
                source_root,
                job_id=first_body["job_id"],
            )
            call_lines = call_log.read_text(encoding="utf-8").splitlines()
            durable_database = database_path(app_home).read_bytes()

        self._assert_direct_deployment(deployment)
        self.assertEqual(model_grant.status, "active")
        self.assertEqual(model_grant.caller_plugin_id, PLUGIN_ID)
        self.assertEqual(model_grant.provider_id, DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(model_grant.model_id, MODEL_ID)
        self.assertEqual(len(model_grants), 1)
        self.assertEqual(model_grants[0].caller_plugin_id, PLUGIN_ID)
        self.assertEqual(model_grants[0].authority_scope_digest, model_grant.authority_scope_digest)
        self.assertEqual(agent_grants, ())
        self.assertEqual(idempotency_count, 1)
        self.assertEqual(call_lines, ["called"])
        self.assertNotIn(goal.encode(), durable_database)
        self.assertNotIn(expected_output.encode(), durable_database)
        self._assert_direct_restart_facts(
            restarted,
            command_origin="local.http",
            job_id=first_body["job_id"],
        )

    def _assert_direct_deployment(self, deployment: dict[str, object]) -> None:
        discovery = deployment["discovery"]
        lifecycle_outputs = deployment["lifecycle_outputs"]
        lifecycle_plugin_ids = deployment["lifecycle_plugin_ids"]
        model_grant = deployment["model_grant"]

        self.assertEqual(discovery.errors, ())
        self.assertEqual(discovery.conflicts, ())
        self.assertEqual(
            {record.manifest.id for record in discovery.records},
            {
                CORE_AGENT_RUNTIME_PLUGIN_ID,
                CORE_MODELS_PLUGIN_ID,
                "ai.branespace.core.tools",
                "ai.branespace.core.context_assembly",
                "ai.branespace.context.compaction",
                DOWNSTREAM_PLUGIN_ID,
                PLUGIN_ID,
            },
        )
        self.assertNotIn(CALLER_PLUGIN_ID, lifecycle_plugin_ids)
        self.assertEqual(
            lifecycle_plugin_ids,
            {DOWNSTREAM_PLUGIN_ID, "ai.branespace.context.compaction", PLUGIN_ID},
        )
        self.assertEqual(
            set(lifecycle_outputs),
            {DOWNSTREAM_PLUGIN_ID, "ai.branespace.context.compaction", PLUGIN_ID},
        )
        for plugin_id, output in lifecycle_outputs.items():
            self.assertIn(f"Installed plugin: {plugin_id}", output)
            self.assertIn(f"Enabled plugin: {plugin_id}", output)
            self.assertIn(f"Activated plugin: {plugin_id}", output)
        self.assertEqual(
            deployment["active_capabilities"],
            ("agent.run", "model.infer"),
        )
        self.assertTrue(deployment["agent_accepts_context"])
        terminal_authority = deployment["terminal_authority"]
        self.assertEqual(terminal_authority.provider_plugin_id, DOWNSTREAM_PLUGIN_ID)
        self.assertEqual(terminal_authority.provider_class, "deterministic_test")
        self.assertEqual(terminal_authority.data_egress_class, "none")
        self.assertIsNone(terminal_authority.connection_type_id)
        if model_grant is not None:
            self.assertEqual(model_grant.caller_plugin_id, PLUGIN_ID)
            self.assertEqual(model_grant.provider_id, DOWNSTREAM_PROVIDER_ID)
            self.assertEqual(model_grant.model_id, MODEL_ID)

    def _assert_direct_restart_facts(
        self,
        restarted: dict[str, object],
        *,
        command_origin: str,
        job_id: str,
    ) -> None:
        initiator = {
            "schema_id": "agent.run.initiator.v1",
            "schema_version": 1,
            "kind": "local_operator",
            "actor_id": "local.node.operator",
            "command_origin": command_origin,
            "authority_mode": "direct_command",
            "caller_plugin_id": None,
        }
        self.assertEqual(restarted["runtime_state"], "loaded")
        self.assertEqual(restarted["active_capabilities"], ["agent.run", "model.infer"])
        self.assertEqual(restarted["inspection_state"], "completed")
        self.assertEqual(restarted["inspection_errors"], [])
        self.assertEqual(restarted["job_id"], job_id)
        self.assertEqual(restarted["job_state"], "completed")
        self.assertEqual(restarted["run_state"], "completed")
        self.assertEqual(restarted["move_state"], "completed")
        self.assertEqual(restarted["job_schema_id"], "agent.run.job_metadata.v2")
        self.assertEqual(restarted["job_schema_version"], 2)
        self.assertEqual(restarted["job_initiator"], initiator)
        self.assertEqual(restarted["move_schema_id"], "agent.run.move_metadata.v1")
        self.assertEqual(restarted["move_schema_version"], 1)
        self.assertEqual(
            restarted["intent_schema_id"],
            "agent.run.model_inference_intent.v2",
        )
        self.assertEqual(restarted["intent_schema_version"], 2)
        self.assertEqual(restarted["intent_initiator"], initiator)
        self.assertEqual(restarted["intent_agent_provider_id"], AGENT_PROVIDER_ID)
        self.assertEqual(restarted["intent_model_provider_id"], DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(
            restarted["intent_model_provider_plugin_id"],
            DOWNSTREAM_PLUGIN_ID,
        )
        self.assertEqual(restarted["intent_selected_model_id"], MODEL_ID)
        self.assertEqual(restarted["child_caller_plugin_id"], PLUGIN_ID)
        self.assertEqual(restarted["child_provider_id"], DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(
            restarted["child_provider_plugin_id"],
            DOWNSTREAM_PLUGIN_ID,
        )
        self.assertEqual(restarted["child_model_id"], MODEL_ID)
        self.assertEqual(restarted["child_command_origin"], command_origin)
        self.assertEqual(restarted["outer_trace_schema_version"], 2)
        self.assertEqual(restarted["outer_trace_initiator"], initiator)
        self.assertEqual(restarted["outer_trace_command_origin"], command_origin)
        self.assertEqual(
            restarted["relation_roles"],
            [
                "move",
                "model_inference_intent_event",
                "model_invocation_started_event",
                "model_invocation_terminal_event",
                "model_inference_trace_event",
            ],
        )


def _prepare_direct_deployment(
    root: Path,
    *,
    call_log: Path,
    grant_model_authority: bool,
) -> tuple[Path, Path, dict[str, object]]:
    from branespace.app.runtime.plugins.sources import discover_source_plugins
    from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
    from branespace.app.services.models.inference import (
        grant_model_inference_authority,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_root = root / "plugins"
    _stage_real_agentic_plugin(source_root)
    _write_downstream_fixture(
        source_root,
        behavior="success",
        failure_detail=None,
        call_log_path=call_log,
    )
    discovery = discover_source_plugins((source_root,))

    app_home = initialize_run_home(root / ".branespace")
    lifecycle_outputs = {
        plugin_id: _run_cli_lifecycle(app_home, source_root, plugin_id)
        for plugin_id in (DOWNSTREAM_PLUGIN_ID, "ai.branespace.context.compaction", PLUGIN_ID)
    }
    with load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=(source_root,),
    ) as runtime:
        active_capabilities = runtime.active_capabilities.provided_by_plugin(PLUGIN_ID)
        agent_handler = next(
            handler
            for handler in runtime.provider_handlers
            if handler.provider_id == AGENT_PROVIDER_ID
        )
        terminal_authority = next(
            authority
            for authority in runtime.model_inference_authorities
            if authority.provider_id == DOWNSTREAM_PROVIDER_ID
        )
    model_grant = None
    if grant_model_authority:
        model_grant = on_run_storage(
            grant_model_inference_authority,
            home=app_home,
            caller_plugin_id=PLUGIN_ID,
            provider_id=DOWNSTREAM_PROVIDER_ID,
            model_id=MODEL_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )
    with (
        run_storage(app_home) as provider,
        provider.session(readonly=True) as session,
        session.read_snapshot(),
    ):
        lifecycle_plugin_ids = {record.plugin_id for record in session.lifecycle.list_records()}
    return (
        app_home,
        source_root,
        {
            "discovery": discovery,
            "lifecycle_outputs": lifecycle_outputs,
            "lifecycle_plugin_ids": lifecycle_plugin_ids,
            "active_capabilities": active_capabilities,
            "agent_accepts_context": agent_handler.accepts_context,
            "terminal_authority": terminal_authority,
            "model_grant": model_grant,
        },
    )


def _direct_cli_args(app_home: Path, source_root: Path, *, goal: str) -> list[str]:
    return [
        "agent-runs",
        "invoke",
        "--home",
        str(app_home),
        "--plugin-source-root",
        str(source_root),
        "--agent-provider-id",
        AGENT_PROVIDER_ID,
        "--model-provider-id",
        DOWNSTREAM_PROVIDER_ID,
        "--model-id",
        MODEL_ID,
        "--goal-text",
        goal,
    ]


def _http_agent_run_body(*, goal: str) -> dict[str, object]:
    return {
        "agent_provider_id": AGENT_PROVIDER_ID,
        "model_provider_id": DOWNSTREAM_PROVIDER_ID,
        "model_id": MODEL_ID,
        "request": {
            "schema_version": 1,
            "goal": [{"type": "text", "text": goal}],
            "metadata": {},
        },
    }


def _output_value(stdout: str, label: str) -> str:
    prefix = f"{label}: "
    values = [line.removeprefix(prefix) for line in stdout.splitlines() if line.startswith(prefix)]
    if len(values) != 1 or values[0] in {"none", "invalid"}:
        raise AssertionError(f"expected one concrete {label}, found {values!r}")
    return values[0]


def _run_direct_restart_probe(
    app_home: Path,
    source_root: Path,
    *,
    job_id: str,
) -> dict[str, object]:
    env = _restart_probe_environment()
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(RESTART_PROBE),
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
            "direct agent run restart probe failed: "
            f"code={completed.returncode}; stderr={completed.stderr!r}; "
            f"stdout={completed.stdout!r}"
        )
    return json.loads(completed.stdout)


def _restart_probe_environment() -> dict[str, str]:
    if core_mode() == INSTALLED_CORE_MODE:
        allowed = (
            "LANG",
            "LC_ALL",
            "PATH",
            "TMPDIR",
            CORE_IMPORT_ROOT_ENV,
            CORE_MODE_ENV,
        )
        env = {name: os.environ[name] for name in allowed if name in os.environ}
    else:
        env = os.environ.copy()
        env["BRANESPACE_REPO"] = str(source_core_repository())
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONNOUSERSITE"] = "1"
    return env


if __name__ == "__main__":
    unittest.main()
