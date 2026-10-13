"""The stdio line transport against a real helper process, and its Windows branches."""

from __future__ import annotations

import contextlib
import os
import queue
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.doubles import (
    PY,
    WINDOWS_ENVIRON,
    WINDOWS_PYTHON,
    FakeMsvcrt,
    WindowsProcesses,
    alive,
    kill_quietly,
    line_helper,
    read_pid,
    wait_dead,
)
from whatsapp_channel import native_process, stdio_transport
from whatsapp_channel.native_process import CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW
from whatsapp_channel.stdio_transport import LineTransport

MAX_LINE = 4096


class Recorder:
    def __init__(self):
        self.lines = queue.Queue()
        self.lost = 0
        self.lost_event = threading.Event()

    def on_line(self, raw):
        self.lines.put(raw)

    def on_lost(self):
        self.lost += 1
        self.lost_event.set()

    def take(self, timeout=5.0):
        return self.lines.get(timeout=timeout)


@unittest.skipIf(os.name != "posix", "real POSIX helper processes")
class LineTransportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.recorder = Recorder()

    def open(self, mode, arg="", *, on_line=None, max_line=MAX_LINE, argv=None):
        transport = LineTransport(
            argv or line_helper(mode, *((arg,) if arg else ())),
            cwd=str(self.folder),
            env=native_process.closed_environment(),
            max_line=max_line,
            on_line=on_line or self.recorder.on_line,
            on_lost=self.recorder.on_lost,
            name="test-rpc",
        )
        transport.start()
        self.addCleanup(transport.close, grace=0.5)
        return transport

    def deadline(self, seconds=5.0):
        return time.monotonic() + seconds

    def test_round_trip_preserves_exact_frames(self):
        transport = self.open("echo")
        transport.send(b'{"jsonrpc":"2.0","id":1}\n', self.deadline())
        transport.send('{"text":"žluťoučký"}\n'.encode(), self.deadline())
        self.assertEqual(self.recorder.take(), b'{"jsonrpc":"2.0","id":1}\n')
        self.assertEqual(self.recorder.take(), '{"text":"žluťoučký"}\n'.encode())

    def test_split_and_batched_frames_arrive_whole_and_in_order(self):
        self.open("burst")
        self.assertEqual([self.recorder.take() for _ in range(3)], [b"one\n", b"two\n", b"three\n"])

    def test_concurrent_senders_never_interleave(self):
        transport = self.open("echo")
        frames = [(b"%03d:" % n) + b"x" * 3000 + b"\n" for n in range(40)]

        def send(frame):
            transport.send(frame, self.deadline(10))

        threads = [threading.Thread(target=send, args=(frame,)) for frame in frames]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        received = sorted(self.recorder.take() for _ in frames)
        self.assertEqual(received, sorted(frames))

    def test_frame_of_exactly_the_limit_passes_one_byte_more_is_loss(self):
        self.open("exact", str(MAX_LINE))
        self.assertEqual(self.recorder.take(), b"a" * (MAX_LINE - 1) + b"\n")
        self.assertTrue(self.recorder.lost_event.wait(5))
        self.assertTrue(self.recorder.lines.empty())
        self.assertEqual(self.recorder.lost, 1)

    def test_unterminated_line_at_the_limit_is_loss(self):
        self.open("partial", str(MAX_LINE))
        self.assertTrue(self.recorder.lost_event.wait(5))
        self.assertTrue(self.recorder.lines.empty())

    def test_helper_exit_is_loss_reported_once(self):
        self.open("exit")
        self.assertTrue(self.recorder.lost_event.wait(5))
        time.sleep(0.2)
        self.assertEqual(self.recorder.lost, 1)

    def test_callback_error_is_loss(self):
        def refuse(raw):
            raise ValueError("invalid_frame")

        transport = self.open("echo", on_line=refuse)
        transport.send(b"{}\n", self.deadline())
        self.assertTrue(self.recorder.lost_event.wait(5))

    def test_stderr_is_drained_without_blocking_the_helper(self):
        transport = self.open("stderr_flood")
        transport.send(b"after\n", self.deadline(10))
        self.assertEqual(self.recorder.take(10), b"after\n")
        self.assertEqual(self.recorder.lost, 0)

    def test_write_deadline_holds_and_breaks_the_transport(self):
        transport = self.open("deaf")
        started = time.monotonic()
        with self.assertRaises(TimeoutError):
            transport.send(b"x" * (8 * 1_048_576) + b"\n", self.deadline(1))
        self.assertLess(time.monotonic() - started, 2)
        # A partial frame may be in the pipe: nothing may follow it.
        with self.assertRaises(OSError):
            transport.send(b"{}\n", self.deadline())
        started = time.monotonic()
        transport.close(grace=0.5)
        self.assertLess(time.monotonic() - started, 4)

    def test_close_sends_eof_and_waits_for_the_helper_to_save(self):
        marker = self.folder / "saved"
        transport = self.open("echo", str(marker))
        transport.send(b"{}\n", self.deadline())
        self.assertEqual(self.recorder.take(), b"{}\n")
        started = time.monotonic()
        transport.close(grace=5)
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(marker.read_text(), "saved\n")
        self.assertEqual(self.recorder.lost, 0)
        with self.assertRaises(OSError):
            transport.send(b"{}\n", self.deadline())

    def test_close_escalates_to_a_tree_kill(self):
        transport = self.open("stubborn")
        process = transport._process
        started = time.monotonic()
        transport.close(grace=0.5)
        self.assertLess(time.monotonic() - started, 4)
        self.assertIsNotNone(process.poll())
        self.assertEqual(process.returncode, -9)

    def test_terminate_ends_the_whole_group_and_all_delivery(self):
        record = self.folder / "pid"
        transport = self.open("spawn", str(record))
        grandchild = read_pid(record)
        self.addCleanup(kill_quietly, grandchild)
        transport.terminate()
        self.assertTrue(wait_dead(grandchild))
        self.assertEqual(transport._process.wait(timeout=5), -15)
        with self.assertRaises(OSError):
            transport.send(b"{}\n", self.deadline())
        time.sleep(0.2)
        self.assertEqual(self.recorder.lost, 0)
        self.assertTrue(self.recorder.lines.empty())

    def test_close_also_ends_descendants_left_in_the_group(self):
        record = self.folder / "pid"
        transport = self.open("spawn", str(record))
        grandchild = read_pid(record)
        self.addCleanup(kill_quietly, grandchild)
        transport.close(grace=2)
        self.assertTrue(wait_dead(grandchild))

    def test_start_is_explicit_and_never_repeats(self):
        transport = LineTransport(
            line_helper("echo"),
            cwd=str(self.folder),
            env={},
            max_line=MAX_LINE,
            on_line=self.recorder.on_line,
            on_lost=self.recorder.on_lost,
        )
        with self.assertRaises(OSError):
            transport.send(b"{}\n", self.deadline())
        transport.start()
        self.addCleanup(transport.close, grace=0.5)
        with self.assertRaises(OSError):
            transport.start()

    def test_thread_start_failure_stops_the_helper(self):
        transport = LineTransport(
            line_helper("echo"),
            cwd=str(self.folder),
            env={},
            max_line=MAX_LINE,
            on_line=self.recorder.on_line,
            on_lost=self.recorder.on_lost,
        )
        real_start = threading.Thread.start
        count = []

        def start(thread):
            count.append(thread)
            if len(count) == 2:
                raise RuntimeError("can't start new thread")
            real_start(thread)

        with mock.patch.object(threading.Thread, "start", start), self.assertRaises(OSError):
            transport.start()
        self.assertEqual(transport._process.returncode, -9)
        self.assertTrue(transport._process.stdin.closed)
        transport.close(grace=0)
        self.assertEqual(self.recorder.lost, 0)

    def test_missing_helper_fails_to_start(self):
        transport = LineTransport(
            (str(self.folder / "missing"),),
            cwd=str(self.folder),
            env={},
            max_line=MAX_LINE,
            on_line=self.recorder.on_line,
            on_lost=self.recorder.on_lost,
        )
        with self.assertRaises(OSError):
            transport.start()
        transport.close(grace=0)

    def test_invalid_construction_is_refused(self):
        good = {
            "cwd": str(self.folder),
            "env": {},
            "max_line": MAX_LINE,
            "on_line": self.recorder.on_line,
            "on_lost": self.recorder.on_lost,
        }
        for argv, changes in (
            (("python3", "-c", "pass"), {}),
            ((), {}),
            ((PY, "a\0b"), {}),
            ((PY,), {"cwd": "relative"}),
            ((PY,), {"env": {"A": "b\0"}}),
            ((PY,), {"env": [("A", "b")]}),
            ((PY,), {"max_line": 1}),
            ((PY,), {"on_line": None}),
        ):
            with self.subTest(argv=argv, changes=changes), self.assertRaises(ValueError):
                LineTransport(argv, **{**good, **changes})


