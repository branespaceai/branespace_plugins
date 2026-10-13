"""Bounded Linux thread-principal observations; no authority is created here."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

_STATUS = Path("/proc/thread-self/status")
_NAMESPACE = "/proc/thread-self/ns/user"
_MAX_STATUS_BYTES = 65_536
_MAX_GROUPS = 256
_FIELDS = frozenset(
    {"Uid", "Gid", "Groups", "CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs"}
)


class LinuxPrincipalUnavailable(RuntimeError):
    """The ordinary current-thread principal could not be established."""


def _fail():
    raise LinuxPrincipalUnavailable("local Linux principal is unavailable") from None


def _ids(value: str, count: int | None = None) -> tuple[int, ...]:
    parts = value.split()
    if (count is not None and len(parts) != count) or len(parts) > _MAX_GROUPS:
        _fail()
    if any(not item.isascii() or not item.isdecimal() or len(item) > 10 for item in parts):
        _fail()
    result = tuple(int(item) for item in parts)
    if any(item >= 2**32 for item in result):
        _fail()
    return result


def parse_status(content: bytes) -> tuple:
    if type(content) is not bytes or not 0 < len(content) <= _MAX_STATUS_BYTES:
        _fail()
    if b"\x00" in content:
        _fail()
    fields = {}
    keys = {key.encode("ascii"): key for key in _FIELDS}
    for line in content.splitlines():
        raw_key, sep, value = line.partition(b":")
        if raw_key in keys:
            key = keys[raw_key]
            if not sep or key in fields:
                _fail()
            try:
                fields[key] = value.decode("ascii").strip()
            except UnicodeError:
                _fail()
    if set(fields) != _FIELDS:
        _fail()
    uids, gids = _ids(fields["Uid"], 4), _ids(fields["Gid"], 4)
    groups = tuple(sorted(_ids(fields["Groups"])))
    if len(set(groups)) != len(groups) or not uids[0] or len(set(uids)) != 1 or len(set(gids)) != 1:
        _fail()
    capabilities = []
    for key in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
        value = fields[key]
        if not 1 <= len(value) <= 16 or any(char not in "0123456789abcdefABCDEF" for char in value):
            _fail()
        capabilities.append(int(value, 16))
    if any(capabilities[index] for index in (0, 1, 2, 4)):
        _fail()
    if fields["NoNewPrivs"] not in ("0", "1"):
        _fail()
    return uids, gids, groups, tuple(capabilities), int(fields["NoNewPrivs"])


def _syscall_identity() -> tuple:
    uids, gids, groups = os.getresuid(), os.getresgid(), os.getgroups()
    if (
        type(uids) is not tuple
        or len(uids) != 3
        or type(gids) is not tuple
        or len(gids) != 3
        or type(groups) is not list
        or len(groups) > _MAX_GROUPS
        or any(type(item) is not int or item < 0 for item in (*uids, *gids, *groups))
    ):
        _fail()
    return uids, gids, tuple(sorted(groups))


def _namespace_identity() -> tuple[int, int]:
    observed = os.stat(_NAMESPACE)
    if type(observed.st_dev) is not int or type(observed.st_ino) is not int or observed.st_ino <= 0:
        _fail()
    return observed.st_dev, observed.st_ino


def observe_principal() -> tuple:
    try:
        if sys.platform != "linux" or os.name != "posix":
            _fail()
        before = _syscall_identity(), _namespace_identity()
        with _STATUS.open("rb") as stream:
            status = parse_status(stream.read(_MAX_STATUS_BYTES + 1))
        after = _syscall_identity(), _namespace_identity()
        if (
            before != after
            or status[0][:3] != before[0][0]
            or status[1][:3] != before[0][1]
            or status[2] != before[0][2]
        ):
            _fail()
        return (*status, before[1])
    except Exception:
        pass
    _fail()


def principal_revision(snapshot: tuple) -> str:
    content = json.dumps(
        {
            "protocol": "ai.branespace.provider.computer.local_linux.principal_revision.v1",
            "principal": snapshot,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    return "sha256:" + hashlib.sha256(content).hexdigest()
