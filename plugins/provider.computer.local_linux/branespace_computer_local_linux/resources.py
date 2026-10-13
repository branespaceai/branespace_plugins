"""Provider-owned Linux descriptor; independent Core host proof remains required."""

from __future__ import annotations

import os
import sys

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
    COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
    ComputerExecutionLimits,
    ComputerResourceAffordances,
    ComputerResourceDescriptorDeclaration,
    ComputerResourceShellProfile,
)

from .principal import observe_principal, principal_revision
from .shell import observe_shell


class LocalLinuxComputerResourceUnavailableError(RuntimeError):
    """A fixed content-free descriptor failure."""


def resolve_local_linux_current_user_resource() -> ComputerResourceDescriptorDeclaration:
    try:
        if sys.platform != "linux" or os.name != "posix":
            raise ValueError
        before = observe_principal()
        uname = os.uname()
        if uname.sysname != "Linux":
            raise ValueError
        executable, shell_revision = observe_shell()
        if observe_principal() != before:
            raise ValueError
        return ComputerResourceDescriptorDeclaration(
            schema_id=COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
            provider_resource_id="local_linux.current_user",
            provider_principal_revision=principal_revision(before),
            display_label="Local Linux computer",
            target_kind="local_current_host",
            platform_family="linux",
            platform_release=uname.release,
            platform_build=uname.version,
            architecture=uname.machine,
            shell_profiles=(
                ComputerResourceShellProfile(
                    shell_profile_id="shell.posix.sh.v1",
                    executable=executable,
                    executable_revision=shell_revision,
                    dialect_id="shell.posix.v1",
                ),
            ),
            principal_class="current_user",
            trust_class="trusted_host",
            containment="none",
            affordances=ComputerResourceAffordances(
                filesystem="ambient",
                network="ambient",
                persistence="ambient",
                stdin="eof",
                pty="unsupported",
                streaming="buffered",
                background="unsupported",
                descendant_lifetime="unmanaged",
            ),
            limits=ComputerExecutionLimits(
                schema_id=COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
                deadline_milliseconds=120_000,
                stdout_bytes=786_432,
                stderr_bytes=786_432,
                argument_count=128,
                argument_bytes=8192,
                aggregate_argument_bytes=65_536,
                command_line_limit=None,
                command_line_unit="none",
                concurrency=1,
            ),
        )
    except Exception:
        pass
    raise LocalLinuxComputerResourceUnavailableError(
        "local Linux computer resource is unavailable"
    ) from None
