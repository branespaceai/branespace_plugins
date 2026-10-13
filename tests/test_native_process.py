from __future__ import annotations

import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from imessage_channel import native_process
from imessage_channel.native_process import ProcessUnavailable, run_bounded


class FakeSelector:
    def __init__(self):
        self.items = {}

    def register(self, stream, _events):
        self.items[stream] = SimpleNamespace(fileobj=stream, fd=stream.fileno())

    def unregister(self, stream):
        del self.items[stream]

    def get_map(self):
        return self.items

    def select(self, _timeout):
        return [(key, 1) for key in self.items.values()]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.process = Mock(pid=123)
        self.process.stdout.fileno.return_value = 10
        self.process.stderr.fileno.return_value = 11
        self.process.wait.return_value = 0
        self.bytes = {10: [b"result", b""], 11: [b"private diagnostic", b""]}
        self.popen = self.enterContext(patch.object(
            native_process.subprocess, "Popen", return_value=self.process,
        ))
        self.enterContext(patch.object(native_process.os, "set_blocking"))
        self.kill = self.enterContext(patch.object(native_process.os, "killpg"))
        self.enterContext(patch.object(native_process.selectors, "DefaultSelector", FakeSelector))
        self.read = self.enterContext(patch.object(
            native_process.os, "read", side_effect=lambda fd, _: self.bytes[fd].pop(0),
        ))

    def test_stdout_is_bounded_and_stderr_discarded(self):
        result = run_bounded(("/fixture/helper", "operation"))
        self.assertEqual(result.stdout, b"result")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.popen.call_args.args, (("/fixture/helper", "operation"),))
        self.assertEqual(self.popen.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertTrue(self.popen.call_args.kwargs["start_new_session"])
        self.assertNotIn("shell", self.popen.call_args.kwargs)
        self.kill.assert_called_once()
        self.process.stdout.close.assert_called_once()
        self.process.stderr.close.assert_called_once()

    def test_both_streams_count_toward_limit_and_cleanup_descendants(self):
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded(("/fixture/helper",), limit=10)
        self.assertEqual(caught.exception.code, "process_output_limit")
        self.assertTrue(caught.exception.started)
        self.assertNotIn("private diagnostic", str(caught.exception))
        self.kill.assert_called_once()
        self.process.wait.assert_called_once_with(timeout=2)

    def test_deadline_does_not_wait_for_blocked_pipes(self):
        with patch.object(native_process.time, "monotonic", side_effect=[0, 2]):
            with self.assertRaises(ProcessUnavailable) as caught:
                run_bounded(("/fixture/helper",), timeout=1)
        self.assertEqual(caught.exception.code, "process_timeout")
        self.assertTrue(caught.exception.started)
        self.read.assert_not_called()
        self.kill.assert_called_once()

    def test_process_start_failure_did_not_dispatch(self):
        self.popen.side_effect = OSError("private path")
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded(("/fixture/helper",))
        self.assertFalse(caught.exception.started)
        self.assertNotIn("private path", str(caught.exception))
        self.kill.assert_not_called()

    def test_invalid_deadlines_and_commands_never_spawn(self):
        for argv, timeout in (((), 1), (("relative",), 1), (("/fixture/x", "bad\0value"), 1),
                              (("/fixture/x",), 0), (("/fixture/x",), 241)):
            with self.subTest(argv=argv, timeout=timeout), self.assertRaises(ValueError):
                run_bounded(argv, timeout=timeout)
        self.popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
