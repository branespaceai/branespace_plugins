"""Native R&D mechanics only; does not establish Core supervision readiness."""

import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID as CONTRACT,
)
from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    ComputerExecutionRequest,
)
from branespace_computer_local_windows.errors import WindowsExecutionOutcomeUnknown
from branespace_computer_local_windows.execution import ExecutionPolicy, execute
from branespace_computer_local_windows.native import NativeApi, NativeAttempt


@unittest.skipUnless(sys.platform == "win32", "native Windows required")
class WindowsMechanicsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def request(self, code, arguments=(), executable=None):
        return ComputerExecutionRequest.from_payload(
            {
                "schema_version": 1,
                "executable": executable or sys.executable,
                "arguments": ["-I", "-S", "-c", code, *arguments],
                "cwd": str(self.root),
            },
            contract_id=CONTRACT,
        )

    def invoke(self, request, *, cancel=lambda: False, seconds=5, limit=786432):
        return execute(
            request,
            policy=ExecutionPolicy(time.monotonic_ns() + int(seconds * 1e9), limit, limit),
            cancellation_requested=cancel,
        )

    def test_unicode_empty_quotes_and_backslashes_are_literal(self):
        arguments = ("", "two words", 'a"b', "Český", "x\\", 'x\\"y', "$env:HOME", "& echo unsafe")
        result = self.invoke(
            self.request("import json,sys; print(json.dumps(sys.argv[1:]))", arguments)
        )
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(json.loads(result.stdout_bytes), list(arguments))
        self.assertEqual(result.payload["termination"], {"kind": "exit_code", "code": 0})

    def test_eof_stdin_binary_streams_and_nonzero_exit(self):
        result = self.invoke(
            self.request(
                "import os,sys; assert sys.stdin.buffer.read()==b''; "
                "os.write(1,b'\\x00\\xffout'); os.write(2,b'\\x80err'); sys.exit(23)"
            )
        )
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(result.stdout_bytes, b"\x00\xffout")
        self.assertEqual(result.stderr_bytes, b"\x80err")
        self.assertEqual(result.payload["termination"]["code"], 23)

    def test_missing_executable_has_no_streams_or_termination(self):
        result = self.invoke(self.request("", executable=str(self.root / "missing.exe")))
        self.assertEqual(dict(result.payload), {"schema_version": 1, "outcome": "launch_failed"})

    def test_deadline_terminates_exact_process(self):
        started = time.monotonic()
        result = self.invoke(self.request("import time; time.sleep(60)"), seconds=0.1)
        self.assertEqual(result.outcome, "deadline_exceeded")
        self.assertEqual(result.payload["termination"]["kind"], "exit_code")
        self.assertLess(time.monotonic() - started, 3)

    def test_cancel_before_launch_does_not_create_marker(self):
        result = self.invoke(
            self.request("open('marker','w').write('effect')"), cancel=lambda: True
        )
        self.assertEqual(dict(result.payload), {"schema_version": 1, "outcome": "cancelled"})
        self.assertFalse((self.root / "marker").exists())

    def test_cancellation_during_preparation_is_sampled_before_process_creation(self):
        cancelled = threading.Event()
        environment = NativeApi.environment

        def prepare_then_cancel(api):
            result = environment(api)
            cancelled.set()
            return result

        with patch.object(NativeApi, "environment", prepare_then_cancel):
            result = self.invoke(
                self.request("open('marker','w').write('effect')"), cancel=cancelled.is_set
            )
        self.assertEqual(dict(result.payload), {"schema_version": 1, "outcome": "cancelled"})
        self.assertFalse((self.root / "marker").exists())

    def test_cancel_running_process(self):
        event = threading.Event()
        timer = threading.Timer(0.15, event.set)
        timer.start()
        self.addCleanup(timer.join)
        result = self.invoke(
            self.request("import time; print('ready',flush=True); time.sleep(60)"),
            cancel=event.is_set,
        )
        self.assertEqual(result.outcome, "cancelled")
        self.assertEqual(result.payload["termination"]["kind"], "exit_code")

    def test_output_limit_retains_exact_prefix(self):
        result = self.invoke(self.request("import os; os.write(1, b'abcd'*32768)"), limit=4096)
        self.assertEqual(result.outcome, "output_limit_exceeded")
        self.assertEqual(result.stdout_bytes, b"abcd" * 1024)
        self.assertFalse(result.payload["stdout"]["complete"])

    def test_post_creation_exception_is_unknown_without_retry_or_private_context(self):
        launch = NativeAttempt.launch
        attempts = []

        def fail_after_creation(owner, **arguments):
            attempts.append(True)
            launch(owner, **arguments)
            raise OSError("private native path and command must not escape")

        with (
            patch.object(NativeAttempt, "launch", fail_after_creation),
            self.assertRaises(WindowsExecutionOutcomeUnknown) as caught,
        ):
            self.invoke(self.request("import time; time.sleep(60)"))
        self.assertEqual(len(attempts), 1)
        self.assertIsNone(caught.exception.__context__)
        self.assertIsNone(caught.exception.__cause__)
        self.assertEqual(str(caught.exception), "local Windows execution outcome is unknown")

    def test_exception_at_native_api_return_retains_and_closes_all_handles(self):
        from branespace_computer_local_windows import execution

        api = NativeApi()
        owner = NativeAttempt(api)
        create = api.create_process
        calls = []

        def interrupted(*args):
            calls.append(True)
            self.assertTrue(create(*args))
            raise OSError("private injected return interruption")

        api.create_process = interrupted
        with (
            patch.object(execution, "NativeApi", return_value=api),
            patch.object(execution, "NativeAttempt", return_value=owner),
            self.assertRaises(WindowsExecutionOutcomeUnknown) as caught,
        ):
            self.invoke(self.request("import time; time.sleep(60)"))
        self.assertEqual(calls, [True])
        self.assertIsNotNone(owner.process)
        self.assertEqual(owner.handles, set())
        self.assertIsNone(caught.exception.__context__)

    def test_parent_death_closes_job_and_signals_retained_child_handle(self):
        from windows_parent_death import exercise_parent_death

        exercise_parent_death(self.root)


if __name__ == "__main__":
    unittest.main()
