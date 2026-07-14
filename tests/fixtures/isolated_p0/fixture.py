"""Executable, fixed-function isolated P0 probes.

The probes are fixture evidence only.  They expose no arbitrary payload or
provider surface and cannot make the isolated execution contract available.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import platform
import re
import select
import stat
import struct
import subprocess
import time
from pathlib import Path


FIXTURE_DIR = Path(__file__).resolve().parent
SENTINEL = Path("/etc/branespace-fixture-disposable")
SENTINEL_CONTENT = b"BRANESPACE DISPOSABLE CONFORMANCE VM\n"
NATIVE_TARGETS = {
    "p0_admission_probe": ("admission_probe.c",),
    "p0_clone_barrier_probe": ("clone_barrier_probe.c",),
    "p0_trampoline": ("trampoline.c",),
    "p0_marker": ("marker.c",),
    "p0_lifecycle_owner": ("lifecycle_owner.c",),
}
BUILD_RECEIPT_NAME = "fixture-build-receipt.json"
LIFECYCLE_UNIT_TEMPLATE = b"""[Unit]
Description=Branespace isolated P0 lifecycle fixture only

[Service]
Type=notify
NotifyAccess=main
User=61232
Group=61232
ExecStart=@FIXTURE_BUILD_DIR@/p0_lifecycle_owner
Environment=BRANE_P0_LIFECYCLE_MODE=@FIXTURE_MODE@
Delegate=cpu memory pids
KillMode=control-group
WatchdogSec=1s
WatchdogSignal=SIGKILL
SendSIGKILL=yes
TimeoutStopSec=2s
Restart=on-failure
RestartSec=100ms
NoNewPrivileges=yes
PrivateTmp=yes
UMask=0077
"""


@dataclasses.dataclass(frozen=True)
class VerifiedBuild:
    binaries: dict[str, Path]
    source_snapshots: dict[str, bytes]


class P0Unavailable(RuntimeError):
    pass


class UnitWriteFailure(P0Unavailable):
    def __init__(self, message: str, *, path_may_exist: bool):
        super().__init__(message)
        self.path_may_exist = path_may_exist


@dataclasses.dataclass(frozen=True)
class P0Platform:
    system: str
    machine: str
    debian_version: str
    os_id: str
    os_version_id: str
    cgroup_v2: bool
    systemd_pid1: bool
    sentinel_device: int
    sentinel_inode: int


def _os_release() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key] = value.strip('"\'')
    return values


def exact_p0_platform() -> P0Platform:
    system = platform.system()
    machine = platform.machine()
    if system != "Linux" or machine != "x86_64":
        raise P0Unavailable(f"unsupported_platform:{system.lower()}:{machine.lower()}")
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        raise P0Unavailable("bare_disposable_vm_required")
    container_probe = subprocess.run(
        ["/usr/bin/systemd-detect-virt", "--container", "--quiet"],
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
        timeout=2,
    )
    if container_probe.returncode == 0:
        raise P0Unavailable("bare_disposable_vm_required")
    if container_probe.returncode != 1:
        raise P0Unavailable("container_detection_uncertain")
    debian_version = Path("/etc/debian_version").read_text(
        encoding="utf-8"
    ).strip()
    release = _os_release()
    if (
        debian_version != "13.6"
        or release.get("ID") != "debian"
        or release.get("VERSION_ID") != "13"
    ):
        raise P0Unavailable("unsupported_debian_release")
    sentinel_stat = os.lstat(SENTINEL)
    if (
        not stat.S_ISREG(sentinel_stat.st_mode)
        or sentinel_stat.st_uid != 0
        or sentinel_stat.st_mode & 0o022
        or SENTINEL.read_bytes() != SENTINEL_CONTENT
    ):
        raise P0Unavailable("invalid_disposable_vm_sentinel")
    cgroup_v2 = Path("/sys/fs/cgroup/cgroup.controllers").is_file()
    try:
        pid1 = Path("/proc/1/comm").read_text(encoding="utf-8").strip()
    except OSError:
        pid1 = ""
    if not cgroup_v2 or pid1 != "systemd":
        raise P0Unavailable("required_cgroup_v2_systemd_host_absent")
    return P0Platform(
        system=system,
        machine=machine,
        debian_version=debian_version,
        os_id=release["ID"],
        os_version_id=release["VERSION_ID"],
        cgroup_v2=cgroup_v2,
        systemd_pid1=pid1 == "systemd",
        sentinel_device=sentinel_stat.st_dev,
        sentinel_inode=sentinel_stat.st_ino,
    )


def source_digests() -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(FIXTURE_DIR.iterdir())
        if path.suffix in {".c", ".in", ".py"}
    }


def _require_canonical_absolute(path: Path, label: str) -> None:
    text = os.fspath(path)
    if (
        not path.is_absolute()
        or path == Path("/")
        or "\x00" in text
        or "//" in text
        or any(part in {"", ".", ".."} for part in path.parts[1:])
    ):
        raise P0Unavailable(f"noncanonical_{label}")


def _require_root_owned_components(path: Path, *, include_final: bool) -> None:
    _require_canonical_absolute(path, "tcb_path")
    parts = path.parts[1:] if include_final else path.parent.parts[1:]
    cursor = Path("/")
    for part in parts:
        cursor /= part
        item = os.lstat(cursor)
        if (
            stat.S_ISLNK(item.st_mode)
            or not stat.S_ISDIR(item.st_mode)
            or item.st_uid != 0
            or item.st_mode & 0o022
        ):
            raise P0Unavailable("untrusted_tcb_path_component")


def _source_paths() -> list[Path]:
    return [
        path
        for path in sorted(FIXTURE_DIR.iterdir())
        if path.suffix in {".c", ".in", ".py"}
    ]


def _regular_file_receipt(
    path: Path,
    *,
    required_uid: int | None = None,
    reject_group_other_write: bool = False,
) -> tuple[dict[str, object], bytes]:
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 1_048_576)
            if not chunk:
                break
            chunks.append(chunk)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    before_fingerprint = (
        before.st_dev,
        before.st_ino,
        before.st_mode,
        before.st_uid,
        before.st_gid,
        before.st_size,
        before.st_mtime_ns,
        before.st_ctime_ns,
    )
    after_fingerprint = (
        after.st_dev,
        after.st_ino,
        after.st_mode,
        after.st_uid,
        after.st_gid,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    )
    data = b"".join(chunks)
    if (
        before_fingerprint != after_fingerprint
        or not stat.S_ISREG(after.st_mode)
        or len(data) != after.st_size
        or (required_uid is not None and after.st_uid != required_uid)
        or (reject_group_other_write and after.st_mode & 0o022)
    ):
        raise P0Unavailable(f"source_identity_uncertain:{path.name}")
    return (
        {
            "sha256": hashlib.sha256(data).hexdigest(),
            "device": after.st_dev,
            "inode": after.st_ino,
            "size": after.st_size,
            "mode": stat.S_IMODE(after.st_mode),
            "uid": after.st_uid,
            "gid": after.st_gid,
            "mtime_ns": after.st_mtime_ns,
            "ctime_ns": after.st_ctime_ns,
        },
        data,
    )


def _write_source_snapshot(path: Path, data: bytes) -> None:
    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
        0o400,
    )
    try:
        offset = 0
        while offset < len(data):
            count = os.write(fd, data[offset:])
            if count <= 0:
                raise P0Unavailable("short_source_snapshot_write")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)


def _elf_receipt(path: Path) -> dict[str, object]:
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        item = os.fstat(fd)
        if (
            not stat.S_ISREG(item.st_mode)
            or item.st_uid != 0
            or item.st_mode & 0o022
            or item.st_mode & 0o111 == 0
        ):
            raise P0Unavailable(f"untrusted_fixture_binary:{path.name}")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 1_048_576)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if (
        len(data) < 64
        or data[:4] != b"\x7fELF"
        or data[4] != 2
        or data[5] != 1
        or struct.unpack_from("<H", data, 18)[0] != 62
    ):
        raise P0Unavailable(f"wrong_fixture_elf:{path.name}")
    program_offset = struct.unpack_from("<Q", data, 32)[0]
    program_size = struct.unpack_from("<H", data, 54)[0]
    program_count = struct.unpack_from("<H", data, 56)[0]
    if program_size < 56 or program_offset + program_size * program_count > len(data):
        raise P0Unavailable(f"invalid_fixture_elf:{path.name}")
    program_types = {
        struct.unpack_from("<I", data, program_offset + index * program_size)[0]
        for index in range(program_count)
    }
    if 3 in program_types:
        raise P0Unavailable(f"dynamic_fixture_elf:{path.name}")
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "device": item.st_dev,
        "inode": item.st_ino,
        "size": item.st_size,
        "mode": stat.S_IMODE(item.st_mode),
        "elf_class": 64,
        "elf_machine": "x86_64",
        "pt_interp_absent": True,
    }


def _read_verified_build_receipt(build_dir: Path) -> VerifiedBuild:
    _require_root_owned_components(build_dir, include_final=True)
    receipt_path = build_dir / BUILD_RECEIPT_NAME
    fd = os.open(receipt_path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        item = os.fstat(fd)
        if not stat.S_ISREG(item.st_mode) or item.st_uid != 0 or item.st_mode & 0o022:
            raise P0Unavailable("untrusted_build_receipt")
        payload = b""
        while len(payload) <= 1_048_576:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            payload += chunk
        if len(payload) > 1_048_576:
            raise P0Unavailable("oversized_build_receipt")
    finally:
        os.close(fd)
    try:
        receipt = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise P0Unavailable("invalid_build_receipt") from exc
    binaries_receipt = receipt.get("binaries") if isinstance(receipt, dict) else None
    source_records = receipt.get("source_records") if isinstance(receipt, dict) else None
    snapshot_records = (
        receipt.get("source_snapshot_records") if isinstance(receipt, dict) else None
    )
    if (
        not isinstance(receipt, dict)
        or not isinstance(binaries_receipt, dict)
        or not isinstance(source_records, dict)
        or not isinstance(snapshot_records, dict)
        or receipt.get("schema") != "fixture.invalid/isolated-p0-build-receipt-v1"
        or set(binaries_receipt) != set(NATIVE_TARGETS)
        or set(source_records) != {path.name for path in _source_paths()}
        or set(snapshot_records) != set(source_records)
    ):
        raise P0Unavailable("build_receipt_scope_mismatch")
    current_source_records = {
        path.name: _regular_file_receipt(path)[0] for path in _source_paths()
    }
    if current_source_records != source_records or receipt.get("source_sha256") != {
        name: record["sha256"] for name, record in current_source_records.items()
    }:
        raise P0Unavailable("build_receipt_source_mismatch")
    verified_snapshots: dict[str, bytes] = {}
    for name, expected in snapshot_records.items():
        actual, snapshot_bytes = _regular_file_receipt(
            build_dir / f"source-{name}",
            required_uid=0,
            reject_group_other_write=True,
        )
        if actual != expected:
            raise P0Unavailable(f"build_receipt_snapshot_mismatch:{name}")
        verified_snapshots[name] = snapshot_bytes
    verified: dict[str, Path] = {}
    for name in NATIVE_TARGETS:
        path = build_dir / name
        actual = _elf_receipt(path)
        if actual != binaries_receipt.get(name):
            raise P0Unavailable(f"build_receipt_binary_mismatch:{name}")
        verified[name] = path
    return VerifiedBuild(
        binaries=verified,
        source_snapshots=verified_snapshots,
    )


def _build_receipt_sha256(build_dir: Path) -> str:
    fd = os.open(
        build_dir / BUILD_RECEIPT_NAME,
        os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
    )
    try:
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
    finally:
        os.close(fd)
    return digest.hexdigest()


def build_native(build_dir: Path, *, compiler: str = "/usr/bin/cc") -> dict[str, object]:
    exact_p0_platform()
    if os.geteuid() != 0:
        raise P0Unavailable("root_fixture_build_required")
    if compiler != "/usr/bin/cc":
        raise P0Unavailable("fixed_compiler_path_required")
    _require_root_owned_components(build_dir, include_final=False)
    compiler_path = Path(compiler).resolve(strict=True)
    _require_root_owned_components(compiler_path, include_final=False)
    compiler_stat = os.lstat(compiler_path)
    if (
        not stat.S_ISREG(compiler_stat.st_mode)
        or compiler_stat.st_uid != 0
        or compiler_stat.st_mode & 0o022
    ):
        raise P0Unavailable("untrusted_fixture_compiler")
    build_dir.mkdir(mode=0o755, parents=True, exist_ok=False)
    _require_root_owned_components(build_dir, include_final=True)
    source_records: dict[str, dict[str, object]] = {}
    source_snapshots: dict[str, Path] = {}
    source_snapshot_records: dict[str, dict[str, object]] = {}
    for source in _source_paths():
        record, data = _regular_file_receipt(source)
        snapshot = build_dir / f"source-{source.name}"
        _write_source_snapshot(snapshot, data)
        source_records[source.name] = record
        source_snapshots[source.name] = snapshot
        source_snapshot_records[source.name] = _regular_file_receipt(
            snapshot, required_uid=0, reject_group_other_write=True
        )[0]
    outputs: dict[str, dict[str, object]] = {}
    for output_name, source_names in NATIVE_TARGETS.items():
        output = build_dir / output_name
        command = [
            os.fspath(compiler_path),
            "-std=c17",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-static",
            "-o",
            os.fspath(output),
            *(os.fspath(source_snapshots[name]) for name in source_names),
        ]
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            cwd="/",
            env={
                "LANG": "C",
                "LC_ALL": "C",
                "PATH": "/usr/bin:/bin",
                "HOME": "/nonexistent",
                "TMPDIR": "/tmp",
            },
        )
        if completed.returncode != 0:
            raise P0Unavailable(f"static_build_failed:{output_name}")
        os.chmod(output, 0o555)
        outputs[output_name] = _elf_receipt(output)
    post_compile_source_records = {
        path.name: _regular_file_receipt(path)[0] for path in _source_paths()
    }
    if post_compile_source_records != source_records:
        raise P0Unavailable("source_changed_during_fixture_build")
    receipt: dict[str, object] = {
        "schema": "fixture.invalid/isolated-p0-build-receipt-v1",
        "platform": dataclasses.asdict(exact_p0_platform()),
        "compiler": {
            "requested_path": compiler,
            "resolved_path": os.fspath(compiler_path),
            "sha256": hashlib.sha256(compiler_path.read_bytes()).hexdigest(),
            "device": compiler_stat.st_dev,
            "inode": compiler_stat.st_ino,
        },
        "source_sha256": {
            name: record["sha256"] for name, record in source_records.items()
        },
        "source_records": source_records,
        "source_snapshot_records": source_snapshot_records,
        "binaries": outputs,
    }
    receipt_bytes = json.dumps(
        receipt, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    receipt_fd = os.open(
        build_dir / BUILD_RECEIPT_NAME,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
        0o444,
    )
    try:
        if os.write(receipt_fd, receipt_bytes) != len(receipt_bytes):
            raise P0Unavailable("short_build_receipt_write")
        os.fsync(receipt_fd)
    finally:
        os.close(receipt_fd)
    os.chmod(build_dir, 0o555)
    directory_fd = os.open(build_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    _read_verified_build_receipt(build_dir)
    return receipt


def _run_fixed_binary(binary: Path, *arguments: str, pass_fds: tuple[int, ...] = ()):
    return subprocess.run(
        [os.fspath(binary), *arguments],
        check=False,
        capture_output=True,
        text=True,
        timeout=8,
        pass_fds=pass_fds,
    )


def _one_json_object(text: str, label: str) -> dict[str, object]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise P0Unavailable(f"invalid_native_receipt:{label}") from exc
    if not isinstance(value, dict):
        raise P0Unavailable(f"invalid_native_receipt:{label}")
    return value


def run_admission_primitive(build_dir: Path) -> int:
    exact_p0_platform()
    if os.geteuid() != 0:
        raise P0Unavailable("root_fixture_required")
    verified_build = _read_verified_build_receipt(build_dir)
    completed = _run_fixed_binary(
        verified_build.binaries["p0_admission_probe"]
    )
    receipt = _one_json_object(completed.stdout, "admission")
    expected = {
        "probe": "ISO-D01-admission-primitive",
        "status": "PRIMITIVE_PASS",
        "remaining_gap": "host_to_long_lived_owner_delivery_unproven",
    }
    if completed.returncode != 0 or receipt != expected:
        raise P0Unavailable("admission_primitive_oracle_failed")
    print(
        json.dumps(
            {
                "fixture_only": True,
                "overall": "PRIMITIVE_PASS",
                "native_receipt": receipt,
                "build_receipt_sha256": _build_receipt_sha256(build_dir),
                "full_isolated_runner_authorized": False,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    return 0


def _write_cgroup_file(leaf_fd: int, name: str, value: bytes) -> None:
    fd = os.open(name, os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=leaf_fd)
    try:
        if os.write(fd, value) != len(value):
            raise P0Unavailable(f"short_cgroup_write:{name}")
    finally:
        os.close(fd)
    read_fd = os.open(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=leaf_fd)
    try:
        observed = os.read(read_fd, 4096).strip()
    finally:
        os.close(read_fd)
    if observed != value.strip():
        raise P0Unavailable(f"cgroup_readback_mismatch:{name}")


CGROUP_LIMITS = (
    ("memory.max", b"268435456\n"),
    ("memory.swap.max", b"0\n"),
    ("memory.oom.group", b"1\n"),
    ("pids.max", b"64\n"),
    ("cpu.max", b"10000 100000\n"),
)


def _verify_cgroup_limits(leaf_fd: int) -> None:
    for name, expected in CGROUP_LIMITS:
        fd = os.open(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=leaf_fd)
        try:
            observed = os.read(fd, 4096).strip()
        finally:
            os.close(fd)
        if observed != expected.strip():
            raise P0Unavailable(f"cgroup_limit_drift:{name}")


def _verify_delegated_root(delegated_root: Path, root_fd: int) -> None:
    _require_canonical_absolute(delegated_root, "delegated_root")
    if not os.fspath(delegated_root).startswith("/sys/fs/cgroup/"):
        raise P0Unavailable("delegated_root_outside_cgroup2")
    cursor = Path("/")
    for part in delegated_root.parts[1:]:
        cursor /= part
        if stat.S_ISLNK(os.lstat(cursor).st_mode):
            raise P0Unavailable("delegated_root_symlink_component")
    root_stat = os.fstat(root_fd)
    if (
        root_stat.st_uid != os.geteuid()
        or root_stat.st_dev != os.stat("/sys/fs/cgroup").st_dev
    ):
        raise P0Unavailable("delegated_root_identity_mismatch")
    unified = Path("/proc/self/cgroup").read_text(encoding="ascii").splitlines()
    if len(unified) != 1 or not unified[0].startswith("0::/"):
        raise P0Unavailable("caller_not_in_unified_cgroup")
    current = Path("/sys/fs/cgroup") / unified[0][3:].lstrip("/")
    if current != delegated_root:
        raise P0Unavailable("caller_not_in_exact_delegated_root")
    controls = (
        Path("/sys/fs/cgroup/cgroup.controllers")
        .read_text(encoding="ascii")
        .split()
    )
    if not {"cpu", "memory", "pids"}.issubset(controls):
        raise P0Unavailable("required_cgroup_controllers_absent")


def _cleanup_operation_leaf(root_fd: int, leaf_name: str) -> None:
    leaf_fd = os.open(
        leaf_name,
        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
        dir_fd=root_fd,
    )
    try:
        kill_fd = os.open(
            "cgroup.kill",
            os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=leaf_fd,
        )
        try:
            os.write(kill_fd, b"1\n")
        finally:
            os.close(kill_fd)
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            events_fd = os.open(
                "cgroup.events",
                os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
                dir_fd=leaf_fd,
            )
            try:
                events = os.read(events_fd, 4096)
            finally:
                os.close(events_fd)
            if b"populated 0" in events.splitlines():
                break
            time.sleep(0.01)
        else:
            raise P0Unavailable("operation_leaf_remained_populated")
    finally:
        os.close(leaf_fd)
    os.rmdir(leaf_name, dir_fd=root_fd)


def run_clone_barrier_primitives(build_dir: Path, delegated_root: Path) -> int:
    exact_p0_platform()
    if os.geteuid() == 0:
        raise P0Unavailable("dedicated_non_root_service_uid_required")
    verified_build = _read_verified_build_receipt(build_dir)
    root_fd = os.open(
        delegated_root,
        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
    )
    leaf_name = f"fixture-op-{os.getpid()}"
    results: list[dict[str, object]] = []
    leaf_created = False
    failure: tuple[str, int] | None = None
    try:
        _verify_delegated_root(delegated_root, root_fd)
        os.mkdir(leaf_name, mode=0o700, dir_fd=root_fd)
        leaf_created = True
        leaf_fd = os.open(
            leaf_name,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=root_fd,
        )
        try:
            for name, value in CGROUP_LIMITS:
                _write_cgroup_file(leaf_fd, name, value)
            for mode in ("valid", "bad-release", "eof"):
                _verify_cgroup_limits(leaf_fd)
                completed = _run_fixed_binary(
                    verified_build.binaries["p0_clone_barrier_probe"],
                    str(leaf_fd),
                    mode,
                    pass_fds=(leaf_fd,),
                )
                receipt = _one_json_object(completed.stdout, f"clone-{mode}")
                expected = {
                    "probe": "ISO-C01-B01",
                    "mode": mode,
                    "status": "PRIMITIVE_PASS",
                    "payload_marker_seen": mode == "valid",
                }
                results.append(receipt)
                _verify_cgroup_limits(leaf_fd)
                if completed.returncode != 0 or receipt != expected:
                    failure = (mode, completed.returncode or 1)
                    break
        finally:
            os.close(leaf_fd)
    finally:
        cleanup_error: BaseException | None = None
        if leaf_created:
            try:
                _cleanup_operation_leaf(root_fd, leaf_name)
            except BaseException as exc:
                cleanup_error = exc
        os.close(root_fd)
        if cleanup_error is not None:
            raise P0Unavailable("operation_leaf_cleanup_failed") from cleanup_error
    if failure is not None:
        print(
            json.dumps(
                {
                    "fixture_only": True,
                    "overall": "NO_GO",
                    "failed_mode": failure[0],
                    "native_returncode": failure[1],
                    "results": results,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        return failure[1]
    print(
        json.dumps(
            {
                "fixture_only": True,
                "overall": "PRIMITIVE_PASS",
                "results": results,
                "build_receipt_sha256": _build_receipt_sha256(build_dir),
                "full_isolated_runner_authorized": False,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    return 0


def _systemctl(*arguments: str, check: bool = True) -> str:
    completed = subprocess.run(
        ["/usr/bin/systemctl", *arguments],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if check and completed.returncode != 0:
        raise P0Unavailable(f"systemctl_failed:{arguments[0]}")
    return completed.stdout.strip()


def _unit_property(unit: str, name: str) -> str:
    return _systemctl("show", unit, f"--property={name}", "--value")


def _cgroup_pids(control_group: str) -> set[int]:
    path = Path("/sys/fs/cgroup") / control_group.lstrip("/") / "cgroup.procs"
    try:
        return {int(line) for line in path.read_text(encoding="ascii").splitlines()}
    except FileNotFoundError:
        return set()


def _write_unit_exclusive(path: Path, rendered: str) -> None:
    data = rendered.encode("utf-8")
    fd = -1
    created = False
    try:
        fd = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
            0o600,
        )
        created = True
        if os.write(fd, data) != len(data):
            raise P0Unavailable("short_unit_write")
        os.fsync(fd)
        os.close(fd)
        fd = -1
        directory_fd = os.open(
            path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException as exc:
        if fd >= 0:
            os.close(fd)
            fd = -1
        path_may_exist = created
        if created:
            try:
                path.unlink()
                directory_fd = os.open(
                    path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
                )
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
                path_may_exist = False
            except BaseException:
                path_may_exist = True
        raise UnitWriteFailure(
            "fixture_unit_write_failed", path_may_exist=path_may_exist
        ) from exc
    finally:
        if fd >= 0:
            os.close(fd)


def _pidfds_all_exited(pidfds: dict[int, int], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    pending = set(pidfds)
    while pending and time.monotonic() < deadline:
        for pid in tuple(pending):
            poller = select.poll()
            poller.register(pidfds[pid], select.POLLIN)
            events = poller.poll(0)
            if not events:
                continue
            mask = events[0][1]
            if mask & (select.POLLERR | select.POLLNVAL) or not (
                mask & select.POLLIN
            ):
                raise P0Unavailable("pidfd_observation_invalid")
            if mask & select.POLLIN:
                pending.remove(pid)
        if pending:
            time.sleep(0.01)
    return not pending


def _cgroup_empty_or_absent(control_group: str) -> bool:
    path = Path("/sys/fs/cgroup") / control_group.lstrip("/")
    if not path.exists():
        return True
    try:
        procs = (path / "cgroup.procs").read_text(encoding="ascii").strip()
        events = (path / "cgroup.events").read_text(encoding="ascii").splitlines()
    except OSError:
        return False
    return not procs and "populated 0" in events


def run_lifecycle_primitive(build_dir: Path, mode: str) -> int:
    exact_p0_platform()
    if os.geteuid() != 0:
        raise P0Unavailable("root_fixture_required")
    if mode not in {"owner-exit", "owner-stop", "main-deadlock", "capture-stop"}:
        raise ValueError("invalid_lifecycle_mode")
    verified_build = _read_verified_build_receipt(build_dir)
    owner = verified_build.binaries["p0_lifecycle_owner"]
    build_text = os.fspath(build_dir)
    if not re.fullmatch(r"/[A-Za-z0-9._/-]+", build_text):
        raise P0Unavailable("unsafe_fixture_build_path")
    unit = "branespace-isolated-p0-fixture.service"
    unit_path = Path("/run/systemd/system") / unit
    template_bytes = verified_build.source_snapshots[
        "fixture-lifecycle.service.in"
    ]
    if template_bytes != LIFECYCLE_UNIT_TEMPLATE:
        raise P0Unavailable("lifecycle_template_scope_mismatch")
    template = template_bytes.decode("ascii")
    rendered = template.replace("@FIXTURE_BUILD_DIR@", os.fspath(build_dir)).replace(
        "@FIXTURE_MODE@", mode
    )
    started = time.monotonic()
    old_pids: set[int] = set()
    old_pidfds: dict[int, int] = {}
    cleanup_pidfds: dict[int, int] = {}
    old_main = 0
    control_group = ""
    result: dict[str, object] | None = None
    primary_error: BaseException | None = None
    cleanup_errors: list[str] = []
    unit_created = False
    try:
        _write_unit_exclusive(unit_path, rendered)
        unit_created = True
        _systemctl("daemon-reload")
        expected_properties = {
            "Type": "notify",
            "NotifyAccess": "main",
            "User": "61232",
            "Group": "61232",
            "KillMode": "control-group",
            "SendSIGKILL": "yes",
            "Restart": "on-failure",
            "RestartUSec": "100ms",
            "TimeoutStopUSec": "2s",
            "WatchdogUSec": "1s",
            "Delegate": "yes",
            "NoNewPrivileges": "yes",
            "PrivateTmp": "yes",
            "UMask": "0077",
            "FragmentPath": os.fspath(unit_path),
        }
        observed_properties = {
            name: _unit_property(unit, name) for name in expected_properties
        }
        if observed_properties != expected_properties:
            raise P0Unavailable("lifecycle_unit_property_mismatch")
        if _unit_property(unit, "DropInPaths"):
            raise P0Unavailable("lifecycle_dropin_present")
        executable_hooks = (
            "ExecCondition",
            "ExecConditionEx",
            "ExecStartPre",
            "ExecStartPreEx",
            "ExecStartPost",
            "ExecStartPostEx",
            "ExecReload",
            "ExecReloadEx",
            "ExecStop",
            "ExecStopEx",
            "ExecStopPost",
            "ExecStopPostEx",
        )
        if any(_unit_property(unit, name) for name in executable_hooks):
            raise P0Unavailable("lifecycle_extra_exec_present")
        owner_text = os.fspath(owner)
        expected_exec = (
            f"{{ path={owner_text} ; argv[]={owner_text} ; ignore_errors=no ; "
            "start_time=[n/a] ; stop_time=[n/a] ; pid=0 ; code=(null) ; "
            "status=0/0 }"
        )
        expected_exec_ex = (
            f"{{ path={owner_text} ; argv[]={owner_text} ; flags= ; "
            "start_time=[n/a] ; stop_time=[n/a] ; pid=0 ; code=(null) ; "
            "status=0/0 }"
        )
        if (
            _unit_property(unit, "ExecStart") != expected_exec
            or _unit_property(unit, "ExecStartEx") != expected_exec_ex
        ):
            raise P0Unavailable("lifecycle_execstart_mismatch")
        if _unit_property(unit, "Environment") != (
            f"BRANE_P0_LIFECYCLE_MODE={mode}"
        ):
            raise P0Unavailable("lifecycle_environment_mismatch")
        if set(_unit_property(unit, "DelegateControllers").split()) != {
            "cpu",
            "memory",
            "pids",
        }:
            raise P0Unavailable("lifecycle_delegate_controller_mismatch")
        if _unit_property(unit, "WatchdogSignal") not in {"9", "KILL", "SIGKILL"}:
            raise P0Unavailable("lifecycle_watchdog_signal_mismatch")
        _systemctl("reset-failed", unit, check=False)
        _systemctl("start", unit)
        deadline = time.monotonic() + 8.0
        initial_restarts = int(_unit_property(unit, "NRestarts") or "0")
        while time.monotonic() < deadline:
            main_text = _unit_property(unit, "MainPID")
            control_group = _unit_property(unit, "ControlGroup")
            if main_text and int(main_text) > 0 and control_group:
                old_main = int(main_text)
                old_pids = _cgroup_pids(control_group)
                if old_main in old_pids:
                    break
            time.sleep(0.02)
        if not old_pids:
            raise P0Unavailable("initial_lifecycle_census_unavailable")
        if len(old_pids) < 4:
            raise P0Unavailable("incomplete_fixed_tree_census")
        for pid in old_pids:
            try:
                old_pidfds[pid] = os.pidfd_open(pid, 0)
            except OSError as exc:
                raise P0Unavailable("fixed_tree_pidfd_unavailable") from exc
        while time.monotonic() < deadline:
            restarts = int(_unit_property(unit, "NRestarts") or "0")
            new_main = int(_unit_property(unit, "MainPID") or "0")
            if restarts > initial_restarts and new_main not in {0, old_main}:
                break
            time.sleep(0.02)
        else:
            raise P0Unavailable("watchdog_or_restart_deadline_exceeded")
        if not _pidfds_all_exited(old_pidfds, 0.5):
            raise P0Unavailable("old_service_tree_residue")
        result = {
            "fixture_only": True,
            "probe": "ISO-L01-lifecycle-primitive",
            "mode": mode,
            "status": "PRIMITIVE_PASS",
            "old_process_count": len(old_pids),
            "restart_observed": True,
            "build_receipt_sha256": _build_receipt_sha256(build_dir),
            "elapsed_seconds": round(time.monotonic() - started, 6),
            "full_isolated_runner_authorized": False,
        }
    except BaseException as exc:
        if isinstance(exc, UnitWriteFailure) and exc.path_may_exist:
            unit_created = True
        primary_error = exc
    finally:
        if not unit_created:
            for pidfd in old_pidfds.values():
                os.close(pidfd)
            if primary_error is not None:
                raise primary_error
            raise P0Unavailable("fixture_unit_creation_failed")
        try:
            if not control_group:
                control_group = _unit_property(unit, "ControlGroup")
            if not control_group:
                cleanup_errors.append("final_cgroup_identity_absent")
            else:
                for pid in _cgroup_pids(control_group):
                    if pid not in old_pidfds:
                        cleanup_pidfds[pid] = os.pidfd_open(pid, 0)
        except BaseException:
            cleanup_errors.append("final_cgroup_census_failed")
        try:
            _systemctl("stop", unit)
        except BaseException:
            cleanup_errors.append("systemctl_stop_failed")
            try:
                _systemctl("kill", "--kill-whom=all", "--signal=SIGKILL", unit)
                _systemctl("stop", unit, check=False)
            except BaseException:
                cleanup_errors.append("systemctl_kill_fallback_failed")
        all_pidfds = {**old_pidfds, **cleanup_pidfds}
        try:
            if not _pidfds_all_exited(all_pidfds, 3.0):
                cleanup_errors.append("service_pidfd_residue")
        except BaseException:
            cleanup_errors.append("service_pidfd_observation_failed")
        try:
            if not control_group or not _cgroup_empty_or_absent(control_group):
                cleanup_errors.append("service_cgroup_residue")
        except BaseException:
            cleanup_errors.append("service_cgroup_observation_failed")
        try:
            _systemctl("reset-failed", unit)
        except BaseException:
            cleanup_errors.append("reset_failed_cleanup_failed")
        try:
            unit_path.unlink(missing_ok=True)
        except BaseException:
            cleanup_errors.append("unit_unlink_failed")
        try:
            _systemctl("daemon-reload")
        except BaseException:
            cleanup_errors.append("daemon_reload_failed")
        try:
            if _unit_property(unit, "LoadState") != "not-found" or _unit_property(
                unit, "FragmentPath"
            ):
                cleanup_errors.append("unit_removal_readback_failed")
        except BaseException:
            cleanup_errors.append("unit_removal_observation_failed")
        for pidfd in {*old_pidfds.values(), *cleanup_pidfds.values()}:
            try:
                os.close(pidfd)
            except OSError:
                cleanup_errors.append("pidfd_close_failed")
    if cleanup_errors:
        raise P0Unavailable("lifecycle_cleanup_uncertain:" + ",".join(cleanup_errors))
    if primary_error is not None:
        raise primary_error
    if result is None:
        raise P0Unavailable("lifecycle_result_absent")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


def unavailable_evidence() -> dict[str, object]:
    try:
        platform_receipt: dict[str, object] | None = dataclasses.asdict(
            exact_p0_platform()
        )
        reason = "root_and_delegated_fixtures_not_executed"
    except (OSError, P0Unavailable) as exc:
        platform_receipt = None
        reason = str(exc)
    probes = {
        "ISO-P01": {
            "status": "FAIL" if platform_receipt is None else "NOT_RUN",
            "platform_preflight": (
                "FAIL" if platform_receipt is None else "PRIMITIVE_PASS"
            ),
            "remaining_gap": "complete_F0_manifest_and_TCB_matrix_unproven",
        },
        "ISO-D01": {
            "status": "NOT_RUN",
            "scope": "anonymous-admission-primitive-only",
        },
        "ISO-C01": {"status": "NOT_RUN", "scope": "clone3-placement-primitive"},
        "ISO-B01": {"status": "NOT_RUN", "scope": "pre-exec-barrier-primitive"},
        "ISO-L01": {"status": "NOT_RUN", "scope": "watchdog-cleanup-proof"},
    }
    return {
        "fixture_only": True,
        "overall": "NO_GO",
        "reason": reason,
        "platform": platform_receipt,
        "source_sha256": source_digests(),
        "probes": probes,
        "full_isolated_runner_authorized": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("status")
    build_parser = subparsers.add_parser("build")
    build_parser.add_argument("--build-dir", type=Path, required=True)
    admission_parser = subparsers.add_parser("run-admission")
    admission_parser.add_argument("--build-dir", type=Path, required=True)
    clone_parser = subparsers.add_parser("run-clone-barrier")
    clone_parser.add_argument("--build-dir", type=Path, required=True)
    clone_parser.add_argument("--delegated-root", type=Path, required=True)
    lifecycle_parser = subparsers.add_parser("run-lifecycle")
    lifecycle_parser.add_argument("--build-dir", type=Path, required=True)
    lifecycle_parser.add_argument(
        "--mode",
        choices=("owner-exit", "owner-stop", "main-deadlock", "capture-stop"),
        required=True,
    )
    arguments = parser.parse_args()
    try:
        if arguments.command in {None, "status"}:
            print(
                json.dumps(
                    unavailable_evidence(), sort_keys=True, separators=(",", ":")
                )
            )
            return 2
        if arguments.command == "build":
            receipt = build_native(arguments.build_dir)
            print(
                json.dumps(
                    {
                        "fixture_only": True,
                        "status": "BUILD_ONLY",
                        "build_receipt": receipt,
                        "full_isolated_runner_authorized": False,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                )
            )
            return 0
        if arguments.command == "run-admission":
            return run_admission_primitive(arguments.build_dir)
        if arguments.command == "run-clone-barrier":
            return run_clone_barrier_primitives(
                arguments.build_dir, arguments.delegated_root
            )
        if arguments.command == "run-lifecycle":
            return run_lifecycle_primitive(arguments.build_dir, arguments.mode)
        raise AssertionError(arguments.command)
    except (OSError, P0Unavailable, subprocess.TimeoutExpired) as exc:
        print(
            json.dumps(
                {
                    "fixture_only": True,
                    "overall": "NO_GO",
                    "reason": str(exc),
                    "full_isolated_runner_authorized": False,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
