"""Git source custody and declared runtime files for Engine verification fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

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
class GitBoundary:
    repository_root: tuple[int, ...]
    authority_directories: tuple[tuple[str, tuple[int, ...] | None], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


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
        status_result = TRUSTED_GIT.lstat()
        resolved = TRUSTED_GIT.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("trusted system Git is unavailable") from exc
    restricted = getattr(stat, "SF_RESTRICTED", 0)
    status_flags = getattr(status_result, "st_flags", 0)
    if (
        resolved != TRUSTED_GIT
        or not stat.S_ISREG(status_result.st_mode)
        or status_result.st_uid != 0
        or stat.S_IMODE(status_result.st_mode) & 0o022
        or not stat.S_IMODE(status_result.st_mode) & 0o111
        or (restricted and not status_flags & restricted)
    ):
        raise VerificationError("trusted system Git has an unsafe filesystem identity")
    return str(TRUSTED_GIT)


def trusted_git_environment() -> dict[str, str]:
    environment = {
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "/usr/bin/cat",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_SYSTEM_PATH,
        "TMPDIR": "/tmp",
    }
    environment["GIT_CONFIG_COUNT"] = str(len(TRUSTED_GIT_CONFIG))
    for index, (key, value) in enumerate(TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def packed_refs_snapshot(git_directory: Path) -> tuple[tuple[int, ...], str] | None:
    path = git_directory / "packed-refs"
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    try:
        content = path.read_bytes()
        after = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("Git packed references are unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or len(content) > MAX_PACKED_REFS_BYTES
        or stable_file_identity(before) != stable_file_identity(after)
        or any(b" refs/replace/" in line for line in content.splitlines())
    ):
        raise VerificationError("Git packed references are unsafe")
    return stable_file_identity(before), hashlib.sha256(content).hexdigest()


def metadata_directory_identity(path: Path, *, required: bool) -> tuple[int, ...] | None:
    try:
        status_result = path.lstat()
        resolved = path.resolve(strict=True)
    except FileNotFoundError:
        if required:
            raise VerificationError("Git metadata boundary is unavailable") from None
        return None
    except OSError as exc:
        raise VerificationError("Git metadata boundary is unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISDIR(status_result.st_mode)
        or status_result.st_uid != os.geteuid()
        or status_result.st_gid != os.getegid()
        or stat.S_IMODE(status_result.st_mode) & 0o022
    ):
        raise VerificationError("Git metadata boundary is not canonical")
    return stable_file_identity(status_result)


def reject_repository_redirection(root: Path) -> GitBoundary:
    repository_root = metadata_directory_identity(root, required=True)
    if repository_root is None:
        raise VerificationError("repository root metadata is unavailable")
    git_directory = root / ".git"
    for relative, label in (
        ("commondir", "common-directory redirection"),
        ("gitdir", "worktree redirection"),
        ("objects/info/alternates", "alternate object store"),
        ("info/grafts", "grafted object substitution"),
        ("refs/replace", "replacement refs"),
    ):
        try:
            (git_directory / relative).lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise VerificationError(f"repository {label} evidence is unavailable: {root}") from exc
        raise VerificationError(f"repository {label} evidence is forbidden: {root}")

    authority_directories = tuple(
        (
            relative,
            metadata_directory_identity(
                git_directory if not relative else git_directory / relative,
                required=required,
            ),
        )
        for relative, required in (
            ("", True),
            ("objects", True),
            ("objects/info", False),
            ("info", False),
            ("refs", False),
        )
    )
    return GitBoundary(
        repository_root=repository_root,
        authority_directories=authority_directories,
        packed_refs=packed_refs_snapshot(git_directory),
    )


def command_bytes(*arguments: str, cwd: Path | None = None) -> bytes:
    if len(arguments) < 3 or arguments[0] != "-C":
        raise VerificationError("trusted Git repository arguments are invalid")
    executable = Path(trusted_git_executable())
    try:
        executable_before = stable_file_identity(executable.lstat())
        boundary_before = reject_repository_redirection(Path(arguments[1]))
        completed = subprocess.run(
            (str(executable), "--literal-pathspecs", *arguments),
            cwd=cwd,
            env=trusted_git_environment(),
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
        executable_after = stable_file_identity(executable.lstat())
        boundary_after = reject_repository_redirection(Path(arguments[1]))
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError("trusted Git inspection could not run") from exc
    if (
        completed.returncode != 0
        or executable_after != executable_before
        or boundary_after != boundary_before
    ):
        raise VerificationError("trusted Git inspection failed")
    return completed.stdout


def command_output(*arguments: str, cwd: Path | None = None) -> str:
    try:
        return command_bytes(*arguments, cwd=cwd).decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise VerificationError("trusted Git returned invalid text") from exc


def resolve_repository_root(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise VerificationError(f"{label} must be an absolute path")
    try:
        root = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} is unavailable") from exc
    if root != value or not root.is_dir():
        raise VerificationError(f"{label} must be one canonical directory path")
    boundary_before = reject_repository_redirection(root)
    top_level = Path(
        command_output("-C", str(root), "rev-parse", "--show-toplevel").strip()
    ).resolve(strict=True)
    if top_level != root:
        raise VerificationError(f"{label} is not the exact Git worktree root")
    boundary_after = reject_repository_redirection(root)
    if boundary_after != boundary_before:
        raise VerificationError(f"{label} Git metadata changed during inspection")
    return root


def tracked_repository_digest(root: Path, *, index: bytes, flags: bytes) -> str:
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
        except (UnicodeError, ValueError) as exc:
            raise VerificationError("repository index is invalid") from exc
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
            resolved = path.resolve(strict=True)
            content = path.read_bytes()
            after = path.lstat()
        except OSError as exc:
            raise VerificationError("tracked repository material is unavailable") from exc
        blob_digest = hashlib.sha1(usedforsecurity=False)
        blob_digest.update(f"blob {len(content)}\0".encode("ascii"))
        blob_digest.update(content)
        expected_mode = 0o755 if encoded_mode == b"100755" else 0o644
        if (
            resolved != path
            or not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or before.st_nlink != 1
            or stat.S_IMODE(before.st_mode) != expected_mode
            or stable_file_identity(before) != stable_file_identity(after)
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


def repository_state(root: Path, *, expected_commit: str | None = None) -> RepositoryState:
    boundary_before = reject_repository_redirection(root)
    commit = command_output("-C", str(root), "rev-parse", "--verify", "HEAD^{commit}").strip()
    if COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError(f"repository HEAD is not exact lowercase 40-hex: {root}")
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError(
            f"repository HEAD mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status_output = command_output(
        "-C",
        str(root),
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
        "--ignored=matching",
    )
    if status_output:
        raise VerificationError(
            f"repository is not byte-clean (including ignored material): {root}"
        )

    index = command_bytes("-C", str(root), "ls-files", "--stage", "-z")
    flags = command_bytes("-C", str(root), "ls-files", "-v", "-z")
    digest = tracked_repository_digest(root, index=index, flags=flags)
    boundary_after = reject_repository_redirection(root)
    if boundary_after != boundary_before:
        raise VerificationError("repository Git metadata changed during verification")
    return RepositoryState(root=root, commit=commit, tracked_digest=digest)


def require_regular_single_link(root: Path, relative: str, *, label: str) -> Path:
    path = root / relative
    try:
        status_result = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} is unavailable: {relative}") from exc
    if not stat.S_ISREG(status_result.st_mode) or status_result.st_nlink != 1 or resolved != path:
        raise VerificationError(f"{label} is not canonical regular single-link data: {relative}")
    return path


def validate_manifest_identity(
    path: Path, *, expected_plugin_id: str, label: str
) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError(f"{label} is not readable JSON") from exc
    if type(value) is not dict or value.get("id") != expected_plugin_id:
        raise VerificationError(f"{label} plugin identity is invalid")
    return value


@dataclass(frozen=True)
class ProjectSource:
    project_root: Path
    repository_root: Path


def project_source(value: Path, *, project_name: str, label: str) -> ProjectSource:
    if not value.is_absolute():
        raise VerificationError(f"{label} project must be an absolute path")
    try:
        status = value.lstat()
        resolved = value.resolve(strict=True)
    except OSError as exc:
        raise VerificationError(f"{label} project is unavailable") from exc
    if resolved != value or not stat.S_ISDIR(status.st_mode):
        raise VerificationError(f"{label} project must be one canonical directory")
    # A standalone checkout has its own Git boundary. Otherwise only the named
    # direct child of the shared repository is admitted; never search ancestors.
    try:
        (value / ".git").lstat()
    except FileNotFoundError:
        if value.name != project_name:
            raise VerificationError(f"{label} project has an unsupported source layout") from None
        repository = value.parent
    else:
        repository = value
    return ProjectSource(value, resolve_repository_root(repository, label=label))


def provider_runtime_files(project_root: Path, *, plugin_id: str) -> tuple[str, ...]:
    """Read inert declared files, validating paths before a fixture can copy them."""
    manifest = require_regular_single_link(project_root, "plugin.json", label="provider manifest")
    value = validate_manifest_identity(
        manifest, expected_plugin_id=plugin_id, label="provider manifest"
    )
    artifacts = value.get("runtime_artifacts")
    if type(artifacts) is not list or not artifacts:
        raise VerificationError("provider runtime artifact inventory is invalid")
    files = ["plugin.json"]
    for relative in artifacts:
        if type(relative) is not str:
            raise VerificationError("provider runtime artifact path is invalid")
        pure = PurePosixPath(relative)
        if (
            pure.is_absolute()
            or not pure.parts
            or pure.as_posix() != relative
            or any(part in {".", ".."} for part in pure.parts)
            or "\\" in relative
            or "\x00" in relative
            or relative in files
        ):
            raise VerificationError("provider runtime artifact path is invalid")
        require_regular_single_link(project_root, relative, label="provider runtime artifact")
        files.append(relative)
    return tuple(files)
