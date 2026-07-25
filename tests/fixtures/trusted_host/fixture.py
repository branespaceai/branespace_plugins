"""Fixture-only trusted-host ordinary-user execution subject.

Nothing in this file is an installable provider or public contract.  It is
loaded directly by the repository tests and executes only after the exact
Debian disposable-VM preflight succeeds.
"""

from __future__ import annotations

import dataclasses
import fcntl
import hashlib
import json
import os
import platform
import re
import selectors
import signal
import sqlite3
import stat
import subprocess
import threading
import time
import uuid
from contextlib import closing
from pathlib import Path

SENTINEL_PATH = Path("/etc/branespace-fixture-disposable")
SENTINEL_CONTENT = b"BRANESPACE DISPOSABLE CONFORMANCE VM\n"
MAX_ARGV = 128
MAX_ARG_BYTES = 65_536
DEFAULT_DEADLINE_SECONDS = 30.0
DEFAULT_STREAM_LIMIT = 1_048_576
DEFAULT_RESPONSE_LIMIT = 3_145_728
TERMINATION_OBSERVATION_SECONDS = 2.0
FIXED_ENV_KEYS = ("LANG", "LC_ALL", "HOME", "TMPDIR", "PWD")


class FixtureUnavailable(RuntimeError):
    pass


class AdmissionDenied(RuntimeError):
    pass


def _parse_os_release(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if value.startswith(('"', "'")) and value.endswith(value[0]):
            value = value[1:-1]
        values[key] = value
    return values


@dataclasses.dataclass(frozen=True)
class PlatformReceipt:
    system: str
    machine: str
    debian_version: str
    os_id: str
    os_version_id: str
    effective_uid: int
    sentinel_device: int
    sentinel_inode: int


def exact_platform_preflight() -> PlatformReceipt:
    system = platform.system()
    machine = platform.machine()
    if system != "Linux" or machine != "x86_64":
        raise FixtureUnavailable(
            f"unsupported_platform:{system.lower()}:{machine.lower()}"
        )
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        raise FixtureUnavailable("bare_disposable_vm_required")
    debian_version = Path("/etc/debian_version").read_text(encoding="utf-8").strip()
    release = _parse_os_release(Path("/etc/os-release").read_text(encoding="utf-8"))
    if (
        debian_version != "13.6"
        or release.get("ID") != "debian"
        or release.get("VERSION_ID") != "13"
    ):
        raise FixtureUnavailable("unsupported_debian_release")
    if os.geteuid() == 0:
        raise FixtureUnavailable("ordinary_user_required")
    sentinel_stat = os.lstat(SENTINEL_PATH)
    if (
        not stat.S_ISREG(sentinel_stat.st_mode)
        or sentinel_stat.st_uid != 0
        or sentinel_stat.st_mode & 0o022
        or SENTINEL_PATH.read_bytes() != SENTINEL_CONTENT
    ):
        raise FixtureUnavailable("invalid_disposable_vm_sentinel")
    return PlatformReceipt(
        system=system,
        machine=machine,
        debian_version=debian_version,
        os_id=release["ID"],
        os_version_id=release["VERSION_ID"],
        effective_uid=os.geteuid(),
        sentinel_device=sentinel_stat.st_dev,
        sentinel_inode=sentinel_stat.st_ino,
    )


def canonical_path(path: str, *, allow_root: bool) -> bool:
    if not path.startswith("/") or "\x00" in path:
        return False
    if path == "/":
        return allow_root
    if path.endswith("/") or "//" in path:
        return False
    return all(part not in {"", ".", ".."} for part in path[1:].split("/"))


@dataclasses.dataclass(frozen=True)
class ExecutionPlan:
    executable: str
    argv: tuple[str, ...]
    cwd: str
    origin: str
    provider: str = "fixture.invalid/trusted-host-provider-a"
    resource: str = "fixture.invalid/ordinary-user-resource"
    authority_scope: str = "fixture.invalid/supervised-once"
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS
    stdout_limit: int = DEFAULT_STREAM_LIMIT
    stderr_limit: int = DEFAULT_STREAM_LIMIT
    response_limit: int = DEFAULT_RESPONSE_LIMIT

    def validate(self) -> None:
        if self.origin not in {"local.cli", "local.http"}:
            raise ValueError("invalid_origin")
        if not canonical_path(self.executable, allow_root=False):
            raise ValueError("invalid_executable")
        if not canonical_path(self.cwd, allow_root=True):
            raise ValueError("invalid_cwd")
        if not (0.0 < self.deadline_seconds <= DEFAULT_DEADLINE_SECONDS):
            raise ValueError("invalid_deadline")
        if (
            not 0 < self.stdout_limit <= DEFAULT_STREAM_LIMIT
            or not 0 < self.stderr_limit <= DEFAULT_STREAM_LIMIT
            or not 0 < self.response_limit <= DEFAULT_RESPONSE_LIMIT
        ):
            raise ValueError("invalid_output_bounds")
        entries = (self.executable, *self.argv)
        if len(entries) > MAX_ARGV:
            raise ValueError("argv_count_exceeded")
        total = 0
        for entry in entries:
            if "\x00" in entry:
                raise ValueError("argv_contains_nul")
            total += len(entry.encode("utf-8")) + 1
        if total > MAX_ARG_BYTES:
            raise ValueError("argv_bytes_exceeded")

    def canonical_bytes(self) -> bytes:
        self.validate()
        return json.dumps(
            dataclasses.asdict(self),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

    def digest(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()


@dataclasses.dataclass(frozen=True)
class FixtureBinding:
    """Synthetic host-owned binding; never accepted from execution metadata."""

    provider: str
    resource: str
    contract: str
    policy: str
    authority_scope: str
    authority_kind: str
    runtime_artifact_path: str
    runtime_artifact_sha256: str
    runtime_artifact_device: int
    runtime_artifact_inode: int

    def validate(self, plan: ExecutionPlan) -> None:
        if self.authority_kind not in {"supervised_once", "bounded_delegation"}:
            raise AdmissionDenied("unknown_authority_kind")
        if (
            plan.provider != self.provider
            or plan.resource != self.resource
            or plan.authority_scope != self.authority_scope
        ):
            raise AdmissionDenied("host_binding_mismatch")
        if (
            not canonical_path(self.runtime_artifact_path, allow_root=False)
            or not re.fullmatch(r"[0-9a-f]{64}", self.runtime_artifact_sha256)
            or self.runtime_artifact_device < 0
            or self.runtime_artifact_inode <= 0
        ):
            raise AdmissionDenied("invalid_runtime_artifact_binding")

    def canonical_bytes(self) -> bytes:
        return json.dumps(
            dataclasses.asdict(self), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")

    def digest(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()


class SupervisedOnceAdmission:
    """In-memory fixture stand-in for one exact host approval."""

    def __init__(
        self,
        *,
        plan_digest: str,
        origin: str,
        expires_at_ns: int,
        binding: FixtureBinding,
    ):
        if binding.authority_kind != "supervised_once":
            raise ValueError("supervised_binding_required")
        self.plan_digest = plan_digest
        self.origin = origin
        self.expires_at_ns = expires_at_ns
        self.binding_digest = binding.digest()
        self.authority_kind = binding.authority_kind
        self._consumed = False
        self._lock = threading.Lock()

    def consume(
        self,
        plan: ExecutionPlan,
        binding: FixtureBinding,
        *,
        now_ns: int | None = None,
    ) -> None:
        current = time.time_ns() if now_ns is None else now_ns
        with self._lock:
            if self._consumed:
                raise AdmissionDenied("approval_already_consumed")
            if current >= self.expires_at_ns:
                raise AdmissionDenied("approval_expired")
            if (
                self.origin != plan.origin
                or self.plan_digest != plan.digest()
                or self.binding_digest != binding.digest()
            ):
                raise AdmissionDenied("approval_scope_mismatch")
            self._consumed = True


class BoundedDelegationAdmission:
    """Finite fixture Run/session delegation held and evaluated by the host."""

    def __init__(
        self,
        *,
        subject: str,
        plan: ExecutionPlan,
        binding: FixtureBinding,
        expires_at_ns: int,
        operation_limit: int,
    ):
        if (
            not subject
            or operation_limit <= 0
            or binding.authority_kind != "bounded_delegation"
        ):
            raise ValueError("invalid_delegation")
        self.subject = subject
        self.expires_at_ns = expires_at_ns
        self.operation_limit = operation_limit
        self.remaining = operation_limit
        self.revoked = False
        self.subject_active = True
        self._plan = dataclasses.asdict(plan)
        self._plan_digest = plan.digest()
        self._binding = dataclasses.asdict(binding)
        self._binding_digest = binding.digest()
        self._origin = plan.origin
        self._provider = plan.provider
        self._resource = plan.resource
        self._lock = threading.Lock()

    def complete_scope_json(self) -> str:
        return json.dumps(
            {
                "subject": self.subject,
                "origin": self._origin,
                "provider": self._provider,
                "resource": self._resource,
                "binding": self._binding,
                "execution_plan": self._plan,
                "plan_sha256": self._plan_digest,
                "expires_at_ns": self.expires_at_ns,
                "operation_limit": self.operation_limit,
                "reservation_refund": False,
            },
            sort_keys=True,
            separators=(",", ":"),
        )

    def revoke(self) -> None:
        with self._lock:
            self.revoked = True

    def terminalize_subject(self) -> None:
        with self._lock:
            self.subject_active = False

    def consume(
        self,
        plan: ExecutionPlan,
        binding: FixtureBinding,
        *,
        now_ns: int | None = None,
    ) -> None:
        current = time.time_ns() if now_ns is None else now_ns
        with self._lock:
            if self.revoked:
                raise AdmissionDenied("delegation_revoked")
            if not self.subject_active:
                raise AdmissionDenied("delegation_subject_terminal")
            if current >= self.expires_at_ns:
                raise AdmissionDenied("delegation_expired")
            if self.remaining <= 0:
                raise AdmissionDenied("delegation_exhausted")
            if (
                plan.origin != self._origin
                or plan.provider != self._provider
                or plan.resource != self._resource
                or plan.digest() != self._plan_digest
                or binding.digest() != self._binding_digest
            ):
                raise AdmissionDenied("delegation_scope_mismatch")
            # Reservation is never refunded after this point, including when
            # later dispatch or terminal acknowledgement is uncertain.
            self.remaining -= 1


class FixtureEvidenceLedger:
    """Private SQLite intent/terminal evidence with no payload or output bytes."""

    def __init__(self, database_path: Path):
        self._database_path = database_path
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS fixture_execution_evidence (
                    operation_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL CHECK (state IN ('intent', 'terminal')),
                    origin TEXT NOT NULL,
                    plan_sha256 TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    contract TEXT NOT NULL,
                    policy TEXT NOT NULL,
                    runtime_artifact_sha256 TEXT NOT NULL,
                    authority_scope TEXT NOT NULL,
                    authority_kind TEXT NOT NULL,
                    containment TEXT NOT NULL CHECK (containment = 'none'),
                    cleanup_guarantee INTEGER NOT NULL CHECK (cleanup_guarantee = 0),
                    outcome TEXT CHECK (
                        outcome IS NULL OR outcome IN (
                            'completed', 'provider_rejected',
                            'output_limit_exceeded', 'response_limit_exceeded',
                            'cancelled', 'deadline_exceeded', 'outcome_unknown'
                        )
                    ),
                    exit_code INTEGER,
                    stdout_observed_bytes INTEGER CHECK (
                        stdout_observed_bytes IS NULL OR stdout_observed_bytes >= 0
                    ),
                    stderr_observed_bytes INTEGER CHECK (
                        stderr_observed_bytes IS NULL OR stderr_observed_bytes >= 0
                    ),
                    stdout_complete INTEGER CHECK (stdout_complete IN (0, 1)),
                    stderr_complete INTEGER CHECK (stderr_complete IN (0, 1)),
                    intent_at_ns INTEGER NOT NULL,
                    terminal_at_ns INTEGER
                ) STRICT
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, isolation_level=None)
        connection.execute("PRAGMA busy_timeout = 1000")
        return connection

    def record_intent(
        self,
        plan: ExecutionPlan,
        binding: FixtureBinding,
        runtime_artifact_sha256: str,
    ) -> str:
        operation_id = f"fixture-op-{uuid.uuid4()}"
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO fixture_execution_evidence (
                    operation_id, state, origin, plan_sha256, provider, resource,
                    contract, policy, runtime_artifact_sha256, authority_scope,
                    authority_kind, containment, cleanup_guarantee, intent_at_ns
                ) VALUES (?, 'intent', ?, ?, ?, ?, ?, ?, ?, ?, ?, 'none', 0, ?)
                """,
                (
                    operation_id,
                    plan.origin,
                    plan.digest(),
                    binding.provider,
                    binding.resource,
                    binding.contract,
                    binding.policy,
                    runtime_artifact_sha256,
                    binding.authority_scope,
                    binding.authority_kind,
                    time.time_ns(),
                ),
            )
            connection.commit()
        return operation_id

    def record_terminal(
        self,
        operation_id: str,
        *,
        outcome: str,
        exit_code: int | None,
        stdout_observed_bytes: int,
        stderr_observed_bytes: int,
        stdout_complete: bool,
        stderr_complete: bool,
    ) -> None:
        allowed_outcomes = {
            "completed",
            "provider_rejected",
            "output_limit_exceeded",
            "response_limit_exceeded",
            "cancelled",
            "deadline_exceeded",
            "outcome_unknown",
        }
        if (
            outcome not in allowed_outcomes
            or stdout_observed_bytes < 0
            or stderr_observed_bytes < 0
        ):
            raise ValueError("invalid_terminal_evidence")
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE fixture_execution_evidence
                SET state = 'terminal', outcome = ?, exit_code = ?,
                    stdout_observed_bytes = ?, stderr_observed_bytes = ?,
                    stdout_complete = ?, stderr_complete = ?, terminal_at_ns = ?
                WHERE operation_id = ? AND state = 'intent'
                """,
                (
                    outcome,
                    exit_code,
                    stdout_observed_bytes,
                    stderr_observed_bytes,
                    int(stdout_complete),
                    int(stderr_complete),
                    time.time_ns(),
                    operation_id,
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                raise RuntimeError("terminal_identity_or_state_mismatch")
            connection.commit()

    def read(self, operation_id: str) -> dict[str, object]:
        with closing(self._connect()) as connection, connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                "SELECT * FROM fixture_execution_evidence WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
        if row is None:
            raise KeyError(operation_id)
        return dict(row)


@dataclasses.dataclass(frozen=True)
class FixtureExecutionResult:
    outcome: str
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    stdout_complete: bool
    stderr_complete: bool
    direct_child_signal_attempted: bool
    process_group_signal_attempted: bool
    containment: str
    cleanup_guarantee: bool
    platform: PlatformReceipt
    provenance: dict[str, object]


def _signal_process(
    process: subprocess.Popen[bytes], pidfd: int, sig: signal.Signals
) -> tuple[bool, bool]:
    direct = False
    group = False
    if process.poll() is not None:
        return direct, group
    try:
        signal.pidfd_send_signal(pidfd, sig, None, 0)
        direct = True
    except (ProcessLookupError, OSError):
        pass
    try:
        os.killpg(process.pid, sig)
        group = True
    except OSError:
        pass
    return direct, group


class TrustedHostFixtureHarness:
    def __init__(
        self,
        launcher: Path,
        evidence_ledger: FixtureEvidenceLedger,
        binding: FixtureBinding,
    ):
        if os.fspath(launcher) != binding.runtime_artifact_path:
            raise FixtureUnavailable("runtime_artifact_path_mismatch")
        launcher_lstat = os.lstat(launcher)
        if stat.S_ISLNK(launcher_lstat.st_mode) or not stat.S_ISREG(
            launcher_lstat.st_mode
        ):
            raise FixtureUnavailable("untrusted_fixture_launcher")
        self._launcher = launcher
        self._evidence_ledger = evidence_ledger
        self._binding = binding

    def _sealed_runtime_snapshot(self) -> int:
        source_fd = os.open(self._launcher, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            before = os.fstat(source_fd)
            chunks: list[bytes] = []
            while True:
                chunk = os.read(source_fd, 1_048_576)
                if not chunk:
                    break
                chunks.append(chunk)
            after = os.fstat(source_fd)
        finally:
            os.close(source_fd)
        fingerprint_before = (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        )
        fingerprint_after = (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        )
        data = b"".join(chunks)
        if (
            fingerprint_before != fingerprint_after
            or not stat.S_ISREG(after.st_mode)
            or after.st_dev != self._binding.runtime_artifact_device
            or after.st_ino != self._binding.runtime_artifact_inode
            or hashlib.sha256(data).hexdigest() != self._binding.runtime_artifact_sha256
        ):
            raise FixtureUnavailable("runtime_artifact_binding_drift")
        snapshot_fd = os.memfd_create(
            "brane-trusted-host-fixture-launcher",
            os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING | getattr(os, "MFD_EXEC", 0),
        )
        try:
            offset = 0
            while offset < len(data):
                written = os.write(snapshot_fd, data[offset:])
                if written <= 0:
                    raise FixtureUnavailable("runtime_snapshot_short_write")
                offset += written
            os.fchmod(snapshot_fd, 0o500)
            fcntl.fcntl(
                snapshot_fd,
                fcntl.F_ADD_SEALS,
                fcntl.F_SEAL_WRITE
                | fcntl.F_SEAL_GROW
                | fcntl.F_SEAL_SHRINK
                | fcntl.F_SEAL_SEAL,
            )
            os.lseek(snapshot_fd, 0, os.SEEK_SET)
        except BaseException:
            os.close(snapshot_fd)
            raise
        return snapshot_fd

    def _finish(
        self,
        *,
        operation_id: str,
        plan: ExecutionPlan,
        platform_receipt: PlatformReceipt,
        outcome: str,
        exit_code: int | None,
        stdout: bytes,
        stderr: bytes,
        observed: dict[str, int],
        complete: dict[str, bool],
        direct_signal: bool,
        group_signal: bool,
        status_text: str,
        termination_trigger: str | None,
    ) -> FixtureExecutionResult:
        provenance: dict[str, object] = {
            "fixture_only": True,
            "operation_id": operation_id,
            "origin": plan.origin,
            "provider": self._binding.provider,
            "resource": self._binding.resource,
            "contract": self._binding.contract,
            "policy": self._binding.policy,
            "authority_scope": self._binding.authority_scope,
            "authority_kind": self._binding.authority_kind,
            "runtime_artifact_path": self._binding.runtime_artifact_path,
            "runtime_artifact_sha256": self._binding.runtime_artifact_sha256,
            "runtime_artifact_device": self._binding.runtime_artifact_device,
            "runtime_artifact_inode": self._binding.runtime_artifact_inode,
            "runtime_artifact_execution_mode": "sealed_memfd_or_no_spawn",
            "plan_sha256": plan.digest(),
            "launcher_receipt": status_text.strip()[:4096],
            "containment": "none",
            "dependency_identity": "unverified",
            "entry_bytes_immutable": False,
            "direct_child_identity": "pidfd",
            "termination_trigger": termination_trigger,
            "deadline_seconds": plan.deadline_seconds,
            "stdout_observed_bytes": observed["stdout"],
            "stderr_observed_bytes": observed["stderr"],
            "stdout_retained_bytes": len(stdout),
            "stderr_retained_bytes": len(stderr),
        }
        self._evidence_ledger.record_terminal(
            operation_id,
            outcome=outcome,
            exit_code=exit_code,
            stdout_observed_bytes=observed["stdout"],
            stderr_observed_bytes=observed["stderr"],
            stdout_complete=complete["stdout"],
            stderr_complete=complete["stderr"],
        )
        return FixtureExecutionResult(
            outcome=outcome,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            stdout_complete=complete["stdout"],
            stderr_complete=complete["stderr"],
            direct_child_signal_attempted=direct_signal,
            process_group_signal_attempted=group_signal,
            containment="none",
            cleanup_guarantee=False,
            platform=platform_receipt,
            provenance=provenance,
        )

    def execute(
        self,
        plan: ExecutionPlan,
        admission: SupervisedOnceAdmission | BoundedDelegationAdmission,
        *,
        cancel: threading.Event | None = None,
        pre_exec_replace_with: Path | None = None,
    ) -> FixtureExecutionResult:
        plan.validate()
        platform_receipt = exact_platform_preflight()
        self._binding.validate(plan)
        if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
            raise FixtureUnavailable("pidfd_signal_support_required")
        if cancel is not None and cancel.is_set():
            raise AdmissionDenied("cancelled_before_admission")
        admission.consume(plan, self._binding)
        operation_id = self._evidence_ledger.record_intent(
            plan, self._binding, self._binding.runtime_artifact_sha256
        )
        started_ns = time.monotonic_ns()

        def finish_without_process(outcome: str, trigger: str | None):
            return self._finish(
                operation_id=operation_id,
                plan=plan,
                platform_receipt=platform_receipt,
                outcome=outcome,
                exit_code=None,
                stdout=b"",
                stderr=b"",
                observed={"stdout": 0, "stderr": 0},
                complete={"stdout": True, "stderr": True},
                direct_signal=False,
                group_signal=False,
                status_text="",
                termination_trigger=trigger,
            )

        if cancel is not None and cancel.is_set():
            return finish_without_process("cancelled", "cancelled_after_intent")
        try:
            runtime_snapshot_fd = self._sealed_runtime_snapshot()
        except (OSError, FixtureUnavailable):
            return finish_without_process(
                "provider_rejected", "runtime_artifact_validation_failed"
            )

        status_read, status_write = os.pipe()
        ready_read = ready_write = release_read = release_write = -1
        pass_fds = [status_write, runtime_snapshot_fd]
        if pre_exec_replace_with is not None:
            ready_read, ready_write = os.pipe()
            release_read, release_write = os.pipe()
            pass_fds.extend((ready_write, release_read))
        command = [
            f"/proc/self/fd/{runtime_snapshot_fd}",
            str(status_write),
            str(ready_write),
            str(release_read),
            plan.executable,
            plan.cwd,
            "--",
            *plan.argv,
        ]
        elapsed = (time.monotonic_ns() - started_ns) / 1_000_000_000
        if (cancel is not None and cancel.is_set()) or elapsed >= plan.deadline_seconds:
            os.close(runtime_snapshot_fd)
            os.close(status_read)
            os.close(status_write)
            for fd in (ready_read, ready_write, release_read, release_write):
                if fd >= 0:
                    os.close(fd)
            if cancel is not None and cancel.is_set():
                return finish_without_process("cancelled", "cancelled_before_spawn")
            return finish_without_process("deadline_exceeded", "deadline_before_spawn")
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={"LANG": "C", "LC_ALL": "C"},
                close_fds=True,
                pass_fds=tuple(pass_fds),
                start_new_session=True,
            )
        except OSError:
            os.close(runtime_snapshot_fd)
            os.close(status_read)
            os.close(status_write)
            for fd in (ready_read, ready_write, release_read, release_write):
                if fd >= 0:
                    os.close(fd)
            return finish_without_process("provider_rejected", "spawn_failed")
        os.close(runtime_snapshot_fd)
        os.close(status_write)
        if ready_write >= 0:
            os.close(ready_write)
            os.close(release_read)
        try:
            pidfd = os.pidfd_open(process.pid, 0)
        except OSError:
            group_attempted = False
            try:
                os.killpg(process.pid, signal.SIGKILL)
                group_attempted = True
            except OSError:
                pass
            reap_deadline = time.monotonic() + 0.5
            while process.poll() is None and time.monotonic() < reap_deadline:
                time.sleep(0.01)
            observed_exit = process.poll()
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
            os.close(status_read)
            for fd in (ready_read, release_write):
                if fd >= 0:
                    os.close(fd)
            return self._finish(
                operation_id=operation_id,
                plan=plan,
                platform_receipt=platform_receipt,
                outcome="outcome_unknown",
                exit_code=observed_exit,
                stdout=b"",
                stderr=b"",
                observed={"stdout": 0, "stderr": 0},
                complete={"stdout": False, "stderr": False},
                direct_signal=False,
                group_signal=group_attempted,
                status_text="",
                termination_trigger="pidfd_open_failed",
            )

        outcome = "completed"
        termination_trigger: str | None = None
        direct_signal = False
        group_signal = False
        termination_started: float | None = None
        if ready_read >= 0:
            barrier_deadline = time.monotonic() + plan.deadline_seconds
            barrier_ready = False
            barrier_selector = selectors.DefaultSelector()
            try:
                barrier_selector.register(ready_read, selectors.EVENT_READ)
                while time.monotonic() < barrier_deadline:
                    if cancel is not None and cancel.is_set():
                        outcome = "cancelled"
                        termination_trigger = outcome
                        break
                    if barrier_selector.select(0.02):
                        barrier_ready = os.read(ready_read, 1) == b"R"
                        break
            finally:
                barrier_selector.close()
                os.close(ready_read)
            if barrier_ready and outcome == "completed":
                replacement = pre_exec_replace_with
                assert replacement is not None
                try:
                    replacement_lstat = os.lstat(replacement)
                    if stat.S_ISLNK(replacement_lstat.st_mode) or not stat.S_ISREG(
                        replacement_lstat.st_mode
                    ):
                        raise OSError("invalid fixed replacement object")
                    os.replace(replacement, plan.executable)
                except OSError:
                    outcome = "provider_rejected"
                    termination_trigger = "fixed_replacement_failed"
                if outcome == "completed":
                    try:
                        release_count = os.write(release_write, b"G")
                    except OSError:
                        release_count = 0
                    if release_count != 1:
                        outcome = "outcome_unknown"
                        termination_trigger = "barrier_release_uncertain"
            elif outcome == "completed":
                outcome = "outcome_unknown"
                termination_trigger = "barrier_ready_unobserved"
            try:
                os.close(release_write)
            except OSError:
                outcome = "outcome_unknown"
                termination_trigger = "barrier_close_uncertain"
            if outcome in {"cancelled", "outcome_unknown", "provider_rejected"}:
                attempted = _signal_process(process, pidfd, signal.SIGKILL)
                direct_signal |= attempted[0]
                group_signal |= attempted[1]
                termination_started = time.monotonic()

        assert process.stdout is not None
        assert process.stderr is not None
        selector = selectors.DefaultSelector()
        streams = {
            process.stdout.fileno(): ("stdout", process.stdout, plan.stdout_limit),
            process.stderr.fileno(): ("stderr", process.stderr, plan.stderr_limit),
            status_read: ("status", None, 4096),
        }
        for fd in streams:
            os.set_blocking(fd, False)
            selector.register(fd, selectors.EVENT_READ)
        buffers = {"stdout": bytearray(), "stderr": bytearray(), "status": bytearray()}
        observed = {"stdout": 0, "stderr": 0}
        complete = {"stdout": True, "stderr": True}
        status_overflow = False
        child_exit_seen: float | None = None

        def close_observation_fds() -> None:
            for key in list(selector.get_map().values()):
                fd = int(key.fd)
                selector.unregister(fd)
                name, file_object, _ = streams[fd]
                if file_object is not None:
                    file_object.close()
                    if name in complete:
                        complete[name] = False
                else:
                    os.close(fd)

        while selector.get_map() or process.poll() is None:
            now = time.monotonic()
            elapsed = (time.monotonic_ns() - started_ns) / 1_000_000_000
            cancellation = cancel is not None and cancel.is_set()
            if termination_started is None and (
                cancellation or elapsed >= plan.deadline_seconds
            ):
                outcome = "cancelled" if cancellation else "deadline_exceeded"
                termination_trigger = outcome
                attempted = _signal_process(process, pidfd, signal.SIGTERM)
                direct_signal |= attempted[0]
                group_signal |= attempted[1]
                termination_started = now
            if termination_started is not None:
                if now - termination_started >= 0.1:
                    attempted = _signal_process(process, pidfd, signal.SIGKILL)
                    direct_signal |= attempted[0]
                    group_signal |= attempted[1]
                if now - termination_started >= TERMINATION_OBSERVATION_SECONDS:
                    if process.poll() is None:
                        outcome = "outcome_unknown"
                    close_observation_fds()
                    break

            events = selector.select(0.02) if selector.get_map() else ()
            if not selector.get_map():
                time.sleep(0.02)
            for key, _ in events:
                fd = int(key.fd)
                name, file_object, limit = streams[fd]
                try:
                    chunk = os.read(fd, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    selector.unregister(fd)
                    if file_object is not None:
                        file_object.close()
                    else:
                        os.close(fd)
                    continue
                if name == "status":
                    remaining = max(0, limit - len(buffers[name]))
                    buffers[name].extend(chunk[:remaining])
                    status_overflow |= len(chunk) > remaining
                    continue
                observed[name] += len(chunk)
                stream_remaining = max(0, limit - len(buffers[name]))
                response_remaining = max(
                    0,
                    plan.response_limit
                    - len(buffers["stdout"])
                    - len(buffers["stderr"]),
                )
                retained = min(len(chunk), stream_remaining, response_remaining)
                buffers[name].extend(chunk[:retained])
                if retained < len(chunk):
                    complete[name] = False
                    if termination_started is None:
                        if len(chunk) > stream_remaining:
                            outcome = "output_limit_exceeded"
                        else:
                            outcome = "response_limit_exceeded"
                        termination_trigger = outcome
                        attempted = _signal_process(process, pidfd, signal.SIGTERM)
                        direct_signal |= attempted[0]
                        group_signal |= attempted[1]
                        termination_started = now

            if process.poll() is not None:
                if child_exit_seen is None:
                    child_exit_seen = now
                if now - child_exit_seen >= 0.1:
                    # A detached descendant may retain a pipe. Closing our end is
                    # bounded observation and deliberately not a cleanup claim.
                    close_observation_fds()

        selector.close()
        exit_code = process.poll()
        os.close(pidfd)
        status_text = bytes(buffers["status"]).decode("ascii", "replace")
        status_lines = status_text.splitlines()
        acceptance_pattern = re.compile(
            r"ACCEPTED exe_dev=[0-9]+ exe_ino=[0-9]+ cwd_dev=[0-9]+ "
            r"cwd_ino=[0-9]+ path_revalidated=1 entry_inode_pinned=1 "
            r"entry_bytes_immutable=0 dependencies=unverified"
        )
        accepted = [line for line in status_lines if acceptance_pattern.fullmatch(line)]
        rejected = any(line.startswith("ERROR ") for line in status_lines)
        if rejected:
            outcome = "provider_rejected"
        elif outcome == "completed" and (
            status_overflow or len(accepted) != 1 or len(status_lines) != 1
        ):
            outcome = "outcome_unknown"

        return self._finish(
            operation_id=operation_id,
            plan=plan,
            platform_receipt=platform_receipt,
            outcome=outcome,
            exit_code=exit_code,
            stdout=bytes(buffers["stdout"]),
            stderr=bytes(buffers["stderr"]),
            observed=observed,
            complete=complete,
            direct_signal=direct_signal,
            group_signal=group_signal,
            status_text=status_text,
            termination_trigger=termination_trigger,
        )
