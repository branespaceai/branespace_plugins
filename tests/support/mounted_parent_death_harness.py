from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import patch


STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"
PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
PROVIDER_ID = f"{PLUGIN_ID}.current_user"


class _ApprovedTerminal:
    def __init__(self, packet_bytes: bytes) -> None:
        self._packet_bytes = packet_bytes
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args: object) -> bool:
        self.closed = True
        return False

    def read_hidden_approval_packet(self) -> bytes:
        return self._packet_bytes

    def present_and_confirm(
        self,
        *,
        display_bytes: bytes,
        expected_phrase: bytes,
    ) -> bool:
        if not display_bytes or not expected_phrase.startswith(b"execute "):
            raise RuntimeError("approval presentation was invalid")
        return True


def _write_exclusive(path: Path, value: str) -> None:
    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0),
        0o600,
    )
    try:
        payload = value.encode("ascii")
        offset = 0
        while offset < len(payload):
            written = os.write(descriptor, payload[offset:])
            if written <= 0:
                raise RuntimeError("parent-death marker write failed")
            offset += written
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _exact_prepared_worker_pid(catalog: object) -> int:
    preparations = tuple(object.__getattribute__(catalog, "_preparations").values())
    if len(preparations) != 1:
        raise RuntimeError("exact prepared computer resource was unavailable")
    proxy = object.__getattribute__(preparations[0], "_proxy")
    custody = object.__getattribute__(proxy, "_custody")
    worker_pid = custody.exact_pid
    if not custody.snapshot().is_observed_alive:
        raise RuntimeError("exact prepared worker was not alive")
    return worker_pid


