from __future__ import annotations

import hashlib
import json
import os
import plistlib
import stat
import sys
from pathlib import Path
from typing import Any

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTION_LIMITS_SCHEMA_ID,
    COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
    ComputerExecutionLimits,
    ComputerResourceAffordances,
    ComputerResourceDescriptorDeclaration,
    ComputerResourceShellProfile,
)

_SYSTEM_VERSION_PATH = Path("/System/Library/CoreServices/SystemVersion.plist")
_SYSTEM_VERSION_MAX_BYTES = 65_536
_SUPPLEMENTARY_GROUP_LIMIT = 256
_SHELL_EXECUTABLE = "/bin/sh"
_SHELL_EXECUTABLE_MAX_BYTES = 8_388_608
_READ_CHUNK_BYTES = 65_536
_UNAVAILABLE_REASON = "local macOS computer resource is unavailable"
_PRINCIPAL_REVISION_PROTOCOL = (
    "ai.branespace.provider.computer.local_macos.principal_revision.v1"
)


class LocalMacOSComputerResourceUnavailableError(RuntimeError):
    """A fixed provider-private failure for an unprovable resource snapshot."""


def resolve_local_macos_current_user_resource() -> (
    ComputerResourceDescriptorDeclaration
):
    """Resolve one immutable current-user macOS trusted-host declaration."""

    try:
        if sys.platform != "darwin" or os.name != "posix":
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        before_principal = _principal_authority_tuple()
        uname = os.uname()
        if type(uname.sysname) is not str or uname.sysname != "Darwin":
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        system_version = _read_system_version()
        platform_release = system_version.get("ProductVersion")
        platform_build = system_version.get("ProductBuildVersion")
        architecture = uname.machine
        shell_revision = _shell_executable_revision(_SHELL_EXECUTABLE)
        after_principal = _principal_authority_tuple()
        if before_principal != after_principal:
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        return ComputerResourceDescriptorDeclaration(
            schema_id=COMPUTER_RESOURCE_DECLARATION_SCHEMA_ID,
            provider_resource_id="local_macos.current_user",
            provider_principal_revision=_principal_revision(before_principal),
            display_label="Local macOS computer",
            target_kind="local_current_host",
            platform_family="macos",
            platform_release=platform_release,
            platform_build=platform_build,
            architecture=architecture,
            shell_profiles=(
                ComputerResourceShellProfile(
                    shell_profile_id="shell.posix.sh.v1",
                    executable=_SHELL_EXECUTABLE,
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
                argument_bytes=8_192,
                aggregate_argument_bytes=65_536,
                command_line_limit=None,
                command_line_unit="none",
                concurrency=1,
            ),
        )
    except Exception:
        pass
    # Raise outside the caught exception's scope so private provider or host
    # diagnostics are not retained through ``__context__``.
    raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON) from None


def _read_system_version() -> dict[str, Any]:
    try:
        with _SYSTEM_VERSION_PATH.open("rb") as stream:
            content = stream.read(_SYSTEM_VERSION_MAX_BYTES + 1)
        if not content or len(content) > _SYSTEM_VERSION_MAX_BYTES:
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        value = plistlib.loads(content)
    except LocalMacOSComputerResourceUnavailableError:
        raise
    except Exception:
        raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON) from None
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
    return value


def _principal_authority_tuple() -> tuple[int, int, int, int, tuple[int, ...]]:
    real_uid = os.getuid()
    effective_uid = os.geteuid()
    real_gid = os.getgid()
    effective_gid = os.getegid()
    supplementary_groups = os.getgroups()
    if any(
        type(value) is not int or value < 0
        for value in (real_uid, effective_uid, real_gid, effective_gid)
    ):
        raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
    if (
        real_uid == 0
        or real_uid != effective_uid
        or real_gid != effective_gid
        or type(supplementary_groups) is not list
        or len(supplementary_groups) > _SUPPLEMENTARY_GROUP_LIMIT
        or any(type(group) is not int or group < 0 for group in supplementary_groups)
    ):
        raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
    return (
        real_uid,
        effective_uid,
        real_gid,
        effective_gid,
        tuple(sorted(supplementary_groups)),
    )


def _principal_revision(
    authority: tuple[int, int, int, int, tuple[int, ...]],
) -> str:
    real_uid, effective_uid, real_gid, effective_gid, supplementary_groups = authority
    canonical = json.dumps(
        {
            "effective_gid": effective_gid,
            "effective_uid": effective_uid,
            "protocol": _PRINCIPAL_REVISION_PROTOCOL,
            "real_gid": real_gid,
            "real_uid": real_uid,
            "supplementary_groups": supplementary_groups,
        },
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _shell_executable_revision(path: str) -> str:
    try:
        return _snapshot_shell_executable_revision(path)
    except Exception:
        pass
    raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON) from None


def _snapshot_shell_executable_revision(path: str) -> str:
    close_on_exec = getattr(os, "O_CLOEXEC", None)
    nonblocking = getattr(os, "O_NONBLOCK", None)
    no_follow = getattr(os, "O_NOFOLLOW", None)
    if (
        type(close_on_exec) is not int
        or close_on_exec <= 0
        or type(nonblocking) is not int
        or nonblocking <= 0
        or type(no_follow) is not int
        or no_follow <= 0
    ):
        raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
    flags = os.O_RDONLY | close_on_exec | nonblocking | no_follow
    descriptor = os.open(path, flags)
    try:
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink < 1
            or before.st_uid != 0
            or before.st_gid != 0
            or before.st_mode & (stat.S_ISUID | stat.S_ISGID)
            or before.st_mode & 0o022
            or not before.st_mode & stat.S_IXOTH
            or not 0 < before.st_size <= _SHELL_EXECUTABLE_MAX_BYTES
        ):
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        content_digest = hashlib.sha256()
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(_READ_CHUNK_BYTES, remaining))
            if not chunk:
                raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
            content_digest.update(chunk)
            remaining -= len(chunk)
        if os.read(descriptor, 1) != b"":
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
        after = os.fstat(descriptor)
        identity = _stable_file_identity(before)
        if _stable_file_identity(after) != identity:
            raise LocalMacOSComputerResourceUnavailableError(_UNAVAILABLE_REASON)
    finally:
        os.close(descriptor)
    canonical = json.dumps(
        {
            "content_sha256": content_digest.hexdigest(),
            "device": identity[0],
            "inode": identity[1],
            "mode": identity[2],
            "link_count": identity[3],
            "owner_uid": identity[4],
            "owner_gid": identity[5],
            "size": identity[6],
            "mtime_ns": identity[7],
            "ctime_ns": identity[8],
        },
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _stable_file_identity(
    value: os.stat_result,
) -> tuple[int, int, int, int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_nlink,
        value.st_uid,
        value.st_gid,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )
