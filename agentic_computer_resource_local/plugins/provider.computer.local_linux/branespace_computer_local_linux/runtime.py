"""Register the Linux current-user provider on a compatible native runtime."""

from __future__ import annotations

import os
import platform
import sys
import sysconfig
from typing import Any

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_CAPABILITY_NAME,
    COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
    COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
)

from .host_compatibility import packaged_interpreter_matches, process_primitives_available
from .principal import observe_principal

PLUGIN_ID = "ai.branespace.provider.computer.local_linux"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"
# This earlier development checkpoint did not record an executable digest.
# Preserve only its original, independently tested interpreter/kernel pairing.
_LEGACY_3147 = (
    (
        "cpython",
        (3, 14, 7, "final", 0),
        ("main", "Sep 19 2026 01:05:36"),
        "cpython-314-aarch64-linux-gnu",
        0,
        0,
    ),
    (
        "Linux",
        "7.0.12-linuxkit",
        "#1 SMP PREEMPT Thu Aug 27 14:02:21 UTC 2026",
        "aarch64",
    ),
)


class LocalLinuxProviderUnavailableError(RuntimeError):
    """Registration cannot establish the tested Linux runtime boundary."""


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
        if sys.platform != "linux" or os.name != "posix":
            raise ValueError
        identity = _observe_interpreter_identity()
        if type(identity) is not tuple or tuple(type(v) for v in identity) != (
            str,
            tuple,
            tuple,
            str,
            int,
            int,
        ):
            raise ValueError
        uname = os.uname()
        kernel = (uname.sysname, uname.release, uname.version, uname.machine)
        if uname.sysname != "Linux":
            raise ValueError
        if (identity, kernel) != _LEGACY_3147 and not packaged_interpreter_matches(
            identity, uname.machine
        ):
            raise ValueError
        if not process_primitives_available():
            raise ValueError
        observe_principal()
        return
    except Exception:
        pass
    raise LocalLinuxProviderUnavailableError("local Linux provider is unavailable") from None


def register(context: Any) -> None:
    _require_supported_host()
    from .execution import handle
    from .launch import _qualified_popen_launch_implementation
    from .resources import resolve_local_linux_current_user_resource

    if not _qualified_popen_launch_implementation():
        raise LocalLinuxProviderUnavailableError("local Linux provider is unavailable") from None
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=COMPUTER_EXECUTE_CAPABILITY_NAME,
        risk_class=COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
        handler=handle,
    )
    context.declare_computer_resource_resolver(
        provider_id=PROVIDER_ID, resolver=resolve_local_linux_current_user_resource
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=COMPUTER_EXECUTE_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        contract_digest=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
    )
