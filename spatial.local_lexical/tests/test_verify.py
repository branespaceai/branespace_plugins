"""Adversarial coverage for the repository-owned production verifier."""

from __future__ import annotations

import os
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from scripts import verify


@contextmanager
def _temporary_custody() -> Iterator[verify.sources.PrivateTempDirectory]:
    with tempfile.TemporaryDirectory(prefix="spatial-verifier-test-") as tmpdir:
        path = Path(tmpdir).resolve(strict=True)
        yield verify.sources.PrivateTempDirectory(
            path=path,
            identity=verify.sources._private_temp_identity(path),
        )


def _ambient_temp_custody() -> verify.sources.PrivateTempDirectory:
    configured_temp = os.environ.get("TMPDIR")
    path = Path(tempfile.gettempdir() if configured_temp is None else configured_temp).resolve(
        strict=True
    )
    return verify.sources.PrivateTempDirectory(
        path=path,
        identity=verify.sources._private_temp_identity(path),
    )


def _fixture_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    executable, before = verify.sources._trusted_git_executable()
    temporary_directory = _ambient_temp_custody()
    completed = subprocess.run(
        (str(executable), "--literal-pathspecs", *arguments),
        cwd=root,
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=verify.sources._trusted_git_environment(temporary_directory),
        timeout=verify.sources._GIT_TIMEOUT_SECONDS,
    )
    if verify.sources._stable_file_identity(executable.lstat()) != before:
        raise RuntimeError("trusted Git changed during fixture construction")
    return completed


