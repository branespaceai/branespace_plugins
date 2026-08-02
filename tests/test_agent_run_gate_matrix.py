from __future__ import annotations

import sys
import tempfile
import types
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.test_agentic_engine_plugin import import_branespace_host
from tests.test_deployment_fixture import (
    CALLER_PLUGIN_ID,
    DOWNSTREAM_PLUGIN_ID,
    DOWNSTREAM_PROVIDER_ID,
    MODEL_ID,
    PLUGIN_ID,
    PROVIDER_ID,
    _install_enable_activate,
    _write_caller_fixture,
    _write_downstream_fixture,
    _write_manifest,
)
from tests.test_external_plugin_acceptance import (
    _invoke_real_agent_run,
    _prepare_real_agent_run_deployment,
    _stage_real_agentic_plugin,
)

AGENT_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
AGENT_PROBE_PLUGIN_ID = "ai.branespace.fixture.agent_probe"
AGENT_PROBE_PROVIDER_ID = "ai.branespace.fixture.agent_probe.default"
COMPOSITE_MODEL_PLUGIN_ID = "ai.branespace.fixture.composite_model"
COMPOSITE_MODEL_PROVIDER_ID = "ai.branespace.fixture.composite_model.default"


class AgentRunExternalGateMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_zero_and_two_attempts_fail_with_host_enforced_cardinality(self) -> None:
        from branespace.app.services.agent_runs.core import inspect_agent_run

        cases = (
            ("zero", "bound_model_not_attempted", 0),
            ("two", "bound_model_cardinality_violated", 1),
        )
        for behavior, expected_reason, expected_model_calls in cases:
            with (
                self.subTest(behavior=behavior),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir)
                call_log = root / f"{behavior}-model-calls.log"
                app_home, source_root = _prepare_agent_probe_deployment(
                    root,
                    behavior=behavior,
                    model_call_log=call_log,
                )
                result = _invoke_agent_probe(app_home, source_root)
                assert result.job_id is not None
                inspection = inspect_agent_run(home=app_home, job_id=result.job_id)
                calls = _read_call_count(call_log)

            self.assertEqual(result.invocation_state, "failed")
            self.assertEqual(result.invocation_reason, expected_reason)
            self.assertIsNone(result.response_envelope)
            self.assertEqual(calls, expected_model_calls)
            self.assertEqual(inspection.inspection_state, "failed")
            self.assertEqual(inspection.inspection_reason, expected_reason)
            self.assertIsNotNone(inspection.failure_closure_event_id)
            self.assertEqual(inspection.errors, ())

    def test_agent_provider_failure_and_invalid_result_close_canonically(self) -> None:
        from branespace.app.services.agent_runs.core import inspect_agent_run

        cases = (
            ("provider_failure", "agent_provider_failed", 0),
            ("invalid_result", "agent_provider_result_invalid", 1),
        )
        for behavior, expected_reason, expected_model_calls in cases:
            with (
                self.subTest(behavior=behavior),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir)
                call_log = root / f"{behavior}-model-calls.log"
                app_home, source_root = _prepare_agent_probe_deployment(
                    root,
                    behavior=behavior,
                    model_call_log=call_log,
                )
                result = _invoke_agent_probe(app_home, source_root)
                assert result.job_id is not None
                inspection = inspect_agent_run(home=app_home, job_id=result.job_id)
                calls = _read_call_count(call_log)

            self.assertEqual(result.invocation_state, "failed")
            self.assertEqual(result.invocation_reason, expected_reason)
            self.assertIsNone(result.response_envelope)
            self.assertEqual(calls, expected_model_calls)
            self.assertEqual(inspection.inspection_state, "failed")
            self.assertEqual(inspection.inspection_reason, expected_reason)
            self.assertIsNotNone(inspection.failure_closure_event_id)
            self.assertEqual(inspection.errors, ())

    def test_retained_agent_context_is_revoked_without_late_host_work(self) -> None:
        from branespace.app.services.agent_runs.core import (
            AgentRunContextUnavailable,
            inspect_agent_run,
        )

        sink = types.ModuleType("agent_context_sink")
        sink.retained_context = None
        sys.modules[sink.__name__] = sink
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir)
                call_log = root / "retained-model-calls.log"
                app_home, source_root = _prepare_agent_probe_deployment(
                    root,
                    behavior="retain_context",
                    model_call_log=call_log,
                )
                result = _invoke_agent_probe(app_home, source_root)
                assert result.job_id is not None
                before = inspect_agent_run(home=app_home, job_id=result.job_id)
                retained = sink.retained_context
                self.assertIsNotNone(retained)

                with self.assertRaises(AgentRunContextUnavailable):
                    retained.invoke_bound_model_inference(
                        {
                            "schema_version": 1,
                            "input": [{"type": "text", "text": "late call"}],
                            "generation": {},
                            "metadata": {},
                        }
                    )

                after = inspect_agent_run(home=app_home, job_id=result.job_id)
                calls = _read_call_count(call_log)
        finally:
            sys.modules.pop(sink.__name__, None)

        self.assertEqual(result.invocation_state, "succeeded")
        self.assertEqual(calls, 1)
        self.assertEqual(before, after)
        self.assertEqual(after.inspection_state, "completed")
        self.assertEqual(after.errors, ())

    def test_revoking_either_exact_authority_denies_before_lifecycle(self) -> None:
        from branespace.app.services.agent_runs.core import revoke_agent_run_authority
        from branespace.app.services.models.inference import (
            revoke_model_inference_authority,
        )
        from branespace.data_layer.sqlite.database.manager import database_path
        from branespace.data_layer.sqlite.runtime.store import read_jobs
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        for revoked_scope in ("caller_agent", "provider_model"):
            with (
                self.subTest(scope=revoked_scope),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir)
                call_log = root / f"{revoked_scope}-model-calls.log"
                app_home, source_root, _, _, _, _, _ = (
                    _prepare_real_agent_run_deployment(
                        root,
                        downstream_behavior="success",
                        downstream_call_log_path=call_log,
                        grant_agent_authority=True,
                    )
                )
                if revoked_scope == "caller_agent":
                    revoked = revoke_agent_run_authority(
                        home=app_home,
                        caller_plugin_id=CALLER_PLUGIN_ID,
                        agent_provider_id=AGENT_PROVIDER_ID,
                        model_provider_id=DOWNSTREAM_PROVIDER_ID,
                        model_id=MODEL_ID,
                        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                        plugin_source_roots=(source_root,),
                    )
                else:
                    revoked = revoke_model_inference_authority(
                        home=app_home,
                        caller_plugin_id=PLUGIN_ID,
                        provider_id=DOWNSTREAM_PROVIDER_ID,
                        model_id=MODEL_ID,
                        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                        plugin_source_roots=(source_root,),
                    )
                result = _invoke_real_agent_run(
                    app_home,
                    source_root,
                    goal=f"revoked {revoked_scope}",
                )
                jobs = read_jobs(database_path(app_home), limit=20)

            self.assertEqual(revoked.status, "revoked")
            self.assertEqual(result.invocation_state, "admission_denied")
            self.assertIsNone(result.job_id)
            self.assertEqual(jobs, ())
            self.assertFalse(call_log.exists())

    def test_relation_write_failure_fails_without_provider_reinvocation(self) -> None:
        from branespace.app.services.agent_runs.core import inspect_agent_run
        from branespace.kernel.domain.agents.agent_run_primitives import (
            AGENT_RUN_MODEL_INFERENCE_RELATION_TYPE,
        )
        from branespace.kernel.services.branes.service import BraneRegistryService

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "relation-failure-model-calls.log"
            app_home, source_root, _, _, _, _, _ = _prepare_real_agent_run_deployment(
                root,
                downstream_behavior="success",
                downstream_call_log_path=call_log,
                grant_agent_authority=True,
            )
            original = BraneRegistryService.create_relation_in_current_transaction

            def reject_agent_relation(service, **kwargs):
                if kwargs["relation_type"] == AGENT_RUN_MODEL_INFERENCE_RELATION_TYPE:
                    raise RuntimeError("fault-injected relation failure")
                return original(service, **kwargs)

            with patch.object(
                BraneRegistryService,
                "create_relation_in_current_transaction",
                new=reject_agent_relation,
            ):
                result = _invoke_real_agent_run(
                    app_home,
                    source_root,
                    goal="relation failure",
                )
            assert result.job_id is not None
            inspection = inspect_agent_run(home=app_home, job_id=result.job_id)
            calls = _read_call_count(call_log)

        self.assertEqual(result.invocation_state, "failed")
        self.assertEqual(result.invocation_reason, "agent_terminal_provenance_failed")
        self.assertEqual(calls, 1)
        self.assertEqual(inspection.inspection_state, "failed")
        self.assertIsNone(inspection.relation_id)
        self.assertIsNotNone(inspection.outer_trace_event_id)
        self.assertIsNotNone(inspection.failure_closure_event_id)
        self.assertEqual(inspection.errors, ())

    def test_malformed_child_fact_fails_provenance_without_relation(self) -> None:
        from branespace.app.services.agent_runs.core import (
            commands as agent_run_commands,
        )
        from branespace.app.services.agent_runs.core import inspect_agent_run
        from branespace.data_layer.sqlite.database.manager import (
            connect_database,
            database_path,
        )
        from branespace.data_layer.sqlite.events.store import SQLiteEventStore

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "malformed-child-model-calls.log"
            app_home, source_root, _, _, _, _, _ = _prepare_real_agent_run_deployment(
                root,
                downstream_behavior="success",
                downstream_call_log_path=call_log,
                grant_agent_authority=True,
            )
            original = agent_run_commands.write_success_terminal

            def inject_malformed_child(**kwargs):
                attempt = kwargs["attempt"]
                assert attempt.trace_event is not None
                with closing(connect_database(database_path(app_home))) as connection:
                    SQLiteEventStore(connection).append(
                        event_type=attempt.trace_event.event_type,
                        actor_id="ai.branespace.fixture.forged_actor",
                        source=attempt.trace_event.source,
                        payload=attempt.trace_event.payload,
                    )
                    connection.commit()
                return original(**kwargs)

            with patch.object(
                agent_run_commands,
                "write_success_terminal",
                side_effect=inject_malformed_child,
            ):
                result = _invoke_real_agent_run(
                    app_home,
                    source_root,
                    goal="malformed child",
                )
            assert result.job_id is not None
            inspection = inspect_agent_run(home=app_home, job_id=result.job_id)
            calls = _read_call_count(call_log)

        self.assertEqual(result.invocation_state, "failed")
        self.assertEqual(result.invocation_reason, "bound_model_provenance_invalid")
        self.assertEqual(calls, 1)
        self.assertEqual(inspection.inspection_state, "failed")
        self.assertIsNone(inspection.relation_id)
        self.assertIsNotNone(inspection.failure_closure_event_id)
        self.assertIn(
            "child model trace event count must be exactly 1; found 2.",
            inspection.errors,
        )
        self.assertIn(
            "child model attempt has no canonical trace event.",
            inspection.errors,
        )

    def test_same_plugin_and_composite_model_bindings_are_rejected(self) -> None:
        from branespace.app.services.agent_runs.core import invoke_agent_run
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import (
            database_path,
            initialize_database,
        )
        from branespace.data_layer.sqlite.runtime.store import read_jobs
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            call_log = root / "same-plugin-model-calls.log"
            app_home, source_root, _, _, _, _, _ = _prepare_real_agent_run_deployment(
                root,
                downstream_behavior="success",
                downstream_call_log_path=call_log,
                grant_agent_authority=True,
            )
            same_plugin = invoke_agent_run(
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                request_payload=_agent_request("same plugin"),
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
            same_plugin_jobs = read_jobs(database_path(app_home), limit=20)

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            _stage_real_agentic_plugin(source_root)
            _write_downstream_fixture(
                source_root,
                behavior="success",
                failure_detail=None,
                call_log_path=None,
            )
            _write_composite_model_fixture(source_root)
            _write_caller_fixture(source_root, requires=["agent.run"])
            app_home = ensure_home(root / ".branespace")
            initialize_database(app_home)
            for plugin_id in (
                DOWNSTREAM_PLUGIN_ID,
                PLUGIN_ID,
                COMPOSITE_MODEL_PLUGIN_ID,
                CALLER_PLUGIN_ID,
            ):
                _install_enable_activate(app_home, source_root, plugin_id)
            composite = invoke_agent_run(
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                request_payload=_agent_request("composite model"),
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=COMPOSITE_MODEL_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
            composite_jobs = read_jobs(database_path(app_home), limit=20)

        self.assertEqual(same_plugin.invocation_state, "not_routed")
        self.assertIsNone(same_plugin.job_id)
        self.assertEqual(same_plugin_jobs, ())
        self.assertFalse(call_log.exists())
        self.assertEqual(composite.invocation_state, "not_routed")
        self.assertIsNone(composite.job_id)
        self.assertEqual(composite_jobs, ())


def _prepare_agent_probe_deployment(
    root: Path,
    *,
    behavior: str,
    model_call_log: Path,
) -> tuple[Path, Path]:
    from branespace.app.services.agent_runs.core import grant_agent_run_authority
    from branespace.app.services.models.inference import (
        grant_model_inference_authority,
    )
    from branespace.bootstrap.home.paths import ensure_home
    from branespace.data_layer.sqlite.database.manager import initialize_database
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_root = root / "plugins"
    _write_downstream_fixture(
        source_root,
        behavior="success",
        failure_detail=None,
        call_log_path=model_call_log,
    )
    _write_agent_probe_fixture(source_root, behavior=behavior)
    _write_caller_fixture(source_root, requires=["agent.run"])
    app_home = ensure_home(root / ".branespace")
    initialize_database(app_home)
    for plugin_id in (DOWNSTREAM_PLUGIN_ID, AGENT_PROBE_PLUGIN_ID, CALLER_PLUGIN_ID):
        _install_enable_activate(app_home, source_root, plugin_id)
    grant_model_inference_authority(
        home=app_home,
        caller_plugin_id=AGENT_PROBE_PLUGIN_ID,
        provider_id=DOWNSTREAM_PROVIDER_ID,
        model_id=MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
    )
    grant_agent_run_authority(
        home=app_home,
        caller_plugin_id=CALLER_PLUGIN_ID,
        agent_provider_id=AGENT_PROBE_PROVIDER_ID,
        model_provider_id=DOWNSTREAM_PROVIDER_ID,
        model_id=MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
    )
    return app_home, source_root


def _invoke_agent_probe(app_home: Path, source_root: Path):
    from branespace.app.services.agent_runs.core import invoke_agent_run
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    return invoke_agent_run(
        home=app_home,
        caller_plugin_id=CALLER_PLUGIN_ID,
        request_payload=_agent_request("probe goal"),
        agent_provider_id=AGENT_PROBE_PROVIDER_ID,
        model_provider_id=DOWNSTREAM_PROVIDER_ID,
        model_id=MODEL_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
        plugin_source_roots=(source_root,),
    )


def _write_agent_probe_fixture(source_root: Path, *, behavior: str) -> None:
    if behavior not in {
        "zero",
        "two",
        "provider_failure",
        "invalid_result",
        "retain_context",
    }:
        raise ValueError(f"unsupported agent probe behavior: {behavior}")
    plugin_dir = source_root / "agent_probe"
    _write_manifest(
        plugin_dir,
        plugin_id=AGENT_PROBE_PLUGIN_ID,
        entrypoint="agent_probe_runtime:register",
        provides=[{"name": "agent.run", "risk_class": "high"}],
        requires=["model.infer"],
    )
    lines = (
        "from __future__ import annotations",
        "",
        f"BEHAVIOR = {behavior!r}",
        "",
        "def handle(request, context):",
        "    if BEHAVIOR == 'zero':",
        "        return {'schema_version': 1, 'output': [",
        "            {'type': 'text', 'text': 'zero attempt result'},",
        "        ]}",
        "    if BEHAVIOR == 'provider_failure':",
        "        raise RuntimeError('private agent provider detail')",
        "    narrowed = {",
        "        'schema_version': 1,",
        "        'input': request.payload['goal'],",
        "        'generation': {},",
        "        'metadata': {},",
        "    }",
        "    if BEHAVIOR == 'retain_context':",
        "        import agent_context_sink",
        "        agent_context_sink.retained_context = context",
        "    delegated = context.invoke_bound_model_inference(narrowed)",
        "    if BEHAVIOR == 'two':",
        "        context.invoke_bound_model_inference(narrowed)",
        "    if getattr(delegated, 'invocation_state', None) != 'succeeded':",
        "        raise RuntimeError('bound model inference failed')",
        "    if BEHAVIOR == 'invalid_result':",
        "        return {'schema_version': 1, 'output': [], 'forged_id': 'forged'}",
        "    return {",
        "        'schema_version': 1,",
        "        'output': delegated.response_envelope.data['output'],",
        "    }",
        "",
        "def register(registration):",
        "    registration.provide_capability(",
        f"        provider_id={AGENT_PROBE_PROVIDER_ID!r},",
        "        capability_name='agent.run',",
        "        risk_class='high',",
        "        handler=handle,",
        "    )",
        "    registration.declare_agent_run_model_requirement(",
        f"        provider_id={AGENT_PROBE_PROVIDER_ID!r},",
        "        execution_profile='agent.run.single_move.model_only.v1',",
        "    )",
        "",
    )
    (plugin_dir / "agent_probe_runtime.py").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def _write_composite_model_fixture(source_root: Path) -> None:
    plugin_dir = source_root / "composite_model"
    _write_manifest(
        plugin_dir,
        plugin_id=COMPOSITE_MODEL_PLUGIN_ID,
        entrypoint="composite_model_runtime:register",
        provides=[{"name": "model.infer", "risk_class": "high"}],
        requires=["model.infer"],
    )
    lines = (
        "def handle(request, context):",
        "    return context.invoke_bound_model_inference(request.payload)",
        "",
        "def register(registration):",
        "    registration.provide_capability(",
        f"        provider_id={COMPOSITE_MODEL_PROVIDER_ID!r},",
        "        capability_name='model.infer',",
        "        risk_class='high',",
        "        handler=handle,",
        "    )",
        "    registration.declare_model_inference_authority(",
        f"        provider_id={COMPOSITE_MODEL_PROVIDER_ID!r},",
        "        provider_class='composite_model',",
        "        data_egress_class='delegated',",
        "        connection_type_id=None,",
        "    )",
        "    registration.declare_model_inference_downstream_requirement(",
        f"        provider_id={COMPOSITE_MODEL_PROVIDER_ID!r},",
        "        execution_profile='model.infer.composite.single_hop.v1',",
        "    )",
        "",
    )
    (plugin_dir / "composite_model_runtime.py").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def _agent_request(text: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "goal": [{"type": "text", "text": text}],
        "metadata": {},
    }


def _read_call_count(path: Path) -> int:
    if not path.exists():
        return 0
    return len(path.read_text(encoding="utf-8").splitlines())


if __name__ == "__main__":
    unittest.main()
