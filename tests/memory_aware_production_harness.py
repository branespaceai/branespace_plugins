from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TIMEOUT_MULTIPLIER_ENV = "BRANESPACE_AGENTIC_ENGINE_TEST_TIMEOUT_MULTIPLIER"
PROBE_TIMEOUT_SECONDS = 300
WORKER_BATCH_TIMEOUT_SECONDS = 285
RESTART_TIMEOUT_SECONDS = 60
PROCESS_CLEANUP_TIMEOUT_SECONDS = 5.0


class MemoryAwareProductionHarnessError(AssertionError):
    """Raised when the external Memory-aware production harness is invalid."""


@dataclass(frozen=True, slots=True)
class MemoryAwareProductionTimeouts:
    multiplier: int
    probe_seconds: int
    worker_batch_seconds: int
    restart_seconds: int


def load_memory_aware_production_timeouts(
    environ: Mapping[str, str] | None = None,
) -> MemoryAwareProductionTimeouts:
    source = os.environ if environ is None else environ
    raw_multiplier = source.get(TIMEOUT_MULTIPLIER_ENV)
    if raw_multiplier is None or raw_multiplier == "1":
        multiplier = 1
    elif raw_multiplier == "5":
        multiplier = 5
    else:
        raise MemoryAwareProductionHarnessError(
            f"{TIMEOUT_MULTIPLIER_ENV} must be absent, '1', or '5'."
        )
    return MemoryAwareProductionTimeouts(
        multiplier=multiplier,
        probe_seconds=PROBE_TIMEOUT_SECONDS * multiplier,
        worker_batch_seconds=WORKER_BATCH_TIMEOUT_SECONDS * multiplier,
        restart_seconds=RESTART_TIMEOUT_SECONDS * multiplier,
    )


def run_memory_aware_worker_batch(
    *,
    case_names: Sequence[str],
    command: Sequence[str],
    cwd: Path,
    environ: Mapping[str, str],
    case_environment_name: str,
    timeout_seconds: int,
    _process_factory: Callable[..., subprocess.Popen[str]] = subprocess.Popen,
    _monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, dict[str, Any]]:
    deadline = _monotonic() + timeout_seconds
    processes: dict[str, subprocess.Popen[str]] = {}
    try:
        for case_name in case_names:
            worker_environ = dict(environ)
            worker_environ[case_environment_name] = case_name
            processes[case_name] = _process_factory(
                list(command),
                cwd=cwd,
                env=worker_environ,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        return _collect_worker_results(
            processes,
            deadline=deadline,
            timeout_seconds=timeout_seconds,
            monotonic=_monotonic,
        )
    finally:
        _terminate_and_reap_processes(tuple(processes.values()))


def run_isolated_process_group(
    command: Sequence[str],
    *,
    cwd: Path,
    environ: Mapping[str, str],
    timeout_seconds: int,
    _process_factory: Callable[..., subprocess.Popen[str]] = subprocess.Popen,
) -> subprocess.CompletedProcess[str]:
    process = _process_factory(
        list(command),
        cwd=cwd,
        env=dict(environ),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout_seconds)
    except BaseException:
        _terminate_and_reap_process_group(process)
        raise
    if process.returncode != 0:
        _terminate_and_reap_process_group(process)
    return subprocess.CompletedProcess(
        args=process.args,
        returncode=process.returncode,
        stdout=stdout,
        stderr=stderr,
    )


def _collect_worker_results(
    processes: dict[str, subprocess.Popen[str]],
    *,
    deadline: float,
    timeout_seconds: int,
    monotonic: Callable[[], float],
) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for case_name in tuple(processes):
        process = processes[case_name]
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise MemoryAwareProductionHarnessError(
                "production Memory-aware "
                f"{case_name} worker exceeded the shared {timeout_seconds}-second "
                "batch timeout"
            )
        try:
            stdout, stderr = process.communicate(timeout=remaining)
        except subprocess.TimeoutExpired as exc:
            raise MemoryAwareProductionHarnessError(
                "production Memory-aware "
                f"{case_name} worker exceeded the shared {timeout_seconds}-second "
                "batch timeout"
            ) from exc
        del processes[case_name]
        if process.returncode != 0:
            raise MemoryAwareProductionHarnessError(
                f"production Memory-aware {case_name} worker failed: {stderr!r}"
            )
        try:
            value = json.loads(stdout)
        except (TypeError, json.JSONDecodeError) as exc:
            raise MemoryAwareProductionHarnessError(
                f"production Memory-aware {case_name} worker result is invalid"
            ) from exc
        if not isinstance(value, dict):
            raise MemoryAwareProductionHarnessError(
                f"production Memory-aware {case_name} worker result is invalid"
            )
        results[case_name] = value
    return results


def _terminate_and_reap_processes(
    processes: Sequence[subprocess.Popen[str]],
) -> None:
    pending = tuple(processes)
    for process in pending:
        if process.poll() is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass

    reap_deadline = time.monotonic() + PROCESS_CLEANUP_TIMEOUT_SECONDS
    stubborn: list[subprocess.Popen[str]] = []
    for process in pending:
        try:
            process.communicate(timeout=max(0.0, reap_deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            stubborn.append(process)

    for process in stubborn:
        if process.poll() is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass

    kill_deadline = time.monotonic() + PROCESS_CLEANUP_TIMEOUT_SECONDS
    for process in stubborn:
        try:
            process.communicate(timeout=max(0.0, kill_deadline - time.monotonic()))
        except subprocess.TimeoutExpired as exc:
            raise MemoryAwareProductionHarnessError(
                "production Memory-aware worker cleanup could not reap a child"
            ) from exc


def _terminate_and_reap_process_group(process: subprocess.Popen[str]) -> None:
    process_group_id = process.pid
    if process.poll() is None:
        _signal_process_group(process_group_id, signal.SIGTERM)
        try:
            process.communicate(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            pass

    # The group leader may already be reaped while one of its descendants remains.
    _signal_process_group(process_group_id, signal.SIGKILL)
    if process.poll() is None:
        try:
            process.communicate(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise MemoryAwareProductionHarnessError(
                "production Memory-aware probe process group could not be reaped"
            ) from exc


def _signal_process_group(process_group_id: int, signal_number: int) -> None:
    try:
        os.killpg(process_group_id, signal_number)
    except ProcessLookupError:
        pass
