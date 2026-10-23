"""Owned Git source inspection for standalone and monorepo verification."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")


_GIT_TIMEOUT_SECONDS = 30


# The integrated Core index already exceeds 1 MiB. Keep the metadata read
# bounded while admitting the actual monorepo and Core source inventories.
_MAX_GIT_METADATA_BYTES = 8 * 1024 * 1024


_TRUSTED_GIT_CONFIG = (
    ("core.autocrlf", "false"),
    ("core.filemode", "true"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", os.devnull),
    ("core.untrackedCache", "false"),
    ("core.useReplaceRefs", "false"),
)


class VerificationError(RuntimeError):
    """Raised when a verifier input or result is not exact."""


@dataclass(frozen=True, slots=True)
class RepositoryState:
    root: Path
    commit: str
    tracked_digest: str
    git_metadata_authority: GitMetadataAuthority


@dataclass(frozen=True, slots=True)
class GitMetadataAuthority:
    directories: tuple[tuple[str, tuple[int, ...] | None], ...]
    index: tuple[tuple[int, ...], str]
    packed_refs: tuple[tuple[int, ...], str] | None
    layout: GitLayout


@dataclass(frozen=True, slots=True)
class GitLayout:
    directory: Path
    common: Path
    links: tuple[tuple[str, tuple[int, ...], str], ...] = ()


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


def _trusted_git_executable() -> tuple[Path, tuple[int, ...]]:
    candidate = shutil.which("git", path=os.defpath)
    if candidate is None:
        raise VerificationError("Git is unavailable on the controlled system path")
    try:
        executable = Path(candidate).resolve(strict=True)
        trusted_directories = {
            Path(value).resolve(strict=True)
            for value in os.defpath.split(os.pathsep)
            if value
        }
        status = executable.lstat()
    except OSError as error:
        raise VerificationError("controlled Git executable is unavailable") from error
    restricted = getattr(stat, "SF_RESTRICTED", 0)
    status_flags = getattr(status, "st_flags", 0)
    if (
        not stat.S_ISREG(status.st_mode)
        or status.st_uid != 0
        or stat.S_IMODE(status.st_mode) & 0o022
        or not stat.S_IMODE(status.st_mode) & 0o111
        or (restricted and not status_flags & restricted)
        or executable.parent not in trusted_directories
    ):
        raise VerificationError(
            f"controlled Git executable is not canonical: {executable}"
        )
    return executable, _stable_file_identity(status)


def _trusted_git_environment() -> dict[str, str]:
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
        "PATH": os.defpath,
        "TMPDIR": "/tmp",
        "GIT_CONFIG_COUNT": str(len(_TRUSTED_GIT_CONFIG)),
    }
    for index, (key, value) in enumerate(_TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def _owned_directory_identity(path: Path, *, required: bool) -> tuple[int, ...] | None:
    try:
        status = path.lstat()
        resolved = path.resolve(strict=True)
    except FileNotFoundError:
        if required:
            raise VerificationError("Git metadata authority is incomplete") from None
        return None
    except OSError as error:
        raise VerificationError("Git metadata authority is unavailable") from error
    if (
        resolved != path.absolute()
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or status.st_gid != os.getegid()
        or stat.S_IMODE(status.st_mode) & 0o022
    ):
        raise VerificationError("Git metadata authority is not canonical")
    return _stable_file_identity(status)


def _owned_metadata_file_snapshot(
    path: Path,
    *,
    required: bool,
) -> tuple[tuple[int, ...], bytes] | None:
    try:
        lexical_before = path.lstat()
        resolved = path.resolve(strict=True)
        if resolved != path.absolute():
            raise VerificationError("Git metadata authority aliases another file")
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    except FileNotFoundError:
        if required:
            raise VerificationError("Git metadata authority is incomplete") from None
        return None
    except OSError as error:
        raise VerificationError("Git metadata authority is unavailable") from error
    try:
        opened = os.fstat(descriptor)
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(descriptor, 65_536)
            if not chunk:
                break
            total += len(chunk)
            if total > _MAX_GIT_METADATA_BYTES:
                raise VerificationError("Git metadata authority is unbounded")
            chunks.append(chunk)
        opened_after = os.fstat(descriptor)
    except OSError as error:
        raise VerificationError("Git metadata authority is unavailable") from error
    finally:
        os.close(descriptor)
    try:
        lexical_after = path.lstat()
    except OSError as error:
        raise VerificationError("Git metadata authority is unavailable") from error
    identities = tuple(
        _stable_file_identity(value)
        for value in (lexical_before, opened, opened_after, lexical_after)
    )
    if (
        len(set(identities)) != 1
        or not stat.S_ISREG(opened.st_mode)
        or opened.st_uid != os.geteuid()
        or opened.st_gid != os.getegid()
        or opened.st_nlink != 1
        or stat.S_IMODE(opened.st_mode) & 0o022
        or total != opened.st_size
    ):
        raise VerificationError("Git metadata authority is not stable owned data")
    return identities[0], b"".join(chunks)


def _git_layout(root: Path) -> GitLayout:
    entry = root / ".git"
    try:
        status = entry.lstat()
    except OSError as error:
        raise VerificationError("Git metadata authority is unavailable") from error
    if stat.S_ISDIR(status.st_mode):
        return GitLayout(entry, entry)
    identity, raw = _owned_metadata_file_snapshot(entry, required=True)
    try:
        text = raw.decode("utf-8")
        if (
            not text.startswith("gitdir: ")
            or text.count("\n") != 1
            or not text.endswith("\n")
        ):
            raise ValueError
        directory = Path(text[8:-1])
        if not directory.is_absolute() or directory.resolve(strict=True) != directory:
            raise ValueError
        common_identity, common_raw = _owned_metadata_file_snapshot(
            directory / "commondir", required=True
        )
        backlink_identity, backlink_raw = _owned_metadata_file_snapshot(
            directory / "gitdir", required=True
        )
        # Standard linked worktrees must be registered below their real common
        # Git directory, with a reciprocal backlink to this exact worktree.
        if common_raw != b"../..\n" or directory.parent.name != "worktrees":
            raise ValueError
        common = directory.parent.parent
        if backlink_raw != (str(entry) + "\n").encode("utf-8"):
            raise ValueError
    except (OSError, UnicodeError, ValueError) as error:
        raise VerificationError("Git worktree registration is not exact") from error
    links = tuple(
        (name, item_identity, hashlib.sha256(content).hexdigest())
        for name, item_identity, content in (
            ("worktree-entry", identity, raw),
            ("commondir", common_identity, common_raw),
            ("gitdir", backlink_identity, backlink_raw),
        )
    )
    return GitLayout(directory, common, links)


def _git_metadata_authority(root: Path) -> GitMetadataAuthority:
    layout = _git_layout(root)
    git_directory, common = layout.directory, layout.common
    directory_paths = (
        ("root", root, True),
        ("git", git_directory, True),
        ("common", common, True),
        ("info", common / "info", False),
        ("objects", common / "objects", True),
        ("objects/info", common / "objects" / "info", False),
        ("refs", common / "refs", True),
    )
    if layout.links:
        directory_paths += (("worktrees", common / "worktrees", True),)
    before = tuple(
        (name, _owned_directory_identity(path, required=required))
        for name, path, required in directory_paths
    )
    for relative in (
        "commondir",
        "gitdir",
        "info/grafts",
        "objects/info/alternates",
        "refs/replace",
    ):
        try:
            (common / relative).lstat()
        except FileNotFoundError:
            continue
        except OSError as error:
            raise VerificationError(
                "Git redirection authority is unavailable"
            ) from error
        raise VerificationError(
            "forbidden Git object substitution or repository redirection"
        )
    index_snapshot = _owned_metadata_file_snapshot(
        git_directory / "index",
        required=True,
    )
    if index_snapshot is None:  # pragma: no cover - required=True is fail closed
        raise VerificationError("Git index authority is unavailable")
    index_identity, index_content = index_snapshot
    index = index_identity, hashlib.sha256(index_content).hexdigest()
    packed_refs_snapshot = _owned_metadata_file_snapshot(
        common / "packed-refs",
        required=False,
    )
    packed_refs = None
    if packed_refs_snapshot is not None:
        packed_identity, packed_content = packed_refs_snapshot
        if any(b" refs/replace/" in line for line in packed_content.splitlines()):
            raise VerificationError("Git replacement references are forbidden")
        packed_refs = packed_identity, hashlib.sha256(packed_content).hexdigest()
    after = tuple(
        (name, _owned_directory_identity(path, required=required))
        for name, path, required in directory_paths
    )
    if before != after or _git_layout(root) != layout:
        raise VerificationError("Git metadata authority changed during inspection")
    return GitMetadataAuthority(before, index, packed_refs, layout)


def _git(root: Path, *arguments: str) -> bytes:
    executable, executable_before = _trusted_git_executable()
    authority_before = _git_metadata_authority(root)
    try:
        completed = subprocess.run(
            (
                str(executable),
                "--literal-pathspecs",
                f"--git-dir={authority_before.layout.directory}",
                f"--work-tree={root}",
                "-C",
                str(root),
                *arguments,
            ),
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            env=_trusted_git_environment(),
        )
        executable_after = _stable_file_identity(executable.lstat())
        authority_after = _git_metadata_authority(root)
    except (OSError, subprocess.SubprocessError) as error:
        raise VerificationError("trusted Git inspection could not run") from error
    if (
        completed.returncode != 0
        or executable_after != executable_before
        or authority_after != authority_before
    ):
        raise VerificationError("trusted Git inspection failed closed")
    return completed.stdout


def _git_text(root: Path, *arguments: str) -> str:
    try:
        return _git(root, *arguments).decode("utf-8", errors="strict").strip()
    except UnicodeError as error:
        raise VerificationError(f"Git returned non-UTF-8 output for {root}") from error


def _resolve_repository_root(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise VerificationError(f"{label} must be absolute")
    try:
        source = value.resolve(strict=True)
        if source != value.absolute():
            raise VerificationError(f"{label} source path is not canonical")
        root = source
        while True:
            _owned_directory_identity(root, required=True)
            try:
                (root / ".git").lstat()
                break
            except FileNotFoundError:
                if root.parent == root:
                    raise VerificationError(
                        f"{label} has no containing Git repository"
                    ) from None
                root = root.parent
        authority_before = _git_metadata_authority(root)
        top_level = Path(_git_text(root, "rev-parse", "--show-toplevel")).resolve(
            strict=True
        )
        git_directory = Path(
            _git_text(root, "rev-parse", "--absolute-git-dir")
        ).resolve(strict=True)
        raw_common_directory = Path(_git_text(root, "rev-parse", "--git-common-dir"))
        common_directory = (
            raw_common_directory
            if raw_common_directory.is_absolute()
            else root / raw_common_directory
        ).resolve(strict=True)
        expected_git_directory = authority_before.layout.directory
        authority_after = _git_metadata_authority(root)
    except OSError as error:
        raise VerificationError(f"{label} is unavailable") from error
    if (
        top_level != root
        or not expected_git_directory.is_dir()
        or expected_git_directory.is_symlink()
        or expected_git_directory.resolve(strict=True) != expected_git_directory
        or git_directory != expected_git_directory
        or common_directory != authority_before.layout.common
        or authority_after != authority_before
    ):
        raise VerificationError(f"{label} is not one canonical Git worktree root")
    return root


def _repository_head(root: Path) -> str:
    commit = _git_text(root, "rev-parse", "--verify", "HEAD^{commit}")
    if _COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError(f"repository HEAD is not one exact commit: {root}")
    return commit


def _repository_status(root: Path) -> str:
    return _git_text(root, "status", "--porcelain=v1", "--untracked-files=all")


def _ignored_material(root: Path) -> tuple[str, ...]:
    raw = _git(
        root,
        "ls-files",
        "--others",
        "--ignored",
        "--exclude-standard",
        "-z",
    )
    try:
        return tuple(value.decode("utf-8") for value in raw.split(b"\0") if value)
    except UnicodeError as error:
        raise VerificationError(
            f"ignored repository path is not UTF-8: {root}"
        ) from error


def _stable_worktree_file(path: Path) -> tuple[os.stat_result, bytes]:
    try:
        lexical_before = path.lstat()
        if path.resolve(strict=True) != path.absolute():
            raise VerificationError("tracked repository path is not canonical")
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    except OSError as error:
        raise VerificationError("tracked repository material is unavailable") from error
    try:
        opened = os.fstat(descriptor)
        chunks: list[bytes] = []
        while chunk := os.read(descriptor, 1_048_576):
            chunks.append(chunk)
        opened_after = os.fstat(descriptor)
    except OSError as error:
        raise VerificationError("tracked repository material is unavailable") from error
    finally:
        os.close(descriptor)
    try:
        lexical_after = path.lstat()
    except OSError as error:
        raise VerificationError("tracked repository material is unavailable") from error
    identities = tuple(
        _stable_file_identity(value)
        for value in (lexical_before, opened, opened_after, lexical_after)
    )
    content = b"".join(chunks)
    if (
        len(set(identities)) != 1
        or not stat.S_ISREG(opened.st_mode)
        or opened.st_uid != os.geteuid()
        or opened.st_gid != os.getegid()
        or opened.st_nlink != 1
        or len(content) != opened.st_size
    ):
        raise VerificationError("tracked repository material is not stable owned data")
    return opened, content


def _tracked_digest(
    root: Path,
    *,
    index: bytes | None = None,
    flags: bytes | None = None,
    require_index_match: bool = True,
) -> str:
    selected_index = _git(root, "ls-files", "--stage", "-z") if index is None else index
    selected_flags = _git(root, "ls-files", "-v", "-z") if flags is None else flags
    flag_records = tuple(record for record in selected_flags.split(b"\0") if record)
    if any(not record.startswith(b"H ") for record in flag_records):
        raise VerificationError("repository index flags are not ordinary")
    flag_paths = {record[2:] for record in flag_records}
    if len(flag_paths) != len(flag_records):
        raise VerificationError("repository index flag inventory is invalid")

    digest = hashlib.sha256()
    index_paths: set[bytes] = set()
    records = tuple(record for record in selected_index.split(b"\0") if record)
    for record in records:
        try:
            metadata, raw_relative = record.split(b"\t", 1)
            encoded_mode, object_id, stage = metadata.split(b" ", 2)
            relative = raw_relative.decode("utf-8", errors="strict")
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
            or raw_relative in index_paths
        ):
            raise VerificationError("repository index is not exact stage-0 data")
        path = root.joinpath(*pure.parts)
        status, content = _stable_worktree_file(path)
        expected_mode = 0o755 if encoded_mode == b"100755" else 0o644
        blob_digest = hashlib.sha1(usedforsecurity=False)
        blob_digest.update(f"blob {len(content)}\0".encode("ascii"))
        blob_digest.update(content)
        if require_index_match and (
            stat.S_IMODE(status.st_mode) != expected_mode
            or blob_digest.hexdigest().encode("ascii") != object_id
        ):
            raise VerificationError(
                "tracked repository material differs from its canonical Git blob"
            )
        index_paths.add(raw_relative)
        for value in (raw_relative, encoded_mode, object_id, content):
            digest.update(len(value).to_bytes(8, "big"))
            digest.update(value)
    if not records or index_paths != flag_paths:
        raise VerificationError("tracked repository inventory is invalid")
    return digest.hexdigest()


def _repository_state(
    root: Path, *, expected_commit: str | None = None
) -> RepositoryState:
    authority_before = _git_metadata_authority(root)
    commit = _repository_head(root)
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError(
            f"repository HEAD mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status = _repository_status(root)
    if status:
        raise VerificationError(f"repository is not clean: {root}\n{status}")
    ignored = _ignored_material(root)
    if ignored:
        raise VerificationError(
            f"repository contains ignored material: {root}: {', '.join(ignored[:5])}"
        )
    if _git_text(root, "rev-parse", "--show-object-format") != "sha1":
        raise VerificationError("repository Git object format is not canonical SHA-1")
    index = _git(root, "ls-files", "--stage", "-z")
    flags = _git(root, "ls-files", "-v", "-z")
    tracked_digest = _tracked_digest(root, index=index, flags=flags)
    if _git_metadata_authority(root) != authority_before:
        raise VerificationError("Git metadata authority changed during verification")
    return RepositoryState(root, commit, tracked_digest, authority_before)


def _development_snapshot(root: Path) -> tuple[str, str, str]:
    authority_before = _git_metadata_authority(root)
    commit = _repository_head(root)
    status = _repository_status(root)
    index = _git(root, "ls-files", "--stage", "-z")
    flags = _git(root, "ls-files", "-v", "-z")
    tracked_digest = _tracked_digest(
        root,
        index=index,
        flags=flags,
        require_index_match=False,
    )
    if _git_metadata_authority(root) != authority_before:
        raise VerificationError("Git metadata authority changed during inspection")
    return commit, status, tracked_digest
