from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import verify
from tests import core_runtime_mode
from tests.test_direct_agent_run_acceptance import _restart_probe_environment


class InstalledVerifierContractTests(unittest.TestCase):
    def test_frozen_installed_and_source_inventories_are_exact(self) -> None:
        loader = unittest.TestLoader()
        installed = loader.loadTestsFromNames(verify.INSTALLED_TEST_SELECTORS)
        source = loader.discover(
            start_dir=str(verify.PROJECT_ROOT / "tests"),
            pattern="test_*.py",
            top_level_dir=str(verify.PROJECT_ROOT),
        )

        self.assertEqual(installed.countTestCases(), verify.EXPECTED_INSTALLED_TEST_COUNT)
        self.assertEqual(source.countTestCases(), verify.EXPECTED_SOURCE_TEST_COUNT)
        self.assertEqual(verify.EXPECTED_INSTALLED_TEST_COUNT, 28)
        self.assertEqual(verify.EXPECTED_SOURCE_TEST_COUNT, 255)
        self.assertNotIn("tests.test_verify_script", verify.INSTALLED_TEST_SELECTORS)

        user_home_prefix = "/" + "Users/"
        source_files = tuple(verify.PROJECT_ROOT.rglob("*.py"))
        stale_paths = tuple(
            path.relative_to(verify.PROJECT_ROOT).as_posix()
            for path in source_files
            if user_home_prefix in path.read_text(encoding="utf-8")
        )
        self.assertEqual(stale_paths, ())

        runner_source = verify.TEST_RUNNER
        self.assertIn("Agentic Engine tests package origin drifted", runner_source)
        self.assertNotIn("sys.path.insert(0, str(tests_root))", runner_source)

    def test_installed_arguments_keep_contract_data_separate(self) -> None:
        arguments = verify.parse_args(
            [
                "--installed-core",
                "--core-contract-catalog",
                "/catalog",
                "--openai-provider-repository",
                "/openai",
                "--ollama-provider-repository",
                "/ollama",
            ]
        )

        self.assertTrue(arguments.installed_core)
        self.assertIsNone(arguments.core_commit)
        self.assertEqual(verify.parse_args(["--core-commit", "a" * 40]).core_commit, "a" * 40)
        for arguments_to_reject in (
            ["--core-commit", "main"],
            ["--installed-core", "--core-commit", "a" * 40],
        ):
            with (
                self.subTest(args=arguments_to_reject),
                self.assertRaises(SystemExit),
                patch("sys.stderr"),
            ):
                verify.parse_args(arguments_to_reject)
        self.assertEqual(arguments.core_contract_catalog, Path("/catalog"))
        self.assertEqual(arguments.openai_provider_repository, Path("/openai"))
        self.assertEqual(arguments.ollama_provider_repository, Path("/ollama"))

    def test_closed_environment_drops_credentials_proxies_and_source_paths(self) -> None:
        ambient = {
            "OPENAI_API_KEY": "secret",
            "HTTPS_PROXY": "http://proxy.invalid",
            "HTTP_PROXY": "http://proxy.invalid",
            "NO_PROXY": "localhost",
            "BRANESPACE_REPO": "/source",
            "BRANESPACE_CORE_ROOT": "/source",
            "DYLD_INSERT_LIBRARIES": "/hostile/injection.dylib",
            "GIT_DIR": "/hostile/repository.git",
            "LANG": "hostile-locale",
            "LD_PRELOAD": "/hostile/injection.so",
            "PYTHONPATH": "/source",
            verify.COMPACTION_REPOSITORY_ENV: "/another/compactor",
            "BRANESPACE_CORE_COMMIT": "0" * 40,
            "PATH": "/hostile/bin",
            "TMPDIR": "/hostile/tmp",
        }
        with tempfile.TemporaryDirectory(dir="/tmp") as tmpdir:
            private_temp = Path(tmpdir).resolve(strict=True)
            with patch.dict(os.environ, ambient, clear=True):
                environment = verify.controlled_environment(
                    core_mode="installed",
                    core_import_root=Path("/prefix/site-packages/branespace"),
                    core_contract_catalog=Path("/catalog"),
                    openai_provider_repository=Path("/openai"),
                    ollama_provider_repository=Path("/ollama"),
                    compaction_provider_repository=Path("/compaction"),
                    temporary_directory=private_temp,
                )

            self.assertEqual(environment[verify.COMPACTION_REPOSITORY_ENV], "/compaction")
            for forbidden in (
                "BRANESPACE_CORE_COMMIT",
                "OPENAI_API_KEY",
                "HTTPS_PROXY",
                "HTTP_PROXY",
                "NO_PROXY",
                "BRANESPACE_REPO",
                "BRANESPACE_CORE_ROOT",
                "DYLD_INSERT_LIBRARIES",
                "GIT_DIR",
                "LD_PRELOAD",
                "PYTHONPATH",
            ):
                self.assertNotIn(forbidden, environment)
            self.assertEqual(environment[verify.CORE_MODE_ENV], "installed")
            self.assertEqual(environment["PATH"], "/usr/bin:/bin")
            self.assertEqual(environment["LANG"], "C")
            self.assertEqual(environment["LC_ALL"], "C")
            self.assertEqual(environment["TMPDIR"], str(private_temp))

            process_group_path = private_temp / "timed-out-process-group"
            process_script = (
                "import os, signal, subprocess, sys, time; "
                "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "subprocess.Popen((sys.executable, '-I', '-B', '-c', "
                "'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "time.sleep(60)')); "
                "open(sys.argv[1], 'w', encoding='utf-8').write(str(os.getpgrp())); "
                "time.sleep(60)"
            )
            with (
                patch.object(verify, "PROCESS_TERMINATION_GRACE_SECONDS", 0.2),
                self.assertRaisesRegex(verify.sources.VerificationError, "timed out"),
            ):
                verify.run_checked(
                    (
                        verify.sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        process_script,
                        str(process_group_path),
                    ),
                    environment=environment,
                    timeout_seconds=0.5,
                    label="adversarial timeout fixture",
                )
            process_group = int(process_group_path.read_text(encoding="utf-8"))
            try:
                os.killpg(process_group, 0)
            except ProcessLookupError:
                pass
            else:
                os.killpg(process_group, signal.SIGKILL)
                self.fail("timed-out verifier descendants survived cleanup")

            interrupted_group_path = private_temp / "interrupted-process-group"
            original_wait = subprocess.Popen.wait
            interrupted = False

            def interrupt_first_wait(process, *arguments, **keywords):
                nonlocal interrupted
                if not interrupted:
                    deadline = time.monotonic() + 1.0
                    while not interrupted_group_path.exists() and time.monotonic() < deadline:
                        time.sleep(0.01)
                    interrupted = True
                    raise KeyboardInterrupt
                return original_wait(process, *arguments, **keywords)

            with (
                patch.object(verify, "PROCESS_TERMINATION_GRACE_SECONDS", 0.2),
                patch.object(verify.subprocess.Popen, "wait", new=interrupt_first_wait),
                self.assertRaises(KeyboardInterrupt),
            ):
                verify.run_checked(
                    (
                        verify.sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        process_script,
                        str(interrupted_group_path),
                    ),
                    environment=environment,
                    timeout_seconds=10,
                    label="adversarial interrupt fixture",
                )
            interrupted_group = int(interrupted_group_path.read_text(encoding="utf-8"))
            try:
                os.killpg(interrupted_group, 0)
            except ProcessLookupError:
                pass
            else:
                os.killpg(interrupted_group, signal.SIGKILL)
                self.fail("interrupted verifier descendants survived cleanup")

    def test_restart_probe_recloses_its_installed_environment(self) -> None:
        ambient = {
            core_runtime_mode.CORE_MODE_ENV: core_runtime_mode.INSTALLED_CORE_MODE,
            core_runtime_mode.CORE_IMPORT_ROOT_ENV: "/prefix/site-packages/branespace",
            "OPENAI_API_KEY": "secret",
            "HTTPS_PROXY": "http://proxy.invalid",
            "BRANESPACE_REPO": "/source",
            "PATH": "/usr/bin",
        }
        with patch.dict(os.environ, ambient, clear=True):
            environment = _restart_probe_environment()

        self.assertEqual(
            environment[core_runtime_mode.CORE_MODE_ENV],
            core_runtime_mode.INSTALLED_CORE_MODE,
        )
        self.assertEqual(
            environment[core_runtime_mode.CORE_IMPORT_ROOT_ENV],
            "/prefix/site-packages/branespace",
        )
        for forbidden in ("OPENAI_API_KEY", "HTTPS_PROXY", "BRANESPACE_REPO"):
            self.assertNotIn(forbidden, environment)

    def test_closed_contract_catalog_accepts_only_four_exact_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve() / "catalog"
            _write_contract_catalog(root)

            resolved = verify.resolve_contract_catalog_root(root)
            first = verify.contract_catalog_state(resolved)
            second = verify.contract_catalog_state(resolved)

            self.assertEqual(resolved, root)
            self.assertEqual(first, second)
            self.assertRegex(first.digest, r"^[0-9a-f]{64}$")

            (root / "unexpected.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(verify.sources.VerificationError, "inventory"):
                verify.contract_catalog_state(root)

    def test_contract_catalog_rejects_hardlinked_manifest_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve() / "catalog"
            _write_contract_catalog(root)
            manifest = root / "core.models" / "plugin.json"
            os.link(manifest, root.parent / "manifest-hardlink")

            with self.assertRaisesRegex(verify.sources.VerificationError, "single-link"):
                verify.contract_catalog_state(root)

    def test_origin_fence_accepts_only_modules_under_internal_package_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            package = root / "purelib" / "branespace"
            package.mkdir(parents=True)
            inside = package / "module.py"
            inside.write_text("\n", encoding="utf-8")
            outside = root / "source.py"
            outside.write_text("\n", encoding="utf-8")
            module = types.ModuleType("branespace.fixture")
            module.__file__ = str(inside)

            accepted = core_runtime_mode._require_module_under(
                module,
                package,
                label="branespace.fixture",
            )
            module.__file__ = str(outside)

            self.assertEqual(accepted, inside)
            with self.assertRaisesRegex(AssertionError, "outside installed Core"):
                core_runtime_mode._require_module_under(
                    module,
                    package,
                    label="branespace.fixture",
                )

            namespace_dir = package / "fixture"
            namespace_dir.mkdir()
            name = "branespace.fixture"
            spec = importlib.machinery.ModuleSpec(name, loader=None, is_package=True)
            spec.submodule_search_locations = [str(namespace_dir)]
            namespace = importlib.util.module_from_spec(spec)
            self.assertEqual(
                core_runtime_mode._require_module_under(namespace, package, label=name),
                namespace_dir,
            )
            with self.assertRaisesRegex(AssertionError, "namespace origin"):
                core_runtime_mode._require_module_under(namespace, root, label=name)
            namespace.__path__ = [str(namespace_dir), str(root)]
            with self.assertRaisesRegex(AssertionError, "namespace origin"):
                core_runtime_mode._require_module_under(namespace, package, label=name)

    def test_installed_package_root_cannot_be_spoofed_to_broad_root(self) -> None:
        with (
            patch.object(verify.sysconfig, "get_path", return_value="/"),
            self.assertRaisesRegex(verify.sources.VerificationError, "outside its prefix"),
        ):
            verify.installed_core_package_root()

    def test_candidate_identity_binds_manifest_and_exact_runtime_artifacts(self) -> None:
        identity = verify.candidate_identity(verify.PROJECT_ROOT)

        self.assertEqual(set(identity), {"plugin.json", *verify.RUNTIME_ARTIFACTS})
        self.assertTrue(all(len(digest) == 64 for digest in identity.values()))

    def test_repository_state_rejects_ignored_bytecode(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            os.chown(root, -1, os.getegid())
            _run_git(root, "init", "-q")
            (root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
            (root / "tracked.txt").write_text("candidate\n", encoding="utf-8")
            for name in (".gitignore", "tracked.txt"):
                (root / name).chmod(0o644)
            _run_git(root, "add", ".gitignore", "tracked.txt")
            _run_git(
                root,
                "-c",
                "user.name=Verifier Test",
                "-c",
                "user.email=verifier@example.invalid",
                "commit",
                "-q",
                "-m",
                "candidate",
            )

            expected = verify.sources.repository_state(root)
            fake_bin = root / ".git" / "adversarial-fake-bin"
            fake_bin.mkdir()
            fake_git = fake_bin / "git"
            fake_git.write_text("#!/bin/sh\nexit 97\n", encoding="utf-8")
            fake_git.chmod(0o755)
            hostile = {
                "PATH": str(fake_bin),
                "GIT_DIR": str(root.parent / "redirected.git"),
                "GIT_WORK_TREE": str(root.parent / "redirected-worktree"),
                "GIT_INDEX_FILE": str(root.parent / "redirected-index"),
                "GIT_OBJECT_DIRECTORY": str(root.parent / "redirected-objects"),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(root.parent / "alternates"),
                "GIT_CONFIG_GLOBAL": str(root.parent / "hostile.gitconfig"),
                "DYLD_INSERT_LIBRARIES": str(root.parent / "hostile.dylib"),
                "DYLD_LIBRARY_PATH": str(root.parent / "hostile-dyld"),
                "LD_PRELOAD": str(root.parent / "hostile.so"),
                "LD_LIBRARY_PATH": str(root.parent / "hostile-ld"),
                "PYTHONPATH": str(root.parent / "hostile-python"),
            }
            observed_timeouts: list[int | None] = []
            original_run = subprocess.run

            def observed_run(*arguments, **keywords):
                observed_timeouts.append(keywords.get("timeout"))
                return original_run(*arguments, **keywords)

            with (
                patch.dict(os.environ, hostile, clear=True),
                patch.object(verify.sources.subprocess, "run", side_effect=observed_run),
            ):
                actual = verify.sources.repository_state(root)
            self.assertEqual(actual, expected)
            self.assertTrue(observed_timeouts)
            self.assertEqual(set(observed_timeouts), {verify.sources.GIT_TIMEOUT_SECONDS})

            git_environment = verify.sources.trusted_git_environment()
            self.assertEqual(verify.sources.trusted_git_executable(), "/usr/bin/git")
            self.assertEqual(git_environment["PATH"], "/usr/bin:/bin")
            for name in hostile:
                if name in ("GIT_CONFIG_GLOBAL", "PATH"):
                    continue
                self.assertNotIn(name, git_environment)
            self.assertEqual(git_environment["GIT_CONFIG_GLOBAL"], "/dev/null")

            alternates = root / ".git" / "objects" / "info" / "alternates"
            alternates.parent.mkdir(parents=True, exist_ok=True)
            alternates.write_text(str(root.parent / "redirected-objects") + "\n")
            with self.assertRaisesRegex(verify.sources.VerificationError, "alternate object store"):
                verify.sources.repository_state(root)
            alternates.unlink()

            commondir = root / ".git" / "commondir"
            commondir.write_text(".\n", encoding="utf-8")
            with self.assertRaisesRegex(verify.sources.VerificationError, "common-directory"):
                verify.sources.repository_state(root)
            commondir.unlink()

            commit = _run_git_output(root, "rev-parse", "HEAD").strip()
            replacement_directory = root / ".git" / "refs" / "replace"
            replacement_directory.mkdir(parents=True, exist_ok=True)
            replacement = replacement_directory / commit
            replacement.write_text(commit + "\n", encoding="utf-8")
            with self.assertRaisesRegex(verify.sources.VerificationError, "replacement refs"):
                verify.sources.repository_state(root)
            replacement.unlink()
            replacement_directory.rmdir()

            packed_refs = root / ".git" / "packed-refs"
            packed_refs.write_text(commit + " refs/replace/adversarial\n", encoding="utf-8")
            with self.assertRaisesRegex(verify.sources.VerificationError, "packed references"):
                verify.sources.repository_state(root)
            packed_refs.unlink()

            race_marker = root / ".git" / "commondir"

            def transient_redirect(*arguments, **keywords):
                race_marker.write_text(".\n", encoding="utf-8")
                try:
                    return original_run(*arguments, **keywords)
                finally:
                    race_marker.unlink()

            with (
                patch.object(verify.sources.subprocess, "run", side_effect=transient_redirect),
                self.assertRaisesRegex(verify.sources.VerificationError, "trusted Git inspection"),
            ):
                verify.sources.repository_state(root)

            git_directory = root / ".git"
            held_git_directory = root / ".git-held"

            def transient_git_directory_replacement(*arguments, **keywords):
                git_directory.rename(held_git_directory)
                shutil.copytree(held_git_directory, git_directory)
                try:
                    return original_run(*arguments, **keywords)
                finally:
                    shutil.rmtree(git_directory)
                    held_git_directory.rename(git_directory)

            with (
                patch.object(
                    verify.sources.subprocess,
                    "run",
                    side_effect=transient_git_directory_replacement,
                ),
                self.assertRaisesRegex(verify.sources.VerificationError, "trusted Git inspection"),
            ):
                verify.sources.repository_state(root)

            hardlink = root / ".git" / "tracked-hardlink"
            os.link(root / "tracked.txt", hardlink)
            with self.assertRaisesRegex(verify.sources.VerificationError, "differs from its index"):
                verify.sources.repository_state(root)
            hardlink.unlink()

            cache = root / "__pycache__"
            cache.mkdir()
            (cache / "stale.cpython-314.pyc").write_bytes(b"stale executable material")

            with self.assertRaisesRegex(verify.sources.VerificationError, "ignored material"):
                verify.sources.repository_state(root)

        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with self.subTest(index_flag=index_flag), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve()
                os.chown(root, -1, os.getegid())
                _run_git(root, "init", "-q")
                (root / "tracked.txt").write_text("candidate\n", encoding="utf-8")
                (root / "tracked.txt").chmod(0o644)
                _run_git(root, "add", "tracked.txt")
                _run_git(
                    root,
                    "-c",
                    "user.name=Verifier Test",
                    "-c",
                    "user.email=verifier@example.invalid",
                    "commit",
                    "-q",
                    "-m",
                    "candidate",
                )
                _run_git(root, "update-index", index_flag, "tracked.txt")
                (root / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                self.assertEqual(_run_git_output(root, "status", "--porcelain=v1"), "")

                with self.assertRaisesRegex(verify.sources.VerificationError, "index flags"):
                    verify.sources.repository_state(root)


def _write_contract_catalog(root: Path) -> None:
    manifests = {
        "core.models": "ai.branespace.core.models",
        "core.agent_runtime": "ai.branespace.core.agent_runtime",
        "core.tools": "ai.branespace.core.tools",
        "core.context_assembly": "ai.branespace.core.context_assembly",
    }
    for dirname, plugin_id in manifests.items():
        directory = root / dirname
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "plugin.json").write_text(
            json.dumps({"id": plugin_id}) + "\n",
            encoding="utf-8",
        )


def _run_git(root: Path, *arguments: str) -> None:
    subprocess.run(
        (verify.sources.trusted_git_executable(), "-C", str(root), *arguments),
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=verify.sources.trusted_git_environment(),
        timeout=verify.sources.GIT_TIMEOUT_SECONDS,
    )


def _run_git_output(root: Path, *arguments: str) -> str:
    return subprocess.run(
        (verify.sources.trusted_git_executable(), "-C", str(root), *arguments),
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=verify.sources.trusted_git_environment(),
        timeout=verify.sources.GIT_TIMEOUT_SECONDS,
    ).stdout


if __name__ == "__main__":
    unittest.main()
