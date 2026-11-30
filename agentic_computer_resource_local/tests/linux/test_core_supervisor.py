"""Actual Linux child supervision over exact staged candidate bytes; no live home."""

from __future__ import annotations

import os
import selectors
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from branespace.app.runtime.computer.supervisor import (
    ComputerProviderSupervisorOutcomeUnknownError,
    ComputerProviderSupervisorUnavailableError,
)
from branespace.kernel.domain.computer.resources.execution_bindings import (
    revalidate_computer_execution_binding_against_mounted_resource,
)
from branespace.kernel.domain.computer.resources.resource_primitives import (
    ComputerResourceBindingValidationError,
)
from branespace_computer_local_linux import runtime
from native_support import NativeSupervisor


class LinuxCoreSupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            runtime._require_supported_host()
        except runtime.LocalLinuxProviderUnavailableError:
            raise unittest.SkipTest("requires exact native Linux R&D envelope") from None

    def setUp(self):
        self.fixture = NativeSupervisor()
        self.addCleanup(self.fixture.close)

    def invoke(self, lease, program, timeout=5):
        return lease.invoke(
            request=self.fixture.request(program),
            deadline_monotonic_ns=time.monotonic_ns() + int(timeout * 1e9),
            limits=self.fixture.declaration.limits,
        )

    def test_real_exact_staged_handler_executes_and_cannot_replay(self):
        lease = self.fixture.proxy.freeze_for_operation(str(uuid4()))
        result = self.invoke(lease, 'print("linux-supervisor-proof")')
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(result.stdout_bytes, b"linux-supervisor-proof\n")
        with self.assertRaises(
            (
                ComputerProviderSupervisorUnavailableError,
                ComputerProviderSupervisorOutcomeUnknownError,
            )
        ):
            self.invoke(lease, 'raise RuntimeError("must not replay")')

    def test_real_cancel_signal_is_operation_affine(self):
        operation_id = str(uuid4())
        lease = self.fixture.proxy.freeze_for_operation(operation_id)
        done = []

        def work():
            try:
                done.append(self.invoke(lease, "import time;time.sleep(20)", timeout=4))
            except BaseException as exc:
                done.append(exc)

        thread = threading.Thread(target=work)
        thread.start()
        time.sleep(0.1)
        self.assertFalse(lease.request_cancellation(str(uuid4())))
        self.assertTrue(lease.request_cancellation(operation_id))
        thread.join(6)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(done), 1)
        self.assertFalse(isinstance(done[0], BaseException), type(done[0]))
        self.assertEqual(done[0].outcome, "cancelled")

    def test_kernel_release_or_build_drift_refuses_the_previous_binding(self):
        declaration = self.fixture.declaration
        validate = revalidate_computer_execution_binding_against_mounted_resource
        self.assertEqual(
            validate(
                self.fixture.binding, mounted_resource=self.fixture.mounted, declaration=declaration
            ),
            self.fixture.binding,
        )
        for change in (
            {"platform_build": declaration.platform_build + " updated"},
            {"platform_release": declaration.platform_release + ".1"},
        ):
            with (
                self.subTest(change=change),
                self.assertRaises(ComputerResourceBindingValidationError),
            ):
                validate(
                    self.fixture.binding,
                    mounted_resource=self.fixture.mounted,
                    declaration=replace(declaration, **change),
                )

    def test_real_worker_death_before_freeze_is_unavailable(self):
        custody = object.__getattribute__(self.fixture.proxy, "_custody")
        custody.signal_exact(signal.SIGKILL)
        end = time.monotonic() + 3
        while not custody.observe_nohang().is_terminal and time.monotonic() < end:
            time.sleep(0.01)
        with self.assertRaises(ComputerProviderSupervisorUnavailableError):
            self.fixture.proxy.freeze_for_operation(str(uuid4()))

    def test_real_worker_death_after_freeze_is_unknown_without_replacement(self):
        lease = self.fixture.proxy.freeze_for_operation(str(uuid4()))
        custody = object.__getattribute__(self.fixture.proxy, "_custody")
        custody.signal_exact(signal.SIGKILL)
        with self.assertRaises(ComputerProviderSupervisorOutcomeUnknownError):
            self.invoke(lease, 'print("never retried")')
        with self.assertRaises(ComputerProviderSupervisorOutcomeUnknownError):
            self.invoke(lease, 'print("never retried")')


class LinuxParentDeathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            runtime._require_supported_host()
        except runtime.LocalLinuxProviderUnavailableError:
            raise unittest.SkipTest("requires exact native Linux R&D envelope") from None

    def test_real_parent_death_terminates_supervisor_and_owned_payload(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            process = subprocess.Popen(
                (
                    sys.executable,
                    "-I",
                    "-B",
                    str(Path(__file__).with_name("parent_death.py")),
                    str(state),
                ),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
            handles = []
            try:
                # An emulated host can take longer to start the fixture's Python processes.
                # The parent-loss deadline starts after both subjects are observed alive.
                deadline = time.monotonic() + 25
                while not (state / "payload").exists() and time.monotonic() < deadline:
                    if process.poll() is not None:
                        self.fail("native parent-loss subject ended before dispatch")
                    time.sleep(0.01)
                self.assertTrue((state / "payload").exists(), "payload dispatch not observed")
                for name in ("worker", "payload"):
                    pid = int((state / name).read_text())
                    self.assertGreater(pid, 1)
                    handles.append(os.pidfd_open(pid))
                with selectors.DefaultSelector() as selector:
                    for descriptor in handles:
                        selector.register(descriptor, selectors.EVENT_READ)
                    self.assertEqual(selector.select(0), [], "subjects exited before parent loss")
                    process.kill()
                    process.wait(timeout=3)
                    pending = set(handles)
                    deadline = time.monotonic() + 6
                    while pending and time.monotonic() < deadline:
                        for key, _ in selector.select(0.1):
                            pending.discard(key.fd)
                            selector.unregister(key.fd)
                    self.assertFalse(pending, "native supervisor or payload survived parent loss")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=3)
                for descriptor in handles:
                    try:
                        signal.pidfd_send_signal(descriptor, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    finally:
                        os.close(descriptor)
