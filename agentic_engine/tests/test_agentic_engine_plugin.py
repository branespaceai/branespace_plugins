from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

from scripts.engine_sources import provider_runtime_files
from tests.core_runtime_mode import (
    core_contract_catalog,
    prepare_core_import,
    source_core_repository,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_BASELINE_PATH = PROJECT_ROOT / "acceptance" / "adr123-core-baseline.json"
PLUGIN_ID = "ai.branespace.core.agentic_engine"
PLUGIN_NAME = "Core Agentic Engine"
PLUGIN_VERSION = "0.3.49"
PLUGIN_DIRNAME = "agentic_engine"
AGENTIC_ENGINE_SETTINGS_SCHEMA = {
    "type": "object",
    "properties": {
        "max_moves": {
            "type": "integer",
            "minimum": 1,
            "title": "Move limit",
            "description": "Optional engine-local limit across model, Memory "
            "and tool operations. Omit to run without a "
            "private Move limit. This setting grants no "
            "permission.",
        },
        "preferred_computer_allowance": {
            "type": "integer",
            "minimum": 1,
            "title": "Preferred computer actions",
            "description": "Optional preferred number of "
            "computer actions. The engine "
            "reports when fewer are "
            "permitted for a run; this "
            "preference does not change "
            "host policy or grant "
            "authority.",
        },
        "planning_guidance": {
            "type": "string",
            "minLength": 1,
            "maxLength": 8192,
            "title": "Planning guidance",
            "description": "Planning preferences for this module's "
            "sequential Agent Runs. Uses the shown "
            "default when unset. Fixed action "
            "grammar, evidence requirements and "
            "authority rules still apply.",
            "default": "Interpret the goal, decompose it into "
            "whatever tasks and subtasks are necessary, "
            "choose only from the exact bound operations "
            "described below, inspect actual results, "
            "revise the plan when needed, and finish only "
            "when the goal has been achieved as far as "
            "the available capabilities and evidence "
            "permit.",
            "x-branespace-ui": "multiline",
        },
        "response_guidance": {
            "type": "string",
            "minLength": 1,
            "maxLength": 8192,
            "title": "Response guidance",
            "description": "Response style for this module's "
            "sequential Agent Runs, including direct "
            "answers and completion review. Uses the "
            "shown default when unset. Fixed action "
            "grammar, evidence requirements and "
            "authority rules still apply.",
            "default": "Concisely state the completed output, "
            "meaningful verification, remaining work, and "
            "uncertainty; omit empty categories and do "
            "not mention this internal protocol.",
            "x-branespace-ui": "multiline",
        },
    },
    "required": [],
    "additionalProperties": False,
}
MODEL_INFER_CAPABILITY = "model.infer"
MODEL_INFER_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.models",
    "contract_id": "model.infer.v1",
    "contract_digest": ("sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"),
}
MODEL_INFER_CONTEXTUAL_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.models",
    "contract_id": "model.infer.contextual.v1",
    "contract_digest": ("sha256:40b02e8518d103cf3fd3a879f8c52c6f96093ef61f065347c6bcd4f871df1147"),
}
MODEL_INFER_FUNCTION_TOOL_CONTRACT_REFERENCES = (
    {
        "steward_plugin_id": "ai.branespace.core.models",
        "contract_id": "model.infer.tools.v1",
        "contract_digest": "sha256:51f863ff7ef23c0546abf6cd3f93819a2f17127be81246a84ad484fe7f1ddda9",
    },
    {
        "steward_plugin_id": "ai.branespace.core.models",
        "contract_id": "model.infer.contextual_tools.v1",
        "contract_digest": "sha256:8499261f12bc32761f27a67db60dc0542bc8bc7c5c2065eb37e10c69016ed6af",
    },
    {
        "steward_plugin_id": "ai.branespace.core.models",
        "contract_id": "model.infer.contextual_tools.v2",
        "contract_digest": "sha256:70aba9ac0a17fec557b4f773d1e3c1ad4e1d9b1ae6b524ae514776131fce6934",
    },
    {
        "steward_plugin_id": "ai.branespace.core.models",
        "contract_id": "model.infer.contextual_tools.v3",
        "contract_digest": "sha256:a01c4d6cb891ce07fa2bf996c912d76832b580a9ffb710b216a865e5a06edc28",
    },
    {
        "steward_plugin_id": "ai.branespace.core.models",
        "contract_id": "model.infer.contextual_tools.v4",
        "contract_digest": "sha256:0ff1e7d108a70a4baff6fdd101a9b414a349a17c2fb835bf3b578f5afc28b185",
    },
)
AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES = (
    {
        "steward_plugin_id": "ai.branespace.core.agent_runtime",
        "contract_id": "agent.run.sequential.conversation_function_tools_trusted_host.v1",
        "contract_digest": "sha256:81b0c6e90edbe69a63e44b3d820a97cf18eae6e99182112fdba76c4d940e0808",
    },
    {
        "steward_plugin_id": "ai.branespace.core.agent_runtime",
        "contract_id": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1",
        "contract_digest": "sha256:487aa5124ea0788e7cdfddb28004660504105dd9e279ec2a08ccc3e4c1726ee5",
    },
    {
        "steward_plugin_id": "ai.branespace.core.agent_runtime",
        "contract_id": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v2",
        "contract_digest": "sha256:395fd434d5c424215d0e9daaae357e3b0ac41998ae9e9d3f6d34084b93c9ad73",
    },
    {
        "steward_plugin_id": "ai.branespace.core.agent_runtime",
        "contract_id": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v3",
        "contract_digest": "sha256:7eac9a53e3374088857ca1dd4617cc1828268f74a060af6020e529ce4fc47961",
    },
    {
        "steward_plugin_id": "ai.branespace.core.agent_runtime",
        "contract_id": "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4",
        "contract_digest": "sha256:fd56dd67b141da6ef5db2d3e92a3de10f1e157f7b029d7cdaca355fc46b100d7",
    },
)
COMPACTION_CONTRACT_REQUIREMENT = {
    "name": "context.compact",
    "accepts": [
        {
            "steward_plugin_id": "ai.branespace.core.context_assembly",
            "contract_id": "context.compact.v1",
            "contract_digest": (
                "sha256:6e9cdd1b8c46704f796891591bde1aeedc5ba589857529098e2af5927b71b2f1"
            ),
        }
    ],
}
MODEL_INFER_CONTRACT_REQUIREMENT = {
    "name": MODEL_INFER_CAPABILITY,
    "accepts": [
        MODEL_INFER_CONTRACT_REFERENCE,
        MODEL_INFER_CONTEXTUAL_CONTRACT_REFERENCE,
        *MODEL_INFER_FUNCTION_TOOL_CONTRACT_REFERENCES,
    ],
}
MODEL_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.models"
AGENT_RUN_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.agent_runtime",
    "contract_id": "agent.run.sequential.trusted_host.v1",
    "contract_digest": ("sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6"),
}
AGENT_RUN_CONTEXTUAL_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.agent_runtime",
    "contract_id": "agent.run.sequential.contextual_trusted_host.v1",
    "contract_digest": ("sha256:b8880b2dc5ca8fd8638157dc7bab088c15cd0f673428f470394b7efb0e92a279"),
}
AGENT_RUN_CONVERSATION_TOOLS_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.agent_runtime",
    "contract_id": "agent.run.sequential.conversation_tools_trusted_host.v4",
    "contract_digest": ("sha256:d96b15136d82933a62cfe00199e876d365210e0ddbef7ceb85844f5a5b483454"),
}
AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_REFERENCE = {
    "steward_plugin_id": "ai.branespace.core.agent_runtime",
    "contract_id": "agent.run.sequential.conversation_contextual_tools_trusted_host.v5",
    "contract_digest": ("sha256:129bdadad499982b74261eb470129c54bba1efc1dc6b3951ea5f8aab32492443"),
}
AGENT_RUN_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.agent_runtime"
AGENT_RUN_CAPABILITY = "agent.run"
AGENT_RUN_PROVIDER_ID = f"{PLUGIN_ID}.agent_run"
MEMORY_AWARE_AGENT_RUN_PROVIDER_ID = f"{AGENT_RUN_PROVIDER_ID}.memory_aware"
SEQUENTIAL_AGENT_RUN_PROVIDER_ID = f"{AGENT_RUN_PROVIDER_ID}.sequential_trusted_host"
AGENT_RUN_EXECUTION_PROFILE = "agent.run.single_move.model_only.v1"
AGENT_RUN_CONTEXTUAL_EXECUTION_PROFILE = "agent.run.single_move.contextual.v1"
AGENT_RUN_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE = (
    "agent.run.single_move.conversation_history.model_only.v1"
)
AGENT_RUN_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE = (
    "agent.run.single_move.conversation_history.contextual.v1"
)
MEMORY_AWARE_AGENT_RUN_EXECUTION_PROFILE = "agent.run.single_move.memory_aware.v1"
SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE = "agent.run.sequential.trusted_host.v1"
SEQUENTIAL_AGENT_RUN_CONTEXTUAL_EXECUTION_PROFILE = (
    "agent.run.sequential.contextual_trusted_host.v1"
)
SEQUENTIAL_AGENT_RUN_CONVERSATION_TOOLS_EXECUTION_PROFILE = (
    "agent.run.sequential.conversation_tools_trusted_host.v4"
)
SEQUENTIAL_AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_EXECUTION_PROFILE = (
    "agent.run.sequential.conversation_contextual_tools_trusted_host.v5"
)
SEQUENTIAL_AGENT_RUN_CONVERSATION_TOOLS_RUNTIME_REQUIREMENT_DIGEST = (
    "sha256:847846539a54e38963f7c25f6dc45f3e82e0b4c7370136674aad5dc963471d15"
)
SEQUENTIAL_AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_RUNTIME_REQUIREMENT_DIGEST = (
    "sha256:b3ec70382c84a2360d77af20220de299f9030c61d14b17a7c2bf68735224c317"
)
MEMORY_AWARE_AGENT_RUN_REQUIREMENT_DIGEST = (
    "sha256:76aeb106be46b8d0b41445aaedc3e5b4f33f867bd5747a6d9bfa6ba0686c588e"
)
AGENTIC_ENGINE_RUNTIME_ARTIFACT_REVISION = (
    "sha256:9aeed6fe25b40ee035fbaaa6ba1bb27f43322160b299d75d5f7decc45599bd34"
)


