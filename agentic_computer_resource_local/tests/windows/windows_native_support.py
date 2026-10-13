"""Disposable source-stage fixture for the real Core supervisor and Windows provider."""

from __future__ import annotations

import ctypes as c
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from branespace.app.runtime.computer.host import resolve_local_computer_host_facts
from branespace.app.runtime.computer.recipe import ComputerSupervisorLaunchRecipe
from branespace.app.runtime.computer.supervisor import ComputerProviderSupervisorManager
from branespace.app.runtime.plugins import artifact_windows_native as native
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
from branespace_computer_local_windows import resources, runtime

SOURCE_ROOT = Path(runtime.__file__).resolve().parent.parent
CONTRACT_ID = "computer.execute.trusted_host.windows_create_process.v1"
CONTRACT_DIGEST = "sha256:fe203dd7519ca4a26a861f6bfbe87d69a69d6a602e5afee5e232d135290d531b"
STEWARD = "ai.branespace.core.computer_resources"


class NativeSupervisor:
    def __init__(self):
        runtime._require_supported_host()
        self.temporary = TemporaryDirectory()
        self.home = Path(self.temporary.name) / "home"
        self.home.mkdir()
        # A private source rehearsal, not an installable catalog manifest.
        paths = tuple(
            str(p.relative_to(SOURCE_ROOT)).replace("\\", "/")
            for p in sorted((SOURCE_ROOT / "branespace_computer_local_windows").glob("*.py"))
        )
        manifest = {
            "id": runtime.PLUGIN_ID,
            "runtime_artifacts": paths,
            "entrypoints": {"python": "branespace_computer_local_windows.runtime:register"},
        }
        paths = tuple(manifest["runtime_artifacts"])
        self.stage = stage = stage_plugin_runtime_artifacts(
            app_home=self.home,
            plugin_id=runtime.PLUGIN_ID,
            source_root=SOURCE_ROOT,
            artifact_paths=paths,
        )
        declaration = resources.resolve_local_windows_current_user_resource()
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
            argument_transport_id="windows_create_process_msvcrt",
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
            self._cleanup_fixture()
            raise

    def request(self, program):
        return ComputerExecutionRequest.from_payload(
            {
                "schema_version": 1,
                "executable": sys.executable,
                "arguments": ["-I", "-B", "-c", program],
                "cwd": str(self.home),
            },
            contract_id=CONTRACT_ID,
        )

    def close(self):
        try:
            self.manager.close()
        finally:
            self._cleanup_fixture()

    def _cleanup_fixture(self):
        names = ("branespace_computer_local_windows", *self.recipe.runtime_artifact_paths)
        _restore_fixture_acl(self.stage.root_path, names)
        self.temporary.cleanup()


def _restore_fixture_acl(root: Path, names: tuple[str, ...]) -> None:
    """Test-only owner cleanup of the exact generated regular fixture paths."""
    api = native.WindowsArtifactApi()
    kernel = c.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [
        c.c_wchar_p,
        c.c_uint32,
        c.c_uint32,
        c.c_void_p,
        c.c_uint32,
        c.c_uint32,
        c.c_void_p,
    ]
    create.restype = c.c_void_p
    for path in (root, *(root / name for name in names)):
        handle = create(str(path), 0x60080, 7, None, 3, 0x02200000, None)
        if handle in {None, c.c_void_p(-1).value}:
            raise OSError("native fixture cleanup could not open owned path")
        try:
            api.facts(handle)  # Reject reparse/nonregular entries before changing their ACL.
            api.security.inspect(handle)  # Exact fixture owner/closed descriptor required.
            with api.security.descriptor("mutable") as descriptor:
                present, defaulted, dacl = c.c_int32(), c.c_int32(), c.c_void_p()
                security = api.security._api
                if (
                    not security.GetSecurityDescriptorDacl(
                        descriptor.pointer, c.byref(present), c.byref(dacl), c.byref(defaulted)
                    )
                    or not present.value
                    or defaulted.value
                ):
                    raise OSError("native fixture cleanup descriptor is unavailable")
                if security.SetSecurityInfo(handle, 1, 0x80000004, None, None, dacl, None):
                    raise OSError("native fixture cleanup could not restore owned ACL")
        finally:
            api.close(handle)
