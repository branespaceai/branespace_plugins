#!/usr/bin/env python3
"""Verify one exact local-lexical spatial checkout against installed Core."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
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
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_TRUSTED_GIT = Path("/usr/bin/git")
_TRUSTED_SYSTEM_PATH = "/usr/bin:/bin"
_TRUSTED_GIT_CONFIG = (
    ("core.attributesFile", os.devnull),
    ("core.autocrlf", "false"),
    ("core.excludesFile", os.devnull),
    ("core.filemode", "true"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", os.devnull),
    ("core.untrackedCache", "false"),
    ("core.useReplaceRefs", "false"),
)
_GIT_TIMEOUT_SECONDS = 5
_TEST_TIMEOUT_SECONDS = 90
_RUFF_TIMEOUT_SECONDS = 30
_PROCESS_CLEANUP_GRACE_SECONDS = 5
_OUTER_GIT_CALL_BUDGET = 11
_PLUGIN_GATE_ALLOCATION_SECONDS = 225
_SYSTEM_TEMP_DIRECTORY = Path("/private/tmp")
_VERIFIER_TIMEOUT_BUDGET_SECONDS = (
    _OUTER_GIT_CALL_BUDGET * _GIT_TIMEOUT_SECONDS
    + _TEST_TIMEOUT_SECONDS
    + 2 * _RUFF_TIMEOUT_SECONDS
    + 3 * _PROCESS_CLEANUP_GRACE_SECONDS
)
_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
_FORBIDDEN_INSTALLED_ENVIRONMENT = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    "PYTHONHOME",
    "PYTHONPATH",
)
_TEST_FILES = (
    "test_local_lexical_provider.py",
    "test_local_lexical_provider_v2.py",
    "test_verify.py",
)
_TEST_MODULES = (
    "tests.test_local_lexical_provider",
    "tests.test_local_lexical_provider_v2",
    "tests.test_verify",
)
_EXPECTED_TEST_COUNT = 27
_MANIFEST_FILE = "plugin.json"
_RUNTIME_FILE = "local_lexical_provider.py"
_PLUGIN_ID = "ai.branespace.spatial.local_lexical"
_PLUGIN_NAME = "Local Lexical Spatial Semantics"
_PLUGIN_VERSION = "0.3.0"
_PLUGIN_TYPE = "feature"
_PROVIDER_ID = "ai.branespace.spatial.local_lexical.default"
_RECORD_PROVIDER_ID = "ai.branespace.spatial.local_lexical.semantic_record"
_V2_PROVIDER_ID = "ai.branespace.spatial.local_lexical.neighborhood_v2"
_V2_RECORD_PROVIDER_ID = "ai.branespace.spatial.local_lexical.semantic_record_v2"


class VerificationError(RuntimeError):
    """Content-free failure at a production-verifier boundary."""


@dataclass(frozen=True, slots=True)
class RepositoryState:
    commit: str
    tracked_digest: str


@dataclass(frozen=True, slots=True)
class ArtifactBinding:
    manifest_digest: str
    runtime_digest: str


@dataclass(frozen=True, slots=True)
class GitBoundary:
    directories: tuple[tuple[str, tuple[int, ...]], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


@dataclass(frozen=True, slots=True)
class PrivateTempDirectory:
    path: Path
    identity: tuple[int, ...]


class _Registration:
    def __init__(self) -> None:
        self.capabilities: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []

    def provide_capability(self, **values: object) -> None:
        self.capabilities.append(values)

    def declare_provider_contract(self, **values: object) -> None:
        self.contracts.append(values)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify this plugin against Branespace installed in the selected venv.",
    )
    parser.add_argument("--installed-core", action="store_true")
    parser.add_argument(
        "--_test-child",
        choices=("installed", "source"),
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--_provider-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_core-package-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_source-core-root", type=Path, help=argparse.SUPPRESS)
    return parser


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = _parser()
    arguments = parser.parse_args(argv)
    if arguments._test_child is not None:
        valid_source_root = (
            arguments._test_child == "source" and arguments._source_core_root is not None
        ) or (arguments._test_child == "installed" and arguments._source_core_root is None)
        if (
            arguments.installed_core
            or arguments._provider_root is None
            or arguments._core_package_root is None
            or not valid_source_root
        ):
            parser.error("internal verifier arguments are invalid")
        return arguments
    if (
        not arguments.installed_core
        or arguments._provider_root is not None
        or arguments._core_package_root is not None
        or arguments._source_core_root is not None
    ):
        parser.error("--installed-core is required")
    return arguments


def _require_python_custody() -> None:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError("Python 3.14 is required")
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise VerificationError("the verifier requires Python -I -B")


def _controlled_environment(temporary_directory: PrivateTempDirectory) -> dict[str, str]:
    _require_private_temp_current(temporary_directory)
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": _TRUSTED_SYSTEM_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(temporary_directory.path),
    }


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
    )


def _require_system_temp_directory() -> None:
    try:
        parent_status = _SYSTEM_TEMP_DIRECTORY.lstat()
        parent_resolved = _SYSTEM_TEMP_DIRECTORY.resolve(strict=True)
    except OSError as error:
        raise VerificationError("system temp directory is unavailable") from error
    if (
        parent_resolved != _SYSTEM_TEMP_DIRECTORY
        or not stat.S_ISDIR(parent_status.st_mode)
        or parent_status.st_uid != 0
        or parent_status.st_gid != 0
        or stat.S_IMODE(parent_status.st_mode) != 0o1777
    ):
        raise VerificationError("system temp directory is unsafe")


def _private_temp_identity(path: Path) -> tuple[int, ...]:
    try:
        status = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as error:
        raise VerificationError("private verification temp directory is unavailable") from error
    if (
        resolved != path
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
    ):
        raise VerificationError("private verification temp directory is unsafe")
    return (
        status.st_dev,
        status.st_ino,
        status.st_mode,
        status.st_uid,
        status.st_gid,
        getattr(status, "st_flags", 0),
    )


def _require_private_temp_current(temporary_directory: PrivateTempDirectory) -> None:
    if _private_temp_identity(temporary_directory.path) != temporary_directory.identity:
        raise VerificationError("private verification temp directory changed")


def _create_private_temp_directory() -> PrivateTempDirectory:
    _require_system_temp_directory()
    try:
        raw_path = tempfile.mkdtemp(
            prefix="branespace-spatial-local-lexical-verifier-",
            dir=_SYSTEM_TEMP_DIRECTORY,
        )
        path = Path(raw_path).resolve(strict=True)
        return PrivateTempDirectory(path=path, identity=_private_temp_identity(path))
    except BaseException as error:
        if isinstance(error, VerificationError):
            raise
        raise VerificationError(
            "private verification temp directory could not be created"
        ) from error


def _cleanup_private_temp_directory(temporary_directory: PrivateTempDirectory) -> None:
    _require_private_temp_current(temporary_directory)
    cleanup_path = temporary_directory.path.with_name(
        "." + temporary_directory.path.name + "-cleanup-" + secrets.token_hex(16)
    )
    try:
        cleanup_path.lstat()
    except FileNotFoundError:
        pass
    except OSError as error:
        raise VerificationError("private verification temp cleanup path is unavailable") from error
    else:
        raise VerificationError("private verification temp cleanup path already exists")
    try:
        temporary_directory.path.rename(cleanup_path)
        renamed = PrivateTempDirectory(
            path=cleanup_path,
            identity=temporary_directory.identity,
        )
        _require_private_temp_current(renamed)
        original_replaced = (
            temporary_directory.path.exists() or temporary_directory.path.is_symlink()
        )
        shutil.rmtree(cleanup_path)
    except OSError as error:
        raise VerificationError("private verification temp cleanup failed") from error
    if cleanup_path.exists() or cleanup_path.is_symlink():
        raise VerificationError("private verification temp cleanup was incomplete")
    if (
        original_replaced
        or temporary_directory.path.exists()
        or temporary_directory.path.is_symlink()
    ):
        raise VerificationError("private verification temp path was replaced during cleanup")


@contextmanager
def _private_temp_directory() -> Iterator[PrivateTempDirectory]:
    temporary_directory = _create_private_temp_directory()
    try:
        yield temporary_directory
    except BaseException as primary:
        try:
            _cleanup_private_temp_directory(temporary_directory)
        except VerificationError as cleanup_error:
            primary.add_note(f"private temp cleanup also failed: {cleanup_error}")
        raise
    else:
        _cleanup_private_temp_directory(temporary_directory)


def _trusted_git_executable() -> tuple[Path, tuple[int, ...]]:
    try:
        status = _TRUSTED_GIT.lstat()
        resolved = _TRUSTED_GIT.resolve(strict=True)
    except OSError as error:
        raise VerificationError("trusted system Git is unavailable") from error
    restricted = getattr(stat, "SF_RESTRICTED", 0)
    status_flags = getattr(status, "st_flags", 0)
    if (
        resolved != _TRUSTED_GIT
        or not stat.S_ISREG(status.st_mode)
        or status.st_uid != 0
        or stat.S_IMODE(status.st_mode) & 0o022
        or not stat.S_IMODE(status.st_mode) & 0o111
        or (restricted and not status_flags & restricted)
    ):
        raise VerificationError("trusted system Git has an unsafe identity")
    return _TRUSTED_GIT, _stable_file_identity(status)


def _trusted_git_environment(temporary_directory: PrivateTempDirectory) -> dict[str, str]:
    _require_private_temp_current(temporary_directory)
    environment = {
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "/usr/bin/cat",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": _TRUSTED_SYSTEM_PATH,
        "TMPDIR": str(temporary_directory.path),
        "GIT_CONFIG_COUNT": str(len(_TRUSTED_GIT_CONFIG)),
    }
    for index, (key, value) in enumerate(_TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def _packed_refs_snapshot(
    git_directory: Path,
    *,
    root_device: int,
) -> tuple[tuple[int, ...], str] | None:
    path = git_directory / "packed-refs"
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise VerificationError("Git packed references are unavailable") from error
    try:
        content = path.read_bytes()
        after = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as error:
        raise VerificationError("Git packed references are unavailable") from error
    if (
        resolved != path
        or not stat.S_ISREG(before.st_mode)
        or before.st_dev != root_device
        or before.st_uid != os.geteuid()
        or before.st_gid != os.getegid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or getattr(before, "st_flags", 0) != 0
        or len(content) > 1_048_576
        or _stable_file_identity(before) != _stable_file_identity(after)
        or len(content) != before.st_size
        or any(b" refs/replace/" in line for line in content.splitlines())
    ):
        raise VerificationError("Git packed references are unsafe")
    return _stable_file_identity(before), hashlib.sha256(content).hexdigest()


def _git_boundary(root: Path) -> GitBoundary:
    if not root.is_absolute():
        raise VerificationError("Git metadata boundary is not canonical")
    git_directory = root / ".git"
    required_directories = (
        (root, "."),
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
        except OSError as error:
            raise VerificationError("Git metadata boundary is unavailable") from error
        if root_device is None:
            root_device = metadata.st_dev
        if (
            resolved != directory
            or not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_dev != root_device
            or metadata.st_uid != os.geteuid()
            or metadata.st_gid != os.getegid()
            or stat.S_IMODE(metadata.st_mode) & 0o022
            or getattr(metadata, "st_flags", 0) != 0
        ):
            raise VerificationError("Git metadata boundary is not canonical")
        directory_snapshots.append((relative, _stable_file_identity(metadata)))
    if root_device is None:
        raise VerificationError("Git metadata boundary is unavailable")
    for relative in (
        "commondir",
        "gitdir",
        "info/grafts",
        "objects/info/alternates",
        "refs/replace",
    ):
        try:
            (git_directory / relative).lstat()
        except FileNotFoundError:
            continue
        except OSError as error:
            raise VerificationError("Git redirection boundary is unavailable") from error
        raise VerificationError("Git repository redirection is forbidden")
    packed_refs = _packed_refs_snapshot(git_directory, root_device=root_device)
    final_snapshots: list[tuple[str, tuple[int, ...]]] = []
    for directory, relative in required_directories:
        try:
            metadata = directory.lstat()
        except OSError as error:
            raise VerificationError("Git metadata boundary is unavailable") from error
        final_snapshots.append((relative, _stable_file_identity(metadata)))
    if final_snapshots != directory_snapshots:
        raise VerificationError("Git metadata boundary changed")
    return GitBoundary(tuple(directory_snapshots), packed_refs)


def _captured(
    *arguments: str,
    temporary_directory: PrivateTempDirectory,
    timeout: int = _GIT_TIMEOUT_SECONDS,
) -> bytes:
    try:
        completed = subprocess.run(
            arguments,
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=_controlled_environment(temporary_directory),
            timeout=timeout,
        )
        _require_private_temp_current(temporary_directory)
    except (OSError, subprocess.SubprocessError) as error:
        raise VerificationError("a required local command could not run") from error
    if completed.returncode != 0:
        raise VerificationError("a required local command failed")
    return completed.stdout


def _git(
    root: Path,
    *arguments: str,
    temporary_directory: PrivateTempDirectory,
) -> bytes:
    executable, git_before = _trusted_git_executable()
    boundary_before = _git_boundary(root)
    try:
        completed = subprocess.run(
            (
                str(executable),
                "--literal-pathspecs",
                "-C",
                str(root),
                *arguments,
            ),
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=_trusted_git_environment(temporary_directory),
            timeout=_GIT_TIMEOUT_SECONDS,
        )
        git_after = _stable_file_identity(executable.lstat())
        boundary_after = _git_boundary(root)
        _require_private_temp_current(temporary_directory)
    except (OSError, subprocess.SubprocessError) as error:
        raise VerificationError("trusted Git inspection could not run") from error
    if completed.returncode != 0 or git_after != git_before or boundary_after != boundary_before:
        raise VerificationError("trusted Git inspection failed")
    return completed.stdout


def _git_text(
    root: Path,
    *arguments: str,
    temporary_directory: PrivateTempDirectory,
) -> str:
    try:
        return (
            _git(
                root,
                *arguments,
                temporary_directory=temporary_directory,
            )
            .decode("utf-8", errors="strict")
            .strip()
        )
    except UnicodeError as error:
        raise VerificationError("Git returned invalid text") from error


def _canonical_repository_root(
    value: Path,
    *,
    temporary_directory: PrivateTempDirectory,
) -> Path:
    if not value.is_absolute():
        raise VerificationError("repository root must be absolute")
    try:
        lexical = value.absolute()
        root = value.resolve(strict=True)
        boundary_before = _git_boundary(root)
        top_level = Path(
            _git_text(
                root,
                "rev-parse",
                "--show-toplevel",
                temporary_directory=temporary_directory,
            )
        ).resolve(strict=True)
        boundary_after = _git_boundary(root)
    except OSError as error:
        raise VerificationError("repository root is unavailable") from error
    if lexical != root or top_level != root or boundary_after != boundary_before:
        raise VerificationError("repository root is not one canonical Git checkout")
    return root


def _tracked_digest(root: Path, *, index: bytes, flags: bytes) -> str:
    flag_records = tuple(record for record in flags.split(b"\0") if record)
    if any(not record.startswith(b"H ") for record in flag_records):
        raise VerificationError("repository index flags are unsupported")
    flag_paths = {record[2:] for record in flag_records}
    if len(flag_paths) != len(flag_records):
        raise VerificationError("repository index flags are invalid")

    digest = hashlib.sha256()
    index_paths: set[bytes] = set()
    records = tuple(record for record in index.split(b"\0") if record)
    for record in records:
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            encoded_mode, object_id, stage = metadata.split(b" ", 2)
            relative = encoded_path.decode("utf-8", errors="strict")
        except (OSError, UnicodeError, ValueError) as error:
            raise VerificationError("repository index is invalid") from error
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
            raise VerificationError("repository index is invalid")
        path = root.joinpath(*pure.parts)
        try:
            before = path.lstat()
            content = path.read_bytes()
            after = path.lstat()
        except OSError as error:
            raise VerificationError("tracked repository material is unavailable") from error
        blob_digest = hashlib.sha1(usedforsecurity=False)
        blob_digest.update(f"blob {len(content)}\0".encode("ascii"))
        blob_digest.update(content)
        expected_mode = 0o755 if encoded_mode == b"100755" else 0o644
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or before.st_nlink != 1
            or stat.S_IMODE(before.st_mode) != expected_mode
            or _stable_file_identity(before) != _stable_file_identity(after)
            or len(content) != before.st_size
            or blob_digest.hexdigest().encode("ascii") != object_id
        ):
            raise VerificationError("tracked repository material differs from its index")
        index_paths.add(encoded_path)
        for value in (encoded_path, encoded_mode, object_id, content):
            digest.update(len(value).to_bytes(8, "big"))
            digest.update(value)
    if not records or index_paths != flag_paths:
        raise VerificationError("tracked repository inventory is invalid")
    return digest.hexdigest()


def _repository_state(
    root: Path,
    *,
    temporary_directory: PrivateTempDirectory,
    expected_commit: str | None = None,
) -> RepositoryState:
    commit = _git_text(
        root,
        "rev-parse",
        "--verify",
        "HEAD^{commit}",
        temporary_directory=temporary_directory,
    )
    if _COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError("repository HEAD is not one exact commit")
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError("repository HEAD changed")
    if _git(
        root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        temporary_directory=temporary_directory,
    ):
        raise VerificationError("repository checkout is not clean")
    if _git(
        root,
        "ls-files",
        "--others",
        "--ignored",
        "--exclude-standard",
        "-z",
        temporary_directory=temporary_directory,
    ):
        raise VerificationError("repository checkout contains ignored material")
    index = _git(
        root,
        "ls-files",
        "--stage",
        "-z",
        temporary_directory=temporary_directory,
    )
    flags = _git(
        root,
        "ls-files",
        "-v",
        "-z",
        temporary_directory=temporary_directory,
    )
    return RepositoryState(
        commit=commit,
        tracked_digest=_tracked_digest(root, index=index, flags=flags),
    )


def _regular_file_digest(root: Path, relative: str) -> str:
    try:
        path = root / relative
        status = path.lstat()
        resolved = path.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as error:
        raise VerificationError("release artifact path is invalid") from error
    if not stat.S_ISREG(status.st_mode) or resolved != path.absolute():
        raise VerificationError("release artifact is not one regular repository file")
    return "sha256:" + hashlib.sha256(resolved.read_bytes()).hexdigest()


def _artifact_binding(root: Path) -> ArtifactBinding:
    return ArtifactBinding(
        manifest_digest=_regular_file_digest(root, _MANIFEST_FILE),
        runtime_digest=_regular_file_digest(root, _RUNTIME_FILE),
    )


def _require_installed_environment() -> None:
    if any(name in os.environ for name in _FORBIDDEN_INSTALLED_ENVIRONMENT):
        raise VerificationError("installed mode forbids Core source-path environment")


def _selected_executable(
    path: Path,
    *,
    prefix: Path,
    label: str,
    allow_external_target: bool = False,
) -> Path:
    candidate = path.absolute()
    required_prefix = prefix.absolute()
    try:
        candidate.relative_to(required_prefix)
        entry_status = candidate.lstat()
        target = candidate.resolve(strict=True)
    except (OSError, ValueError) as error:
        raise VerificationError(f"selected {label} is outside its venv") from error
    if (
        not (stat.S_ISREG(entry_status.st_mode) or stat.S_ISLNK(entry_status.st_mode))
        or not target.is_file()
        or not os.access(candidate, os.X_OK)
    ):
        raise VerificationError(f"selected {label} is not executable")
    if not allow_external_target and not _is_within(target, required_prefix):
        raise VerificationError(f"selected {label} target is outside its venv")
    return candidate


def _installed_core_package_root() -> tuple[Path, Path]:
    try:
        prefix = Path(sys.prefix).resolve(strict=True)
        purelib = Path(sysconfig.get_path("purelib")).resolve(strict=True)
        purelib.relative_to(prefix)
        package_root = (purelib / "branespace").resolve(strict=True)
        package_root.relative_to(prefix)
    except (OSError, TypeError, ValueError) as error:
        raise VerificationError("installed Core package root is unavailable") from error
    if package_root.parent != purelib or not (package_root / "__init__.py").is_file():
        raise VerificationError("installed Core is not a canonical purelib package")
    return prefix, package_root


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=True).relative_to(root.resolve(strict=True))
    except OSError, ValueError:
        return False
    return True


def _require_module_origin(module: ModuleType, root: Path, *, label: str) -> Path:
    value = getattr(module, "__file__", None)
    if not isinstance(value, str):
        raise VerificationError(f"{label} has no file origin")
    try:
        origin = Path(value).resolve(strict=True)
    except OSError as error:
        raise VerificationError(f"{label} origin is unavailable") from error
    if not _is_within(origin, root):
        raise VerificationError(f"{label} escaped its required package root")
    return origin


def _require_loaded_core_origins(package_root: Path) -> int:
    modules = tuple(
        (name, module)
        for name, module in sys.modules.items()
        if module is not None and (name == "branespace" or name.startswith("branespace."))
    )
    if not modules:
        raise VerificationError("no Branespace Core modules were loaded")
    for name, module in modules:
        _require_module_origin(module, package_root, label=name)
    return len(modules)


def _load_runtime(provider_root: Path) -> ModuleType:
    runtime_path = provider_root / _RUNTIME_FILE
    spec = importlib.util.spec_from_file_location(
        "_branespace_local_lexical_verifier_runtime",
        runtime_path,
    )
    if spec is None or spec.loader is None:
        raise VerificationError("runtime artifact cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise VerificationError("runtime artifact import failed") from error
    if _require_module_origin(module, provider_root, label="runtime artifact") != runtime_path:
        raise VerificationError("runtime artifact origin drifted")
    return module


def _manifest_contract_directions(manifest: Any) -> tuple[tuple[str, str, str, str, str], ...]:
    provided = tuple(
        (
            "provides",
            capability.name,
            reference.steward_plugin_id,
            reference.contract_id,
            reference.contract_digest,
        )
        for capability in manifest.capabilities.provides
        for reference in capability.contract_references
    )
    required = tuple(
        (
            "requires",
            requirement.name,
            reference.steward_plugin_id,
            reference.contract_id,
            reference.contract_digest,
        )
        for requirement in manifest.capabilities.contract_requirements
        for reference in requirement.accepts
    )
    return (*provided, *required)


def _require_manifest_and_runtime(provider_root: Path) -> None:
    try:
        from branespace.app.runtime.plugin_manifest_io import load_plugin_manifest
        from branespace.kernel.domain.extensions.plugins import ManifestValidationPhase
        from branespace.plugin_api.contracts.spatial import (
            semantic_neighborhood_rank_v1 as contract,
        )
        from branespace.plugin_api.contracts.spatial import (
            semantic_neighborhood_rank_v2 as contract_v2,
        )
        from branespace.plugin_api.contracts.spatial import (
            semantic_record_neighborhood_rank_v1 as record_contract,
        )
        from branespace.plugin_api.contracts.spatial import (
            semantic_record_neighborhood_rank_v2 as record_contract_v2,
        )

        manifest = load_plugin_manifest(
            provider_root / _MANIFEST_FILE,
            phase=ManifestValidationPhase.ACTIVATION,
        )
    except Exception as error:
        raise VerificationError("installed Core rejected the plugin manifest") from error

    expected_reference = (
        contract.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_CAPABILITY_NAME,
        contract.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_CONTRACT_STEWARD_PLUGIN_ID,
        contract.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_CONTRACT_ID,
        contract.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_CONTRACT_DIGEST,
    )
    expected_record_reference = (
        record_contract.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_CAPABILITY_NAME,
        record_contract.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_CONTRACT_STEWARD_PLUGIN_ID,
        record_contract.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_CONTRACT_ID,
        record_contract.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_CONTRACT_DIGEST,
    )
    expected_v2_reference = (
        contract_v2.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CAPABILITY_NAME,
        contract_v2.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CONTRACT_STEWARD_PLUGIN_ID,
        contract_v2.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CONTRACT_ID,
        contract_v2.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CONTRACT_DIGEST,
    )
    expected_record_v2_reference = (
        record_contract_v2.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CAPABILITY_NAME,
        record_contract_v2.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CONTRACT_STEWARD_PLUGIN_ID,
        record_contract_v2.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CONTRACT_ID,
        record_contract_v2.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CONTRACT_DIGEST,
    )
    expected_contracts = (
        ("provides", *expected_reference),
        ("provides", *expected_v2_reference),
        ("provides", *expected_record_reference),
        ("provides", *expected_record_v2_reference),
        ("requires", *expected_reference),
        ("requires", *expected_v2_reference),
        ("requires", *expected_record_reference),
        ("requires", *expected_record_v2_reference),
    )
    manifest_identity = (
        manifest.id,
        manifest.name,
        manifest.version,
        manifest.type,
        dict(manifest.entrypoints),
        tuple(manifest.runtime_artifacts),
    )
    if manifest_identity != (
        _PLUGIN_ID,
        _PLUGIN_NAME,
        _PLUGIN_VERSION,
        _PLUGIN_TYPE,
        {"python": "local_lexical_provider:register"},
        (_RUNTIME_FILE,),
    ):
        raise VerificationError("plugin manifest identity drifted")
    if _manifest_contract_directions(manifest) != expected_contracts:
        raise VerificationError("plugin contract direction or identity drifted")
    provided = manifest.capabilities.provides
    if (
        len(provided) != 2
        or provided[0].name != expected_reference[0]
        or provided[1].name != expected_record_reference[0]
        or any(str(capability.risk_class) != "low" for capability in provided)
        or tuple(manifest.capabilities.requires)
        != (expected_reference[0], expected_record_reference[0])
        or manifest.capabilities.contracts
        or len(manifest.capabilities.contract_requirements) != 2
        or manifest.brane_types
        or manifest.relation_types
        or manifest.event_types
        or manifest.projections
        or manifest.streams
        or manifest.migrations
        or manifest.settings_schema
        or manifest.settings_actions
        or manifest.metadata_facet_schemas
        or manifest.connection_types
    ):
        raise VerificationError("plugin activation declaration drifted")

    runtime = _load_runtime(provider_root)
    runtime_contract = (
        runtime.SEMANTIC_NEIGHBORHOOD_CAPABILITY_NAME,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_STEWARD_PLUGIN_ID,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_ID,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_DIGEST,
    )
    if runtime_contract != expected_reference:
        raise VerificationError("runtime contract identity drifted")
    runtime_record_contract = (
        runtime.SEMANTIC_RECORD_NEIGHBORHOOD_CAPABILITY_NAME,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_STEWARD_PLUGIN_ID,
        runtime.SEMANTIC_RECORD_NEIGHBORHOOD_CONTRACT_ID,
        runtime.SEMANTIC_RECORD_NEIGHBORHOOD_CONTRACT_DIGEST,
    )
    if runtime_record_contract != expected_record_reference:
        raise VerificationError("runtime semantic-record contract identity drifted")
    runtime_v2_contract = (
        runtime.SEMANTIC_NEIGHBORHOOD_CAPABILITY_NAME,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_STEWARD_PLUGIN_ID,
        runtime.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CONTRACT_ID,
        runtime.SPATIAL_SEMANTIC_NEIGHBORHOOD_RANK_V2_CONTRACT_DIGEST,
    )
    if runtime_v2_contract != expected_v2_reference:
        raise VerificationError("runtime v2 contract identity drifted")
    runtime_record_v2_contract = (
        runtime.SEMANTIC_RECORD_NEIGHBORHOOD_CAPABILITY_NAME,
        runtime.SEMANTIC_NEIGHBORHOOD_CONTRACT_STEWARD_PLUGIN_ID,
        runtime.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CONTRACT_ID,
        runtime.SPATIAL_SEMANTIC_RECORD_NEIGHBORHOOD_RANK_V2_CONTRACT_DIGEST,
    )
    if runtime_record_v2_contract != expected_record_v2_reference:
        raise VerificationError("runtime semantic-record v2 contract identity drifted")
    if (
        runtime.LOCAL_LEXICAL_PLUGIN_ID != _PLUGIN_ID
        or runtime.LOCAL_LEXICAL_PROVIDER_ID != _PROVIDER_ID
        or runtime.LOCAL_LEXICAL_RECORD_PROVIDER_ID != _RECORD_PROVIDER_ID
        or runtime.LOCAL_LEXICAL_V2_PROVIDER_ID != _V2_PROVIDER_ID
        or runtime.LOCAL_LEXICAL_RECORD_V2_PROVIDER_ID != _V2_RECORD_PROVIDER_ID
    ):
        raise VerificationError("runtime provider identity drifted")
    registration = _Registration()
    runtime.register(registration)
    expected_capability_metadata = [
        {
            "provider_id": _PROVIDER_ID,
            "capability_name": expected_reference[0],
            "risk_class": "low",
        },
        {
            "provider_id": _RECORD_PROVIDER_ID,
            "capability_name": expected_record_reference[0],
            "risk_class": "low",
        },
        {
            "provider_id": _V2_PROVIDER_ID,
            "capability_name": expected_v2_reference[0],
            "risk_class": "low",
        },
        {
            "provider_id": _V2_RECORD_PROVIDER_ID,
            "capability_name": expected_record_v2_reference[0],
            "risk_class": "low",
        },
    ]
    capability_metadata = [
        {key: value for key, value in capability.items() if key != "handler"}
        for capability in registration.capabilities
    ]
    handlers = [capability.get("handler") for capability in registration.capabilities]
    v2_message_provider = getattr(handlers[2], "__self__", None) if len(handlers) == 4 else None
    v2_record_provider = getattr(handlers[3], "__self__", None) if len(handlers) == 4 else None
    expected_contract_registration = [
        {
            "provider_id": _PROVIDER_ID,
            "steward_plugin_id": expected_reference[1],
            "contract_id": expected_reference[2],
            "contract_digest": expected_reference[3],
        },
        {
            "provider_id": _RECORD_PROVIDER_ID,
            "steward_plugin_id": expected_record_reference[1],
            "contract_id": expected_record_reference[2],
            "contract_digest": expected_record_reference[3],
        },
        {
            "provider_id": _V2_PROVIDER_ID,
            "steward_plugin_id": expected_v2_reference[1],
            "contract_id": expected_v2_reference[2],
            "contract_digest": expected_v2_reference[3],
        },
        {
            "provider_id": _V2_RECORD_PROVIDER_ID,
            "steward_plugin_id": expected_record_v2_reference[1],
            "contract_id": expected_record_v2_reference[2],
            "contract_digest": expected_record_v2_reference[3],
        },
    ]
    if (
        capability_metadata != expected_capability_metadata
        or len(handlers) != 4
        or handlers[0] is not runtime.handle_semantic_neighborhood_rank
        or handlers[1] is not runtime.handle_semantic_record_neighborhood_rank
        or type(v2_message_provider) is not runtime._LocalLexicalV2SnapshotProvider
        or type(v2_record_provider) is not runtime._LocalLexicalV2SnapshotProvider
        or v2_message_provider._lane != "message"
        or v2_record_provider._lane != "record"
        or getattr(handlers[2], "__name__", None) != "handle"
        or getattr(handlers[3], "__name__", None) != "handle"
        or registration.contracts != expected_contract_registration
    ):
        raise VerificationError("runtime registration drifted")


def _require_test_inventory(provider_root: Path) -> None:
    try:
        tests_root = (provider_root / "tests").resolve(strict=True)
        paths = tuple(sorted(tests_root.rglob("test_*.py")))
        actual = tuple(str(path.relative_to(tests_root)) for path in paths)
    except (OSError, ValueError) as error:
        raise VerificationError("test inventory is unavailable") from error
    if actual != _TEST_FILES:
        raise VerificationError("repository-owned test inventory drifted")
    for path in paths:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise VerificationError("repository-owned test inventory is not regular")


def _result_is_exact(result: unittest.TestResult) -> bool:
    return (
        result.testsRun == _EXPECTED_TEST_COUNT
        and not result.errors
        and not result.failures
        and not result.skipped
        and not result.expectedFailures
        and not result.unexpectedSuccesses
        and result.wasSuccessful()
    )


def _process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except OSError as error:
        raise VerificationError("verification process-group custody is unavailable") from error
    return True


def _signal_process_group(group_id: int, signal_number: int) -> None:
    try:
        os.killpg(group_id, signal_number)
    except ProcessLookupError:
        return
    except OSError as error:
        raise VerificationError("verification process-group cleanup failed") from error


def _wait_for_process_group_exit(group_id: int, *, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while _process_group_exists(group_id):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(0.05, remaining))
    return True


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    _signal_process_group(process.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=_PROCESS_CLEANUP_GRACE_SECONDS)
    if not _process_group_exists(process.pid):
        return
    _signal_process_group(process.pid, signal.SIGKILL)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=_PROCESS_CLEANUP_GRACE_SECONDS)
    if not _wait_for_process_group_exit(
        process.pid,
        timeout=_PROCESS_CLEANUP_GRACE_SECONDS,
    ):
        raise VerificationError("verification process group could not be reaped")


def _run_test_child(
    mode: str,
    provider_root: Path,
    core_package_root: Path,
    source_core_root: Path | None,
) -> int:
    _require_python_custody()
    provider_root = provider_root.resolve(strict=True)
    core_package_root = core_package_root.resolve(strict=True)
    sys.path.insert(0, str(provider_root))
    if mode == "source":
        if source_core_root is None:
            raise VerificationError("source rehearsal root is required")
        sys.path.insert(1, str(source_core_root.resolve(strict=True)))

    try:
        import branespace
    except Exception as error:
        raise VerificationError("installed Core import failed") from error

    _require_module_origin(branespace, core_package_root, label="branespace")
    _require_manifest_and_runtime(provider_root)
    _require_test_inventory(provider_root)
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestLoader().loadTestsFromNames(_TEST_MODULES)
    )
    summary = {
        "core_modules": _require_loaded_core_origins(core_package_root),
        "errors": len(result.errors),
        "expected_failures": len(result.expectedFailures),
        "failures": len(result.failures),
        "skipped": len(result.skipped),
        "tests_run": result.testsRun,
        "unexpected_successes": len(result.unexpectedSuccesses),
    }
    print("verify-test-summary=" + json.dumps(summary, sort_keys=True), flush=True)
    return int(not _result_is_exact(result))


def _run_checked(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    temporary_directory: PrivateTempDirectory,
    phase: str,
    timeout: int,
) -> None:
    print(f"verify-phase={phase}", flush=True)
    if type(timeout) is not int or timeout <= 0:
        raise VerificationError("verification phase timeout is invalid")
    _require_private_temp_current(temporary_directory)
    if environment.get("TMPDIR") != str(temporary_directory.path):
        raise VerificationError("verification phase temp environment drifted")
    try:
        process = subprocess.Popen(
            command,
            cwd=_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as error:
        raise VerificationError(f"verification phase could not run: {phase}") from error
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        _terminate_process_group(process)
        _require_private_temp_current(temporary_directory)
        raise VerificationError(f"verification phase timed out: {phase}") from error
    except BaseException as primary:
        try:
            _terminate_process_group(process)
        except VerificationError as cleanup_error:
            primary.add_note(f"process-group cleanup also failed: {cleanup_error}")
        raise
    if returncode != 0:
        _terminate_process_group(process)
        _require_private_temp_current(temporary_directory)
        raise VerificationError(f"verification phase failed: {phase}")
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        _require_private_temp_current(temporary_directory)
        raise VerificationError(f"verification phase left descendants: {phase}")
    _require_private_temp_current(temporary_directory)


def _verify_installed() -> dict[str, object]:
    _require_python_custody()
    _require_installed_environment()
    with _private_temp_directory() as temporary_directory:
        provider_root = _canonical_repository_root(
            _ROOT,
            temporary_directory=temporary_directory,
        )
        before = _repository_state(
            provider_root,
            temporary_directory=temporary_directory,
        )
        artifacts_before = _artifact_binding(provider_root)
        prefix, core_package_root = _installed_core_package_root()
        interpreter = _selected_executable(
            Path(sys.executable),
            prefix=prefix,
            label="Python",
            allow_external_target=True,
        )
        ruff = _selected_executable(interpreter.parent / "ruff", prefix=prefix, label="Ruff")
        environment = _controlled_environment(temporary_directory)

        _run_checked(
            (
                str(interpreter),
                "-I",
                "-B",
                str(Path(__file__).resolve()),
                "--_test-child",
                "installed",
                "--_provider-root",
                str(provider_root),
                "--_core-package-root",
                str(core_package_root),
            ),
            environment=environment,
            temporary_directory=temporary_directory,
            phase="tests",
            timeout=_TEST_TIMEOUT_SECONDS,
        )
        _run_checked(
            (str(ruff), "check", "--no-cache", "."),
            environment=environment,
            temporary_directory=temporary_directory,
            phase="ruff-check",
            timeout=_RUFF_TIMEOUT_SECONDS,
        )
        _run_checked(
            (str(ruff), "format", "--check", "--no-cache", "."),
            environment=environment,
            temporary_directory=temporary_directory,
            phase="ruff-format",
            timeout=_RUFF_TIMEOUT_SECONDS,
        )

        after = _repository_state(
            provider_root,
            temporary_directory=temporary_directory,
            expected_commit=before.commit,
        )
        if after != before or _artifact_binding(provider_root) != artifacts_before:
            raise VerificationError("repository identity changed during verification")
        return {
            "core_mode": "installed",
            "manifest_digest": artifacts_before.manifest_digest,
            "provider_commit": before.commit,
            "provider_tracked_digest": before.tracked_digest,
            "result": "passed",
            "runtime_digest": artifacts_before.runtime_digest,
            "tests": _EXPECTED_TEST_COUNT,
        }


def main(argv: list[str] | None = None) -> int:
    try:
        arguments = _parse_args(sys.argv[1:] if argv is None else argv)
        if arguments._test_child is not None:
            return _run_test_child(
                arguments._test_child,
                arguments._provider_root,
                arguments._core_package_root,
                arguments._source_core_root,
            )
        summary = _verify_installed()
    except VerificationError as error:
        print(f"verification failed: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("verification failed: a local verifier boundary is unavailable", file=sys.stderr)
        return 1
    print("verify-result=" + json.dumps(summary, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