@contextlib.contextmanager
def windows(processes):
    with (
        mock.patch.object(native_process, "_system", return_value="win32"),
        mock.patch.object(native_process, "msvcrt", FakeMsvcrt()),
        mock.patch.dict(os.environ, WINDOWS_ENVIRON, clear=True),
        mock.patch.object(stdio_transport.subprocess, "Popen", processes.popen),
        mock.patch.object(native_process.subprocess, "run", processes.run),
    ):
        yield


@unittest.skipIf(os.name != "posix", "Windows doubles drive real POSIX children")
class WindowsLineTransportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.recorder = Recorder()

    def transport(self, mode, arg=""):
        return LineTransport(
            line_helper(mode, *((arg,) if arg else ()), python=WINDOWS_PYTHON),
            cwd="C:\\Users\\ada\\AppData\\Local\\Branespace\\WhatsApp",
            env={"SYSTEMROOT": "C:\\Windows"},
            max_line=MAX_LINE,
            on_line=self.recorder.on_line,
            on_lost=self.recorder.on_lost,
        )

    def test_start_uses_creation_flags_and_terminate_uses_taskkill(self):
        processes = WindowsProcesses()
        record = self.folder / "pid"
        with windows(processes):
            transport = self.transport("spawn", str(record))
            # The Windows cwd cannot exist here; the double runs the child in "/".
            with mock.patch.object(transport, "_cwd", "/"):
                transport.start()
            grandchild = read_pid(record)
            self.addCleanup(kill_quietly, grandchild)
            transport.send(b"{}\n", time.monotonic() + 5)
            self.assertEqual(self.recorder.take(), b"{}\n")
            transport.terminate()
            transport.close(grace=0.5)
        ((argv, options),) = processes.spawned
        self.assertEqual(options["creationflags"], CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW)
        self.assertEqual(options["bufsize"], 0)
        command = processes.taskkills[0][0]
        self.assertEqual(
            command, ("C:\\Windows\\System32\\taskkill.exe", "/PID", command[2], "/T", "/F")
        )
        self.assertTrue(wait_dead(grandchild))

    def test_close_escalates_to_taskkill_then_leader_kill(self):
        processes = WindowsProcesses(taskkill_code=1, taskkill_kills=False)
        with windows(processes):
            transport = self.transport("stubborn")
            with mock.patch.object(transport, "_cwd", "/"):
                transport.start()
            process = transport._process
            started = time.monotonic()
            transport.close(grace=0.3)
        self.assertLess(time.monotonic() - started, 4)
        self.assertGreaterEqual(len(processes.taskkills), 1)
        self.assertFalse(alive(process.pid))

    def test_windows_paths_are_validated_as_windows_paths(self):
        with windows(WindowsProcesses()):
            with self.assertRaises(ValueError):
                LineTransport(
                    ("C:\\helper\\run.cmd",),
                    cwd="C:\\x",
                    env={},
                    max_line=MAX_LINE,
                    on_line=print,
                    on_lost=print,
                )
            with self.assertRaises(ValueError):
                LineTransport(
                    (WINDOWS_PYTHON,),
                    cwd="/tmp",
                    env={},
                    max_line=MAX_LINE,
                    on_line=print,
                    on_lost=print,
                )


if __name__ == "__main__":
    unittest.main()
