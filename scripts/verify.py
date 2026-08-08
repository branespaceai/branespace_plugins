#!/usr/bin/env python3
"""Verify the exact Core-mounted macOS provider and historical evidence.

Native execution readiness is reported only after both the dedicated provider
mechanics suite and the public Core mount/supervision integration suite pass on
the exact qualified host runtime with zero skips.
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
        "test_missing_executable_is_launch_failed_only_after_exact_raw_reap",
        "test_non_echild_cleanup_failures_keep_callback_owned_until_exact_reap",
        "test_live_cancellation_waits_for_ready_marker_and_observes_termination",
        "test_malformed_child_error_frame_is_unknown_after_exact_raw_reap",
        "test_natural_nonzero_exit_and_signal_are_completed",
        "test_parent_side_postfork_read_failure_is_unknown_and_exactly_reaped",
        "test_postlaunch_stream_observation_failure_is_never_a_provider_response",
        "test_prelaunch_cancellation_and_expired_deadline_prevent_effect",
        "test_same_group_descendant_is_stopped_best_effort",
        "test_signal_failure_keeps_exact_pid_custody_for_bounded_fallback_cleanup",
        "test_signal_failure_waits_for_exact_later_direct_termination",
        "test_stream_eof_alone_never_reports_completed",
        "test_stalled_error_pipe_obeys_sealed_control_without_global_mutation_or_residue",
        "test_transient_wait_failure_keeps_cleanup_retryable_until_exact_reap",
        "test_unicode_executable_and_working_directory_are_exact",
        "test_working_directory_is_not_filesystem_containment",
    )
)
EXPECTED_CORE_INTEGRATION_TEST_METHODS = frozenset(
    (
        "test_real_core_mount_executes_through_exact_supervised_facet",
        "test_real_mounted_execution_dies_with_supervisor_parent",
    )
)
DEDICATED_EFFECTFUL_TEST_FILENAMES = frozenset(
    {
        "test_macos_private_executor_native.py",
        "test_macos_provider_core_integration.py",
    }
)


def _run_git(core_repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=core_repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _isolated_supervisor_uses_selected_core(core_repo: Path) -> bool:
    probe = (
        "from pathlib import Path; import branespace; "
        "from branespace.app.runtime import computer_supervisor_worker; "
        "print(Path(branespace.__file__).resolve()); "
        "print(Path(computer_supervisor_worker.__file__).resolve())"
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-I", "-B", "-c", probe],
            cwd=core_repo,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    output_lines = completed.stdout.splitlines()
    if completed.returncode != 0 or len(output_lines) != 2:
        return False
    try:
        imported_paths = tuple(
            Path(output_line).resolve(strict=True) for output_line in output_lines
        )
    except (OSError, RuntimeError):
        return False
    try:
        expected_paths = (
            (core_repo / "branespace" / "__init__.py").resolve(strict=True),
            (
                core_repo
                / "branespace"
                / "app"
                / "runtime"
                / "computer_supervisor_worker.py"
            ).resolve(strict=True),
        )
    except (OSError, RuntimeError):
        return False
    return imported_paths == expected_paths


def _prioritize_production_import_roots(
    core_repo: Path,
    plugin_import_root: Path,
) -> None:
    """Put the selected source roots first without masking stale imports."""

    prioritized = (os.fspath(core_repo), os.fspath(plugin_import_root))
    sys.path[:] = [
        *prioritized,
        *(entry for entry in sys.path if entry not in prioritized),
    ]


def _expected_core_module_path(core_repo: Path, module_name: str) -> Path | None:
    if module_name != "branespace" and not module_name.startswith("branespace."):
        return None
    relative_parts = module_name.split(".")[1:]
    source_path = core_repo / "branespace" / Path(*relative_parts)
    package_path = source_path / "__init__.py"
    module_path = source_path.with_suffix(".py")
    candidate = package_path if package_path.is_file() else module_path
    try:
        return candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        return None


def _loaded_core_modules_use_selected_checkout(core_repo: Path) -> bool:
    """Reject already-imported Core modules unless every path is exact."""

    saw_package = False
    for module_name, module in tuple(sys.modules.items()):
        if module_name != "branespace" and not module_name.startswith("branespace."):
            continue
        if module is None:
            return False
        expected_path = _expected_core_module_path(core_repo, module_name)
        module_file = getattr(module, "__file__", None)
        if expected_path is None or not isinstance(module_file, str):
            return False
        try:
            actual_path = Path(module_file).resolve(strict=True)
        except (OSError, RuntimeError):
            return False
        if actual_path != expected_path:
            return False
        saw_package = saw_package or module_name == "branespace"
    return saw_package


def _expected_provider_module_path(
    plugin_import_root: Path,
    module_name: str,
) -> Path | None:
    package_name = "branespace_computer_local_macos"
    if module_name != package_name and not module_name.startswith(package_name + "."):
        return None
    relative_parts = module_name.split(".")[1:]
    source_path = plugin_import_root / package_name / Path(*relative_parts)
    package_path = source_path / "__init__.py"
    module_path = source_path.with_suffix(".py")
    candidate = package_path if package_path.is_file() else module_path
    try:
        return candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        return None


def _loaded_provider_modules_use_selected_checkout(
    plugin_import_root: Path,
) -> bool:
    """Reject cached provider modules unless every source file is exact."""

    package_name = "branespace_computer_local_macos"
    required = {
        package_name,
        f"{package_name}.execution",
        f"{package_name}.resources",
        f"{package_name}.runtime",
    }
    observed: set[str] = set()
    for module_name, module in tuple(sys.modules.items()):
        if module_name != package_name and not module_name.startswith(
            package_name + "."
        ):
            continue
        if module is None:
            return False
        expected_path = _expected_provider_module_path(
            plugin_import_root,
            module_name,
        )
        module_file = getattr(module, "__file__", None)
        if expected_path is None or not isinstance(module_file, str):
            return False
        try:
            actual_path = Path(module_file).resolve(strict=True)
        except (OSError, RuntimeError):
            return False
        if actual_path != expected_path:
            return False
        observed.add(module_name)
    return required <= observed


def _load_production_runtime_modules() -> tuple[object, object] | None:
    project_root = Path(__file__).resolve().parents[1]
    core_repo = Path(
        os.environ.get("BRANESPACE_REPO", DEFAULT_BRANESPACE_REPO)
    ).resolve()
    plugin_import_root = project_root / "plugins" / "provider.computer.local_macos"
    _prioritize_production_import_roots(core_repo, plugin_import_root)
    try:
        from branespace_computer_local_macos import execution, resources, runtime
    except Exception:
        return None
    if not _loaded_core_modules_use_selected_checkout(core_repo):
        return None
    if not _loaded_provider_modules_use_selected_checkout(plugin_import_root):
        return None
    del resources
    return runtime, execution


def _production_interpreter_qualified() -> bool:
    """Use the provider's production qualification predicate without copying it."""

    modules = _load_production_runtime_modules()
    if modules is None:
        return False
    runtime, _execution = modules
    try:
        return runtime._qualified_interpreter()
    except Exception:
        return False