def _create_committed_repository(root: Path) -> None:
    # A private macOS temp directory can inherit the system temp group's ownership.
    os.chown(root, -1, os.getegid())
    _fixture_git(root, "init", "-b", "main")
    verify.sources._git_boundary(root)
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
            "TMPDIR": "private-temp-path",
        }
        private_path: Path | None = None
        with (
            patch.dict(os.environ, sensitive_names, clear=True),
            verify.sources._private_temp_directory() as temporary_directory,
        ):
            private_path = temporary_directory.path
            environment = verify.sources._controlled_environment(temporary_directory)
            git_environment = verify.sources._trusted_git_environment(temporary_directory)
            verify.sources._require_private_temp_current(temporary_directory)
            temporary_directory.path.chmod(0o755)
            try:
                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._require_private_temp_current(temporary_directory)
            finally:
                temporary_directory.path.chmod(0o700)
            with self.assertRaises(verify.sources.VerificationError):
                verify._require_installed_environment()

        assert private_path is not None
        self.assertFalse(private_path.exists())
        self.assertFalse(private_path.is_symlink())

        self.assertEqual(
            environment,
            {
                "LANG": "C",
                "LC_ALL": "C",
                "PATH": verify.sources._TRUSTED_SYSTEM_PATH,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONHASHSEED": "0",
                "PYTHONNOUSERSITE": "1",
                "TMPDIR": str(private_path),
            },
        )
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
                verify._PROCESS_CLEANUP_GRACE_SECONDS,
            ),
            (5, 90, 30, 5),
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

    def test_local_command_failure_does_not_disclose_captured_content(self) -> None:
        sensitive = "private-command-output"
        completed = SimpleNamespace(
            returncode=1,
            stdout=sensitive.encode(),
            stderr=sensitive.encode(),
        )
        with _temporary_custody() as temporary_directory:
            environment = verify.sources._controlled_environment(temporary_directory)
            with (
                patch.object(verify.sources.subprocess, "run", return_value=completed),
                self.assertRaises(verify.sources.VerificationError) as caught,
            ):
                verify.sources._captured(
                    "false",
                    temporary_directory=temporary_directory,
                )

            timed_out = SimpleNamespace(
                pid=4101,
                wait=Mock(
                    side_effect=subprocess.TimeoutExpired(
                        cmd=("phase",),
                        timeout=1,
                    )
                ),
            )
            with (
                patch.object(verify.subprocess, "Popen", return_value=timed_out) as popen,
                patch.object(verify, "_terminate_process_group") as terminate,
                self.assertRaisesRegex(verify.sources.VerificationError, "timed out"),
            ):
                verify._run_checked(
                    ("phase",),
                    environment=environment,
                    temporary_directory=temporary_directory,
                    phase="timeout-fixture",
                    timeout=1,
                )
            self.assertTrue(popen.call_args.kwargs["start_new_session"])
            terminate.assert_called_once_with(timed_out)

            descendant = SimpleNamespace(pid=4102, wait=Mock(return_value=0))
            with (
                patch.object(verify.subprocess, "Popen", return_value=descendant),
                patch.object(verify, "_process_group_exists", return_value=True),
                patch.object(verify, "_terminate_process_group") as terminate,
                self.assertRaisesRegex(verify.sources.VerificationError, "left descendants"),
            ):
                verify._run_checked(
                    ("phase",),
                    environment=environment,
                    temporary_directory=temporary_directory,
                    phase="descendant-fixture",
                    timeout=1,
                )
            terminate.assert_called_once_with(descendant)

            stubborn = SimpleNamespace(
                pid=4103,
                wait=Mock(
                    side_effect=(
                        subprocess.TimeoutExpired(cmd=("phase",), timeout=2),
                        0,
                    )
                ),
            )
            with (
                patch.object(verify.os, "killpg") as killpg,
                patch.object(verify, "_process_group_exists", return_value=True),
                patch.object(verify, "_wait_for_process_group_exit", return_value=True),
            ):
                verify._terminate_process_group(stubborn)
            self.assertEqual(
                killpg.call_args_list,
                [
                    call(4103, signal.SIGTERM),
                    call(4103, signal.SIGKILL),
                ],
            )

        self.assertNotIn(sensitive, str(caught.exception))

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
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _temporary_custody() as temporary_directory,
        ):
            root = Path(tmpdir).resolve()
            _create_committed_repository(root)
            canonical = verify.sources._canonical_repository_root(
                root,
                temporary_directory=temporary_directory,
            )
            verify.sources._repository_state(
                canonical,
                temporary_directory=temporary_directory,
            )
            (root / sensitive_name).write_text("private-content\n", encoding="utf-8")

            with self.assertRaises(verify.sources.VerificationError) as caught:
                verify.sources._repository_state(
                    canonical,
                    temporary_directory=temporary_directory,
                )

        self.assertNotIn(sensitive_name, str(caught.exception))

        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with (
                self.subTest(index_flag=index_flag),
                tempfile.TemporaryDirectory() as tmpdir,
                _temporary_custody() as temporary_directory,
            ):
                root = Path(tmpdir).resolve()
                _create_committed_repository(root)
                canonical = verify.sources._canonical_repository_root(
                    root,
                    temporary_directory=temporary_directory,
                )
                _fixture_git(root, "update-index", index_flag, "tracked.txt")
                (root / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                status = _fixture_git(root, "status", "--porcelain=v1", "-z")
                self.assertEqual(status.stdout, b"")

                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._repository_state(
                        canonical,
                        temporary_directory=temporary_directory,
                    )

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
                _create_committed_repository(root)
                metadata = root / ".metadata"
                (root / ".git").rename(metadata)
                if boundary_kind == "gitfile":
                    (root / ".git").write_text("gitdir: .metadata\n", encoding="utf-8")
                else:
                    (root / ".git").symlink_to(metadata, target_is_directory=True)

                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._git_boundary(root)

        for relative in (Path("."), Path(".git/objects/info")):
            with (
                self.subTest(writable=relative.as_posix()),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir).resolve()
                _create_committed_repository(root)
                candidate = root / relative
                original_mode = candidate.stat().st_mode
                candidate.chmod(0o777)
                try:
                    with self.assertRaises(verify.sources.VerificationError):
                        verify.sources._git_boundary(root)
                finally:
                    candidate.chmod(stat.S_IMODE(original_mode))

    def test_git_boundary_rejects_object_and_history_redirection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            _create_committed_repository(root)
            boundary = verify.sources._git_boundary(root)

        self.assertEqual(
            (
                ".",
                ".git",
                ".git/objects",
                ".git/objects/info",
                ".git/info",
                ".git/refs",
            ),
            tuple(relative for relative, _identity in boundary.directories),
        )
        self.assertIsNone(boundary.packed_refs)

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
                _create_committed_repository(root)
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

        real_run = subprocess.run
        transient_redirects = (
            (Path("commondir"), "file"),
            (Path("objects/info/alternates"), "file"),
            (Path("info/grafts"), "file"),
            (Path("refs/replace"), "directory"),
            (Path("packed-refs"), "file"),
        )
        for relative, kind in transient_redirects:
            with (
                self.subTest(transient=relative.as_posix()),
                tempfile.TemporaryDirectory() as tmpdir,
            ):
                root = Path(tmpdir).resolve()
                _create_committed_repository(root)
                candidate = root / ".git" / relative

                def run_then_create_and_delete_redirect(
                    *arguments,
                    target: Path = candidate,
                    target_kind: str = kind,
                    **keywords,
                ):
                    completed = real_run(*arguments, **keywords)
                    if target_kind == "directory":
                        target.mkdir()
                        target.rmdir()
                    else:
                        target.write_bytes(b"transient redirect\n")
                        target.unlink()
                    return completed

                with (
                    patch.object(
                        verify.sources.subprocess,
                        "run",
                        side_effect=run_then_create_and_delete_redirect,
                    ),
                    self.assertRaisesRegex(
                        verify.sources.VerificationError,
                        "trusted Git inspection failed",
                    ),
                ):
                    verify.sources._git(
                        root,
                        "rev-parse",
                        "--is-inside-work-tree",
                        temporary_directory=_ambient_temp_custody(),
                    )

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
