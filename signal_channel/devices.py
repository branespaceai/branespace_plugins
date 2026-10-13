"""Private linked-device folders. signal-cli keeps its keys here; only identities leave."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import local_state
from .routing import InvalidEvidence, signal_aci, signal_number

_DEVICE_ID = re.compile(r"[0-9a-f]{32}")
IDENTITY_FILE = "identity.json"
_MAX_IDENTITY_BYTES = 4096


class DeviceUnavailable(RuntimeError):
    """A content-free device-state failure."""


def state_root() -> Path:
    # Outside every Branespace home; per user and per OS (see local_state).
    return local_state.state_root("Signal")


def private_directory(path: Path) -> Path:
    """Create or tighten one private directory; never follow a symlink."""
    try:
        return local_state.private_directory(path)
    except local_state.StateUnavailable:
        raise DeviceUnavailable("state_directory_unavailable") from None


def devices_root() -> Path:
    return state_root() / "devices"


@dataclass(frozen=True, repr=False)
class LinkedDevice:
    device_id: str
    path: Path
    aci: str
    number: str | None

    @property
    def selector(self) -> str:
        """How signal-cli selects this account: its number, else its ACI."""
        return self.number or self.aci


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def read_identity(path: Path) -> tuple[str, str | None] | None:
    """The account recorded when linking finished; missing means not linked."""
    record = path / IDENTITY_FILE
    try:
        info = os.lstat(record)
    except FileNotFoundError:
        return None
    except OSError:
        raise DeviceUnavailable("device_unavailable") from None
    if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_IDENTITY_BYTES:
        raise DeviceUnavailable("device_unavailable")
    try:
        value = json.loads(record.read_text(encoding="utf-8"), object_pairs_hook=_pairs)
        if type(value) is not dict or set(value) != {"schema_version", "aci", "number"}:
            raise ValueError
        if value["schema_version"] != 1:
            raise ValueError
        return signal_aci(value["aci"]), signal_number(value["number"])
    except OSError, UnicodeError, ValueError, RecursionError, InvalidEvidence:
        raise DeviceUnavailable("device_unavailable") from None


def write_identity(path: Path, aci: str, number: str | None) -> None:
    """Record the linked account atomically, readable only by this user."""
    signal_aci(aci)
    signal_number(number)
    temporary = path / (IDENTITY_FILE + ".tmp")
    raw = json.dumps({"schema_version": 1, "aci": aci, "number": number}, separators=(",", ":"))
    try:
        descriptor = local_state.open_private_file(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path / IDENTITY_FILE)
    except OSError:
        raise DeviceUnavailable("device_unavailable") from None


def scan() -> tuple[tuple[LinkedDevice, ...], tuple[Path, ...]]:
    """Linked devices and incomplete folders; unexpected entries fail closed."""
    root = devices_root()
    if not root.exists():
        return (), ()
    private_directory(root)
    linked, incomplete = [], []
    try:
        entries = sorted(root.iterdir())
    except OSError:
        raise DeviceUnavailable("device_unavailable") from None
    if len(entries) > 16:
        raise DeviceUnavailable("device_unavailable")
    for entry in entries:
        if entry.name.startswith(".") and entry.is_file() and not _is_link(entry):
            continue
        if _DEVICE_ID.fullmatch(entry.name) is None or _is_link(entry) or not entry.is_dir():
            raise DeviceUnavailable("device_unavailable")
        identity = read_identity(entry)
        if identity is None:
            incomplete.append(entry)
        else:
            linked.append(LinkedDevice(entry.name, entry, *identity))
    return tuple(linked), tuple(incomplete)


def linked_device(device_id: str | None = None) -> LinkedDevice | None:
    """The single linked device, optionally required to have an exact id."""
    linked, _ = scan()
    if len(linked) > 1:
        raise DeviceUnavailable("ambiguous_devices")
    device = linked[0] if linked else None
    if device_id is not None and (device is None or device.device_id != device_id):
        raise DeviceUnavailable("device_changed")
    return device


def create_device() -> Path:
    path = private_directory(devices_root()) / uuid.uuid4().hex
    try:
        path.mkdir(mode=0o700)
    except OSError:
        raise DeviceUnavailable("device_unavailable") from None
    return path


def _is_link(path: Path) -> bool:
    # A Windows junction is not a symlink, yet it leads elsewhere just the same.
    return path.is_symlink() or path.is_junction()


def _require_device(path: Path) -> None:
    if (
        path.parent != devices_root()
        or _DEVICE_ID.fullmatch(path.name) is None
        or _is_link(path)
        or not path.is_dir()
    ):
        raise DeviceUnavailable("device_unavailable")


def clear_device(path: Path) -> None:
    """Delete one device folder's keys, keeping only the lock file its caller holds.

    Windows cannot delete a file that is still open, so the folder and its lock
    file are removed with remove_device once the lock is released.
    """
    _require_device(path)
    try:
        for entry in sorted(path.iterdir()):
            if entry.name == ".lock":
                continue
            if entry.is_dir() and not _is_link(entry):
                shutil.rmtree(entry)
            else:
                # Removes a file, symlink or junction itself, never what it leads to.
                entry.unlink()
    except OSError:
        raise DeviceUnavailable("device_removal_unconfirmed") from None


def remove_device(path: Path) -> None:
    _require_device(path)
    try:
        shutil.rmtree(path)
    except OSError:
        raise DeviceUnavailable("device_removal_unconfirmed") from None


def remove_all() -> None:
    """Delete every local device folder; none may be in use by any process."""
    root = devices_root()
    if not root.exists():
        return
    private_directory(root)
    try:
        for entry in sorted(root.iterdir()):
            if _is_link(entry) or entry.is_file():
                # Removes a symlink or junction itself, never what it leads to.
                entry.unlink()
            elif entry.is_dir() and _DEVICE_ID.fullmatch(entry.name):
                DeviceLock(entry).acquire(timeout=0).release()
                shutil.rmtree(entry)
            else:
                raise DeviceUnavailable("device_unavailable")
    except OSError:
        raise DeviceUnavailable("device_removal_unconfirmed") from None


class DeviceLock:
    """Exclusive ownership across threads, runtime generations and processes.

    signal-cli must never run twice over the same keys; every process start holds this.
    """

    def __init__(self, path: Path):
        self._path = path
        self._lock = local_state.FileLock(path / ".lock")

    def acquire(self, *, timeout: float = 0.0) -> DeviceLock:
        # Never create a lock file behind a symlink or junction.
        if _is_link(self._path):
            raise DeviceUnavailable("device_unavailable")
        try:
            self._lock.acquire(timeout=timeout)
        except local_state.LockBusy:
            raise DeviceUnavailable("device_busy") from None
        except local_state.StateUnavailable:
            raise DeviceUnavailable("device_unavailable") from None
        return self

    def release(self) -> None:
        self._lock.release()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.release()
