"""Provider-owned declaration; Core supplies independent host and authority checks."""

from __future__ import annotations

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
    COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
    ComputerExecutionLimits,
    ComputerResourceAffordances,
    ComputerResourceDescriptorDeclaration,
)

from .principal import observe_native_host
from .shell import inbox_powershell_profiles


def resolve_local_windows_current_user_resource():
    release, build, architecture, principal_revision = observe_native_host()
    return ComputerResourceDescriptorDeclaration(
        schema_id=COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
        provider_resource_id="local_windows.current_user",
        provider_principal_revision=principal_revision,
        display_label="Local Windows computer",
        target_kind="local_current_host",
        platform_family="windows",
        platform_release=release,
        platform_build=build,
        architecture=architecture,
        shell_profiles=inbox_powershell_profiles(),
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
            deadline_milliseconds=120000,
            stdout_bytes=786432,
            stderr_bytes=786432,
            argument_count=128,
            argument_bytes=8192,
            aggregate_argument_bytes=65536,
            command_line_limit=32767,
            command_line_unit="utf16_code_units",
            concurrency=1,
        ),
    )
