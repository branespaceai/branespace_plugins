"""Observe the fixed system shell and advertise its exact resolved executable."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from collections import deque

_MAX_LINKS = 16
_MAX_COMPONENTS = 128
_MAX_EXECUTABLE_BYTES = 8_388_608
_SHELL = "/bin/sh"


class LinuxShellUnavailable(RuntimeError):
    """The fixed shell path has no bounded, stable system-owned observation."""


def _fail():
    raise LinuxShellUnavailable("local Linux shell is unavailable") from None


def _identity(value):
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


def _system_owner(value, *, symlink=False):
    if value.st_uid != 0 or value.st_gid != 0 or value.st_nlink < 1:
        _fail()
    if not symlink and (value.st_mode & 0o022 or value.st_mode & (stat.S_ISUID | stat.S_ISGID)):
        _fail()


def _observe_route():
    pending = deque(_SHELL.split("/")[1:])
    resolved = []
    observations = []
    links = 0
    count = 0
    root = os.lstat("/")
    _system_owner(root)
    if not stat.S_ISDIR(root.st_mode):
        _fail()
    observations.append(("/", _identity(root), None))
    while pending:
        count += 1
        if count > _MAX_COMPONENTS:
            _fail()
        component = pending.popleft()
        if component in ("", "."):
            continue
        if component == "..":
            if not resolved:
                _fail()
            resolved.pop()
            continue
        path = "/" + "/".join((*resolved, component))
        observed = os.lstat(path)
        if stat.S_ISLNK(observed.st_mode):
            links += 1
            if links > _MAX_LINKS:
                _fail()
            _system_owner(observed, symlink=True)
            target = os.readlink(path)
            if not target or len(target.encode("utf-8")) > 4096 or "\0" in target:
                _fail()
            observations.append((path, _identity(observed), target))
            if target.startswith("/"):
                resolved = []
            pending.extendleft(reversed(target.split("/")))
        else:
            _system_owner(observed)
            if pending and not stat.S_ISDIR(observed.st_mode):
                _fail()
            observations.append((path, _identity(observed), None))
            resolved.append(component)
    path = "/" + "/".join(resolved)
    if not resolved:
        _fail()
    return path, tuple(observations)


def _check_route(observations):
    for path, identity, target in observations:
        if _identity(os.lstat(path)) != identity:
            _fail()
        if target is not None and os.readlink(path) != target:
            _fail()


def _revision_route(observations):
    """Bind the shell route, without treating sibling entries as shell changes."""
    result = []
    for path, identity, target in observations:
        device, inode, mode, _, uid, gid, *_ = identity
        if stat.S_ISDIR(mode):
            # Directory size, link count and times describe all child entries.
            # Their full values still fence each individual observation below.
            identity = (device, inode, mode, uid, gid)
        result.append((path, identity, target))
    return tuple(result)


def observe_shell() -> tuple[str, str]:
    try:
        path, route = _observe_route()
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            _system_owner(before)
            if (
                not stat.S_ISREG(before.st_mode)
                or not before.st_mode & stat.S_IXOTH
                or not 0 < before.st_size <= _MAX_EXECUTABLE_BYTES
            ):
                _fail()
            if _identity(before) != route[-1][1]:
                _fail()
            digest = hashlib.sha256()
            remaining = before.st_size
            while remaining:
                part = os.read(fd, min(65536, remaining))
                if not part:
                    _fail()
                digest.update(part)
                remaining -= len(part)
            if os.read(fd, 1) or _identity(os.fstat(fd)) != _identity(before):
                _fail()
            _check_route(route)
        finally:
            os.close(fd)
        envelope = {
            "path": path,
            "route": _revision_route(route),
            "content_sha256": digest.hexdigest(),
        }
        serialized = json.dumps(
            envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
        return path, "sha256:" + hashlib.sha256(serialized).hexdigest()
    except Exception:
        pass
    _fail()
