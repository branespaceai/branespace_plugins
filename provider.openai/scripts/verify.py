#!/usr/bin/env python3
"""Verify one clean OpenAI provider candidate against one explicit Core source."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
EXPECTED_TEST_COUNT = 139
PROVIDER_ROOT = Path(__file__).resolve().parents[1]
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
TEST_TIMEOUT_SECONDS = 900
RUFF_TIMEOUT_SECONDS = 60
PROCESS_CLEANUP_TIMEOUT_SECONDS = 5
OUTER_GATE_TIMEOUT_SECONDS = 1800
SOURCE_GIT_CALL_BUDGET = 46
SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS = (
    SOURCE_GIT_CALL_BUDGET * GIT_TIMEOUT_SECONDS
    + TEST_TIMEOUT_SECONDS
    + 2 * RUFF_TIMEOUT_SECONDS
    + 3 * PROCESS_CLEANUP_TIMEOUT_SECONDS
)
INSTALLED_CORE_ENV_FORBIDDEN = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "PYTHONHOME",
    "PYTHONPATH",
)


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


TEST_RESULT_FENCE = r"""
failure_counts = {
    key: value for key, value in counts.items() if key not in ("core_modules", "tests_run")
}
if result.testsRun != expected_test_count or any(failure_counts.values()):
    raise SystemExit(1)
if not result.wasSuccessful():
    raise SystemExit(1)
"""


RUNTIME_MODULE_ORIGIN_FENCE = r"""
provider_origin = pathlib.Path(openai_provider.__file__).resolve(strict=True)
native_tools_origin = pathlib.Path(openai_responses_tools.__file__).resolve(strict=True)
structured_origin = pathlib.Path(openai_structured_outputs.__file__).resolve(strict=True)
transport_origin = pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True)
if provider_origin != provider_root / "openai_provider" / "__init__.py":
    raise AssertionError(f"OpenAI provider import origin drifted: {provider_origin}")
if native_tools_origin != provider_root / "openai_responses_tools.py":
    raise AssertionError(f"OpenAI native tools import origin drifted: {native_tools_origin}")
if structured_origin != provider_root / "openai_structured_outputs.py":
    raise AssertionError(f"OpenAI structured output import origin drifted: {structured_origin}")
if transport_origin != provider_root / "branespace_openai_http_transport.py":
    raise AssertionError(f"OpenAI transport import origin drifted: {transport_origin}")
"""


TEST_RUNNER = (
    r"""
import json
import pathlib
import sys
import unittest

if sys.version_info[:2] != (3, 14):
    raise AssertionError(f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}")

payload = json.loads(sys.argv[1])
expected_test_count = payload["expected_test_count"]
provider_root = pathlib.Path(payload["provider_root"]).resolve(strict=True)
tests_root = provider_root / "tests"
core_root_value = payload["core_root"]
sys.path.insert(0, str(provider_root))
sys.path.insert(0, str(tests_root))
if core_root_value is not None:
    core_root = pathlib.Path(core_root_value).resolve(strict=True)
    sys.path.insert(0, str(core_root))
else:
    core_root = None

import branespace
import branespace_openai_http_transport
import openai_provider
import openai_responses_tools
import openai_structured_outputs

def require_under(path, root, label):
    resolved = pathlib.Path(path).resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssertionError(f"{label} resolved outside required root: {resolved}") from exc
    return resolved

core_origin = require_under(
    branespace.__file__,
    pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root,
    "branespace",
)
"""
    + RUNTIME_MODULE_ORIGIN_FENCE
    + r"""
suite = unittest.TestLoader().discover(
    start_dir=str(tests_root),
    pattern="test_*.py",
    top_level_dir=str(tests_root),
)
result = unittest.TextTestRunner(verbosity=2).run(suite)
core_module_count = 0
required_core_root = pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root
for module_name, module in tuple(sys.modules.items()):
    if module_name != "branespace" and not module_name.startswith("branespace."):
        continue
    origin = getattr(module, "__file__", None)
    if not isinstance(origin, str):
        raise AssertionError(f"loaded Core module has no file origin: {module_name}")
    require_under(origin, required_core_root, module_name)
    core_module_count += 1
