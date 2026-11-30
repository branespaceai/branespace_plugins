from __future__ import annotations

import ast
import inspect
import json
import shutil
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from tests.test_agentic_engine_plugin import (
    AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
    COMPACTION_CONTRACT_REQUIREMENT,
    MODEL_INFER_FUNCTION_TOOL_CONTRACT_REFERENCES,
    import_branespace_host,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures" / "deployment_plugin"
PLUGIN_ID = "ai.branespace.core.agentic_engine"
PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
AGENT_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
DOWNSTREAM_PLUGIN_ID = "ai.branespace.fixture.bound_downstream"
DOWNSTREAM_PROVIDER_ID = "ai.branespace.fixture.bound_downstream.default"
CALLER_PLUGIN_ID = "ai.branespace.fixture.agentic_caller"
MODEL_ID = "deterministic.echo"
MODEL_INFER = "model.infer"
EXECUTION_PROFILE = "model.infer.composite.single_hop.v1"
AGENT_EXECUTION_PROFILE = "agent.run.single_move.model_only.v1"
FIXTURE_BINDING_DIGEST = "sha256:89d54013ee763196688e292019a5f2f36f43f59269ee7c82f36a451f1f8c703f"


class DeploymentShapedCompositeFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_fixture_handlers_use_context_once_without_retention_or_routing_inputs(
        self,
    ) -> None:
        manifest = json.loads((FIXTURE_ROOT / "plugin.json").read_text(encoding="utf-8"))
        runtime_path = FIXTURE_ROOT / "fixture_runtime.py"
        runtime_source = runtime_path.read_text(encoding="utf-8")
        module = ast.parse(runtime_source)
        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle"
        )
        agent_handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle_agent_run"
        )

        self.assertEqual(manifest["id"], PLUGIN_ID)
        self.assertEqual(manifest["entrypoints"], {"python": "fixture_runtime:register"})
        self.assertEqual(
            manifest["capabilities"],
            {
                "provides": [
                    {"name": MODEL_INFER, "risk_class": "high"},
                    {"name": "agent.run", "risk_class": "high"},
                ],
                "requires": [MODEL_INFER],
            },
        )
        self.assertEqual([argument.arg for argument in handler.args.args], ["request", "context"])

        context_names = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Name) and node.id == "context"
        ]
        bound_calls = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]
        self.assertEqual(len(context_names), 1)
        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(bound_calls[0].keywords, [])
        self.assertNotIn("branespace.app.services", runtime_source)

        handler_source = ast.get_source_segment(runtime_source, handler)
        assert handler_source is not None
        for forbidden_term in (
            "provider_id",
            "plugin_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden_term, handler_source)

        self.assertEqual(
            [argument.arg for argument in agent_handler.args.args],
            ["request", "context"],
        )
        agent_context_names = [
            node
            for node in ast.walk(agent_handler)
            if isinstance(node, ast.Name) and node.id == "context"
        ]
        agent_bound_calls = [
            node
            for node in ast.walk(agent_handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "context"
            and node.func.attr == "invoke_bound_model_inference"
        ]
        self.assertEqual(len(agent_context_names), 1)
        self.assertEqual(len(agent_bound_calls), 1)
        self.assertEqual(len(agent_bound_calls[0].args), 1)
        self.assertEqual(agent_bound_calls[0].keywords, [])
        agent_handler_source = ast.get_source_segment(runtime_source, agent_handler)
        assert agent_handler_source is not None
        for forbidden_term in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "operation_binding_context",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden_term, agent_handler_source)

        production_manifest = json.loads((PROJECT_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(
            production_manifest["entrypoints"],
            {"python": "agentic_engine_runtime.runtime:register"},
        )
        self.assertEqual(
            production_manifest["capabilities"]["provides"],
            [
                {
                    "name": MODEL_INFER,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": "ai.branespace.core.models",
                            "contract_id": "model.infer.v1",
                            "contract_digest": (
                                "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
                            ),
                        },
                    ],
                },
                {
                    "name": "agent.run",
                    "risk_class": "high",
                    "contract_references": [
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
                            "contract_id": (
                                "agent.run.sequential.conversation_tools_trusted_host.v4"
                            ),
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
                },
            ],
        )
        self.assertEqual(
            production_manifest["capabilities"]["contract_requirements"],
            [
                {
                    "name": MODEL_INFER,
                    "accepts": [
                        {
                            "steward_plugin_id": "ai.branespace.core.models",
                            "contract_id": "model.infer.v1",
                            "contract_digest": (
                                "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
                            ),
                        },
                        {
                            "steward_plugin_id": "ai.branespace.core.models",
                            "contract_id": "model.infer.contextual.v1",
                            "contract_digest": (
                                "sha256:40b02e8518d103cf3fd3a879f8c52c6f96093ef61f065347c6bcd4f871df1147"
                            ),
                        },
                        *MODEL_INFER_FUNCTION_TOOL_CONTRACT_REFERENCES,
                    ],
                },
                COMPACTION_CONTRACT_REQUIREMENT,
            ],
        )
        self.assertEqual(
            production_manifest["runtime_artifacts"],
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

    def test_deployed_agent_fixture_runs_one_bound_model_move(self) -> None:
        from branespace.app.services.agents.runs.core import (
            grant_agent_run_authority,
            inspect_agent_run,
            invoke_agent_run,
        )
        from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
        from branespace.app.services.models.inference import (
            grant_model_inference_authority,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _fixture_store(Path(tmpdir)) as (app_home, storage),
        ):
            root = Path(tmpdir)
            call_log = root / "agent-fixture-model-calls.log"
            source_root = _stage_fixture_catalog(
                root,
                downstream_call_log_path=call_log,
            )
            _write_caller_fixture(source_root, requires=["agent.run"])
            for plugin_id in (DOWNSTREAM_PLUGIN_ID, PLUGIN_ID, CALLER_PLUGIN_ID):
                _install_enable_activate(app_home, source_root, plugin_id)

            runtime = load_plugin_runtime_providers(
                storage_provider=storage,
                home=app_home,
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
            grant_agent_run_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
            result = invoke_agent_run(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                request_payload={
                    "schema_version": 1,
                    "goal": [{"type": "text", "text": "fixture agent goal"}],
                    "metadata": {},
                },
                agent_provider_id=AGENT_PROVIDER_ID,
                model_provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
            assert result.job_id is not None
            inspection = inspect_agent_run(
                home=app_home, job_id=result.job_id, storage_provider=storage
            )
            call_lines = call_log.read_text(encoding="utf-8").splitlines()

        agent_handler = next(
            handler
            for handler in runtime.provider_handlers
            if handler.provider_id == AGENT_PROVIDER_ID
        )
        self.assertTrue(agent_handler.accepts_context)
        requirement = next(
            requirement
            for requirement in runtime.agent_run_model_requirements
            if requirement.provider_id == AGENT_PROVIDER_ID
        )
        self.assertEqual(requirement.execution_profile, AGENT_EXECUTION_PROFILE)
        self.assertEqual(requirement.accepted_bound_model_callback_attempts, 1)
        self.assertEqual(result.invocation_state, "succeeded")
        assert result.response_envelope is not None
        self.assertEqual(
            result.response_envelope.text_outputs,
            ("deterministic downstream: fixture agent goal",),
        )
        self.assertEqual(call_lines, ["called"])
        self.assertEqual(inspection.inspection_state, "completed")
        self.assertIsNotNone(inspection.relation_id)
        self.assertEqual(inspection.errors, ())

    def test_deployed_fixture_routes_only_to_bound_downstream_and_records_valid_provenance(
        self,
    ) -> None:
        from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
        from branespace.app.services.models.inference import (
            grant_model_inference_authority,
            inspect_model_invocation_delegated_model_inference_links,
            invoke_model_inference_with_trace,
            read_model_invocation_terminal_event_after,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _fixture_store(Path(tmpdir)) as (app_home, storage),
        ):
            root = Path(tmpdir)
            source_root = _stage_fixture_catalog(root)
            for plugin_id in (DOWNSTREAM_PLUGIN_ID, PLUGIN_ID, CALLER_PLUGIN_ID):
                _install_enable_activate(app_home, source_root, plugin_id)

            runtime = load_plugin_runtime_providers(
                storage_provider=storage,
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            primary_handler = next(
                handler
                for handler in runtime.provider_handlers
                if handler.provider_id == PROVIDER_ID
            )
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

            traced = invoke_model_inference_with_trace(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                payload=_model_request("deployment fixture"),
                provider_id=PROVIDER_ID,
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                plugin_source_roots=(source_root,),
            )
            request_envelope = traced.invocation_result.request_envelope
            assert request_envelope is not None
            parent_terminal = read_model_invocation_terminal_event_after(
                storage_provider=storage,
                invocation_id=request_envelope.invocation_id,
                after_sequence=0,
            )
            assert parent_terminal is not None
            provenance = inspect_model_invocation_delegated_model_inference_links(
                storage_provider=storage,
                home=app_home,
                model_invocation_event_id=parent_terminal.event_id,
            )

        self.assertTrue(primary_handler.accepts_context)
        self.assertEqual(traced.invocation_result.invocation_state, "succeeded")
        assert traced.invocation_result.response_envelope is not None
        self.assertEqual(
            traced.invocation_result.response_envelope.data["output"][0]["text"],
            "agentic fixture: deterministic downstream: deployment fixture",
        )
        self.assertEqual(provenance.relation_count, 1)
        relation = provenance.relations[0]
        self.assertIsNone(relation.relation_error)
        self.assertIsNotNone(relation.delegation_intent_event_id)
        self.assertEqual(relation.parent_model_invocation_event.selected_provider_id, PROVIDER_ID)
        self.assertEqual(relation.child_trace_event.caller_plugin_id, PLUGIN_ID)
        self.assertEqual(relation.child_trace_event.selected_provider_id, DOWNSTREAM_PROVIDER_ID)
        intent = relation.delegation_intent_event
        self.assertTrue(intent.found)
        self.assertIsNone(intent.event_error)
        self.assertEqual(intent.original_caller_plugin_id, CALLER_PLUGIN_ID)
        self.assertEqual(intent.delegator_plugin_id, PLUGIN_ID)
        self.assertEqual(intent.primary_provider_id, PROVIDER_ID)
        self.assertEqual(intent.primary_provider_plugin_id, PLUGIN_ID)
        self.assertEqual(intent.downstream_provider_id, DOWNSTREAM_PROVIDER_ID)
        self.assertEqual(intent.downstream_provider_plugin_id, DOWNSTREAM_PLUGIN_ID)
        self.assertEqual(intent.selected_model_id, MODEL_ID)
        self.assertEqual(intent.execution_profile, EXECUTION_PROFILE)
        self.assertRegex(intent.binding_digest or "", r"^sha256:[0-9a-f]{64}$")
        self.assertFalse(intent.payload_persisted)
        self.assertFalse(intent.response_data_persisted)
        self.assertNotEqual(
            relation.parent_model_invocation_event.invocation_id,
            relation.child_trace_event.invocation_id,
        )
        assert relation.parent_model_invocation_event.sequence is not None
        assert relation.child_trace_event.sequence is not None
        assert relation.delegation_intent_event.sequence is not None
        self.assertLess(
            relation.delegation_intent_event.sequence,
            relation.child_trace_event.sequence,
        )
        self.assertLess(
            relation.child_trace_event.sequence,
            relation.parent_model_invocation_event.sequence,
        )

    def test_deployed_fixture_observes_only_sanitized_downstream_failure(self) -> None:
        from branespace.app.services.models.inference import (
            grant_model_inference_authority,
            invoke_model_inference_with_trace,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        leaked_detail = "private-host-path secret-token-123"
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _fixture_store(Path(tmpdir)) as (app_home, storage),
        ):
            root = Path(tmpdir)
            source_root = _stage_fixture_catalog(
                root,
                downstream_failure_detail=leaked_detail,
            )
            for plugin_id in (DOWNSTREAM_PLUGIN_ID, PLUGIN_ID, CALLER_PLUGIN_ID):
                _install_enable_activate(app_home, source_root, plugin_id)
            for caller_plugin_id, provider_id in (
                (CALLER_PLUGIN_ID, PROVIDER_ID),
                (CALLER_PLUGIN_ID, DOWNSTREAM_PROVIDER_ID),
                (PLUGIN_ID, DOWNSTREAM_PROVIDER_ID),
            ):
                grant_model_inference_authority(
                    storage_provider=storage,
                    home=app_home,
                    caller_plugin_id=caller_plugin_id,
                    provider_id=provider_id,
                    model_id=MODEL_ID,
                    command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                    plugin_source_roots=(source_root,),
                )

            traced = invoke_model_inference_with_trace(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=CALLER_PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                payload=_model_request("sanitized failure"),
                provider_id=PROVIDER_ID,
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                plugin_source_roots=(source_root,),
            )

        self.assertEqual(traced.invocation_result.invocation_state, "provider_failed")
        self.assertIsNone(traced.invocation_result.response_envelope)
        rendered = repr(traced.invocation_result)
        self.assertNotIn(leaked_detail, rendered)
        self.assertNotIn("secret-token-123", rendered)

    def test_deployed_fixture_reports_downstream_authority_denial_without_invocation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            downstream_call_log = root / "downstream-calls.log"
            app_home, source_root = _prepare_fixture_deployment(
                root,
                grant_downstream_authority=False,
                downstream_call_log_path=downstream_call_log,
            )
            traced, provenance = _invoke_fixture_and_inspect(
                app_home,
                source_root,
                text="authority denied",
            )
            self.assertFalse(downstream_call_log.exists())

        self.assertEqual(traced.invocation_result.invocation_state, "provider_failed")
        self.assertIsNone(traced.invocation_result.response_envelope)
        self.assertEqual(provenance.relation_count, 1)
        relation = provenance.relations[0]
        self.assertIsNone(relation.relation_error)
        self.assertEqual(relation.child_trace_event.invocation_state, "admission_denied")
        self.assertEqual(relation.child_trace_event.selected_provider_id, DOWNSTREAM_PROVIDER_ID)

    def test_deployed_fixture_reports_invalid_downstream_response_without_details(
        self,
    ) -> None:
        leaked_detail = "invalid-response-secret-token-123"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            app_home, source_root = _prepare_fixture_deployment(
                root,
                downstream_behavior="invalid_response",
                downstream_failure_detail=leaked_detail,
            )
            traced, provenance = _invoke_fixture_and_inspect(
                app_home,
                source_root,
                text="invalid response",
            )

        self.assertEqual(traced.invocation_result.invocation_state, "provider_failed")
        self.assertIsNone(traced.invocation_result.response_envelope)
        rendered = repr(traced.invocation_result)
        self.assertNotIn(leaked_detail, rendered)
        self.assertNotIn("secret-token-123", rendered)
        self.assertEqual(provenance.relation_count, 1)
        self.assertIsNone(provenance.relations[0].relation_error)
        self.assertEqual(
            provenance.relations[0].child_trace_event.invocation_state,
            "response_invalid",
        )

    def test_deployment_loaded_retention_probe_is_revoked_after_handler_completion(
        self,
    ) -> None:
        from branespace.app.services.extensions.runtime import load_plugin_runtime_providers
        from branespace.app.services.governance.capabilities.invocation_envelopes.dtos import (
            CapabilityInvocationEnvelopePreparationResult,
        )
        from branespace.app.services.governance.capabilities.invocations.queries import (
            invoke_provider_handler,
        )
        from branespace.app.services.governance.connection_context import (
            RuntimeConnectionResolutionError,
        )
        from branespace.kernel.domain.capabilities.capability_invocations import (
            CapabilityInvocationRequestEnvelope,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        callback_payloads: list[object] = []

        def invoke_bound(payload: object) -> object:
            callback_payloads.append(payload)
            return SimpleNamespace(response_envelope=None)

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            app_home, source_root = _prepare_fixture_deployment(
                root,
                primary_probe="retain_context",
            )
            runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            handler_ref = next(
                handler
                for handler in runtime.provider_handlers
                if handler.provider_id == PROVIDER_ID
            )
            request_envelope = CapabilityInvocationRequestEnvelope(
                invocation_id="external-retention-probe",
                command_name="external retention probe",
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                caller_plugin_id=CALLER_PLUGIN_ID,
                capability_name=MODEL_INFER,
                requested_provider_id=PROVIDER_ID,
                selected_provider_id=PROVIDER_ID,
                selected_provider_plugin_id=PLUGIN_ID,
                selected_capability_name=MODEL_INFER,
                selected_risk_class="high",
                payload=_model_request("retention probe"),
            )
            preparation = CapabilityInvocationEnvelopePreparationResult(
                app_home=app_home,
                command_name=request_envelope.command_name,
                command_origin=request_envelope.command_origin,
                command_allowed=True,
                command_reason="external fixture admitted",
                caller_plugin_id=request_envelope.caller_plugin_id,
                capability_name=request_envelope.capability_name,
                requested_provider_id=request_envelope.requested_provider_id,
                preparation_state="ready",
                preparation_reason="external fixture ready",
                payload_error=None,
                preflight=None,
                request_envelope=request_envelope,
            )
            result = invoke_provider_handler(
                preparation=preparation,
                request_envelope=request_envelope,
                handler_ref=handler_ref,
                plugin_source_roots=(source_root,),
                vault=None,
                operation_binding_context=_ready_binding_context(),
                bound_model_inference_invoker=invoke_bound,
            )
            fixture_handler = inspect.unwrap(handler_ref.handler)
            retained_context = fixture_handler.__globals__["RETAINED_CONTEXT"]

            self.assertEqual(result.invocation_state, "succeeded")
            self.assertEqual(callback_payloads, [_model_request("retention probe")])
            with self.assertRaises(RuntimeConnectionResolutionError):
                retained_context.invoke_bound_model_inference(
                    _model_request("late retention probe")
                )
            self.assertEqual(callback_payloads, [_model_request("retention probe")])

    def test_deployed_override_probe_is_rejected_before_downstream_invocation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            downstream_call_log = root / "downstream-calls.log"
            app_home, source_root = _prepare_fixture_deployment(
                root,
                primary_probe="provider_override",
                downstream_call_log_path=downstream_call_log,
            )
            traced, provenance = _invoke_fixture_and_inspect(
                app_home,
                source_root,
                text="override probe",
            )
            self.assertFalse(downstream_call_log.exists())

        self.assertEqual(traced.invocation_result.invocation_state, "provider_failed")
        self.assertEqual(provenance.relation_count, 0)


def _stage_fixture_catalog(
    root: Path,
    *,
    downstream_behavior: str | None = None,
    downstream_failure_detail: str | None = None,
    downstream_call_log_path: Path | None = None,
    primary_probe: str | None = None,
) -> Path:
    source_root = root / "plugins"
    agentic_plugin_dir = source_root / "agentic_engine"
    shutil.copytree(FIXTURE_ROOT, agentic_plugin_dir)
    if primary_probe is not None:
        _write_primary_probe_runtime(agentic_plugin_dir, primary_probe)
    if downstream_behavior is None:
        downstream_behavior = (
            "provider_failure" if downstream_failure_detail is not None else "success"
        )
    _write_downstream_fixture(
        source_root,
        behavior=downstream_behavior,
        failure_detail=downstream_failure_detail,
        call_log_path=downstream_call_log_path,
    )
    _write_caller_fixture(source_root)
    return source_root


def _write_downstream_fixture(
    source_root: Path,
    *,
    behavior: str,
    failure_detail: str | None,
    call_log_path: Path | None,
) -> None:
    plugin_dir = source_root / "bound_downstream"
    _write_manifest(
        plugin_dir,
        plugin_id=DOWNSTREAM_PLUGIN_ID,
        entrypoint="downstream_runtime:register",
        provides=[{"name": MODEL_INFER, "risk_class": "high"}],
        requires=[],
    )
    call_log_lines: tuple[str, ...] = ()
    if call_log_path is not None:
        call_log_lines = (
            f"    with open({str(call_log_path)!r}, 'a', encoding='utf-8') as call_log:",
            "        call_log.write('called\\n')",
        )
    if behavior == "success":
        behavior_lines = (
            "    text = ' '.join(block['text'] for block in request.payload['input'])",
            "    return {",
            "        'schema_version': 1,",
            "        'output': [",
            "            {'type': 'text', 'text': f'deterministic downstream: {text}'}",
            "        ],",
            "        'stop_reason': 'complete',",
            "    }",
        )
    elif behavior == "provider_failure":
        detail = failure_detail or "downstream provider fixture failed"
        behavior_lines = (f"    raise RuntimeError({detail!r})",)
    elif behavior == "invalid_response":
        detail = failure_detail or "invalid downstream response"
        behavior_lines = (
            "    return {",
            "        'schema_version': 1,",
            "        'output': [{'type': 'text', 'text': 'invalid'}],",
            f"        'unsupported_detail': {detail!r},",
            "    }",
        )
    else:
        raise ValueError(f"unsupported downstream behavior: {behavior}")
    runtime_lines = (
        "from __future__ import annotations",
        "",
        "",
        "def handle(request):",
        *call_log_lines,
        *behavior_lines,
        "",
        "",
        "def register(context):",
        "    context.provide_capability(",
        f"        provider_id={DOWNSTREAM_PROVIDER_ID!r},",
        f"        capability_name={MODEL_INFER!r},",
        "        risk_class='high',",
        "        handler=handle,",
        "    )",
        "    context.declare_model_inference_authority(",
        f"        provider_id={DOWNSTREAM_PROVIDER_ID!r},",
        "        provider_class='deterministic_test',",
        "        data_egress_class='none',",
        "    )",
        "",
    )
    (plugin_dir / "downstream_runtime.py").write_text(
        "\n".join(runtime_lines),
        encoding="utf-8",
    )


def _write_primary_probe_runtime(plugin_dir: Path, probe: str) -> None:
    if probe == "retain_context":
        handler_lines = (
            "RETAINED_CONTEXT = None",
            "",
            "",
            "def handle(request, context):",
            "    global RETAINED_CONTEXT",
            "    RETAINED_CONTEXT = context",
            "    context.invoke_bound_model_inference(request.payload)",
            "    return {",
            "        'schema_version': 1,",
            "        'output': [{'type': 'text', 'text': 'retention probe complete'}],",
            "        'stop_reason': 'complete',",
            "    }",
        )
    elif probe == "provider_override":
        handler_lines = (
            "def handle(request, context):",
            "    context.invoke_bound_model_inference(",
            "        request.payload,",
            "        provider_id='ai.branespace.fixture.unbound_override',",
            "    )",
            "    return {",
            "        'schema_version': 1,",
            "        'output': [{'type': 'text', 'text': 'unexpected override'}],",
            "        'stop_reason': 'complete',",
            "    }",
        )
    else:
        raise ValueError(f"unsupported primary probe: {probe}")
    runtime_lines = (
        "from __future__ import annotations",
        "",
        *handler_lines,
        "",
        "",
        "def register(registration):",
        "    registration.provide_capability(",
        f"        provider_id={PROVIDER_ID!r},",
        f"        capability_name={MODEL_INFER!r},",
        "        risk_class='high',",
        "        handler=handle,",
        "    )",
        "    registration.declare_model_inference_authority(",
        f"        provider_id={PROVIDER_ID!r},",
        "        provider_class='composite_model',",
        "        data_egress_class='delegated',",
        "        connection_type_id=None,",
        "    )",
        "    registration.declare_model_inference_downstream_requirement(",
        f"        provider_id={PROVIDER_ID!r},",
        f"        execution_profile={EXECUTION_PROFILE!r},",
        "    )",
        "",
    )
    (plugin_dir / "fixture_runtime.py").write_text(
        "\n".join(runtime_lines),
        encoding="utf-8",
    )


@contextmanager
def _fixture_store(root: Path):
    from branespace.app.runtime.storage.selection import (
        conversation_storage_scope,
        initialize_selected_core,
    )
    from branespace.bootstrap.home.paths import ensure_home

    home = ensure_home(root / ".branespace")
    initialize_selected_core(home, engine="sqlite")
    with conversation_storage_scope(home) as storage:
        yield home, storage


def _prepare_fixture_deployment(
    root: Path,
    *,
    downstream_behavior: str = "success",
    downstream_failure_detail: str | None = None,
    downstream_call_log_path: Path | None = None,
    primary_probe: str | None = None,
    grant_downstream_authority: bool = True,
) -> tuple[Path, Path]:
    from branespace.app.services.models.inference import (
        grant_model_inference_authority,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_root = _stage_fixture_catalog(
        root,
        downstream_behavior=downstream_behavior,
        downstream_failure_detail=downstream_failure_detail,
        downstream_call_log_path=downstream_call_log_path,
        primary_probe=primary_probe,
    )
    with _fixture_store(root) as (app_home, storage):
        for plugin_id in (DOWNSTREAM_PLUGIN_ID, PLUGIN_ID, CALLER_PLUGIN_ID):
            _install_enable_activate(app_home, source_root, plugin_id)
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
            caller_plugin_id=CALLER_PLUGIN_ID,
            provider_id=DOWNSTREAM_PROVIDER_ID,
            model_id=MODEL_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            plugin_source_roots=(source_root,),
        )
        if grant_downstream_authority:
            grant_model_inference_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=PLUGIN_ID,
                provider_id=DOWNSTREAM_PROVIDER_ID,
                model_id=MODEL_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
    return app_home, source_root


def _invoke_fixture_and_inspect(
    app_home: Path,
    source_root: Path,
    *,
    text: str,
) -> tuple[object, object]:
    from branespace.app.runtime.storage.selection import conversation_storage_scope
    from branespace.app.services.models.inference import (
        inspect_model_invocation_delegated_model_inference_links,
        invoke_model_inference_with_trace,
        read_model_invocation_terminal_event_after,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    with conversation_storage_scope(app_home) as storage:
        traced = invoke_model_inference_with_trace(
            storage_provider=storage,
            home=app_home,
            caller_plugin_id=CALLER_PLUGIN_ID,
            command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            payload=_model_request(text),
            provider_id=PROVIDER_ID,
            downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
            plugin_source_roots=(source_root,),
        )
        request_envelope = traced.invocation_result.request_envelope
        assert request_envelope is not None
        parent_terminal = read_model_invocation_terminal_event_after(
            storage_provider=storage,
            invocation_id=request_envelope.invocation_id,
            after_sequence=0,
        )
        assert parent_terminal is not None
        provenance = inspect_model_invocation_delegated_model_inference_links(
            storage_provider=storage,
            home=app_home,
            model_invocation_event_id=parent_terminal.event_id,
        )
        return traced, provenance


def _ready_binding_context() -> object:
    from branespace.app.services.models.inference import (
        MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
        MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        ModelInferenceProviderBindingContext,
        ModelInferenceProviderBindingContextBinding,
    )

    primary = ModelInferenceProviderBindingContextBinding(
        role=MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        provider_id=PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        capability_name=MODEL_INFER,
        risk_class="high",
    )
    downstream = ModelInferenceProviderBindingContextBinding(
        role=MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
        provider_id=DOWNSTREAM_PROVIDER_ID,
        provider_plugin_id=DOWNSTREAM_PLUGIN_ID,
        capability_name=MODEL_INFER,
        risk_class="high",
    )
    return ModelInferenceProviderBindingContext(
        state="ready",
        downstream_required=True,
        execution_profile=EXECUTION_PROFILE,
        binding_digest=FIXTURE_BINDING_DIGEST,
        primary=primary,
        downstream=downstream,
        bindings=(primary, downstream),
    )


def _write_caller_fixture(
    source_root: Path,
    *,
    requires: list[str] | None = None,
) -> None:
    plugin_dir = source_root / "agentic_caller"
    _write_manifest(
        plugin_dir,
        plugin_id=CALLER_PLUGIN_ID,
        entrypoint="caller_runtime:register",
        provides=[],
        requires=[MODEL_INFER] if requires is None else requires,
    )
    (plugin_dir / "caller_runtime.py").write_text(
        "def register(context):\n    return None\n",
        encoding="utf-8",
    )


def _write_manifest(
    plugin_dir: Path,
    *,
    plugin_id: str,
    entrypoint: str,
    provides: list[dict[str, str]],
    requires: list[str],
) -> None:
    manifest = {
        "id": plugin_id,
        "name": plugin_id.rsplit(".", 1)[-1].replace("_", " ").title(),
        "version": "0.1.0",
        "type": "feature",
        "entrypoints": {"python": entrypoint},
        "capabilities": {"provides": provides, "requires": requires},
        "brane_types": [],
        "relation_types": [],
        "event_types": [],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {},
    }
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )


def _install_enable_activate(app_home: Path, source_root: Path, plugin_id: str) -> None:
    from branespace.app.services.extensions.management.lifecycle.commands import (
        activate_plugin,
        enable_plugin,
        install_plugin,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    install_plugin(
        home=app_home,
        plugin_id=plugin_id,
        plugin_source_roots=(source_root,),
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    enable_plugin(
        plugin_source_roots=(source_root,),
        home=app_home,
        plugin_id=plugin_id,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    activation = activate_plugin(
        home=app_home,
        plugin_id=plugin_id,
        plugin_source_roots=(source_root,),
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    if not activation.activated:
        raise AssertionError(
            f"fixture activation failed for {plugin_id}: "
            f"{activation.failure_code}: {activation.failure_detail}"
        )


def _model_request(text: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": text}],
        "generation": {},
        "model": {"requested_model_id": MODEL_ID},
        "metadata": {},
    }


if __name__ == "__main__":
    unittest.main()
