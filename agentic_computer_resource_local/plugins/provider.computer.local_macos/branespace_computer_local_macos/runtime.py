from __future__ import annotations

import os
import platform
import sys
import sysconfig
from typing import Any

from branespace.plugin_api.contracts.computer.artifact_acquisition_v1 import (
    COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_DIGEST,
    COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_ID,
    COMPUTER_ARTIFACT_ACQUISITION_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_CAPABILITY_NAME,
    COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
    COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
)

PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"
ARTIFACT_ACQUISITION_PROVIDER_ID = f"{PLUGIN_ID}.current_user.artifact_acquisition"

CAPABILITY_NAME = COMPUTER_EXECUTE_CAPABILITY_NAME
CONTRACT_STEWARD_PLUGIN_ID = COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID
CONTRACT_ID = COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID
CONTRACT_DIGEST = COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST

_QUALIFIED_IMPLEMENTATION = "cpython"
_QUALIFIED_VERSION = (3, 14, 5, "final", 0)
_QUALIFIED_BUILD = ("v3.14.5:5607950ef23", "May 10 2026 07:38:09")
_QUALIFIED_SOABI = "cpython-314-darwin"
_QUALIFIED_PY_DEBUG = 0


class LocalMacOSProviderUnavailableError(RuntimeError):
    """Raised before contribution when the exact local host is unsupported."""


def _observe_interpreter_identity() -> tuple[object, object, object, object, object]:
    return (
        sys.implementation.name,
        tuple(sys.version_info),
        platform.python_build(),
        sysconfig.get_config_var("SOABI"),
        sysconfig.get_config_var("Py_DEBUG"),
    )


def _qualified_interpreter() -> bool:
    """Recognize only the runtime qualified for private Popen certainty state."""

    try:
        implementation, version, build, soabi, py_debug = _observe_interpreter_identity()
    except Exception:
        return False
    return (
        type(implementation) is str
        and implementation == _QUALIFIED_IMPLEMENTATION
        and tuple(type(value) for value in version) == (int, int, int, str, int)
        and version == _QUALIFIED_VERSION
        and type(build) is tuple
        and tuple(type(value) for value in build) == (str, str)
        and build == _QUALIFIED_BUILD
        and type(soabi) is str
        and soabi == _QUALIFIED_SOABI
        and type(py_debug) is int
        and py_debug == _QUALIFIED_PY_DEBUG
    )


def _require_supported_host() -> None:
    unavailable = False
    try:
        if sys.platform != "darwin" or os.name != "posix" or not _qualified_interpreter():
            unavailable = True
        else:
            uid = os.getuid()
            effective_uid = os.geteuid()
            gid = os.getgid()
            effective_gid = os.getegid()
            principal = (uid, effective_uid, gid, effective_gid)
            unavailable = (
                any(type(value) is not int or value < 0 for value in principal)
                or uid == 0
                or uid != effective_uid
                or gid != effective_gid
            )
    except Exception:
        unavailable = True
    if unavailable:
        # Raise outside the except scope so private runtime or host diagnostics
        # are not retained through ``__context__`` on the fixed public error.
        raise LocalMacOSProviderUnavailableError("local macOS provider is unavailable") from None


def register(context: Any) -> None:
    _require_supported_host()
    from . import artifact_acquisition
    from .execution import _qualified_popen_launch_implementation, handle
    from .resources import resolve_local_macos_current_user_resource

    if not _qualified_popen_launch_implementation():
        raise LocalMacOSProviderUnavailableError("local macOS provider is unavailable") from None

    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=CAPABILITY_NAME,
        risk_class=COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
        handler=handle,
    )
    context.declare_computer_resource_resolver(
        provider_id=PROVIDER_ID,
        resolver=resolve_local_macos_current_user_resource,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=CONTRACT_ID,
        contract_digest=CONTRACT_DIGEST,
    )
    context.declare_computer_artifact_acquisition(
        provider_id=PROVIDER_ID,
        acquisition_provider_id=ARTIFACT_ACQUISITION_PROVIDER_ID,
        confined_posix_folder_reads=os.access("/usr/bin/python3", os.X_OK),
        steward_plugin_id=COMPUTER_ARTIFACT_ACQUISITION_STEWARD_PLUGIN_ID,
        contract_id=COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_ID,
        contract_digest=COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_DIGEST,
        handler=artifact_acquisition.handle,
    )
