"""Helper identity with fixture executables and trees; nothing is installed."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.doubles import IDENTITY, WINDOWS_ENVIRON, isolated_state
from whatsapp_channel import helper, native_process
from whatsapp_channel.helper import HelperUnavailable
from whatsapp_channel.native_process import ProcessResult


def executable(path: Path, output: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\necho {output}\n")
    path.chmod(0o755)
    return path


class TreeDigestTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "tree"
        (self.root / "node_modules" / "pkg").mkdir(parents=True)
        (self.root / "main.mjs").write_text("export {}\n")
        (self.root / "node_modules" / "pkg" / "index.js").write_text("module.exports = 1\n")
        os.symlink("../pkg/index.js", self.root / "node_modules" / "link")

    def tearDown(self):
        self._temporary.cleanup()

    def test_digest_is_stable_and_sensitive_to_every_fact(self):
        original = helper.tree_digest(self.root)
        self.assertEqual(helper.tree_digest(self.root), original)
        changes = (
            lambda: (self.root / "main.mjs").write_text("export {} // changed\n"),
            lambda: (self.root / "main.mjs").chmod(0o755),
            lambda: (
                os.remove(self.root / "node_modules" / "link"),
                os.symlink("elsewhere", self.root / "node_modules" / "link"),
            ),
            lambda: (self.root / "extra.js").write_text(""),
        )
        previous = original
        for change in changes:
            with self.subTest(change=change):
                change()
                current = helper.tree_digest(self.root)
                self.assertNotEqual(current, previous)
                previous = current

    def test_special_files_and_oversized_trees_fail_closed(self):
        os.mkfifo(self.root / "fifo")
        with self.assertRaises(HelperUnavailable):
            helper.tree_digest(self.root)
        os.remove(self.root / "fifo")
        with patch.object(helper, "_MAX_TREE_ENTRIES", 2), self.assertRaises(HelperUnavailable):
            helper.tree_digest(self.root)

    def test_a_windows_junction_is_never_followed(self):
        class Junction:
            path = str(self.root / "node_modules" / "escape")

            def is_junction(self):
                return True

            def is_symlink(self):
                return False

            def is_dir(self, *, follow_symlinks=True):
                return True

        class Listing(list):
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        with patch.object(helper.os, "scandir", return_value=Listing([Junction()])):
            with self.assertRaises(HelperUnavailable):
                helper.tree_digest(self.root)


class InstalledHelperTests(unittest.TestCase):
    def install_fixture(self, *, version=helper.BAILEYS_VERSION):
        directory = helper.helper_dir()
        package = directory / "node_modules" / "@whiskeysockets" / "baileys"
        package.mkdir(parents=True)
        for name in helper.HELPER_SOURCES:
            shutil.copyfile(helper.release_dir() / name, directory / name)
        (package / "package.json").write_text(json.dumps({"version": version}))
        return directory

    def test_only_this_releases_exact_sources_and_baileys_version_count(self):
        with isolated_state():
            self.assertIsNone(helper.installed_digest())
            directory = self.install_fixture()
            digest = helper.installed_digest()
            self.assertRegex(digest, r"sha256:[0-9a-f]{64}")
            (directory / "main.mjs").write_text("// modified helper\n")
            self.assertIsNone(helper.installed_digest())
        with isolated_state():
            self.install_fixture(version="7.0.0")
            self.assertIsNone(helper.installed_digest())

    def test_a_junction_install_folder_is_refused(self):
        # lstat reports a Windows junction as a plain directory.
        with isolated_state():
            directory = self.install_fixture()
            with patch.object(Path, "is_junction", lambda self: self == directory):
                with self.assertRaises(HelperUnavailable):
                    helper.installed_digest()
            self.assertRegex(helper.installed_digest(), r"sha256:[0-9a-f]{64}")

    def test_install_folder_is_named_by_the_release_sources(self):
        with isolated_state() as root:
            self.assertEqual(helper.helper_dir().parent, root / "helper")
            self.assertEqual(helper.helper_dir().name, helper.release_digest()[7:39])

    def test_install_refuses_without_npm(self):
        node = helper.Node("/fixture/node", "sha256:" + "a" * 64, (24, 16, 0))
        with isolated_state(), patch.object(helper, "npm_cli", return_value=None):
            self.assertEqual(helper.install(node), ("failed", "npm_missing"))


class NodeTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def test_first_supported_node_wins_and_old_versions_are_reported(self):
        old = executable(self.root / "old" / "bin" / "node", "v20.11.0")
        new = executable(self.root / "new" / "bin" / "node", "v24.16.0")
        with patch.object(helper, "_node_candidates", return_value=iter([old, new])):
            node, too_old = helper.find_node()
        self.assertEqual(
            (node.path, node.version, too_old), (str(new.resolve()), (24, 16, 0), (20, 11, 0))
        )
        self.assertRegex(node.digest, r"sha256:[0-9a-f]{64}")
        with patch.object(helper, "_node_candidates", return_value=iter([old])):
            self.assertEqual(helper.find_node(), (None, (20, 11, 0)))
        garbage = executable(self.root / "garbage" / "bin" / "node", "not-a-version")
        with patch.object(helper, "_node_candidates", return_value=iter([garbage])):
            self.assertEqual(helper.find_node(), (None, None))

    def test_version_output_may_end_with_crlf(self):
        script = self.root / "crlf" / "bin" / "node"
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\nprintf 'v24.16.0\\r\\n'\n")
        script.chmod(0o755)
        self.assertEqual(helper.node_version(str(script)), (24, 16, 0))

    def test_version_probe_runs_in_the_closed_node_environment(self):
        node = executable(self.root / "probe" / "bin" / "node", "v24.16.0")
        seen = []

        def runner(argv, **options):
            seen.append((argv, options))
            return ProcessResult(0, b"v24.16.0\n")

        with (
            patch.object(helper, "run_bounded", runner),
            patch.dict(os.environ, {"NODE_OPTIONS": "--require /tmp/evil.js"}),
        ):
            self.assertEqual(helper.node_version(str(node)), (24, 16, 0))
        ((argv, options),) = seen
        self.assertEqual(argv, (str(node), "--version"))
        self.assertEqual(options["environment"], helper.environment(str(node)))
        self.assertTrue(options["environment"]["PATH"].startswith(str(node.parent) + ":"))
        self.assertNotIn("NODE_OPTIONS", options["environment"])

    def test_npm_is_found_only_beside_the_selected_node(self):
        node_path = executable(self.root / "prefix" / "bin" / "node", "v24.16.0")
        script = self.root / "prefix" / "lib" / "node_modules" / "npm" / "bin" / "npm-cli.js"
        node = helper.Node(str(node_path), "sha256:" + "a" * 64, (24, 16, 0))
        with patch.object(helper.shutil, "which", return_value=None):
            self.assertIsNone(helper.npm_cli(node))
            script.parent.mkdir(parents=True)
            script.write_text("")
            self.assertEqual(helper.npm_cli(node), script)

    def test_identity_drift_fails_closed(self):
        node = helper.Node(IDENTITY.node_path, IDENTITY.node_digest, (24, 16, 0))
        settings = {
            "node_path": IDENTITY.node_path,
            "node_digest": IDENTITY.node_digest,
            "helper_digest": IDENTITY.helper_digest,
        }
        with (
            patch.object(helper, "find_node", return_value=(node, None)),
            patch.object(helper, "identity", return_value=IDENTITY),
        ):
            self.assertIs(helper.require_identity(settings), IDENTITY)
            for key in settings:
                with self.subTest(key=key), self.assertRaises(HelperUnavailable):
                    helper.require_identity({**settings, key: "changed"})
        with (
            patch.object(helper, "find_node", return_value=(None, None)),
            self.assertRaises(HelperUnavailable),
        ):
            helper.require_identity(settings)


class DiscoveryTests(unittest.TestCase):
    def candidates(self, system, which, environ=None, home="/home/ada"):
        with (
            patch.object(helper, "_system", return_value=system),
            patch.object(helper.shutil, "which", return_value=which),
            patch.object(helper.Path, "home", return_value=Path(home)),
            patch.dict(os.environ, environ or {}),
        ):
            return [str(path) for path in helper._node_candidates()]

    def test_macos_order_is_unchanged(self):
        self.assertEqual(
            self.candidates("darwin", "/Users/ada/.volta/bin/node", home="/nonexistent"),
            [
                "/opt/homebrew/bin/node",
                "/usr/local/bin/node",
                "/Users/ada/.volta/bin/node",
            ],
        )

    def test_linux_looks_in_system_prefixes_linuxbrew_and_path(self):
        self.assertEqual(
            self.candidates("linux", "/opt/node/bin/node", home="/nonexistent"),
            [
                "/usr/local/bin/node",
                "/usr/bin/node",
                "/home/linuxbrew/.linuxbrew/bin/node",
                "/nonexistent/.linuxbrew/bin/node",
                "/opt/node/bin/node",
            ],
        )

    def test_nvm_versions_follow_newest_first_but_not_on_windows(self):
        with tempfile.TemporaryDirectory() as folder:
            for version in ("v22.13.0", "v24.16.0", "not-a-version"):
                node = Path(folder) / ".nvm" / "versions" / "node" / version / "bin" / "node"
                node.parent.mkdir(parents=True)
                node.write_text("")
            found = self.candidates("linux", None, home=folder)
            self.assertEqual(
                found[-2:],
                [
                    f"{folder}/.nvm/versions/node/v24.16.0/bin/node",
                    f"{folder}/.nvm/versions/node/v22.13.0/bin/node",
                ],
            )
            self.assertFalse(
                any(".nvm" in item for item in self.candidates("win32", None, home=folder))
            )

    def test_windows_uses_the_installer_folder_and_an_absolute_path_answer(self):
        program_files = {"ProgramFiles": "C:\\Program Files"}
        found = self.candidates("win32", "D:\\tools\\node.EXE", program_files)
        self.assertEqual(found[0], "C:\\Program Files\\nodejs\\node.exe")
        self.assertEqual(len(found), 2)
        for value in ("Program Files", "\\\\server\\apps"):
            with self.subTest(value=value):
                self.assertEqual(self.candidates("win32", None, {"ProgramFiles": value}), [])

    def test_a_relative_path_answer_is_never_a_candidate(self):
        # Windows which() searches the current directory first and answers ".\\node.EXE".
        self.assertNotIn(".\\node.EXE", self.candidates("win32", ".\\node.EXE"))
        self.assertNotIn("bin/node", self.candidates("linux", "bin/node"))

    def npm_layout(self, node_parts, script_parts):
        root = Path(self._temporary.name)
        node = root.joinpath(*node_parts)
        node.parent.mkdir(parents=True, exist_ok=True)
        node.write_text("")
        script = root.joinpath(*script_parts)
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("")
        return helper.Node(str(node), "sha256:" + "a" * 64, (24, 16, 0)), script

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)

    def test_windows_npm_sits_beside_node_exe(self):
        node, script = self.npm_layout(
            ("nodejs", "node.exe"), ("nodejs", "node_modules", "npm", "bin", "npm-cli.js")
        )
        with patch.object(helper.shutil, "which", return_value=None):
            with patch.object(helper, "_system", return_value="win32"):
                self.assertEqual(helper.npm_cli(node), script)
            with patch.object(helper, "_system", return_value="linux"):
                self.assertIsNone(helper.npm_cli(node))

    def test_debian_npm_lives_in_share_nodejs(self):
        node, script = self.npm_layout(
            ("usr", "bin", "node"), ("usr", "share", "nodejs", "npm", "bin", "npm-cli.js")
        )
        with (
            patch.object(helper.shutil, "which", return_value=None),
            patch.object(helper, "_system", return_value="linux"),
        ):
            self.assertEqual(helper.npm_cli(node), script)

    def test_windows_never_takes_npm_from_path(self):
        node, script = self.npm_layout(
            ("elsewhere", "node.exe"), ("npm", "node_modules", "npm", "bin", "npm-cli.js")
        )
        with (
            patch.object(helper.shutil, "which", return_value=str(script)),
            patch.object(helper, "_system", return_value="win32"),
        ):
            self.assertIsNone(helper.npm_cli(node))


class CommandTests(unittest.TestCase):
    def test_permission_model_limits_files_to_helper_and_one_device(self):
        device = Path("/private/state/devices/" + "0" * 32)
        argv = helper.command(IDENTITY, "session", device)
        self.assertEqual(
            argv,
            (
                "/fixture/node",
                "--no-addons",
                "--permission",
                "--allow-fs-read=/fixture/helper",
                f"--allow-fs-read={device}",
                f"--allow-fs-write={device}",
                "/fixture/helper/main.mjs",
                "session",
                str(device),
            ),
        )
        for mode, path in (("shell", device), ("session", Path("/a,b"))):
            with self.subTest(mode=mode, path=path), self.assertRaises(HelperUnavailable):
                helper.command(IDENTITY, mode, path)

    def test_environment_is_closed(self):
        with patch.dict(os.environ, {"NODE_OPTIONS": "--require /tmp/evil.js", "HTTPS_PROXY": "x"}):
            env = helper.environment("/opt/node/bin/node")
        self.assertEqual(set(env), {"PATH", "HOME", "TMPDIR", "LANG", "NODE_ENV"})
        self.assertTrue(env["PATH"].startswith("/opt/node/bin:"))

    def test_windows_environment_is_closed_with_system_values(self):
        with (
            patch.object(native_process, "_system", return_value="win32"),
            patch.object(helper, "_system", return_value="win32"),
            patch.dict(os.environ, WINDOWS_ENVIRON, clear=True),
        ):
            env = helper.environment("C:\\Program Files\\nodejs\\node.exe")
        self.assertEqual(env["PATH"], "C:\\Program Files\\nodejs;C:\\Windows\\System32;C:\\Windows")
        self.assertEqual((env["SYSTEMROOT"], env["NODE_ENV"]), ("C:\\Windows", "production"))
        for name in ("NODE_OPTIONS", "HTTPS_PROXY", "BRANESPACE_TEST_SECRET", "HOME", "TMPDIR"):
            self.assertNotIn(name, env)


if __name__ == "__main__":
    unittest.main()
