from __future__ import annotations

import importlib
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CORE_PIN = "a0f2c83b037a53528dd57c826c11103fd2b9206f"
DEFAULT_CORE_REPO = "/Users/ivansivak/dev/projects/branespace"
CORE_REPO = Path(os.environ.get("BRANESPACE_REPO", DEFAULT_CORE_REPO)).resolve()
EXPECTED_PLUGIN_ID = "ai.branespace.provider.computer.local_macos"
EXPECTED_PROVIDER_ID = f"{EXPECTED_PLUGIN_ID}.current_user"
EXPECTED_MANIFEST_PATH = (
    PROJECT_ROOT / "plugins" / "provider.computer.local_macos" / "plugin.json"
)
EXPECTED_RUNTIME_ROOT = (
    PROJECT_ROOT
    / "plugins"
    / "provider.computer.local_macos"
    / "branespace_computer_local_macos"
)
EXPECTED_RUNTIME_FILES = {
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/__init__.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/execution.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/resources.py",
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/runtime.py",
}
EXPECTED_CONTRACT_DIGEST = (
    "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
)


class RecordingRegistration:
    def __init__(self) -> None:
        self.providers: list[dict[str, object]] = []
        self.resolvers: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []

    def provide_capability(self, **kwargs: object) -> None:
        self.providers.append(dict(kwargs))

    def declare_computer_resource_resolver(self, **kwargs: object) -> None:
        self.resolvers.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs: object) -> None:
        self.contracts.append(dict(kwargs))


def load_runtime_module():
    prioritized = (str(CORE_REPO), str(EXPECTED_RUNTIME_ROOT.parent))
    sys.path[:] = [
        *prioritized,
        *(entry for entry in sys.path if entry not in prioritized),
    ]
    runtime = importlib.import_module("branespace_computer_local_macos.runtime")
    permissions_module = sys.modules[runtime.RiskClass.__module__]
    expected_path = (
        CORE_REPO / "branespace" / "kernel" / "domain" / "permissions.py"
    ).resolve(strict=True)
    try:
        actual_path = Path(permissions_module.__file__).resolve(strict=True)
    except (AttributeError, OSError, RuntimeError) as exc:
        raise AssertionError("Core permissions provenance is unavailable") from exc
    if actual_path != expected_path:
        raise AssertionError("Core permissions did not load from the selected checkout")
    return runtime


class RepositoryBoundaryTests(unittest.TestCase):
    def test_core_pin_remains_exact_and_read_only(self) -> None:
        pin = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        self.assertEqual(
            [EXPECTED_CORE_PIN],
            re.findall(r"^commit:\s*([0-9a-f]{40})\s*$", pin, re.MULTILINE),
        )
        self.assertIn("policy: read-only", pin)

    def test_core_imports_resolve_from_the_selected_checkout(self) -> None:
        runtime = load_runtime_module()
        permissions_module = sys.modules[runtime.RiskClass.__module__]
        module_path = Path(permissions_module.__file__).resolve()
        self.assertEqual(
            (CORE_REPO / "branespace" / "kernel" / "domain" / "permissions.py").resolve(
                strict=True
            ),
            module_path,
        )

    def test_public_plugin_scaffold_has_no_distribution_packaging_yet(self) -> None:
        manifests = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in PROJECT_ROOT.rglob("plugin.json")
        }
        self.assertEqual(
            {"plugins/provider.computer.local_macos/plugin.json"},
            manifests,
        )
        runtime_files = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in EXPECTED_RUNTIME_ROOT.rglob("*.py")
        }
        self.assertEqual(EXPECTED_RUNTIME_FILES, runtime_files)
        packaging_files = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in PROJECT_ROOT.rglob("*")
            if path.is_file()
            and path.name in {"pyproject.toml", "setup.py", "setup.cfg", "MANIFEST.in"}
        }
        self.assertEqual(set(), packaging_files)

    def test_executable_sources_are_confined_to_declared_and_test_paths(self) -> None:
        fixture_root = PROJECT_ROOT / "tests" / "fixtures"
        tests_root = PROJECT_ROOT / "tests"
        test_support_root = tests_root / "support"
        allowed_exact = {PROJECT_ROOT / "scripts" / "verify.py"}
        allowed_exact.update(PROJECT_ROOT / path for path in EXPECTED_RUNTIME_FILES)
        executable_suffixes = {".py", ".c", ".h", ".sh", ".service"}
        unexpected: list[str] = []
        for path in PROJECT_ROOT.rglob("*"):
            if not path.is_file() or path.suffix not in executable_suffixes:
                continue
            if path in allowed_exact:
                continue
            if path.is_relative_to(fixture_root):
                continue
            if path.is_relative_to(test_support_root):
                continue
            if path.parent == tests_root and path.name.startswith("test_"):
                continue
            unexpected.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], unexpected)

    def test_manifest_declares_one_exact_critical_contract_reference(self) -> None:
        manifest = json.loads(EXPECTED_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(EXPECTED_PLUGIN_ID, manifest["id"])
        self.assertEqual("0.3.0", manifest["version"])
        self.assertEqual("provider", manifest["type"])
        self.assertEqual(
            "branespace_computer_local_macos.runtime:register",
            manifest["entrypoints"]["python"],
        )
        self.assertEqual(
            [
                "branespace_computer_local_macos/__init__.py",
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
                            "steward_plugin_id": (
                                "ai.branespace.core.computer_resources"
                            ),
                            "contract_id": (
                                "computer.execute.trusted_host.posix_argv.v1"
                            ),
                            "contract_digest": EXPECTED_CONTRACT_DIGEST,
                        }
                    ],
                }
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
        self.assertEqual(1, len(registration.providers))
        provider = registration.providers[0]
        self.assertEqual(EXPECTED_PROVIDER_ID, provider["provider_id"])
        self.assertEqual("computer.execute", provider["capability_name"])
        self.assertIs(runtime.RiskClass.CRITICAL, provider["risk_class"])
        handler = provider["handler"]
        self.assertEqual(
            "branespace_computer_local_macos.execution", handler.__module__
        )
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
        self.assertEqual(
            "branespace_computer_local_macos.resources", resolver.__module__
        )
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
        with patch.object(
            runtime,
            "_require_supported_host",
            side_effect=runtime.LocalMacOSProviderUnavailableError(
                "local macOS provider is unavailable"
            ),
        ):
            with self.assertRaises(runtime.LocalMacOSProviderUnavailableError):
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
                patch.object(
                    runtime.os, "getuid", return_value=case["uid"], create=True
                ),
                patch.object(
                    runtime.os,
                    "geteuid",
                    return_value=case["euid"],
                    create=True,
                ),
                patch.object(
                    runtime.os, "getgid", return_value=case["gid"], create=True
                ),
                patch.object(
                    runtime.os,
                    "getegid",
                    return_value=case["egid"],
                    create=True,
                ),
            ):
                with self.assertRaises(
                    runtime.LocalMacOSProviderUnavailableError
                ) as raised:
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
        sources = tuple(
            path.read_text(encoding="utf-8")
            for path in EXPECTED_RUNTIME_ROOT.glob("*.py")
        )
        combined = "\n".join(sources)
        for forbidden in (
            "branespace.app",
            "branespace.bootstrap",
            "branespace.data_layer",
            "agentic_engine",
            "plugins.",
            "os.system(",
            "shell=True",
        ):
            self.assertNotIn(forbidden, combined)
        runtime_source = (EXPECTED_RUNTIME_ROOT / "runtime.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("handler=handle", runtime_source)
        self.assertIn(
            "resolver=resolve_local_macos_current_user_resource", runtime_source
        )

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
