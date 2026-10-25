from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from tests.core_runtime_mode import prepare_core_import

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AGENTIC_PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
DOWNSTREAM_PROVIDER_ID = "ai.branespace.provider.fake.default"
DOWNSTREAM_PROVIDER_PLUGIN_ID = "ai.branespace.provider.fake"
PLUGIN_ID = "ai.branespace.core.agentic_engine"
EXECUTION_PROFILE = "model.infer.composite.single_hop.v1"
FIXTURE_BINDING_DIGEST = "sha256:89d54013ee763196688e292019a5f2f36f43f59269ee7c82f36a451f1f8c703f"


def import_branespace_host() -> None:
    prepare_core_import()


class AgenticModelInferBindingTests(unittest.TestCase):
    def test_binding_exports_host_model_infer_role_names(self) -> None:
        from agentic_engine_plugin.bindings import (
            MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
            MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        )

        self.assertEqual(MODEL_INFER_PRIMARY_PROVIDER_ROLE, "model.infer.primary_provider")
        self.assertEqual(
            MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
            "model.infer.downstream_provider",
        )

    def test_valid_binding_normalizes_workspace_path(self) -> None:
        from agentic_engine_plugin.bindings import AgenticModelInferBinding

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                downstream_provider_plugin_id=DOWNSTREAM_PROVIDER_PLUGIN_ID,
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )

            self.assertEqual(binding.downstream_provider_id, DOWNSTREAM_PROVIDER_ID)
            self.assertEqual(
                binding.primary_provider_id, "ai.branespace.core.agentic_engine.default"
            )
            self.assertEqual(binding.downstream_provider_plugin_id, DOWNSTREAM_PROVIDER_PLUGIN_ID)
            self.assertEqual(binding.requested_model_id, "deterministic.echo")
            self.assertEqual(binding.workspace, (Path(tmpdir) / "workspace").expanduser())
            self.assertEqual(binding.max_steps, 20)
            self.assertEqual(binding.computer_resource, {})

    def test_blank_downstream_provider_id_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            AgenticModelInferBinding,
            BindingValidationError,
        )

        with self.assertRaisesRegex(BindingValidationError, "downstream_provider_id"):
            AgenticModelInferBinding(
                downstream_provider_id=" ",
                requested_model_id="deterministic.echo",
                workspace=Path("workspace"),
            )

    def test_blank_requested_model_id_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            AgenticModelInferBinding,
            BindingValidationError,
        )

        with self.assertRaisesRegex(BindingValidationError, "requested_model_id"):
            AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                requested_model_id="",
                workspace=Path("workspace"),
            )

    def test_self_recursive_downstream_provider_id_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            AgenticModelInferBinding,
            BindingValidationError,
        )

        with self.assertRaisesRegex(BindingValidationError, "recursive"):
            AgenticModelInferBinding(
                downstream_provider_id=AGENTIC_PROVIDER_ID,
                requested_model_id="deterministic.echo",
                workspace=Path("workspace"),
                primary_provider_id=AGENTIC_PROVIDER_ID,
            )

    def test_missing_workspace_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            AgenticModelInferBinding,
            BindingValidationError,
        )

        with self.assertRaisesRegex(BindingValidationError, "workspace"):
            AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                requested_model_id="deterministic.echo",
                workspace=None,  # type: ignore[arg-type]
            )


