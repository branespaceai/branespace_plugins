#!/usr/bin/env python3
"""Canonical clean-checkout verification for the Ollama provider plugin."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import ModuleType

_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
_SOURCE_ENVIRONMENT_KEYS = ("BRANESPACE_CORE_ROOT", "PYTHONPATH", "PYTHONHOME")
_EXPECTED_TEST_COUNT = 70
_TRUSTED_GIT = Path("/usr/bin/git")
_TRUSTED_SYSTEM_PATH = "/usr/bin:/bin"
_TRUSTED_GIT_CONFIG = (
    ("core.attributesFile", os.devnull),
    ("core.autocrlf", "false"),
    ("core.excludesFile", os.devnull),
    ("core.filemode", "true"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", "/dev/null"),
    ("core.untrackedCache", "false"),
    ("core.useReplaceRefs", "false"),
)
_GIT_TIMEOUT_SECONDS = 5
_MAX_GIT_AUTHORITY_FILE_BYTES = 67_108_864
_MAX_PACKED_REFS_BYTES = 1_048_576
_MAX_LOOSE_REF_BYTES = 1_048_576
_MAX_LOOSE_REF_ENTRIES = 16_384
_MAX_LOOSE_REF_TOTAL_BYTES = 16_777_216
_MAX_LOOSE_REF_DEPTH = 64
_TEST_TIMEOUT_SECONDS = 900
_RUFF_TIMEOUT_SECONDS = 60
_PROCESS_CLEANUP_TIMEOUT_SECONDS = 5
_PROCESS_TERM_GRACE_SECONDS = 0.25
_OUTER_GATE_TIMEOUT_SECONDS = 1800


@dataclass(frozen=True, slots=True)
class _TreeEntry:
    mode: bytes
    object_id: bytes


@dataclass(frozen=True, slots=True)
class _GitObjectAuthoritySnapshot:
    identities: tuple[tuple[str, tuple[int, ...]], ...]
    files: tuple[tuple[str, tuple[int, ...], str], ...]
    loose_refs: tuple[tuple[bytes, bytes, tuple[int, ...], str | None], ...]
    packed_refs: tuple[tuple[int, ...], str] | None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify provider.ollama against installed or explicit Branespace Core.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--installed-core",
        action="store_true",
        help="verify against Branespace installed under this interpreter prefix",
    )
    mode.add_argument(
        "--core-root",
        type=Path,
        help="absolute clean Branespace Core checkout root",
    )
    parser.add_argument(
        "--core-commit",
        help="exact 40-hex Core commit required with --core-root",
    )
    parser.add_argument("--_test-child", choices=("installed", "source"), help=argparse.SUPPRESS)
    parser.add_argument("--_provider-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_expected-core-root", type=Path, help=argparse.SUPPRESS)
    return parser


def _process_group_exists(process_group_id: int) -> bool:
    try:
        os.killpg(process_group_id, 0)
    except ProcessLookupError:
        return False
    except OSError as exc:
        raise SystemExit("verification process group custody was lost") from exc
    return True


def _terminate_process_group(
    process: subprocess.Popen[bytes],
    *,
    leader_reaped: bool,
) -> None:
    deadline = time.monotonic() + _PROCESS_CLEANUP_TIMEOUT_SECONDS
    cleanup_failure: BaseException | None = None

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except OSError as exc:
        cleanup_failure = exc

    if not leader_reaped:
        try:
            process.wait(
                timeout=min(
                    _PROCESS_TERM_GRACE_SECONDS,
                    max(0.001, deadline - time.monotonic()),
                )
            )
            leader_reaped = True
        except subprocess.TimeoutExpired:
            pass
        except BaseException as exc:
            cleanup_failure = cleanup_failure or exc

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError as exc:
        cleanup_failure = cleanup_failure or exc

    if not leader_reaped:
        try:
            process.wait(timeout=max(0.001, deadline - time.monotonic()))
            leader_reaped = True
        except BaseException as exc:
            cleanup_failure = cleanup_failure or exc

    try:
        while _process_group_exists(process.pid):
            if time.monotonic() >= deadline:
                cleanup_failure = cleanup_failure or RuntimeError("process group did not drain")
                break
            time.sleep(0.01)
    except BaseException as exc:
        cleanup_failure = cleanup_failure or exc

    if not leader_reaped or cleanup_failure is not None:
        raise SystemExit("verification process cleanup failed") from cleanup_failure


def _run(
    command: list[str],
    *,
    cwd: Path,
    environment: dict[str, str],
    timeout: int,
    label: str,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise SystemExit("verification phase timeout is invalid")
    rendered = " ".join(command)
    print(f"verify: {rendered}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise SystemExit(f"{label} could not start") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _terminate_process_group(process, leader_reaped=False)
        raise SystemExit(f"{label} timed out") from None
    except BaseException:
        _terminate_process_group(process, leader_reaped=False)
        raise
    if _process_group_exists(process.pid):
        _terminate_process_group(process, leader_reaped=True)
        raise SystemExit(f"{label} left a descendant process")
    if returncode != 0:
        raise SystemExit(f"{label} failed")


def _trusted_git_executable() -> str:
    try:
        status = _TRUSTED_GIT.lstat()
        resolved = _TRUSTED_GIT.resolve(strict=True)
    except OSError as exc:
        raise SystemExit("trusted system Git is unavailable") from exc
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
        raise SystemExit("trusted system Git has an unsafe filesystem identity")
    return str(_TRUSTED_GIT)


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
        "PATH": _TRUSTED_SYSTEM_PATH,
        "TMPDIR": "/tmp",
        "GIT_CONFIG_COUNT": str(len(_TRUSTED_GIT_CONFIG)),
    }
    for index, (key, value) in enumerate(_TRUSTED_GIT_CONFIG):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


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


def _metadata_directory_identity(path: Path) -> tuple[int, ...]:
    try:
        status = path.lstat()
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise SystemExit("Git object authority is unavailable") from exc
    if (
        resolved != path
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) & 0o022
        or getattr(status, "st_flags", 0) != 0
    ):
        raise SystemExit("Git object authority has an unsafe identity")
    return _stable_file_identity(status)


def _metadata_file_snapshot(
    path: Path,
    *,
    max_bytes: int,
) -> tuple[tuple[int, ...], str]:
    try:
        before = path.lstat()
        resolved = path.resolve(strict=True)
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    except OSError as exc:
        raise SystemExit("Git metadata authority is unavailable") from exc
    try:
        opened = os.fstat(descriptor)
        if opened.st_size > max_bytes:
            raise SystemExit("Git metadata authority is unsafe")
        digest = hashlib.sha256()
        length = 0
        while chunk := os.read(descriptor, 65_536):
            length += len(chunk)
            if length > max_bytes:
                raise SystemExit("Git metadata authority is unsafe")
            digest.update(chunk)
        final = os.fstat(descriptor)
    except OSError as exc:
        raise SystemExit("Git metadata authority is unavailable") from exc
    finally:
        os.close(descriptor)
    try:
        after = path.lstat()
    except OSError as exc:
        raise SystemExit("Git metadata authority is unavailable") from exc
    identity = _stable_file_identity(before)
    if (
        resolved != path
        or not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or getattr(before, "st_flags", 0) != 0
        or identity != _stable_file_identity(opened)
        or identity != _stable_file_identity(final)
        or identity != _stable_file_identity(after)
        or length != before.st_size
    ):
        raise SystemExit("Git metadata authority is unsafe")
    return identity, digest.hexdigest()


def _loose_refs_snapshot(
    git_directory: Path,
) -> tuple[tuple[bytes, bytes, tuple[int, ...], str | None], ...]:
    refs_root = git_directory / "refs"
    try:
        named_root = refs_root.lstat()
        resolved_root = refs_root.resolve(strict=True)
        root_descriptor = os.open(
            refs_root,
            os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_CLOEXEC", 0)
            | getattr(os, "O_NOFOLLOW", 0),
        )
        opened_root = os.fstat(root_descriptor)
    except OSError as exc:
        raise SystemExit("Git loose references are unavailable") from exc
    root_identity = _stable_file_identity(named_root)
    if (
        resolved_root != refs_root
        or not stat.S_ISDIR(named_root.st_mode)
        or named_root.st_uid != os.geteuid()
        or stat.S_IMODE(named_root.st_mode) & 0o022
        or getattr(named_root, "st_flags", 0) != 0
        or root_identity != _stable_file_identity(opened_root)
    ):
        os.close(root_descriptor)
        raise SystemExit("Git loose references are unsafe")

    records: list[tuple[bytes, bytes, tuple[int, ...], str | None]] = [
        (b".", b"d", root_identity, None)
    ]
    entry_count = 0
    total_bytes = 0
    root_device = opened_root.st_dev

    def visit(directory: int, prefix: bytes, depth: int) -> None:
        nonlocal entry_count, total_bytes
        if depth > _MAX_LOOSE_REF_DEPTH:
            raise SystemExit("Git loose references are unsafe")
        try:
            directory_before = os.fstat(directory)
            names: list[tuple[bytes, str]] = []
            with os.scandir(directory) as iterator:
                for candidate in iterator:
                    encoded = os.fsencode(candidate.name)
                    entry_count += 1
                    if entry_count > _MAX_LOOSE_REF_ENTRIES:
                        raise SystemExit("Git loose references are unsafe")
                    if (
                        not encoded
                        or encoded in {b".", b".."}
                        or b"/" in encoded
                        or b"\0" in encoded
                    ):
                        raise SystemExit("Git loose references are unsafe")
                    names.append((encoded, candidate.name))
        except OSError as exc:
            raise SystemExit("Git loose references are unavailable") from exc

        for encoded, name in sorted(names):
            relative = encoded if not prefix else prefix + b"/" + encoded
            try:
                named = os.stat(name, dir_fd=directory, follow_symlinks=False)
            except OSError as exc:
                raise SystemExit("Git loose references are unavailable") from exc
            identity = _stable_file_identity(named)
            if (
                named.st_dev != root_device
                or named.st_uid != os.geteuid()
                or stat.S_IMODE(named.st_mode) & 0o022
                or getattr(named, "st_flags", 0) != 0
            ):
                raise SystemExit("Git loose references are unsafe")
            if stat.S_ISDIR(named.st_mode):
                try:
                    child = os.open(
                        name,
                        os.O_RDONLY
                        | getattr(os, "O_DIRECTORY", 0)
                        | getattr(os, "O_CLOEXEC", 0)
                        | getattr(os, "O_NOFOLLOW", 0),
                        dir_fd=directory,
                    )
                    opened = os.fstat(child)
                except OSError as exc:
                    raise SystemExit("Git loose references are unavailable") from exc
                try:
                    if identity != _stable_file_identity(opened):
                        raise SystemExit("Git loose references changed")
                    records.append((relative, b"d", identity, None))
                    visit(child, relative, depth + 1)
                    final = os.fstat(child)
                    current = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    if identity != _stable_file_identity(
                        final
                    ) or identity != _stable_file_identity(current):
                        raise SystemExit("Git loose references changed")
                except OSError as exc:
                    raise SystemExit("Git loose references are unavailable") from exc
                finally:
                    os.close(child)
            elif stat.S_ISREG(named.st_mode):
                if named.st_nlink != 1 or named.st_size > _MAX_LOOSE_REF_BYTES:
                    raise SystemExit("Git loose references are unsafe")
                try:
                    descriptor = os.open(
                        name,
                        os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
                        dir_fd=directory,
                    )
                    opened = os.fstat(descriptor)
                    digest = hashlib.sha256()
                    length = 0
                    while chunk := os.read(descriptor, 65_536):
                        length += len(chunk)
                        total_bytes += len(chunk)
                        if (
                            length > _MAX_LOOSE_REF_BYTES
                            or total_bytes > _MAX_LOOSE_REF_TOTAL_BYTES
                        ):
                            raise SystemExit("Git loose references are unsafe")
                        digest.update(chunk)
                    final = os.fstat(descriptor)
                    current = os.stat(name, dir_fd=directory, follow_symlinks=False)
                except OSError as exc:
                    raise SystemExit("Git loose references are unavailable") from exc
                finally:
                    if "descriptor" in locals():
                        os.close(descriptor)
                        del descriptor
                if (
                    identity != _stable_file_identity(opened)
                    or identity != _stable_file_identity(final)
                    or identity != _stable_file_identity(current)
                    or length != named.st_size
                ):
                    raise SystemExit("Git loose references changed")
                records.append((relative, b"f", identity, digest.hexdigest()))
            else:
                raise SystemExit("Git loose references are unsafe")

        try:
            directory_after = os.fstat(directory)
        except OSError as exc:
            raise SystemExit("Git loose references are unavailable") from exc
        if _stable_file_identity(directory_after) != _stable_file_identity(directory_before):
            raise SystemExit("Git loose references changed")

    try:
        visit(root_descriptor, b"", 0)
        final_root = os.fstat(root_descriptor)
        current_root = refs_root.lstat()
    except OSError as exc:
        raise SystemExit("Git loose references are unavailable") from exc
    finally:
        os.close(root_descriptor)
    if root_identity != _stable_file_identity(final_root) or root_identity != _stable_file_identity(
        current_root
    ):
        raise SystemExit("Git loose references changed")
    return tuple(records)


def _packed_refs_snapshot(git_directory: Path) -> tuple[tuple[int, ...], str] | None:
    path = git_directory / "packed-refs"
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise SystemExit("Git packed references are unavailable") from exc
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    except OSError as exc:
        raise SystemExit("Git packed references are unavailable") from exc
    try:
        opened = os.fstat(descriptor)
        if opened.st_size > _MAX_PACKED_REFS_BYTES:
            raise SystemExit("Git packed references are unsafe")
        content = bytearray()
        while chunk := os.read(descriptor, 65_536):
            content.extend(chunk)
        final = os.fstat(descriptor)
    except OSError as exc:
        raise SystemExit("Git packed references are unavailable") from exc
    finally:
        os.close(descriptor)
    try:
        after = path.lstat()
    except OSError as exc:
        raise SystemExit("Git packed references are unavailable") from exc
    identity = _stable_file_identity(before)
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o022
        or getattr(before, "st_flags", 0) != 0
        or identity != _stable_file_identity(opened)
        or identity != _stable_file_identity(final)
        or identity != _stable_file_identity(after)
        or len(content) != before.st_size
        or any(b" refs/replace/" in line for line in content.splitlines())
    ):
        raise SystemExit("Git packed references are unsafe")
    return identity, hashlib.sha256(content).hexdigest()


def _git_object_authority_snapshot(root: Path) -> _GitObjectAuthoritySnapshot:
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
            raise SystemExit("Git redirection authority is unavailable") from exc
        raise SystemExit("Git repository redirection is forbidden")
    files = []
    for relative in ("index", "HEAD", "config"):
        identity, digest = _metadata_file_snapshot(
            git_directory / relative,
            max_bytes=_MAX_GIT_AUTHORITY_FILE_BYTES,
        )
        files.append((f".git/{relative}", identity, digest))
    return _GitObjectAuthoritySnapshot(
        identities=identities,
        files=tuple(files),
        loose_refs=_loose_refs_snapshot(git_directory),
        packed_refs=_packed_refs_snapshot(git_directory),
    )


def _git_bytes(root: Path, *arguments: str) -> bytes:
    executable = Path(_trusted_git_executable())
    completed: subprocess.CompletedProcess[bytes] | None = None
    try:
        executable_before = _stable_file_identity(executable.lstat())
        authority_before = _git_object_authority_snapshot(root)
    except OSError:
        raise SystemExit("trusted Git inspection failed") from None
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
            env=_trusted_git_environment(),
            timeout=_GIT_TIMEOUT_SECONDS,
        )
    except OSError, subprocess.SubprocessError:
        completed = None
    try:
        executable_after = _stable_file_identity(executable.lstat())
        authority_after = _git_object_authority_snapshot(root)
    except OSError, SystemExit:
        raise SystemExit("trusted Git inspection failed") from None
    if (
        completed is None
        or completed.returncode != 0
        or executable_after != executable_before
        or authority_after != authority_before
    ):
        raise SystemExit("trusted Git inspection failed")
    return completed.stdout


def _git(root: Path, *arguments: str) -> str:
    try:
        return _git_bytes(root, *arguments).decode("utf-8", errors="strict").strip()
    except UnicodeError as exc:
        raise SystemExit("trusted Git returned non-UTF-8 output") from exc


def _safe_relative(encoded: bytes) -> PurePosixPath:
    try:
        relative = encoded.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise SystemExit("repository path is not UTF-8") from exc
    path = PurePosixPath(relative)
    if (
        not relative
        or relative != relative.strip()
        or path.is_absolute()
        or relative != path.as_posix()
        or "\\" in relative
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise SystemExit("repository path is unsafe")
    return path


def _head_tree(root: Path, commit: str) -> dict[bytes, _TreeEntry]:
    result: dict[bytes, _TreeEntry] = {}
    records = tuple(
        record
        for record in _git_bytes(
            root,
            "ls-tree",
            "-r",
            "-z",
            "--full-tree",
            commit,
        ).split(b"\0")
        if record
    )
    for record in records:
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            mode, kind, object_id = metadata.split(b" ", 2)
        except ValueError as exc:
            raise SystemExit("repository HEAD tree is invalid") from exc
        _safe_relative(encoded_path)
        if (
            kind != b"blob"
            or mode not in {b"100644", b"100755"}
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or encoded_path in result
        ):
            raise SystemExit("repository HEAD tree is invalid")
        result[encoded_path] = _TreeEntry(mode=mode, object_id=object_id)
    if not result:
        raise SystemExit("repository HEAD tree is empty")
    return result


def _index_tree(index: bytes) -> dict[bytes, _TreeEntry]:
    result: dict[bytes, _TreeEntry] = {}
    for record in (record for record in index.split(b"\0") if record):
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            mode, object_id, stage = metadata.split(b" ", 2)
        except ValueError as exc:
            raise SystemExit("repository index is invalid") from exc
        _safe_relative(encoded_path)
        if (
            mode not in {b"100644", b"100755"}
            or stage != b"0"
            or len(object_id) != 40
            or any(value not in b"0123456789abcdef" for value in object_id)
            or encoded_path in result
        ):
            raise SystemExit("repository index is invalid")
        result[encoded_path] = _TreeEntry(mode=mode, object_id=object_id)
    if not result:
        raise SystemExit("repository index is empty")
    return result


def _index_flag_paths(flags: bytes) -> set[bytes]:
    result: set[bytes] = set()
    for record in (record for record in flags.split(b"\0") if record):
        if not record.startswith(b"H "):
            raise SystemExit("repository index flags are unsupported")
        encoded_path = record[2:]
        _safe_relative(encoded_path)
        if encoded_path in result:
            raise SystemExit("repository index flags are invalid")
        result.add(encoded_path)
    if not result:
        raise SystemExit("repository index flags are empty")
    return result


def _open_directory(path: Path) -> int:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        return os.open(path, flags)
    except OSError as exc:
        raise SystemExit("tracked repository directory is unavailable") from exc


def _require_directory_identity(status: os.stat_result, *, device: int) -> None:
    if (
        not stat.S_ISDIR(status.st_mode)
        or status.st_dev != device
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) & 0o022
        or getattr(status, "st_flags", 0) != 0
    ):
        raise SystemExit("tracked repository directory has an unsafe identity")


def _digest_tracked_file(
    root_descriptor: int,
    *,
    path: PurePosixPath,
    entry: _TreeEntry,
    digest: hashlib._Hash,
    root_device: int,
) -> None:
    directory = os.dup(root_descriptor)
    try:
        for component in path.parts[:-1]:
            try:
                named = os.stat(component, dir_fd=directory, follow_symlinks=False)
                child = os.open(
                    component,
                    os.O_RDONLY
                    | getattr(os, "O_DIRECTORY", 0)
                    | getattr(os, "O_CLOEXEC", 0)
                    | getattr(os, "O_NOFOLLOW", 0),
                    dir_fd=directory,
                )
                opened = os.fstat(child)
            except OSError as exc:
                raise SystemExit("tracked repository directory is unavailable") from exc
            _require_directory_identity(named, device=root_device)
            if _stable_file_identity(named) != _stable_file_identity(opened):
                os.close(child)
                raise SystemExit("tracked repository directory changed")
            os.close(directory)
            directory = child

        name = path.parts[-1]
        try:
            named = os.stat(name, dir_fd=directory, follow_symlinks=False)
            descriptor = os.open(
                name,
                os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=directory,
            )
            opened = os.fstat(descriptor)
        except OSError as exc:
            raise SystemExit("tracked repository material is unavailable") from exc
        try:
            expected_mode = 0o755 if entry.mode == b"100755" else 0o644
            identity = _stable_file_identity(named)
            if (
                not stat.S_ISREG(named.st_mode)
                or named.st_dev != root_device
                or named.st_uid != os.geteuid()
                or named.st_nlink != 1
                or stat.S_IMODE(named.st_mode) != expected_mode
                or getattr(named, "st_flags", 0) != 0
                or identity != _stable_file_identity(opened)
            ):
                raise SystemExit("tracked repository material has an unsafe identity")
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
                or _stable_file_identity(final) != _stable_file_identity(opened)
                or _stable_file_identity(current) != _stable_file_identity(opened)
                or sha1.hexdigest().encode("ascii") != entry.object_id
            ):
                raise SystemExit("tracked repository material differs from HEAD")
        finally:
            os.close(descriptor)
    finally:
        os.close(directory)


def _tracked_digest(
    root: Path,
    *,
    head: dict[bytes, _TreeEntry],
    index: bytes,
    flags: bytes,
) -> str:
    indexed = _index_tree(index)
    flag_paths = _index_flag_paths(flags)
    if indexed != head or flag_paths != set(head):
        raise SystemExit("repository index differs from HEAD")
    descriptor = _open_directory(root)
    try:
        opened_root = os.fstat(descriptor)
        named_root = root.lstat()
        _require_directory_identity(opened_root, device=opened_root.st_dev)
        if _stable_file_identity(opened_root) != _stable_file_identity(named_root):
            raise SystemExit("repository root changed")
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
        if _stable_file_identity(final_root) != _stable_file_identity(
            opened_root
        ) or _stable_file_identity(current_root) != _stable_file_identity(opened_root):
            raise SystemExit("repository root changed")
        return digest.hexdigest()
    except OSError as exc:
        raise SystemExit("tracked repository material is unavailable") from exc
    finally:
        os.close(descriptor)


def _require_clean_checkout(
    root: Path,
    *,
    expected_commit: str | None = None,
    allow_source_venv: bool = False,
) -> str:
    if not root.is_absolute():
        raise SystemExit("checkout root must be an absolute path")
    try:
        lexical = root.absolute()
        canonical = root.resolve(strict=True)
    except OSError as exc:
        raise SystemExit("checkout root is unavailable") from exc
    if lexical != canonical or not canonical.is_dir():
        raise SystemExit("checkout root must be one canonical directory")
    authority_before = _git_object_authority_snapshot(canonical)
    try:
        top_level = Path(_git(canonical, "rev-parse", "--show-toplevel")).resolve(strict=True)
    except OSError as exc:
        raise SystemExit("checkout root identity is unavailable") from exc
    if top_level != canonical:
        raise SystemExit("checkout root is not its exact Git worktree root")
    commit = _git(canonical, "rev-parse", "--verify", "HEAD^{commit}")
    if _COMMIT_PATTERN.fullmatch(commit) is None:
        raise SystemExit("checkout has no exact commit identity")
    if expected_commit is not None and commit != expected_commit:
        raise SystemExit("checkout commit does not match the expected identity")
    head = _head_tree(canonical, commit)
    index = _git_bytes(canonical, "ls-files", "--stage", "-z")
    flags = _git_bytes(canonical, "ls-files", "-v", "-z")
    _tracked_digest(canonical, head=head, index=index, flags=flags)
    status = _git_bytes(
        canonical,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
    )
    if status:
        raise SystemExit("checkout is not clean")
    ignored = _git_bytes(
        canonical,
        "ls-files",
        "--others",
        "--ignored",
        "--exclude-standard",
        "-z",
    )
    ignored_paths = tuple(record for record in ignored.split(b"\0") if record)
    allowed_source_venv = allow_source_venv and all(
        len(path.parts) > 1 and path.parts[0] == ".venv"
        for path in (_safe_relative(record) for record in ignored_paths)
    )
    if ignored_paths and not allowed_source_venv:
        raise SystemExit("checkout contains ignored material")
    if (
        _git(canonical, "rev-parse", "--verify", "HEAD^{commit}") != commit
        or _head_tree(canonical, commit) != head
        or _git_bytes(canonical, "ls-files", "--stage", "-z") != index
        or _git_bytes(canonical, "ls-files", "-v", "-z") != flags
        or _git_object_authority_snapshot(canonical) != authority_before
    ):
        raise SystemExit("checkout changed during verification")
    return commit


def _clean_environment(temp_directory: Path) -> dict[str, str]:
    try:
        status = temp_directory.lstat()
        resolved = temp_directory.resolve(strict=True)
    except OSError as exc:
        raise SystemExit("private verification temp is unavailable") from exc
    if (
        resolved != temp_directory
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
        or getattr(status, "st_flags", 0) != 0
    ):
        raise SystemExit("private verification temp has an unsafe identity")
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": _TRUSTED_SYSTEM_PATH,
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(temp_directory),
    }


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def _module_origin(module: ModuleType) -> Path | None:
    filename = getattr(module, "__file__", None)
    return Path(filename).resolve() if isinstance(filename, str) else None


def _assert_branespace_origin(expected_root: Path) -> None:
    spec = importlib.util.find_spec("branespace")
    if spec is None or spec.origin is None:
        raise SystemExit("branespace is not importable")
    origin = Path(spec.origin).resolve()
    if not _is_within(origin, expected_root):
        raise SystemExit(
            f"branespace resolved outside the expected root: {origin} not under {expected_root}"
        )


def _assert_loaded_branespace_origins(expected_root: Path) -> None:
    violations: list[str] = []
    for name, module in sorted(sys.modules.items()):
        if name != "branespace" and not name.startswith("branespace."):
            continue
        if module is None:
            continue
        origin = _module_origin(module)
        if origin is not None and not _is_within(origin, expected_root):
            violations.append(f"{name}: {origin}")
    if violations:
        raise SystemExit(
            "branespace modules escaped the expected import root:\n" + "\n".join(violations)
        )


def _unittest_result_passes(result: unittest.TestResult) -> bool:
    return (
        result.testsRun == _EXPECTED_TEST_COUNT
        and not result.errors
        and not result.failures
        and not result.skipped
        and not result.expectedFailures
        and not result.unexpectedSuccesses
        and result.wasSuccessful()
    )


def _run_unittest_child(
    *,
    mode: str,
    provider_root: Path,
    expected_core_root: Path,
) -> int:
    if sys.version_info[:2] != (3, 14):
        raise SystemExit(f"Python 3.14 is required, got {sys.version.split()[0]}")
    if mode == "source":
        sys.path[:] = [
            str(provider_root),
            str(expected_core_root),
            *[
                item
                for item in sys.path
                if item
                and "site-packages" not in item
                and not _is_within(Path(item), provider_root)
            ],
        ]
    else:
        sys.path.insert(0, str(provider_root))
    _assert_branespace_origin(expected_core_root)

    suite = unittest.defaultTestLoader.discover(
        start_dir=str(provider_root / "tests"),
        top_level_dir=str(provider_root),
    )
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    exceptional_counts = {
        "errors": len(result.errors),
        "failures": len(result.failures),
        "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
    }
    summary = {"tests_run": result.testsRun, **exceptional_counts}
    print("verify-unittest-summary=" + json.dumps(summary, sort_keys=True), flush=True)
    if not _unittest_result_passes(result):
        return 1
    _assert_loaded_branespace_origins(expected_core_root)
    return 0


def _require_installed_mode_environment() -> None:
    populated = [key for key in _SOURCE_ENVIRONMENT_KEYS if os.environ.get(key)]
    if populated:
        raise SystemExit(
            "--installed-core forbids Core source-path environment: " + ", ".join(populated)
        )


def _tool_path(interpreter: Path, name: str) -> Path:
    candidate = (interpreter.parent / name).absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise SystemExit(f"required tool is unavailable beside the interpreter: {candidate}")
    return candidate


def _selected_interpreter_path(executable: Path, *, prefix: Path) -> Path:
    candidate = executable.absolute()
    selected_prefix = prefix.absolute()
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise SystemExit(f"selected Python is unavailable: {candidate}")
    try:
        candidate.relative_to(selected_prefix)
    except ValueError as exc:
        raise SystemExit(f"selected Python is outside its interpreter prefix: {candidate}") from exc
    return candidate


def _verify_parent(arguments: argparse.Namespace) -> int:
    provider_root = Path(__file__).resolve().parents[1]
    provider_commit = _require_clean_checkout(provider_root)

    if arguments.installed_core:
        if arguments.core_commit is not None:
            raise SystemExit("--core-commit is valid only with --core-root")
        _require_installed_mode_environment()
        selected_prefix = Path(sys.prefix).absolute()
        interpreter = _selected_interpreter_path(
            Path(sys.executable),
            prefix=selected_prefix,
        )
        expected_core_root = selected_prefix.resolve()
        child_mode = "installed"
        isolation_flags = ["-I", "-B"]
    elif arguments.core_root is not None:
        if (
            arguments.core_commit is None
            or _COMMIT_PATTERN.fullmatch(arguments.core_commit) is None
        ):
            raise SystemExit("--core-root requires an exact lowercase 40-hex --core-commit")
        expected_core_root = arguments.core_root.expanduser()
        if not expected_core_root.is_absolute():
            raise SystemExit("--core-root must be absolute")
        expected_core_root = expected_core_root.resolve()
        _require_clean_checkout(
            expected_core_root,
            expected_commit=arguments.core_commit,
            allow_source_venv=True,
        )
        source_prefix = expected_core_root / ".venv"
        interpreter = _selected_interpreter_path(
            source_prefix / "bin" / "python",
            prefix=source_prefix,
        )
        child_mode = "source"
        isolation_flags = ["-S", "-B"]
    else:
        raise SystemExit("choose exactly one of --installed-core or --core-root")

    ruff = _tool_path(interpreter, "ruff")
    child_command = [
        str(interpreter),
        *isolation_flags,
        str(Path(__file__).resolve()),
        "--_test-child",
        child_mode,
        "--_provider-root",
        str(provider_root),
        "--_expected-core-root",
        str(expected_core_root),
    ]
    if (
        _TEST_TIMEOUT_SECONDS + 2 * _RUFF_TIMEOUT_SECONDS + 3 * _PROCESS_CLEANUP_TIMEOUT_SECONDS
        >= _OUTER_GATE_TIMEOUT_SECONDS
    ):
        raise SystemExit("internal verifier budgets exceed the release gate")
    with tempfile.TemporaryDirectory(
        prefix="branespace-ollama-verifier-",
        dir="/tmp",
    ) as raw_temp_directory:
        temp_directory = Path(raw_temp_directory).resolve(strict=True)
        environment = _clean_environment(temp_directory)
        _run(
            child_command,
            cwd=provider_root,
            environment=environment,
            timeout=_TEST_TIMEOUT_SECONDS,
            label="provider test phase",
        )
        _run(
            [str(ruff), "check", "--no-cache", "."],
            cwd=provider_root,
            environment=environment,
            timeout=_RUFF_TIMEOUT_SECONDS,
            label="Ruff lint phase",
        )
        _run(
            [str(ruff), "format", "--check", "--no-cache", "."],
            cwd=provider_root,
            environment=environment,
            timeout=_RUFF_TIMEOUT_SECONDS,
            label="Ruff format phase",
        )

    if _require_clean_checkout(provider_root, expected_commit=provider_commit) != provider_commit:
        raise AssertionError("provider checkout changed during verification")
    if arguments.core_root is not None:
        _require_clean_checkout(
            expected_core_root,
            expected_commit=arguments.core_commit,
            allow_source_venv=True,
        )
    print(
        "verify-result="
        + json.dumps(
            {
                "core_mode": child_mode,
                "provider_commit": provider_commit,
                "status": "passed",
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return 0


def main() -> int:
    arguments = _parser().parse_args()
    if arguments._test_child is not None:
        if arguments._provider_root is None or arguments._expected_core_root is None:
            raise SystemExit("internal test-child arguments are incomplete")
        return _run_unittest_child(
            mode=arguments._test_child,
            provider_root=arguments._provider_root.resolve(),
            expected_core_root=arguments._expected_core_root.resolve(),
        )
    return _verify_parent(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
