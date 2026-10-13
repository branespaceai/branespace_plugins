"""Disposable source-stage fixture for the real Core supervisor and Linux provider."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from branespace_computer_local_linux import resources, runtime

from branespace.app.runtime.computer.host import resolve_local_computer_host_facts
from branespace.app.runtime.computer.recipe import ComputerSupervisorLaunchRecipe
from branespace.app.runtime.computer.supervisor import ComputerProviderSupervisorManager
from branespace.app.runtime.plugins.artifacts import stage_plugin_runtime_artifacts
from branespace.kernel.domain.computer.resources.computer_resources import ComputerExecutionRequest
from branespace.kernel.domain.computer.resources.execution_bindings import (
    seal_computer_execution_binding,
)
from branespace.kernel.domain.computer.resources.execution_limits_policies import (
    seal_computer_execution_direct_policy,
)
from branespace.kernel.domain.computer.resources.resource_sealing import (
    seal_mounted_computer_resource,
)

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "plugins" / "provider.computer.local_linux"
CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"
CONTRACT_DIGEST = "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
STEWARD = "ai.branespace.core.computer_resources"


class NativeSupervisor:
    def __init__(self):
        runtime._require_supported_host()
        self.temporary = TemporaryDirectory()
        self.home = Path(self.temporary.name) / "home"
        self.home.mkdir()
        manifest = json.loads((SOURCE_ROOT / "plugin.json").read_text())
        paths = tuple(manifest["runtime_artifacts"])
        stage = stage_plugin_runtime_artifacts(
            app_home=self.home,
            plugin_id=runtime.PLUGIN_ID,
            source_root=SOURCE_ROOT,
            artifact_paths=paths,
        )
        declaration = resources.resolve_local_linux_current_user_resource()
        facts = resolve_local_computer_host_facts()
        manifest_digest = (
            "sha256:"
            + hashlib.sha256(
                json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
        )
        self.declaration = declaration
        self.mounted = seal_mounted_computer_resource(
            host_generation_id=str(uuid4()),
            declaration=declaration,
            resource_reference=str(uuid4()),
            provider_id=runtime.PROVIDER_ID,
            provider_plugin_id=runtime.PLUGIN_ID,
            capability_name="computer.execute",
            risk_class="critical",
            activated_manifest_digest=manifest_digest,
            runtime_artifact_revision=stage.runtime_artifact_revision,
            contract_steward_plugin_id=STEWARD,
            contract_id=CONTRACT_ID,
            contract_digest=CONTRACT_DIGEST,
            runtime_sidecar_steward_plugin_id=STEWARD,
            runtime_sidecar_contract_id=CONTRACT_ID,
            runtime_sidecar_contract_digest=CONTRACT_DIGEST,
            argument_transport_id="posix_argv",
            host_platform_family=facts.platform_family,
            host_platform_release=facts.platform_release,
            host_platform_build=facts.platform_build,
            host_architecture=facts.architecture,
        )
        self.binding = seal_computer_execution_binding(
            mounted_resource=self.mounted,
            policy=seal_computer_execution_direct_policy(limits=declaration.limits),
            host_principal_revision=facts.host_principal_revision,
        )
        self.recipe = ComputerSupervisorLaunchRecipe(
            provider_id=runtime.PROVIDER_ID,
            provider_plugin_id=runtime.PLUGIN_ID,
            capability_name="computer.execute",
            activated_manifest_digest=manifest_digest,
            runtime_artifact_revision=stage.runtime_artifact_revision,
            runtime_artifact_paths=paths,
            runtime_entrypoint=manifest["entrypoints"]["python"],
            steward_plugin_id=STEWARD,
            contract_id=CONTRACT_ID,
            contract_digest=CONTRACT_DIGEST,
        )
        self.manager = ComputerProviderSupervisorManager(app_home=self.home)
        try:
            self.proxy = self.manager.launch(
                recipe=self.recipe,
                mounted_resource=self.mounted,
                binding=self.binding,
                declaration=declaration,
            )
        except BaseException:
            self.manager.close()
            self.temporary.cleanup()
            raise

    def request(self, program):
        return ComputerExecutionRequest.from_payload(
            {
                "schema_version": 1,
                "executable": sys.executable,
                "arguments": ["-I", "-B", "-c", program],
                "cwd": "/tmp",
            },
            contract_id=CONTRACT_ID,
        )

    def close(self):
        try:
            self.manager.close()
        finally:
            self.temporary.cleanup()
