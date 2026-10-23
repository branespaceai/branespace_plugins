#!/usr/bin/env python3
"""Qualify the macOS provider against one installed Core artifact.

There is deliberately no source-checkout compatibility mode. Core code must
resolve from the isolated interpreter's ordinary site-packages; the separately
supplied Core catalog root is inert contract-manifest data only.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

# Isolated Python omits the script directory. Admit only this fixed tooling path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import computer_core as core  # noqa: E402
import computer_sources as sources  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]

VERIFIER_TEMP_ROOT_ENV = "BRANESPACE_MACOS_PROVIDER_VERIFIER_TEMP_ROOT"
SOURCE_TEST_MODULES = (
    "test_current_documentation",
    "test_fixture_repository_boundaries",
    "test_isolated_p0_fixture",
    "test_macos_private_executor_unit",
    "test_macos_resource_resolver",
    "test_native_fixture_build",
    "test_trusted_host_fixture",
    "verifier.test_reporting",
    "verifier.test_sources",
    "test_macos_artifact_acquisition",
)
EXPECTED_SOURCE_TEST_COUNT = 111
EXPECTED_SOURCE_SKIP_METHODS = frozenset(
    (
        "test_cwd_is_not_a_containment_boundary",
        "test_exact_argv_environment_cwd_fds_stdin_and_no_tty",
        "test_execveat_failure_after_acceptance_is_provider_rejection",
        "test_operation_affine_cancellation_is_bounded",
        "test_output_limit_and_deadline_are_bounded",
        "test_pre_exec_path_replacement_is_rejected",
        "test_preexisting_cancellation_blocks_authority_consumption_and_spawn",
    )
)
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
SOURCE_SUITE_TIMEOUT_SECONDS = 600
NATIVE_SUITE_TIMEOUT_SECONDS = 2_100
CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS = 2_100
ISOLATED_SUPERVISOR_TIMEOUT_SECONDS = 30
RUFF_PHASE_TIMEOUT_SECONDS = 90
PROCESS_TERMINATION_GRACE_SECONDS = 5
CORE_WRAPPER_PHASE_TIMEOUT_SECONDS = 6_600
VERIFIER_PHASE_TIMEOUT_BUDGET_SECONDS = (
    SOURCE_SUITE_TIMEOUT_SECONDS
    + NATIVE_SUITE_TIMEOUT_SECONDS
    + CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS
    + ISOLATED_SUPERVISOR_TIMEOUT_SECONDS
    + 2 * RUFF_PHASE_TIMEOUT_SECONDS
    + sources.MAX_GIT_INVOCATION_COUNT * sources.GIT_INVOCATION_TIMEOUT_SECONDS
    + 2 * PROCESS_TERMINATION_GRACE_SECONDS
)


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Qualify the macOS provider against installed Branespace Core."
    )
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="require Core to resolve only from this interpreter's installed artifact",
    )
    parser.add_argument(
        "--_suite-child",
        choices=("source", "native", "core-integration"),
        help=argparse.SUPPRESS,
    )
    arguments = parser.parse_args(argv)
    if arguments._suite_child is not None:
        if arguments.installed_core:
            parser.error("internal suite-child arguments are invalid")
        return arguments
    if not arguments.installed_core:
        parser.error("--installed-core is required")
    return arguments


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
    except OSError, RuntimeError:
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
        if module_name != package_name and not module_name.startswith(package_name + "."):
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
        except OSError, RuntimeError:
            return False
        if actual_path != expected_path:
            return False
        observed.add(module_name)
    return required <= observed


def _load_production_runtime_modules(
    project_root: Path,
    core_package_root: Path,
) -> tuple[object, object] | None:
    plugin_import_root = (project_root / "plugins" / "provider.computer.local_macos").resolve()
    import_root = os.fspath(plugin_import_root)
    if import_root not in sys.path:
        sys.path.insert(0, import_root)
    try:
        from branespace_computer_local_macos import execution, resources, runtime

        core._require_loaded_core_provenance(core_package_root)
    except Exception:
        return None
    if not _loaded_provider_modules_use_selected_checkout(plugin_import_root):
        return None
    del resources
    return runtime, execution


def _production_interpreter_qualified(
    project_root: Path,
    core_package_root: Path,
) -> bool:
    """Use the provider's production qualification predicate without copying it."""

    modules = _load_production_runtime_modules(project_root, core_package_root)
    if modules is None:
        return False
    runtime, _execution = modules
    try:
        return runtime._qualified_interpreter()
    except Exception:
        return False


