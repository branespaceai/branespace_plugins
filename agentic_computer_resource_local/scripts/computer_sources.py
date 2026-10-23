"""Closed filesystem and system-tool inputs for the macOS release verifier."""

from __future__ import annotations

import contextlib
import hashlib
import os
import secrets
import shutil
import stat
import subprocess
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

SYSTEM_COMPILER_EXECUTABLE = Path("/usr/bin/cc")


SYSTEM_GIT_EXECUTABLE = Path("/usr/bin/git")


SYSTEM_GIT_PATH_DIRECTORIES = (Path("/usr/bin"), Path("/bin"))


SYSTEM_GIT_TEMP_DIRECTORY = Path("/private/tmp")


SYSTEM_TEMP_ALIAS = Path("/tmp")


TRUSTED_CHILD_PATH = "/usr/bin:/bin"


GIT_INVOCATION_TIMEOUT_SECONDS = 5


MAX_TRACKED_FILE_COUNT = 16_384


MAX_GIT_INVOCATION_COUNT = 2 * 7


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
class PrivateVerifierTempRoot:
    path: Path
    identity: tuple[int, ...]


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
    input_bytes: bytes | None = None,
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
            **({"stdin": subprocess.DEVNULL} if input_bytes is None else {"input": input_bytes}),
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


def provider_repository_root(project_root: Path) -> Path:
    """Admit a standalone project or its exact direct child in the plugin repository."""
    try:
        if project_root != project_root.resolve(strict=True) or not project_root.is_dir():
            raise VerificationError("provider project root is not canonical")
        if (project_root / ".git").exists() or (project_root / ".git").is_symlink():
            root = project_root
        elif project_root.name == "agentic_computer_resource_local":
            root = project_root.parent
        else:
            raise VerificationError("provider project has no supported repository layout")
        _git_repository_boundary_snapshot(root)
        return root
    except OSError as exc:
        raise VerificationError("provider project root is unavailable") from exc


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
    tree = _run_git(
        root,
        "ls-tree",
        "-r",
        "-z",
        "--full-tree",
        commit,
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
            tree=tree,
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
    tree: bytes,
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
    committed_index: set[bytes] = set()
    for record in tree.split(b"\0"):
        if not record:
            continue
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            encoded_mode, kind, object_id = metadata.split(b" ")
        except ValueError as exc:
            raise VerificationError("provider repository committed tree is invalid") from exc
        entry = encoded_mode + b" " + object_id + b" 0\t" + encoded_path
        if kind != b"blob" or entry in committed_index:
            raise VerificationError("provider repository committed tree is invalid")
        committed_index.add(entry)
    if committed_index != set(index_records) or len(committed_index) != len(index_records):
        raise VerificationError("provider repository index differs from its committed tree")
    parsed: list[tuple[bytes, bytes, str, PurePosixPath]] = []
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
            or pure.as_posix() != relative
            or encoded_path in index_paths
        ):
            raise VerificationError("provider repository index is invalid")
        index_paths.add(encoded_path)
        parsed.append((encoded_mode, object_id, relative, pure))
    if index_paths != flag_paths or len(flag_records) != len(index_paths) or not parsed:
        raise VerificationError("provider repository tracked inventory is invalid")
    # One bounded Git process supplies exact committed bytes, including duplicate blobs.
    # Keep the byte comparison: a Git SHA-1 match alone is not that same evidence.
    blobs = _run_git(
        project_root,
        "cat-file",
        "--batch",
        temporary_root=temporary_root,
        input_bytes=b"".join(object_id + b"\n" for _, object_id, _, _ in parsed),
    )
    offset = 0
    for encoded_mode, object_id, relative, pure in parsed:
        header_end = blobs.find(b"\n", offset)
        try:
            found_id, kind, encoded_size = blobs[offset:header_end].split(b" ")
            size = int(encoded_size)
        except ValueError as exc:
            raise VerificationError("provider repository committed blob is invalid") from exc
        blob_end = header_end + 1 + size
        if (
            header_end < offset
            or found_id != object_id
            or kind != b"blob"
            or size < 0
            or encoded_size != str(size).encode("ascii")
            or blobs[blob_end : blob_end + 1] != b"\n"
        ):
            raise VerificationError("provider repository committed blob is invalid")
        committed_contents = blobs[header_end + 1 : blob_end]
        offset = blob_end + 1
        candidate = project_root.joinpath(*pure.parts)
        try:
            before = candidate.lstat()
            contents = candidate.read_bytes()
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
        records.append(
            (
                relative,
                expected_mode,
                len(contents),
                hashlib.sha256(contents).hexdigest(),
            )
        )
    if offset != len(blobs):
        raise VerificationError("provider repository committed blobs contain trailing data")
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