def _production_launcher_qualified() -> bool:
    """Use the provider's exact private-launcher qualification predicate."""

    modules = _load_production_runtime_modules()
    if modules is None:
        return False
    _runtime, execution = modules
    try:
        return execution._qualified_popen_launch_implementation()
    except Exception:
        return False


def _native_evidence_eligible() -> bool:
    """Mirror every native admission gate, including runtime and compiler."""

    try:
        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and _production_interpreter_qualified()
            and _production_launcher_qualified()
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
            and shutil.which(os.environ.get("CC", "cc")) is not None
        )
    except (AttributeError, OSError, ValueError):
        return False


def _verification_success_message(
    *, native_execution_readiness_established: bool
) -> str:
    if native_execution_readiness_established:
        return (
            "The registered local macOS facet mounted through the exact pinned "
            "Core and completed one supervised execution; dedicated native "
            "mechanics also passed. Source and registration-boundary checks "
            "completed; any historical fixture skips remain skips. This "
            "does not verify CLI, HTTP, agent roles, other hosts, or other "
            "platforms."
        )
    return (
        "Source and registration-boundary checks completed; any historical "
        "fixture skips remain skips. Native Core-mounted execution was not "
        "run, so this is not execution-readiness evidence."
    )


def _iter_tests(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _run_source_suite(project_root: Path) -> int:
    test_root = project_root / "tests"
    discovered = tuple(sorted(test_root.glob("test_*.py")))
    discovered_names = frozenset(path.name for path in discovered)
    missing_dedicated = DEDICATED_EFFECTFUL_TEST_FILENAMES - discovered_names
    if missing_dedicated:
        print(
            "Dedicated effectful test files are missing; source verification "
            "was not run.",
            file=sys.stderr,
        )
        return 1
    source_modules = tuple(
        path.stem
        for path in discovered
        if path.name not in DEDICATED_EFFECTFUL_TEST_FILENAMES
    )
    if not source_modules:
        print("No source verification tests were found.", file=sys.stderr)
        return 1
    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "-v", *source_modules],
        cwd=test_root,
        check=False,
    )
    return result.returncode


def _run_exact_dedicated_suite(
    project_root: Path,
    *,
    pattern: str,
    expected_methods: frozenset[str],
    evidence_label: str,
) -> bool:
    suite = unittest.defaultTestLoader.discover(
        os.fspath(project_root / "tests"),
        pattern=pattern,
    )
    tests = tuple(_iter_tests(suite))
    method_names = tuple(getattr(test, "_testMethodName", None) for test in tests)
    if (
        len(method_names) != len(expected_methods)
        or frozenset(method_names) != expected_methods
    ):
        print(
            f"Dedicated {evidence_label} suite does not contain the exact expected "
            "test set; native execution readiness was not established.",
            file=sys.stderr,
        )
        return False

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if (
        not result.wasSuccessful()
        or result.testsRun != len(expected_methods)
        or result.skipped
    ):
        print(
            f"Dedicated {evidence_label} suite did not run every expected test "
            "with zero skips; native execution readiness was not established.",
            file=sys.stderr,
        )
        return False
    return True


def _run_dedicated_core_integration_suite(project_root: Path) -> bool:
    return _run_exact_dedicated_suite(
        project_root,
        pattern="test_macos_provider_core_integration.py",
        expected_methods=EXPECTED_CORE_INTEGRATION_TEST_METHODS,
        evidence_label="Core integration",
    )


def _run_dedicated_native_evidence_suite(project_root: Path) -> bool:
    return _run_exact_dedicated_suite(
        project_root,
        pattern="test_macos_private_executor_native.py",
        expected_methods=EXPECTED_NATIVE_TEST_METHODS,
        evidence_label="native mechanics",
    )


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
    source_return_code = _run_source_suite(project_root)
    if source_return_code != 0:
        return source_return_code

    native_execution_readiness_established = False
    if _native_evidence_eligible():
        if not _isolated_supervisor_uses_selected_core(core_repo):
            print(
                "The isolated computer supervisor does not import from the exact "
                "selected Core checkout.",
                file=sys.stderr,
            )
            return 1
        if not _run_dedicated_native_evidence_suite(project_root):
            return 1
        if not _run_dedicated_core_integration_suite(project_root):
            return 1
        native_execution_readiness_established = True
    print(
        _verification_success_message(
            native_execution_readiness_established=(
                native_execution_readiness_established
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
