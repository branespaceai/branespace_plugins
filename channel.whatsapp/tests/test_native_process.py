"""The bounded runner and closed environments: real POSIX children, Windows through doubles.

On Windows branches the children are real POSIX processes started by a Popen
double that records the Windows arguments, so pipes, deadlines and kills are real.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.doubles import (
    PY,
    REAL_POPEN,
    WINDOWS_ENVIRON,
    WINDOWS_PYTHON,
    FakeMsvcrt,
    WindowsProcesses,
    alive,
    kill_quietly,
    read_pid,
    wait_dead,
)
from whatsapp_channel import native_process
from whatsapp_channel.native_process import (
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    ProcessUnavailable,
    closed_environment,
    run_bounded,
)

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


TASKKILL = "C:\\Windows\\System32\\taskkill.exe"
SLEEPER = """
import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
with open(sys.argv[1] + ".tmp", "w") as record:
    record.write(f"{child.pid}\\n")
os.replace(sys.argv[1] + ".tmp", sys.argv[1])
time.sleep(60)
"""


@contextlib.contextmanager
def windows(processes: WindowsProcesses, environ=WINDOWS_ENVIRON):
    msvcrt = FakeMsvcrt()
    with (
        mock.patch.object(native_process, "_system", return_value="win32"),
        mock.patch.object(native_process, "msvcrt", msvcrt),
        mock.patch.dict(os.environ, environ, clear=True),
        mock.patch.object(native_process.subprocess, "Popen", processes.popen),
        mock.patch.object(native_process.subprocess, "run", processes.run),
    ):
        yield msvcrt


@unittest.skipIf(os.name != "posix", "Windows doubles drive real POSIX children")
class WindowsRunTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.record = Path(folder.name) / "pid"

    def test_child_gets_a_new_process_group_and_no_window(self):
        processes = WindowsProcesses()
        with windows(processes) as msvcrt:
            result = run_bounded((WINDOWS_PYTHON, "-c", "print('hi')"), input=b"x")
        self.assertEqual(result.stdout, b"hi\n")
        ((argv, options),) = processes.spawned
        self.assertEqual(argv[0], WINDOWS_PYTHON)
        self.assertEqual(options["creationflags"], CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW)
        self.assertEqual(options["creationflags"], 0x08000200)
        self.assertIs(options["close_fds"], True)
        self.assertNotIn("start_new_session", options)
        # stdin, stdout and stderr all switch to binary mode.
        self.assertEqual([call[0] for call in msvcrt.calls], ["setmode"] * 3)
        self.assertEqual({call[2] for call in msvcrt.calls}, {getattr(os, "O_BINARY", 0x8000)})
        # An exited child has no findable tree: no taskkill afterwards.
        self.assertEqual(processes.taskkills, [])

    def test_timeout_kills_the_tree_with_absolute_taskkill(self):
        processes = WindowsProcesses()
        started = time.monotonic()
        with windows(processes), self.assertRaises(ProcessUnavailable) as caught:
            run_bounded((WINDOWS_PYTHON, "-c", SLEEPER, str(self.record)), timeout=1.5)
        self.assertEqual(caught.exception.code, "process_timeout")
        self.assertLess(time.monotonic() - started, 4.5)
        ((command, options),) = processes.taskkills
        leader = processes.spawned[0]
        self.assertEqual(command[0], TASKKILL)
        self.assertEqual(command[1:3], ("/PID", command[2]))
        self.assertEqual(command[3:], ("/T", "/F"))
        self.assertTrue(command[2].isdigit())
        self.assertEqual(options["timeout"], 5)
        self.assertEqual(options["creationflags"], CREATE_NO_WINDOW)
        self.assertEqual(options["env"]["SYSTEMROOT"], "C:\\Windows")
        self.assertNotIn("BRANESPACE_TEST_SECRET", options["env"])
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertIsNot(options.get("shell"), True)
        self.assertEqual(leader[0][0], WINDOWS_PYTHON)
        pid = read_pid(self.record)
        self.addCleanup(kill_quietly, pid)
        self.assertTrue(wait_dead(pid))

    def test_failed_taskkill_falls_back_to_killing_the_child(self):
        processes = WindowsProcesses(taskkill_code=128, taskkill_kills=False)
        with windows(processes), self.assertRaises(ProcessUnavailable):
            run_bounded((WINDOWS_PYTHON, "-c", SLEEPER, str(self.record)), timeout=1)
        self.assertEqual(len(processes.taskkills), 1)
        pid = read_pid(self.record)
        # Popen.kill ended the child alone; the grandchild shows the Windows gap.
        self.assertTrue(alive(pid))
        kill_quietly(pid)
        self.assertTrue(wait_dead(pid))

    def test_taskkill_errors_and_missing_system_root_fall_back(self):
        for error, environ in (
            (FileNotFoundError(2, "missing"), WINDOWS_ENVIRON),
            (subprocess.TimeoutExpired("taskkill", 5), WINDOWS_ENVIRON),
            (None, {k: v for k, v in WINDOWS_ENVIRON.items() if k != "SystemRoot"}),
            (None, {**WINDOWS_ENVIRON, "SystemRoot": "\\\\server\\share"}),
        ):
            with self.subTest(error=error, root=environ.get("SystemRoot")):
                processes = WindowsProcesses(taskkill_error=error, taskkill_kills=False)
                started = time.monotonic()
                with windows(processes, environ), self.assertRaises(ProcessUnavailable):
                    run_bounded((WINDOWS_PYTHON, "-c", "import time; time.sleep(30)"), timeout=1)
                self.assertLess(time.monotonic() - started, 4.5)
                self.assertEqual(len(processes.taskkills), 0 if error is None else 1)

    def test_windows_rules_refuse_posix_and_batch_paths(self):
        processes = WindowsProcesses()
        with windows(processes):
            for argv in (("/usr/bin/python3",), ("C:\\tools\\run.bat",), ("python.exe",)):
                with self.subTest(argv=argv), self.assertRaises(ValueError):
                    run_bounded(argv)
            with self.assertRaises(ValueError):
                run_bounded((WINDOWS_PYTHON,), cwd="/tmp")
        self.assertEqual(processes.spawned, [])


class WindowsEnvironmentTest(unittest.TestCase):
    def build(self, environ=WINDOWS_ENVIRON, *args, **kwargs):
        with mock.patch.dict(os.environ, environ, clear=True):
            return closed_environment(*args, system="win32", **kwargs)

    def test_closed_block_names_only_system_and_profile_values(self):
        environment = self.build(WINDOWS_ENVIRON, ("C:\\Program Files\\nodejs",))
        self.assertEqual(
            environment,
            {
                "APPDATA": "C:\\Users\\ada\\AppData\\Roaming",
                "COMSPEC": "C:\\Windows\\System32\\cmd.exe",
                "LOCALAPPDATA": "C:\\Users\\ada\\AppData\\Local",
                "PATH": "C:\\Program Files\\nodejs;C:\\Windows\\System32;C:\\Windows",
                "PATHEXT": ".COM;.EXE;.BAT;.CMD",
                "SYSTEMROOT": "C:\\Windows",
                "TEMP": "C:\\Users\\ada\\AppData\\Local\\Temp",
                "TMP": "C:\\Users\\ada\\AppData\\Local\\Temp",
                "USERPROFILE": "C:\\Users\\ada",
                "WINDIR": "C:\\Windows",
            },
        )
        self.assertEqual(list(environment), sorted(environment, key=str.upper))

    def test_invalid_inherited_values_are_dropped_not_trusted(self):
        environment = self.build(
            {
                "SYSTEMROOT": "C:\\Windows",
                "LOCALAPPDATA": "AppData\\Local",
                "APPDATA": "\\\\server\\profile",
                "TEMP": "C:\\Temp;C:\\evil",
                "PATHEXT": ".EXE;& calc",
                "COMSPEC": "cmd.exe",
            }
        )
        self.assertEqual(environment["COMSPEC"], "C:\\Windows\\System32\\cmd.exe")
        self.assertEqual(environment["WINDIR"], "C:\\Windows")
        for name in ("LOCALAPPDATA", "APPDATA", "TEMP", "PATHEXT", "USERPROFILE"):
            self.assertNotIn(name, environment)
        self.assertEqual(environment["PATH"], "C:\\Windows\\System32;C:\\Windows")

    def test_without_system_root_nothing_is_invented(self):
        environment = self.build({"USERPROFILE": "C:\\Users\\ada"})
        self.assertEqual(environment, {"USERPROFILE": "C:\\Users\\ada"})

    def test_directories_must_be_drive_paths_without_separators(self):
        for directory in ("relative\\bin", "/usr/bin", "C:\\a;C:\\b", "\\\\server\\bin", "C:bin"):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                self.build(WINDOWS_ENVIRON, (directory,))

    def test_path_entries_are_deduplicated_case_insensitively(self):
        environment = self.build(WINDOWS_ENVIRON, ("C:\\WINDOWS\\system32", "C:\\Tools"))
        self.assertEqual(environment["PATH"], "C:\\WINDOWS\\system32;C:\\Tools;C:\\Windows")

    def test_java_home_only_when_asked_and_drive_qualified(self):
        with_java = {**WINDOWS_ENVIRON, "JAVA_HOME": "C:\\Program Files\\Java\\jdk-21"}
        self.assertNotIn("JAVA_HOME", self.build(with_java))
        self.assertEqual(
            self.build(with_java, java_home=True)["JAVA_HOME"], "C:\\Program Files\\Java\\jdk-21"
        )
        unc = {**WINDOWS_ENVIRON, "JAVA_HOME": "\\\\server\\jdk"}
        self.assertNotIn("JAVA_HOME", self.build(unc, java_home=True))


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
