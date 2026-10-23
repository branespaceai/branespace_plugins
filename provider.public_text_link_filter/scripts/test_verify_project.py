"""Focused source-layout regressions, separate from the frozen provider runtime suite."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

VERIFY_PATH = Path(__file__).with_name("verify.py")
SPEC = importlib.util.spec_from_file_location(
    "provider.public_text_link_filter_verify_project_test", VERIFY_PATH
)
assert SPEC is not None and SPEC.loader is not None
verify = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = verify
SPEC.loader.exec_module(verify)
sources = verify.sources


def git(root: Path, *arguments: str) -> str:
    executable, _identity = sources._trusted_git_executable()
    with sources._private_temporary_root() as temporary:
        result = subprocess.run(
            [str(executable), "--literal-pathspecs", "-C", str(root), *arguments],
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=sources._trusted_git_environment(temporary),
            timeout=sources._GIT_TIMEOUT_SECONDS,
        )
    return result.stdout.decode().strip()


class ProjectSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="provider-source-layout-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve(strict=True)
        self.calls = []
        self.output = io.StringIO()

    def fixture(self, *, standalone: bool = False) -> Path:
        # macOS /private/tmp inherits wheel; the verifier requires our effective group.
        os.chown(self.root, -1, os.getegid())
        project = self.root if standalone else self.root / "provider.public_text_link_filter"
        (project / "scripts").mkdir(parents=True)
        (project / "scripts" / "verify.py").write_text("# verifier fixture\n")
        (project / "plugin.json").write_text("{}\n")
        (project / verify._RUNTIME_FILE).write_text("# runtime fixture\n")
        (self.root / "sibling").mkdir()
        (self.root / "sibling" / "tracked.txt").write_text("original\n")
        (self.root / ".gitignore").write_text("*.local\n")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", ".")
        git(
            self.root,
            "-c",
            "user.name=Verifier Test",
            "-c",
            "user.email=verifier@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        return project

    def phase(self, command, **options) -> None:
        self.calls.append((command, options))

    def run_verifier(self, project: Path, *, phase=None):
        prefix = Path(sys.prefix).resolve(strict=True)
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            contextlib.redirect_stdout(self.output),
            mock.patch.object(verify, "_ROOT", project),
            mock.patch.object(
                verify,
                "_installed_core_package_root",
                return_value=(prefix, prefix / "lib" / "branespace"),
            ),
            mock.patch.object(verify, "_run_checked", side_effect=phase or self.phase),
        ):
            return verify._verify_installed()

    def test_standalone_and_catalog_keep_project_execution_and_full_repository_identity(
        self,
    ) -> None:
        for standalone in (True, False):
            # Each layout gets an independent Git checkout.
            with (
                self.subTest(standalone=standalone),
                tempfile.TemporaryDirectory(dir="/tmp") as directory,
            ):
                self.root = Path(directory).resolve(strict=True)
                self.calls.clear()
                project = self.fixture(standalone=standalone)
                summary = self.run_verifier(project)
                self.assertEqual(summary["provider_commit"], git(self.root, "rev-parse", "HEAD"))
                self.assertEqual(
                    summary["provider_subdirectory"],
                    "." if standalone else "provider.public_text_link_filter",
                )
                self.assertEqual(len(self.calls), 3)
                command = self.calls[0][0]
                self.assertEqual(command[command.index("--_provider-root") + 1], str(project))
                self.assertEqual(
                    summary["manifest_digest"], verify._artifact_binding(project).manifest_digest
                )
                self.assertEqual(
                    summary["runtime_digest"], verify._artifact_binding(project).runtime_digest
                )
                for _command, options in self.calls:
                    self.assertNotIn("PYTHONPATH", options["environment"])

    def test_sibling_changes_are_rejected_before_any_phase(self) -> None:
        project = self.fixture()
        for name, content in (
            ("tracked.txt", "changed\n"),
            ("extra.txt", "extra\n"),
            ("ignored.local", "ignored\n"),
        ):
            with self.subTest(sibling=name):
                target = self.root / "sibling" / name
                target.write_text(content)
                try:
                    with self.assertRaises(sources.VerificationError):
                        self.run_verifier(project)
                    self.assertEqual(self.calls, [])
                finally:
                    if name == "tracked.txt":
                        target.write_text("original\n")
                    else:
                        target.unlink()

    def test_post_phase_check_rejects_changed_sibling_without_success(self) -> None:
        project = self.fixture()

        def change_sibling(command, **options):
            self.phase(command, **options)
            (self.root / "sibling" / "tracked.txt").write_text("changed during phase\n")

        with self.assertRaises(sources.VerificationError):
            self.run_verifier(project, phase=change_sibling)
        self.assertEqual(len(self.calls), 3)
        self.assertNotIn('"passed"', self.output.getvalue())

    def test_project_alias_nested_checkout_and_git_redirection_are_refused(self) -> None:
        project = self.fixture()
        alias = self.root / "alias"
        alias.symlink_to(project, target_is_directory=True)
        with self.assertRaises(sources.VerificationError):
            sources.provider_repository_root(alias)
        alias.unlink()
        nested = self.root / "nested" / "provider.public_text_link_filter"
        nested.mkdir(parents=True)
        with self.assertRaises(sources.VerificationError):
            self.run_verifier(nested)
        (project / ".git").symlink_to(self.root / ".git", target_is_directory=True)
        with self.assertRaises(sources.VerificationError):
            self.run_verifier(project)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