def _run(
    *,
    core_root: Path,
    provider_root: Path,
    probe: Path,
    state_dir: Path,
) -> None:
    expected_core_package = (core_root / "branespace" / "__init__.py").resolve()
    provider_source_root = (provider_root / "plugins").resolve()
    core_plugin_source_root = (core_root / "plugins").resolve()
    for required in (
        expected_core_package,
        provider_source_root / "provider.computer.local_macos" / "plugin.json",
        core_plugin_source_root / "core.computer_resources" / "plugin.json",
        probe,
    ):
        if not required.is_file():
            raise RuntimeError("exact parent-death harness input was unavailable")

    sys.path.insert(0, os.fspath(core_root))
    import branespace

    if Path(branespace.__file__).resolve() != expected_core_package:
        raise RuntimeError("selected Core provenance was not exact")

    from branespace.app.runtime.plugin_sources import discover_source_plugins
    from branespace.app.services.computer_executions import (
        presenter as computer_presenter,
    )
    from branespace.app.services.computer_executions.commands import (
        DirectSupervisedComputerExecutionService,
    )
    from branespace.app.services.computer_executions.dtos import (
        ExecuteSupervisedComputerCommand,
        PrepareSupervisedComputerCommand,
        PrepareSupervisedComputerCommandState,
    )
    from branespace.app.services.computer_executions.process_gates import (
        ComputerExecutionProcessGates,
    )
    from branespace.app.services.computer_executions.queries import (
        list_mounted_computer_resources,
    )
    from branespace.app.services.plugin_runtime import (
        load_plugin_runtime_providers,
        mount_plugin_runtime,
    )
    from branespace.app.services.plugin_management.lifecycle import (
        activate_plugin,
        enable_plugin,
        install_plugin,
    )
    from branespace.bootstrap.home.paths import ensure_home
    from branespace.data_layer.sqlite.database.manager import initialize_database
    from branespace.kernel.domain.capabilities.contract_encoding import (
        canonical_json_bytes,
    )
    from branespace.kernel.domain.computer.executions.supervision_plans import (
        ComputerExecutionPrepareResult,
    )
    from branespace.kernel.domain.computer.executions.supervision_primitives import (
        COMPUTER_EXECUTION_PREPARE_REQUEST_SCHEMA_ID,
    )
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_roots = (core_plugin_source_root, provider_source_root)
    discovery = discover_source_plugins(source_roots)
    records_by_id = {record.manifest.id: record for record in discovery.records}
    if (
        discovery.errors
        or discovery.conflicts
        or STEWARD_PLUGIN_ID not in records_by_id
        or PLUGIN_ID not in records_by_id
    ):
        raise RuntimeError("exact plugin discovery failed")

    app_home = ensure_home(state_dir / ".branespace")
    initialize_database(app_home)
    installed = install_plugin(
        home=app_home,
        plugin_id=PLUGIN_ID,
        plugin_source_roots=source_roots,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    if installed.plugin_id != PLUGIN_ID:
        raise RuntimeError("exact provider installation failed")
    enable_plugin(
        home=app_home,
        plugin_id=PLUGIN_ID,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    activation = activate_plugin(
        home=app_home,
        plugin_id=PLUGIN_ID,
        plugin_source_roots=source_roots,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    if not activation.activated:
        raise RuntimeError("exact provider activation failed")
    runtime = load_plugin_runtime_providers(
        home=app_home,
        plugin_source_roots=source_roots,
    )
    if runtime.active_capabilities.provided_by_plugin(PLUGIN_ID) != (
        "computer.execute",
    ):
        raise RuntimeError("exact provider runtime load failed")
    mounted = mount_plugin_runtime(
        home=app_home,
        loading_result=runtime,
        source_roots=source_roots,
    )
    service = None
    try:
        resources = list_mounted_computer_resources(
            home=app_home,
            catalog=mounted.computer_resources,
        )
        if len(resources) != 1 or not resources[0].execution_ready:
            raise RuntimeError("exact provider mount failed")
        resource = resources[0]
        service = DirectSupervisedComputerExecutionService(
            app_home=app_home,
            catalog=mounted.computer_resources,
            process_gates=ComputerExecutionProcessGates(),
        )
        authority_scope = f"app_home:{app_home}"
        payload_marker = state_dir / "payload.pid"
        prepared = service.prepare_supervised(
            PrepareSupervisedComputerCommand(
                prepare_request_payload={
                    "schema_id": COMPUTER_EXECUTION_PREPARE_REQUEST_SCHEMA_ID,
                    "resource_reference": resource.descriptor.resource_reference,
                    "request": {
                        "schema_version": 1,
                        "executable": os.fspath(probe),
                        "arguments": [
                            "ready-sleep",
                            os.fspath(payload_marker),
                            "60000",
                            "1",
                            "1",
                        ],
                        "cwd": os.fspath(state_dir),
                    },
                },
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                authority_scope=authority_scope,
            )
        )
        if (
            prepared.state is not PrepareSupervisedComputerCommandState.PREPARED
            or type(prepared.prepare_result) is not ComputerExecutionPrepareResult
        ):
            raise RuntimeError("exact execution preparation failed")
        prepare_result = prepared.prepare_result
        assert type(prepare_result) is ComputerExecutionPrepareResult
        worker_pid = _exact_prepared_worker_pid(mounted.computer_resources)
        _write_exclusive(state_dir / "harness.pid", f"{os.getpid()}\n")
        _write_exclusive(state_dir / "worker.pid", f"{worker_pid}\n")

        packet_payload = prepare_result.challenge_packet.to_transport_payload()
        terminal = _ApprovedTerminal(canonical_json_bytes(packet_payload))
        with patch.object(
            computer_presenter,
            "open_local_computer_execution_controlling_terminal",
            return_value=terminal,
        ):
            presenter_state = computer_presenter.approve_supervised_computer_execution_from_local_controlling_terminal(
                app_home=app_home,
            )
        if (
            presenter_state
            is not computer_presenter.LocalComputerExecutionPresenterState.APPROVED
            or not terminal.closed
        ):
            raise RuntimeError("exact execution approval failed")
        _write_exclusive(state_dir / "approved", "approved\n")

        result = service.execute_supervised(
            ExecuteSupervisedComputerCommand(
                packet_payload=packet_payload,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                authority_scope=authority_scope,
                idempotency_key=None,
            )
        )
        raise RuntimeError(
            f"execution returned before harness loss: {result.state.value}"
        )
    finally:
        if service is not None:
            service.finish_shutdown(timeout_seconds=5.0)
        asyncio.run(mounted.stop())


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--core-root", type=Path, required=True)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    arguments = _arguments()
    state_dir = arguments.state_dir.resolve()
    try:
        _run(
            core_root=arguments.core_root.resolve(),
            provider_root=arguments.provider_root.resolve(),
            probe=arguments.probe.resolve(),
            state_dir=state_dir,
        )
    except BaseException as exception:
        try:
            _write_exclusive(
                state_dir / "error.txt",
                f"{type(exception).__name__}: {exception}\n",
            )
        except BaseException:
            pass
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