class AgenticCompositeProviderFixtureContractTests(unittest.TestCase):
    def test_fixture_contract_is_context_aware_and_declares_downstream_requirement(
        self,
    ) -> None:
        from agentic_engine_plugin.provider_contract import (
            agentic_composite_model_infer_provider_contract,
        )

        contract = agentic_composite_model_infer_provider_contract()

        self.assertTrue(contract.active_runtime_registration)
        self.assertTrue(contract.context_aware)
        self.assertEqual(contract.provider_id, AGENTIC_PROVIDER_ID)
        self.assertEqual(contract.plugin_id, PLUGIN_ID)
        self.assertEqual(contract.capability_name, "model.infer")
        self.assertEqual(contract.provider_class, "composite_model")
        self.assertEqual(contract.data_egress_class, "delegated")
        self.assertIsNone(contract.connection_type_id)
        self.assertEqual(len(contract.downstream_requirements), 1)
        requirement = contract.downstream_requirements[0]
        self.assertEqual(requirement.capability_name, "model.infer")
        self.assertEqual(requirement.primary_provider_id, AGENTIC_PROVIDER_ID)
        self.assertEqual(requirement.role, "model.infer.downstream_provider")
        self.assertEqual(requirement.execution_profile, EXECUTION_PROFILE)

    def test_fixture_contract_records_gate_evidence_and_active_registration(
        self,
    ) -> None:
        from agentic_engine_plugin.provider_contract import (
            agentic_composite_model_infer_provider_contract,
        )

        contract = agentic_composite_model_infer_provider_contract()

        self.assertTrue(contract.active_runtime_registration)
        self.assertEqual(
            contract.verified_host_guarantees,
            (
                "shared_operation_lifetime_revocation",
                "sanitized_callback_failures",
                "host_enforced_single_hop_cardinality",
                "dual_subject_downstream_authority",
                "mandatory_intent_trace_terminal_provenance",
            ),
        )
        self.assertEqual(
            contract.deployment_fixture_proof,
            "tests/fixtures/deployment_plugin",
        )
        self.assertEqual(contract.activation_blockers, ())

    def test_fixture_contract_rejects_self_recursive_downstream_route(self) -> None:
        from agentic_engine_plugin.provider_contract import (
            ProviderContractError,
            assert_bound_downstream_route_targets_non_self_provider,
        )

        with self.assertRaisesRegex(ProviderContractError, "self-recursive"):
            assert_bound_downstream_route_targets_non_self_provider(
                primary_provider_id=AGENTIC_PROVIDER_ID,
                downstream_provider_id=AGENTIC_PROVIDER_ID,
            )

        assert_bound_downstream_route_targets_non_self_provider(
            primary_provider_id=AGENTIC_PROVIDER_ID,
            downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
        )


class AgenticProviderContextBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_provider_context_operation_binding_context_maps_to_agentic_binding(
        self,
    ) -> None:
        from agentic_engine_plugin.bindings import (
            agentic_model_infer_binding_from_provider_context,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = agentic_model_infer_binding_from_provider_context(
                provider_context=SimpleNamespace(
                    operation_binding_context=ready_operation_binding_context()
                ),
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )

            self.assertEqual(binding.primary_provider_id, AGENTIC_PROVIDER_ID)
            self.assertEqual(binding.downstream_provider_id, DOWNSTREAM_PROVIDER_ID)
            self.assertEqual(binding.downstream_provider_plugin_id, DOWNSTREAM_PROVIDER_PLUGIN_ID)
            self.assertEqual(binding.requested_model_id, "deterministic.echo")
            self.assertEqual(binding.workspace, (Path(tmpdir) / "workspace").expanduser())

    def test_missing_operation_binding_context_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            BindingValidationError,
            agentic_model_infer_binding_from_provider_context,
        )

        with self.assertRaisesRegex(BindingValidationError, "operation_binding_context"):
            agentic_model_infer_binding_from_provider_context(
                provider_context=SimpleNamespace(operation_binding_context=None),
                requested_model_id="deterministic.echo",
                workspace=Path("workspace"),
            )

    def test_primary_only_operation_binding_context_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            BindingValidationError,
            agentic_model_infer_binding_from_provider_context,
        )

        with self.assertRaisesRegex(BindingValidationError, "downstream"):
            agentic_model_infer_binding_from_provider_context(
                provider_context=SimpleNamespace(
                    operation_binding_context=primary_only_operation_binding_context()
                ),
                requested_model_id="deterministic.echo",
                workspace=Path("workspace"),
            )

    def test_self_recursive_operation_binding_context_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import (
            BindingValidationError,
            agentic_model_infer_binding_from_provider_context,
        )

        with self.assertRaisesRegex(BindingValidationError, "recursive"):
            agentic_model_infer_binding_from_provider_context(
                provider_context=SimpleNamespace(
                    operation_binding_context=ready_operation_binding_context(
                        downstream_provider_id=AGENTIC_PROVIDER_ID,
                        downstream_provider_plugin_id=PLUGIN_ID,
                    )
                ),
                requested_model_id="deterministic.echo",
                workspace=Path("workspace"),
            )


