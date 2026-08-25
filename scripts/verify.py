#!/usr/bin/env python3
"""Qualify the macOS provider against one installed Core artifact.

There is deliberately no source-checkout compatibility mode. Core code must
resolve from the isolated interpreter's ordinary site-packages; the separately
supplied Core catalog root is inert contract-manifest data only.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import importlib.metadata
import os
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
import unittest
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

CORE_CATALOG_ROOT_ENV = "BRANESPACE_CORE_CATALOG_ROOT"
VERIFIER_TEMP_ROOT_ENV = "BRANESPACE_MACOS_PROVIDER_VERIFIER_TEMP_ROOT"
FORBIDDEN_CORE_SOURCE_ENV = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    "PYTHONHOME",
    "PYTHONPATH",
)
COMPUTER_STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"
COMPUTER_CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"
COMPUTER_CONTRACT_DIGEST = "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
SOURCE_TEST_MODULES = (
    "test_current_documentation",
    "test_fixture_repository_boundaries",
    "test_isolated_p0_fixture",
    "test_macos_private_executor_unit",
    "test_macos_resource_resolver",
    "test_native_fixture_build",
    "test_trusted_host_fixture",
    "test_verify_reporting",
)
EXPECTED_SOURCE_TEST_COUNT = 94
EXPECTED_SOURCE_SKIP_METHODS = frozenset(
    (
        "test_cwd_is_not_a_containment_boundary",
        "test_exact_argv_environment_cwd_fds_stdin_and_no_tty",
        "test_execveat_failure_after_acceptance_is_provider_rejection",
        "test_operation_affine_cancellation_is_bounded",
        "test_output_limit_and_deadline_are_bounded",
        "test_pre_exec_path_replacement_is_rejected",
        "test_preexisting_cancellation_blocks_authority_consumption_and_spawn",
    )
)
EXPECTED_NATIVE_TEST_METHODS = frozenset(
    (
        "test_absolute_launch_has_no_path_or_enoexec_fallback_and_native_shebang_works",
        "test_cap_plus_one_actively_stops_a_still_live_process",
        "test_concurrent_binary_stdout_and_stderr_are_exact",
        "test_deadline_crossed_before_delayed_observation_cannot_complete",
        "test_deadline_escalates_term_to_kill_before_the_single_exact_reap",
        "test_detached_descendant_truthfully_outlives_non_containing_operation",
        "test_exact_argv_context_environment_principal_stdio_and_session",
        "test_exact_stream_limit_completes_and_cap_plus_one_retains_exact_prefix",
        "test_missing_executable_is_launch_failed_only_after_exact_raw_reap",
        "test_non_echild_cleanup_failures_keep_callback_owned_until_exact_reap",
        "test_live_cancellation_waits_for_ready_marker_and_observes_termination",
        "test_malformed_child_error_frame_is_unknown_after_exact_raw_reap",
        "test_natural_nonzero_exit_and_signal_are_completed",
        "test_parent_side_postfork_read_failure_is_unknown_and_exactly_reaped",
        "test_postlaunch_stream_observation_failure_is_never_a_provider_response",
        "test_prelaunch_cancellation_and_expired_deadline_prevent_effect",
        "test_same_group_descendant_is_stopped_best_effort",
        "test_signal_failure_keeps_exact_pid_custody_for_bounded_fallback_cleanup",
        "test_signal_failure_waits_for_exact_later_direct_termination",
        "test_stream_eof_alone_never_reports_completed",
        "test_stalled_error_pipe_obeys_sealed_control_without_global_mutation_or_residue",
        "test_transient_wait_failure_keeps_cleanup_retryable_until_exact_reap",
        "test_unicode_executable_and_working_directory_are_exact",
        "test_working_directory_is_not_filesystem_containment",
    )
)
EXPECTED_CORE_INTEGRATION_TEST_METHODS = frozenset(
    (
        "test_real_core_mount_executes_through_exact_supervised_facet",
        "test_real_mounted_execution_dies_with_supervisor_parent",
    )
)
DEDICATED_EFFECTFUL_TEST_FILENAMES = frozenset(
    {
        "test_macos_private_executor_native.py",
        "test_macos_provider_core_integration.py",
    }
)
SYSTEM_COMPILER_EXECUTABLE = Path("/usr/bin/cc")
SYSTEM_GIT_EXECUTABLE = Path("/usr/bin/git")
SYSTEM_GIT_PATH_DIRECTORIES = (Path("/usr/bin"), Path("/bin"))
SYSTEM_GIT_TEMP_DIRECTORY = Path("/private/tmp")
SYSTEM_TEMP_ALIAS = Path("/tmp")
TRUSTED_CHILD_PATH = "/usr/bin:/bin"
SOURCE_SUITE_TIMEOUT_SECONDS = 600
NATIVE_SUITE_TIMEOUT_SECONDS = 2_100
CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS = 2_100
ISOLATED_SUPERVISOR_TIMEOUT_SECONDS = 30
RUFF_PHASE_TIMEOUT_SECONDS = 90
PROCESS_TERMINATION_GRACE_SECONDS = 5
GIT_INVOCATION_TIMEOUT_SECONDS = 5
MAX_TRACKED_FILE_COUNT = 128
MAX_GIT_INVOCATION_COUNT = 2 * (5 + MAX_TRACKED_FILE_COUNT)
CORE_WRAPPER_PHASE_TIMEOUT_SECONDS = 6_600
VERIFIER_PHASE_TIMEOUT_BUDGET_SECONDS = (
    SOURCE_SUITE_TIMEOUT_SECONDS
    + NATIVE_SUITE_TIMEOUT_SECONDS
    + CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS
    + ISOLATED_SUPERVISOR_TIMEOUT_SECONDS
    + 2 * RUFF_PHASE_TIMEOUT_SECONDS
    + MAX_GIT_INVOCATION_COUNT * GIT_INVOCATION_TIMEOUT_SECONDS
    + 2 * PROCESS_TERMINATION_GRACE_SECONDS
)
SYSTEM_GIT_ARGUMENTS = (
    "--no-pager",
    "--literal-pathspecs",
    "-c",
    "core.autocrlf=false",
    "-c",
    "core.filemode=true",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.untrackedCache=false",
    "-c",
    "maintenance.auto=false",
)


class VerificationError(RuntimeError):
    """A fixed, content-safe release-verification failure."""


@dataclass(frozen=True, slots=True)
class RepositorySnapshot:
    commit: str
    index: bytes
    flags: bytes
    files: tuple[tuple[str, int, int, str], ...]


@dataclass(frozen=True, slots=True)
class GitRepositoryBoundarySnapshot:
    directories: tuple[tuple[str, tuple[int, ...]], ...]
    packed_refs: tuple[int, ...] | None


@dataclass(frozen=True, slots=True)
class CoreCatalogSnapshot:
    root: Path
    manifest_sha256: str


@dataclass(frozen=True, slots=True)
class PrivateVerifierTempRoot:
    path: Path
    identity: tuple[int, ...]


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Qualify the macOS provider against installed Branespace Core."
    )
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="require Core to resolve only from this interpreter's installed artifact",
    )
    parser.add_argument(
        "--_suite-child",
        choices=("source", "native", "core-integration"),
        help=argparse.SUPPRESS,
    )
    arguments = parser.parse_args(argv)
    if arguments._suite_child is not None:
        if arguments.installed_core:
            parser.error("internal suite-child arguments are invalid")
        return arguments
    if not arguments.installed_core:
        parser.error("--installed-core is required")
    return arguments


def _authenticated_system_git() -> tuple[Path, os.stat_result]:
    try:
        metadata = SYSTEM_GIT_EXECUTABLE.lstat()
        resolved = SYSTEM_GIT_EXECUTABLE.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("authenticated system Git is unavailable") from exc
    if (
        resolved != SYSTEM_GIT_EXECUTABLE
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o755
    ):
        raise VerificationError("authenticated system Git is invalid")
    return SYSTEM_GIT_EXECUTABLE, metadata


def _trusted_system_temp_parent() -> Path:
    try:
        resolved_alias = SYSTEM_TEMP_ALIAS.resolve(strict=True)
        metadata = resolved_alias.lstat()
    except OSError as exc:
        raise VerificationError("trusted verifier temp parent is unavailable") from exc
    if (
        resolved_alias != SYSTEM_GIT_TEMP_DIRECTORY
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o1777
        or getattr(metadata, "st_flags", 0) != 0
    ):
        raise VerificationError("trusted verifier temp parent is invalid")
    return resolved_alias


def _private_verifier_temp_identity(path: Path) -> tuple[int, ...]:
    try:
        metadata = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("private verifier temp root is unavailable") from exc
    if (
        path != path.absolute()
        or resolved != path
        or path.parent != _trusted_system_temp_parent()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or stat.S_IMODE(metadata.st_mode) != 0o700
        or getattr(metadata, "st_flags", 0) != 0
    ):
        raise VerificationError("private verifier temp root is invalid")
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
        getattr(metadata, "st_flags", 0),
    )


def _require_private_verifier_temp_current(root: PrivateVerifierTempRoot) -> Path:
    if _private_verifier_temp_identity(root.path) != root.identity:
        raise VerificationError("private verifier temp root changed")
    return root.path


def _create_private_verifier_temp_root() -> PrivateVerifierTempRoot:
    parent = _trusted_system_temp_parent()
    path: Path | None = None
    try:
        path = Path(
            tempfile.mkdtemp(
                prefix="branespace-macos-provider-verifier-",
                dir=parent,
            )
        ).resolve(strict=True)
        return PrivateVerifierTempRoot(
            path=path,
            identity=_private_verifier_temp_identity(path),
        )
    except BaseException as exc:
        if path is not None and shutil.rmtree.avoids_symlink_attacks:
            with contextlib.suppress(OSError):
                shutil.rmtree(path)
        if isinstance(exc, VerificationError):
            raise
        raise VerificationError("private verifier temp root could not be created") from exc


def _cleanup_private_verifier_temp_root(root: PrivateVerifierTempRoot) -> None:
    _require_private_verifier_temp_current(root)
    if not shutil.rmtree.avoids_symlink_attacks:
        raise VerificationError("private verifier temp cleanup is unavailable")
    cleanup_path = root.path.with_name(f".{root.path.name}-cleanup-{secrets.token_hex(16)}")
    try:
        cleanup_path.lstat()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise VerificationError("private verifier temp cleanup path is unavailable") from exc
    else:
        raise VerificationError("private verifier temp cleanup path already exists")
    try:
        root.path.rename(cleanup_path)
        renamed = PrivateVerifierTempRoot(path=cleanup_path, identity=root.identity)
        _require_private_verifier_temp_current(renamed)
        original_replaced = root.path.exists() or root.path.is_symlink()
        shutil.rmtree(cleanup_path)
    except OSError as exc:
        raise VerificationError("private verifier temp cleanup failed") from exc
    if cleanup_path.exists() or cleanup_path.is_symlink():
        raise VerificationError("private verifier temp cleanup was incomplete")
    if original_replaced:
        raise VerificationError("private verifier temp path was replaced during cleanup")


@contextlib.contextmanager
def _private_verifier_temp_root() -> Iterator[PrivateVerifierTempRoot]:
    root = _create_private_verifier_temp_root()
    try:
        yield root
    except BaseException as primary:
        try:
            _cleanup_private_verifier_temp_root(root)
        except VerificationError as cleanup_error:
            primary.add_note(f"private verifier temp cleanup also failed: {cleanup_error}")
        raise
    else:
        _cleanup_private_verifier_temp_root(root)


def _closed_git_environment(root: PrivateVerifierTempRoot) -> dict[str, str]:
    temporary_path = _require_private_verifier_temp_current(root)
    try:
        path_metadata = tuple(
            (directory, directory.lstat(), directory.resolve(strict=True))
            for directory in SYSTEM_GIT_PATH_DIRECTORIES
        )
    except OSError as exc:
        raise VerificationError("authenticated system Git environment is unavailable") from exc
    if any(
        resolved != directory
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) & 0o022
        for directory, metadata, resolved in path_metadata
    ):
        raise VerificationError("authenticated system Git environment is invalid")
    return {
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_CHILD_PATH,
        "TMPDIR": os.fspath(temporary_path),
    }


def _authenticated_system_compiler() -> tuple[Path, os.stat_result]:
    try:
        metadata = SYSTEM_COMPILER_EXECUTABLE.lstat()
        resolved = SYSTEM_COMPILER_EXECUTABLE.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("authenticated system compiler is unavailable") from exc
    if (
        resolved != SYSTEM_COMPILER_EXECUTABLE
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o755
    ):
        raise VerificationError("authenticated system compiler is invalid")
    return SYSTEM_COMPILER_EXECUTABLE, metadata


def _closed_compile_environment(root: PrivateVerifierTempRoot) -> dict[str, str]:
    git_environment = _closed_git_environment(root)
    return {
        name: git_environment[name]
        for name in (
            "LANG",
            "LC_ALL",
            "PATH",
            "TMPDIR",
        )
    }


def _run_git(
    project_root: Path,
    *arguments: str,
    temporary_root: PrivateVerifierTempRoot,
) -> bytes:
    boundary_before = _git_repository_boundary_snapshot(project_root)
    executable, before = _authenticated_system_git()
    try:
        completed = subprocess.run(
            (
                os.fspath(executable),
                *SYSTEM_GIT_ARGUMENTS,
                f"--git-dir={project_root / '.git'}",
                f"--work-tree={project_root}",
                *arguments,
            ),
            cwd=project_root,
            check=False,
            capture_output=True,
            env=_closed_git_environment(temporary_root),
            stdin=subprocess.DEVNULL,
            timeout=GIT_INVOCATION_TIMEOUT_SECONDS,
        )
        after = executable.lstat()
        boundary_after = _git_repository_boundary_snapshot(project_root)
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError("provider repository Git verification failed") from exc
    if (
        completed.returncode != 0
        or _stable_file_identity(before) != _stable_file_identity(after)
        or boundary_after != boundary_before
    ):
        raise VerificationError("provider repository Git verification failed")
    _require_private_verifier_temp_current(temporary_root)
    return completed.stdout


def _optional_packed_refs_snapshot(git_directory: Path) -> tuple[int, ...] | None:
    candidate = git_directory / "packed-refs"
    try:
        before = candidate.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise VerificationError("provider repository Git boundary is unavailable") from exc
    try:
        contents = candidate.read_bytes()
        after = candidate.lstat()
    except OSError as exc:
        raise VerificationError("provider repository Git boundary is unavailable") from exc
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.getuid()
        or stat.S_IMODE(before.st_mode) & 0o022
        or _stable_file_identity(before) != _stable_file_identity(after)
        or len(contents) != before.st_size
        or any(b" refs/replace/" in line for line in contents.splitlines())
    ):
        raise VerificationError("provider repository Git boundary is invalid")
    return (*_stable_file_identity(before), int(hashlib.sha256(contents).hexdigest(), 16))


def _git_repository_boundary_snapshot(project_root: Path) -> GitRepositoryBoundarySnapshot:
    git_directory = project_root / ".git"
    required_directories = (
        (project_root, "."),
        (git_directory, ".git"),
        (git_directory / "objects", ".git/objects"),
        (git_directory / "objects" / "info", ".git/objects/info"),
        (git_directory / "info", ".git/info"),
        (git_directory / "refs", ".git/refs"),
    )
    directory_snapshots: list[tuple[str, tuple[int, ...]]] = []
    root_device: int | None = None
    for directory, relative in required_directories:
        try:
            metadata = directory.lstat()
            resolved = directory.resolve(strict=True)
        except OSError as exc:
            raise VerificationError("provider repository Git boundary is unavailable") from exc
        if root_device is None:
            root_device = metadata.st_dev
        if (
            resolved != directory.absolute()
            or not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_dev != root_device
            or metadata.st_uid != os.getuid()
            or metadata.st_gid != os.getgid()
            or stat.S_IMODE(metadata.st_mode) & 0o022
            or getattr(metadata, "st_flags", 0) != 0
        ):
            raise VerificationError("provider repository Git boundary is invalid")
        directory_snapshots.append((relative, _stable_file_identity(metadata)))
    forbidden_redirects = (
        git_directory / "commondir",
        git_directory / "gitdir",
        git_directory / "info" / "grafts",
        git_directory / "objects" / "info" / "alternates",
        git_directory / "refs" / "replace",
    )
    for candidate in forbidden_redirects:
        try:
            candidate.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise VerificationError("provider repository Git boundary is unavailable") from exc
        raise VerificationError("provider repository Git redirect is unsupported")
    packed_refs = _optional_packed_refs_snapshot(git_directory)
    final_snapshots: list[tuple[str, tuple[int, ...]]] = []
    for directory, relative in required_directories:
        try:
            metadata = directory.lstat()
        except OSError as exc:
            raise VerificationError("provider repository Git boundary is unavailable") from exc
        final_snapshots.append((relative, _stable_file_identity(metadata)))
    if final_snapshots != directory_snapshots:
        raise VerificationError("provider repository Git boundary changed during verification")
    return GitRepositoryBoundarySnapshot(
        directories=tuple(directory_snapshots),
        packed_refs=packed_refs,
    )


def _repository_snapshot(
    project_root: Path,
    *,
    temporary_root: PrivateVerifierTempRoot,
) -> RepositorySnapshot:
    try:
        root = project_root.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("provider repository root is unavailable") from exc
    if root != project_root.absolute() or not root.is_dir():
        raise VerificationError("provider repository root is not canonical")
    boundary_before = _git_repository_boundary_snapshot(root)
    try:
        reported = Path(
            _run_git(
                root,
                "rev-parse",
                "--show-toplevel",
                temporary_root=temporary_root,
            )
            .decode("utf-8")
            .strip()
        ).resolve(strict=True)
        commit = (
            _run_git(
                root,
                "rev-parse",
                "--verify",
                "HEAD^{commit}",
                temporary_root=temporary_root,
            )
            .decode("ascii")
            .strip()
        )
    except (OSError, UnicodeError) as exc:
        raise VerificationError("provider repository identity is invalid") from exc
    if (
        reported != root
        or len(commit) != 40
        or any(character not in "0123456789abcdef" for character in commit)
    ):
        raise VerificationError("provider repository identity is invalid")
    status = _run_git(
        root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--ignored=matching",
        temporary_root=temporary_root,
    )
    if status:
        raise VerificationError(
            "provider repository contains modified, untracked, or ignored material"
        )
    index = _run_git(
        root,
        "ls-files",
        "--stage",
        "-z",
        temporary_root=temporary_root,
    )
    flags = _run_git(
        root,
        "ls-files",
        "-v",
        "-z",
        temporary_root=temporary_root,
    )
    snapshot = RepositorySnapshot(
        commit=commit,
        index=index,
        flags=flags,
        files=_tracked_file_snapshot(
            root,
            index=index,
            flags=flags,
            temporary_root=temporary_root,
        ),
    )
    if _git_repository_boundary_snapshot(root) != boundary_before:
        raise VerificationError("provider repository Git boundary changed during verification")
    return snapshot


def _tracked_file_snapshot(
    project_root: Path,
    *,
    index: bytes,
    flags: bytes,
    temporary_root: PrivateVerifierTempRoot,
) -> tuple[tuple[str, int, int, str], ...]:
    flag_records = tuple(record for record in flags.split(b"\0") if record)
    index_records = tuple(record for record in index.split(b"\0") if record)
    if any(not record.startswith(b"H ") for record in flag_records):
        raise VerificationError("provider repository index flags are unsupported")
    if len(index_records) > MAX_TRACKED_FILE_COUNT:
        raise VerificationError("provider repository tracked inventory exceeds its bound")
    flag_paths = {record[2:] for record in flag_records}
    records: list[tuple[str, int, int, str]] = []
    index_paths: set[bytes] = set()
    for record in index_records:
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            encoded_mode, object_id, stage = metadata.split(b" ", 2)
            relative = encoded_path.decode("utf-8")
        except (UnicodeError, ValueError) as exc:
            raise VerificationError("provider repository index is invalid") from exc
        pure = PurePosixPath(relative)
        if (
            encoded_mode not in {b"100644", b"100755"}
            or stage != b"0"
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or pure.is_absolute()
            or not pure.parts
            or any(part in {"", ".", ".."} for part in pure.parts)
            or encoded_path in index_paths
        ):
            raise VerificationError("provider repository index is invalid")
        candidate = project_root.joinpath(*pure.parts)
        try:
            before = candidate.lstat()
            contents = candidate.read_bytes()
            committed_contents = _run_git(
                project_root,
                "cat-file",
                "blob",
                object_id.decode("ascii"),
                temporary_root=temporary_root,
            )
            after = candidate.lstat()
        except OSError as exc:
            raise VerificationError("provider repository tracked file is unavailable") from exc
        expected_mode = 0o755 if encoded_mode == b"100755" else 0o644
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.getuid()
            or stat.S_IMODE(before.st_mode) != expected_mode
            or _stable_file_identity(before) != _stable_file_identity(after)
            or len(contents) != before.st_size
            or contents != committed_contents
        ):
            raise VerificationError("provider repository tracked file is invalid")
        index_paths.add(encoded_path)
        records.append(
            (
                relative,
                expected_mode,
                len(contents),
                hashlib.sha256(contents).hexdigest(),
            )
        )
    if index_paths != flag_paths or not records:
        raise VerificationError("provider repository tracked inventory is invalid")
    return tuple(sorted(records))


def _stable_file_identity(value: os.stat_result) -> tuple[int, ...]:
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
        getattr(value, "st_flags", 0),
    )


def _installed_core_package_root() -> Path:
    if (
        sys.flags.isolated != 1
        or sys.flags.dont_write_bytecode != 1
        or sys.flags.no_user_site != 1
        or any(name in os.environ for name in FORBIDDEN_CORE_SOURCE_ENV)
    ):
        raise VerificationError("installed Core verification is not isolated")
    try:
        purelib = Path(sysconfig.get_path("purelib")).resolve(strict=True)
        core = importlib.import_module("branespace")
        core_file = Path(core.__file__).resolve(strict=True)
        distribution_root = Path(
            importlib.metadata.distribution("branespace").locate_file("")
        ).resolve(strict=True)
    except (AttributeError, ImportError, OSError, RuntimeError) as exc:
        raise VerificationError("installed Core artifact is unavailable") from exc
    package_root = core_file.parent
    if (
        core_file.name != "__init__.py"
        or package_root.parent != purelib
        or distribution_root != purelib
        or not package_root.is_dir()
    ):
        raise VerificationError("Core resolved outside the installed artifact")
    _require_loaded_core_provenance(package_root)
    return package_root


def _installed_core_file_snapshot(
    package_root: Path,
) -> tuple[tuple[str, int, int, str], ...]:
    records: list[tuple[str, int, int, str]] = []
    try:
        root_metadata = package_root.lstat()
    except OSError as exc:
        raise VerificationError("installed Core artifact inventory is unavailable") from exc
    if (
        not stat.S_ISDIR(root_metadata.st_mode)
        or root_metadata.st_uid != os.getuid()
        or stat.S_IMODE(root_metadata.st_mode) & 0o022
    ):
        raise VerificationError("installed Core artifact inventory is invalid")
    for candidate in sorted(package_root.rglob("*")):
        relative = candidate.relative_to(package_root).as_posix()
        try:
            before = candidate.lstat()
        except OSError as exc:
            raise VerificationError("installed Core artifact inventory is unavailable") from exc
        if stat.S_ISDIR(before.st_mode):
            if before.st_uid != os.getuid() or stat.S_IMODE(before.st_mode) & 0o022:
                raise VerificationError("installed Core artifact inventory is invalid")
            continue
        if not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid():
            raise VerificationError("installed Core artifact inventory is invalid")
        try:
            contents = candidate.read_bytes()
            after = candidate.lstat()
        except OSError as exc:
            raise VerificationError("installed Core artifact inventory is unavailable") from exc
        mode = stat.S_IMODE(before.st_mode)
        if (
            mode & 0o022
            or _stable_file_identity(before) != _stable_file_identity(after)
            or len(contents) != before.st_size
        ):
            raise VerificationError("installed Core artifact inventory is invalid")
        records.append((relative, mode, len(contents), hashlib.sha256(contents).hexdigest()))
    if not records:
        raise VerificationError("installed Core artifact inventory is empty")
    return tuple(records)


def _require_loaded_core_provenance(package_root: Path) -> None:
    saw_package = False
    for module_name, module in tuple(sys.modules.items()):
        if module_name != "branespace" and not module_name.startswith("branespace."):
            continue
        module_file = getattr(module, "__file__", None)
        if module is None or not isinstance(module_file, str):
            raise VerificationError("loaded Core module provenance is incomplete")
        try:
            actual_path = Path(module_file).resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise VerificationError("loaded Core module provenance is invalid") from exc
        if not actual_path.is_relative_to(package_root):
            raise VerificationError("Core source-tree import crossed artifact isolation")
        saw_package = saw_package or module_name == "branespace"
    if not saw_package:
        raise VerificationError("installed Core package was not loaded")


def _core_catalog_snapshot() -> CoreCatalogSnapshot:
    selected = os.environ.get(CORE_CATALOG_ROOT_ENV)
    if not selected:
        raise VerificationError("exact Core contract catalog root was not supplied")
    candidate = Path(selected)
    try:
        root = candidate.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("exact Core contract catalog root is unavailable") from exc
    if not candidate.is_absolute() or candidate.absolute() != root or not root.is_dir():
        raise VerificationError("exact Core contract catalog root is not canonical")
    manifest_path = root / "core.computer_resources" / "plugin.json"
    try:
        root_metadata = root.lstat()
        if root_metadata.st_uid != os.getuid() or stat.S_IMODE(root_metadata.st_mode) & 0o022:
            raise VerificationError("Core computer contract catalog is invalid")
        inventory: set[str] = set()
        for item in root.rglob("*"):
            metadata = item.lstat()
            relative = item.relative_to(root).as_posix()
            if metadata.st_uid != os.getuid() or stat.S_IMODE(metadata.st_mode) & 0o022:
                raise VerificationError("Core computer contract catalog is invalid")
            if stat.S_ISDIR(metadata.st_mode):
                inventory.add(relative + "/")
            elif stat.S_ISREG(metadata.st_mode):
                inventory.add(relative)
            else:
                raise VerificationError("Core computer contract catalog is invalid")
        if inventory != {
            "core.computer_resources/",
            "core.computer_resources/plugin.json",
        }:
            raise VerificationError("Core computer contract catalog inventory is invalid")
        before = manifest_path.lstat()
        manifest_bytes = manifest_path.read_bytes()
        after = manifest_path.lstat()
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.getuid()
            or stat.S_IMODE(before.st_mode) & 0o022
            or _stable_file_identity(before) != _stable_file_identity(after)
            or len(manifest_bytes) != before.st_size
        ):
            raise VerificationError("Core computer contract catalog is invalid")
        from branespace.app.runtime.plugin_manifest_io import load_plugin_manifest
        from branespace.kernel.domain.capabilities.contract_manifests import (
            capability_contract_digest,
        )
        from branespace.kernel.domain.extensions.plugins import ManifestValidationPhase

        manifest = load_plugin_manifest(
            manifest_path,
            phase=ManifestValidationPhase.SOURCE,
        )
        packages = tuple(
            package
            for package in manifest.capabilities.contracts
            if package.contract_id == COMPUTER_CONTRACT_ID
        )
    except Exception as exc:
        raise VerificationError("Core computer contract catalog is invalid") from exc
    if (
        manifest.id != COMPUTER_STEWARD_PLUGIN_ID
        or len(packages) != 1
        or capability_contract_digest(
            steward_plugin_id=COMPUTER_STEWARD_PLUGIN_ID,
            package=packages[0],
        )
        != COMPUTER_CONTRACT_DIGEST
    ):
        raise VerificationError("Core computer contract catalog is incompatible")
    return CoreCatalogSnapshot(
        root=root,
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
    )


def _expected_provider_module_path(
    plugin_import_root: Path,
    module_name: str,
) -> Path | None:
    package_name = "branespace_computer_local_macos"
    if module_name != package_name and not module_name.startswith(package_name + "."):
        return None
    relative_parts = module_name.split(".")[1:]
    source_path = plugin_import_root / package_name / Path(*relative_parts)
    package_path = source_path / "__init__.py"
    module_path = source_path.with_suffix(".py")
    candidate = package_path if package_path.is_file() else module_path
    try:
        return candidate.resolve(strict=True)
    except OSError, RuntimeError:
        return None


def _loaded_provider_modules_use_selected_checkout(
    plugin_import_root: Path,
) -> bool:
    """Reject cached provider modules unless every source file is exact."""

    package_name = "branespace_computer_local_macos"
    required = {
        package_name,
        f"{package_name}.execution",
        f"{package_name}.resources",
        f"{package_name}.runtime",
    }
    observed: set[str] = set()
    for module_name, module in tuple(sys.modules.items()):
        if module_name != package_name and not module_name.startswith(package_name + "."):
            continue
        if module is None:
            return False
        expected_path = _expected_provider_module_path(
            plugin_import_root,
            module_name,
        )
        module_file = getattr(module, "__file__", None)
        if expected_path is None or not isinstance(module_file, str):
            return False
        try:
            actual_path = Path(module_file).resolve(strict=True)
        except OSError, RuntimeError:
            return False
        if actual_path != expected_path:
            return False
        observed.add(module_name)
    return required <= observed


def _load_production_runtime_modules(
    project_root: Path,
    core_package_root: Path,
) -> tuple[object, object] | None:
    plugin_import_root = (project_root / "plugins" / "provider.computer.local_macos").resolve()
    import_root = os.fspath(plugin_import_root)
    if import_root not in sys.path:
        sys.path.insert(0, import_root)
    try:
        from branespace_computer_local_macos import execution, resources, runtime

        _require_loaded_core_provenance(core_package_root)
    except Exception:
        return None
    if not _loaded_provider_modules_use_selected_checkout(plugin_import_root):
        return None
    del resources
    return runtime, execution


def _production_interpreter_qualified(
    project_root: Path,
    core_package_root: Path,
) -> bool:
    """Use the provider's production qualification predicate without copying it."""

    modules = _load_production_runtime_modules(project_root, core_package_root)
    if modules is None:
        return False
    runtime, _execution = modules
    try:
        return runtime._qualified_interpreter()
    except Exception:
        return False