if core_module_count <= 0:
    raise AssertionError("no Core modules were loaded")
if pathlib.Path(openai_provider.__file__).resolve(strict=True) != provider_origin:
    raise AssertionError("OpenAI provider import origin changed during tests")
if pathlib.Path(openai_responses_tools.__file__).resolve(strict=True) != native_tools_origin:
    raise AssertionError("OpenAI native tools import origin changed during tests")
if pathlib.Path(openai_structured_outputs.__file__).resolve(strict=True) != structured_origin:
    raise AssertionError("OpenAI structured output import origin changed during tests")
if pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True) != transport_origin:
    raise AssertionError("OpenAI transport import origin changed during tests")
counts = {
    "core_modules": core_module_count,
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "failures": len(result.failures),
    "skipped": len(result.skipped),
    "tests_run": result.testsRun,
    "unexpected_successes": len(result.unexpectedSuccesses),
}
print(json.dumps({"core_origin": str(core_origin), **counts}, sort_keys=True))
"""
    + TEST_RESULT_FENCE
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run provider-owned unittest and Ruff gates against either an installed "
            "Core or one explicit clean Core source commit."
        )
    )
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="Require branespace to resolve under this Python's sys.prefix.",
    )
    parser.add_argument(
        "--core-root",
        type=Path,
        help="Absolute path to one clean Core checkout.",
    )
    parser.add_argument(
        "--core-commit",
        help="Exact lowercase 40-hex commit required at --core-root.",
    )
    args = parser.parse_args(argv)
    source_mode = args.core_root is not None or args.core_commit is not None
    if args.installed_core == source_mode:
        parser.error("choose exactly --installed-core or both --core-root and --core-commit")
    if source_mode and (args.core_root is None or args.core_commit is None):
        parser.error("--core-root and --core-commit must be supplied together")
    return args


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


def controlled_environment(temp_directory: Path) -> dict[str, str]:
    try:
        status = temp_directory.lstat()
        resolved = temp_directory.resolve(strict=True)
    except OSError as exc:
        raise VerificationError("private verification temp is unavailable") from exc
    if (
        resolved != temp_directory
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
    ):
        raise VerificationError("private verification temp has an unsafe identity")
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": TRUSTED_SYSTEM_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(temp_directory),
    }


def _process_group_exists(process_group_id: int) -> bool:
    try:
        os.killpg(process_group_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError as exc:
        raise VerificationError("verification process group custody was lost") from exc
    return True


def _terminate_process_group(
    process: subprocess.Popen[bytes],
    *,
    leader_reaped: bool,
) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
        signalled = True
    except ProcessLookupError:
        signalled = False
    except OSError as exc:
        raise VerificationError("verification process cleanup failed") from exc
    if not leader_reaped:
        try:
            process.wait(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise VerificationError("verification process cleanup failed") from exc
    if not signalled:
        return
    deadline = time.monotonic() + PROCESS_CLEANUP_TIMEOUT_SECONDS
    while _process_group_exists(process.pid):
        if time.monotonic() >= deadline:
            raise VerificationError("verification process cleanup failed")
        time.sleep(0.01)


def run_checked(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    timeout: int,
    label: str,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise VerificationError("verification phase timeout is invalid")
    try:
        process = subprocess.Popen(
            command,
            cwd=PROVIDER_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise VerificationError(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process, leader_reaped=False)
        raise VerificationError(f"{label} timed out") from exc
    except BaseException:
        if process.poll() is None:
            _terminate_process_group(process, leader_reaped=False)
        elif _process_group_exists(process.pid):
            _terminate_process_group(process, leader_reaped=True)
        raise
    if _process_group_exists(process.pid):
        _terminate_process_group(process, leader_reaped=True)
        raise VerificationError(f"{label} left a descendant process")
    if returncode != 0:
        raise VerificationError(f"{label} failed")


def ruff_executable() -> Path:
    candidate = (Path(sys.executable).parent / "ruff").resolve(strict=True)
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise VerificationError(f"Ruff is unavailable beside the selected Python: {candidate}")
    try:
        candidate.resolve(strict=True).relative_to(Path(sys.prefix).resolve(strict=True))
    except ValueError as exc:
        raise VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def verify(args: argparse.Namespace) -> dict[str, str]:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError(
            f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
        )
    provider_root = resolve_repository_root(PROVIDER_ROOT, label="provider root")
    provider_before = repository_state(provider_root)
    core_root: Path | None = None
    core_before: RepositoryState | None = None
    if args.installed_core:
        configured = tuple(name for name in INSTALLED_CORE_ENV_FORBIDDEN if name in os.environ)
        if configured:
            raise VerificationError(
                "installed Core mode forbids source-path environment: " + ", ".join(configured)
            )
        core_mode = "installed"
        core_commit = "installed"
    else:
        if COMMIT_PATTERN.fullmatch(args.core_commit) is None:
            raise VerificationError("--core-commit must be exact lowercase 40-hex")
        core_root = resolve_repository_root(args.core_root, label="Core root")
        if core_root == provider_root:
            raise VerificationError("Core and provider roots must be distinct")
        if not (core_root / "branespace" / "plugin_api").is_dir():
            raise VerificationError("Core root does not expose branespace/plugin_api")
        core_before = repository_state(
            core_root,
            expected_commit=args.core_commit,
            allow_source_core_venv=True,
        )
        core_mode = "source"
        core_commit = core_before.commit

    payload = json.dumps(
        {
            "core_root": None if core_root is None else str(core_root),
            "expected_test_count": EXPECTED_TEST_COUNT,
            "provider_root": str(provider_root),
        },
        sort_keys=True,
    )
    if SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS >= OUTER_GATE_TIMEOUT_SECONDS:
        raise VerificationError("internal verifier budgets exceed the release gate")
    with tempfile.TemporaryDirectory(
        prefix="branespace-openai-verifier-",
        dir="/tmp",
    ) as raw_temp_directory:
        temp_directory = Path(raw_temp_directory).resolve(strict=True)
        environment = controlled_environment(temp_directory)
        run_checked(
            (sys.executable, "-I", "-B", "-c", TEST_RUNNER, payload),
            environment=environment,
            timeout=TEST_TIMEOUT_SECONDS,
            label="provider test phase",
        )
        ruff = str(ruff_executable())
        run_checked(
            (ruff, "check", "--no-cache", "."),
            environment=environment,
            timeout=RUFF_TIMEOUT_SECONDS,
            label="Ruff lint phase",
        )
        run_checked(
            (ruff, "format", "--check", "--no-cache", "."),
            environment=environment,
            timeout=RUFF_TIMEOUT_SECONDS,
            label="Ruff format phase",
        )

    provider_after = repository_state(provider_root, expected_commit=provider_before.commit)
    if provider_after != provider_before:
        raise VerificationError("provider checkout changed during verification")
    if core_before is not None:
        core_after = repository_state(
            core_root,
            expected_commit=core_before.commit,
            allow_source_core_venv=True,
        )
        if core_after != core_before:
            raise VerificationError("Core checkout changed during verification")
    return {
        "core_commit": core_commit,
        "core_mode": core_mode,
        "provider_commit": provider_before.commit,
        "provider_tracked_digest": provider_before.tracked_digest,
        "result": "passed",
    }


def main(argv: list[str] | None = None) -> int:
    try:
        summary = verify(parse_args(sys.argv[1:] if argv is None else argv))
    except VerificationError as exc:
        print(f"verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
