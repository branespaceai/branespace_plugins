"""signal-cli discovery, version floor, pinning and its fixed command lines, per OS."""

from __future__ import annotations

import contextlib
import ntpath
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from signal_channel import native_process, native_setup, signal_cli
from signal_channel.native_process import ProcessResult, absolute_executable
from signal_channel.signal_cli import SignalCli, SignalCliUnavailable
from signal_channel.stdio_transport import LineTransport
from tests.doubles import NUMBER, isolated_state

JAVA = "C:\\Program Files\\Java\\jdk-25\\bin\\java.exe"
RELEASE = "C:\\Tools\\signal-cli-0.14.8"
SCRIPT = RELEASE + "\\bin\\signal-cli.bat"
LAUNCHER = (
    JAVA,
    "--enable-native-access=ALL-UNNAMED",
    "-classpath",
    RELEASE + "\\lib\\*",
    "org.asamk.signal.Main",
)
DATA = "C:\\Users\\ada\\AppData\\Local\\Branespace\\Signal\\devices\\" + "f" * 32
DIGEST = "sha256:" + "b" * 64
RELEASE_JARS = ("signal-cli-0.14.8.jar", "libsignal-cli-0.14.8.jar", "libsignal-client-0.76.0.jar")
WINDOWS_ENVIRON = {
    "SYSTEMROOT": "C:\\Windows",
    "USERPROFILE": "C:\\Users\\ada",
    "LOCALAPPDATA": "C:\\Users\\ada\\AppData\\Local",
    "TEMP": "C:\\Users\\ada\\AppData\\Local\\Temp",
    "JAVA_HOME": "C:\\Program Files\\Java\\jdk-25",
    "JAVA_TOOL_OPTIONS": "-javaagent:C:\\evil.jar",
    "JDK_JAVA_OPTIONS": "-javaagent:C:\\evil.jar",
    "HTTPS_PROXY": "http://proxy.invalid:8080",
    "PATH": ";".join(
        (
            "bin",
            "\\\\server\\share\\bin",
            "%JAVA_HOME%\\bin",
            '"' + RELEASE + '\\bin"',
            "C:\\Windows\\System32",
        )
    ),
}


def without(name, environ=WINDOWS_ENVIRON):
    return {key: value for key, value in environ.items() if key != name}


class FakeWindows:
    """A described Windows disk and Java; --version runs are recorded, never started."""

    def __init__(
        self, *, files=(JAVA, SCRIPT), folders=(RELEASE + "\\lib",), output=None, libraries=None
    ):
        self.files = {path.lower(): path for path in files}
        self.folders = {path.lower() for path in folders}
        # Each release's lib folder holds its own signal-cli jar and its dependencies.
        self.libraries = {
            folder.lower(): names
            for folder, names in (libraries or {RELEASE + "\\lib": RELEASE_JARS}).items()
        }
        self.output = b"signal-cli 0.14.8\r\n" if output is None else output
        self.runs = []

    def regular_file(self, path):
        return self.files.get(path.lower())

    def is_directory(self, path):
        return path.lower() in self.folders

    def library_names(self, path):
        return self.libraries.get(path.lower(), ())

    def run(self, argv, **options):
        self.runs.append((argv, options))
        return ProcessResult(0, self.output)

    @contextlib.contextmanager
    def active(self, environ=WINDOWS_ENVIRON):
        signal_cli._versions.clear()
        try:
            with (
                patch.object(signal_cli, "_system", return_value="win32"),
                patch.dict(os.environ, environ, clear=True),
                patch.object(signal_cli, "_regular_file", self.regular_file),
                patch.object(signal_cli, "_is_directory", self.is_directory),
                patch.object(signal_cli, "_library_names", self.library_names),
                patch.object(signal_cli, "_stat_key", lambda path: (path,)),
                patch.object(signal_cli, "_digest", lambda path: DIGEST),
                patch.object(signal_cli, "run_bounded", self.run),
            ):
                yield
        finally:
            signal_cli._versions.clear()


