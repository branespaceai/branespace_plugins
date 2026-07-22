#!/usr/bin/env python3
"""Verify private macOS mechanics and historical fixture evidence.

Native tests call the unregistered executor directly.  This developer
entrypoint does not invoke a Core-bound computer resource or make the staged
provider execution-ready.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import unittest
from pathlib import Path


DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"
PIN_PATTERN = re.compile(r"^commit:\s*([0-9a-f]{40})\s*$", re.MULTILINE)
EXPECTED_NATIVE_TEST_METHODS = frozenset(
    (
        "test_absolute_launch_has_no_path_or_enoexec_fallback_and_native_shebang_works",
        "test_cap_plus_one_actively_stops_a_still_live_process",
        "test_concurrent_binary_stdout_and_stderr_are_exact",
        "test_deadline_crossed_before_delayed_observation_cannot_complete",
        "test_deadline_escalates_term_to_kill_before_the_single_exact_reap",
        "test_detached_descendant_truthfully_outlives_non_containing_operation",
        "test_exact_argv_context_environment_principal_stdio_and_session",
        "test_exact_stream_limit_completes_and_cap_plus_one_retains_exact_prefix",
        "test_immediate_postfork_failure_stops_and_reaps_exact_partial_child",
        "test_live_cancellation_waits_for_ready_marker_and_observes_termination",
        "test_natural_nonzero_exit_and_signal_are_completed",
        "test_parent_side_postfork_spawn_failure_is_unknown_after_effect",
        "test_postlaunch_stream_observation_failure_is_never_a_provider_response",
        "test_prelaunch_cancellation_and_expired_deadline_prevent_effect",
        "test_same_group_descendant_is_stopped_best_effort",
        "test_signal_failure_waits_for_exact_later_direct_termination",
        "test_signal_failure_without_direct_terminal_is_unknown_and_not_retried",
        "test_stream_eof_alone_never_reports_completed",
        "test_unicode_executable_and_working_directory_are_exact",
        "test_working_directory_is_not_filesystem_containment",
    )
)


def _run_git(core_repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=core_repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _native_evidence_eligible() -> bool:
    """Mirror every native-class admission gate, including its compiler gate."""

    try:
        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
            and shutil.which(os.environ.get("CC", "cc")) is not None
        )
    except (AttributeError, OSError, ValueError):
        return False


def _verification_success_message(*, native_evidence_established: bool) -> str:
    if native_evidence_established:
        return (
            "Provider-private native mechanics and historical fixture "
            "verification passed on this eligible macOS host; the runtime "
            "still registers no handler, and this is not execution readiness "
            "or a complete conformance PASS."
        )
    return (
        "Source and historical fixture verification passed; native macOS "
        "evidence was not established on this host. The runtime still "
        "registers no handler, and this is not execution readiness or a "
        "complete conformance PASS."
    )


def _iter_tests(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _run_dedicated_native_evidence_suite(project_root: Path) -> bool:
    suite = unittest.defaultTestLoader.discover(
        os.fspath(project_root / "tests"),
        pattern="test_macos_private_executor_native.py",
    )
    tests = tuple(_iter_tests(suite))
    method_names = tuple(getattr(test, "_testMethodName", None) for test in tests)
    if (
        len(method_names) != len(EXPECTED_NATIVE_TEST_METHODS)
        or frozenset(method_names) != EXPECTED_NATIVE_TEST_METHODS
    ):
        print(
            "Dedicated native suite does not contain the exact expected test set; "
            "native evidence was not established.",
            file=sys.stderr,
        )
        return False

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if (
        not result.wasSuccessful()
        or result.testsRun != len(EXPECTED_NATIVE_TEST_METHODS)
        or result.skipped
    ):
        print(
            "Dedicated native suite did not run every expected test with zero "
            "skips; native evidence was not established.",
            file=sys.stderr,
        )
        return False
    return True


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    pin_text = (project_root / "CORE_PIN").read_text(encoding="utf-8")
    pin_matches = PIN_PATTERN.findall(pin_text)
    if len(pin_matches) != 1:
        print("CORE_PIN does not contain one exact commit.", file=sys.stderr)
        return 1

    core_repo = Path(
        os.environ.get("BRANESPACE_REPO", DEFAULT_BRANESPACE_REPO)
    ).resolve()
    try:
        actual_commit = _run_git(core_repo, "rev-parse", "HEAD")
        core_status = _run_git(
            core_repo,
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Unable to verify the read-only Core checkout: {exc}", file=sys.stderr)
        return 1

    expected_commit = pin_matches[0]
    if actual_commit != expected_commit:
        print(
            f"Core commit mismatch: expected {expected_commit}, got {actual_commit}.",
            file=sys.stderr,
        )
        return 1
    if core_status:
        print("Core checkout is not fully clean:", file=sys.stderr)
        print(core_status, file=sys.stderr)
        return 1

    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=project_root,
        check=False,
    )
    if result.returncode != 0:
        return result.returncode

    native_evidence_established = False
    if _native_evidence_eligible():
        native_evidence_established = _run_dedicated_native_evidence_suite(project_root)
        if not native_evidence_established:
            return 1
    print(
        _verification_success_message(
            native_evidence_established=native_evidence_established
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