def load_root_manifest() -> dict[str, Any]:
    return json.loads((PROJECT_ROOT / "plugin.json").read_text(encoding="utf-8"))


def load_core_baseline() -> dict[str, str]:
    baseline = json.loads(CORE_BASELINE_PATH.read_text(encoding="utf-8"))
    if "BRANESPACE_CORE_COMMIT" in os.environ:
        baseline["core_commit"] = os.environ["BRANESPACE_CORE_COMMIT"]
    return baseline


def branespace_repo() -> Path:
    return source_core_repository()


def import_branespace_host() -> None:
    prepare_core_import()


def stage_core_contract_stewards(source_root: Path) -> None:
    catalog = core_contract_catalog()
    for steward_dirname in (
        "core.models",
        "core.agent_runtime",
        "core.tools",
        "core.context_assembly",
    ):
        plugin_dir = source_root / steward_dirname
        plugin_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            catalog / steward_dirname / "plugin.json",
            plugin_dir / "plugin.json",
        )


def _required_external_provider_repository(environment_name: str, *, label: str) -> Path:
    configured = os.environ.get(environment_name)
    if configured is None or not configured or configured != configured.strip():
        raise AssertionError(f"{label} repository is not explicitly configured")
    candidate = Path(configured)
    if not candidate.is_absolute():
        raise AssertionError(f"{label} repository path is not absolute")
    try:
        status = candidate.lstat()
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise AssertionError(f"{label} repository is unavailable") from exc
    if candidate != resolved or not stat.S_ISDIR(status.st_mode):
        raise AssertionError(f"{label} repository path is not canonical")
    return resolved


