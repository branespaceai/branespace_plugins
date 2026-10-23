from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
_VERIFY_PATH = _ROOT / "scripts" / "verify.py"
_SPEC = importlib.util.spec_from_file_location(
    "memory_git_custody_verification",
    _VERIFY_PATH,
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("could not load Memory verification module")
verification = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verification
_SPEC.loader.exec_module(verification)
source_verification = sys.modules["verify_sources"]


def _fixture_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    executable, _identity = source_verification._trusted_git_executable()
    return subprocess.run(
        (str(executable), "-C", str(root), *arguments),
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
    )


def _create_committed_repository(root: Path) -> None:
    root.mkdir()
    _fixture_git(root, "init", "--quiet")
    (root / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    (root / "tracked.txt").write_text("tracked\n", encoding="utf-8")
    _fixture_git(root, "add", ".gitignore", "tracked.txt")
    _fixture_git(
        root,
        "-c",
        "user.name=Memory Verifier",
        "-c",
        "user.email=memory-verifier.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--quiet",
        "-m",
        "fixture",
    )


class MemoryGitCustodyTests(unittest.TestCase):
    def test_monorepo_source_resolves_one_root_and_detects_sibling_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            _create_committed_repository(root)
            plugin = root / "memory"
            plugin.mkdir()
            self.assertEqual(
                source_verification._resolve_repository_root(plugin, label="Memory"),
                root,
            )
            before = source_verification._development_snapshot(root)
            (root / "tracked.txt").write_text("changed sibling\n")
            self.assertNotEqual(before, source_verification._development_snapshot(root))
            alias = root.parent / "alias"
            alias.symlink_to(plugin)
            with self.assertRaises(verification.VerificationError):
                source_verification._resolve_repository_root(alias, label="Memory")

    def test_registered_linked_worktree_binds_its_index_and_common_objects(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            _create_committed_repository(root)
            linked = root.parent / "linked"
            _fixture_git(root, "worktree", "add", "--detach", str(linked), "HEAD")
            self.assertEqual(
                source_verification._resolve_repository_root(linked, label="Core"),
                linked,
            )
            state = source_verification._repository_state(linked)
            layout = state.git_metadata_authority.layout
            self.assertEqual(layout.common, root / ".git")
            self.assertEqual(layout.directory.parent, root / ".git" / "worktrees")
            self.assertEqual(len(layout.links), 3)
            _fixture_git(linked, "update-index", "--assume-unchanged", "tracked.txt")
            with self.assertRaisesRegex(verification.VerificationError, "index flags"):
                source_verification._repository_state(linked)

    def test_linked_worktree_requires_exact_reciprocal_registration(self):
        for changed in ("commondir", "gitdir"):
            with (
                self.subTest(changed=changed),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary).resolve() / "repository"
                _create_committed_repository(root)
                linked = root.parent / "linked"
                _fixture_git(root, "worktree", "add", "--detach", str(linked), "HEAD")
                layout = source_verification._git_layout(linked)
                (layout.directory / changed).write_text("/another/location\n")
                with self.assertRaisesRegex(
                    verification.VerificationError, "registration is not exact"
                ):
                    source_verification._git_metadata_authority(linked)

    def test_linked_worktree_rejects_common_object_substitution_and_its_race(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            _create_committed_repository(root)
            linked = root.parent / "linked"
            _fixture_git(root, "worktree", "add", "--detach", str(linked), "HEAD")
            redirect = root / ".git" / "objects" / "info" / "alternates"
            redirect.write_text("/another/objects\n")
            with self.assertRaisesRegex(verification.VerificationError, "substitution"):
                source_verification._git_metadata_authority(linked)
            redirect.unlink()
            original_run = source_verification.subprocess.run

            def raced(*args, **kwargs):
                redirect.write_text("/another/objects\n")
                try:
                    return original_run(*args, **kwargs)
                finally:
                    redirect.unlink()

            with (
                patch.object(source_verification.subprocess, "run", side_effect=raced),
                self.assertRaisesRegex(verification.VerificationError, "failed closed"),
            ):
                source_verification._git(linked, "status", "--porcelain=v1")

    def test_metadata_read_retains_its_size_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary).resolve() / "metadata"
            path.write_bytes(b"x" * 33)
            with (
                patch.object(source_verification, "_MAX_GIT_METADATA_BYTES", 32),
                self.assertRaises(verification.VerificationError),
            ):
                source_verification._owned_metadata_file_snapshot(path, required=True)

    def test_product_inventories_remain_frozen(self) -> None:
        self.assertEqual(
            verification._EXPECTED_TEST_COUNTS,
            {"installed": 67, "source": 71},
        )
        self.assertTrue(
            all(
                "verifier_tests" not in module
                for module in verification._SOURCE_TEST_MODULES
            )
        )

    def test_repository_state_rejects_index_hidden_mutations(self) -> None:
        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with (
                self.subTest(index_flag=index_flag),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary).resolve() / "repository"
                _create_committed_repository(root)
                _fixture_git(root, "update-index", index_flag, "tracked.txt")
                (root / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                self.assertEqual(
                    _fixture_git(
                        root,
                        "status",
                        "--porcelain=v1",
                        "--untracked-files=all",
                    ).stdout,
                    b"",
                )

                with self.assertRaisesRegex(
                    verification.VerificationError,
                    "index flags",
                ):
                    source_verification._repository_state(root)

    def test_index_inventory_binds_stage_mode_oid_and_single_link_bytes(self) -> None:
        for mutation in ("stage", "mode", "oid", "hardlink"):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary).resolve() / "repository"
                _create_committed_repository(root)
                index = source_verification._git(root, "ls-files", "--stage", "-z")
                flags = source_verification._git(root, "ls-files", "-v", "-z")
                if mutation == "stage":
                    index = index.replace(b" 0\t", b" 1\t", 1)
                elif mutation == "mode":
                    (root / "tracked.txt").chmod(0o600)
                elif mutation == "oid":
                    (root / "tracked.txt").write_text(
                        "different bytes\n", encoding="utf-8"
                    )
                else:
                    os.link(root / "tracked.txt", root.parent / "tracked-hardlink")

                with self.assertRaises(verification.VerificationError):
                    source_verification._tracked_digest(root, index=index, flags=flags)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            _create_committed_repository(root)
            index = source_verification._git(root, "ls-files", "--stage", "-z")
            flags = source_verification._git(root, "ls-files", "-v", "-z")
            with self.assertRaisesRegex(
                verification.VerificationError,
                "index flags",
            ):
                source_verification._tracked_digest(
                    root,
                    index=index,
                    flags=flags.replace(b"H ", b"S ", 1),
                )

    def test_persistent_git_redirection_authority_is_rejected(self) -> None:
        cases = {
            "alternates": (Path("objects/info/alternates"), b"redirect\n", False),
            "commondir": (Path("commondir"), b"redirect\n", False),
            "grafts": (Path("info/grafts"), b"redirect\n", False),
            "replace": (Path("refs/replace"), b"", True),
            "packed-replace": (
                Path("packed-refs"),
                b"0" * 40 + b" refs/replace/private\n",
                False,
            ),
        }
        for name, (relative, content, directory) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve() / "repository"
                _create_committed_repository(root)
                candidate = root / ".git" / relative
                candidate.parent.mkdir(parents=True, exist_ok=True)
                if directory:
                    candidate.mkdir()
                else:
                    candidate.write_bytes(content)

                with self.assertRaises(verification.VerificationError):
                    source_verification._git_metadata_authority(root)

    def test_git_call_detects_create_use_delete_redirection_races(self) -> None:
        cases = {
            "alternates": (Path("objects/info/alternates"), "decoy", False),
            "commondir": (Path("commondir"), ".\n", False),
            "grafts": (Path("info/grafts"), "", False),
            "replace": (Path("refs/replace"), "", True),
        }
        for name, (relative, content, directory) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                temporary_root = Path(temporary).resolve()
                root = temporary_root / "repository"
                decoy = temporary_root / "decoy"
                _create_committed_repository(root)
                _create_committed_repository(decoy)
                redirect = root / ".git" / relative
                original_run = source_verification.subprocess.run

                def raced_run(
                    *arguments: object,
                    selected_directory: bool = directory,
                    selected_redirect: Path = redirect,
                    selected_decoy: Path = decoy,
                    selected_content: str = content,
                    selected_run: object = original_run,
                    **keywords: object,
                ) -> object:
                    if selected_directory:
                        selected_redirect.mkdir()
                    else:
                        selected_redirect.write_text(
                            (
                                str(selected_decoy / ".git" / "objects") + "\n"
                                if selected_content == "decoy"
                                else selected_content
                            ),
                            encoding="utf-8",
                        )
                    try:
                        return selected_run(*arguments, **keywords)
                    finally:
                        if selected_directory:
                            selected_redirect.rmdir()
                        else:
                            selected_redirect.unlink()

                with (
                    patch.object(
                        source_verification.subprocess,
                        "run",
                        side_effect=raced_run,
                    ),
                    self.assertRaisesRegex(
                        verification.VerificationError,
                        "failed closed",
                    ),
                ):
                    source_verification._git(
                        root,
                        "rev-parse",
                        "--verify",
                        "HEAD^{commit}",
                    )

    def test_git_call_is_authenticated_closed_and_time_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            _create_committed_repository(root)
            completed = SimpleNamespace(returncode=0, stdout=b"result\n", stderr=b"")
            with (
                patch.dict(
                    os.environ,
                    {
                        "GIT_DIR": "/hostile/git",
                        "GIT_INDEX_FILE": "/hostile/index",
                        "LD_PRELOAD": "/hostile/library",
                        "PATH": "/hostile/bin",
                    },
                    clear=True,
                ),
                patch.object(
                    source_verification.subprocess,
                    "run",
                    return_value=completed,
                ) as run,
            ):
                self.assertEqual(source_verification._git(root, "status"), b"result\n")

            command = run.call_args.args[0]
            environment = run.call_args.kwargs["env"]
            self.assertEqual(
                command[0], str(source_verification._trusted_git_executable()[0])
            )
            self.assertIn(f"--git-dir={root / '.git'}", command)
            self.assertIn(f"--work-tree={root}", command)
            self.assertEqual(
                run.call_args.kwargs["timeout"],
                source_verification._GIT_TIMEOUT_SECONDS,
            )
            self.assertEqual(
                environment, source_verification._trusted_git_environment()
            )
            self.assertTrue(
                {"GIT_DIR", "GIT_INDEX_FILE", "LD_PRELOAD"}.isdisjoint(environment)
            )

    def test_child_environment_is_fixed_private_and_ambient_free(self) -> None:
        hostile = {
            "AWS_SECRET_ACCESS_KEY": "secret",
            "DYLD_INSERT_LIBRARIES": "/hostile/library",
            "GIT_CONFIG_GLOBAL": "/hostile/gitconfig",
            "HTTPS_PROXY": "http://proxy.invalid",
            "PATH": "/hostile/bin",
            "PYTHONPATH": "/hostile/python",
            "TMPDIR": "/hostile/tmp",
        }
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            private_root = Path(temporary).resolve()
            with patch.dict(os.environ, hostile, clear=True):
                environment = verification._controlled_environment(private_root)

            self.assertEqual(environment["HOME"], str(private_root))
            self.assertEqual(environment["TMPDIR"], str(private_root))
            self.assertEqual(environment["PATH"], "/usr/bin:/bin")
            self.assertEqual(environment["LANG"], "C")
            self.assertEqual(environment["LC_ALL"], "C")
            self.assertEqual(environment["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertTrue(
                {
                    "AWS_SECRET_ACCESS_KEY",
                    "DYLD_INSERT_LIBRARIES",
                    "HTTPS_PROXY",
                    "PYTHONPATH",
                }.isdisjoint(environment)
            )

    def test_phase_timeout_cleans_process_group_descendants(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            private_root = Path(temporary).resolve()
            child_pid_path = private_root / "child.pid"
            child_code = (
                "import pathlib, subprocess, sys, time; "
                "child = subprocess.Popen((sys.executable, '-c', "
                "'import time; time.sleep(60)')); "
                f"pathlib.Path({str(child_pid_path)!r}).write_text(str(child.pid)); "
                "time.sleep(60)"
            )
            with self.assertRaisesRegex(
                verification.VerificationError,
                "timed out",
            ):
                verification._run_checked(
                    (sys.executable, "-I", "-B", "-c", child_code),
                    verification._controlled_environment(private_root),
                    1,
                    phase="descendant-cleanup-test",
                )

            child_pid = int(child_pid_path.read_text(encoding="utf-8"))
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                try:
                    os.kill(child_pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.02)
            else:
                self.fail("timed-out verification descendant survived cleanup")


if __name__ == "__main__":
    unittest.main()
