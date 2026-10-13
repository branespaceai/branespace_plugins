"""The bounded runner and its closed environment, run for real on this POSIX host."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from teams_channel import native_process
from teams_channel.native_process import ProcessUnavailable, closed_environment, run_bounded
from tests.platform_doubles import PY, REAL_POPEN, kill_quietly, read_pid, wait_dead

GRANDCHILD = """
import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], {options})
with open(sys.argv[1] + ".tmp", "w") as record:
    record.write(f"{{child.pid}}\\n")
os.replace(sys.argv[1] + ".tmp", sys.argv[1])
{after}
"""


def grandchild(options: str = "", after: str = "time.sleep(60)") -> str:
    return GRANDCHILD.format(options=options, after=after)


@unittest.skipIf(os.name != "posix", "real POSIX processes")
class BoundedRunTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_returns_stdout_and_exit_status(self):
        code = "import sys; sys.stdout.write('out'); sys.stderr.write('err'); sys.exit(7)"
        result = run_bounded((PY, "-c", code))
        self.assertEqual((result.returncode, result.stdout), (7, b"out"))

    def test_input_reaches_stdin_never_argv(self):
        code = (
            "import sys; data = sys.stdin.buffer.read(); print(len(sys.argv), data[::-1].decode())"
        )
        result = run_bounded((PY, "-c", code), input=b"secret-uri")
        self.assertEqual(result.stdout, b"1 iru-terces\n")  # argv is just ["-c"]

    def test_output_limit_counts_stdout_and_stderr(self):
        exact = "import sys; sys.stdout.write('x' * 600); sys.stderr.write('y' * 400)"
        self.assertEqual(run_bounded((PY, "-c", exact), limit=1000).stdout, b"x" * 600)
        over = "import sys; sys.stdout.write('x' * 600); sys.stderr.write('y' * 401)"
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded((PY, "-c", over), limit=1000)
        self.assertEqual(
            (caught.exception.code, caught.exception.started), ("process_output_limit", True)
        )

    def test_endless_output_stops_at_the_limit(self):
        code = "import sys\nwhile True: sys.stdout.write('z' * 4096)"
        started = time.monotonic()
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded((PY, "-c", code), limit=65_536, timeout=20)
        self.assertEqual(caught.exception.code, "process_output_limit")
        self.assertLess(time.monotonic() - started, 10)

    def test_timeout_kills_the_child_and_its_grandchild(self):
        record = self.folder / "pid"
        started = time.monotonic()
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded((PY, "-c", grandchild(), str(record)), timeout=1.5)
        elapsed = time.monotonic() - started
        self.assertEqual(
            (caught.exception.code, caught.exception.started), ("process_timeout", True)
        )
        self.assertGreaterEqual(elapsed, 1.4)
        self.assertLess(elapsed, 4.5)
        pid = read_pid(record)
        self.addCleanup(kill_quietly, pid)
        self.assertTrue(wait_dead(pid), "the grandchild survived the tree kill")

    def test_timeout_holds_when_a_grandchild_keeps_the_pipes(self):
        # The grandchild inherits stdout and stderr, so the pipes never end.
        record = self.folder / "pid"
        started = time.monotonic()
        with self.assertRaises(ProcessUnavailable):
            run_bounded((PY, "-c", grandchild(after="pass"), str(record)), timeout=1.5)
        self.assertLess(time.monotonic() - started, 4.5)
        pid = read_pid(record)
        self.addCleanup(kill_quietly, pid)
        self.assertTrue(wait_dead(pid))

    def test_escaped_session_cannot_stall_the_caller(self):
        # A descendant in its own session escapes killpg yet holds the pipes open.
        record = self.folder / "pid"
        started = time.monotonic()
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded(
                (PY, "-c", grandchild("start_new_session=True", "pass"), str(record)), timeout=1
            )
        self.assertEqual(caught.exception.code, "process_timeout")
        self.assertLess(time.monotonic() - started, 4.0)
        pid = read_pid(record)
        kill_quietly(pid)
        self.assertTrue(wait_dead(pid))

    def test_success_still_ends_stragglers_in_the_group(self):
        record = self.folder / "pid"
        options = "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"
        result = run_bounded((PY, "-c", grandchild(options, "print('done')"), str(record)))
        self.assertEqual(result.stdout, b"done\n")
        pid = read_pid(record)
        self.addCleanup(kill_quietly, pid)
        self.assertTrue(wait_dead(pid))

    def test_output_limit_after_exit_is_reported_not_raised_as_permission(self):
        # macOS refuses killpg for a group holding only an unreaped child.
        code = "import sys; sys.stdout.write('x' * 2000)"
        for _ in range(5):
            with self.assertRaises(ProcessUnavailable) as caught:
                run_bounded((PY, "-c", code), limit=100)
            self.assertEqual(caught.exception.code, "process_output_limit")

    def test_thread_start_failure_kills_the_child_and_closes_its_pipes(self):
        real_start = native_process.threading.Thread.start
        started = []

        def start(thread):
            if started:
                raise RuntimeError("can't start new thread")
            started.append(thread)
            real_start(thread)

        spawned = []

        def popen(*args, **kwargs):
            spawned.append(REAL_POPEN(*args, **kwargs))
            return spawned[-1]

        with (
            mock.patch.object(native_process.threading.Thread, "start", start),
            mock.patch.object(native_process.subprocess, "Popen", popen),
            self.assertRaises(ProcessUnavailable) as caught,
        ):
            run_bounded((PY, "-c", "import time; time.sleep(30)"))
        self.assertEqual(caught.exception.code, "process_io_unavailable")
        (process,) = spawned
        self.assertEqual(process.returncode, -9)
        self.assertTrue(process.stderr.closed)

    def test_missing_executable_never_started(self):
        with self.assertRaises(ProcessUnavailable) as caught:
            run_bounded((str(self.folder / "missing"),))
        self.assertEqual(
            (caught.exception.code, caught.exception.started), ("process_unavailable", False)
        )

    def test_invalid_requests_are_refused_before_spawning(self):
        invalid = (
            {"argv": ()},
            {"argv": ("python3", "-c", "pass")},
            {"argv": ("./python3",)},
            {"argv": (PY, "")},
            {"argv": (PY, "a\0b")},
            {"argv": (PY,), "timeout": 0},
            {"argv": (PY,), "timeout": 241},
            {"argv": (PY,), "timeout": True},
            {"argv": (PY,), "limit": 0},
            {"argv": (PY,), "limit": 65_537},
            {"argv": (PY,), "cwd": "relative"},
            {"argv": (PY,), "input": "text"},
            {"argv": (PY,), "input": b"x" * 4097},
        )
        with mock.patch.object(native_process.subprocess, "Popen") as popen:
            for request in invalid:
                request = dict(request)
                argv = request.pop("argv")
                with self.subTest(request=request, argv=argv), self.assertRaises(ValueError):
                    run_bounded(argv, **request)
        popen.assert_not_called()

    def test_child_runs_in_its_own_session(self):
        code = "import os; print(os.getsid(0) == os.getpid(), os.getpgid(0) == os.getpid())"
        self.assertEqual(run_bounded((PY, "-c", code)).stdout, b"True True\n")

    def test_closed_environment_is_all_the_child_sees(self):
        code = "import json, os; print(json.dumps(dict(os.environ)))"
        with mock.patch.dict(os.environ, {"BRANESPACE_TEST_SECRET": "x", "HTTPS_PROXY": "y"}):
            environment = closed_environment(("/opt/tool/bin",))
            result = run_bounded((PY, "-c", code), environment=environment, cwd="/")
        seen = __import__("json").loads(result.stdout)
        # macOS may add its own text-encoding hint to every process.
        seen.pop("__CF_USER_TEXT_ENCODING", None)
        self.assertEqual(seen, environment)


@unittest.skipIf(os.name != "posix", "real POSIX processes")
class PosixTreeKillTest(unittest.TestCase):
    def test_kill_after_reap_is_quiet(self):
        process = native_process.subprocess.Popen((PY, "-c", "pass"), start_new_session=True)
        process.wait()
        native_process.kill_process_tree(process)

    def test_terminate_lets_the_group_handle_sigterm(self):
        # The handler writes with os.write: print() there can hit stdout's buffer
        # lock still held by the main thread's print and die with a reentrant
        # call error (seen on Linux in about 1 of 60 runs).
        code = (
            "import os, signal, time\n"
            "signal.signal(signal.SIGTERM, lambda *_: (os.write(1, b'saved\\n'), os._exit(0)))\n"
            "print('ready', flush=True)\n"
            "time.sleep(30)\n"
        )
        process = native_process.subprocess.Popen(
            (PY, "-c", code), stdout=native_process.subprocess.PIPE, start_new_session=True
        )
        self.addCleanup(process.stdout.close)
        self.addCleanup(lambda: process.poll() is None and (process.kill(), process.wait()))
        self.assertEqual(process.stdout.readline(), b"ready\n")
        native_process.terminate_process_tree(process)
        self.assertEqual(process.stdout.readline(), b"saved\n")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_leader_fallback_when_the_group_refuses(self):
        process = mock.Mock(pid=424242)
        process.poll.return_value = None
        with mock.patch.object(native_process.os, "killpg", side_effect=PermissionError):
            native_process.kill_process_tree(process)
        process.kill.assert_called_once_with()


class ExecutablePathTest(unittest.TestCase):
    def test_posix_paths(self):
        for path, expected in (
            ("/usr/bin/open", True),
            ("/opt/homebrew/bin/signal-cli", True),
            ("open", False),
            ("./open", False),
            ("bin/open", False),
            ("", False),
            ("/usr/bin/o\0pen", False),
            ("/usr/bin/open\n", False),
            (None, False),
            ("C:\\Windows\\System32\\taskkill.exe", False),
        ):
            with self.subTest(path=path):
                self.assertIs(native_process.absolute_executable(path, system="linux"), expected)
                self.assertIs(native_process.absolute_executable(path, system="darwin"), expected)

    def test_windows_paths_are_drive_qualified_and_never_batch_files(self):
        for path, expected in (
            ("C:\\Program Files\\nodejs\\node.exe", True),
            ("c:/tools/java/bin/java.exe", True),
            ("D:\\signal-cli\\bin\\signal-cli.com", True),
            ("\\Program Files\\nodejs\\node.exe", False),
            ("/usr/bin/open", False),
            ("C:node.exe", False),
            ("node.exe", False),
            ("\\\\server\\share\\node.exe", False),
            ("//server/share/node.exe", False),
            ("\\\\?\\C:\\tools\\node.exe", False),
            ("\\\\.\\C:\\tools\\node.exe", False),
            ("C:\\tools\\node.exe:stream", False),
            ("C:\\signal-cli\\bin\\signal-cli.bat", False),
            ("C:\\signal-cli\\bin\\signal-cli.BAT", False),
            ("C:\\npm\\npm.cmd", False),
            ("C:\\npm\\npm.cmd.", False),
            ("C:\\npm\\npm.cmd  ", False),
            ('C:\\a"b\\node.exe', False),
        ):
            with self.subTest(path=path):
                self.assertIs(native_process.absolute_executable(path, system="win32"), expected)


class PosixEnvironmentTest(unittest.TestCase):
    def build(self, *args, system="linux", **kwargs):
        with mock.patch.dict(
            os.environ,
            {
                "BRANESPACE_TEST_SECRET": "must-not-leak",
                "JAVA_TOOL_OPTIONS": "-javaagent:/tmp/evil.jar",
                "NODE_OPTIONS": "--require /tmp/evil.js",
                "LD_PRELOAD": "/tmp/evil.so",
                "DYLD_INSERT_LIBRARIES": "/tmp/evil.dylib",
                "HTTPS_PROXY": "http://proxy.invalid",
                "JAVA_HOME": "/opt/jdk-21",
            },
        ):
            return closed_environment(*args, system=system, **kwargs)

    def test_exactly_path_home_tmpdir_and_lang(self):
        environment = self.build(("/opt/homebrew/bin",))
        self.assertEqual(
            environment,
            {
                "PATH": "/opt/homebrew/bin:/usr/bin:/bin",
                "HOME": str(Path.home()),
                "TMPDIR": tempfile.gettempdir(),
                "LANG": "C.UTF-8",
            },
        )

    def test_macos_keeps_its_locale(self):
        self.assertEqual(self.build(system="darwin")["LANG"], "en_US.UTF-8")
        self.assertEqual(self.build(system="darwin")["PATH"], "/usr/bin:/bin")

    def test_duplicate_directories_collapse(self):
        environment = self.build(("/usr/bin", "/opt/a", "/opt/a"))
        self.assertEqual(environment["PATH"], "/usr/bin:/opt/a:/bin")

    def test_directories_that_would_split_or_escape_path_are_refused(self):
        for directory in ("relative/bin", "", "/opt/a:/tmp/evil", "/opt/\0", "/opt/a\n", None):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                self.build((directory,))

    def test_java_home_passes_only_on_request(self):
        self.assertNotIn("JAVA_HOME", self.build())
        self.assertEqual(self.build(java_home=True)["JAVA_HOME"], "/opt/jdk-21")
        with mock.patch.dict(os.environ, {"JAVA_HOME": "jdk"}):
            self.assertNotIn("JAVA_HOME", closed_environment(java_home=True, system="linux"))


class HomeFallbackTest(unittest.TestCase):
    def test_a_missing_home_is_omitted_instead_of_failing(self):
        with mock.patch.object(native_process.Path, "home", side_effect=RuntimeError("no home")):
            environment = native_process.closed_environment(system="linux")
        self.assertNotIn("HOME", environment)
        self.assertEqual(environment["PATH"], "/usr/bin:/bin")
        self.assertIn("TMPDIR", environment)


if __name__ == "__main__":
    unittest.main()