def _stage_external_provider(
    source_root: Path,
    *,
    repository: Path,
    plugin_dirname: str,
    plugin_id: str,
) -> None:
    source_files = provider_runtime_files(repository, plugin_id=plugin_id)
    destination = source_root / plugin_dirname
    destination.mkdir()
    for relative in source_files:
        source = repository / relative
        try:
            status = source.lstat()
        except OSError as exc:
            raise AssertionError("required external provider source is unavailable") from exc
        if not stat.S_ISREG(status.st_mode) or status.st_nlink != 1:
            raise AssertionError("external provider source is not a regular single-link file")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)


def stage_plugin(source_root: Path) -> Path:
    stage_core_contract_stewards(source_root)
    _stage_external_provider(
        source_root,
        repository=_required_external_provider_repository(
            "BRANESPACE_CONTEXT_COMPACTION_REPOSITORY", label="Context Compaction"
        ),
        plugin_dirname="context.compaction",
        plugin_id="ai.branespace.context.compaction",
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


def function_tool_module(reference):
    if (
        reference["contract_id"]
        == "agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4"
    ):
        return "agentic_engine_runtime.unified_tools"
    return "agentic_engine_runtime.function_tools"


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
                "agentic_engine_runtime/model_context.py",
                "agentic_engine_runtime/function_tools.py",
                "agentic_engine_runtime/skills.py",
                "agentic_engine_runtime/unified_tools.py",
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
                    "contract_references": [
                        AGENT_RUN_CONTRACT_REFERENCE,
                        AGENT_RUN_CONTEXTUAL_CONTRACT_REFERENCE,
                        AGENT_RUN_CONVERSATION_TOOLS_CONTRACT_REFERENCE,
                        AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_REFERENCE,
                        *AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
                    ],
                },
            ],
        )
        self.assertEqual(
            manifest["capabilities"]["requires"], [MODEL_INFER_CAPABILITY, "context.compact"]
        )
        self.assertEqual(
            manifest["capabilities"]["contract_requirements"],
            [
                MODEL_INFER_CONTRACT_REQUIREMENT,
                COMPACTION_CONTRACT_REQUIREMENT,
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
        self.assertNotIn("metadata_facet_schemas", manifest)

    def test_guidance_defaults_match_worker_and_settings_admission_preserves_omission(self) -> None:
        import_branespace_host()
        from agentic_engine_runtime.model_context import (
            DEFAULT_PLANNING_GUIDANCE,
            DEFAULT_RESPONSE_GUIDANCE,
        )
        from branespace.kernel.domain.extensions.plugin_settings import (
            validate_plugin_settings_document,
        )

        schema = load_root_manifest()["settings_schema"]
        defaults = {
            "planning_guidance": DEFAULT_PLANNING_GUIDANCE,
            "response_guidance": DEFAULT_RESPONSE_GUIDANCE,
        }
        for key, value in defaults.items():
            self.assertEqual(schema["properties"][key]["default"], value)
        for settings in ({}, defaults):
            validated = validate_plugin_settings_document(settings, schema)
            self.assertEqual(dict(validated.settings), settings)

    def test_project_contains_only_the_thin_approved_runtime_entrypoint(self) -> None:
        package_root = PROJECT_ROOT / "agentic_engine_runtime"

        self.assertTrue((package_root / "runtime.py").is_file())
        self.assertEqual(
            {path.name for path in package_root.iterdir() if path.is_file()},
            {
                "__init__.py",
                "runtime.py",
                "sequential.py",
                "function_tools.py",
                "skills.py",
                "model_context.py",
                "unified_tools.py",
            },
        )
        self.assertFalse((PROJECT_ROOT / "agentic_engine_plugin" / "runtime.py").exists())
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
                    offenders.append(f"{path.relative_to(PROJECT_ROOT)} contains {term}")

        self.assertEqual(offenders, [])


def activate_engine_fixture_dependencies(app_home: Path, source_root: Path) -> None:
    from tests.test_deployment_fixture import (
        DOWNSTREAM_PLUGIN_ID,
        _install_enable_activate,
        _write_downstream_fixture,
    )

    _write_downstream_fixture(
        source_root, behavior="success", failure_detail=None, call_log_path=None
    )
    for plugin_id in (DOWNSTREAM_PLUGIN_ID, "ai.branespace.context.compaction"):
        _install_enable_activate(app_home, source_root, plugin_id)


class AgenticEngineDeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_staged_plugin_is_discovered_from_catalog_root(self) -> None:
        from branespace.app.runtime.plugins.sources import discover_source_plugins
        from branespace.app.services.extensions.management.contract_inspection.queries import (
            list_plugin_contracts,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            source_root = (Path(tmpdir) / "plugins").resolve()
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
                    "ai.branespace.core.tools",
                    "ai.branespace.core.context_assembly",
                    "ai.branespace.context.compaction",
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
                    (
                        reference.direction,
                        reference.capability_name,
                        reference.contract_id,
                    )
                    for reference in plugin_references
                },
                {
                    ("requires", "context.compact", "context.compact.v1"),
                    ("provides", AGENT_RUN_CAPABILITY, AGENT_RUN_CONTRACT_REFERENCE["contract_id"]),
                    (
                        "provides",
                        AGENT_RUN_CAPABILITY,
                        AGENT_RUN_CONTEXTUAL_CONTRACT_REFERENCE["contract_id"],
                    ),
                    (
                        "provides",
                        AGENT_RUN_CAPABILITY,
                        AGENT_RUN_CONVERSATION_TOOLS_CONTRACT_REFERENCE["contract_id"],
                    ),
                    (
                        "provides",
                        AGENT_RUN_CAPABILITY,
                        AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_REFERENCE["contract_id"],
                    ),
                    (
                        "provides",
                        MODEL_INFER_CAPABILITY,
                        MODEL_INFER_CONTRACT_REFERENCE["contract_id"],
                    ),
                    (
                        "requires",
                        MODEL_INFER_CAPABILITY,
                        MODEL_INFER_CONTRACT_REFERENCE["contract_id"],
                    ),
                    (
                        "requires",
                        MODEL_INFER_CAPABILITY,
                        MODEL_INFER_CONTEXTUAL_CONTRACT_REFERENCE["contract_id"],
                    ),
                    *(
                        ("requires", MODEL_INFER_CAPABILITY, reference["contract_id"])
                        for reference in MODEL_INFER_FUNCTION_TOOL_CONTRACT_REFERENCES
                    ),
                    *(
                        ("provides", AGENT_RUN_CAPABILITY, reference["contract_id"])
                        for reference in AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES
                    ),
                },
            )
            self.assertTrue(all(reference.reference_resolved for reference in plugin_references))
            self.assertTrue(all(reference.failure_codes == () for reference in plugin_references))
            self.assertTrue(
                all(
                    reference.declared_contract_digest == reference.available_contract_digest
                    for reference in plugin_references
                )
            )

    def test_install_enable_activate_and_runtime_loading_registers_both_providers(
        self,
    ) -> None:
        from branespace.app.runtime.agent_worker.session import (
            launch_agent_run_sequential_worker,
        )
        from branespace.app.runtime.storage.selection import initialize_selected_core
        from branespace.app.services.extensions.management.lifecycle.commands import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.app.services.extensions.runtime import (
            PluginRuntimeLoadState,
            load_plugin_runtime_providers,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            stage_plugin(source_root)
            app_home = ensure_home(root / ".branespace")
            initialize_selected_core(app_home, engine="sqlite")
            activate_engine_fixture_dependencies(app_home, source_root)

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
            self.addCleanup(runtime.close)
            runtime_result = next(
                result for result in runtime.plugin_results if result.plugin_id == PLUGIN_ID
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
            self.assertEqual(
                len(runtime.agent_run_sequential_worker_facets),
                4 + len(AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES),
            )
            sequential_facets = {
                facet.runtime_requirement.execution_profile: facet
                for facet in runtime.agent_run_sequential_worker_facets
            }
            self.assertEqual(
                set(sequential_facets),
                {
                    SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE,
                    SEQUENTIAL_AGENT_RUN_CONTEXTUAL_EXECUTION_PROFILE,
                    SEQUENTIAL_AGENT_RUN_CONVERSATION_TOOLS_EXECUTION_PROFILE,
                    SEQUENTIAL_AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_EXECUTION_PROFILE,
                    *(item["contract_id"] for item in AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES),
                },
            )
            self.assertEqual(
                sequential_facets[
                    SEQUENTIAL_AGENT_RUN_CONVERSATION_TOOLS_EXECUTION_PROFILE
                ].runtime_requirement.digest,
                SEQUENTIAL_AGENT_RUN_CONVERSATION_TOOLS_RUNTIME_REQUIREMENT_DIGEST,
            )
            self.assertEqual(
                sequential_facets[
                    SEQUENTIAL_AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_EXECUTION_PROFILE
                ].runtime_requirement.digest,
                SEQUENTIAL_AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_RUNTIME_REQUIREMENT_DIGEST,
            )
            for reference in AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES:
                facet = sequential_facets[reference["contract_id"]]
                self.assertEqual(
                    facet.worker_launch_recipe.staged_module_name,
                    function_tool_module(reference),
                )
                self.assertEqual(facet.worker_launch_recipe.handler_name, "handle")
                self.assertEqual(
                    facet.runtime_requirement.payload["provider_context_schema_id"],
                    "agent.run.sequential.provider_context.v2",
                )
            self.assertNotIn("agentic_engine_runtime.function_tools", sys.modules)
            sequential_facet = sequential_facets[SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE]
            self.assertEqual(sequential_facet.provider_id, SEQUENTIAL_AGENT_RUN_PROVIDER_ID)
            self.assertEqual(
                sequential_facet.runtime_requirement.execution_profile,
                SEQUENTIAL_AGENT_RUN_EXECUTION_PROFILE,
            )
            self.assertEqual(
                sequential_facet.worker_launch_recipe.staged_module_name,
                "agentic_engine_runtime.sequential",
            )
            self.assertEqual(sequential_facet.worker_launch_recipe.handler_name, "handle")
            authorities = {item.provider_id: item for item in runtime.model_inference_authorities}
            self.assertEqual(
                set(authorities),
                {f"{PLUGIN_ID}.default", "ai.branespace.fixture.bound_downstream.default"},
            )
            authority = authorities[f"{PLUGIN_ID}.default"]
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
            self.assertEqual(len(runtime.agent_run_model_requirements), 4)
            agent_requirements = {
                item.execution_profile: item for item in runtime.agent_run_model_requirements
            }
            self.assertEqual(
                set(agent_requirements),
                {
                    AGENT_RUN_EXECUTION_PROFILE,
                    AGENT_RUN_CONTEXTUAL_EXECUTION_PROFILE,
                    AGENT_RUN_CONVERSATION_HISTORY_MODEL_ONLY_EXECUTION_PROFILE,
                    AGENT_RUN_CONVERSATION_HISTORY_CONTEXTUAL_EXECUTION_PROFILE,
                },
            )
            for agent_requirement in agent_requirements.values():
                self.assertEqual(agent_requirement.provider_id, AGENT_RUN_PROVIDER_ID)
                self.assertEqual(agent_requirement.provider_plugin_id, PLUGIN_ID)
                self.assertEqual(agent_requirement.required_capability, MODEL_INFER_CAPABILITY)
                self.assertEqual(agent_requirement.accepted_bound_model_callback_attempts, 1)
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
            self.assertEqual(memory_requirement.required_model_capability, MODEL_INFER_CAPABILITY)
            self.assertEqual(memory_requirement.memory_recall_capability, "memory.recall")
            self.assertEqual(memory_requirement.memory_observe_capability, "memory.observe")
            self.assertEqual(memory_requirement.memory_recall_minimum_participants, 0)
            self.assertEqual(memory_requirement.memory_recall_maximum_participants, 64)
            self.assertEqual(memory_requirement.memory_observe_minimum_participants, 0)
            self.assertEqual(memory_requirement.memory_observe_maximum_participants, 64)
            self.assertEqual(memory_requirement.accepted_base_block_registration_attempts, 1)
            self.assertEqual(memory_requirement.accepted_bound_recall_callback_attempts, 1)
            self.assertEqual(memory_requirement.accepted_bound_model_callback_attempts, 1)
            self.assertEqual(
                memory_requirement.digest,
                MEMORY_AWARE_AGENT_RUN_REQUIREMENT_DIGEST,
            )
            sidecars = {
                (sidecar.provider_id, sidecar.contract_id): sidecar
                for sidecar in runtime.provider_contract_sidecars
                if sidecar.provider_plugin_id == PLUGIN_ID
            }
            self.assertEqual(len(sidecars), 5 + len(AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES))
            sidecar = sidecars[
                (f"{PLUGIN_ID}.default", MODEL_INFER_CONTRACT_REFERENCE["contract_id"])
            ]
            identity = next(
                item for item in runtime.activated_manifest_digests if item.plugin_id == PLUGIN_ID
            )
            self.assertEqual(
                identity.runtime_artifact_revision,
                AGENTIC_ENGINE_RUNTIME_ARTIFACT_REVISION,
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
            self.assertEqual(sidecar.activated_manifest_digest, identity.manifest_digest)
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
            for contract_reference in (
                AGENT_RUN_CONTRACT_REFERENCE,
                AGENT_RUN_CONTEXTUAL_CONTRACT_REFERENCE,
                AGENT_RUN_CONVERSATION_TOOLS_CONTRACT_REFERENCE,
                AGENT_RUN_CONVERSATION_CONTEXTUAL_TOOLS_CONTRACT_REFERENCE,
                *AGENT_RUN_FUNCTION_TOOL_CONTRACT_REFERENCES,
            ):
                with self.subTest(contract_id=contract_reference["contract_id"]):
                    sequential_sidecar = sidecars[
                        (SEQUENTIAL_AGENT_RUN_PROVIDER_ID, contract_reference["contract_id"])
                    ]
                    self.assertEqual(sequential_sidecar.capability_name, AGENT_RUN_CAPABILITY)
                    self.assertEqual(
                        sequential_sidecar.steward_plugin_id,
                        contract_reference["steward_plugin_id"],
                    )
                    self.assertEqual(
                        sequential_sidecar.contract_digest,
                        contract_reference["contract_digest"],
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
        from branespace.app.runtime.storage.selection import initialize_selected_core
        from branespace.bootstrap.home.paths import ensure_home

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source_root = root / "plugins"
            stage_plugin(source_root)
            app_home = ensure_home(root / ".branespace")
            initialize_selected_core(app_home, engine="sqlite")
            activate_engine_fixture_dependencies(app_home, source_root)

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
