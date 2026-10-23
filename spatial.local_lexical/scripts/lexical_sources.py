"""Repository and temporary-file custody for this plugin verifier."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import shutil
import stat
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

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


_SYSTEM_TEMP_DIRECTORY = Path("/private/tmp")


_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")


class VerificationError(RuntimeError):
    """Content-free failure at a production-verifier boundary."""


@dataclass(frozen=True, slots=True)
class RepositoryState:
    commit: str
    tracked_digest: str


@dataclass(frozen=True, slots=True)
class GitBoundary:
    directories: tuple[tuple[str, tuple[int, ...]], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


@dataclass(frozen=True, slots=True)
class PrivateTempDirectory:
    path: Path
    identity: tuple[int, ...]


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


def provider_repository_root(project: Path) -> Path:
    """Locate only a standalone project or its direct catalog checkout."""
    if not project.is_absolute():
        raise VerificationError("provider project must be an absolute path")
    try:
        if project.resolve(strict=True) != project or not project.is_dir():
            raise VerificationError("provider project must be one canonical directory")
        try:
            (project / ".git").lstat()
        except FileNotFoundError:
            if project.name != "spatial.local_lexical":
                raise VerificationError(
                    "provider project is not a supported repository layout"
                ) from None
            return project.parent
    except OSError as exc:
        raise VerificationError("provider project is unavailable") from exc
    return project