class SignalCliTests(unittest.TestCase):
    def test_a_supported_version_is_found_and_pinned(self):
        with isolated_state() as root:
            cli, too_old = signal_cli.find()
            self.assertIsNone(too_old)
            self.assertEqual((cli.path, cli.label), (str(root / "bin" / "signal-cli"), "0.14.8"))
            self.assertEqual((cli.command, cli.executable), ((cli.path,), cli.path))
            self.assertTrue(cli.digest.startswith("sha256:"))
            self.assertEqual(signal_cli.find()[0].digest, cli.digest)
            settings = {"cli_path": cli.path, "cli_digest": cli.digest}
            self.assertEqual(signal_cli.require_identity(settings).path, cli.path)
            with open(cli.path, "a") as stream:
                stream.write("# changed\n")
            with self.assertRaises(SignalCliUnavailable):
                signal_cli.require_identity(settings)

    def test_old_unparseable_and_missing_versions(self):
        with isolated_state(version="signal-cli 0.13.9"):
            self.assertEqual(signal_cli.find(), (None, (0, 13, 9)))
        for version in ("signal-cli", "other 0.14.8", "signal-cli 0.14.8 extra words"):
            with self.subTest(version=version), isolated_state(version=version):
                self.assertEqual(signal_cli.find(), (None, None))
        with isolated_state(installed=False):
            self.assertEqual(signal_cli.find(), (None, None))
            with self.assertRaises(SignalCliUnavailable):
                signal_cli.require_identity({"cli_path": "/x", "cli_digest": "sha256:0"})
        with isolated_state(version="signal-cli 0.15.0-SNAPSHOT"):
            self.assertEqual(signal_cli.find()[0].label, "0.15.0")

    def test_candidates_are_resolved_regular_files_within_the_size_bound(self):
        with isolated_state() as root:
            cli = root / "bin" / "signal-cli"
            link = root / "bin" / "link"
            link.symlink_to(cli)
            empty = root / "bin" / "empty"
            empty.touch()
            self.assertEqual(signal_cli._regular_file(str(link)), str(cli))
            for path in (root / "bin", empty, root / "missing", "\0"):
                with self.subTest(path=str(path)):
                    self.assertIsNone(signal_cli._regular_file(str(path)))
            self.assertTrue(signal_cli._is_directory(str(root / "bin")))
            self.assertFalse(signal_cli._is_directory(str(cli)))
            self.assertFalse(signal_cli._is_directory(str(root / "missing")))

    def test_version_lines_end_with_the_platform_separator(self):
        for text in ("signal-cli 0.14.8", "signal-cli 0.14.8\n", "signal-cli 0.14.8\r\n"):
            with self.subTest(text=text):
                self.assertIsNotNone(signal_cli._VERSION.fullmatch(text))
        for text in ("signal-cli 0.14.8\r", "signal-cli 0.14.8\n\n", "signal-cli 0.14.8\r\n\r\n"):
            with self.subTest(text=text):
                self.assertIsNone(signal_cli._VERSION.fullmatch(text))

    def test_command_lines_are_fixed_and_never_trust_changed_identities(self):
        with isolated_state() as root:
            cli, _ = signal_cli.find()
            data = root / "data"
            link = signal_cli.link_command(cli, data)
            session = signal_cli.session_command(cli, data, NUMBER)
            for command in (link, session):
                self.assertEqual(
                    command[:6],
                    (
                        cli.path,
                        "--data-dir",
                        str(data),
                        "--scrub-log",
                        "--trust-new-identities",
                        "on-first-use",
                    ),
                )
                self.assertNotIn("always", command)
            self.assertEqual(link[6:], ("jsonRpc", "--receive-mode", "manual"))
            self.assertEqual(session[6:9], ("-a", NUMBER, "jsonRpc"))
            for flag in (
                "--ignore-attachments",
                "--ignore-stories",
                "--ignore-avatars",
                "--ignore-stickers",
            ):
                self.assertIn(flag, session)


