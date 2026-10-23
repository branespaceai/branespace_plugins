from __future__ import annotations

import asyncio
import contextlib
import errno
import os
import signal
import sys
import sysconfig
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from support.system_compiler import run_system_compiler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SOURCE_ROOT = PROJECT_ROOT / "plugins"
PLUGIN_IMPORT_ROOT = PLUGIN_SOURCE_ROOT / "provider.computer.local_macos"
PROBE_SOURCE = PROJECT_ROOT / "tests" / "fixtures" / "macos_native" / "darwin_probe.c"
PARENT_DEATH_HARNESS = PROJECT_ROOT / "tests" / "support" / "mounted_parent_death_harness.py"

STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"
PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"
CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"
CONTRACT_DIGEST = "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"


def import_installed_core() -> None:
    import branespace

    expected = (Path(sysconfig.get_path("purelib")) / "branespace" / "__init__.py").resolve(
        strict=True
    )
    if Path(branespace.__file__).resolve(strict=True) != expected:
        raise RuntimeError("Core did not resolve from the installed artifact")


def core_plugin_source_root() -> Path:
    selected = os.environ.get("BRANESPACE_CORE_CATALOG_ROOT")
    if not selected:
        raise RuntimeError("exact Core contract catalog root was not supplied")
    candidate = Path(selected)
    root = candidate.resolve(strict=True)
    if not candidate.is_absolute() or candidate.absolute() != root:
        raise RuntimeError("exact Core contract catalog root is not canonical")
    return root


def native_core_integration_eligible() -> bool:
    try:
        import_installed_core()
        resolved = os.fspath(PLUGIN_IMPORT_ROOT)
        if resolved not in sys.path:
            sys.path.insert(0, resolved)
        from branespace_computer_local_macos import execution, runtime

        return (
            sys.platform == "darwin"
            and os.name == "posix"
            and runtime._qualified_interpreter()
            and execution._qualified_popen_launch_implementation()
            and os.getuid() != 0
            and os.getuid() == os.geteuid()
            and os.getgid() == os.getegid()
            and hasattr(signal, "SIGCHLD")
            and signal.getsignal(signal.SIGCHLD) is signal.SIG_DFL
        )
    except AttributeError, ImportError, OSError, ValueError:
        return False


def _read_exact_pid_marker(path: Path) -> int | None:
    try:
        payload = path.read_bytes()
    except FileNotFoundError:
        return None
    if not payload.endswith(b"\n") or not payload[:-1].isdigit():
        return None
    pid = int(payload[:-1])
    return pid if 1 < pid <= (1 << 31) - 1 else None


def _process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _observe_exact_child_nohang(pid: int) -> int | None:
    while True:
        try:
            waited_pid, raw_status = os.waitpid(pid, os.WNOHANG)
        except OSError as exception:
            if exception.errno == errno.EINTR:
                continue
            raise
        if waited_pid == 0:
            return None
        if waited_pid != pid:
            raise AssertionError("exact harness wait returned an impossible PID")
        return raw_status


def _wait_exact_child(pid: int, *, timeout_seconds: float) -> int:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        raw_status = _observe_exact_child_nohang(pid)
        if raw_status is not None:
            return raw_status
        time.sleep(0.01)
    raw_status = _observe_exact_child_nohang(pid)
    if raw_status is None:
        raise AssertionError("exact harness child was not reaped before the deadline")
    return raw_status


def _kill_exact_if_present(pid: int | None) -> None:
    if type(pid) is not int or pid <= 1:
        return
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        return


def _compile_darwin_probe(output: Path) -> None:
    built = run_system_compiler(
        (
            "-std=c17",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pedantic",
            "-o",
            os.fspath(output),
            os.fspath(PROBE_SOURCE),
        )
    )
    if built.returncode != 0:
        raise AssertionError(f"Darwin probe failed to compile:\n{built.stderr}")


def _spawn_isolated_parent_death_harness(
    *,
    probe: Path,
    state_dir: Path,
) -> int:
    environment = _isolated_parent_death_environment()
    arguments = (
        sys.executable,
        "-I",
        "-B",
        os.fspath(PARENT_DEATH_HARNESS),
        "--core-catalog-root",
        os.fspath(core_plugin_source_root()),
        "--provider-root",
        os.fspath(PROJECT_ROOT),
        "--probe",
        os.fspath(probe),
        "--state-dir",
        os.fspath(state_dir),
    )
    null_descriptor = os.open(os.devnull, os.O_RDWR | getattr(os, "O_CLOEXEC", 0))
    try:
        return os.posix_spawn(
            sys.executable,
            arguments,
            environment,
            file_actions=(
                (os.POSIX_SPAWN_DUP2, null_descriptor, 0),
                (os.POSIX_SPAWN_DUP2, null_descriptor, 1),
                (os.POSIX_SPAWN_DUP2, null_descriptor, 2),
            ),
            setsigdef=(signal.SIGCHLD,),
        )
    finally:
        os.close(null_descriptor)


