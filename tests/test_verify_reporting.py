from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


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
    spec.loader.exec_module(module)
    return module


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
            patch.object(self.verify.shutil, "which", return_value=compiler),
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
            return self.verify._native_evidence_eligible()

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
            self.assertFalse(self.verify._native_evidence_eligible())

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
            established = self.verify._run_dedicated_core_integration_suite(
                PROJECT_ROOT
            )
        self.assertFalse(established)
        self.assertIn("exact expected test set", stderr.getvalue())

    def test_source_suite_excludes_both_dedicated_effectful_modules(self) -> None:
        with patch.object(
            self.verify.subprocess,
            "run",
            return_value=SimpleNamespace(returncode=0),
        ) as run:
            self.assertEqual(0, self.verify._run_source_suite(PROJECT_ROOT))

        command = run.call_args.args[0]
        self.assertEqual(PROJECT_ROOT / "tests", run.call_args.kwargs["cwd"])
        self.assertIn("test_fixture_repository_boundaries", command)
        self.assertNotIn("test_macos_private_executor_native", command)
        self.assertNotIn("test_macos_provider_core_integration", command)

    def test_isolated_supervisor_must_import_from_selected_core(self) -> None:
        core_repo = Path(
            self.verify.os.environ.get(
                "BRANESPACE_REPO",
                self.verify.DEFAULT_BRANESPACE_REPO,
            )
        ).resolve()
        selected_worker = (
            core_repo
            / "branespace"
            / "app"
            / "runtime"
            / "computer_supervisor_worker.py"
        )
        selected_package = core_repo / "branespace" / "__init__.py"
        cases = (
            ((selected_package, selected_worker), True),
            ((core_repo / "README.md", selected_worker), False),
            ((VERIFY_PATH, selected_worker), False),
            ((selected_package, VERIFY_PATH), False),
        )
        for imported_paths, expected in cases:
            with (
                self.subTest(imported_paths=imported_paths),
                patch.object(
                    self.verify.subprocess,
                    "run",
                    return_value=SimpleNamespace(
                        returncode=0,
                        stdout="".join(f"{path}\n" for path in imported_paths),
                    ),
                ) as run,
            ):
                self.assertIs(
                    expected,
                    self.verify._isolated_supervisor_uses_selected_core(core_repo),
                )
                self.assertEqual(
                    run.call_args.args[0][1:4],
                    ["-I", "-B", "-c"],
                )

        integration_path = (
            PROJECT_ROOT / "tests" / "test_macos_provider_core_integration.py"
        )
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
                isinstance(target, ast.Name) and target.id == "arguments"
                for target in node.targets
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

    def test_loaded_core_provenance_requires_exact_selected_paths(self) -> None:
        core_repo = Path(
            self.verify.os.environ.get(
                "BRANESPACE_REPO",
                self.verify.DEFAULT_BRANESPACE_REPO,
            )
        ).resolve()
        selected_package = core_repo / "branespace" / "__init__.py"
        cases = (
            (selected_package, True),
            (core_repo / "README.md", False),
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
                self.assertIs(
                    expected,
                    self.verify._loaded_core_modules_use_selected_checkout(core_repo),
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
                self.verify._loaded_provider_modules_use_selected_checkout(
                    plugin_import_root
                )
            )

        stale_modules = dict(exact_modules)
        stale_modules["branespace_computer_local_macos.execution"] = SimpleNamespace(
            __file__=str(VERIFY_PATH)
        )
        with patch.dict(self.verify.sys.modules, stale_modules, clear=True):
            self.assertFalse(
                self.verify._loaded_provider_modules_use_selected_checkout(
                    plugin_import_root
                )
            )

        missing_module = dict(exact_modules)
        del missing_module["branespace_computer_local_macos.resources"]
        with patch.dict(self.verify.sys.modules, missing_module, clear=True):
            self.assertFalse(
                self.verify._loaded_provider_modules_use_selected_checkout(
                    plugin_import_root
                )
            )

    def test_eligible_main_fails_before_effectful_tests_on_isolated_core_mismatch(
        self,
    ) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")
        stderr = io.StringIO()
        with (
            patch.object(
                self.verify,
                "_run_git",
                side_effect=(pin_matches[0], ""),
            ),
            patch.object(
                self.verify,
                "_isolated_supervisor_uses_selected_core",
                return_value=False,
            ),
            patch.object(self.verify, "_native_evidence_eligible", return_value=True),
            patch.object(
                self.verify,
                "_run_source_suite",
                return_value=0,
            ) as source_suite,
            patch.object(
                self.verify,
                "_run_dedicated_core_integration_suite",
            ) as integration,
            patch.object(
                self.verify,
                "_run_dedicated_native_evidence_suite",
            ) as native,
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(1, self.verify.main())
        source_suite.assert_called_once()
        native.assert_not_called()
        integration.assert_not_called()
        self.assertIn("isolated computer supervisor", stderr.getvalue())

    def test_source_only_main_never_imports_the_isolated_supervisor(self) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")
        stdout = io.StringIO()
        with (
            patch.object(
                self.verify,
                "_run_git",
                side_effect=(pin_matches[0], ""),
            ),
            patch.object(self.verify, "_run_source_suite", return_value=0),
            patch.object(
                self.verify,
                "_native_evidence_eligible",
                return_value=False,
            ),
            patch.object(
                self.verify,
                "_isolated_supervisor_uses_selected_core",
                side_effect=AssertionError("source-only verification imported worker"),
            ),
            contextlib.redirect_stdout(stdout),
        ):
            self.assertEqual(0, self.verify.main())
        self.assertIn("not execution-readiness evidence", stdout.getvalue())

    def test_success_reporting_requires_dedicated_native_pass(self) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")

        outputs: dict[bool, str] = {}
        for eligible in (True, False):
            stdout = io.StringIO()
            with (
                patch.object(
                    self.verify,
                    "_run_git",
                    side_effect=(pin_matches[0], ""),
                ),
                patch.object(
                    self.verify.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0),
                ),
                patch.object(
                    self.verify,
                    "_native_evidence_eligible",
                    return_value=eligible,
                ),
                patch.object(
                    self.verify,
                    "_isolated_supervisor_uses_selected_core",
                    return_value=True,
                ),
                patch.object(
                    self.verify,
                    "_run_dedicated_core_integration_suite",
                    return_value=True,
                ) as integration,
                patch.object(
                    self.verify,
                    "_run_dedicated_native_evidence_suite",
                    return_value=True,
                ) as native,
                contextlib.redirect_stdout(stdout),
            ):
                self.assertEqual(0, self.verify.main())
            outputs[eligible] = stdout.getvalue()
            self.assertEqual(1 if eligible else 0, integration.call_count)
            self.assertEqual(1 if eligible else 0, native.call_count)

        self.assertIn("mounted through the exact pinned Core", outputs[True])
        self.assertIn("native mechanics", outputs[True])
        self.assertNotIn("not run", outputs[True])
        self.assertIn("Native Core-mounted execution was not run", outputs[False])
        self.assertNotIn("native mechanics", outputs[False])
        for output in outputs.values():
            self.assertNotIn("registers no handler", output)
            self.assertIn("historical fixture skips remain skips", output)

    def test_eligible_host_fails_if_either_dedicated_suite_does_not_pass(self) -> None:
        pin_text = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        pin_matches = self.verify.PIN_PATTERN.findall(pin_text)
        if len(pin_matches) != 1:
            raise AssertionError("test fixture CORE_PIN is malformed")
        for integration_passes, native_passes in ((False, True), (True, False)):
            stdout = io.StringIO()
            with (
                self.subTest(
                    integration_passes=integration_passes,
                    native_passes=native_passes,
                ),
                patch.object(
                    self.verify,
                    "_run_git",
                    side_effect=(pin_matches[0], ""),
                ),
                patch.object(
                    self.verify.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0),
                ),
                patch.object(
                    self.verify,
                    "_native_evidence_eligible",
                    return_value=True,
                ),
                patch.object(
                    self.verify,
                    "_isolated_supervisor_uses_selected_core",
                    return_value=True,
                ),
                patch.object(
                    self.verify,
                    "_run_dedicated_native_evidence_suite",
                    return_value=native_passes,
                ) as native,
                patch.object(
                    self.verify,
                    "_run_dedicated_core_integration_suite",
                    return_value=integration_passes,
                ) as integration,
                contextlib.redirect_stdout(stdout),
            ):
                self.assertEqual(1, self.verify.main())
            self.assertEqual("", stdout.getvalue())
            self.assertEqual(1, native.call_count)
            self.assertEqual(1 if native_passes else 0, integration.call_count)


if __name__ == "__main__":
    unittest.main()
