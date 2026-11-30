from __future__ import annotations

import ast
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
_VERIFY_PATH = _ROOT / "scripts" / "verify.py"
_SPEC = importlib.util.spec_from_file_location(
    "memory_release_verification", _VERIFY_PATH
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("could not load Memory verification module")
verification = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verification
_SPEC.loader.exec_module(verification)
source_verification = sys.modules["verify_sources"]

_FROZEN_ADR121_SHA256 = (
    "6eae059b22788366052a1d4c0243491ddde6971dc7b870fa8369b24ed15bc0a7"
)
_FROZEN_ADR121_CORE_COMMIT = "aa10c5d3e82f9c416affa5cc2777d14c63511bd7"


def _test_method_count(path: Path) -> int:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    )


class LocalVectorMemoryVerificationTests(unittest.TestCase):
    def test_namespace_packages_require_the_exact_selected_search_location(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "branespace"
            expected = root / "namespace"
            expected.mkdir(parents=True)
            name = "branespace.namespace"
            with patch.dict(
                sys.modules, {"branespace": SimpleNamespace(__path__=[str(root)])}
            ):
                loader = importlib.machinery.NamespaceLoader(
                    name, [str(expected)], None
                )
            spec = SimpleNamespace(
                name=name,
                loader=loader,
                origin=None,
                submodule_search_locations=[str(expected)],
            )
            module = SimpleNamespace(
                __name__=name, __file__=None, __spec__=spec, __path__=[str(expected)]
            )
            self.assertEqual(
                verification._require_namespace_origin(module, root, label=name),
                expected,
            )
            for locations in (
                [str(root.parent)],
                [str(expected), str(root.parent)],
                [],
            ):
                with (
                    self.subTest(locations=locations),
                    patch.object(spec, "submodule_search_locations", locations),
                    self.assertRaises(verification.VerificationError),
                ):
                    verification._require_namespace_origin(module, root, label=name)
            with (
                patch.object(spec, "loader", object()),
                self.assertRaises(verification.VerificationError),
            ):
                verification._require_namespace_origin(module, root, label=name)
            alias = root.parent / "alias"
            alias.symlink_to(root)
            with self.assertRaises(verification.VerificationError):
                verification._require_namespace_origin(module, alias, label=name)

    def test_frozen_history_and_mode_specific_test_inventories_are_exact(self) -> None:
        path = _ROOT / "acceptance" / "adr121-core-baseline.json"
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            _FROZEN_ADR121_SHA256,
        )
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8"))["core_commit"],
            _FROZEN_ADR121_CORE_COMMIT,
        )
        self.assertNotIn(
            "test_local_vector_memory_core_acceptance",
            verification._INSTALLED_TEST_MODULES,
        )
        self.assertEqual(
            set(verification._SOURCE_TEST_MODULES),
            {path.stem for path in (_ROOT / "tests").glob("test_*.py")},
        )
        for mode, modules in (
            ("installed", verification._INSTALLED_TEST_MODULES),
            ("source", verification._SOURCE_TEST_MODULES),
        ):
            for module in modules:
                self.assertEqual(
                    unittest.defaultTestLoader.loadTestsFromName(
                        module
                    ).countTestCases(),
                    _test_method_count(_ROOT / "tests" / f"{module}.py"),
                    module,
                )
            self.assertEqual(
                sum(
                    _test_method_count(_ROOT / "tests" / f"{module}.py")
                    for module in modules
                ),
                verification._EXPECTED_TEST_COUNTS[mode],
            )
        self.assertTrue(
            (
                _ROOT / "historical_tests" / "test_memory_gate_a_external_acceptance.py"
            ).is_file()
        )

    def test_cli_requires_installed_core_and_has_no_source_seam(
        self,
    ) -> None:
        installed = verification._parse_args(["--installed-core"])
        self.assertTrue(installed.installed_core)
        self.assertNotIn("core-root", verification._parser().format_help())
        for invalid in ([], ["--core-root", "/core"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                verification._parse_args(invalid)
        with patch.dict(os.environ, {}, clear=True):
            verification._require_installed_mode_environment()
        with (
            patch.dict(os.environ, {"BRANESPACE_CORE_ROOT": "/source"}, clear=True),
            self.assertRaisesRegex(
                verification.VerificationError,
                "forbids source-path environment",
            ),
        ):
            verification._require_installed_mode_environment()

        required_flags = SimpleNamespace(
            dont_write_bytecode=1,
            ignore_environment=1,
            isolated=1,
            no_site=0,
            no_user_site=1,
            safe_path=True,
        )
        verification._require_installed_invocation_flags(required_flags)
        with self.assertRaisesRegex(
            verification.VerificationError,
            "requires canonical Python -I -B",
        ):
            verification._require_installed_invocation_flags(
                SimpleNamespace(**(vars(required_flags) | {"isolated": 0}))
            )

        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary).resolve() / "venv"
            purelib = prefix / "lib" / "python3.14" / "site-packages"
            package_root = purelib / "branespace"
            package_root.mkdir(parents=True)
            init_path = package_root / "__init__.py"
            init_path.write_text("", encoding="utf-8")
            self.assertEqual(
                verification._installed_core_package_root(prefix, purelib=purelib),
                package_root,
            )
            exact_spec = SimpleNamespace(
                loader=object(),
                origin=str(init_path),
                submodule_search_locations=(str(package_root),),
            )
            self.assertEqual(
                verification._require_installed_core_spec(
                    package_root,
                    spec=exact_spec,
                ),
                init_path,
            )
            with self.assertRaisesRegex(
                verification.VerificationError,
                "import spec is not exact",
            ):
                verification._require_installed_core_spec(
                    package_root,
                    spec=SimpleNamespace(
                        loader=object(),
                        origin=str(init_path),
                        submodule_search_locations=(str(purelib),),
                    ),
                )
            purelib_alias = prefix / "site-packages-alias"
            purelib_alias.symlink_to(purelib, target_is_directory=True)
            with self.assertRaisesRegex(
                verification.VerificationError,
                "not one canonical purelib package",
            ):
                verification._installed_core_package_root(
                    prefix,
                    purelib=purelib_alias,
                )

    def test_result_fence_requires_exact_count_and_zero_exceptional_outcomes(
        self,
    ) -> None:
        verification._require_manifest_compatibility(_ROOT)
        result = unittest.TestResult()
        result.testsRun = verification._EXPECTED_TEST_COUNTS["installed"]
        self.assertTrue(
            verification._result_is_exact(
                result,
                expected_count=verification._EXPECTED_TEST_COUNTS["installed"],
            )
        )
        result.skipped.append((unittest.FunctionTestCase(lambda: None), "optional"))
        self.assertFalse(
            verification._result_is_exact(
                result,
                expected_count=verification._EXPECTED_TEST_COUNTS["installed"],
            )
        )

        provides = (
            ("memory.observe", ("core.memory", "memory.observe.v1", "observe")),
            ("memory.recall", ("core.memory", "memory.recall.v1", "recall")),
            (
                "memory.revectorize",
                ("core.memory", "memory.revectorize.v1", "revectorize"),
            ),
            (
                "memory.items.query",
                ("core.memory", "memory.items.query.v1", "query"),
            ),
            (
                "memory.item.forget",
                ("core.memory", "memory.item.forget.v1", "forget"),
            ),
        )
        requirements = (
            ("model.infer", ("core.models", "model.infer.v1", "infer")),
            ("model.embed", ("core.models", "model.embed.v1", "embed")),
        )

        def reference(identity: tuple[str, str, str]) -> SimpleNamespace:
            return SimpleNamespace(
                steward_plugin_id=identity[0],
                contract_id=identity[1],
                contract_digest=identity[2],
            )

        def manifest(
            provided_shape: tuple[tuple[str, tuple[str, str, str]], ...],
            *,
            action_identity: tuple[str, str, str] = provides[2][1],
        ) -> SimpleNamespace:
            return SimpleNamespace(
                capabilities=SimpleNamespace(
                    provides=tuple(
                        SimpleNamespace(
                            name=name,
                            contract_references=(reference(identity),),
                        )
                        for name, identity in provided_shape
                    ),
                    requires=tuple(name for name, _ in requirements),
                    contract_requirements=tuple(
                        SimpleNamespace(
                            name=name,
                            accepts=(reference(identity),),
                        )
                        for name, identity in requirements
                    ),
                ),
                settings_actions=(
                    SimpleNamespace(
                        id="revectorize",
                        operation_contract_reference=reference(action_identity),
                    ),
                ),
            )

        verification._require_exact_manifest_reference_shape(
            manifest(provides),
            provides=provides,
            requirements=requirements,
            settings_action=("revectorize", provides[2][1]),
        )
        for invalid in (
            manifest((provides[0], provides[0], *provides[2:])),
            manifest(provides, action_identity=provides[0][1]),
        ):
            with self.assertRaises(verification.VerificationError):
                verification._require_exact_manifest_reference_shape(
                    invalid,
                    provides=provides,
                    requirements=requirements,
                    settings_action=("revectorize", provides[2][1]),
                )
        result.skipped.clear()
        result.testsRun -= 1
        self.assertFalse(
            verification._result_is_exact(
                result,
                expected_count=verification._EXPECTED_TEST_COUNTS["installed"],
            )
        )

    def test_selected_interpreter_preserves_lexical_venv_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary).resolve() / "venv"
            binary_directory = prefix / "bin"
            binary_directory.mkdir(parents=True)
            base_interpreter = Path(sys.executable).resolve(strict=True)
            venv_interpreter = binary_directory / "python"
            venv_interpreter.symlink_to(base_interpreter)

            selected = verification._selected_interpreter(
                venv_interpreter,
                prefix=prefix,
            )

            self.assertEqual(selected, venv_interpreter)
            self.assertEqual(selected.parent, binary_directory)
            self.assertEqual(selected.resolve(strict=True), base_interpreter)

            escaped_directory = Path(temporary).resolve() / "outside-bin"
            escaped_directory.mkdir()
            escaped_interpreter = escaped_directory / "python"
            escaped_interpreter.symlink_to(base_interpreter)
            escaped_parent = prefix / "escaped-bin"
            escaped_parent.symlink_to(escaped_directory, target_is_directory=True)
            with self.assertRaisesRegex(
                verification.VerificationError,
                "outside its required prefix",
            ):
                verification._selected_interpreter(
                    escaped_parent / "python",
                    prefix=prefix,
                )

    def test_repository_state_rejects_ignored_material(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            temporary_root = Path(temporary).resolve()
            root = temporary_root / "repository"
            root.mkdir(mode=0o700)
            os.chown(root, os.geteuid(), os.getegid())
            trusted_git = str(source_verification._trusted_git_executable()[0])

            def git(*arguments: str) -> None:
                subprocess.run(
                    (trusted_git, "-C", str(root), *arguments),
                    check=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

            git("init", "--quiet")
            for name, contents in (
                (".gitignore", "ignored/\n"),
                ("tracked.txt", "tracked\n"),
            ):
                tracked = root / name
                tracked.write_text(contents, encoding="utf-8")
                # The custody check compares against Git's canonical non-executable mode.
                tracked.chmod(0o644)
            git("add", ".gitignore", "tracked.txt")
            git(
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

            decoy = temporary_root / "decoy"
            decoy.mkdir()
            subprocess.run(
                (trusted_git, "-C", str(decoy), "init", "--quiet"),
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            fake_binary_directory = temporary_root / "fake-bin"
            fake_binary_directory.mkdir()
            fake_git = fake_binary_directory / "git"
            fake_marker = temporary_root / "fake-git-ran"
            fake_git.write_text(
                f"#!/bin/sh\nprintf invoked > {fake_marker}\nexit 99\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            with patch.dict(
                os.environ,
                {
                    "DYLD_INSERT_LIBRARIES": str(temporary_root / "forged.dylib"),
                    "GIT_DIR": str(decoy / ".git"),
                    "GIT_INDEX_FILE": str(decoy / ".git" / "index"),
                    "PATH": str(fake_binary_directory),
                },
                clear=True,
            ):
                self.assertEqual(
                    verification._resolve_repository_root(root, label="fixture"),
                    root,
                )
                self.assertEqual(verification._repository_state(root).root, root)
            self.assertFalse(fake_marker.exists())
            trusted_environment = source_verification._trusted_git_environment()
            self.assertTrue(
                {
                    "GIT_CONFIG_GLOBAL",
                    "GIT_CONFIG_NOSYSTEM",
                    "GIT_NO_REPLACE_OBJECTS",
                }.issubset(trusted_environment)
            )
            self.assertTrue(
                {
                    "DYLD_INSERT_LIBRARIES",
                    "GIT_DIR",
                    "GIT_INDEX_FILE",
                    "LD_PRELOAD",
                }.isdisjoint(trusted_environment)
            )

            alternates = root / ".git" / "objects" / "info" / "alternates"
            alternates.write_text(str(decoy / ".git" / "objects"), encoding="utf-8")
            with self.assertRaisesRegex(
                verification.VerificationError,
                "forbidden Git object substitution",
            ):
                verification._resolve_repository_root(root, label="fixture")
            alternates.unlink()

            (root / "ignored").mkdir()
            (root / "ignored" / "cache.bin").write_bytes(b"cache")
            with self.assertRaisesRegex(
                verification.VerificationError,
                "contains ignored material",
            ):
                verification._repository_state(root)
            (root / "ignored" / "cache.bin").unlink()
            (root / "ignored").rmdir()
            self.assertEqual(verification._repository_state(root).root, root)

    def test_candidate_mode_runs_full_source_inventory_without_release_claims(
        self,
    ) -> None:
        provider_root = Path("/provider")
        core_root = Path("/core")
        provider_snapshot = ("1" * 40, " M scripts/verify.py", "provider-digest")
        core_snapshot = ("2" * 40, " M core.py", "core-digest")
        stdout = io.StringIO()
        with (
            patch.object(verification, "_ROOT", provider_root / "memory"),
            patch.dict(
                os.environ, {"BRANESPACE_CORE_ROOT": str(core_root)}, clear=True
            ),
            patch.object(
                verification,
                "_resolve_repository_root",
                side_effect=(core_root, provider_root),
            ),
            patch.object(
                verification,
                "_development_snapshot",
                side_effect=(
                    provider_snapshot,
                    core_snapshot,
                    provider_snapshot,
                    core_snapshot,
                ),
            ),
            patch.object(
                verification,
                "_selected_interpreter",
                return_value=Path("/qualified/python"),
            ),
            patch.object(verification, "_run_child") as run_child,
            patch.object(verification, "_run_ruff"),
            redirect_stdout(stdout),
        ):
            self.assertEqual(verification.candidate_main(), 0)
        self.assertEqual(run_child.call_args.args[0], "source")
        self.assertEqual(run_child.call_args.args[1], provider_root / "memory")
        self.assertIn("NON-RELEASE", stdout.getvalue())
        evidence = json.loads(stdout.getvalue().splitlines()[-1])
        self.assertEqual(evidence["verification_tier"], "candidate_unpinned")
        self.assertEqual(evidence["core_status"], "dirty_unpinned")
        self.assertEqual(evidence["provider_subdirectory"], "memory")

    def test_ruff_policy_excludes_only_frozen_historical_tests(self) -> None:
        policy = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(policy["tool"]["ruff"]["extend-exclude"], ["historical_tests"])
        self.assertEqual(policy["tool"]["ruff"]["target-version"], "py314")
        self.assertNotIn("historical_tests", verification._INSTALLED_TEST_MODULES)


if __name__ == "__main__":
    unittest.main()
