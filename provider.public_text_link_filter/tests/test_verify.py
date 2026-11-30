"""Adversarial coverage for the repository-owned production verifier."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import verify


def _fixture_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    executable, before = verify.sources._trusted_git_executable()
    with verify.sources._private_temporary_root() as temporary_root:
        completed = subprocess.run(
            (str(executable), "--literal-pathspecs", *arguments),
            cwd=root,
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=verify.sources._trusted_git_environment(temporary_root),
            timeout=verify.sources._GIT_TIMEOUT_SECONDS,
        )
    if verify.sources._stable_file_identity(executable.lstat()) != before:
        raise RuntimeError("trusted Git changed during fixture construction")
    return completed


def _initialize_fixture_repository(root: Path) -> None:
    # A private macOS temp directory can inherit the system temp group's ownership.
    os.chown(root, -1, os.getegid())
    _fixture_git(root, "init", "-b", "main")
    verify.sources._git_boundary(root)


def _create_committed_repository(root: Path) -> None:
    _initialize_fixture_repository(root)
    for name, content in ((".gitignore", "*.cache\n"), ("tracked.txt", "tracked\n")):
        path = root / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o644)
    _fixture_git(root, "add", "-A")
    _fixture_git(
        root,
        "-c",
        "user.name=Verifier Test",
        "-c",
        "user.email=verifier@example.invalid",
        "commit",
        "-m",
        "fixture",
    )


class ProductionVerifierTests(unittest.TestCase):
    def test_closed_environment_drops_credentials_proxies_and_source_paths(self) -> None:
        sensitive_names = {
            "AWS_SECRET_ACCESS_KEY": "private-aws-value",
            "BRANESPACE_CORE_ROOT": "private-core-path",
            "BRANESPACE_REPO": "private-repository-path",
            "DYLD_INSERT_LIBRARIES": "private-loader.dylib",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": "private-alternates",
            "GIT_CONFIG_SYSTEM": "private-git-config",
            "GIT_DIR": "private-git-directory",
            "GIT_GRAFT_FILE": "private-graft",
            "GIT_OBJECT_DIRECTORY": "private-object-directory",
            "GIT_WORK_TREE": "private-work-tree",
            "HTTPS_PROXY": "http://private-proxy.invalid",
            "LD_PRELOAD": "private-loader.so",
            "OPENAI_API_KEY": "private-openai-value",
            "PATH": "private-command-path",
            "PYTHONHOME": "private-python-home",
            "PYTHONPATH": "private-python-path",
        }
        with verify.sources._private_temporary_root() as temporary_root:
            with patch.dict(os.environ, sensitive_names, clear=True):
                environment = verify.sources._controlled_environment(temporary_root)
                git_environment = verify.sources._trusted_git_environment(temporary_root)
                with self.assertRaises(verify.sources.VerificationError):
                    verify._require_installed_environment()
            self.assertEqual(environment["TMPDIR"], str(temporary_root))
            self.assertEqual(git_environment["TMPDIR"], str(temporary_root))
            self.assertEqual(temporary_root.lstat().st_mode & 0o777, 0o700)
            retained_path = temporary_root

        self.assertEqual(
            {key: value for key, value in environment.items() if key != "TMPDIR"},
            {
                "LANG": "C",
                "LC_ALL": "C",
                "PATH": verify.sources._TRUSTED_SYSTEM_PATH,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONHASHSEED": "0",
                "PYTHONNOUSERSITE": "1",
            },
        )
        self.assertFalse(retained_path.exists())
        self.assertEqual(git_environment["PATH"], verify.sources._TRUSTED_SYSTEM_PATH)
        self.assertEqual(git_environment["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertTrue(
            {name for name in sensitive_names if name.startswith("GIT_")}.isdisjoint(
                git_environment
            )
        )
        self.assertTrue(
            {
                "AWS_SECRET_ACCESS_KEY",
                "BRANESPACE_CORE_ROOT",
                "BRANESPACE_REPO",
                "DYLD_INSERT_LIBRARIES",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GIT_CONFIG_SYSTEM",
                "GIT_DIR",
                "GIT_GRAFT_FILE",
                "GIT_OBJECT_DIRECTORY",
                "GIT_WORK_TREE",
                "HTTPS_PROXY",
                "LD_PRELOAD",
                "OPENAI_API_KEY",
                "PYTHONHOME",
                "PYTHONPATH",
            }.isdisjoint(environment)
        )
        self.assertNotIn("private-command-path", git_environment.values())
        self.assertEqual(
            (
                verify.sources._GIT_TIMEOUT_SECONDS,
                verify._TEST_TIMEOUT_SECONDS,
                verify._RUFF_TIMEOUT_SECONDS,
            ),
            (5, 90, 30),
        )
        self.assertEqual(
            (
                verify._OUTER_GIT_CALL_BUDGET,
                verify._VERIFIER_TIMEOUT_BUDGET_SECONDS,
            ),
            (11, 220),
        )
        self.assertLessEqual(
            verify._VERIFIER_TIMEOUT_BUDGET_SECONDS,
            verify._PLUGIN_GATE_ALLOCATION_SECONDS,
        )

    def test_phase_timeout_cleans_the_complete_descendant_group(self) -> None:
        real_popen = verify.subprocess.Popen
        for failure in ("timeout", "interrupt"):
            with (
                self.subTest(failure=failure),
                verify.sources._private_temporary_root() as temporary_root,
            ):
                marker_path = temporary_root / "descendant-survived"
                child_program = (
                    "import pathlib, time; time.sleep(1); "
                    f"pathlib.Path({str(marker_path)!r}).write_text('alive', encoding='ascii')"
                )
                parent_program = (
                    "import subprocess, sys, time; "
                    f"child = subprocess.Popen((sys.executable, '-I', '-B', '-c', "
                    f"{child_program!r})); "
                    "time.sleep(60)"
                )

                if failure == "timeout":
                    context = self.assertRaises(verify.sources.VerificationError)
                    popen_patch = patch.object(verify.subprocess, "Popen", real_popen)
                    timeout = 0.2
                else:

                    def interrupting_popen(*args, **kwargs):
                        process = real_popen(*args, **kwargs)
                        real_wait = process.wait
                        interrupted = False

                        def wait(*wait_args, **wait_kwargs):
                            nonlocal interrupted
                            if not interrupted:
                                interrupted = True
                                time.sleep(0.2)
                                raise KeyboardInterrupt
                            return real_wait(*wait_args, **wait_kwargs)

                        process.wait = wait
                        return process

                    context = self.assertRaises(KeyboardInterrupt)
                    popen_patch = patch.object(
                        verify.subprocess,
                        "Popen",
                        side_effect=interrupting_popen,
                    )
                    timeout = 60

                with popen_patch, context as caught:
                    verify._run_checked(
                        (sys.executable, "-I", "-B", "-c", parent_program),
                        environment=verify.sources._controlled_environment(temporary_root),
                        phase=f"adversarial-{failure}",
                        timeout=timeout,
                    )
                time.sleep(1.1)
                self.assertFalse(marker_path.exists())
                self.assertNotIn(parent_program, str(caught.exception))

    def test_installed_core_package_must_be_a_real_purelib_child(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            prefix = root / "venv"
            purelib = prefix / "lib" / "python3.14" / "site-packages"
            purelib.mkdir(parents=True)
            outside = root / "source-checkout" / "branespace"
            outside.mkdir(parents=True)
            (outside / "__init__.py").write_text("", encoding="utf-8")
            (purelib / "branespace").symlink_to(outside, target_is_directory=True)

            with (
                patch.object(verify.sys, "prefix", str(prefix)),
                patch.object(verify.sysconfig, "get_path", return_value=str(purelib)),
                self.assertRaises(verify.sources.VerificationError),
            ):
                verify._installed_core_package_root()

    def test_selected_venv_interpreter_symlink_is_not_resolved_away(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            prefix = Path(tmpdir) / "venv"
            bin_directory = prefix / "bin"
            bin_directory.mkdir(parents=True)
            interpreter = bin_directory / "python"
            interpreter.symlink_to(Path(sys.executable).resolve())

            selected = verify._selected_executable(
                interpreter,
                prefix=prefix,
                label="Python",
                allow_external_target=True,
            )
            resolved_interpreter = interpreter.resolve()
            ruff = bin_directory / "ruff"
            ruff.symlink_to(Path(sys.executable).resolve())
            with self.assertRaises(verify.sources.VerificationError):
                verify._selected_executable(ruff, prefix=prefix, label="Ruff")

        self.assertEqual(selected, interpreter.absolute())
        self.assertNotEqual(selected, resolved_interpreter)

    def test_repository_state_rejects_ignored_and_index_hidden_material(self) -> None:
        sensitive_name = "private-evidence.cache"
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            _create_committed_repository(root)
            canonical = verify.sources._canonical_repository_root(root)
            verify.sources._repository_state(canonical)
            (root / sensitive_name).write_text("private-content\n", encoding="utf-8")

            with self.assertRaises(verify.sources.VerificationError) as caught:
                verify.sources._repository_state(canonical)

        self.assertNotIn(sensitive_name, str(caught.exception))

        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with self.subTest(index_flag=index_flag), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve()
                _create_committed_repository(root)
                canonical = verify.sources._canonical_repository_root(root)
                _fixture_git(root, "update-index", index_flag, "tracked.txt")
                (root / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                status = _fixture_git(root, "status", "--porcelain=v1", "-z")
                self.assertEqual(status.stdout, b"")

                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._repository_state(canonical)

    def test_trusted_git_rejects_a_symlink_to_the_system_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            git_link = Path(tmpdir) / "git"
            git_link.symlink_to(verify.sources._TRUSTED_GIT)
            with (
                patch.object(verify.sources, "_TRUSTED_GIT", git_link),
                self.assertRaises(verify.sources.VerificationError),
            ):
                verify.sources._trusted_git_executable()

    def test_git_boundary_rejects_gitfiles_and_symlinked_metadata(self) -> None:
        for boundary_kind in ("gitfile", "symlink"):
            with self.subTest(boundary_kind=boundary_kind), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve()
                _initialize_fixture_repository(root)
                metadata = root / ".metadata"
                (root / ".git").rename(metadata)
                if boundary_kind == "gitfile":
                    (root / ".git").write_text("gitdir: .metadata\n", encoding="utf-8")
                else:
                    (root / ".git").symlink_to(metadata, target_is_directory=True)

                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._git_boundary(root)

    def test_git_boundary_rejects_object_and_history_redirection(self) -> None:
        for relative in (
            "commondir",
            "gitdir",
            "objects/info/alternates",
            "info/grafts",
            "refs/replace",
            "packed-refs",
        ):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve()
                _initialize_fixture_repository(root)
                candidate = root / ".git" / relative
                candidate.parent.mkdir(parents=True, exist_ok=True)
                if relative == "refs/replace":
                    candidate.mkdir()
                elif relative == "packed-refs":
                    candidate.write_text(
                        "0" * 40 + " refs/replace/private\n",
                        encoding="utf-8",
                    )
                else:
                    candidate.write_text("private-redirection\n", encoding="utf-8")

                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._git_boundary(root)

        transient_redirects = (
            (Path("commondir"), "file"),
            (Path("gitdir"), "file"),
            (Path("objects/info/alternates"), "file"),
            (Path("info/grafts"), "file"),
            (Path("refs/replace"), "directory"),
            (Path("packed-refs"), "file"),
        )
        real_run = verify.subprocess.run
        for relative, kind in transient_redirects:
            with (
                self.subTest(transient=relative.as_posix()),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir).resolve()
                _initialize_fixture_repository(root)
                candidate = root / ".git" / relative

                def run_then_create_and_delete_redirect(
                    *args,
                    target: Path = candidate,
                    target_kind: str = kind,
                    **kwargs,
                ):
                    completed = real_run(*args, **kwargs)
                    if target_kind == "directory":
                        target.mkdir()
                        target.rmdir()
                    else:
                        target.write_bytes(b"transient redirection\n")
                        target.unlink()
                    return completed

                with (
                    patch.object(
                        verify.sources.subprocess,
                        "run",
                        side_effect=run_then_create_and_delete_redirect,
                    ),
                    self.assertRaises(verify.sources.VerificationError),
                ):
                    verify.sources._git(root, "rev-parse", "--is-inside-work-tree")

    def test_test_inventory_rejects_an_unfrozen_module(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            tests_root = root / "tests"
            tests_root.mkdir()
            for name in verify._TEST_FILES:
                (tests_root / name).write_text("", encoding="utf-8")
            verify._require_test_inventory(root)
            (tests_root / "test_unfrozen.py").write_text("", encoding="utf-8")

            with self.assertRaises(verify.sources.VerificationError):
                verify._require_test_inventory(root)

    def test_artifact_binding_rejects_runtime_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            (root / verify._MANIFEST_FILE).write_text("{}\n", encoding="utf-8")
            runtime_source = root / "runtime-source.py"
            runtime_source.write_text("VALUE = 1\n", encoding="utf-8")
            (root / verify._RUNTIME_FILE).symlink_to(runtime_source)

            with self.assertRaises(verify.sources.VerificationError):
                verify._artifact_binding(root)


if __name__ == "__main__":
    unittest.main()
