import contextlib
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ollama_setup import inspection, network, platforms, workflow

REAL_HOST = platforms.host


def plan():
    return {
        "platform": "linux",
        "architecture": "amd64",
        "host_label": "test-host",
        "runtime_state": "missing",
        "runtime_version": "",
        "runtime_path": "",
        "install_path": "/test/user/.local/share/branespace/ollama",
        "asset_name": "ollama-linux-amd64.tar.zst",
        "release_version": "v1.2.3",
        "asset_url": "https://github.com/ollama/ollama/releases/download/v1.2.3/ollama-linux-amd64.tar.zst",
        "asset_sha256": "sha256:" + "a" * 64,
        "asset_bytes": 100,
        "inference_model": "qwen3:0.6b",
        "embedding_model": "qwen3-embedding:0.6b",
        "native_approval_required": False,
        "inference_ready": False,
        "embedding_ready": False,
        "inference_bytes": 200,
        "embedding_bytes": 300,
        "free_disk_bytes": 100000,
    }


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.progress = Mock()
        self.context = SimpleNamespace(
            emit_activity=Mock(),
            operation_binding_context={
                "schema_id": "onboarding.ollama.setup.authority.v1",
                "operation_id": "fixture-operation",
                "action": "setup",
                "authority_scope_digest": "sha256:" + "a" * 64,
            },
        )
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.home = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.object(Path, "home", return_value=self.home))
        self.stack.enter_context(patch.object(platforms, "host", return_value=("linux", "amd64")))
        self.stack.enter_context(
            patch.object(platforms, "destination", return_value=Path(plan()["install_path"]))
        )
        self.stack.enter_context(
            patch.object(workflow, "exclusive_install", side_effect=contextlib.nullcontext)
        )

    def test_normal_capability_grant_cannot_replace_direct_operator_review(self):
        with (
            patch.object(workflow, "download") as download,
            self.assertRaises(network.SetupUnavailable),
        ):
            workflow.setup(
                SimpleNamespace(
                    payload={"plan": plan()},
                    command_name="capability.invoke",
                    caller_plugin_id="example.plugin",
                ),
                self.context,
            )
        download.assert_not_called()

    def test_registration_never_inspects_or_installs(self):
        with (
            patch.object(inspection, "inspect") as inspect,
            patch.object(platforms, "install") as install,
        ):
            context = Mock()
            workflow.register(context)
        inspect.assert_not_called()
        install.assert_not_called()
        self.assertEqual(
            [c.kwargs["risk_class"] for c in context.provide_capability.call_args_list],
            ["low", "high"],
        )

    def test_inspection_only_reads_and_returns_reviewed_release(self):
        value = plan()
        release = {
            "tag_name": "v1.2.3",
            "assets": [
                {
                    "name": value["asset_name"],
                    "browser_download_url": value["asset_url"],
                    "digest": value["asset_sha256"],
                    "size": 100,
                }
            ],
        }
        with (
            patch.object(inspection, "runtime_status", return_value=""),
            patch.object(platforms, "existing_runtime", return_value=""),
            patch.object(inspection, "model_size", return_value=123),
            patch.object(inspection, "read_json", return_value=release),
            patch.object(platforms, "install") as install,
            patch.object(workflow, "pull") as pull,
        ):
            result = inspection.inspect(
                {
                    "inference_model": value["inference_model"],
                    "embedding_model": value["embedding_model"],
                    "include_release": True,
                },
                self.progress,
            )
        self.assertEqual(result["asset_sha256"], value["asset_sha256"])
        self.assertEqual(result["inference_bytes"], 123)
        install.assert_not_called()
        pull.assert_not_called()

    def test_existing_daemon_reused_and_both_models_verified_without_installer(self):
        with (
            patch.object(inspection, "runtime_status", return_value="1.2.3"),
            patch.object(platforms, "existing_runtime", return_value="/test/ollama"),
            patch.object(
                inspection, "has_model", side_effect=[False, True, False, True]
            ) as available,
            patch.object(workflow, "pull") as pull,
            patch.object(platforms, "install") as install,
            patch.object(platforms, "start") as start,
        ):
            result = workflow.setup(setup_request(plan()), self.context)
        self.assertEqual(result["state"], "ready")
        self.assertEqual(pull.call_count, 2)
        self.assertEqual(
            [c.args[1] for c in available.call_args_list],
            ["completion", "completion", "embedding", "embedding"],
        )
        install.assert_not_called()
        start.assert_not_called()

    def test_missing_runtime_downloads_installs_starts_then_pulls(self):
        with (
            patch.object(inspection, "runtime_status", side_effect=["", "", "1.2.3", "1.2.3"]),
            patch.object(platforms, "existing_runtime", return_value=""),
            patch.object(workflow, "download") as download,
            patch.object(platforms, "install", return_value="/new/ollama") as install,
            patch.object(platforms, "start") as start,
            patch.object(inspection, "has_model", return_value=True),
            patch.object(workflow, "pull") as pull,
        ):
            result = workflow.setup(setup_request(plan()), self.context)
        self.assertEqual(result["state"], "ready")
        download.assert_called_once()
        install.assert_called_once()
        start.assert_called_once()
        pull.assert_not_called()

    def test_linux_download_uses_reviewed_home_space_and_removes_partial_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)

            def interrupted_download(review, path, progress):
                self.assertEqual(path.parent.parent, self.home)
                self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
                path.write_bytes(b"incomplete")
                raise network.SetupUnavailable()

            with (
                patch.object(tempfile, "tempdir", str(temporary)),
                patch.object(inspection, "runtime_status", return_value=""),
                patch.object(platforms, "existing_runtime", return_value=""),
                patch.object(workflow, "download", side_effect=interrupted_download) as download,
                patch.object(platforms, "install") as install,
                self.assertRaises(network.SetupUnavailable),
            ):
                workflow.setup(setup_request(plan()), self.context)

            download.assert_called_once()
            install.assert_not_called()
            self.assertEqual(list(self.home.iterdir()), [])
            self.assertEqual(list(temporary.iterdir()), [])

    def test_changed_path_release_or_remote_model_never_effects(self):
        for key, value in (
            ("install_path", "/arbitrary"),
            ("asset_url", "https://example.com/install"),
            ("asset_sha256", "bad"),
            ("inference_model", "model:cloud"),
        ):
            p = {**plan(), key: value}
            with self.subTest(key=key), patch.object(workflow, "download") as download:
                with self.assertRaises(network.SetupUnavailable):
                    workflow.setup(setup_request(p), self.context)
                download.assert_not_called()

    def test_windows_native_installer_launch_is_observed_without_a_competing_daemon(self):
        value = {
            **plan(),
            "platform": "windows",
            "asset_name": "OllamaSetup.exe",
            "asset_url": "https://github.com/ollama/ollama/releases/download/v1.2.3/OllamaSetup.exe",
        }
        with (
            patch.object(platforms, "host", return_value=("windows", "amd64")),
            patch.object(inspection, "runtime_status", side_effect=["", "", "", "1.2.3", "1.2.3"]),
            patch.object(platforms, "existing_runtime", return_value=""),
            patch.object(workflow, "download"),
            patch.object(platforms, "install", return_value="/new/ollama.exe"),
            patch.object(platforms, "start") as start,
            patch.object(inspection, "has_model", return_value=True),
            patch.object(workflow.time, "sleep"),
        ):
            self.assertEqual(workflow.setup(setup_request(value), self.context)["state"], "ready")
        start.assert_not_called()

    def test_windows_silent_installer_starts_local_daemon_when_installer_leaves_it_stopped(self):
        value = {
            **plan(),
            "platform": "windows",
            "asset_name": "OllamaSetup.exe",
            "asset_url": "https://github.com/ollama/ollama/releases/download/v1.2.3/OllamaSetup.exe",
        }
        with (
            patch.object(platforms, "host", return_value=("windows", "amd64")),
            patch.object(
                inspection,
                "runtime_status",
                side_effect=["", "", "", "", "", "", "1.2.3", "1.2.3"],
            ),
            patch.object(platforms, "existing_runtime", return_value=""),
            patch.object(workflow, "download"),
            patch.object(platforms, "install", return_value=r"C:\Ollama\ollama.exe"),
            patch.object(platforms, "start") as start,
            patch.object(inspection, "has_model", return_value=True),
            patch.object(workflow.time, "sleep"),
        ):
            self.assertEqual(workflow.setup(setup_request(value), self.context)["state"], "ready")
        start.assert_called_once()
        self.assertEqual(start.call_args.args[1], r"C:\Ollama\ollama.exe")

    def test_windows_host_detection_and_silent_per_user_installer_flags(self):
        version = SimpleNamespace(build=22631)
        for machine, py_platform, expected in (
            ("", "win-amd64", ("windows", "amd64")),
            ("", "win-arm64", ("windows", "arm64")),
            ("ARM64", "win-arm64", ("windows", "arm64")),
        ):
            with (
                self.subTest(machine=machine, py_platform=py_platform),
                patch.object(platforms.platform, "system", return_value="Windows"),
                patch.object(platforms.platform, "machine", return_value=machine),
                patch.object(platforms.sysconfig, "get_platform", return_value=py_platform),
                patch.object(platforms.sys, "getwindowsversion", return_value=version, create=True),
            ):
                self.assertEqual(REAL_HOST(), expected)
        target = self.home / "AppData" / "Local" / "Programs" / "Ollama"
        archive = self.home / "OllamaSetup.exe"
        archive.write_bytes(b"MZ")
        calls = []

        def fake_run_owned(args, progress, **kwargs):
            calls.append((args, kwargs))
            if args[0] == str(archive):
                target.mkdir(parents=True, exist_ok=True)
                (target / "ollama.exe").write_bytes(b"MZ")

        win_plan = {
            **plan(),
            "platform": "windows",
            "architecture": "amd64",
            "install_path": str(target),
        }
        with (
            patch.object(platforms, "host", return_value=("windows", "amd64")),
            patch.object(platforms, "destination", return_value=target),
            patch.dict(platforms.os.environ, {"SYSTEMROOT": r"C:\Windows"}, clear=False),
            patch.object(platforms, "run_owned", side_effect=fake_run_owned),
        ):
            installed = platforms.install(win_plan, archive, self.progress)
        self.assertEqual(installed, str(target / "ollama.exe"))
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            calls[1][0],
            [
                str(archive),
                "/SP-",
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                "/CURRENTUSER",
                "/DIR=" + str(target),
            ],
        )

    def test_model_names_accept_dotted_families_and_bare_tags_while_rejecting_traversal_or_cloud(
        self,
    ):
        self.assertEqual(network.model_name("llama3.2:3b"), "llama3.2:3b")
        self.assertEqual(network.model_name("qwen2.5:0.5b"), "qwen2.5:0.5b")
        self.assertEqual(network.model_name("embeddinggemma"), "embeddinggemma:latest")
        self.assertTrue(
            network.allowed("https://registry.ollama.ai/v2/library/llama3.2/manifests/3b")
        )
        for invalid in ("", "llama3..2:3b", "llama3.2.:3b", "model:cloud", "../escape:latest"):
            with self.subTest(invalid=invalid), self.assertRaises(network.SetupUnavailable):
                network.model_name(invalid)

    def test_malformed_and_remote_model_facts_never_count_as_ready(self):
        values = [
            ({"models": "malformed"}, None),
            ({"models": [None]}, None),
            ({"models": [{"name": "model:tag", "remote_host": "https://remote"}]}, None),
            ({"models": [{"name": "model:tag"}]}, {"capabilities": "completion"}),
        ]
        for tags, details in values:
            with (
                self.subTest(tags=tags, details=details),
                patch.object(inspection, "read_json", side_effect=[tags, details]),
            ):
                self.assertFalse(inspection.has_model("model:tag", "completion"))

    def test_low_disk_space_is_rechecked_after_review_before_download(self):
        with (
            patch.object(inspection, "runtime_status", return_value=""),
            patch.object(platforms, "existing_runtime", return_value=""),
            patch.object(workflow.shutil, "disk_usage", return_value=SimpleNamespace(free=0)),
            patch.object(workflow, "download") as download,
            self.assertRaises(network.SetupUnavailable),
        ):
            workflow.setup(setup_request(plan()), self.context)
        download.assert_not_called()

    def test_model_failure_does_not_install_or_retry_or_report_ready(self):
        with (
            patch.object(inspection, "runtime_status", return_value="1.2.3"),
            patch.object(platforms, "existing_runtime", return_value="/existing"),
            patch.object(inspection, "has_model", return_value=False),
            patch.object(workflow, "pull", side_effect=network.SetupUnavailable()) as pull,
            self.assertRaises(network.SetupUnavailable),
        ):
            workflow.setup(setup_request(plan()), self.context)
        self.assertEqual(pull.call_count, 1)

    def test_cancelled_authority_stops_before_download(self):
        context = self.context
        context.emit_activity.side_effect = RuntimeError("revoked")
        with patch.object(workflow, "download") as download, self.assertRaises(RuntimeError):
            workflow.setup(setup_request(plan()), context)
        download.assert_not_called()

    def test_checksum_size_and_cancellation_are_checked_during_download(self):
        raw = b"verified bytes"
        value = {
            **plan(),
            "asset_bytes": len(raw),
            "asset_sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
        }
        with tempfile.TemporaryDirectory() as directory:
            for changed, expected in (
                (value, True),
                ({**value, "asset_sha256": "sha256:" + "f" * 64}, False),
                ({**value, "asset_bytes": 2}, False),
            ):
                target = Path(directory) / "download"
                with patch.object(network, "open_request", return_value=io.BytesIO(raw)):
                    if expected:
                        network.download(changed, target, self.progress)
                        self.assertEqual(target.read_bytes(), raw)
                    else:
                        with self.assertRaises(network.SetupUnavailable):
                            network.download(changed, target, self.progress)
                target.unlink(missing_ok=True)

    def test_closed_url_boundary_and_fragmented_pull_stream(self):
        for url in (
            "https://evil.example/install",
            network.LOOPBACK + "/api/generate",
            "http://localhost:9999/api/pull",
            network.LOOPBACK + "/api/pull?redirect=x",
        ):
            with self.assertRaises(network.SetupUnavailable):
                network.open_request(url)
        events = b'{"status":"pulling","completed":1,"total":2}\n{"status":"success"}\n'
        with patch.object(network, "open_request", return_value=io.BytesIO(events)) as send:
            network.pull("qwen3:0.6b", self.progress)
        self.assertEqual(
            send.call_args.args,
            (network.LOOPBACK + "/api/pull", {"model": "qwen3:0.6b", "stream": True}),
        )
        with (
            patch.object(
                network,
                "open_request",
                return_value=io.BytesIO(b'{"error":"private native failure"}\n'),
            ),
            self.assertRaisesRegex(network.SetupUnavailable, "could not confirm"),
        ):
            network.pull("qwen3:0.6b", self.progress)

    def test_zip_traversal_rejected_before_native_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "archive.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("Ollama.app/../../escape", "no")
            with self.assertRaises(network.SetupUnavailable):
                platforms.safe_zip(archive)

    def test_manifest_setup_contract_digests_match_registered_values(self):
        from branespace.kernel.domain.capabilities.contract_declarations import (
            parse_capability_contract_packages,
        )
        from branespace.kernel.domain.capabilities.contract_manifests import (
            capability_contract_digest,
        )

        manifest = json.loads((Path(__file__).parents[2] / "plugin.json").read_text())
        values = {
            c.capability_name: capability_contract_digest(
                steward_plugin_id=workflow.PLUGIN_ID, package=c
            )
            for c in parse_capability_contract_packages(manifest["capabilities"]["contracts"])
        }
        self.assertEqual(values, workflow.CONTRACT_DIGESTS)


def setup_request(value):
    return SimpleNamespace(
        payload={"plan": value},
        command_name="onboarding.ollama.setup",
        caller_plugin_id="local.node.operator",
        command_origin="local.http",
        invocation_id="fixture-operation",
    )
