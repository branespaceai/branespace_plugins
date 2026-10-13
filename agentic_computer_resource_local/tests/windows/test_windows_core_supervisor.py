"""Actual Windows child supervision over exact staged candidate bytes; no live home."""

from __future__ import annotations

import threading
import time
import unittest
from uuid import uuid4

from branespace.app.runtime.computer.supervisor import (
    ComputerProviderSupervisorOutcomeUnknownError,
    ComputerProviderSupervisorUnavailableError,
)
from branespace_computer_local_windows import runtime
from windows_native_support import NativeSupervisor


class WindowsCoreSupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            runtime._require_supported_host()
        except runtime.LocalWindowsProviderUnavailableError:
            raise unittest.SkipTest("requires exact native Windows R&D envelope") from None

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
        result = self.invoke(lease, 'print("windows-supervisor-proof")')
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(result.stdout_bytes.rstrip(b"\r\n"), b"windows-supervisor-proof")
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

    def test_real_deadline_terminates_payload_and_finishes_worker(self):
        lease = self.fixture.proxy.freeze_for_operation(str(uuid4()))
        result = self.invoke(lease, "import time; time.sleep(60)", timeout=0.1)
        self.assertEqual(result.outcome, "deadline_exceeded")
        self.assertTrue(self.fixture.proxy._custody.snapshot().is_clean_exit)

    def test_real_worker_death_before_freeze_is_unavailable(self):
        custody = object.__getattribute__(self.fixture.proxy, "_custody")
        custody.terminate_exact(force=True)
        end = time.monotonic() + 3
        while not custody.observe_nohang().is_terminal and time.monotonic() < end:
            time.sleep(0.01)
        with self.assertRaises(ComputerProviderSupervisorUnavailableError):
            self.fixture.proxy.freeze_for_operation(str(uuid4()))

    def test_real_worker_death_after_freeze_is_unknown_without_replacement(self):
        lease = self.fixture.proxy.freeze_for_operation(str(uuid4()))
        custody = object.__getattribute__(self.fixture.proxy, "_custody")
        custody.terminate_exact(force=True)
        with self.assertRaises(ComputerProviderSupervisorOutcomeUnknownError):
            self.invoke(lease, 'print("never retried")')
        with self.assertRaises(ComputerProviderSupervisorOutcomeUnknownError):
            self.invoke(lease, 'print("never retried")')
