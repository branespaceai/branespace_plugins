from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CORE_PIN = "b3d2bea9ed80f72d0c8f283d3697a378244cb2cd"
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
    "plugins/provider.computer.local_macos/branespace_computer_local_macos/runtime.py",
}
EXPECTED_CONTRACT_DIGEST = (
    "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"
)


class RecordingRegistration:
    def __init__(self) -> None:
        self.providers: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []

    def provide_capability(self, **kwargs: object) -> None:
        self.providers.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs: object) -> None:
        self.contracts.append(dict(kwargs))


def load_runtime_module() -> ModuleType:
    runtime_path = EXPECTED_RUNTIME_ROOT / "runtime.py"
    spec = importlib.util.spec_from_file_location(
        "source_staged_local_macos_runtime",
        runtime_path,
    )
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load source-staged runtime")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RepositoryBoundaryTests(unittest.TestCase):
    def test_core_pin_remains_exact_and_read_only(self) -> None:
        pin = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        self.assertEqual(
            [EXPECTED_CORE_PIN],
            re.findall(r"^commit:\s*([0-9a-f]{40})\s*$", pin, re.MULTILINE),
        )
        self.assertIn("policy: read-only", pin)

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
            if path.parent == tests_root and path.name.startswith("test_"):
                continue
            unexpected.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], unexpected)

    def test_manifest_declares_one_exact_critical_contract_reference(self) -> None:
        manifest = json.loads(EXPECTED_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(EXPECTED_PLUGIN_ID, manifest["id"])
        self.assertEqual("0.2.0", manifest["version"])
        self.assertEqual("provider", manifest["type"])
        self.assertEqual(
            "branespace_computer_local_macos.runtime:register",
            manifest["entrypoints"]["python"],
        )
        self.assertEqual(
            [
                "branespace_computer_local_macos/__init__.py",
                "branespace_computer_local_macos/execution.py",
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

    def test_registration_publishes_descriptor_and_sidecar_without_handler(
        self,
    ) -> None:
        runtime = load_runtime_module()
        registration = RecordingRegistration()

        with patch.object(runtime, "_require_supported_host") as host_check:
            runtime.register(registration)

        host_check.assert_called_once_with()
        self.assertEqual(
            [
                {
                    "provider_id": EXPECTED_PROVIDER_ID,
                    "capability_name": "computer.execute",
                    "risk_class": "critical",
                }
            ],
            registration.providers,
        )
        self.assertNotIn("handler", registration.providers[0])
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

    def test_runtime_registration_has_no_execution_or_handler_path(self) -> None:
        source = (EXPECTED_RUNTIME_ROOT / "runtime.py").read_text(encoding="utf-8")
        for forbidden in (
            "subprocess",
            "Popen(",
            "os.system(",
            "shell=True",
            "handler=",
            "branespace.app",
            "agentic_engine",
        ):
            self.assertNotIn(forbidden, source)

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