def _production_launcher_qualified(
    project_root: Path,
    core_package_root: Path,
) -> bool:
    """Use the provider's exact private-launcher qualification predicate."""

    modules = _load_production_runtime_modules(project_root, core_package_root)
    if modules is None:
        return False
    _runtime, execution = modules
    try:
        return execution._qualified_popen_launch_implementation()
    except Exception:
        return False


def _native_evidence_eligible(
    project_root: Path,
    core_package_root: Path,
    *,
    temporary_root: sources.PrivateVerifierTempRoot,
) -> bool:
    """Mirror every native admission gate, including runtime and compiler."""

    try:
        sources._authenticated_system_compiler()
        sources._closed_compile_environment(temporary_root)
        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and _production_interpreter_qualified(project_root, core_package_root)
            and _production_launcher_qualified(project_root, core_package_root)
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
        )
    except AttributeError, OSError, ValueError, sources.VerificationError:
        return False


def _verification_success_message() -> str:
    return (
        "The registered local macOS facet mounted through the installed Core "
        "artifact and completed one supervised execution; every frozen native "
        "and Core-integration test passed with zero skips. The fixed source "
        "inventory and Ruff policy also passed. This does not verify CLI, HTTP, "
        "agent roles, other hosts, or other platforms."
    )


def _iter_tests(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def _load_named_suite(project_root: Path, modules: tuple[str, ...]) -> unittest.TestSuite:
    test_root = project_root / "tests"
    test_path = os.fspath(test_root)
    if test_path not in sys.path:
        sys.path.insert(0, test_path)
    return unittest.defaultTestLoader.loadTestsFromNames(modules)


def _run_source_suite(project_root: Path) -> bool:
    test_root = project_root / "tests"
    discovered_names = frozenset(
        path.relative_to(test_root).as_posix()
        for directory in (test_root, test_root / "verifier")
        for path in directory.glob("test_*.py")
    )
    expected_names = frozenset(
        {
            *(module.replace(".", "/") + ".py" for module in SOURCE_TEST_MODULES),
            *DEDICATED_EFFECTFUL_TEST_FILENAMES,
        }
    )
    if discovered_names != expected_names:
        print(
            "Source verification module inventory differs from the frozen set.",
            file=sys.stderr,
        )
        return False
    suite = _load_named_suite(project_root, SOURCE_TEST_MODULES)
    tests = tuple(_iter_tests(suite))
    if len(tests) != EXPECTED_SOURCE_TEST_COUNT:
        print(
            "Source verification test inventory differs from the frozen count.",
            file=sys.stderr,
        )
        return False
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    skipped_methods = frozenset(
        getattr(test, "_testMethodName", "") for test, _reason in result.skipped
    )
    if (
        not result.wasSuccessful()
        or result.testsRun != EXPECTED_SOURCE_TEST_COUNT
        or result.errors
        or result.failures
        or result.expectedFailures
        or result.unexpectedSuccesses
        or skipped_methods != EXPECTED_SOURCE_SKIP_METHODS
        or len(result.skipped) != len(EXPECTED_SOURCE_SKIP_METHODS)
    ):
        print(
            "Source verification did not match its frozen result inventory.",
            file=sys.stderr,
        )
        return False
    return True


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
    if len(method_names) != len(expected_methods) or frozenset(method_names) != expected_methods:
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
        or result.errors
        or result.failures
        or result.expectedFailures
        or result.unexpectedSuccesses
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


def _suite_child_temp_root() -> sources.PrivateVerifierTempRoot:
    selected = os.environ.get("TMPDIR")
    if not selected:
        raise sources.VerificationError("suite child has no private verifier temp root")
    path = Path(selected)
    return sources.PrivateVerifierTempRoot(
        path=path,
        identity=sources._private_verifier_temp_identity(path),
    )


def _require_suite_child_environment(
    temporary_root: sources.PrivateVerifierTempRoot,
    catalog: core.CoreCatalogSnapshot,
) -> None:
    expected = _verification_environment(temporary_root, catalog)
    allowed_platform_injected = {"__CF_USER_TEXT_ENCODING"}
    unexpected = set(os.environ) - set(expected) - allowed_platform_injected
    if unexpected or any(os.environ.get(name) != value for name, value in expected.items()):
        raise sources.VerificationError("suite child environment is not closed")


def _run_suite_child(mode: str) -> int:
    if sys.flags.isolated != 1 or sys.flags.dont_write_bytecode != 1:
        raise sources.VerificationError("suite child requires canonical Python -I -B flags")
    project_root = PROJECT_ROOT
    temporary_root = _suite_child_temp_root()
    core_package_root = core._installed_core_package_root()
    catalog = core._core_catalog_snapshot()
    _require_suite_child_environment(temporary_root, catalog)
    if mode in {"native", "core-integration"} and not _native_evidence_eligible(
        project_root,
        core_package_root,
        temporary_root=temporary_root,
    ):
        raise sources.VerificationError(
            "suite child host is ineligible for native release evidence"
        )
    if mode == "source":
        passed = _run_source_suite(project_root)
    elif mode == "native":
        passed = _run_dedicated_native_evidence_suite(project_root)
    elif mode == "core-integration":
        passed = _run_dedicated_core_integration_suite(project_root)
    else:
        raise sources.VerificationError("suite child mode is invalid")
    core._require_loaded_core_provenance(core_package_root)
    sources._require_private_verifier_temp_current(temporary_root)
    return int(not passed)


def _run_suite_phase(
    mode: str,
    *,
    project_root: Path,
    environment: dict[str, str],
    temporary_root: sources.PrivateVerifierTempRoot,
    timeout: int,
) -> None:
    _run_checked_phase(
        (
            sys.executable,
            "-I",
            "-B",
            os.fspath(Path(__file__).resolve()),
            "--_suite-child",
            mode,
        ),
        project_root=project_root,
        environment=environment,
        temporary_root=temporary_root,
        phase=mode + "-tests",
        timeout=timeout,
    )


def _verification_environment(
    temporary_root: sources.PrivateVerifierTempRoot,
    catalog: core.CoreCatalogSnapshot,
) -> dict[str, str]:
    temporary_path = sources._require_private_verifier_temp_current(temporary_root)
    return {
        core.CORE_CATALOG_ROOT_ENV: os.fspath(catalog.root),
        VERIFIER_TEMP_ROOT_ENV: os.fspath(temporary_path),
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": os.fspath(temporary_path),
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": sources.TRUSTED_CHILD_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": os.fspath(temporary_path),
        "TZ": "UTC",
        "XDG_CACHE_HOME": os.fspath(temporary_path),
        "XDG_CONFIG_HOME": os.fspath(temporary_path),
    }


def _process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except (OSError, PermissionError) as exc:
        raise sources.VerificationError(
            "verification process-group custody is unavailable"
        ) from exc
    return True


def _signal_process_group(group_id: int, signal_number: signal.Signals) -> None:
    try:
        os.killpg(group_id, signal_number)
    except ProcessLookupError:
        return
    except (OSError, PermissionError) as exc:
        raise sources.VerificationError("verification process-group cleanup failed") from exc


def _wait_for_process_group_exit(group_id: int, *, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while _process_group_exists(group_id):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(0.05, remaining))
    return True


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    group_id = process.pid
    _signal_process_group(group_id, signal.SIGTERM)
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    if _process_group_exists(group_id):
        _signal_process_group(group_id, signal.SIGKILL)
    try:
        process.wait(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise sources.VerificationError("verification process leader could not be reaped") from exc
    if not _wait_for_process_group_exit(
        group_id,
        timeout=PROCESS_TERMINATION_GRACE_SECONDS,
    ):
        raise sources.VerificationError("verification descendant process group survived cleanup")


def _run_checked_phase(
    command: tuple[str, ...],
    *,
    project_root: Path,
    environment: dict[str, str],
    temporary_root: sources.PrivateVerifierTempRoot,
    phase: str,
    timeout: int,
) -> None:
    if type(timeout) is not int or timeout <= 0:
        raise sources.VerificationError("verification phase timeout is invalid")
    sources._require_private_verifier_temp_current(temporary_root)
    print(f"verify-phase={phase}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=project_root,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise sources.VerificationError(f"verification phase could not start: {phase}") from exc
    try:
        returncode = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process)
        sources._require_private_verifier_temp_current(temporary_root)
        raise sources.VerificationError(f"verification phase timed out: {phase}") from exc
    except BaseException as primary:
        try:
            _terminate_process_group(process)
        except sources.VerificationError as cleanup_error:
            primary.add_note(f"process-group cleanup also failed: {cleanup_error}")
        raise
    if returncode != 0:
        _terminate_process_group(process)
        sources._require_private_verifier_temp_current(temporary_root)
        raise sources.VerificationError(f"verification phase failed: {phase}")
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        sources._require_private_verifier_temp_current(temporary_root)
        raise sources.VerificationError(f"verification phase left descendants: {phase}")
    sources._require_private_verifier_temp_current(temporary_root)


def _run_captured_phase(
    command: tuple[str, ...],
    *,
    environment: dict[str, str],
    temporary_root: sources.PrivateVerifierTempRoot,
    phase: str,
    timeout: int,
) -> bytes:
    if type(timeout) is not int or timeout <= 0:
        raise sources.VerificationError("verification phase timeout is invalid")
    sources._require_private_verifier_temp_current(temporary_root)
    print(f"verify-phase={phase}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=temporary_root.path,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as exc:
        raise sources.VerificationError(f"verification phase could not start: {phase}") from exc
    try:
        stdout, _stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(process)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.communicate(timeout=PROCESS_TERMINATION_GRACE_SECONDS)
        sources._require_private_verifier_temp_current(temporary_root)
        raise sources.VerificationError(f"verification phase timed out: {phase}") from exc
    except BaseException as primary:
        try:
            _terminate_process_group(process)
        except sources.VerificationError as cleanup_error:
            primary.add_note(f"process-group cleanup also failed: {cleanup_error}")
        raise
    if process.returncode != 0:
        _terminate_process_group(process)
        raise sources.VerificationError(f"verification phase failed: {phase}")
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        raise sources.VerificationError(f"verification phase left descendants: {phase}")
    sources._require_private_verifier_temp_current(temporary_root)
    return stdout


def _isolated_supervisor_uses_installed_core(
    core_package_root: Path,
    *,
    environment: dict[str, str],
    temporary_root: sources.PrivateVerifierTempRoot,
) -> bool:
    probe = "\n".join(
        (
            "import branespace",
            "from branespace.app.runtime.computer import worker",
            "print(branespace.__file__)",
            "print(worker.__file__)",
        )
    )
    try:
        stdout = _run_captured_phase(
            (sys.executable, "-I", "-B", "-c", probe),
            environment=environment,
            temporary_root=temporary_root,
            phase="installed-core-import-probe",
            timeout=ISOLATED_SUPERVISOR_TIMEOUT_SECONDS,
        )
        imported_paths = tuple(
            Path(os.fsdecode(line)).resolve(strict=True) for line in stdout.splitlines()
        )
    except OSError, RuntimeError, sources.VerificationError:
        return False
    return imported_paths == (
        core_package_root / "__init__.py",
        core_package_root / "app" / "runtime" / "computer" / "worker.py",
    )


def _ruff_executable() -> Path:
    prefix = Path(sys.prefix).resolve(strict=True)
    interpreter = Path(sys.executable)
    try:
        lexical_interpreter = interpreter.absolute()
        lexical_interpreter.relative_to(Path(sys.prefix).absolute())
        if not lexical_interpreter.is_file() or not os.access(
            lexical_interpreter,
            os.X_OK,
        ):
            raise sources.VerificationError("selected Python is unavailable")
        candidate = (lexical_interpreter.parent / "ruff").resolve(strict=True)
    except OSError as exc:
        raise sources.VerificationError("Ruff is unavailable beside the selected Python") from exc
    except ValueError as exc:
        raise sources.VerificationError(
            "selected Python is outside its interpreter prefix"
        ) from exc
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise sources.VerificationError("Ruff is unavailable beside the selected Python")
    try:
        candidate.relative_to(prefix)
    except ValueError as exc:
        raise sources.VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def _run_ruff(
    project_root: Path,
    *,
    environment: dict[str, str],
    temporary_root: sources.PrivateVerifierTempRoot,
) -> bool:
    executable = _ruff_executable()
    for arguments in (
        ("check", "--no-cache", "."),
        ("format", "--check", "--no-cache", "."),
    ):
        try:
            _run_checked_phase(
                (os.fspath(executable), *arguments),
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                phase="ruff-" + arguments[0],
                timeout=RUFF_PHASE_TIMEOUT_SECONDS,
            )
        except sources.VerificationError as exc:
            raise sources.VerificationError("Ruff verification could not run") from exc
    return True


def main(argv: list[str] | None = None) -> int:
    try:
        arguments = _arguments(argv)
        if arguments._suite_child is not None:
            return _run_suite_child(arguments._suite_child)
        if VERIFIER_PHASE_TIMEOUT_BUDGET_SECONDS > CORE_WRAPPER_PHASE_TIMEOUT_SECONDS:
            raise sources.VerificationError(
                "verifier phase budgets exceed the Core wrapper allocation"
            )
        project_root = PROJECT_ROOT
        repository_root = sources.provider_repository_root(project_root)
        with sources._private_verifier_temp_root() as temporary_root:
            provider_before = sources._repository_snapshot(
                repository_root,
                temporary_root=temporary_root,
            )
            core_package_root = core._installed_core_package_root()
            core_before = core._installed_core_file_snapshot(core_package_root)
            catalog_before = core._core_catalog_snapshot()
            environment = _verification_environment(temporary_root, catalog_before)
            if not _run_ruff(
                project_root,
                environment=environment,
                temporary_root=temporary_root,
            ):
                raise sources.VerificationError("Ruff verification failed")
            if not _native_evidence_eligible(
                project_root,
                core_package_root,
                temporary_root=temporary_root,
            ):
                raise sources.VerificationError("host is ineligible for native release evidence")
            _run_suite_phase(
                "source",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=SOURCE_SUITE_TIMEOUT_SECONDS,
            )
            if not _isolated_supervisor_uses_installed_core(
                core_package_root,
                environment=environment,
                temporary_root=temporary_root,
            ):
                raise sources.VerificationError(
                    "isolated computer supervisor escaped the installed Core artifact"
                )
            _run_suite_phase(
                "native",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=NATIVE_SUITE_TIMEOUT_SECONDS,
            )
            _run_suite_phase(
                "core-integration",
                project_root=project_root,
                environment=environment,
                temporary_root=temporary_root,
                timeout=CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS,
            )
            core._require_loaded_core_provenance(core_package_root)
            plugin_import_root = (
                project_root / "plugins" / "provider.computer.local_macos"
            ).resolve()
            if not _loaded_provider_modules_use_selected_checkout(plugin_import_root):
                raise sources.VerificationError("loaded provider module provenance is invalid")
            if core._core_catalog_snapshot() != catalog_before:
                raise sources.VerificationError("Core contract catalog changed during verification")
            if core._installed_core_file_snapshot(core_package_root) != core_before:
                raise sources.VerificationError(
                    "installed Core artifact changed during verification"
                )
            if (
                sources._repository_snapshot(
                    repository_root,
                    temporary_root=temporary_root,
                )
                != provider_before
            ):
                raise sources.VerificationError("provider repository changed during verification")
    except sources.VerificationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(_verification_success_message())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
