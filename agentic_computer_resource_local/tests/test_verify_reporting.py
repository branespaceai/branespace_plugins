from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, call, patch

from support import system_compiler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = PROJECT_ROOT / "scripts" / "verify.py"


def load_verify_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "local_computer_provider_verify",
        VERIFY_PATH,
    )
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load provider verification module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def patched_main_verification(
    verify: ModuleType,
    *,
    eligible: bool = True,
    native_passes: bool = True,
    integration_passes: bool = True,
    repository_changes: bool = False,
):
    initial = verify.RepositorySnapshot("0" * 40, b"index", b"flags", ())
    final = (
        verify.RepositorySnapshot("1" * 40, b"index", b"flags", ())
        if repository_changes
        else initial
    )
    catalog = verify.CoreCatalogSnapshot(PROJECT_ROOT, "0" * 64)
    source = Mock()
    native = Mock()
    integration = Mock()

    def run_suite(mode: str, **_kwargs) -> None:
        selected = {
            "source": (source, True),
            "native": (native, native_passes),
            "core-integration": (integration, integration_passes),
        }[mode]
        selected[0]()
        if not selected[1]:
            raise verify.VerificationError(f"fixed {mode} verification failed")

    with (
        patch.object(verify, "_repository_snapshot", side_effect=(initial, final)) as repository,
        patch.object(
            verify,
            "_installed_core_package_root",
            return_value=PROJECT_ROOT,
        ),
        patch.object(verify, "_installed_core_file_snapshot", side_effect=((), ())),
        patch.object(verify, "_core_catalog_snapshot", side_effect=(catalog, catalog)),
        patch.object(verify, "_run_ruff", return_value=True),
        patch.object(verify, "_run_suite_phase", side_effect=run_suite),
        patch.object(
            verify,
            "_native_evidence_eligible",
            return_value=eligible,
        ),
        patch.object(
            verify,
            "_isolated_supervisor_uses_installed_core",
            return_value=True,
        ) as isolated,
        patch.object(verify, "_require_loaded_core_provenance"),
        patch.object(
            verify,
            "_loaded_provider_modules_use_selected_checkout",
            return_value=True,
        ),
    ):
        yield SimpleNamespace(
            repository=repository,
            source=source,
            isolated=isolated,
            native=native,
            integration=integration,
        )


class VerifyReportingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.verify = load_verify_module()

    def eligible(
        self,
        *,
        platform: str = "darwin",
        os_name: str = "posix",
        uid: int = 501,
        euid: int = 501,
        gid: int = 20,
        egid: int = 20,
        disposition=None,
        compiler: str | None = "/usr/bin/cc",
        interpreter_qualified: bool = True,
        launcher_qualified: bool = True,
    ) -> bool:
        disposition = self.verify.signal.SIG_DFL if disposition is None else disposition
        with (
            patch.object(self.verify.sys, "platform", platform),
            patch.object(self.verify.os, "name", os_name),
            patch.object(self.verify.os, "getuid", return_value=uid),
            patch.object(self.verify.os, "geteuid", return_value=euid),
            patch.object(self.verify.os, "getgid", return_value=gid),
            patch.object(self.verify.os, "getegid", return_value=egid),
            patch.object(
                self.verify.signal,
                "getsignal",
                return_value=disposition,
            ),
            patch.object(
                self.verify,
                "_authenticated_system_compiler",
                return_value=(Path(compiler or "/usr/bin/cc"), SimpleNamespace()),
                side_effect=(
                    None
                    if compiler is not None
                    else self.verify.VerificationError("compiler is unavailable")
                ),
            ),
            patch.object(self.verify, "_closed_compile_environment", return_value={}),
            patch.object(
                self.verify,
                "_production_interpreter_qualified",
                return_value=interpreter_qualified,
            ),
            patch.object(
                self.verify,
                "_production_launcher_qualified",
                return_value=launcher_qualified,
            ),
        ):
            return self.verify._native_evidence_eligible(
                PROJECT_ROOT,
                PROJECT_ROOT / "installed-core",
                temporary_root=SimpleNamespace(),
            )

    def test_native_evidence_eligibility_matches_every_native_gate(self) -> None:
        self.assertTrue(self.eligible())
        rejected = (
            {"platform": "linux"},
            {"os_name": "nt"},
            {"uid": 0, "euid": 0},
            {"euid": 502},
            {"egid": 21},
            {"disposition": object()},
            {"compiler": None},
            {"interpreter_qualified": False},
            {"launcher_qualified": False},
        )
        for kwargs in rejected:
            with self.subTest(kwargs=kwargs):
                self.assertFalse(self.eligible(**kwargs))

        with (
            patch.object(self.verify.sys, "platform", "darwin"),
            patch.object(self.verify.os, "name", "posix"),
            patch.object(
                self.verify.os,
                "getuid",
                side_effect=AttributeError("unavailable"),
            ),
        ):
            self.assertFalse(
                self.verify._native_evidence_eligible(
                    PROJECT_ROOT,
                    PROJECT_ROOT / "installed-core",
                    temporary_root=SimpleNamespace(),
                )
            )

    def test_dedicated_native_suite_rejects_a_missing_test_set(self) -> None:
        stderr = io.StringIO()
        with (
            patch.object(
                self.verify.unittest.defaultTestLoader,
                "discover",
                return_value=unittest.TestSuite(),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            established = self.verify._run_dedicated_native_evidence_suite(PROJECT_ROOT)
        self.assertFalse(established)
        self.assertIn("exact expected test set", stderr.getvalue())

    def test_dedicated_core_integration_rejects_a_missing_test_set(self) -> None:
        stderr = io.StringIO()
        with (
            patch.object(
                self.verify.unittest.defaultTestLoader,
                "discover",
                return_value=unittest.TestSuite(),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            established = self.verify._run_dedicated_core_integration_suite(PROJECT_ROOT)
        self.assertFalse(established)
        self.assertIn("exact expected test set", stderr.getvalue())

        case = type(
            "FrozenCoreIntegrationCase",
            (unittest.TestCase,),
            {
                name: (lambda self: None)
                for name in self.verify.EXPECTED_CORE_INTEGRATION_TEST_METHODS
            },
        )
        exact_suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
        skipped_result = unittest.TestResult()
        skipped_result.testsRun = len(self.verify.EXPECTED_CORE_INTEGRATION_TEST_METHODS)
        skipped_result.skipped.append(
            (next(self.verify._iter_tests(exact_suite)), "skip is not evidence")
        )
        with (
            patch.object(
                self.verify.unittest.defaultTestLoader,
                "discover",
                return_value=exact_suite,
            ),
            patch.object(
                self.verify.unittest,
                "TextTestRunner",
                return_value=SimpleNamespace(run=lambda _suite: skipped_result),
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertFalse(self.verify._run_dedicated_core_integration_suite(PROJECT_ROOT))

    def test_source_suite_excludes_both_dedicated_effectful_modules(self) -> None:
        suite = unittest.TestSuite(
            unittest.FunctionTestCase(lambda: None)
            for _ in range(self.verify.EXPECTED_SOURCE_TEST_COUNT)
        )
        result = SimpleNamespace(
            wasSuccessful=lambda: True,
            testsRun=self.verify.EXPECTED_SOURCE_TEST_COUNT,
            skipped=[
                (SimpleNamespace(_testMethodName=name), "historical target-only fixture")
                for name in self.verify.EXPECTED_SOURCE_SKIP_METHODS
            ],
            errors=[],
            failures=[],
            expectedFailures=[],
            unexpectedSuccesses=[],
        )
        with (
            patch.object(self.verify, "_load_named_suite", return_value=suite),
            patch.object(
                self.verify.unittest,
                "TextTestRunner",
                return_value=SimpleNamespace(run=lambda _suite: result),
            ),
        ):
            self.assertTrue(self.verify._run_source_suite(PROJECT_ROOT))

        self.assertIn("test_fixture_repository_boundaries", self.verify.SOURCE_TEST_MODULES)
        self.assertNotIn("test_macos_private_executor_native", self.verify.SOURCE_TEST_MODULES)
        self.assertNotIn(
            "test_macos_provider_core_integration",
            self.verify.SOURCE_TEST_MODULES,
        )

        self.assertLessEqual(
            self.verify.VERIFIER_PHASE_TIMEOUT_BUDGET_SECONDS,
            self.verify.CORE_WRAPPER_PHASE_TIMEOUT_SECONDS,
        )
        catalog = self.verify.CoreCatalogSnapshot(PROJECT_ROOT, "0" * 64)
        with self.verify._private_verifier_temp_root() as verifier_temp:
            metadata = verifier_temp.path.lstat()
            self.assertEqual(verifier_temp.path, verifier_temp.path.resolve(strict=True))
            self.assertEqual(Path("/tmp").resolve(strict=True), verifier_temp.path.parent)
            self.assertEqual(os.geteuid(), metadata.st_uid)
            self.assertEqual(0o700, metadata.st_mode & 0o777)

            hostile_environment = {
                "AWS_ACCESS_KEY_ID": "ambient-secret",
                "DYLD_INSERT_LIBRARIES": "/tmp/hostile.dylib",
                "GIT_DIR": "/tmp/hostile-git",
                "HTTPS_PROXY": "http://hostile.invalid",
                "OPENAI_API_KEY": "ambient-secret",
                "PATH": "/tmp/hostile-bin",
                "PYTHONPATH": "/tmp/hostile-python",
            }
            with patch.dict(os.environ, hostile_environment, clear=False):
                environment = self.verify._verification_environment(
                    verifier_temp,
                    catalog,
                )
            self.assertEqual("/usr/bin:/bin", environment["PATH"])
            self.assertEqual(os.fspath(verifier_temp.path), environment["TMPDIR"])
            self.assertEqual(os.fspath(verifier_temp.path), environment["HOME"])
            for name, value in hostile_environment.items():
                self.assertNotEqual(value, environment.get(name))

            fake_bin = verifier_temp.path / "hostile-bin"
            fake_bin.mkdir()
            fake_python = fake_bin / "python"
            fake_marker = verifier_temp.path / "hostile-path-ran"
            fake_python.write_text(
                f"#!/bin/sh\nprintf hostile > {fake_marker}\n",
                encoding="utf-8",
            )
            fake_python.chmod(0o755)
            child_marker = verifier_temp.path / "closed-child-ran"
            self.verify._run_checked_phase(
                (
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    (
                        "import os, pathlib, sys; "
                        "assert os.environ['PATH'] == '/usr/bin:/bin'; "
                        "assert 'OPENAI_API_KEY' not in os.environ; "
                        "pathlib.Path(sys.argv[1]).write_text('ok', encoding='ascii')"
                    ),
                    os.fspath(child_marker),
                ),
                project_root=PROJECT_ROOT,
                environment=environment,
                temporary_root=verifier_temp,
                phase="adversarial-closed-environment",
                timeout=5,
            )
            self.assertEqual("ok", child_marker.read_text(encoding="ascii"))
            self.assertFalse(fake_marker.exists())

            verifier_temp.path.chmod(0o755)
            try:
                with self.assertRaisesRegex(
                    self.verify.VerificationError,
                    "temp root is invalid",
                ):
                    self.verify._require_private_verifier_temp_current(verifier_temp)
            finally:
                verifier_temp.path.chmod(0o700)
            self.verify._require_private_verifier_temp_current(verifier_temp)

            terminated_groups: list[int] = []
            real_terminate = self.verify._terminate_process_group

            def record_termination(process) -> None:
                terminated_groups.append(process.pid)
                real_terminate(process)

            with (
                patch.object(
                    self.verify,
                    "_terminate_process_group",
                    side_effect=record_termination,
                ),
                self.assertRaisesRegex(
                    self.verify.VerificationError,
                    "timed out",
                ),
            ):
                self.verify._run_checked_phase(
                    (
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        "import time; time.sleep(60)",
                    ),
                    project_root=PROJECT_ROOT,
                    environment=environment,
                    temporary_root=verifier_temp,
                    phase="adversarial-timeout",
                    timeout=1,
                )

            descendant_process = Mock(pid=12345)
            descendant_process.wait.side_effect = (0, 0, 0)
            with (
                patch.object(
                    self.verify.subprocess,
                    "Popen",
                    return_value=descendant_process,
                ),
                patch.object(
                    self.verify,
                    "_process_group_exists",
                    side_effect=(True, True, False),
                ),
                patch.object(
                    self.verify,
                    "_signal_process_group",
                ) as signal_group,
                patch.object(
                    self.verify,
                    "_require_private_verifier_temp_current",
                    return_value=verifier_temp.path,
                ),
                self.assertRaisesRegex(
                    self.verify.VerificationError,
                    "left descendants",
                ),
            ):
                self.verify._run_checked_phase(
                    (sys.executable, "-I", "-B", "-c", "pass"),
                    project_root=PROJECT_ROOT,
                    environment=environment,
                    temporary_root=verifier_temp,
                    phase="adversarial-descendant",
                    timeout=5,
                )
            self.assertEqual(
                [
                    call(12345, self.verify.signal.SIGTERM),
                    call(12345, self.verify.signal.SIGKILL),
                ],
                signal_group.call_args_list,
            )
            self.assertEqual(1, len(terminated_groups))
            for group_id in terminated_groups:
                self.assertFalse(self.verify._process_group_exists(group_id))

            survivor_process = Mock(pid=54321)
            survivor_process.wait.return_value = 0
            with (
                patch.object(self.verify, "_process_group_exists", return_value=True),
                patch.object(self.verify, "_signal_process_group"),
                patch.object(
                    self.verify,
                    "_wait_for_process_group_exit",
                    return_value=False,
                ),
                self.assertRaisesRegex(
                    self.verify.VerificationError,
                    "survived cleanup",
                ),
            ):
                self.verify._terminate_process_group(survivor_process)

            for runner_name, child_method in (
                ("_run_checked_phase", "wait"),
                ("_run_captured_phase", "communicate"),
            ):
                with self.subTest(base_exception_runner=runner_name):
                    interrupted_process = Mock(pid=65432, returncode=None)
                    getattr(interrupted_process, child_method).side_effect = KeyboardInterrupt
                    with (
                        patch.object(
                            self.verify.subprocess,
                            "Popen",
                            return_value=interrupted_process,
                        ),
                        patch.object(
                            self.verify,
                            "_terminate_process_group",
                        ) as cleanup,
                        self.assertRaises(KeyboardInterrupt),
                    ):
                        if runner_name == "_run_checked_phase":
                            self.verify._run_checked_phase(
                                (sys.executable, "-I", "-B", "-c", "pass"),
                                project_root=PROJECT_ROOT,
                                environment=environment,
                                temporary_root=verifier_temp,
                                phase="adversarial-interrupt",
                                timeout=5,
                            )
                        else:
                            self.verify._run_captured_phase(
                                (sys.executable, "-I", "-B", "-c", "pass"),
                                environment=environment,
                                temporary_root=verifier_temp,
                                phase="adversarial-captured-interrupt",
                                timeout=5,
                            )
                    cleanup.assert_called_once_with(interrupted_process)

            with patch.object(self.verify, "_run_checked_phase") as run_phase:
                for mode, timeout in (
                    ("source", self.verify.SOURCE_SUITE_TIMEOUT_SECONDS),
                    ("native", self.verify.NATIVE_SUITE_TIMEOUT_SECONDS),
                    (
                        "core-integration",
                        self.verify.CORE_INTEGRATION_SUITE_TIMEOUT_SECONDS,
                    ),
                ):
                    self.verify._run_suite_phase(
                        mode,
                        project_root=PROJECT_ROOT,
                        environment=environment,
                        temporary_root=verifier_temp,
                        timeout=timeout,
                    )
            self.assertEqual(3, run_phase.call_count)
            for phase_call in run_phase.call_args_list:
                command = phase_call.args[0]
                self.assertEqual((sys.executable, "-I", "-B"), command[:3])
                self.assertEqual("--_suite-child", command[4])
                self.assertIs(environment, phase_call.kwargs["environment"])
                self.assertIs(verifier_temp, phase_call.kwargs["temporary_root"])

            with (
                patch.object(self.verify, "_ruff_executable", return_value=Path("/ruff")),
                patch.object(self.verify, "_run_checked_phase") as run_ruff_phase,
            ):
                self.assertTrue(
                    self.verify._run_ruff(
                        PROJECT_ROOT,
                        environment=environment,
                        temporary_root=verifier_temp,
                    )
                )
            self.assertEqual(2, run_ruff_phase.call_count)
            for phase_call in run_ruff_phase.call_args_list:
                self.assertEqual(
                    self.verify.RUFF_PHASE_TIMEOUT_SECONDS,
                    phase_call.kwargs["timeout"],
                )
                self.assertIs(environment, phase_call.kwargs["environment"])
                self.assertIs(verifier_temp, phase_call.kwargs["temporary_root"])

    def test_isolated_supervisor_must_import_from_installed_core(self) -> None:
        import branespace

        core_package_root = Path(branespace.__file__).resolve(strict=True).parent
        selected_worker = core_package_root / "app" / "runtime" / "computer_supervisor_worker.py"
        selected_package = core_package_root / "__init__.py"
        cases = (
            ((selected_package, selected_worker), True),
            ((PROJECT_ROOT / "README.md", selected_worker), False),
            ((VERIFY_PATH, selected_worker), False),
            ((selected_package, VERIFY_PATH), False),
        )
        environment = {"PATH": self.verify.TRUSTED_CHILD_PATH}
        temporary_root = SimpleNamespace(path=PROJECT_ROOT)
        for imported_paths, expected in cases:
            with (
                self.subTest(imported_paths=imported_paths),
                patch.object(
                    self.verify,
                    "_run_captured_phase",
                    return_value="".join(f"{path}\n" for path in imported_paths).encode(),
                ) as run_phase,
            ):
                self.assertIs(
                    expected,
                    self.verify._isolated_supervisor_uses_installed_core(
                        core_package_root,
                        environment=environment,
                        temporary_root=temporary_root,
                    ),
                )
                self.assertEqual(
                    run_phase.call_args.args[0][1:4],
                    ("-I", "-B", "-c"),
                )
                self.assertIs(environment, run_phase.call_args.kwargs["environment"])
                self.assertIs(
                    temporary_root,
                    run_phase.call_args.kwargs["temporary_root"],
                )
                self.assertEqual(
                    self.verify.ISOLATED_SUPERVISOR_TIMEOUT_SECONDS,
                    run_phase.call_args.kwargs["timeout"],
                )

        integration_path = PROJECT_ROOT / "tests" / "test_macos_provider_core_integration.py"
        integration_tree = ast.parse(integration_path.read_text(encoding="utf-8"))
        spawn_function = next(
            node
            for node in integration_tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "_spawn_isolated_parent_death_harness"
        )
        arguments_assignment = next(
            node
            for node in spawn_function.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "arguments" for target in node.targets
            )
        )
        self.assertIsInstance(arguments_assignment.value, ast.Tuple)
        assert isinstance(arguments_assignment.value, ast.Tuple)
        self.assertEqual(
            tuple(
                element.value if isinstance(element, ast.Constant) else None
                for element in arguments_assignment.value.elts[1:3]
            ),
            ("-I", "-B"),
        )
        integration_literals = {
            node.value
            for node in ast.walk(spawn_function)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        self.assertIn("--core-catalog-root", integration_literals)
        self.assertNotIn("--core-root", integration_literals)
        environment_function = next(
            node
            for node in integration_tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "_isolated_parent_death_environment"
        )
        environment_return = next(
            node for node in environment_function.body if isinstance(node, ast.Return)
        )
        self.assertEqual(
            {
                "LANG": "C",
                "LC_ALL": "C",
                "PATH": "/usr/bin:/bin",
                "PYTHONDONTWRITEBYTECODE": "1",
                "TMPDIR": "/private/tmp",
            },
            ast.literal_eval(environment_return.value),
        )
        spawn_environment = next(
            node
            for node in spawn_function.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "environment"
                for target in node.targets
            )
        )
        self.assertIsInstance(spawn_environment.value, ast.Call)
        assert isinstance(spawn_environment.value, ast.Call)
        self.assertIsInstance(spawn_environment.value.func, ast.Name)
        assert isinstance(spawn_environment.value.func, ast.Name)
        self.assertEqual("_isolated_parent_death_environment", spawn_environment.value.func.id)

    def test_loaded_core_provenance_requires_exact_installed_paths(self) -> None:
        import branespace

        core_package_root = Path(branespace.__file__).resolve(strict=True).parent
        selected_package = core_package_root / "__init__.py"
        cases = (
            (selected_package, True),
            (PROJECT_ROOT / "README.md", False),
            (VERIFY_PATH, False),
        )
        for module_path, expected in cases:
            with (
                self.subTest(module_path=module_path),
                patch.dict(
                    self.verify.sys.modules,
                    {"branespace": SimpleNamespace(__file__=str(module_path))},
                    clear=True,
                ),
            ):
                if expected:
                    self.verify._require_loaded_core_provenance(core_package_root)
                else:
                    with self.assertRaises(self.verify.VerificationError):
                        self.verify._require_loaded_core_provenance(core_package_root)

        self.assertEqual(
            Path(self.verify.sys.executable).absolute().parent / "ruff",
            self.verify._ruff_executable(),
        )
        with (
            patch.object(self.verify.sys, "executable", "/usr/bin/python3"),
            self.assertRaises(self.verify.VerificationError),
        ):
            self.verify._ruff_executable()

    def test_core_catalog_is_one_inert_digest_bound_manifest(self) -> None:
        selected = os.environ.get(self.verify.CORE_CATALOG_ROOT_ENV)
        if selected is not None:
            source_manifest = Path(selected) / "core.computer_resources" / "plugin.json"
        else:
            import branespace

            source_manifest = (
                Path(branespace.__file__).resolve(strict=True).parents[1]
                / "plugins"
                / "core.computer_resources"
                / "plugin.json"
            )
        with tempfile.TemporaryDirectory() as directory:
            catalog_root = Path(directory).resolve() / "catalog"
            steward_root = catalog_root / "core.computer_resources"
            steward_root.mkdir(parents=True)
            shutil.copy2(source_manifest, steward_root / "plugin.json")
            with patch.dict(
                self.verify.os.environ,
                {self.verify.CORE_CATALOG_ROOT_ENV: os.fspath(catalog_root)},
                clear=False,
            ):
                snapshot = self.verify._core_catalog_snapshot()
                self.assertEqual(catalog_root, snapshot.root)
                self.assertRegex(snapshot.manifest_sha256, r"^[0-9a-f]{64}$")
                (catalog_root / "unexpected").write_bytes(b"not inert catalog data")
                with self.assertRaises(self.verify.VerificationError):
                    self.verify._core_catalog_snapshot()

    def test_git_verification_ignores_ambient_repository_and_executable_overrides(
        self,
    ) -> None:
        with (
            self.verify._private_verifier_temp_root() as verifier_temp,
            tempfile.TemporaryDirectory() as directory,
        ):
            temporary_root = Path(directory).resolve()
            fake_bin = temporary_root / "bin"
            fake_bin.mkdir()
            marker = temporary_root / "fake-git-ran"
            fake_git = fake_bin / "git"
            fake_git.write_text(
                f"#!/bin/sh\nprintf fake > {marker}\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            fake_git_directory = temporary_root / "hostile-git-dir"
            fake_git_directory.mkdir()
            hostile_environment = {
                "DYLD_INSERT_LIBRARIES": os.fspath(temporary_root / "hostile.dylib"),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": os.fspath(temporary_root / "objects"),
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "alias.rev-parse",
                "GIT_CONFIG_VALUE_0": "!false",
                "GIT_DIR": os.fspath(fake_git_directory),
                "GIT_EXEC_PATH": os.fspath(fake_bin),
                "GIT_INDEX_FILE": os.fspath(temporary_root / "index"),
                "GIT_OBJECT_DIRECTORY": os.fspath(temporary_root / "objects"),
                "GIT_WORK_TREE": os.fspath(temporary_root),
                "LD_PRELOAD": os.fspath(temporary_root / "hostile.so"),
                "PATH": os.fspath(fake_bin),
            }
            real_run = self.verify.subprocess.run
            with (
                patch.dict(self.verify.os.environ, hostile_environment, clear=False),
                patch.object(self.verify.subprocess, "run", wraps=real_run) as run,
            ):
                output = self.verify._run_git(
                    PROJECT_ROOT,
                    "rev-parse",
                    "--is-inside-work-tree",
                    temporary_root=verifier_temp,
                )
            self.assertEqual(b"true\n", output)
            self.assertFalse(marker.exists())
            command = run.call_args.args[0]
            self.assertEqual("/usr/bin/git", command[0])
            self.assertEqual(
                self.verify.SYSTEM_GIT_ARGUMENTS,
                command[1 : 1 + len(self.verify.SYSTEM_GIT_ARGUMENTS)],
            )
            self.assertEqual(
                self.verify._closed_git_environment(verifier_temp),
                run.call_args.kwargs["env"],
            )
            self.assertEqual(
                self.verify.GIT_INVOCATION_TIMEOUT_SECONDS,
                run.call_args.kwargs["timeout"],
            )
            for name, value in hostile_environment.items():
                self.assertNotEqual(value, run.call_args.kwargs["env"].get(name))

            hostile_compile_environment = {
                **hostile_environment,
                "CC": os.fspath(fake_git),
                "CFLAGS": "-include /private/hostile.h",
                "CPATH": os.fspath(temporary_root),
                "DEVELOPER_DIR": os.fspath(temporary_root),
                "SDKROOT": os.fspath(temporary_root),
                "TOOLCHAINS": "hostile",
                self.verify.VERIFIER_TEMP_ROOT_ENV: os.fspath(verifier_temp.path),
            }
            with (
                patch.dict(os.environ, hostile_compile_environment, clear=False),
                patch.object(
                    system_compiler.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
                ) as compile_run,
            ):
                system_compiler.run_system_compiler(("--version",))
                expected_compile_environment = system_compiler.closed_compile_environment()
                verifier_compile_environment = self.verify._closed_compile_environment(
                    verifier_temp
                )
            compile_command = compile_run.call_args.args[0]
            self.assertEqual("/usr/bin/cc", compile_command[0])
            self.assertEqual(
                expected_compile_environment,
                compile_run.call_args.kwargs["env"],
            )
            self.assertEqual("/", compile_run.call_args.kwargs["cwd"])
            self.assertEqual(120, compile_run.call_args.kwargs["timeout"])
            self.assertEqual(
                expected_compile_environment,
                verifier_compile_environment,
            )
            for name, value in hostile_compile_environment.items():
                self.assertNotEqual(value, compile_run.call_args.kwargs["env"].get(name))

            def initialize_repository(root: Path) -> None:
                completed = real_run(
                    ("/usr/bin/git", "init", "--quiet", os.fspath(root)),
                    check=False,
                    capture_output=True,
                    env=self.verify._closed_git_environment(verifier_temp),
                    stdin=subprocess.DEVNULL,
                    timeout=self.verify.GIT_INVOCATION_TIMEOUT_SECONDS,
                )
                self.assertEqual(0, completed.returncode, completed.stderr)

            valid_root = temporary_root / "valid"
            initialize_repository(valid_root)
            boundary = self.verify._git_repository_boundary_snapshot(valid_root)
            self.assertIsNone(boundary.packed_refs)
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

            gitfile_root = temporary_root / "gitfile"
            gitfile_root.mkdir()
            (gitfile_root / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
            symlink_root = temporary_root / "symlink"
            symlink_root.mkdir()
            symlink_target = temporary_root / "symlink-target"
            symlink_target.mkdir()
            (symlink_root / ".git").symlink_to(symlink_target, target_is_directory=True)
            redirect_cases = {
                "alternates": Path("objects/info/alternates"),
                "commondir": Path("commondir"),
                "grafts": Path("info/grafts"),
                "gitdir": Path("gitdir"),
                "replace": Path("refs/replace"),
            }
            invalid_roots = [gitfile_root, symlink_root]
            for name, relative in redirect_cases.items():
                root = temporary_root / name
                initialize_repository(root)
                redirect = root / ".git" / relative
                redirect.parent.mkdir(parents=True, exist_ok=True)
                redirect.write_bytes(b"redirect")
                invalid_roots.append(root)
            packed_root = temporary_root / "packed"
            initialize_repository(packed_root)
            packed_git = packed_root / ".git"
            (packed_git / "packed-refs").write_bytes(
                b"0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f refs/replace/"
                b"1111111111111111111111111111111111111111\n"
            )
            invalid_roots.append(packed_root)
            for root in invalid_roots:
                with (
                    self.subTest(root=root.name),
                    self.assertRaises(self.verify.VerificationError),
                ):
                    self.verify._git_repository_boundary_snapshot(root)

            transient_redirects = (
                (Path("objects/info/alternates"), "file"),
                (Path("commondir"), "file"),
                (Path("info/grafts"), "file"),
                (Path("gitdir"), "file"),
                (Path("refs/replace"), "directory"),
                (Path("packed-refs"), "file"),
            )
            for index, (relative, kind) in enumerate(transient_redirects):
                with self.subTest(transient=relative.as_posix()):
                    root = temporary_root / f"transient-{index}"
                    initialize_repository(root)
                    redirect = root / ".git" / relative

                    def run_then_create_and_delete_redirect(
                        *args,
                        target: Path = redirect,
                        target_kind: str = kind,
                        **kwargs,
                    ):
                        completed = real_run(*args, **kwargs)
                        if target_kind == "directory":
                            target.mkdir()
                            target.rmdir()
                        else:
                            target.write_bytes(b"transient redirect\n")
                            target.unlink()
                        return completed

                    with (
                        patch.object(
                            self.verify.subprocess,
                            "run",
                            side_effect=run_then_create_and_delete_redirect,
                        ),
                        self.assertRaisesRegex(
                            self.verify.VerificationError,
                            "Git verification failed",
                        ),
                    ):
                        self.verify._run_git(
                            root,
                            "rev-parse",
                            "--is-inside-work-tree",
                            temporary_root=verifier_temp,
                        )

    def test_loaded_provider_provenance_requires_every_exact_source_file(
        self,
    ) -> None:
        plugin_import_root = PROJECT_ROOT / "plugins" / "provider.computer.local_macos"
        package_root = plugin_import_root / "branespace_computer_local_macos"
        exact_modules = {
            "branespace_computer_local_macos": SimpleNamespace(
                __file__=str(package_root / "__init__.py")
            ),
            "branespace_computer_local_macos.execution": SimpleNamespace(
                __file__=str(package_root / "execution.py")
            ),
            "branespace_computer_local_macos.resources": SimpleNamespace(
                __file__=str(package_root / "resources.py")
            ),
            "branespace_computer_local_macos.runtime": SimpleNamespace(
                __file__=str(package_root / "runtime.py")
            ),
        }
        with patch.dict(self.verify.sys.modules, exact_modules, clear=True):
            self.assertTrue(
                self.verify._loaded_provider_modules_use_selected_checkout(plugin_import_root)
            )

        stale_modules = dict(exact_modules)
        stale_modules["branespace_computer_local_macos.execution"] = SimpleNamespace(
            __file__=str(VERIFY_PATH)
        )
        with patch.dict(self.verify.sys.modules, stale_modules, clear=True):
            self.assertFalse(
                self.verify._loaded_provider_modules_use_selected_checkout(plugin_import_root)
            )

        missing_module = dict(exact_modules)
        del missing_module["branespace_computer_local_macos.resources"]
        with patch.dict(self.verify.sys.modules, missing_module, clear=True):
            self.assertFalse(
                self.verify._loaded_provider_modules_use_selected_checkout(plugin_import_root)
            )

    def test_eligible_main_fails_before_effectful_tests_on_installed_core_mismatch(
        self,
    ) -> None:
        stderr = io.StringIO()
        with (
            patch.object(
                self.verify,
                "_repository_snapshot",
                return_value=self.verify.RepositorySnapshot(
                    "0" * 40,
                    b"index",
                    b"flags",
                    (),
                ),
            ),
            patch.object(
                self.verify,
                "_installed_core_package_root",
                side_effect=self.verify.VerificationError(
                    "Core resolved outside the installed artifact"
                ),
            ),
            patch.object(
                self.verify,
                "_run_suite_phase",
            ) as suite_phase,
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(1, self.verify.main(["--installed-core"]))
        suite_phase.assert_not_called()
        self.assertIn("installed artifact", stderr.getvalue())

    def test_ineligible_installed_core_main_never_reports_readiness(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            patched_main_verification(
                self.verify,
                eligible=False,
            ) as calls,
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(1, self.verify.main(["--installed-core"]))
        calls.source.assert_not_called()
        calls.isolated.assert_not_called()
        calls.native.assert_not_called()
        calls.integration.assert_not_called()
        self.assertEqual("", stdout.getvalue())
        self.assertIn("ineligible", stderr.getvalue())

    def test_success_reporting_requires_dedicated_native_pass(self) -> None:
        outputs: dict[bool, str] = {}
        for repository_changes in (False, True):
            stdout = io.StringIO()
            stderr = io.StringIO()
            with (
                self.subTest(repository_changes=repository_changes),
                patched_main_verification(
                    self.verify,
                    repository_changes=repository_changes,
                ) as calls,
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(stderr),
            ):
                self.assertEqual(
                    1 if repository_changes else 0,
                    self.verify.main(["--installed-core"]),
                )
            outputs[repository_changes] = stdout.getvalue()
            calls.isolated.assert_called_once()
            calls.native.assert_called_once()
            calls.integration.assert_called_once()

        self.assertIn("installed Core artifact", outputs[False])
        self.assertIn("native", outputs[False])
        self.assertIn("zero skips", outputs[False])
        self.assertEqual("", outputs[True])

    def test_eligible_host_fails_if_either_dedicated_suite_does_not_pass(self) -> None:
        for integration_passes, native_passes in ((False, True), (True, False)):
            stdout = io.StringIO()
            with (
                self.subTest(
                    integration_passes=integration_passes,
                    native_passes=native_passes,
                ),
                patched_main_verification(
                    self.verify,
                    native_passes=native_passes,
                    integration_passes=integration_passes,
                ) as calls,
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(1, self.verify.main(["--installed-core"]))
            self.assertEqual("", stdout.getvalue())
            self.assertEqual(1, calls.native.call_count)
            self.assertEqual(1 if native_passes else 0, calls.integration.call_count)


if __name__ == "__main__":
    unittest.main()
