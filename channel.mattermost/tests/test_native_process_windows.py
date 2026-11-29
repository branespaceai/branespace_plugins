"""Windows branches of the runner and environment, driven through injected doubles.

The children are real POSIX processes started by a Popen double that records
the Windows arguments, so pipes, deadlines and kills are real here as well.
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

from mattermost_channel import native_process
from mattermost_channel.native_process import (
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    ProcessUnavailable,
    closed_environment,
    run_bounded,
)
from tests.support import (
    WINDOWS_ENVIRON,
    WINDOWS_PYTHON,
    FakeMsvcrt,
    WindowsProcesses,
    alive,
    kill_quietly,
    read_pid,
    wait_dead,
)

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


if __name__ == "__main__":
    unittest.main()
