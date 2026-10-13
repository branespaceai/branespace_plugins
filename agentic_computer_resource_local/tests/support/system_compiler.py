from __future__ import annotations

import os
import stat
import subprocess
from collections.abc import Sequence
from pathlib import Path

SYSTEM_COMPILER = Path("/usr/bin/cc")
SYSTEM_PATH_DIRECTORIES = (Path("/usr/bin"), Path("/bin"))
SYSTEM_TEMP_DIRECTORY = Path("/private/tmp")
VERIFIER_TEMP_ROOT_ENV = "BRANESPACE_MACOS_PROVIDER_VERIFIER_TEMP_ROOT"


class SystemCompilerUnavailable(RuntimeError):
    """The fixed macOS release compiler boundary was not trustworthy."""


def _stable_identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_uid,
        value.st_gid,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def authenticated_system_compiler() -> tuple[Path, os.stat_result]:
    try:
        metadata = SYSTEM_COMPILER.lstat()
        resolved = SYSTEM_COMPILER.resolve(strict=True)
    except OSError as exc:
        raise SystemCompilerUnavailable("authenticated system compiler is unavailable") from exc
    if (
        resolved != SYSTEM_COMPILER
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o755
    ):
        raise SystemCompilerUnavailable("authenticated system compiler is invalid")
    return SYSTEM_COMPILER, metadata


def closed_compile_environment() -> dict[str, str]:
    try:
        path_metadata = tuple(
            (directory, directory.lstat(), directory.resolve(strict=True))
            for directory in SYSTEM_PATH_DIRECTORIES
        )
        system_temp_metadata = SYSTEM_TEMP_DIRECTORY.lstat()
        resolved_system_temp = SYSTEM_TEMP_DIRECTORY.resolve(strict=True)
    except OSError as exc:
        raise SystemCompilerUnavailable(
            "authenticated system compiler environment is unavailable"
        ) from exc
    if any(
        resolved != directory
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) & 0o022
        for directory, metadata, resolved in path_metadata
    ) or (
        resolved_system_temp != SYSTEM_TEMP_DIRECTORY
        or not stat.S_ISDIR(system_temp_metadata.st_mode)
        or system_temp_metadata.st_uid != 0
        or system_temp_metadata.st_gid != 0
        or stat.S_IMODE(system_temp_metadata.st_mode) != 0o1777
    ):
        raise SystemCompilerUnavailable("authenticated system compiler environment is invalid")
    selected_temp = SYSTEM_TEMP_DIRECTORY
    verifier_temp = os.environ.get(VERIFIER_TEMP_ROOT_ENV)
    if verifier_temp is not None:
        candidate = Path(verifier_temp)
        try:
            temp_metadata = candidate.lstat()
            resolved_temp = candidate.resolve(strict=True)
        except OSError as exc:
            raise SystemCompilerUnavailable(
                "private verifier compiler temp root is unavailable"
            ) from exc
        if (
            not candidate.is_absolute()
            or candidate != resolved_temp
            or candidate.parent != SYSTEM_TEMP_DIRECTORY
            or not stat.S_ISDIR(temp_metadata.st_mode)
            or temp_metadata.st_uid != os.geteuid()
            or stat.S_IMODE(temp_metadata.st_mode) != 0o700
        ):
            raise SystemCompilerUnavailable("private verifier compiler temp root is invalid")
        selected_temp = candidate
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": ":".join(os.fspath(directory) for directory in SYSTEM_PATH_DIRECTORIES),
        "TMPDIR": os.fspath(selected_temp),
    }


def run_system_compiler(arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
    executable, before = authenticated_system_compiler()
    try:
        completed = subprocess.run(
            (os.fspath(executable), *arguments),
            check=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env=closed_compile_environment(),
            cwd="/",
            timeout=120,
        )
        after = executable.lstat()
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemCompilerUnavailable("authenticated system compiler failed") from exc
    if _stable_identity(before) != _stable_identity(after):
        raise SystemCompilerUnavailable("authenticated system compiler changed during execution")
    return completed