def _isolated_parent_death_environment() -> dict[str, str]:
    return {
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": "/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": "/private/tmp",
    }


class _ApprovedTerminal:
    def __init__(self, packet_bytes: bytes) -> None:
        self.packet_bytes = packet_bytes
        self.closed = False
        self.display_bytes: bytes | None = None
        self.expected_phrase: bytes | None = None

    def __enter__(self):
        return self

    def __exit__(self, *_args: object) -> bool:
        self.closed = True
        return False

    def read_hidden_approval_packet(self) -> bytes:
        return self.packet_bytes

    def present_and_confirm(
        self,
        *,
        display_bytes: bytes,
        expected_phrase: bytes,
    ) -> bool:
        self.display_bytes = display_bytes
        self.expected_phrase = expected_phrase
        return True


class MacOSProviderCoreIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_installed_core()

    @unittest.skipUnless(
        native_core_integration_eligible(),
        "requires the qualified non-root macOS runtime with default SIGCHLD handling",
    )
    def test_real_mounted_execution_dies_with_supervisor_parent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_dir = Path(directory).resolve()
            probe = (state_dir / "darwin-probe").resolve()
            _compile_darwin_probe(probe)

            harness_pid: int | None = None
            harness_raw_status: int | None = None
            worker_pid: int | None = None
            payload_pid: int | None = None
            lifecycle_proven = False
            try:
                harness_pid = _spawn_isolated_parent_death_harness(
                    probe=probe,
                    state_dir=state_dir,
                )
                setup_deadline = time.monotonic() + 30.0
                while time.monotonic() < setup_deadline:
                    recorded_harness_pid = _read_exact_pid_marker(state_dir / "harness.pid")
                    worker_pid = _read_exact_pid_marker(state_dir / "worker.pid")
                    payload_pid = _read_exact_pid_marker(state_dir / "payload.pid")
                    approved = (
                        (state_dir / "approved").read_bytes() == b"approved\n"
                        if (state_dir / "approved").is_file()
                        else False
                    )
                    if (
                        recorded_harness_pid == harness_pid
                        and type(worker_pid) is int
                        and type(payload_pid) is int
                        and approved
                    ):
                        break
                    harness_raw_status = _observe_exact_child_nohang(harness_pid)
                    if harness_raw_status is not None:
                        error_path = state_dir / "error.txt"
                        error = (
                            error_path.read_text(encoding="ascii", errors="replace")
                            if error_path.is_file()
                            else "no harness diagnostic"
                        )
                        self.fail(
                            "mounted parent-death harness exited before the payload "
                            f"was ready: raw_status={harness_raw_status}; {error}"
                        )
                    time.sleep(0.01)
                else:
                    error_path = state_dir / "error.txt"
                    error = (
                        error_path.read_text(encoding="ascii", errors="replace")
                        if error_path.is_file()
                        else "no harness diagnostic"
                    )
                    self.fail(f"mounted parent-death harness did not become ready: {error}")

                assert type(harness_pid) is int
                assert type(worker_pid) is int
                assert type(payload_pid) is int
                self.assertEqual(3, len({harness_pid, worker_pid, payload_pid}))
                self.assertTrue(_process_exists(harness_pid))
                self.assertTrue(_process_exists(worker_pid))
                self.assertTrue(_process_exists(payload_pid))

                loss_started = time.monotonic()
                os.kill(harness_pid, signal.SIGKILL)
                harness_raw_status = _wait_exact_child(
                    harness_pid,
                    timeout_seconds=5.0,
                )
                self.assertTrue(os.WIFSIGNALED(harness_raw_status))
                self.assertEqual(signal.SIGKILL, os.WTERMSIG(harness_raw_status))

                disappearance_deadline = loss_started + 5.0
                worker_present = _process_exists(worker_pid)
                payload_present = _process_exists(payload_pid)
                while (
                    worker_present or payload_present
                ) and time.monotonic() < disappearance_deadline:
                    time.sleep(0.01)
                    worker_present = _process_exists(worker_pid)
                    payload_present = _process_exists(payload_pid)
                self.assertFalse(worker_present, "prepared worker survived its parent")
                self.assertFalse(payload_present, "provider payload survived parent loss")
                lifecycle_proven = True
            finally:
                if harness_pid is not None and harness_raw_status is None:
                    _kill_exact_if_present(harness_pid)
                    with contextlib.suppress(
                        AssertionError,
                        ChildProcessError,
                        OSError,
                    ):
                        harness_raw_status = _wait_exact_child(
                            harness_pid,
                            timeout_seconds=5.0,
                        )
                if not lifecycle_proven:
                    _kill_exact_if_present(payload_pid)
                    _kill_exact_if_present(worker_pid)
                    cleanup_deadline = time.monotonic() + 5.0
                    while time.monotonic() < cleanup_deadline:
                        if not any(
                            _process_exists(pid)
                            for pid in (worker_pid, payload_pid)
                            if type(pid) is int
                        ):
                            break
                        time.sleep(0.01)

    @unittest.skipUnless(
        native_core_integration_eligible(),
        "requires the qualified non-root macOS runtime with default SIGCHLD handling",
    )
    def test_real_core_mount_executes_through_exact_supervised_facet(self) -> None:
        from branespace.app.runtime.plugins.sources import discover_source_plugins
        from branespace.app.runtime.storage.selection import (
            initialize_selected_core,
            select_core_storage,
        )
        from branespace.app.services.computer_executions.approvals import (
            presenter as computer_presenter,
        )
        from branespace.app.services.computer_executions.custody.gates import (
            ComputerExecutionProcessGates,
            ComputerExecutionProcessGateShutdownState,
        )
        from branespace.app.services.computer_executions.direct.commands import (
            DirectSupervisedComputerExecutionService,
        )
        from branespace.app.services.computer_executions.direct.dtos import (
            ExecuteSupervisedComputerCommand,
            PrepareSupervisedComputerCommand,
            PrepareSupervisedComputerCommandState,
        )
        from branespace.app.services.computer_executions.direct.queries import (
            inspect_computer_execution_operation,
            list_mounted_computer_resources,
        )
        from branespace.app.services.extensions.management.lifecycle import (
            activate_plugin,
            enable_plugin,
            install_plugin,
        )
        from branespace.app.services.extensions.runtime import (
            PluginRuntimeLoadState,
            load_plugin_runtime_providers,
            mount_plugin_runtime,
            runtime_inspection_from_loading_result,
        )
        from branespace.app.services.governance.capabilities.invocation_preflights import (
            inspect_capability_invocation_preflight,
        )
        from branespace.bootstrap.home.paths import ensure_home
        from branespace.kernel.domain.capabilities.contract_encoding import (
            canonical_json_bytes,
        )
        from branespace.kernel.domain.computer.executions.supervision_plans import (
            ComputerExecutionPrepareResult,
        )
        from branespace.kernel.domain.computer.executions.supervision_primitives import (
            COMPUTER_EXECUTION_PREPARE_REQUEST_SCHEMA_ID,
            ComputerExecutionDirectResultState,
            ComputerExecutionOperationState,
        )
        from branespace.kernel.domain.governance.commands import (
            LOCAL_CLI_COMMAND_ORIGIN,
        )
        from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )

        source_roots = (core_plugin_source_root(), PLUGIN_SOURCE_ROOT)
        self.assertEqual(
            CONTRACT_ID,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
        self.assertEqual(
            CONTRACT_DIGEST,
            COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_DIGEST,
        )
        discovery = discover_source_plugins(source_roots)
        records_by_id = {record.manifest.id: record for record in discovery.records}
        self.assertEqual((), discovery.errors)
        self.assertEqual((), discovery.conflicts)
        self.assertIn(STEWARD_PLUGIN_ID, records_by_id)
        self.assertIn(PLUGIN_ID, records_by_id)

        with tempfile.TemporaryDirectory() as tmpdir:
            app_home = ensure_home(Path(tmpdir) / ".branespace")
            initialize_selected_core(app_home, engine="sqlite")
            selected = select_core_storage(app_home)
            storage = selected.conversation_storage()
            configuration = selected.plugin_configuration_storage()
            installed = install_plugin(
                home=app_home,
                storage_provider=configuration,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=source_roots,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            self.assertEqual(PLUGIN_ID, installed.plugin_id)
            enable_plugin(
                home=app_home,
                storage_provider=configuration,
                plugin_id=PLUGIN_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )
            activation = activate_plugin(
                home=app_home,
                storage_provider=storage,
                plugin_id=PLUGIN_ID,
                plugin_source_roots=source_roots,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
            )

            runtime = load_plugin_runtime_providers(
                home=app_home,
                storage_provider=storage,
                plugin_source_roots=source_roots,
            )
            inspection = runtime_inspection_from_loading_result(
                runtime,
                source_roots=source_roots,
            )
            generic_preflight = inspect_capability_invocation_preflight(
                home=app_home,
                storage_provider=storage,
                caller_plugin_id="ai.branespace.test.caller",
                capability_name="computer.execute",
                provider_id=PROVIDER_ID,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=source_roots,
                runtime_loading_result=runtime,
            )

            self.assertTrue(activation.activated)
            self.assertRegex(
                activation.runtime_artifact_revision or "",
                r"^sha256:[0-9a-f]{64}$",
            )
            self.assertEqual(
                ("computer.artifact.acquire", "computer.execute"),
                runtime.active_capabilities.provided_by_plugin(PLUGIN_ID),
            )
            descriptors = runtime.active_capabilities.descriptors_for("computer.execute")
            self.assertEqual(1, len(descriptors))
            self.assertEqual(PROVIDER_ID, descriptors[0].provider_id)
            self.assertEqual(PLUGIN_ID, descriptors[0].provider_plugin_id)
            self.assertEqual("critical", descriptors[0].risk_class.value)
            self.assertEqual(1, runtime.provider_handler_count)
            self.assertEqual((), runtime.provider_handlers)
            self.assertEqual(1, len(runtime.computer_provider_runtime_facets))
            self.assertEqual(2, runtime.provider_contract_sidecar_count)
            self.assertEqual(
                {PROVIDER_ID, PROVIDER_ID + ".artifact_acquisition"},
                {item.provider_id for item in runtime.provider_contract_sidecars},
            )

            provider_load = next(
                item for item in runtime.plugin_results if item.plugin_id == PLUGIN_ID
            )
            self.assertIs(provider_load.state, PluginRuntimeLoadState.LOADED)
            facet = runtime.computer_provider_runtime_facets[0]
            self.assertEqual(PROVIDER_ID, facet.provider_id)
            self.assertTrue(facet.handler_registered)
            self.assertIsNotNone(facet.supervisor_launch_recipe)

            sidecar = next(
                item
                for item in runtime.provider_contract_sidecars
                if item.provider_id == PROVIDER_ID
            )
            self.assertEqual(PROVIDER_ID, sidecar.provider_id)
            self.assertEqual(PLUGIN_ID, sidecar.provider_plugin_id)
            self.assertEqual(STEWARD_PLUGIN_ID, sidecar.steward_plugin_id)
            self.assertEqual(CONTRACT_ID, sidecar.contract_id)
            self.assertEqual(CONTRACT_DIGEST, sidecar.contract_digest)
            self.assertEqual(
                activation.runtime_artifact_revision,
                sidecar.runtime_artifact_revision,
            )

            matching_inspections = tuple(
                item for item in inspection.active_providers if item.provider_id == PROVIDER_ID
            )
            self.assertEqual(1, len(matching_inspections))
            self.assertEqual("critical", matching_inspections[0].risk_class)
            self.assertTrue(matching_inspections[0].handler_registered)
            self.assertTrue(matching_inspections[0].handler_accepts_context)
            self.assertEqual(2, inspection.provider_contract_sidecar_count)
            self.assertFalse(generic_preflight.command_allowed)
            self.assertEqual(
                "computer.execute is not available through generic capability invocation.",
                generic_preflight.preflight_reason,
            )

            mounted = mount_plugin_runtime(
                home=app_home,
                loading_result=runtime,
                source_roots=source_roots,
            )
            service = None
            shutdown = None
            try:
                resources = list_mounted_computer_resources(
                    home=app_home,
                    storage_provider=storage,
                    catalog=mounted.computer_resources,
                )
                self.assertEqual(1, len(resources))
                resource = resources[0]
                self.assertTrue(resource.execution_ready)
                self.assertIsNone(resource.unavailable_code)
                self.assertEqual("macos", resource.descriptor.platform_family)
                self.assertEqual(CONTRACT_ID, resource.descriptor.contract_id)

                service = DirectSupervisedComputerExecutionService(
                    app_home=app_home,
                    storage_provider=storage,
                    catalog=mounted.computer_resources,
                    process_gates=ComputerExecutionProcessGates(),
                )
                marker = b"provider-core-supervisor-proof"
                authority_scope = f"app_home:{app_home}"
                prepared = service.prepare_supervised(
                    PrepareSupervisedComputerCommand(
                        prepare_request_payload={
                            "schema_id": COMPUTER_EXECUTION_PREPARE_REQUEST_SCHEMA_ID,
                            "resource_reference": (resource.descriptor.resource_reference),
                            "request": {
                                "schema_version": 1,
                                "executable": "/usr/bin/printf",
                                "arguments": ["%s", marker.decode("ascii")],
                                "cwd": "/tmp",
                            },
                        },
                        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                        authority_scope=authority_scope,
                    )
                )
                self.assertIs(
                    prepared.state,
                    PrepareSupervisedComputerCommandState.PREPARED,
                )
                self.assertIs(type(prepared.prepare_result), ComputerExecutionPrepareResult)
                prepare_result = prepared.prepare_result
                assert type(prepare_result) is ComputerExecutionPrepareResult

                packet_payload = prepare_result.challenge_packet.to_transport_payload()
                terminal = _ApprovedTerminal(canonical_json_bytes(packet_payload))
                with patch.object(
                    computer_presenter,
                    "open_local_computer_execution_controlling_terminal",
                    return_value=terminal,
                ):
                    approve = computer_presenter.approve_supervised_computer_execution_from_local_controlling_terminal
                    presenter_state = approve(
                        app_home=app_home,
                        storage_provider=storage,
                    )

                self.assertIs(
                    presenter_state,
                    computer_presenter.LocalComputerExecutionPresenterState.APPROVED,
                )
                self.assertTrue(terminal.closed)
                self.assertEqual(
                    f"execute {prepare_result.fingerprint}".encode("ascii"),
                    terminal.expected_phrase,
                )
                self.assertIsNotNone(terminal.display_bytes)
                assert terminal.display_bytes is not None
                self.assertIn(
                    b'executable = "/usr/bin/printf"\n',
                    terminal.display_bytes,
                )
                self.assertIn(
                    b'argument[1] = "provider-core-supervisor-proof"\n',
                    terminal.display_bytes,
                )

                result = service.execute_supervised(
                    ExecuteSupervisedComputerCommand(
                        packet_payload=packet_payload,
                        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                        authority_scope=authority_scope,
                        idempotency_key=None,
                    )
                )
                self.assertIs(
                    result.state,
                    ComputerExecutionDirectResultState.SUCCEEDED,
                )
                self.assertIsNone(result.reason_code)
                self.assertFalse(result.resource_quarantined)
                self.assertIsNone(result.duplicate_state)
                self.assertIsNotNone(result.operation_id)
                self.assertIsNotNone(result.provider_response)
                assert result.operation_id is not None
                assert result.provider_response is not None
                self.assertEqual("completed", result.provider_response.outcome)
                self.assertEqual(marker, result.provider_response.stdout_bytes)
                self.assertEqual(b"", result.provider_response.stderr_bytes)

                operation = inspect_computer_execution_operation(
                    home=app_home,
                    storage_provider=storage,
                    operation_id=result.operation_id,
                )
                self.assertIsNotNone(operation)
                assert operation is not None
                self.assertEqual(
                    result.operation_id,
                    operation.operation.operation_id,
                )
                self.assertIs(
                    operation.operation.state,
                    ComputerExecutionOperationState.TERMINAL_RECORDED,
                )
                self.assertEqual(
                    "completed",
                    operation.operation.provider_outcome,
                )
                self.assertTrue(operation.terminal_present)
                self.assertIsNone(operation.quarantine)
                self.assertEqual(PROVIDER_ID, operation.binding.provider_id)
                self.assertEqual(PLUGIN_ID, operation.binding.provider_plugin_id)
            finally:
                try:
                    if service is not None:
                        shutdown = service.finish_shutdown(timeout_seconds=5.0)
                finally:
                    asyncio.run(mounted.stop())

            self.assertIsNotNone(shutdown)
            assert shutdown is not None
            self.assertIs(
                shutdown.state,
                ComputerExecutionProcessGateShutdownState.COMPLETE,
            )
            self.assertEqual(0, shutdown.active_http_leases)
            self.assertEqual(0, shutdown.active_physical_leases)
            self.assertEqual(0, shutdown.newly_quarantined_physical_resources)


if __name__ == "__main__":
    unittest.main()