class PosixDiscoveryTests(unittest.TestCase):
    def candidates(self, system, which):
        with (
            patch.object(signal_cli, "_system", return_value=system),
            patch.object(signal_cli.shutil, "which", return_value=which),
        ):
            return list(signal_cli._candidates())

    def test_macos_looks_in_homebrew_then_path(self):
        self.assertEqual(
            self.candidates("darwin", "/Users/ada/bin/signal-cli"),
            [
                "/opt/homebrew/bin/signal-cli",
                "/usr/local/bin/signal-cli",
                "/Users/ada/bin/signal-cli",
            ],
        )

    def test_linux_looks_in_linuxbrew_then_path_then_the_native_build(self):
        self.assertEqual(
            self.candidates("linux", "/usr/bin/signal-cli"),
            [
                "/home/linuxbrew/.linuxbrew/bin/signal-cli",
                "/usr/bin/signal-cli",
                "/usr/local/bin/signal-cli",
                "/opt/signal-cli",
            ],
        )

    def test_a_relative_path_entry_is_never_used(self):
        for system in ("darwin", "linux"):
            with self.subTest(system=system):
                self.assertNotIn("bin/signal-cli", self.candidates(system, "bin/signal-cli"))
                self.assertNotIn(None, self.candidates(system, None))

    def test_the_environment_is_closed_and_java_home_passes_only_off_macos(self):
        inherited = {
            "PATH": "/evil:/usr/bin",
            "HOME": "/home/ada",
            "JAVA_HOME": "/usr/lib/jvm/java-25",
            "JAVA_TOOL_OPTIONS": "-javaagent:/tmp/evil.jar",
            "JDK_JAVA_OPTIONS": "-javaagent:/tmp/evil.jar",
            "HTTPS_PROXY": "http://proxy.invalid:8080",
            "LD_PRELOAD": "/tmp/evil.so",
        }
        for system, keys, language in (
            ("darwin", {"PATH", "HOME", "TMPDIR", "LANG"}, "en_US.UTF-8"),
            ("linux", {"PATH", "HOME", "TMPDIR", "LANG", "JAVA_HOME"}, "C.UTF-8"),
        ):
            with (
                self.subTest(system=system),
                patch.dict(os.environ, inherited, clear=True),
                patch.object(signal_cli, "_system", return_value=system),
            ):
                env = signal_cli.environment("/opt/signal-cli-0.14.8/bin/signal-cli")
                self.assertEqual(set(env), keys)
                self.assertEqual(env["PATH"], "/opt/signal-cli-0.14.8/bin:/usr/bin:/bin")
                self.assertEqual(env["LANG"], language)
                if "JAVA_HOME" in keys:
                    self.assertEqual(env["JAVA_HOME"], inherited["JAVA_HOME"])
        with (
            patch.dict(os.environ, {"JAVA_HOME": "jvm/java-25"}, clear=True),
            patch.object(signal_cli, "_system", return_value="linux"),
        ):
            self.assertNotIn("JAVA_HOME", signal_cli.environment("/opt/signal-cli"))


class HomeFallbackTests(unittest.TestCase):
    """Ported from the portable reference: a missing home is omitted, never a failure."""

    def test_a_missing_home_is_omitted_instead_of_failing(self):
        for error in (RuntimeError("no home"), KeyError("HOME"), OSError("no passwd entry")):
            with (
                self.subTest(error=error),
                patch.object(native_process.Path, "home", side_effect=error),
            ):
                environment = native_process.closed_environment(system="linux")
                self.assertNotIn("HOME", environment)
                self.assertEqual(environment["PATH"], "/usr/bin:/bin")
                self.assertIn("TMPDIR", environment)

    def test_signal_cli_starts_without_a_home_rather_than_failing(self):
        with (
            patch.dict(os.environ, {"JAVA_HOME": "/usr/lib/jvm/java-25"}, clear=True),
            patch.object(signal_cli, "_system", return_value="linux"),
            patch.object(native_process.Path, "home", side_effect=RuntimeError("no home")),
        ):
            env = signal_cli.environment("/opt/signal-cli-0.14.8/bin/signal-cli")
        self.assertEqual(set(env), {"PATH", "TMPDIR", "LANG", "JAVA_HOME"})


