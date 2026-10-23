"""Exact Git source verification for this provider's release tooling."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")


TRUSTED_GIT = Path("/usr/bin/git")


TRUSTED_SYSTEM_PATH = "/usr/bin:/bin"


TRUSTED_GIT_CONFIG = (
    ("core.attributesFile", os.devnull),
    ("core.autocrlf", "false"),
    ("core.excludesFile", os.devnull),
    ("core.filemode", "true"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", "/dev/null"),
    ("core.untrackedCache", "false"),
    ("core.useReplaceRefs", "false"),
)


GIT_TIMEOUT_SECONDS = 5


MAX_PACKED_REFS_BYTES = 1_048_576


class VerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class RepositoryState:
    root: Path
    commit: str
    tracked_digest: str


@dataclass(frozen=True)
class TreeEntry:
    mode: bytes
    object_id: bytes


@dataclass(frozen=True)
class GitObjectAuthoritySnapshot:
    identities: tuple[tuple[str, tuple[int, ...] | None], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


class StreamingDigest(Protocol):
    def update(self, value: bytes, /) -> None: ...


def stable_file_identity(value: os.stat_result) -> tuple[int, ...]:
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


def trusted_git_executable() -> str:
    try:
        status = TRUSTED_GIT.lstat()
        resolved = TRUSTED_GIT.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("trusted system Git is unavailable") from exc
    restricted = getattr(stat, "SF_RESTRICTED", 0)
    status_flags = getattr(status, "st_flags", 0)
    if (
        resolved != TRUSTED_GIT
        or not stat.S_ISREG(status.st_mode)
        or status.st_uid != 0
        or stat.S_IMODE(status.st_mode) & 0o022
        or not stat.S_IMODE(status.st_mode) & 0o111
        or (restricted and not status_flags & restricted)
    ):
        raise VerificationError("trusted system Git has an unsafe filesystem identity")
    return str(TRUSTED_GIT)


def trusted_git_environment() -> dict[str, str]:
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
        "PATH": TRUSTED_SYSTEM_PATH,
        "TMPDIR": "/tmp",
        "GIT_CONFIG_COUNT": str(len(TRUSTED_GIT_CONFIG)),
    }
    for index, (key, value) in enumerate(TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def _metadata_directory_identity(path: Path) -> tuple[int, ...]:
    try:
        status = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("Git object authority is unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) & 0o022
    ):
        raise VerificationError("Git object authority has an unsafe identity")
    return stable_file_identity(status)


def _packed_refs_snapshot(git_directory: Path) -> tuple[tuple[int, ...], str] | None:
    path = git_directory / "packed-refs"
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    try:
        opened = os.fstat(descriptor)
        if opened.st_size > MAX_PACKED_REFS_BYTES:
            raise VerificationError("Git packed references are unsafe")
        content = bytearray()
        while chunk := os.read(descriptor, 65_536):
            content.extend(chunk)
        final = os.fstat(descriptor)
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    finally:
        os.close(descriptor)
    try:
        after = path.lstat()
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    identity = stable_file_identity(before)
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or identity != stable_file_identity(opened)
        or identity != stable_file_identity(final)
        or identity != stable_file_identity(after)
        or len(content) != before.st_size
        or any(b" refs/replace/" in line for line in content.splitlines())
    ):
        raise VerificationError("Git packed references are unsafe")
    return identity, hashlib.sha256(content).hexdigest()


def git_object_authority_snapshot(root: Path) -> GitObjectAuthoritySnapshot:
    git_directory = root / ".git"
    identities = tuple(
        (relative, _metadata_directory_identity(path))
        for relative, path in (
            (".", root),
            (".git", git_directory),
            (".git/objects", git_directory / "objects"),
            (".git/objects/info", git_directory / "objects" / "info"),
            (".git/info", git_directory / "info"),
            (".git/refs", git_directory / "refs"),
        )
    )
    for relative in (
        "commondir",
        "gitdir",
        "objects/info/alternates",
        "info/grafts",
        "refs/replace",
    ):
        try:
            (git_directory / relative).lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise VerificationError("Git redirection authority is unavailable") from exc
        raise VerificationError("Git repository redirection is forbidden")
    return GitObjectAuthoritySnapshot(
        identities=identities,
        packed_refs=_packed_refs_snapshot(git_directory),
    )


def git_bytes(root: Path, *arguments: str) -> bytes:
    executable = Path(trusted_git_executable())
    try:
        executable_before = stable_file_identity(executable.lstat())
        authority_before = git_object_authority_snapshot(root)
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
            env=trusted_git_environment(),
            timeout=GIT_TIMEOUT_SECONDS,
        )
        executable_after = stable_file_identity(executable.lstat())
        authority_after = git_object_authority_snapshot(root)
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError("trusted Git inspection could not run") from exc
    if (
        completed.returncode != 0
        or executable_after != executable_before
        or authority_after != authority_before
    ):
        raise VerificationError("trusted Git inspection failed")
    return completed.stdout


def git_text(root: Path, *arguments: str) -> str:
    try:
        return git_bytes(root, *arguments).decode("utf-8", errors="strict").strip()
    except UnicodeError as exc:
        raise VerificationError("trusted Git returned non-UTF-8 output") from exc


def resolve_repository_root(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise VerificationError(f"{label} must be an absolute path")
    try:
        lexical = value.absolute()
        root = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} is unavailable") from exc
    if lexical != root or not root.is_dir():
        raise VerificationError(f"{label} must name a directory")
    authority_before = git_object_authority_snapshot(root)
    top_level = Path(git_text(root, "rev-parse", "--show-toplevel")).resolve(strict=True)
    authority_after = git_object_authority_snapshot(root)
    if top_level != root or authority_after != authority_before:
        raise VerificationError(f"{label} is not the exact Git worktree root")
    return root


def _safe_relative(encoded: bytes) -> PurePosixPath:
    try:
        relative = encoded.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise VerificationError("repository path is not UTF-8") from exc
    path = PurePosixPath(relative)
    if (
        not relative
        or relative != relative.strip()
        or path.is_absolute()
        or relative != path.as_posix()
        or "\\" in relative
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise VerificationError("repository path is unsafe")
    return path


def _head_tree(root: Path, commit: str) -> dict[bytes, TreeEntry]:
    result: dict[bytes, TreeEntry] = {}
    records = tuple(
        record
        for record in git_bytes(root, "ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0")
        if record
    )
    for record in records:
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            mode, kind, object_id = metadata.split(b" ", 2)
        except ValueError as exc:
            raise VerificationError("repository HEAD tree is invalid") from exc
        _safe_relative(encoded_path)
        if (
            kind != b"blob"
            or mode not in {b"100644", b"100755"}
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or encoded_path in result
        ):
            raise VerificationError("repository HEAD tree is invalid")
        result[encoded_path] = TreeEntry(mode=mode, object_id=object_id)
    if not result:
        raise VerificationError("repository HEAD tree is empty")
    return result


def _index_tree(index: bytes) -> dict[bytes, TreeEntry]:
    result: dict[bytes, TreeEntry] = {}
    for record in (record for record in index.split(b"\0") if record):
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            mode, object_id, stage = metadata.split(b" ", 2)
        except ValueError as exc:
            raise VerificationError("repository index is invalid") from exc
        _safe_relative(encoded_path)
        if (
            mode not in {b"100644", b"100755"}
            or stage != b"0"
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or encoded_path in result
        ):
            raise VerificationError("repository index is invalid")
        result[encoded_path] = TreeEntry(mode=mode, object_id=object_id)
    if not result:
        raise VerificationError("repository index is empty")
    return result


def _index_flag_paths(flags: bytes) -> set[bytes]:
    result: set[bytes] = set()
    for record in (record for record in flags.split(b"\0") if record):
        if not record.startswith(b"H "):
            raise VerificationError("repository index flags are unsupported")
        encoded_path = record[2:]
        _safe_relative(encoded_path)
        if encoded_path in result:
            raise VerificationError("repository index flags are invalid")
        result.add(encoded_path)
    if not result:
        raise VerificationError("repository index flags are empty")
    return result


def _open_directory(path: Path) -> int:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        return os.open(path, flags)
    except OSError as exc:
        raise VerificationError("tracked repository directory is unavailable") from exc


def _require_directory_identity(status: os.stat_result, *, device: int) -> None:
    if (
        not stat.S_ISDIR(status.st_mode)
        or status.st_dev != device
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) & 0o022
    ):
        raise VerificationError("tracked repository directory has an unsafe identity")


def _digest_tracked_file(
    root_descriptor: int,
    *,
    path: PurePosixPath,
    entry: TreeEntry,
    digest: StreamingDigest,
    root_device: int,
) -> None:
    directories = [os.dup(root_descriptor)]
    bindings: list[tuple[int, str, int, tuple[int, ...]]] = []
    try:
        for component in path.parts[:-1]:
            directory = directories[-1]
            try:
                named = os.stat(component, dir_fd=directory, follow_symlinks=False)
                _require_directory_identity(named, device=root_device)
                child = os.open(
                    component,
                    os.O_RDONLY
                    | getattr(os, "O_DIRECTORY", 0)
                    | getattr(os, "O_CLOEXEC", 0)
                    | getattr(os, "O_NOFOLLOW", 0),
                    dir_fd=directory,
                )
            except OSError as exc:
                raise VerificationError("tracked repository directory is unavailable") from exc
            try:
                opened = os.fstat(child)
            except OSError as exc:
                os.close(child)
                raise VerificationError("tracked repository directory is unavailable") from exc
            identity = stable_file_identity(named)
            if identity != stable_file_identity(opened):
                os.close(child)
                raise VerificationError("tracked repository directory changed")
            bindings.append((directory, component, child, identity))
            directories.append(child)

        directory = directories[-1]
        name = path.parts[-1]
        try:
            named = os.stat(name, dir_fd=directory, follow_symlinks=False)
            descriptor = os.open(
                name,
                os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=directory,
            )
        except OSError as exc:
            raise VerificationError("tracked repository material is unavailable") from exc
        try:
            opened = os.fstat(descriptor)
        except OSError as exc:
            os.close(descriptor)
            raise VerificationError("tracked repository material is unavailable") from exc
        try:
            expected_mode = 0o755 if entry.mode == b"100755" else 0o644
            identity = stable_file_identity(named)
            if (
                not stat.S_ISREG(named.st_mode)
                or named.st_dev != root_device
                or named.st_uid != os.geteuid()
                or named.st_nlink != 1
                or stat.S_IMODE(named.st_mode) != expected_mode
                or identity != stable_file_identity(opened)
            ):
                raise VerificationError("tracked repository material has an unsafe identity")
            sha1 = hashlib.sha1(usedforsecurity=False)
            sha1.update(f"blob {opened.st_size}\0".encode("ascii"))
            digest.update(opened.st_size.to_bytes(8, "big"))
            length = 0
            while chunk := os.read(descriptor, 1_048_576):
                sha1.update(chunk)
                digest.update(chunk)
                length += len(chunk)
            final = os.fstat(descriptor)
            current = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if (
                length != opened.st_size
                or stable_file_identity(final) != stable_file_identity(opened)
                or stable_file_identity(current) != stable_file_identity(opened)
                or sha1.hexdigest().encode("ascii") != entry.object_id
            ):
                raise VerificationError("tracked repository material differs from HEAD")
        finally:
            os.close(descriptor)
        for parent, component, child, identity in reversed(bindings):
            try:
                final = os.fstat(child)
                current = os.stat(component, dir_fd=parent, follow_symlinks=False)
            except OSError as exc:
                raise VerificationError("tracked repository directory is unavailable") from exc
            if stable_file_identity(final) != identity or stable_file_identity(current) != identity:
                raise VerificationError("tracked repository directory changed")
    finally:
        for directory in reversed(directories):
            os.close(directory)


def _tracked_digest(
    root: Path,
    *,
    head: dict[bytes, TreeEntry],
    index: bytes,
    flags: bytes,
) -> str:
    indexed = _index_tree(index)
    flag_paths = _index_flag_paths(flags)
    if indexed != head or flag_paths != set(head):
        raise VerificationError("repository index differs from HEAD")
    descriptor = _open_directory(root)
    try:
        opened_root = os.fstat(descriptor)
        named_root = root.lstat()
        _require_directory_identity(opened_root, device=opened_root.st_dev)
        if stable_file_identity(opened_root) != stable_file_identity(named_root):
            raise VerificationError("repository root changed")
        digest = hashlib.sha256()
        for encoded_path in sorted(head):
            entry = head[encoded_path]
            for value in (encoded_path, entry.mode, entry.object_id):
                digest.update(len(value).to_bytes(8, "big"))
                digest.update(value)
            _digest_tracked_file(
                descriptor,
                path=_safe_relative(encoded_path),
                entry=entry,
                digest=digest,
                root_device=opened_root.st_dev,
            )
        final_root = os.fstat(descriptor)
        current_root = root.lstat()
        if stable_file_identity(final_root) != stable_file_identity(
            opened_root
        ) or stable_file_identity(current_root) != stable_file_identity(opened_root):
            raise VerificationError("repository root changed")
        return digest.hexdigest()
    except OSError as exc:
        raise VerificationError("tracked repository material is unavailable") from exc
    finally:
        os.close(descriptor)


def _ignored_inventory(root: Path, *, allow_source_core_venv: bool) -> bytes:
    ignored = git_bytes(
        root,
        "ls-files",
        "--others",
        "--ignored",
        "--exclude-standard",
        "-z",
    )
    records = tuple(record for record in ignored.split(b"\0") if record)
    if not records:
        return ignored
    if not allow_source_core_venv:
        raise VerificationError("repository contains forbidden ignored material")
    for record in records:
        if not record.startswith(b".venv/"):
            raise VerificationError("repository contains forbidden ignored material")
        _safe_relative(record)
    venv = root / ".venv"
    try:
        status = venv.lstat()
        resolved = venv.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("source Core .venv is unavailable") from exc
    if (
        resolved != venv
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) & 0o022
    ):
        raise VerificationError("source Core .venv has an unsafe identity")
    return ignored


def repository_state(
    root: Path,
    *,
    expected_commit: str | None = None,
    allow_source_core_venv: bool = False,
) -> RepositoryState:
    authority_before = git_object_authority_snapshot(root)
    commit = git_text(root, "rev-parse", "--verify", "HEAD^{commit}")
    if COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError(f"repository HEAD is not an exact lowercase 40-hex commit: {root}")
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError(
            f"repository HEAD mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status = git_bytes(
        root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
    )
    if status:
        raise VerificationError(f"repository is not clean: {root}")
    ignored = _ignored_inventory(root, allow_source_core_venv=allow_source_core_venv)
    head = _head_tree(root, commit)
    index = git_bytes(root, "ls-files", "--stage", "-z")
    flags = git_bytes(root, "ls-files", "-v", "-z")
    digest = _tracked_digest(root, head=head, index=index, flags=flags)
    if (
        git_bytes(root, "ls-files", "--stage", "-z") != index
        or git_bytes(root, "ls-files", "-v", "-z") != flags
        or git_text(root, "rev-parse", "--verify", "HEAD^{commit}") != commit
        or git_bytes(
            root,
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
        )
        or _ignored_inventory(root, allow_source_core_venv=allow_source_core_venv) != ignored
    ):
        raise VerificationError("repository changed during verification")
    authority_after = git_object_authority_snapshot(root)
    if authority_after != authority_before:
        raise VerificationError("Git object authority changed during repository verification")
    return RepositoryState(root=root, commit=commit, tracked_digest=digest)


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
            if project.name != "provider.openai":
                raise VerificationError(
                    "provider project is not a supported repository layout"
                ) from None
            return project.parent
    except OSError as exc:
        raise VerificationError("provider project is unavailable") from exc
    return project
