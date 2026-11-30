"""HTTP to the actual activated Ollama plugin, with only native effects replaced."""

import asyncio
import contextlib
import hashlib
import inspect
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from branespace.app.runtime.storage.selection import initialize_selected_core, select_core_storage
from branespace.app.server.features.onboarding.composition import AppOnboardingReader
from branespace.app.services.extensions.management.lifecycle.commands import (
    activate_plugin,
    enable_plugin,
    install_plugin,
)
from branespace.app.services.extensions.runtime import load_and_mount_plugin_runtime
from branespace.kernel.domain.substrate.status import KernelStatus
from branespace.surfaces.http.application.asgi import create_asgi_app
from branespace.surfaces.http.application.services import HttpServices


class InstalledWorkflowTests(unittest.TestCase):
    def test_review_install_pull_verify_and_reopen_through_real_http_and_plugin(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as patches:
            home = Path(directory) / "home"
            # The standalone Core wheel contains no plugin source catalog. Use the actual
            # inert core.models manifest from branespace commit 305c0dd10090a21d03016312370e1cdb96f3f68b.
            manifest = (
                Path(__file__).parents[1] / "fixtures/core-models-manifest.json"
            ).read_bytes()
            self.assertEqual(
                hashlib.sha256(manifest).hexdigest(),
                "44e09ae498de85077b3c3b67b583c7fc7397f392d4dc6f0b3d4666d5e193f228",
            )
            catalog = Path(directory) / "catalog"
            steward = catalog / "core.models"
            steward.mkdir(parents=True)
            (steward / "plugin.json").write_bytes(manifest)
            roots = (catalog, Path(__file__).parents[3])
            initialize_selected_core(home)
            plugin_id = "ai.branespace.provider.ollama"
            args = dict(home=home, plugin_id=plugin_id, command_origin="local.cli")
            install_plugin(**args, plugin_source_roots=roots)
            enable_plugin(**args)
            self.assertIsNone(activate_plugin(**args, plugin_source_roots=roots).failure_code)
            storage = select_core_storage(home).conversation_storage()
            mounted = load_and_mount_plugin_runtime(
                home=home, plugin_source_roots=roots, storage_provider=storage
            )
            patches.callback(lambda: asyncio.run(mounted.stop()))
            runtime = mounted.loading_result_for_host(app_home=home, source_roots=roots)
            handler = next(
                item.handler
                for item in runtime.provider_handlers
                if item.provider_id == plugin_id + ".setup"
            )
            native = inspect.unwrap(handler).__globals__
            inspection, platforms = native["inspection"], native["platforms"]
            state = {"installed": False, "running": False, "models": set(), "effects": []}
            target = Path(directory) / "runtime"
            inference, embedding = "qwen3:0.6b", "qwen3-embedding:0.6b"

            def read_json(url, payload=None):
                if url.endswith("/releases/latest"):
                    return {
                        "tag_name": "v1.2.3",
                        "assets": [
                            {
                                "name": "ollama-linux-amd64.tar.zst",
                                "browser_download_url": "https://github.com/ollama/ollama/releases/download/v1.2.3/ollama-linux-amd64.tar.zst",
                                "digest": "sha256:" + "a" * 64,
                                "size": 10,
                            }
                        ],
                    }
                if url.endswith("/version"):
                    if not state["running"]:
                        raise OSError("synthetic missing daemon")
                    return {"version": "1.2.3"}
                if url.endswith("/tags"):
                    return {"models": [{"name": name} for name in state["models"]]}
                if url.endswith("/show"):
                    return {
                        "capabilities": [
                            "completion" if payload["model"] == inference else "embedding"
                        ]
                    }
                raise AssertionError("unexpected native request")

            def download(plan, archive, progress):
                state["effects"].append("download")
                progress("downloading", 10, 10)
                archive.write_bytes(b"synthetic")

            def install(plan, archive, progress):
                state["effects"].append("install")
                progress("installing")
                state["installed"] = True
                return str(target / "bin/ollama")

            def start(plan, runtime_path, progress):
                state["effects"].append("start")
                progress("starting")
                state["running"] = True

            def pull(model, progress):
                state["effects"].append("pull:" + model)
                progress("pulling", 100, 100, model)
                state["models"].add(model)

            patches.enter_context(
                patch.dict(
                    native,
                    {
                        "download": download,
                        "pull": pull,
                        "exclusive_install": contextlib.nullcontext,
                    },
                )
            )
            patches.enter_context(patch.object(platforms, "host", return_value=("linux", "amd64")))
            patches.enter_context(patch.object(platforms, "destination", return_value=target))
            patches.enter_context(
                patch.object(
                    platforms,
                    "existing_runtime",
                    side_effect=lambda _: str(target / "bin/ollama") if state["installed"] else "",
                )
            )
            patches.enter_context(patch.object(platforms, "install", side_effect=install))
            patches.enter_context(patch.object(platforms, "start", side_effect=start))
            patches.enter_context(patch.object(inspection, "read_json", side_effect=read_json))
            patches.enter_context(patch.object(inspection, "model_size", return_value=100))
            reader = AppOnboardingReader(
                app_home=home,
                plugin_source_roots=roots,
                storage_provider=storage,
                mounted_runtime=mounted,
            )
            app = create_asgi_app(
                services=HttpServices(
                    status_service=SimpleNamespace(status=lambda: KernelStatus(checks=())),
                    onboarding_reader=reader,
                    local_http_command_authority_verifier=SimpleNamespace(
                        verify=lambda **_: SimpleNamespace(allowed=True, reason="allowed")
                    ),
                )
            )
            with TestClient(app) as client:
                route, headers = (
                    "/api/v1/onboarding/runtime-setup",
                    {"Authorization": "Bearer synthetic"},
                )
                self.assertEqual(client.get(route, headers=headers).json()["state"], "idle")
                response = client.post(
                    route + "/review",
                    headers=headers,
                    json={"inference_model": inference, "embedding_model": embedding},
                )
                self.assertEqual(response.status_code, 200, response.text)
                review = response.json()
                self.assertEqual(review["plan"]["runtime_state"], "missing")
                self.assertEqual(state["effects"], [])
                approval = {
                    "operation_id": review["operation_id"],
                    "plan_digest": review["plan_digest"],
                    "approve": True,
                }
                self.assertEqual(
                    client.post(route + "/approve", headers=headers, json=approval).status_code, 200
                )
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    result = client.get(route, headers=headers).json()
                    if result["state"] not in ("running", "cancelling"):
                        break
                    time.sleep(0.01)
                self.assertEqual(result["state"], "ready", json.dumps(result))
                self.assertEqual(
                    state["effects"],
                    ["download", "install", "start", "pull:" + inference, "pull:" + embedding],
                )
                client.post(route + "/approve", headers=headers, json=approval)
                self.assertEqual(len(state["effects"]), 5)
                reopened = AppOnboardingReader(
                    app_home=home,
                    plugin_source_roots=roots,
                    storage_provider=storage,
                    mounted_runtime=mounted,
                )
                self.assertEqual(reopened.runtime_setup_status()["state"], "ready")
