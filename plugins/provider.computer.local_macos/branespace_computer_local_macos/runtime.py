from __future__ import annotations

import os
import sys
from typing import Any

PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"

CAPABILITY_NAME = "computer.execute"
CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"
CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"
CONTRACT_DIGEST = (
    "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
)


class LocalMacOSProviderUnavailableError(RuntimeError):
    """Raised before contribution when the exact local host is unsupported."""


def _require_supported_host() -> None:
    if sys.platform != "darwin" or os.name != "posix":
        raise LocalMacOSProviderUnavailableError("local macOS provider is unavailable")
    try:
        uid = os.getuid()
        effective_uid = os.geteuid()
        gid = os.getgid()
        effective_gid = os.getegid()
    except (AttributeError, OSError):
        principal_unavailable = True
    else:
        principal_unavailable = False
    if principal_unavailable:
        # Raise outside the except scope so private host diagnostics are not
        # retained through ``__context__`` on the public fixed error.
        raise LocalMacOSProviderUnavailableError("local macOS provider is unavailable")
    if uid == 0 or uid != effective_uid or gid != effective_gid:
        raise LocalMacOSProviderUnavailableError("local macOS provider is unavailable")


def register(context: Any) -> None:
    _require_supported_host()
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=CAPABILITY_NAME,
        risk_class="critical",
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=CONTRACT_ID,
        contract_digest=CONTRACT_DIGEST,
    )
