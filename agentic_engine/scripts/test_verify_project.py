"""Focused project/source and staging checks outside the Engine runtime inventory."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

VERIFY_PATH = Path(__file__).with_name("verify.py")
SPEC = importlib.util.spec_from_file_location("engine_verify_project_test", VERIFY_PATH)
assert SPEC is not None and SPEC.loader is not None
verify = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = verify
SPEC.loader.exec_module(verify)
sources = verify.sources


def git(root: Path, *arguments: str) -> str:
    result = subprocess.run(
        [sources.trusted_git_executable(), "-C", str(root), *arguments],
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=sources.trusted_git_environment(),
        timeout=sources.GIT_TIMEOUT_SECONDS,
    )
    return result.stdout.decode().strip()


def commit(root: Path) -> None:
    git(root, "add", ".")
    git(
        root,
        "-c",
        "user.name=Verifier Test",
        "-c",
        "user.email=verifier@example.invalid",
        "commit",
        "-qm",
        "fixture",
    )


def write_fixture_source(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o644)


def manifest(root: Path, plugin_id: str, artifacts: tuple[str, ...]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    write_fixture_source(
        root / "plugin.json", json.dumps({"id": plugin_id, "runtime_artifacts": artifacts}) + "\n"
    )
    for relative in artifacts:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        write_fixture_source(target, "# runtime fixture\n")


def catalog(root: Path) -> None:
    for name in ("core.models", "core.agent_runtime", "core.tools", "core.context_assembly"):
        directory = root / name
        directory.mkdir(parents=True)
        write_fixture_source(directory / "plugin.json", json.dumps({"id": "ai.branespace." + name}))


class ProjectSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="engine-source-layout-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve(strict=True)
        os.chown(self.work, -1, os.getegid())
        self.calls = []
        self.catalog = self.work / "contracts"
        catalog(self.catalog)

    def fixture(self, *, shared: bool = True) -> tuple[Path, Path, Path, Path]:
        parent = self.work / "plugins"
        engine = parent / "agentic_engine"
        openai = parent / "provider.openai"
        ollama = parent / "provider.ollama"
        compaction = parent / "context.compaction"
        manifest(compaction, "ai.branespace.context.compaction", ("compact.py",))
        manifest(engine, "ai.branespace.core.agentic_engine", verify.RUNTIME_ARTIFACTS)
        manifest(openai, "ai.branespace.provider.openai", ("provider/__init__.py",))
        manifest(ollama, "ai.branespace.provider.ollama", ("provider.py",))
        for root in (parent,) if shared else (engine, openai, ollama, compaction):
            write_fixture_source(root / ".gitignore", "*.local\n")
            git(root, "init", "-q", "-b", "main")
            commit(root)
        return engine, openai, ollama, compaction

    def run_verifier(
        self, projects: tuple[Path, Path, Path, Path], *, phase=None, compaction_override=None
    ):
        engine, openai, ollama, compaction = projects
        arguments = argparse.Namespace(
            installed_core=True,
            core_commit=None,
            compaction_provider_repository=(
                compaction_override if (engine.parent / ".git").is_dir() else compaction
            ),
            core_contract_catalog=self.catalog,
            openai_provider_repository=openai,
            ollama_provider_repository=ollama,
        )

        def record(command, **options):
            self.calls.append((command, options))
            if phase is not None:
                phase()

        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch.object(verify, "PROJECT_ROOT", engine),
            mock.patch.object(verify, "installed_core_package_root", return_value=self.work),
            mock.patch.object(verify, "run_checked", side_effect=record),
        ):
            return verify.verify(arguments)

    def test_shared_checkout_is_checked_once_before_and_once_after(self) -> None:
        projects = self.fixture()
        with mock.patch.object(
            sources, "repository_state", wraps=sources.repository_state
        ) as state:
            result = self.run_verifier(projects)
        self.assertEqual([call.args[0] for call in state.call_args_list], [projects[0].parent] * 2)
        self.assertEqual(len(self.calls), 3)
        payload = json.loads(self.calls[0][0][-1])
        self.assertEqual(payload["project_root"], str(projects[0]))
        self.assertEqual(result["agentic_engine_subdirectory"], "agentic_engine")
        self.assertEqual(result["openai_provider_subdirectory"], "provider.openai")
        self.assertEqual(result["ollama_provider_subdirectory"], "provider.ollama")
        self.assertEqual(result["compaction_provider_subdirectory"], "context.compaction")
        self.assertEqual(result["agentic_engine_commit"], result["compaction_provider_commit"])
        self.assertEqual(result["agentic_engine_commit"], result["openai_provider_commit"])
        self.assertEqual(result["agentic_engine_commit"], result["ollama_provider_commit"])
        environment = self.calls[0][1]["environment"]
        self.assertEqual(environment[verify.OPENAI_PROVIDER_REPOSITORY_ENV], str(projects[1]))
        self.assertEqual(environment[verify.OLLAMA_PROVIDER_REPOSITORY_ENV], str(projects[2]))
        self.assertEqual(environment[verify.COMPACTION_REPOSITORY_ENV], str(projects[3]))

    def test_shared_checkout_rejects_an_independent_compaction_override(self) -> None:
        projects = self.fixture()
        with self.assertRaisesRegex(sources.VerificationError, "Engine's shared checkout"):
            self.run_verifier(projects, compaction_override=self.work / "outside")
        self.assertEqual(self.calls, [])

    def test_standalone_projects_keep_separate_repository_identity(self) -> None:
        projects = self.fixture(shared=False)
        with mock.patch.object(
            sources, "repository_state", wraps=sources.repository_state
        ) as state:
            result = self.run_verifier(projects)
        self.assertEqual(state.call_count, 8)
        for name in ("agentic_engine", "openai_provider", "ollama_provider", "compaction_provider"):
            self.assertEqual(result[f"{name}_subdirectory"], ".")

    def test_phase_working_directory_remains_the_engine_project(self) -> None:
        engine, *_ = self.fixture()
        with mock.patch.object(verify, "PROJECT_ROOT", engine):
            verify.run_checked(
                (
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    "import os,sys;assert os.getcwd()==sys.argv[1]",
                    str(engine),
                ),
                environment={"PATH": sources.TRUSTED_SYSTEM_PATH},
                timeout_seconds=5,
                label="project working directory",
            )

    def test_sibling_untracked_and_ignored_files_block_execution(self) -> None:
        projects = self.fixture()
        for name in ("untracked.txt", "ignored.local"):
            with self.subTest(name=name):
                extra = projects[0].parent / name
                extra.write_text("unexpected")
                try:
                    with self.assertRaisesRegex(sources.VerificationError, "byte-clean"):
                        self.run_verifier(projects)
                    self.assertEqual(self.calls, [])
                finally:
                    extra.unlink()

    def test_provider_mutation_during_phase_fails_final_repository_check(self) -> None:
        projects = self.fixture()
        with self.assertRaisesRegex(sources.VerificationError, "byte-clean"):
            self.run_verifier(
                projects, phase=lambda: (projects[1] / "provider/__init__.py").write_text("changed")
            )

    def test_catalog_inside_shared_repository_is_rejected(self) -> None:
        projects = self.fixture()
        self.catalog = projects[0].parent / "contracts"
        catalog(self.catalog)
        commit(projects[0].parent)
        with self.assertRaisesRegex(sources.VerificationError, "outside candidate repositories"):
            self.run_verifier(projects)
        self.assertEqual(self.calls, [])

    def test_overlapping_project_arguments_are_rejected(self) -> None:
        engine, openai, _ollama, compaction = self.fixture(shared=False)
        with self.assertRaisesRegex(sources.VerificationError, "must not overlap"):
            self.run_verifier((engine, openai, openai, compaction))
        self.assertEqual(self.calls, [])

    def test_nested_or_aliased_project_cannot_select_an_ancestor_checkout(self) -> None:
        engine, *_ = self.fixture()
        nested = engine / "nested" / "agentic_engine"
        nested.mkdir(parents=True)
        alias = self.work / "alias"
        alias.symlink_to(engine, target_is_directory=True)
        for project in (nested, alias, Path("agentic_engine")):
            with self.subTest(project=project), self.assertRaises(sources.VerificationError):
                sources.project_source(project, project_name="agentic_engine", label="Engine")

    def test_provider_inventory_rejects_escape_duplicate_and_linked_files(self) -> None:
        project = self.work / "provider"
        manifest(project, "provider.fixture", ("runtime.py",))
        path = project / "plugin.json"
        valid = path.read_text()
        outside = self.work / "outside.py"
        outside.write_text("outside")
        for relative in (
            "../outside.py",
            str(outside),
            "./runtime.py",
            "package/../runtime.py",
            "runtime.py\\extra",
        ):
            with self.subTest(relative=relative):
                value = json.loads(valid)
                value["runtime_artifacts"] = [relative]
                path.write_text(json.dumps(value))
                with self.assertRaisesRegex(sources.VerificationError, "path is invalid"):
                    sources.provider_runtime_files(project, plugin_id="provider.fixture")
        value = json.loads(valid)
        value["runtime_artifacts"] *= 2
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(sources.VerificationError, "path is invalid"):
            sources.provider_runtime_files(project, plugin_id="provider.fixture")
        path.write_text(valid)
        (project / "runtime.py").unlink()
        (project / "runtime.py").symlink_to(outside)
        with self.assertRaisesRegex(sources.VerificationError, "single-link"):
            sources.provider_runtime_files(project, plugin_id="provider.fixture")

    def test_current_model_provider_packages_are_staged_in_full(self) -> None:
        sys.path.insert(0, str(VERIFY_PATH.parents[1]))
        from tests.test_production_provider_composition import _stage_external_provider

        destination = self.work / "staged"
        destination.mkdir()
        repository = VERIFY_PATH.parents[2]
        for name in ("provider.openai", "provider.ollama", "context.compaction"):
            project = repository / name
            _stage_external_provider(
                destination,
                repository=project,
                plugin_dirname=name,
                plugin_id="ai.branespace." + name,
            )
            files = sources.provider_runtime_files(project, plugin_id="ai.branespace." + name)
            actual = {
                path.relative_to(destination / name).as_posix()
                for path in (destination / name).rglob("*")
                if path.is_file()
            }
            self.assertEqual(actual, set(files))
            for relative in files:
                self.assertEqual(
                    (destination / name / relative).read_bytes(), (project / relative).read_bytes()
                )
        self.assertTrue((destination / "provider.openai/openai_provider/__init__.py").is_file())


if __name__ == "__main__":
    unittest.main()