class AgenticRunInputMappingTests(unittest.TestCase):
    def test_agent_run_handler_uses_public_context_once_without_retention_or_overrides(
        self,
    ) -> None:
        source = (
            Path(__file__).resolve().parents[1] / "agentic_engine_runtime/runtime.py"
        ).read_text(encoding="utf-8")
        module = ast.parse(source)
        handler = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "handle_agent_run"
        )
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

        self.assertEqual(len(bound_calls), 1)
        self.assertEqual(len(bound_calls[0].args), 1)
        self.assertEqual(len(bound_calls[0].keywords), 1)
        self.assertIsNone(bound_calls[0].keywords[0].arg)
        self.assertEqual(len(history_calls), 1)
        self.assertFalse(
            any(
                bound_calls[0] in tuple(ast.walk(node))
                for node in ast.walk(handler)
                if isinstance(node, (ast.For, ast.While))
            )
        )
        handler_source = ast.get_source_segment(source, handler)
        assert handler_source is not None
        for forbidden in (
            "provider_id",
            "plugin_id",
            "requested_model_id",
            "capability_name",
            "route_override",
            "downstream_provider_id",
            "global ",
            "nonlocal ",
        ):
            self.assertNotIn(forbidden, handler_source)

    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_model_infer_text_blocks_map_to_agentic_run_input_goal(self) -> None:
        from agentic_engine_plugin.bindings import AgenticModelInferBinding
        from agentic_engine_plugin.model_infer_adapter import (
            agentic_run_input_from_model_infer_request,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                downstream_provider_plugin_id=DOWNSTREAM_PROVIDER_PLUGIN_ID,
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )
            request_payload = model_infer_request_payload(
                input_text_blocks=("first request", "second request"),
                model_id="deterministic.echo",
            )

            run_input = agentic_run_input_from_model_infer_request(
                request_payload=request_payload,
                binding=binding,
            )

            self.assertEqual(run_input.goal, "first request\n\nsecond request")
            self.assertEqual(run_input.config.workspace, binding.workspace)
            self.assertEqual(run_input.config.model, "deterministic.echo")
            self.assertEqual(run_input.config.max_steps, 20)
            self.assertFalse(run_input.config.computer_resource.allow_network)
            self.assertFalse(run_input.config.computer_resource.dangerously_allow_full_host_access)
            self.assertEqual(run_input.context_items, ())
            self.assertEqual(run_input.memory_items, ())
            self.assertEqual(run_input.inference_tool_capabilities, ())

    def test_requested_model_id_must_match_explicit_binding(self) -> None:
        from agentic_engine_plugin.bindings import AgenticModelInferBinding
        from agentic_engine_plugin.model_infer_adapter import (
            ModelInferAdapterError,
            agentic_run_input_from_model_infer_request,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )
            request_payload = model_infer_request_payload(
                input_text_blocks=("hello",),
                model_id="deterministic.other",
            )

            with self.assertRaisesRegex(ModelInferAdapterError, "requested model id"):
                agentic_run_input_from_model_infer_request(
                    request_payload=request_payload,
                    binding=binding,
                )

    def test_metadata_cannot_carry_downstream_binding(self) -> None:
        from agentic_engine_plugin.bindings import AgenticModelInferBinding
        from agentic_engine_plugin.model_infer_adapter import (
            ModelInferAdapterError,
            agentic_run_input_from_model_infer_request,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )
            request_payload = model_infer_request_payload(
                input_text_blocks=("hello",),
                model_id="deterministic.echo",
            )
            request_payload["metadata"] = {"downstream_provider_id": DOWNSTREAM_PROVIDER_ID}

            with self.assertRaisesRegex(ModelInferAdapterError, "metadata"):
                agentic_run_input_from_model_infer_request(
                    request_payload=request_payload,
                    binding=binding,
                )

    def test_malformed_branespace_request_is_rejected(self) -> None:
        from agentic_engine_plugin.bindings import AgenticModelInferBinding
        from agentic_engine_plugin.model_infer_adapter import (
            ModelInferAdapterError,
            agentic_run_input_from_model_infer_request,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            binding = AgenticModelInferBinding(
                downstream_provider_id=DOWNSTREAM_PROVIDER_ID,
                requested_model_id="deterministic.echo",
                workspace=Path(tmpdir) / "workspace",
            )

            with self.assertRaisesRegex(ModelInferAdapterError, "request input is required"):
                agentic_run_input_from_model_infer_request(
                    request_payload={"schema_version": 1},
                    binding=binding,
                )


def model_infer_request_payload(
    *,
    input_text_blocks: tuple[str, ...],
    model_id: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": text} for text in input_text_blocks],
        "generation": {},
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def ready_operation_binding_context(
    *,
    primary_provider_id: str = AGENTIC_PROVIDER_ID,
    primary_provider_plugin_id: str = PLUGIN_ID,
    downstream_provider_id: str = DOWNSTREAM_PROVIDER_ID,
    downstream_provider_plugin_id: str = DOWNSTREAM_PROVIDER_PLUGIN_ID,
) -> Any:
    from branespace.app.services.models.inference import (
        MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
        MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        ModelInferenceProviderBindingContext,
        ModelInferenceProviderBindingContextBinding,
    )
    from branespace.kernel.domain.models.model_inference import (
        MODEL_INFER_CAPABILITY_NAME,
    )

    primary = ModelInferenceProviderBindingContextBinding(
        role=MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        provider_id=primary_provider_id,
        provider_plugin_id=primary_provider_plugin_id,
        capability_name=MODEL_INFER_CAPABILITY_NAME,
        risk_class="high",
    )
    downstream = ModelInferenceProviderBindingContextBinding(
        role=MODEL_INFER_DOWNSTREAM_PROVIDER_ROLE,
        provider_id=downstream_provider_id,
        provider_plugin_id=downstream_provider_plugin_id,
        capability_name=MODEL_INFER_CAPABILITY_NAME,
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


def primary_only_operation_binding_context() -> Any:
    from branespace.app.services.models.inference import (
        MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        ModelInferenceProviderBindingContext,
        ModelInferenceProviderBindingContextBinding,
    )
    from branespace.kernel.domain.models.model_inference import (
        MODEL_INFER_CAPABILITY_NAME,
    )

    primary = ModelInferenceProviderBindingContextBinding(
        role=MODEL_INFER_PRIMARY_PROVIDER_ROLE,
        provider_id=AGENTIC_PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        capability_name=MODEL_INFER_CAPABILITY_NAME,
        risk_class="high",
    )
    return ModelInferenceProviderBindingContext(
        state="ready",
        downstream_required=False,
        execution_profile=None,
        binding_digest=FIXTURE_BINDING_DIGEST,
        primary=primary,
        downstream=None,
        bindings=(primary,),
    )


def bound_model_inference_context(invoke_bound_model_inference: Any) -> Any:
    return SimpleNamespace(
        operation_binding_context=ready_operation_binding_context(),
        invoke_bound_model_inference=invoke_bound_model_inference,
    )


class BranespaceDownstreamInferenceProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_bound_context_method_is_used_without_provider_id_input(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import InferenceRequest, RunConfig

        payloads: list[dict[str, Any]] = []

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return successful_invocation_result("downstream answer")

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
            )
            turn = provider.infer(
                InferenceRequest(
                    input_items=[{"role": "user", "content": "hello"}],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                )
            )

            self.assertEqual(turn.output_text, "downstream answer")
            self.assertEqual(turn.warnings, [])
            self.assertEqual(payloads[0]["metadata"], {})
            self.assertEqual(payloads[0]["input"], [{"type": "text", "text": "hello"}])
            for forbidden_key in (
                "provider_id",
                "plugin_id",
                "capability_name",
                "route_override",
                "requested_provider_id",
                "downstream_provider_id",
            ):
                self.assertNotIn(forbidden_key, payloads[0])
                self.assertNotIn(forbidden_key, payloads[0]["metadata"])

    def test_missing_bound_context_method_is_rejected_before_invocation(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
            DownstreamProviderError,
        )

        with self.assertRaisesRegex(DownstreamProviderError, "invoke_bound_model_inference"):
            BranespaceDownstreamInferenceProvider(
                provider_context=SimpleNamespace(
                    operation_binding_context=ready_operation_binding_context()
                ),
            )

    def test_missing_operation_binding_context_is_rejected_before_invocation(
        self,
    ) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
            DownstreamProviderError,
        )

        with self.assertRaisesRegex(DownstreamProviderError, "operation_binding_context"):
            BranespaceDownstreamInferenceProvider(
                provider_context=SimpleNamespace(
                    invoke_bound_model_inference=lambda payload: self.fail(
                        f"unexpected invocation: {payload!r}"
                    )
                ),
            )

    def test_primary_only_binding_context_is_rejected_before_invocation(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
            DownstreamProviderError,
        )

        with self.assertRaisesRegex(DownstreamProviderError, "downstream"):
            BranespaceDownstreamInferenceProvider(
                provider_context=SimpleNamespace(
                    operation_binding_context=primary_only_operation_binding_context(),
                    invoke_bound_model_inference=lambda payload: self.fail(
                        f"unexpected invocation: {payload!r}"
                    ),
                ),
            )

    def test_self_recursive_binding_context_is_rejected_before_invocation(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
            DownstreamProviderError,
        )

        with self.assertRaisesRegex(DownstreamProviderError, "recursive"):
            BranespaceDownstreamInferenceProvider(
                provider_context=SimpleNamespace(
                    operation_binding_context=ready_operation_binding_context(
                        downstream_provider_id=AGENTIC_PROVIDER_ID,
                        downstream_provider_plugin_id=PLUGIN_ID,
                    ),
                    invoke_bound_model_inference=lambda payload: self.fail(
                        f"unexpected invocation: {payload!r}"
                    ),
                ),
            )

    def test_scratch_style_input_items_become_branespace_text_blocks(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import InferenceRequest, RunConfig

        payloads: list[dict[str, Any]] = []

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return successful_invocation_result("done")

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
            )
            provider.infer(
                InferenceRequest(
                    input_items=[
                        {
                            "role": "system",
                            "content": [
                                {"type": "input_text", "text": "system context"},
                                {"type": "image", "url": "ignored"},
                            ],
                        },
                        {"role": "user", "content": "user request"},
                    ],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                )
            )

            self.assertEqual(
                payloads[0]["input"],
                [
                    {"type": "text", "text": "system context"},
                    {"type": "text", "text": "user request"},
                ],
            )
            self.assertEqual(
                payloads[0]["model"],
                {"requested_model_id": "deterministic.echo"},
            )

    def test_downstream_failure_becomes_redacted_warning(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import InferenceRequest, RunConfig

        secret_value = "secret-token-123"
        raw_prompt = f"please hide {secret_value}"

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            return SimpleNamespace(
                invocation_state="admission_denied",
                invocation_reason=f"denied for {raw_prompt}",
                response_envelope=None,
                provider_error_reason=f"provider saw {secret_value}",
                response_error=f"bad response for {raw_prompt}",
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
                redacted_values=(secret_value, raw_prompt),
            )
            turn = provider.infer(
                InferenceRequest(
                    input_items=[{"role": "user", "content": raw_prompt}],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                )
            )

            warning_text = "\n".join(turn.warnings)
            self.assertEqual(turn.output_text, "")
            self.assertIn("downstream model inference failed: admission_denied", warning_text)
            self.assertNotIn(secret_value, warning_text)
            self.assertNotIn(raw_prompt, warning_text)

    def test_callback_exception_becomes_generic_warning_without_raw_details(
        self,
    ) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import InferenceRequest, RunConfig

        secret_value = "host-callback-secret"

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            raise RuntimeError(f"host callback failed with {secret_value}: {payload!r}")

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
            )
            turn = provider.infer(
                InferenceRequest(
                    input_items=[{"role": "user", "content": "hello"}],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                )
            )

            self.assertEqual(turn.output_text, "")
            self.assertEqual(
                turn.warnings,
                ["downstream model inference callback failed"],
            )
            self.assertNotIn(secret_value, "\n".join(turn.warnings))

    def test_tool_capabilities_are_not_written_to_branespace_metadata(self) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import (
            InferenceRequest,
            InferenceToolCapability,
            RunConfig,
            ToolCapabilitySource,
        )

        payloads: list[dict[str, Any]] = []

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            payloads.append(payload)
            return successful_invocation_result("ok")

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
            )
            provider.infer(
                InferenceRequest(
                    input_items=[{"role": "user", "content": "hello"}],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                    tool_capabilities=(
                        InferenceToolCapability(
                            name="fixture.search",
                            kind="provider.native",
                            description="fake provider native tool",
                            source=ToolCapabilitySource(provider_id="fixture"),
                        ),
                    ),
                )
            )

            self.assertEqual(payloads[0]["metadata"], {})
            self.assertNotIn("tool_capabilities", payloads[0])

    def test_sanitized_result_surface_does_not_leak_host_preparation_internals(
        self,
    ) -> None:
        from agentic_engine_plugin.downstream import (
            BranespaceDownstreamInferenceProvider,
        )
        from agentic_engine_plugin.engine_contracts import InferenceRequest, RunConfig

        def fake_invoke_bound_model_inference(payload: dict[str, Any]) -> Any:
            result = successful_invocation_result("sanitized answer")
            return SimpleNamespace(
                **vars(result),
                preparation="internal-preflight-secret",
                request_envelope={
                    "payload": payload,
                    "secret": "internal-request-secret",
                },
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            provider = BranespaceDownstreamInferenceProvider(
                provider_context=bound_model_inference_context(fake_invoke_bound_model_inference),
            )
            turn = provider.infer(
                InferenceRequest(
                    input_items=[{"role": "user", "content": "hello"}],
                    config=RunConfig(
                        workspace=Path(tmpdir) / "workspace",
                        model="deterministic.echo",
                    ),
                )
            )

            rendered = "\n".join((turn.output_text, *turn.warnings))
            self.assertEqual(turn.output_text, "sanitized answer")
            self.assertNotIn("internal-preflight-secret", rendered)
            self.assertNotIn("internal-request-secret", rendered)


def successful_invocation_result(text: str) -> Any:
    return SimpleNamespace(
        invocation_state="succeeded",
        invocation_reason="provider handler returned a JSON object.",
        response_envelope=SimpleNamespace(
            data={
                "schema_version": 1,
                "output": [{"type": "text", "text": text}],
                "stop_reason": "complete",
                "usage": {},
                "provider_trace": {
                    "provider_id": DOWNSTREAM_PROVIDER_ID,
                    "provider_plugin_id": DOWNSTREAM_PROVIDER_PLUGIN_ID,
                    "request_schema": "model.infer.request.v1",
                    "response_schema": "model.infer.response.v1",
                },
            }
        ),
        provider_error_reason=None,
        response_error=None,
        trace_state="recorded",
        trace_reason="terminal event recorded",
        trace_event_id="evt_fixture",
        trace_event_sequence=1,
    )


if __name__ == "__main__":
    unittest.main()
