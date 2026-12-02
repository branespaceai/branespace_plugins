from __future__ import annotations

import ast
import importlib
import json
import os
import re
import sys
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
EXPECTED_PROVIDER_ID = f"{EXPECTED_PLUGIN_ID}.current_user"
EXPECTED_MANIFEST_PATH = PROJECT_ROOT / "plugins" / "provider.computer.local_macos" / "plugin.json"
EXPECTED_RUNTIME_ROOT = (
    PROJECT_ROOT / "plugins" / "provider.computer.local_macos" / "branespace_computer_local_macos"
)
EXPECTED_RUNTIME_FILES = {
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/artifact_acquisition.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/__init__.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/execution.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/resources.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/runtime.py",
}
PLATFORM_RUNTIME_FILES = {
    "provider.computer.local_linux": (
        "__init__.py",
        "custody.py",
        "errors.py",
        "execution.py",
        "host_compatibility.py",
        "launch.py",
        "principal.py",
        "resources.py",
        "runtime.py",
        "shell.py",
        "streams.py",
        "types.py",
    ),
    "provider.computer.local_windows": (
        "__init__.py",
        "errors.py",
        "execution.py",
        "native.py",
        "principal.py",
        "resources.py",
        "runtime.py",
        "shell.py",
    ),
}
PLATFORM_MANIFESTS = {
    "plugins/provider.computer.local_macos/plugin.json",
    "plugins/provider.computer.local_linux/plugin.json",
    "plugins/provider.computer.local_windows/plugin.json",
}
EXPECTED_TEST_SUPPORT_FILES = {
    "tests/support/mounted_parent_death_harness.py",
    "tests/support/system_compiler.py",
}
EXPECTED_CONTRACT_DIGEST = "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"


class RecordingRegistration:
    def __init__(self) -> None:
        self.providers: list[dict[str, object]] = []
        self.resolvers: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []
        self.acquisitions: list[dict[str, object]] = []

    def provide_capability(self, **kwargs: object) -> None:
        self.providers.append(dict(kwargs))

    def declare_computer_resource_resolver(self, **kwargs: object) -> None:
        self.resolvers.append(dict(kwargs))

    def declare_computer_artifact_acquisition(self, **kwargs: object) -> None:
        self.acquisitions.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs: object) -> None:
        self.contracts.append(dict(kwargs))


def load_runtime_module():
    import_root = str(EXPECTED_RUNTIME_ROOT.parent)
    if import_root not in sys.path:
        sys.path.insert(0, import_root)
    core = importlib.import_module("branespace")
    runtime = importlib.import_module("branespace_computer_local_macos.runtime")
    plugin_api_module = importlib.import_module(
        "branespace.plugin_api.contracts.computer.trusted_host_v1"
    )
    expected_path = (
        Path(core.__file__).resolve(strict=True).parent
        / "plugin_api"
        / "contracts"
        / "computer"
        / "trusted_host_v1.py"
    ).resolve(strict=True)
    try:
        actual_path = Path(plugin_api_module.__file__).resolve(strict=True)
    except (AttributeError, OSError, RuntimeError) as exc:
        raise AssertionError("Core plugin API provenance is unavailable") from exc
    if actual_path != expected_path:
        raise AssertionError("Core plugin API did not load from the selected checkout")
    if (
        runtime.COMPUTER_EXECUTE_REQUIRED_RISK_CLASS
        is not plugin_api_module.COMPUTER_EXECUTE_REQUIRED_RISK_CLASS
    ):
        raise AssertionError("Core plugin API risk alias identity was not exact")
    return runtime


