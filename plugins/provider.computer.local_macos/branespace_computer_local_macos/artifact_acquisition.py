from __future__ import annotations

import base64
import errno
import hashlib
import os
import stat
import time
import unicodedata
from contextlib import ExitStack

from branespace.plugin_api.contracts.computer.artifact_acquisition_v1 import (
    ComputerArtifactAcquisitionProviderContext,
    ComputerArtifactAcquisitionRequest,
    ComputerArtifactAcquisitionResponse,
)

from .runtime import _require_supported_host

_MAX_CONTENT_BYTES = 16 * 1024 * 1024
_READ_CHUNK_BYTES = 65_536


class _Unavailable(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


def handle(
    request: ComputerArtifactAcquisitionRequest,
    context: ComputerArtifactAcquisitionProviderContext,
) -> ComputerArtifactAcquisitionResponse:
    """Observe one explicit regular file without following symbolic links.

    Cancellation and deadline checks surround filesystem calls. They do not
    promise to interrupt a syscall blocked inside the operating system.
    """

    if type(request) is not ComputerArtifactAcquisitionRequest:
        raise TypeError("local macOS acquisition requires an artifact acquisition request")
    if type(context) is not ComputerArtifactAcquisitionProviderContext:
        raise TypeError("local macOS acquisition requires a provider context")
    if (
        type(context.maximum_bytes) is not int
        or not 0 < context.maximum_bytes <= _MAX_CONTENT_BYTES
    ):
        raise TypeError("local macOS acquisition requires a bounded byte limit")
    if type(context.deadline_monotonic_ns) is not int or context.deadline_monotonic_ns <= 0:
        raise TypeError("local macOS acquisition requires a deadline")
    _require_supported_host()

    try:
        content, display_name = _read_file(request.path, context)
        _check_current(context)
        response = ComputerArtifactAcquisitionResponse.from_payload(
            {
                "schema_version": 1,
                "outcome": "acquired",
                "artifact": {
                    "display_name": _display_name(display_name),
                    "media_type": _media_type(content),
                    "size_bytes": len(content),
                    "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
                    "data_base64": base64.b64encode(content).decode("ascii"),
                },
            }
        )
        _check_current(context)
        return response
    except _Unavailable as exc:
        reason = exc.reason
    except OSError:
        # Do not expose a requested path, native error, or partial content.
        reason = "file_unavailable"
    return ComputerArtifactAcquisitionResponse.from_payload(
        {"schema_version": 1, "outcome": "unavailable", "reason": reason}
    )


def _check_current(context: ComputerArtifactAcquisitionProviderContext) -> None:
    cancelled = context.cancellation_requested()
    if type(cancelled) is not bool:
        raise TypeError("local macOS acquisition requires a boolean cancellation probe")
    if cancelled:
        raise _Unavailable("cancelled")
    if time.monotonic_ns() >= context.deadline_monotonic_ns:
        raise _Unavailable("deadline_exceeded")


def _read_file(
    path: str,
    context: ComputerArtifactAcquisitionProviderContext,
) -> tuple[bytes, str]:
    # Never expand a home alias, resolve a symlink, or interpret shell syntax.
    if type(path) is not str or not path.startswith("/") or "\x00" in path:
        raise _Unavailable("file_unavailable")
    parts = tuple(part for part in path.split("/") if part)
    if any(part in {".", ".."} for part in parts):
        raise _Unavailable("file_unavailable")
    if not parts or path.endswith("/"):
        raise _Unavailable("not_regular")
    _check_current(context)
    flags = _open_flags()
    directory_flags = flags | os.O_DIRECTORY
    # Keep every parent open, so each observed child entry can be checked
    # against the same directory after reading instead of re-resolving a path.
    with ExitStack() as custody:
        parent = os.open("/", directory_flags)
        custody.callback(os.close, parent)
        directory_entries: list[tuple[int, str, int, tuple[int, ...]]] = []
        for name in parts[:-1]:
            _check_current(context)
            observed = os.stat(name, dir_fd=parent, follow_symlinks=False)
            _require_directory(observed)
            child = _open_entry(name, directory_flags, parent)
            custody.callback(os.close, child)
            opened = os.fstat(child)
            if _directory_identity(opened) != _directory_identity(observed):
                raise _Unavailable("changed")
            directory_entries.append((parent, name, child, _directory_identity(opened)))
            parent = child

        _check_current(context)
        name = parts[-1]
        observed = os.stat(name, dir_fd=parent, follow_symlinks=False)
        _require_file(observed, context.maximum_bytes)
        descriptor = _open_entry(name, flags, parent)
        custody.callback(os.close, descriptor)
        before = os.fstat(descriptor)
        _require_file(before, context.maximum_bytes)
        if _file_identity(observed) != _file_identity(before):
            raise _Unavailable("changed")
        content = _read_bounded(descriptor, context)
        _check_current(context)
        after = os.fstat(descriptor)
        entry = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (
            _file_identity(before) != _file_identity(after)
            or _file_identity(before) != _file_identity(entry)
            or len(content) != after.st_size
        ):
            raise _Unavailable("changed")
        for ancestor, component, child, identity in reversed(directory_entries):
            _check_current(context)
            if (
                _directory_identity(os.fstat(child)) != identity
                or _directory_identity(os.stat(component, dir_fd=ancestor, follow_symlinks=False))
                != identity
            ):
                raise _Unavailable("changed")
        _check_current(context)
        return content, name


def _open_flags() -> int:
    required = (os.O_CLOEXEC, os.O_NOFOLLOW, os.O_NONBLOCK, os.O_DIRECTORY)
    if any(type(value) is not int or value <= 0 for value in required):
        raise _Unavailable("file_unavailable")
    return os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK


def _open_entry(name: str, flags: int, parent: int) -> int:
    try:
        return os.open(name, flags, dir_fd=parent)
    except OSError as exc:
        reason = (
            "symlink_unsupported"
            if exc.errno in {errno.ELOOP, errno.EMLINK}
            else "file_unavailable"
        )
    raise _Unavailable(reason) from None


def _require_directory(value: os.stat_result) -> None:
    if stat.S_ISLNK(value.st_mode):
        raise _Unavailable("symlink_unsupported")
    if not stat.S_ISDIR(value.st_mode):
        raise _Unavailable("not_regular")


def _require_file(value: os.stat_result, maximum_bytes: int) -> None:
    if stat.S_ISLNK(value.st_mode):
        raise _Unavailable("symlink_unsupported")
    if not stat.S_ISREG(value.st_mode):
        raise _Unavailable("not_regular")
    if value.st_size > maximum_bytes:
        raise _Unavailable("too_large")


def _read_bounded(descriptor: int, context: ComputerArtifactAcquisitionProviderContext) -> bytes:
    content = bytearray()
    while True:
        _check_current(context)
        chunk = os.read(
            descriptor, min(_READ_CHUNK_BYTES, context.maximum_bytes + 1 - len(content))
        )
        if not chunk:
            return bytes(content)
        content.extend(chunk)
        if len(content) > context.maximum_bytes:
            raise _Unavailable("too_large")


def _file_identity(value: os.stat_result) -> tuple[int, ...]:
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


def _directory_identity(value: os.stat_result) -> tuple[int, ...]:
    # Directory contents may legitimately change during a read. Bind the
    # directory itself and its entry, not unrelated sibling-file activity.
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid)


def _media_type(content: bytes) -> str:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    try:
        decoded = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return "application/octet-stream"
    if all(character in "\t\r\n" or ord(character) >= 32 for character in decoded):
        return "text/plain"
    return "application/octet-stream"


def _display_name(name: str) -> str:
    # Native macOS names may be decomposed Unicode or contain backslashes.
    # Adapt the display label only; the requested native path remains exact.
    label = unicodedata.normalize("NFC", name).strip().replace("\\", "_")
    if not label or label in {".", ".."} or len(label.encode("utf-8")) > 255:
        return "acquired-file"
    return label
