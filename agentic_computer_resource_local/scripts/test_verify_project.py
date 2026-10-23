"""Focused R&D checks for shared-source custody; not the native release gate."""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import computer_sources as sources  # noqa: E402
import verify  # noqa: E402


class ComputerProjectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.context = contextlib.ExitStack()
        self.addCleanup(self.context.close)
        self.temporary = self.context.enter_context(sources._private_verifier_temp_root())
        workspace = Path(
            self.context.enter_context(tempfile.TemporaryDirectory(dir="/private/tmp"))
        ).resolve()
        os.chown(workspace, -1, os.getgid())
        self.root = workspace / "repository"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.project = self.root / "agentic_computer_resource_local"
        self.project.mkdir()
        (self.project / "provider.txt").write_bytes(b"provider\n")
        self.sibling = self.root / "sibling.txt"
        self.sibling.write_bytes(b"sibling\n")
        self.commit()

    def git(self, *arguments: str) -> bytes:
        result = subprocess.run(
            (
                "/usr/bin/git",
                *sources.SYSTEM_GIT_ARGUMENTS,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *arguments,
            ),
            cwd=self.root,
            env=sources._closed_git_environment(self.temporary),
            capture_output=True,
            check=True,
            timeout=5,
        )
        return result.stdout

    def commit(self) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "Disposable source")

    def snapshot(self):
        return sources._repository_snapshot(self.root, temporary_root=self.temporary)

    def test_standalone_and_exact_shared_project_select_their_whole_repository(self) -> None:
        self.assertEqual(self.root, sources.provider_repository_root(self.root))
        self.assertEqual(self.root, sources.provider_repository_root(self.project))
        snapshot = self.snapshot()
        self.assertEqual(self.git("rev-parse", "HEAD").decode().strip(), snapshot.commit)
        self.assertEqual(2, len(snapshot.files))
        self.assertIn(
            ("sibling.txt", 0o644, 8, hashlib.sha256(b"sibling\n").hexdigest()),
            snapshot.files,
        )

    def test_shared_inventory_over_128_files_uses_seven_git_calls_per_snapshot(self) -> None:
        directory = self.root / "other-provider"
        directory.mkdir()
        for number in range(140):
            (directory / f"source-{number}.txt").write_bytes(b"shared committed bytes\n")
        self.commit()
        with patch.object(sources, "_run_git", wraps=sources._run_git) as run:
            before = self.snapshot()
            after = self.snapshot()
        self.assertEqual(before, after)
        self.assertEqual(142, len(before.files))
        self.assertEqual(14, run.call_count)
        self.assertEqual(sources.MAX_GIT_INVOCATION_COUNT, run.call_count)
        batches = [call for call in run.call_args_list if call.args[1:3] == ("cat-file", "--batch")]
        self.assertEqual(2, len(batches))
        self.assertEqual(142, len(batches[0].kwargs["input_bytes"].splitlines()))

    def test_project_selection_never_searches_ancestors_or_accepts_redirects(self) -> None:
        wrong = self.root / "other-project"
        wrong.mkdir()
        nested = self.project / "agentic_computer_resource_local"
        nested.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(self.project, target_is_directory=True)
        for project in (wrong, nested, alias, Path("relative")):
            with self.subTest(project=project), self.assertRaises(sources.VerificationError):
                sources.provider_repository_root(project)
        (self.project / ".git").write_text("gitdir: ../.git\n")
        with self.assertRaises(sources.VerificationError):
            sources.provider_repository_root(self.project)

    def test_changes_and_untracked_or_ignored_material_in_siblings_are_rejected(self) -> None:
        for path, content in ((self.sibling, b"changed\n"), (self.root / "untracked", b"new")):
            prior = path.read_bytes() if path.exists() else None
            try:
                path.write_bytes(content)
                with self.subTest(path=path.name), self.assertRaises(sources.VerificationError):
                    self.snapshot()
            finally:
                if prior is None:
                    path.unlink()
                else:
                    path.write_bytes(prior)
        (self.root / ".gitignore").write_text("ignored\n")
        self.commit()
        (self.root / "ignored").write_bytes(b"ignored content")
        with self.assertRaises(sources.VerificationError):
            self.snapshot()

    def test_hidden_index_flags_cannot_hide_changed_sibling_bytes(self) -> None:
        for flag, undo in (
            ("--assume-unchanged", "--no-assume-unchanged"),
            ("--skip-worktree", "--no-skip-worktree"),
        ):
            with self.subTest(flag=flag):
                self.git("update-index", flag, "sibling.txt")
                self.sibling.write_bytes(b"changed\n")
                with self.assertRaises(sources.VerificationError):
                    self.snapshot()
                self.sibling.write_bytes(b"sibling\n")
                self.git("update-index", undo, "sibling.txt")

    def test_exact_bytes_and_mode_are_checked_even_if_git_status_reports_clean(self) -> None:
        run = sources._run_git

        def clean_status(root, *arguments, **options):
            if arguments[0] == "status":
                return b""
            return run(root, *arguments, **options)

        with patch.object(sources, "_run_git", side_effect=clean_status):
            self.sibling.write_bytes(b"changed\n")
            with self.assertRaisesRegex(sources.VerificationError, "tracked file is invalid"):
                self.snapshot()
            self.sibling.write_bytes(b"sibling\n")
            self.sibling.chmod(0o755)
            with self.assertRaisesRegex(sources.VerificationError, "tracked file is invalid"):
                self.snapshot()

    def test_index_must_match_the_captured_commit_even_if_status_reports_clean(self) -> None:
        self.sibling.write_bytes(b"staged\n")
        self.git("add", "sibling.txt")
        run = sources._run_git

        def clean_status(root, *arguments, **options):
            if arguments[0] == "status":
                return b""
            return run(root, *arguments, **options)

        with (
            patch.object(sources, "_run_git", side_effect=clean_status),
            self.assertRaisesRegex(sources.VerificationError, "differs from its committed tree"),
        ):
            self.snapshot()

    def test_incomplete_or_substituted_batch_content_is_rejected(self) -> None:
        run = sources._run_git
        changes = (
            lambda data: data[:-1],
            lambda data: data + b"unexpected",
            lambda data: b"0" * 40 + data[40:],
            lambda data: data.replace(b" blob ", b" tree ", 1),
            lambda data: data.replace(b"sibling\n", b"changed\n", 1),
        )
        for change in changes:

            def changed_batch(root, *arguments, change=change, **options):
                data = run(root, *arguments, **options)
                return change(data) if arguments[0] == "cat-file" else data

            with (
                self.subTest(change=changes.index(change)),
                patch.object(sources, "_run_git", side_effect=changed_batch),
                self.assertRaises(sources.VerificationError),
            ):
                self.snapshot()

    def test_file_mutation_during_read_is_rejected(self) -> None:
        read = Path.read_bytes

        def mutate(path):
            data = read(path)
            if path == self.sibling:
                path.write_bytes(b"changed\n")
            return data

        with (
            patch.object(Path, "read_bytes", mutate),
            self.assertRaisesRegex(sources.VerificationError, "tracked file is invalid"),
        ):
            self.snapshot()

    def test_main_uses_project_for_tests_and_whole_repository_for_both_source_checks(self) -> None:
        catalog = verify.core.CoreCatalogSnapshot(self.temporary.path, "0" * 64)
        snapshot = sources._repository_snapshot
        for changed in (False, True):

            def run_suite(mode, changed=changed, **_options):
                if changed and mode == "core-integration":
                    self.sibling.write_bytes(b"changed\n")

            with (
                patch.object(verify, "PROJECT_ROOT", self.project),
                patch.object(sources, "_repository_snapshot", wraps=snapshot) as snapshots,
                patch.object(
                    verify.core, "_installed_core_package_root", return_value=self.temporary.path
                ),
                patch.object(verify.core, "_installed_core_file_snapshot", return_value=()),
                patch.object(verify.core, "_core_catalog_snapshot", return_value=catalog),
                patch.object(verify.core, "_require_loaded_core_provenance"),
                patch.object(verify, "_run_ruff", return_value=True) as lint,
                patch.object(verify, "_native_evidence_eligible", return_value=True),
                patch.object(verify, "_run_suite_phase", side_effect=run_suite) as suites,
                patch.object(verify, "_isolated_supervisor_uses_installed_core", return_value=True),
                patch.object(
                    verify, "_loaded_provider_modules_use_selected_checkout", return_value=True
                ),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(int(changed), verify.main(["--installed-core"]))
            self.assertEqual(
                [self.root, self.root], [call.args[0] for call in snapshots.call_args_list]
            )
            self.assertEqual(self.project, lint.call_args.args[0])
            self.assertEqual(3, suites.call_count)
            self.assertTrue(
                all(call.kwargs["project_root"] == self.project for call in suites.call_args_list)
            )


if __name__ == "__main__":
    unittest.main()