class RepositoryBoundaryTests(unittest.TestCase):
    def test_repository_marks_the_retained_core_pin_as_historical_only(self) -> None:
        pin = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        self.assertEqual(
            ["d3cb838b0ece944159dfbb0cf40e757d675e54ba"],
            re.findall(r"^commit:\s*([0-9a-f]{40})\s*$", pin, re.MULTILINE),
        )
        self.assertIn("status: historical-source-rehearsal-only", pin)
        self.assertIn("current_coordinate_owner: final compatibility lock", pin)
        self.assertIn(
            "qualification_mode: installed Core artifact; scripts/verify.py does not read this file",
            pin,
        )
        current_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (PROJECT_ROOT / "README.md", PROJECT_ROOT / "AGENTS.md")
        )
        self.assertNotIn("BRANESPACE_REPO", current_text)
        self.assertNotRegex(current_text, r"\b[0-9a-f]{40}\b")

    def test_core_imports_resolve_from_the_selected_interpreter_package(self) -> None:
        runtime = load_runtime_module()
        core = sys.modules["branespace"]
        plugin_api_module = sys.modules["branespace.plugin_api.contracts.computer.trusted_host_v1"]
        module_path = Path(plugin_api_module.__file__).resolve()
        self.assertEqual(
            (
                Path(core.__file__).resolve(strict=True).parent
                / "plugin_api"
                / "contracts"
                / "computer"
                / "trusted_host_v1.py"
            ).resolve(strict=True),
            module_path,
        )
        self.assertIs(
            plugin_api_module.COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
            runtime.COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
        )

    def test_public_plugin_scaffold_has_only_tooling_configuration(self) -> None:
        manifests = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in (PROJECT_ROOT / "plugins").rglob("plugin.json")
        }
        self.assertEqual(
            PLATFORM_MANIFESTS,
            manifests,
        )
        runtime_files = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in EXPECTED_RUNTIME_ROOT.rglob("*.py")
        }
        self.assertEqual(EXPECTED_RUNTIME_FILES, runtime_files)
        distribution_files = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in PROJECT_ROOT.rglob("*")
            if path.is_file() and path.name in {"setup.py", "setup.cfg", "MANIFEST.in"}
        }
        self.assertEqual(set(), distribution_files)
        configuration = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual({"tool"}, set(configuration))
        self.assertEqual({"ruff"}, set(configuration["tool"]))

    def test_executable_sources_are_confined_to_declared_and_test_paths(self) -> None:
        fixture_root = PROJECT_ROOT / "tests" / "fixtures"
        tests_root = PROJECT_ROOT / "tests"
        test_support_root = tests_root / "support"
        allowed_exact = {
            PROJECT_ROOT / "scripts" / name
            for name in (
                "verify.py",
                "computer_sources.py",
                "computer_core.py",
                "test_verify_project.py",
            )
        }
        for plugin, files in PLATFORM_RUNTIME_FILES.items():
            package = "branespace_computer_" + plugin.removeprefix("provider.computer.").replace(
                ".", "_"
            )
            allowed_exact.update(
                PROJECT_ROOT / "plugins" / plugin / package / name for name in files
            )
        allowed_exact.update(
            tests_root / "verifier" / name
            for name in ("__init__.py", "support.py", "test_reporting.py", "test_sources.py")
        )
        allowed_exact.update(PROJECT_ROOT / path for path in EXPECTED_RUNTIME_FILES)
        executable_suffixes = {".py", ".c", ".h", ".sh", ".service"}
        support_files = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in test_support_root.rglob("*")
            if path.is_file() and path.suffix in executable_suffixes
        }
        self.assertEqual(EXPECTED_TEST_SUPPORT_FILES, support_files)
        unexpected: list[str] = []
        for path in PROJECT_ROOT.rglob("*"):
            if not path.is_file() or path.suffix not in executable_suffixes:
                continue
            if path in allowed_exact:
                continue
            if any(path.is_relative_to(tests_root / platform) for platform in ("linux", "windows")):
                continue
            if path.is_relative_to(fixture_root):
                continue
            if path.is_relative_to(test_support_root):
                continue
            if path.parent == tests_root and path.name.startswith("test_"):
                continue
            unexpected.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], unexpected)

    def test_manifest_declares_exact_critical_contract_references(self) -> None:
        manifest = json.loads(EXPECTED_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(EXPECTED_PLUGIN_ID, manifest["id"])
        self.assertEqual("0.3.3", manifest["version"])
        self.assertEqual("provider", manifest["type"])
        self.assertEqual(
            "branespace_computer_local_macos.runtime:register",
            manifest["entrypoints"]["python"],
        )
        self.assertEqual(
            [
                "branespace_computer_local_macos/__init__.py",
                "branespace_computer_local_macos/artifact_acquisition.py",
                "branespace_computer_local_macos/execution.py",
                "branespace_computer_local_macos/resources.py",
                "branespace_computer_local_macos/runtime.py",
            ],
            manifest["runtime_artifacts"],
        )
        self.assertEqual(
            [
                {
                    "name": "computer.execute",
                    "risk_class": "critical",
                    "contract_references": [
                        {
                            "steward_plugin_id": ("ai.branespace.core.computer_resources"),
                            "contract_id": ("computer.execute.trusted_host.posix_argv.v1"),
                            "contract_digest": EXPECTED_CONTRACT_DIGEST,
                        }
                    ],
                },
                {
                    "name": "computer.artifact.acquire",
                    "risk_class": "critical",
                    "contract_references": [
                        {
                            "steward_plugin_id": "ai.branespace.core.computer_resources",
                            "contract_id": "computer.artifact.acquire.v1",
                            "contract_digest": (
                                "sha256:20ae5c0036089d3d222c8380468b17f77458b2d6e8dd5014b965200ab5438a82"
                            ),
                        }
                    ],
                },
            ],
            manifest["capabilities"]["provides"],
        )
        self.assertEqual([], manifest["capabilities"]["requires"])
        for section in (
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            with self.subTest(section=section):
                self.assertEqual([], manifest[section])
        self.assertEqual({}, manifest["settings_schema"])

    def test_registration_publishes_exact_handler_resolver_and_sidecar(self) -> None:
        runtime = load_runtime_module()
        execution = importlib.import_module("branespace_computer_local_macos.execution")
        registration = RecordingRegistration()

        with (
            patch.object(runtime, "_require_supported_host") as host_check,
            patch.object(
                execution,
                "_qualified_popen_launch_implementation",
                return_value=True,
            ) as launcher_check,
        ):
            runtime.register(registration)

        host_check.assert_called_once_with()
        launcher_check.assert_called_once_with()
        self.assertEqual(1, len(registration.acquisitions))
        acquisition = registration.acquisitions[0]
        self.assertEqual(
            os.access("/usr/bin/python3", os.X_OK), acquisition["confined_posix_folder_reads"]
        )
        self.assertEqual(EXPECTED_PROVIDER_ID, acquisition["provider_id"])
        self.assertEqual(
            runtime.ARTIFACT_ACQUISITION_PROVIDER_ID, acquisition["acquisition_provider_id"]
        )
        self.assertEqual("computer.artifact.acquire.v1", acquisition["contract_id"])
        self.assertEqual(
            "branespace_computer_local_macos.artifact_acquisition",
            acquisition["handler"].__module__,
        )
        self.assertEqual(1, len(registration.providers))
        provider = registration.providers[0]
        self.assertEqual(EXPECTED_PROVIDER_ID, provider["provider_id"])
        self.assertEqual("computer.execute", provider["capability_name"])
        self.assertIs(
            runtime.COMPUTER_EXECUTE_REQUIRED_RISK_CLASS,
            provider["risk_class"],
        )
        handler = provider["handler"]
        self.assertEqual("branespace_computer_local_macos.execution", handler.__module__)
        self.assertEqual("handle", handler.__name__)
        self.assertEqual(2, handler.__code__.co_argcount)
        self.assertEqual(
            [
                {
                    "provider_id": EXPECTED_PROVIDER_ID,
                    "resolver": registration.resolvers[0]["resolver"],
                }
            ],
            registration.resolvers,
        )
        resolver = registration.resolvers[0]["resolver"]
        self.assertEqual("branespace_computer_local_macos.resources", resolver.__module__)
        self.assertEqual("resolve_local_macos_current_user_resource", resolver.__name__)
        self.assertEqual(0, resolver.__code__.co_argcount)
        self.assertEqual(
            [
                {
                    "provider_id": EXPECTED_PROVIDER_ID,
                    "steward_plugin_id": "ai.branespace.core.computer_resources",
                    "contract_id": "computer.execute.trusted_host.posix_argv.v1",
                    "contract_digest": EXPECTED_CONTRACT_DIGEST,
                }
            ],
            registration.contracts,
        )

    def test_exact_popen_launcher_gate_precedes_registration_mutation(self) -> None:
        runtime = load_runtime_module()
        execution = importlib.import_module("branespace_computer_local_macos.execution")

        implementation = execution.subprocess.Popen._execute_child
        source = execution.inspect.getsource(implementation)
        signature = execution.inspect.signature(implementation)
        captured = object()

        def closure() -> object:
            return captured

        with patch.object(execution.inspect, "getsource", return_value=source + " "):
            self.assertFalse(execution._qualified_execute_child(implementation))
        with patch.object(
            execution.inspect,
            "signature",
            return_value="different-signature",
        ):
            self.assertFalse(execution._qualified_execute_child(implementation))
        with (
            patch.object(execution.inspect, "getsource", return_value=source),
            patch.object(execution.inspect, "signature", return_value=signature),
        ):
            self.assertFalse(execution._qualified_execute_child(closure))
        with patch.object(
            execution.inspect,
            "getsource",
            side_effect=OSError("private inspection detail"),
        ):
            self.assertFalse(execution._qualified_execute_child(implementation))

        registration = RecordingRegistration()
        with (
            patch.object(runtime, "_require_supported_host"),
            patch.object(
                execution,
                "_qualified_popen_launch_implementation",
                return_value=False,
            ),
            self.assertRaises(runtime.LocalMacOSProviderUnavailableError) as raised,
        ):
            runtime.register(registration)

        self.assertEqual("local macOS provider is unavailable", str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)
        self.assertEqual([], registration.providers)
        self.assertEqual([], registration.resolvers)
        self.assertEqual([], registration.contracts)

    def test_unsupported_host_fails_before_registration_mutation(self) -> None:
        runtime = load_runtime_module()
        registration = RecordingRegistration()
        with (
            patch.object(
                runtime,
                "_require_supported_host",
                side_effect=runtime.LocalMacOSProviderUnavailableError(
                    "local macOS provider is unavailable"
                ),
            ),
            self.assertRaises(runtime.LocalMacOSProviderUnavailableError),
        ):
            runtime.register(registration)
        self.assertEqual([], registration.providers)
        self.assertEqual([], registration.resolvers)
        self.assertEqual([], registration.contracts)

    def test_host_gate_rejects_platform_root_and_principal_drift(self) -> None:
        runtime = load_runtime_module()
        cases = (
            {
                "platform": "linux",
                "os_name": "posix",
                "uid": 501,
                "euid": 501,
                "gid": 20,
                "egid": 20,
            },
            {
                "platform": "darwin",
                "os_name": "nt",
                "uid": 501,
                "euid": 501,
                "gid": 20,
                "egid": 20,
            },
            {
                "platform": "darwin",
                "os_name": "posix",
                "uid": 0,
                "euid": 0,
                "gid": 0,
                "egid": 0,
            },
            {
                "platform": "darwin",
                "os_name": "posix",
                "uid": 501,
                "euid": 502,
                "gid": 20,
                "egid": 20,
            },
            {
                "platform": "darwin",
                "os_name": "posix",
                "uid": 501,
                "euid": 501,
                "gid": 20,
                "egid": 21,
            },
        )
        for case in cases:
            with (
                self.subTest(case=case),
                patch.object(runtime.sys, "platform", case["platform"]),
                patch.object(runtime.os, "name", case["os_name"]),
                patch.object(runtime.os, "getuid", return_value=case["uid"], create=True),
                patch.object(
                    runtime.os,
                    "geteuid",
                    return_value=case["euid"],
                    create=True,
                ),
                patch.object(runtime.os, "getgid", return_value=case["gid"], create=True),
                patch.object(
                    runtime.os,
                    "getegid",
                    return_value=case["egid"],
                    create=True,
                ),
                self.assertRaises(runtime.LocalMacOSProviderUnavailableError) as raised,
            ):
                runtime._require_supported_host()
            self.assertEqual(
                "local macOS provider is unavailable",
                str(raised.exception),
            )

    def test_host_gate_does_not_retain_private_identity_failure(self) -> None:
        runtime = load_runtime_module()
        secret = "private principal lookup detail"
        with (
            patch.object(runtime.sys, "platform", "darwin"),
            patch.object(runtime.os, "name", "posix"),
            patch.object(
                runtime.os,
                "getuid",
                side_effect=OSError(secret),
                create=True,
            ),
            self.assertRaises(runtime.LocalMacOSProviderUnavailableError) as raised,
        ):
            runtime._require_supported_host()

        self.assertEqual("local macOS provider is unavailable", str(raised.exception))
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_host_gate_rejects_every_unqualified_interpreter_before_mutation(
        self,
    ) -> None:
        runtime = load_runtime_module()
        qualified = (
            "cpython",
            (3, 14, 5, "final", 0),
            ("v3.14.5:5607950ef23", "May 10 2026 07:38:09"),
            "cpython-314-darwin",
            0,
        )
        cases = (
            (
                "implementation",
                ("pypy", *qualified[1:]),
            ),
            (
                "version_micro",
                (qualified[0], (3, 14, 4, "final", 0), *qualified[2:]),
            ),
            (
                "version_releaselevel",
                (qualified[0], (3, 14, 5, "candidate", 0), *qualified[2:]),
            ),
            (
                "version_serial",
                (qualified[0], (3, 14, 5, "final", 1), *qualified[2:]),
            ),
            (
                "version_field_type",
                (qualified[0], (3, 14, 5, "final", False), *qualified[2:]),
            ),
            (
                "build_id",
                (
                    *qualified[:2],
                    (
                        "different-build",
                        "May 10 2026 07:38:09",
                    ),
                    *qualified[3:],
                ),
            ),
            (
                "build_date",
                (
                    *qualified[:2],
                    (
                        "v3.14.5:5607950ef23",
                        "May 11 2026 07:38:09",
                    ),
                    *qualified[3:],
                ),
            ),
            (
                "build_shape",
                (
                    *qualified[:2],
                    [
                        "v3.14.5:5607950ef23",
                        "May 10 2026 07:38:09",
                    ],
                    *qualified[3:],
                ),
            ),
            (
                "soabi",
                (*qualified[:3], "cpython-314d-darwin", qualified[4]),
            ),
            (
                "debug",
                (*qualified[:4], 1),
            ),
        )
        for name, identity in cases:
            registration = RecordingRegistration()
            with (
                self.subTest(name=name),
                patch.object(
                    runtime,
                    "_observe_interpreter_identity",
                    return_value=identity,
                ),
                self.assertRaises(runtime.LocalMacOSProviderUnavailableError) as raised,
            ):
                runtime.register(registration)
            self.assertEqual(
                "local macOS provider is unavailable",
                str(raised.exception),
            )
            self.assertEqual([], registration.providers)
            self.assertEqual([], registration.resolvers)
            self.assertEqual([], registration.contracts)

    def test_host_gate_does_not_retain_private_interpreter_failure(self) -> None:
        runtime = load_runtime_module()
        secret = "private interpreter inspection detail"
        with (
            patch.object(runtime.sys, "platform", "darwin"),
            patch.object(runtime.os, "name", "posix"),
            patch.object(
                runtime,
                "_observe_interpreter_identity",
                side_effect=OSError(secret),
            ),
            self.assertRaises(runtime.LocalMacOSProviderUnavailableError) as raised,
        ):
            runtime._require_supported_host()

        self.assertEqual("local macOS provider is unavailable", str(raised.exception))
        self.assertNotIn(secret, str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)
        self.assertIsNone(raised.exception.__context__)

    def test_provider_runtime_has_no_core_service_or_cross_plugin_coupling(
        self,
    ) -> None:
        source_paths = tuple(sorted(EXPECTED_RUNTIME_ROOT.glob("*.py")))
        sources = tuple(path.read_text(encoding="utf-8") for path in source_paths)
        combined = "\n".join(sources)
        for forbidden in (
            "branespace.app",
            "branespace.bootstrap",
            "branespace.data_layer",
            "branespace.kernel",
            "agentic_engine",
            "plugins.",
            "os.system(",
            "shell=True",
        ):
            self.assertNotIn(forbidden, combined)
        approved_core_imports = {
            "branespace.plugin_api.contracts.computer.artifact_acquisition_v1",
            "branespace.plugin_api.contracts.computer.trusted_host_v1",
            "branespace.plugin_api.runtime.computer.execution_v1",
        }
        observed_core_imports: list[str] = []
        for path, source in zip(source_paths, sources, strict=True):
            for node in ast.walk(ast.parse(source, filename=str(path))):
                if isinstance(node, ast.Import):
                    observed_core_imports.extend(
                        alias.name
                        for alias in node.names
                        if alias.name == "branespace" or alias.name.startswith("branespace.")
                    )
                elif (
                    isinstance(node, ast.ImportFrom)
                    and node.module is not None
                    and (node.module == "branespace" or node.module.startswith("branespace."))
                ):
                    observed_core_imports.append(node.module)
        self.assertTrue(observed_core_imports)
        self.assertEqual(approved_core_imports, set(observed_core_imports))
        runtime_source = (EXPECTED_RUNTIME_ROOT / "runtime.py").read_text(encoding="utf-8")
        self.assertIn("handler=handle", runtime_source)
        self.assertIn("resolver=resolve_local_macos_current_user_resource", runtime_source)

    def test_fixture_python_has_no_core_or_agent_engine_import(self) -> None:
        import_pattern = re.compile(
            r"^\s*(?:from|import)\s+(?:branespace|agentic_engine|plugins)(?:\.|\s|$)",
            re.MULTILINE,
        )
        offenders: list[str] = []
        for path in (PROJECT_ROOT / "tests" / "fixtures").rglob("*.py"):
            if import_pattern.search(path.read_text(encoding="utf-8")):
                offenders.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], offenders)

    def test_fixture_python_never_requests_a_shell_subprocess(self) -> None:
        offenders: list[str] = []
        for path in (PROJECT_ROOT / "tests" / "fixtures").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "shell=True" in text or "os.system(" in text:
                offenders.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
