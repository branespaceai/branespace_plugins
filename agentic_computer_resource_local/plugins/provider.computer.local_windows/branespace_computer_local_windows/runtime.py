"""Register the Windows provider on its supported interpreter and native hosts."""

from __future__ import annotations

import os
import platform
import sys
import sysconfig

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_CAPABILITY_NAME,
    COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
    COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_DIGEST,
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
)

from .principal import observe_native_host

PLUGIN_ID = "ai.branespace.provider.computer.local_windows"
PROVIDER_ID = PLUGIN_ID + ".current_user"
_SUPPORTED_INTERPRETER = (
    "cpython",
    (3, 14, 8, "final", 0),
    ("tags/v3.14.8:8e6e75d", "Sep 30 2026 18:19:33"),
    "cp314-win_amd64",
    0,
    0,
)
_SUPPORTED_PLATFORMS = frozenset(
    {
        ("10.0.26100", "nt.26100.product.3", "x86_64"),
        ("10.0.26300", "nt.26300.product.1", "x86_64"),
        ("10.0.26300", "nt.26300.product.1", "arm64"),
    }
)


class LocalWindowsProviderUnavailableError(RuntimeError):
    """The provider cannot establish its exercised native runtime boundary."""


def _observe_interpreter_identity():
    return (
        sys.implementation.name,
        tuple(sys.version_info),
        platform.python_build(),
        sysconfig.get_config_var("SOABI"),
        sysconfig.get_config_var("Py_DEBUG"),
        sysconfig.get_config_var("Py_GIL_DISABLED"),
    )


def _require_supported_host():
    try:
        if sys.platform != "win32" or os.name != "nt":
            raise ValueError
        identity = _observe_interpreter_identity()
        if identity != _SUPPORTED_INTERPRETER or tuple(type(v) for v in identity) != (
            str,
            tuple,
            tuple,
            str,
            int,
            int,
        ):
            raise ValueError
        if observe_native_host()[:3] not in _SUPPORTED_PLATFORMS:
            raise ValueError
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
