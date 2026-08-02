from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_BASELINE_PATH = PROJECT_ROOT / "acceptance" / "adr123-core-baseline.json"
PLUGIN_ID = "ai.branespace.core.agentic_engine"
PLUGIN_NAME = "Core Agentic Engine"
PLUGIN_VERSION = "0.3.0"
PLUGIN_DIRNAME = "agentic_engine"
MODEL_INFER_CAPABILITY = "model.infer"
MODEL_INFER_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.models",
    "contract_id": "model.infer.v1",
    "contract_digest": (
        "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
    ),
}
MODEL_INFER_CONTRACT_REQUIREMENT = {
    "name": MODEL_INFER_CAPABILITY,
    "accepts": [MODEL_INFER_CONTRACT_REFERENCE],
}
MODEL_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.models"
AGENT_RUN_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.agent_runtime",
    "contract_id": "agent.run.sequential.trusted_host.v1",
    "contract_digest": (
        "sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"
    ),
}
AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.agent_runtime"
AGENT_RUN_CAPABILITY = "agent.run"
AGENT_RUN_PROVIDER_ID = f"{PLUGIN_ID}.agent_run"
MEMORY_AWARE_AGENT_RUN_PROVIDER_ID = f"{AGENT_RUN_PROVIDER_ID}.memory_aware"
SEQUENTIAL_AGENT_RUN_PROVIDER_ID = f"{AGENT_RUN_PROVIDER_ID}.sequential_trusted_host"
AGENT_RUN_EXECUTION_PROFILE = "agent.run.single_move.model_only.v1"
MEMORY_AWARE_AGENT_RUN_EXECUTION_PROFILE = "agent.run.single_move.memory_aware.v1"
SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE = "agent.run.sequential.trusted_host.v1"
MEMORY_AWARE_AGENT_RUN_REQUIREMENT_DIGEST = (
    "sha256:76aeb106be46b8d0b41445aaedc3e5b4f33f867bd5747a6d9bfa6ba0686c588e"
)
DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"


def load_root_manifest() -> dict[str, Any]:
    return json.loads((PROJECT_ROOT / "plugin.json").read_text(encoding="utf-8"))


def load_core_baseline() -> dict[str, str]:
    return json.loads(CORE_BASELINE_PATH.read_text(encoding="utf-8"))


def branespace_repo() -> Path:
    return Path(os.environ.get("BRANESPACE_REPO", DEFAULT_BRANESPACE_REPO)).resolve()


def import_branespace_host() -> None:
    repo = branespace_repo()
    if not (repo / "branespace").is_dir():
        raise AssertionError(
            f"BRANESPACE_REPO does not point at a branespace checkout: {repo}"
        )
    repo_text = str(repo)
    if repo_text not in sys.path:
        sys.path.insert(0, repo_text)