class WindowsLauncherTests(unittest.TestCase):
    """Windows runs java.exe with signal-cli's main class; its .bat is never started."""

    def test_the_bat_on_path_is_pinned_and_java_runs_the_main_class(self):
        disk = FakeWindows()
        with disk.active():
            cli, too_old = signal_cli.find()
            self.assertIsNone(too_old)
            self.assertEqual((cli.path, cli.label), (SCRIPT, "0.14.8"))
            self.assertEqual((cli.launcher, cli.executable), (LAUNCHER, JAVA))
            [(argv, options)] = disk.runs
            self.assertEqual(argv, LAUNCHER + ("--version",))
            self.assertEqual((options["timeout"], options["limit"]), (20, 4096))
            env = options["environment"]
            self.assertEqual(
                env["PATH"], ntpath.dirname(JAVA) + ";C:\\Windows\\System32;C:\\Windows"
            )
            self.assertEqual(env["JAVA_HOME"], WINDOWS_ENVIRON["JAVA_HOME"])
            for name in ("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "HTTPS_PROXY"):
                self.assertNotIn(name, env)
            settings = {"cli_path": cli.path, "cli_digest": cli.digest}
            self.assertEqual(signal_cli.require_identity(settings).launcher, LAUNCHER)
            session = signal_cli.session_command(cli, Path(DATA), NUMBER)
            self.assertEqual(session[: len(LAUNCHER)], LAUNCHER)
            self.assertEqual(session[len(LAUNCHER) : len(LAUNCHER) + 2], ("--data-dir", DATA))
            self.assertEqual(signal_cli.link_command(cli, Path(DATA))[-1], "manual")
        self.assertEqual(len(disk.runs), 1)  # memoized per pinned file and command

    def test_the_windows_transport_accepts_java_and_refuses_the_bat(self):
        cli = SignalCli(SCRIPT, DIGEST, (0, 14, 8), LAUNCHER)
        command = signal_cli.session_command(cli, Path(DATA), NUMBER)
        self.assertTrue(absolute_executable(command[0], system="win32"))
        self.assertFalse(absolute_executable(SCRIPT, system="win32"))
        with patch.object(native_process, "_system", return_value="win32"):
            options = dict(cwd=DATA, env={}, max_line=64, on_line=print, on_lost=print)
            LineTransport(command, **options)  # construction is inert and validates argv
            with self.assertRaises(ValueError):
                LineTransport((SCRIPT,) + command[len(LAUNCHER) :], **options)

    def test_wildcards_never_reach_java_after_the_main_class(self):
        cli = SignalCli(SCRIPT, DIGEST, (0, 14, 8), LAUNCHER)
        for account in ("+4201*", "+4201?"):
            with self.subTest(account=account), self.assertRaises(SignalCliUnavailable):
                signal_cli.session_command(cli, Path(DATA), account)
        posix = SignalCli("/opt/signal-cli", DIGEST, (0, 14, 8))
        self.assertEqual(signal_cli.session_command(posix, Path("/d"), "+1*")[7], "+1*")

    def test_java_comes_from_an_absolute_java_home_then_path(self):
        on_path = "C:\\Java\\bin\\java.exe"
        environ = {**WINDOWS_ENVIRON, "PATH": "C:\\Java\\bin;" + RELEASE + "\\bin"}
        for home, files, expected in (
            (WINDOWS_ENVIRON["JAVA_HOME"], (JAVA, on_path), JAVA),
            ("Java\\jdk-25", (JAVA, on_path), on_path),  # a relative JAVA_HOME is ignored
            ("C:\\Empty", (on_path,), on_path),  # no bin\java.exe there
            (None, (on_path,), on_path),
            (None, (), None),
        ):
            with self.subTest(home=home, expected=expected):
                values = without("JAVA_HOME", environ)
                if home is not None:
                    values["JAVA_HOME"] = home
                with FakeWindows(files=files).active(values):
                    self.assertEqual(signal_cli.find_java(), expected)

    def test_without_java_nothing_runs_and_nothing_is_found(self):
        disk = FakeWindows(files=(SCRIPT,))
        with disk.active(without("JAVA_HOME")):
            self.assertEqual(signal_cli.find(), (None, None))
            self.assertIsNone(signal_cli.find_java())
        self.assertEqual(disk.runs, [])

    def test_only_a_release_layout_on_a_drive_path_is_accepted(self):
        loose = "C:\\Scripts\\signal-cli.bat"
        for files, folders, path in (
            ((JAVA, loose), (RELEASE + "\\lib", "C:\\lib"), "C:\\Scripts"),  # not in bin
            ((JAVA, SCRIPT), (), RELEASE + "\\bin"),  # no lib folder
            ((JAVA, SCRIPT), (RELEASE + "\\lib",), "\\\\server\\share\\bin"),  # UNC
            ((JAVA, SCRIPT), (RELEASE + "\\lib",), "Tools\\signal-cli-0.14.8\\bin"),  # relative
        ):
            with self.subTest(path=path):
                disk = FakeWindows(files=files, folders=folders)
                with disk.active({**WINDOWS_ENVIRON, "PATH": path}):
                    self.assertEqual(signal_cli.find(), (None, None))
                self.assertEqual(disk.runs, [])

    def test_old_and_unidentified_releases_on_windows(self):
        for output, expected in (
            (b"signal-cli 0.13.9\r\n", (None, (0, 13, 9))),
            (b"Error: UnsupportedClassVersionError\r\n", (None, None)),
        ):
            with self.subTest(output=output), FakeWindows(output=output).active():
                self.assertEqual(signal_cli.find(), expected)


class MixedReleaseTests(unittest.TestCase):
    """Windows: lib\\* would load releases extracted over each other in an unspecified order."""

    OTHER = "C:\\Tools\\signal-cli-0.14.9"

    def test_a_lib_folder_with_two_signal_cli_jars_is_refused_before_java_runs(self):
        for jars in (
            ("signal-cli-0.14.7.jar", "signal-cli-0.14.8.jar"),
            ("SIGNAL-CLI-0.14.7.JAR", "signal-cli-0.14.8.jar"),  # Windows names ignore case
        ):
            disk = FakeWindows(libraries={RELEASE + "\\lib": RELEASE_JARS[1:] + jars})
            with self.subTest(jars=jars), disk.active():
                with self.assertRaises(SignalCliUnavailable) as caught:
                    signal_cli.find()
                self.assertEqual(str(caught.exception), "mixed_signal_cli_releases")
                with self.assertRaises(SignalCliUnavailable):
                    signal_cli.require_identity({"cli_path": SCRIPT, "cli_digest": DIGEST})
            self.assertEqual(disk.runs, [])

    def test_only_signal_cli_jars_count_and_a_later_mixed_release_is_never_reached(self):
        one = FakeWindows(
            libraries={RELEASE + "\\lib": RELEASE_JARS + ("libsignal-cli-0.14.7.jar",)}
        )
        with one.active():
            self.assertEqual(signal_cli.find()[0].path, SCRIPT)
        mixed = ("signal-cli-0.14.8.jar", "signal-cli-0.14.9.jar")
        disk = FakeWindows(
            files=(JAVA, SCRIPT, self.OTHER + "\\bin\\signal-cli.bat"),
            folders=(RELEASE + "\\lib", self.OTHER + "\\lib"),
            libraries={RELEASE + "\\lib": RELEASE_JARS, self.OTHER + "\\lib": mixed},
        )
        path = RELEASE + "\\bin;" + self.OTHER + "\\bin"
        with disk.active({**WINDOWS_ENVIRON, "PATH": path}):
            self.assertEqual(signal_cli.find()[0].path, SCRIPT)
        with disk.active({**WINDOWS_ENVIRON, "PATH": self.OTHER + "\\bin;" + RELEASE + "\\bin"}):
            with self.assertRaises(SignalCliUnavailable):
                signal_cli.find()

    def test_a_mixed_release_behind_an_old_one_is_refused_without_blaming_the_first(self):
        disk = FakeWindows(
            files=(JAVA, SCRIPT, self.OTHER + "\\bin\\signal-cli.bat"),
            folders=(RELEASE + "\\lib", self.OTHER + "\\lib"),
            libraries={
                RELEASE + "\\lib": RELEASE_JARS,
                self.OTHER + "\\lib": ("signal-cli-0.14.8.jar", "signal-cli-0.14.9.jar"),
            },
            output=b"signal-cli 0.13.0\r\n",
        )
        environ = {**WINDOWS_ENVIRON, "PATH": RELEASE + "\\bin;" + self.OTHER + "\\bin"}
        with (
            isolated_state(),
            disk.active(environ),
            patch.object(native_setup.NativeAccess, "system", return_value="win32"),
        ):
            with self.assertRaises(SignalCliUnavailable):
                signal_cli.find()
            result = native_setup.inspect_setup()
        # Java ran only for the old release first on PATH, never for the mixed one.
        self.assertEqual({argv[3] for argv, _ in disk.runs}, {RELEASE + "\\lib\\*"})
        [check] = [item for item in result["checks"] if item["id"] == "signal_cli"]
        self.assertIn("more than one signal-cli jar", check["detail"])
        self.assertNotIn("first", check["detail"])

    def test_an_unreadable_lib_folder_is_no_release(self):
        disk = FakeWindows()
        with disk.active(), patch.object(signal_cli, "_library_names", return_value=None):
            self.assertEqual(signal_cli.find(), (None, None))
        self.assertEqual(disk.runs, [])

    def test_lib_folder_names_are_read_within_a_bound(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("signal-cli-0.14.8.jar", "libsignal-client-0.76.0.jar"):
                Path(folder, name).touch()
            self.assertEqual(
                sorted(signal_cli._library_names(folder)),
                ["libsignal-client-0.76.0.jar", "signal-cli-0.14.8.jar"],
            )
            with patch.object(signal_cli, "_MAX_LIBRARY_ENTRIES", 1):
                self.assertIsNone(signal_cli._library_names(folder))
            self.assertIsNone(signal_cli._library_names(os.path.join(folder, "missing")))
            self.assertIsNone(signal_cli._library_names("\0"))

    def test_setup_reports_a_mixed_release_with_the_fix(self):
        jars = RELEASE_JARS + ("signal-cli-0.14.7.jar",)
        disk = FakeWindows(libraries={RELEASE + "\\lib": jars})
        with (
            isolated_state(),
            disk.active(),
            patch.object(native_setup.NativeAccess, "system", return_value="win32"),
        ):
            result = native_setup.inspect_setup()
            refused = native_setup.perform_setup_action("link_device", "")
        self.assertEqual(result["helper_state"], "incompatible")
        [check] = [item for item in result["checks"] if item["id"] == "signal_cli"]
        self.assertEqual(check["state"], "action_required")
        self.assertIn("Extract each release into its own folder", check["detail"])
        self.assertFalse(any(action["available"] for action in result["actions"]))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "setup_changed"))
        self.assertEqual(disk.runs, [])


if __name__ == "__main__":
    unittest.main()