def _production_launcher_qualified(
    project_root: Path,
    core_package_root: Path,
) -> bool:
    """Use the provider's exact private-launcher qualification predicate."""

    modules = _load_production_runtime_modules(project_root, core_package_root)
    if modules is None:
        return False
    _runtime, execution = modules
    try:
        return execution._qualified_popen_launch_implementation()
    except Exception:
        return False


def _native_evidence_eligible(
    project_root: Path,
    core_package_root: Path,
    *,
    temporary_root: PrivateVerifierTempRoot,
) -> bool:
    """Mirror every native admission gate, including runtime and compiler."""

    try:
        _authenticated_system_compiler()
        _closed_compile_environment(temporary_root)
        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and _production_interpreter_qualified(project_root, core_package_root)
            and _production_launcher_qualified(project_root, core_package_root)
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
        )
    except AttributeError, OSError, ValueError, VerificationError:
        return False


def _verification_success_message() -> str:
    return (
        "The registered local macOS facet mounted through the installed Core "
        "artifact and completed one supervised execution; every frozen native "
        "and Core-integration test passed with zero skips. The fixed source "
        "inventory and Ruff policy also passed. This does not verify CLI, HTTP, "
        "agent roles, other hosts, or other platforms."
    )


def _iter_tests(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _load_named_suite(project_root: Path, modules: tuple[str, ...]) -> unittest.TestSuite:
    test_root = project_root / "tests"
    test_path = os.fspath(test_root)
    if test_path not in sys.path:
        sys.path.insert(0, test_path)
    return unittest.defaultTestLoader.loadTestsFromNames(modules)


def _run_source_suite(project_root: Path) -> bool:
    test_root = project_root / "tests"
    discovered_names = frozenset(path.name for path in test_root.glob("test_*.py"))
    expected_names = frozenset(
        {*(f"{module}.py" for module in SOURCE_TEST_MODULES), *DEDICATED_EFFECTFUL_TEST_FILENAMES}
    )
    if discovered_names != expected_names:
        print(
            "Source verification module inventory differs from the frozen set.",
            file=sys.stderr,
        )
        return False
    suite = _load_named_suite(project_root, SOURCE_TEST_MODULES)
    tests = tuple(_iter_tests(suite))
    if len(tests) != EXPECTED_SOURCE_TEST_COUNT:
        print(
            "Source verification test inventory differs from the frozen count.",
            file=sys.stderr,
        )
        return False
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    skipped_methods = frozenset(
        getattr(test, "_testMethodName", "") for test, _reason in result.skipped
    )
    if (
        not result.wasSuccessful()
        or result.testsRun != EXPECTED_SOURCE_TEST_COUNT
        or result.errors
        or result.failures
        or result.expectedFailures
        or result.unexpectedSuccesses
        or skipped_methods != EXPECTED_SOURCE_SKIP_METHODS
        or len(result.skipped) != len(EXPECTED_SOURCE_SKIP_METHODS)
    ):
        print(
            "Source verification did not match its frozen result inventory.",
            file=sys.stderr,
        )
        return False
    return True


def _run_exact_dedicated_suite(
    project_root: Path,
    *,
    pattern: str,
    expected_methods: frozenset[str],
    evidence_label: str,
) -> bool:
    suite = unittest.defaultTestLoader.discover(
        os.fspath(project_root / "tests"),
        pattern=pattern,
    )
    tests = tuple(_iter_tests(suite))
    method_names = tuple(getattr(test, "_testMethodName", None) for test in tests)
    if len(method_names) != len(expected_methods) or frozenset(method_names) != expected_methods:
        print(
            f"Dedicated {evidence_label} suite does not contain the exact expected "
            "test set; native execution readiness was not established.",
            file=sys.stderr,
        )
        return False

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if (
        not result.wasSuccessful()
        or result.testsRun != len(expected_methods)
        or result.skipped
        or result.errors
        or result.failures
        or result.expectedFailures
        or result.unexpectedSuccesses
    ):
        print(
            f"Dedicated {evidence_label} suite did not run every expected test "
            "with zero skips; native execution readiness was not established.",
            file=sys.stderr,
        )
        return False
    return True


def _run_dedicated_core_integration_suite(project_root: Path) -> bool:
    return _run_exact_dedicated_suite(
        project_root,
        pattern="test_macos_provider_core_integration.py",
        expected_methods=EXPECTED_CORE_INTEGRATION_TEST_METHODS,
        evidence_label="Core integration",
    )


def _run_dedicated_native_evidence_suite(project_root: Path) -> bool:
    return _run_exact_dedicated_suite(
        project_root,
        pattern="test_macos_private_executor_native.py",
        expected_methods=EXPECTED_NATIVE_TEST_METHODS,
        evidence_label="native mechanics",
    )


def _suite_child_temp_root() -> PrivateVerifierTempRoot:
    selected = os.environ.get("TMPDIR")
    if not selected:
        raise VerificationError("suite child has no private verifier temp root")
    path = Path(selected)
    return PrivateVerifierTempRoot(
        path=path,
        identity=_private_verifier_temp_identity(path),
    )


def _require_suite_child_environment(
    temporary_root: PrivateVerifierTempRoot,
    catalog: CoreCatalogSnapshot,
) -> None:
    expected = _verification_environment(temporary_root, catalog)
    allowed_platform_injected = {"__CF_USER_TEXT_ENCODING"}
    unexpected = set(os.environ) - set(expected) - allowed_platform_injected
    if unexpected or any(os.environ.get(name) != value for name, value in expected.items()):
        raise VerificationError("suite child environment is not closed")


def _run_suite_child(mode: str) -> int:
    if sys.flags.isolated != 1 or sys.flags.dont_write_bytecode != 1:
        raise VerificationError("suite child requires canonical Python -I -B flags")
    project_root = Path(__file__).resolve().parents[1]
    temporary_root = _suite_child_temp_root()
    core_package_root = _installed_core_package_root()
    catalog = _core_catalog_snapshot()
    _require_suite_child_environment(temporary_root, catalog)
    if mode in {"native", "core-integration"} and not _native_evidence_eligible(
        project_root,
        core_package_root,
        temporary_root=temporary_root,
    ):
        raise VerificationError("suite child host is ineligible for native release evidence")
    if mode == "source":
        passed = _run_source_suite(project_root)
    elif mode == "native":
        passed = _run_dedicated_native_evidence_suite(project_root)
    elif mode == "core-integration":
        passed = _run_dedicated_core_integration_suite(project_root)
    else:
        raise VerificationError("suite child mode is invalid")
    _require_loaded_core_provenance(core_package_root)
    _require_private_verifier_temp_current(temporary_root)
    return int(not passed)


def _run_suite_phase(
    mode: str,
    *,
    project_root: Path,
    environment: dict[str, str],
    temporary_root: PrivateVerifierTempRoot,
    timeout: int,
) -> None:
    _run_checked_phase(
        (
            sys.executable,
            "-I",
            "-B",
            os.fspath(Path(__file__).resolve()),
            "--_suite-child",
            mode,
        ),
        project_root=project_root,
        environment=environment,
        temporary_root=temporary_root,
        phase=mode + "-tests",
        timeout=timeout,
    )


def _verification_environment(
    temporary_root: PrivateVerifierTempRoot,
    catalog: CoreCatalogSnapshot,
) -> dict[str, str]:
    temporary_path = _require_private_verifier_temp_current(temporary_root)
    return {
        CORE_CATALOG_ROOT_ENV: os.fspath(catalog.root),
        VERIFIER_TEMP_ROOT_ENV: os.fspath(temporary_path),
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": os.fspath(temporary_path),
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_CHILD_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": os.fspath(temporary_path),
        "TZ": "UTC",
        "XDG_CACHE_HOME": os.fspath(temporary_path),
        "XDG_CONFIG_HOME": os.fspath(temporary_path),
    }


def _process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except (OSError, PermissionError) as exc:
        raise VerificationError("verification process-group custody is unavailable") from exc
    return True


def _signal_process_group(group_id: int, signal_number: signal.Signals) -> None:
    try:
        os.killpg(group_id, signal_number)
    except ProcessLookupError:
        return
    except (OSError, PermissionError) as exc:
        raise VerificationError("verification process-group cleanup failed") from exc


def _wait_for_process_group_exit(group_id: int, *, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while _process_group_exists(group_id):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(0.05, remaining))
    return True


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    group_id = process.pid
    _signal_process_group(group_id, signal.SIGTERM)
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    if _process_group_exists(group_id):
        _signal_process_group(group_id, signal.SIGKILL)
    try:
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise VerificationError("verification process leader could not be reaped") from exc
    if not _wait_for_process_group_exit(
        group_id,
        timeout=PROCESS_TERMINATION_GRACE_SECONDS,
    ):
        raise VerificationError("verification descendant process group survived cleanup")


def _run_checked_phase(
    command: tuple[str, ...],
    *,
    project_root: Path,
    environment: dict[str, str],
    temporary_root: PrivateVerifierTempRoot,
    phase: str,
    timeout: int,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise VerificationError("verification phase timeout is invalid")
    _require_private_verifier_temp_current(temporary_root)
    print(f"verify-phase={phase}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=project_root,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise VerificationError(f"verification phase could not start: {phase}") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process)
        _require_private_verifier_temp_current(temporary_root)
        raise VerificationError(f"verification phase timed out: {phase}") from exc
    except BaseException as primary:
        try:
            _terminate_process_group(process)
        except VerificationError as cleanup_error:
            primary.add_note(f"process-group cleanup also failed: {cleanup_error}")
        raise
    if returncode != 0:
        _terminate_process_group(process)
        _require_private_verifier_temp_current(temporary_root)
        raise VerificationError(f"verification phase failed: {phase}")
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        _require_private_verifier_temp_current(temporary_root)
        raise VerificationError(f"verification phase left descendants: {phase}")
    _require_private_verifier_temp_current(temporary_root)


def _run_captured_phase(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    temporary_root: PrivateVerifierTempRoot,
    phase: str,
    timeout: int,
) -> bytes:
    if type(timeout) is not int or timeout <= 0:
        raise VerificationError("verification phase timeout is invalid")
    _require_private_verifier_temp_current(temporary_root)
    print(f"verify-phase={phase}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=temporary_root.path,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as exc:
        raise VerificationError(f"verification phase could not start: {phase}") from exc
    try:
        stdout, _stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.communicate(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
        _require_private_verifier_temp_current(temporary_root)
        raise VerificationError(f"verification phase timed out: {phase}") from exc
    except BaseException as primary:
        try:
            _terminate_process_group(process)
        except VerificationError as cleanup_error:
            primary.add_note(f"process-group cleanup also failed: {cleanup_error}")
        raise
    if process.returncode != 0:
        _terminate_process_group(process)
        raise VerificationError(f"verification phase failed: {phase}")
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        raise VerificationError(f"verification phase left descendants: {phase}")
    _require_private_verifier_temp_current(temporary_root)
    return stdout


def _isolated_supervisor_uses_installed_core(
    core_package_root: Path,
    *,
    environment: dict[str, str],
    temporary_root: PrivateVerifierTempRoot,
) -> bool:
    probe = "\n".join(
        (
            "import branespace",
            "from branespace.app.runtime import computer_supervisor_worker",
            "print(branespace.__file__)",
            "print(computer_supervisor_worker.__file__)",
        )
    )
    try:
        stdout = _run_captured_phase(
            (sys.executable, "-I", "-B", "-c", probe),
            environment=environment,
            temporary_root=temporary_root,
            phase="installed-core-import-probe",
            timeout=ISOLATED_SUPERVISOR_TIMEOUT_SECONDS,
        )
        imported_paths = tuple(
            Path(os.fsdecode(line)).resolve(strict=True) for line in stdout.splitlines()
        )
    except OSError, RuntimeError, VerificationError:
        return False
    return imported_paths == (
        core_package_root / "__init__.py",
        core_package_root / "app" / "runtime" / "computer_supervisor_worker.py",
    )


def _ruff_executable() -> Path:
    prefix = Path(sys.prefix).resolve(strict=True)
    interpreter = Path(sys.executable)
    try:
        lexical_interpreter = interpreter.absolute()
        lexical_interpreter.relative_to(Path(sys.prefix).absolute())
        if not lexical_interpreter.is_file() or not os.access(
            lexical_interpreter,
            os.X_OK,
        ):
            raise VerificationError("selected Python is unavailable")
        candidate = (lexical_interpreter.parent / "ruff").resolve(strict=True)
    except OSError as exc:
        raise VerificationError("Ruff is unavailable beside the selected Python") from exc
    except ValueError as exc:
        raise VerificationError("selected Python is outside its interpreter prefix") from exc
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise VerificationError("Ruff is unavailable beside the selected Python")
    try:
        candidate.relative_to(prefix)
    except ValueError as exc:
        raise VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def _run_ruff(
    project_root: Path,
    *,
    environment: dict[str, str],
    temporary_root: PrivateVerifierTempRoot,
) -> bool:
    executable = _ruff_executable()
    for arguments in (
        ("check", "--no-cache", "."),
        ("format", "--check", "--no-cache", "."),
    ):
        try:
            _run_checked_phase(
                (os.fspath(executable), *arguments),
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                phase="ruff-" + arguments[0],
                timeout=RUFF_PHASE_TIMEOUT_SECONDS,
            )
        except VerificationError as exc:
            raise VerificationError("Ruff verification could not run") from exc
    return True


def main(argv: list[str] | None = None) -> int:
    try:
        arguments = _arguments(argv)
        if arguments._suite_child is not None:
            return _run_suite_child(arguments._suite_child)
        if VERIFIER_PHASE_TIMEOUT_BUDGET_SECONDS > CORE_WRAPPER_PHASE_TIMEOUT_SECONDS:
            raise VerificationError("verifier phase budgets exceed the Core wrapper allocation")
        project_root = Path(__file__).resolve().parents[1]
        with _private_verifier_temp_root() as temporary_root:
            provider_before = _repository_snapshot(
                project_root,
                temporary_root=temporary_root,
            )
            core_package_root = _installed_core_package_root()
            core_before = _installed_core_file_snapshot(core_package_root)
            catalog_before = _core_catalog_snapshot()
            environment = _verification_environment(temporary_root, catalog_before)
            if not _run_ruff(
                project_root,
                environment=environment,
                temporary_root=temporary_root,
            ):
                raise VerificationError("Ruff verification failed")
            if not _native_evidence_eligible(
                project_root,
                core_package_root,
                temporary_root=temporary_root,
            ):
                raise VerificationError("host is ineligible for native release evidence")
            _run_suite_phase(
                "source",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=SOURCE_SUITE_TIMEOUT_SECONDS,
            )
            if not _isolated_supervisor_uses_installed_core(
                core_package_root,
                environment=environment,
                temporary_root=temporary_root,
            ):
                raise VerificationError(
                    "isolated computer supervisor escaped the installed Core artifact"
                )
            _run_suite_phase(
                "native",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=NATIVE_SUITE_TIMEOUT_SECONDS,
            )
            _run_suite_phase(
                "core-integration",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS,
            )
            _require_loaded_core_provenance(core_package_root)
            plugin_import_root = (
                project_root / "plugins" / "provider.computer.local_macos"
            ).resolve()
            if not _loaded_provider_modules_use_selected_checkout(plugin_import_root):
                raise VerificationError("loaded provider module provenance is invalid")
            if _core_catalog_snapshot() != catalog_before:
                raise VerificationError("Core contract catalog changed during verification")
            if _installed_core_file_snapshot(core_package_root) != core_before:
                raise VerificationError("installed Core artifact changed during verification")
            if (
                _repository_snapshot(
                    project_root,
                    temporary_root=temporary_root,
                )
                != provider_before
            ):
                raise VerificationError("provider repository changed during verification")
    except VerificationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(_verification_success_message())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