def stage_plugin(source_root: Path) -> Path:
    for steward_dirname in ("core.models", "core.agent_runtime"):
        shutil.copytree(
            branespace_repo() / "plugins" / steward_dirname,
            source_root / steward_dirname,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    plugin_dir = source_root / PLUGIN_DIRNAME
    plugin_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROJECT_ROOT / "plugin.json", plugin_dir / "plugin.json")
    shutil.copytree(
        PROJECT_ROOT / "agentic_engine_runtime",
        plugin_dir / "agentic_engine_runtime",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return plugin_dir


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    from branespace.app.cli.main import main

    stdout = StringIO()
    stderr = StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        exit_code = main(argv)
    return exit_code, stdout.getvalue(), stderr.getvalue()


class AgenticEngineManifestTests(unittest.TestCase):
    def test_root_manifest_registers_composite_and_bounded_agent_providers(
        self,
    ) -> None:
        manifest = load_root_manifest()

        self.assertEqual(manifest["id"], PLUGIN_ID)
        self.assertEqual(manifest["name"], PLUGIN_NAME)
        self.assertEqual(manifest["version"], PLUGIN_VERSION)
        self.assertEqual(manifest["type"], "feature")
        self.assertEqual(
            manifest["entrypoints"],
            {"python": "agentic_engine_runtime.runtime:register"},
        )
        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "agentic_engine_runtime/__init__.py",
                "agentic_engine_runtime/runtime.py",
                "agentic_engine_runtime/sequential.py",
            ],
        )
        self.assertEqual(
            manifest["capabilities"]["provides"],
            [
                {
                    "name": MODEL_INFER_CAPABILITY,
                    "risk_class": "high",
                    "contract_references": [MODEL_INFER_CONTRACT_REFERENCE],
                },
                {
                    "name": AGENT_RUN_CAPABILITY,
                    "risk_class": "high",
                    "contract_references": [AGENT_RUN_CONTRACT_REFERENCE],
                },
            ],
        )
        self.assertEqual(manifest["capabilities"]["requires"], [MODEL_INFER_CAPABILITY])
        self.assertEqual(
            manifest["capabilities"]["contract_requirements"],
            [MODEL_INFER_CONTRACT_REQUIREMENT],
        )
        self.assertEqual(manifest["brane_types"], [])
        self.assertEqual(manifest["relation_types"], [])
        self.assertEqual(manifest["event_types"], [])
        self.assertEqual(manifest["projections"], [])
        self.assertEqual(manifest["streams"], [])
        self.assertEqual(manifest["migrations"], [])
        self.assertEqual(
            manifest["settings_schema"],
            {
                "type": "object",
                "properties": {
                    "max_moves": {"type": "integer", "minimum": 1},
                },
                "required": [],
                "additionalProperties": False,
            },
        )
        self.assertNotIn("connection_types", manifest)
        self.assertNotIn("metadata_facet_schemas", manifest)

    def test_project_contains_only_the_thin_approved_runtime_entrypoint(self) -> None:
        package_root = PROJECT_ROOT / "agentic_engine_runtime"

        self.assertTrue((package_root / "runtime.py").is_file())
        self.assertEqual(
            {path.name for path in package_root.iterdir() if path.is_file()},
            {"__init__.py", "runtime.py", "sequential.py"},
        )
        self.assertFalse(
            (PROJECT_ROOT / "agentic_engine_plugin" / "runtime.py").exists()
        )
        for forbidden_name in ("agentic_provider.py", "inference.py", "loop.py"):
            self.assertFalse((package_root / forbidden_name).exists())

    def test_library_modules_do_not_register_runtime_contributions(self) -> None:
        library_forbidden_terms = (
            "RuntimeRegistrationContext",
            "branespace.app.services",
            "provide_capability(",
            "declare_model_inference_authority(",
            "declare_model_inference_downstream_requirement(",
            "declare_agent_run_model_requirement(",
            "declare_agent_run_memory_aware_requirement(",
            "declare_agent_run_worker_handler(",
            "register_app_lifecycle_hook(",
            "def register(",
        )
        offenders = []

        for path in sorted((PROJECT_ROOT / "agentic_engine_plugin").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            forbidden_terms = (
                ("RuntimeRegistrationContext", "branespace.app.services")
                if path.name == "runtime.py"
                else library_forbidden_terms
            )
            for term in forbidden_terms:
                if term in source:
                    offenders.append(
                        f"{path.relative_to(PROJECT_ROOT)} contains {term}"
                    )

        self.assertEqual(offenders, [])

    def test_docs_record_composite_and_agent_run_acceptance_boundaries(self) -> None:
        docs = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                PROJECT_ROOT / "README.md",
                PROJECT_ROOT
                / "docs"
                / "superpowers"
                / "specs"
                / "2026-07-08-runtime-adapter-seam-design.md",
                PROJECT_ROOT
                / "docs"
                / "superpowers"
                / "specs"
                / "2026-07-09-single-step-agentic-run-feasibility.md",
            )
        )

        required_phrases = (
            "model.infer.primary_provider",
            "model.infer.downstream_provider",
            "context.operation_binding_context",
            "context.invoke_bound_model_inference(payload)",
            "no provider id, plugin id, capability name, or route override",
            'requires: ["model.infer"]',
            "ADR-115",
            "composite_model",
            "delegated",
            "connection_type_id=None",
            "model.infer.composite.single_hop.v1",
            "declare_model_inference_downstream_requirement",
            "loaded runtime",
            "original caller and delegator",
            "Every non-successful child result fails the parent",
            "metadata-only delegation intent",
            "three-participant",
            "shared operation",
            "downstream authority denial",
            "retained-context revocation",
            "provider-override rejection",
            "fresh Python process",
            "private provider discovery",
            "plugin-private downstream provider settings",
            "no Job",
            "ADR-116",
            "ADR-123",
            "agent.run.single_move.model_only.v1",
            "declare_agent_run_model_requirement",
            "agent.run.single_move.memory_aware.v1",
            "declare_agent_run_memory_aware_requirement",
            "agent.run.request.v1",
            "agent.run.provider_result.v1",
            "exact composed",
            "five-participant",
            "content non-persistence",
            "agentic_engine_runtime.runtime:register",
            "adr123-core-baseline.json",
            "clean_including_untracked",
            "zero/two",
            "same-plugin",
            "forbidden-source audit",
            "0.3.0",
            "runtime_artifacts",
            "model.infer.v1",
            "declare_provider_contract",
            "identity facts only",
            "Routing and binding",
            "release replacement",
            "explicit reauthorization",
            "fresh-process provider identity inspection",
            "Memory-aware provider",
            "agent.run.sequential.trusted_host.v1",
            "max_moves",
            "worker-only",
            "computer→model→computer",
            "Public CLI, HTTP, and Web Shell eligibility",
        )
        for phrase in required_phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, docs)

        self.assertNotIn("Core remains frozen at `9d35984`", docs)
        self.assertNotIn("local-runtime authority descriptor", docs)


class AgenticEngineDeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_staged_plugin_is_discovered_from_catalog_root(self) -> None:
        from branespace.app.runtime.plugin_sources import discover_source_plugins
        from branespace.app.services.plugin_management.contract_inspection.queries import (
            list_plugin_contracts,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            source_root = Path(tmpdir) / "plugins"
            plugin_dir = stage_plugin(source_root)

            discovery = discover_source_plugins([source_root])
            records_by_id = {record.manifest.id: record for record in discovery.records}
            contracts = list_plugin_contracts(plugin_source_roots=(source_root,))
            plugin_references = tuple(
                reference
                for reference in contracts.capability_contract_references
                if reference.declaring_plugin_id == PLUGIN_ID
            )

            self.assertEqual(discovery.errors, ())
            self.assertEqual(discovery.conflicts, ())
            self.assertEqual(
                set(records_by_id),
                {
                    MODEL_CONTRACT_STEWARD_PLUGIN_ID,
                    AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID,
                    PLUGIN_ID,
                },
            )
            self.assertEqual(records_by_id[PLUGIN_ID].source_root, str(source_root))
            self.assertEqual(
                records_by_id[PLUGIN_ID].manifest_path,
                str(plugin_dir / "plugin.json"),
            )
            self.assertEqual(
                {
                    (reference.direction, reference.capability_name)
                    for reference in plugin_references
                },
                {
                    ("provides", AGENT_RUN_CAPABILITY),
                    ("provides", MODEL_INFER_CAPABILITY),
                    ("requires", MODEL_INFER_CAPABILITY),
                },
            )
            self.assertTrue(
                all(reference.reference_resolved for reference in plugin_references)
            )
            self.assertTrue(
                all(reference.failure_codes == () for reference in plugin_references)
            )
            self.assertTrue(
                all(
                    reference.declared_contract_digest
                    == reference.available_contract_digest
                    for reference in plugin_references
                )
            )

    def test_install_enable_activate_and_runtime_loading_registers_both_providers(
        self,
    ) -> None:
        from branespace.app.runtime.agent_run_worker import (
            launch_agent_run_sequential_worker,
        )
        from branespace.app.services.plugin_runtime import (
            PluginRuntimeLoadState,
            load_plugin_runtime_providers,
        )
        from branespace.app.services.plugin_management.lifecycle.commands import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import initialize_database
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            stage_plugin(source_root)
            app_home = ensure_home(root / ".branespace")
            initialize_database(app_home)

            installed = install_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            enabled = enable_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            activation = activate_plugin(
                home=app_home,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=(source_root,),
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            runtime = load_plugin_runtime_providers(
                home=app_home,
                plugin_source_roots=(source_root,),
            )
            runtime_result = next(
                result
                for result in runtime.plugin_results
                if result.plugin_id == PLUGIN_ID
            )

            self.assertEqual(installed.plugin_id, PLUGIN_ID)
            self.assertEqual(installed.state, "installed")
            self.assertEqual(enabled.plugin_id, PLUGIN_ID)
            self.assertEqual(enabled.state, "enabled")
            self.assertTrue(activation.activated)
            self.assertIsNone(activation.failure_code)
            self.assertIsNone(activation.failure_detail)
            self.assertEqual(runtime_result.state, PluginRuntimeLoadState.LOADED)
            self.assertEqual(
                runtime.active_capabilities.provided_by_plugin(PLUGIN_ID),
                (AGENT_RUN_CAPABILITY, MODEL_INFER_CAPABILITY),
            )
            plugin_handlers = tuple(
                handler
                for handler in runtime.provider_handlers
                if handler.provider_plugin_id == PLUGIN_ID
            )
            self.assertEqual(len(plugin_handlers), 3)
            self.assertEqual(
                {handler.provider_id for handler in plugin_handlers},
                {
                    f"{PLUGIN_ID}.default",
                    AGENT_RUN_PROVIDER_ID,
                    MEMORY_AWARE_AGENT_RUN_PROVIDER_ID,
                },
            )
            self.assertTrue(all(handler.accepts_context for handler in plugin_handlers))
            self.assertEqual(len(runtime.agent_run_sequential_worker_facets), 1)
            sequential_facet = runtime.agent_run_sequential_worker_facets[0]
            self.assertEqual(
                sequential_facet.provider_id, SEQUENTIAL_AGENT_RUN_PROVIDER_ID
            )
            self.assertEqual(
                sequential_facet.runtime_requirement.execution_profile,
                SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE,
            )
            self.assertEqual(
                sequential_facet.worker_launch_recipe.staged_module_name,
                "agentic_engine_runtime.sequential",
            )
            self.assertEqual(
                sequential_facet.worker_launch_recipe.handler_name, "handle"
            )
            self.assertEqual(len(runtime.model_inference_authorities), 1)
            authority = runtime.model_inference_authorities[0]
            self.assertEqual(authority.provider_id, f"{PLUGIN_ID}.default")
            self.assertEqual(authority.provider_class, "composite_model")
            self.assertEqual(authority.data_egress_class, "delegated")
            self.assertIsNone(authority.connection_type_id)
            self.assertEqual(len(runtime.model_inference_downstream_requirements), 1)
            requirement = runtime.model_inference_downstream_requirements[0]
            self.assertEqual(requirement.provider_id, f"{PLUGIN_ID}.default")
            self.assertEqual(
                requirement.execution_profile,
                "model.infer.composite.single_hop.v1",
            )
            self.assertEqual(len(runtime.agent_run_model_requirements), 1)
            agent_requirement = runtime.agent_run_model_requirements[0]
            self.assertEqual(agent_requirement.provider_id, AGENT_RUN_PROVIDER_ID)
            self.assertEqual(agent_requirement.provider_plugin_id, PLUGIN_ID)
            self.assertEqual(
                agent_requirement.execution_profile,
                AGENT_RUN_EXECUTION_PROFILE,
            )
            self.assertEqual(
                agent_requirement.required_capability, MODEL_INFER_CAPABILITY
            )
            self.assertEqual(
                agent_requirement.accepted_bound_model_callback_attempts, 1
            )
            self.assertEqual(len(runtime.agent_run_memory_aware_requirements), 1)
            memory_requirement = runtime.agent_run_memory_aware_requirements[0]
            self.assertEqual(
                memory_requirement.provider_id,
                MEMORY_AWARE_AGENT_RUN_PROVIDER_ID,
            )
            self.assertEqual(memory_requirement.provider_plugin_id, PLUGIN_ID)
            self.assertEqual(
                memory_requirement.execution_profile,
                MEMORY_AWARE_AGENT_RUN_EXECUTION_PROFILE,
            )
            self.assertEqual(
                memory_requirement.required_model_capability, MODEL_INFER_CAPABILITY
            )
            self.assertEqual(
                memory_requirement.memory_recall_capability, "memory.recall"
            )
            self.assertEqual(
                memory_requirement.memory_observe_capability, "memory.observe"
            )
            self.assertEqual(memory_requirement.memory_recall_minimum_participants, 0)
            self.assertEqual(memory_requirement.memory_recall_maximum_participants, 64)
            self.assertEqual(memory_requirement.memory_observe_minimum_participants, 0)
            self.assertEqual(memory_requirement.memory_observe_maximum_participants, 64)
            self.assertEqual(
                memory_requirement.accepted_base_block_registration_attempts, 1
            )
            self.assertEqual(
                memory_requirement.accepted_bound_recall_callback_attempts, 1
            )
            self.assertEqual(
                memory_requirement.accepted_bound_model_callback_attempts, 1
            )
            self.assertEqual(
                memory_requirement.digest,
                MEMORY_AWARE_AGENT_RUN_REQUIREMENT_DIGEST,
            )
            self.assertEqual(len(runtime.provider_contract_sidecars), 2)
            sidecars = {
                sidecar.provider_id: sidecar
                for sidecar in runtime.provider_contract_sidecars
            }
            sidecar = sidecars[f"{PLUGIN_ID}.default"]
            identity = next(
                item
                for item in runtime.activated_manifest_digests
                if item.plugin_id == PLUGIN_ID
            )
            self.assertEqual(sidecar.provider_id, f"{PLUGIN_ID}.default")
            self.assertEqual(sidecar.provider_plugin_id, PLUGIN_ID)
            self.assertEqual(sidecar.capability_name, MODEL_INFER_CAPABILITY)
            self.assertEqual(
                sidecar.steward_plugin_id,
                MODEL_INFER_CONTRACT_REFERENCE["steward_plugin_id"],
            )
            self.assertEqual(
                sidecar.contract_id,
                MODEL_INFER_CONTRACT_REFERENCE["contract_id"],
            )
            self.assertEqual(
                sidecar.contract_digest,
                MODEL_INFER_CONTRACT_REFERENCE["contract_digest"],
            )
            self.assertEqual(
                sidecar.activated_manifest_digest, identity.manifest_digest
            )
            self.assertEqual(
                sidecar.runtime_artifact_revision,
                identity.runtime_artifact_revision,
            )
            self.assertRegex(
                identity.runtime_artifact_revision or "",
                r"^sha256:[0-9a-f]{64}$",
            )
            self.assertNotEqual(sidecar.provider_id, AGENT_RUN_PROVIDER_ID)
            self.assertNotEqual(sidecar.provider_id, MEMORY_AWARE_AGENT_RUN_PROVIDER_ID)
            sequential_sidecar = sidecars[SEQUENTIAL_AGENT_RUN_PROVIDER_ID]
            self.assertEqual(sequential_sidecar.capability_name, AGENT_RUN_CAPABILITY)
            self.assertEqual(
                sequential_sidecar.steward_plugin_id,
                AGENT_RUN_CONTRACT_REFERENCE["steward_plugin_id"],
            )
            self.assertEqual(
                sequential_sidecar.contract_id,
                AGENT_RUN_CONTRACT_REFERENCE["contract_id"],
            )
            self.assertEqual(
                sequential_sidecar.contract_digest,
                AGENT_RUN_CONTRACT_REFERENCE["contract_digest"],
            )
            self.assertEqual(
                sequential_sidecar.activated_manifest_digest,
                identity.manifest_digest,
            )
            self.assertEqual(
                sequential_sidecar.runtime_artifact_revision,
                identity.runtime_artifact_revision,
            )
            self.assertNotIn("agentic_engine_runtime.sequential", sys.modules)
            worker = launch_agent_run_sequential_worker(
                app_home=app_home,
                recipe=sequential_facet.worker_launch_recipe,
            )
            self.assertTrue(worker.is_ready)
            self.assertEqual(
                worker.provider_identity,
                (SEQUENTIAL_AGENT_RUN_PROVIDER_ID, PLUGIN_ID),
            )
            self.assertNotIn("agentic_engine_runtime.sequential", sys.modules)
            worker.close()
            self.assertEqual(runtime.app_lifecycle_hooks, ())
            self.assertEqual(runtime.app_lifecycle_hook_handlers, ())

    def test_cli_install_enable_and_activate_use_staged_catalog_root(self) -> None:
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.data_layer.sqlite.database.manager import initialize_database

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            stage_plugin(source_root)
            app_home = ensure_home(root / ".branespace")
            initialize_database(app_home)

            install_code, install_stdout, install_stderr = run_cli(
                [
                    "plugins",
                    "install",
                    PLUGIN_ID,
                    "--home",
                    str(app_home),
                    "--plugin-source-root",
                    str(source_root),
                ]
            )
            enable_code, enable_stdout, enable_stderr = run_cli(
                [
                    "plugins",
                    "enable",
                    PLUGIN_ID,
                    "--home",
                    str(app_home),
                ]
            )
            activate_code, activate_stdout, activate_stderr = run_cli(
                [
                    "plugins",
                    "activate",
                    PLUGIN_ID,
                    "--home",
                    str(app_home),
                    "--plugin-source-root",
                    str(source_root),
                ]
            )

            self.assertEqual(install_code, 0)
            self.assertEqual(install_stderr, "")
            self.assertIn(f"Installed plugin: {PLUGIN_ID}\n", install_stdout)
            self.assertIn("state: installed\n", install_stdout)
            self.assertEqual(enable_code, 0)
            self.assertEqual(enable_stderr, "")
            self.assertIn(f"Enabled plugin: {PLUGIN_ID}\n", enable_stdout)
            self.assertIn("state: enabled\n", enable_stdout)
            self.assertEqual(activate_code, 0)
            self.assertEqual(activate_stderr, "")
            self.assertIn(f"Activated plugin: {PLUGIN_ID}\n", activate_stdout)
            self.assertIn("activated: yes\n", activate_stdout)


if __name__ == "__main__":
    unittest.main()
