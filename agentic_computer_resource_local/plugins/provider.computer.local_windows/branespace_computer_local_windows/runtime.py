"""Register the Windows provider on its supported interpreter and native hosts."""

from __future__ import annotations

import os
import sys
import sysconfig

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_CAPABILITY_NAME,
    COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
    COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_DIGEST,
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
)

from .native import check_launch_primitives
from .principal import observe_native_host

PLUGIN_ID = "ai.branespace.provider.computer.local_windows"
PROVIDER_ID = PLUGIN_ID + ".current_user"


class LocalWindowsProviderUnavailableError(RuntimeError):
    """The provider cannot establish its exercised native runtime boundary."""


def _observe_interpreter_identity():
    return (
        sys.implementation.name,
        sys.version_info[:2],
        sys.version_info.releaselevel,
        sysconfig.get_config_var("SOABI"),
        sysconfig.get_config_var("Py_DEBUG"),
        sysconfig.get_config_var("Py_GIL_DISABLED"),
    )


def _require_supported_host():
    try:
        if sys.platform != "win32" or os.name != "nt":
            raise ValueError
        name, version, level, abi, debug, gil_disabled = _observe_interpreter_identity()
        if (name, version, level) != ("cpython", (3, 14), "final") or any(
            type(flag) is not int or flag != 0 for flag in (debug, gil_disabled)
        ):
            raise ValueError
        # Native token, product type, NT version and machine come directly from Windows.
        _, _, architecture, _ = observe_native_host()
        if not (
            (abi == "cp314-win_amd64" and architecture in ("x86_64", "arm64"))
            or (abi == "cp314-win_arm64" and architecture == "arm64")
        ):
            raise ValueError
        check_launch_primitives()
        return
    except Exception:
        pass
    raise LocalWindowsProviderUnavailableError("local Windows provider is unavailable") from None


def register(context):
    _require_supported_host()
    from .execution import handle
    from .resources import resolve_local_windows_current_user_resource

    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=COMPUTER_EXECUTE_CAPABILITY_NAME,
        risk_class=COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
        handler=handle,
    )
    context.declare_computer_resource_resolver(
        provider_id=PROVIDER_ID,
        resolver=resolve_local_windows_current_user_resource,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
        contract_digest=COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_DIGEST,
    )
