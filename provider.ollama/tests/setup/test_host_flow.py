"""Real activation, policy, durable Jobs, membrane and HTTP; synthetic OS effects."""

import asyncio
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
from branespace.app.services.models.runtime_setup.service import RuntimeSetupService
from branespace.app.services.models.runtime_setup.values import (
    JOB_TYPE,
    PLUGIN_ID,
    RuntimeSetupUnavailable,
)
from branespace.kernel.domain.extensions.runtime import JobState
from branespace.kernel.domain.substrate.status import KernelStatus
from branespace.surfaces.http.application.asgi import create_asgi_app
from branespace.surfaces.http.application.services import HttpServices
from tests.setup.test_workflow import plan


class HostFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.home, self.roots = root / "home", (root / "sources",)
        plugin = self.roots[0] / "provider.ollama"
        plugin.mkdir(parents=True)
        initialize_selected_core(self.home)
        self.storage = select_core_storage(self.home).conversation_storage()
        manifest = json.loads((Path(__file__).parents[2] / "plugin.json").read_text())
        manifest["capabilities"]["provides"] = [
            p
            for p in manifest["capabilities"]["provides"]
            if p["name"].startswith("ollama.runtime.")
        ]
        manifest["connection_types"] = []
        manifest["entrypoints"] = {"python": "setup_fixture:register"}
        manifest["runtime_artifacts"] = ["setup_fixture.py"]
        self.calls, self.block, self.failure = root / "calls", root / "block", root / "fail"
        code = f"""
import json, time
from pathlib import Path
PLAN = {plan()!r}
CALLS, BLOCK, FAIL = Path({str(self.calls)!r}), Path({str(self.block)!r}), Path({str(self.failure)!r})
def inspect(request, context):
    selected = {{key: request.payload[key] for key in ("inference_model", "embedding_model")}}
    return {{"schema_version": 1, "plan": {{**PLAN, **selected}}}}
def setup(request, context):
    with CALLS.open("a") as stream: stream.write("dispatch\\n")
    while BLOCK.exists():
        progress = {{"stage": "downloading", "completed_bytes": 1, "total_bytes": 2, "model": ""}}
        context.emit_activity("ollama.setup.progress", progress)
        time.sleep(0.01)
    if FAIL.exists(): raise RuntimeError("private diagnostic never released")
    selected = {{key: request.payload["plan"][key] for key in ("inference_model", "embedding_model")}}
    return {{"schema_version": 1, "state": "ready", **selected}}
def register(context):
"""
        for provided in manifest["capabilities"]["provides"]:
            action = provided["name"].rsplit(".", 1)[1]
            ref = provided["contract_references"][0]
            code += (
                f"    context.provide_capability(provider_id={PLUGIN_ID + '.' + action!r}, "
                f"capability_name={provided['name']!r}, risk_class={provided['risk_class']!r}, "
                f"handler={action})\n"
            )
            code += f"    context.declare_provider_contract(provider_id={PLUGIN_ID + '.' + action!r}, **{ref!r})\n"
        (plugin / "setup_fixture.py").write_text(code)
        (plugin / "plugin.json").write_text(json.dumps(manifest))
        args = dict(home=self.home, plugin_id=PLUGIN_ID, command_origin="local.cli")
        install_plugin(**args, plugin_source_roots=self.roots)
        enable_plugin(**args)
        activated = activate_plugin(**args, plugin_source_roots=self.roots)
        self.assertIsNone(activated.failure_code)
        self.mounted = load_and_mount_plugin_runtime(
            home=self.home, plugin_source_roots=self.roots, storage_provider=self.storage
        )
        self.addCleanup(lambda: asyncio.run(self.mounted.stop()))
        self.service = self.new_service()

    def new_service(self):
        return RuntimeSetupService(
            home=self.home,
            source_roots=self.roots,
            storage_provider=self.storage,
            mounted_runtime=self.mounted,
        )

    def review(self):
        return self.service.plan(
            inference_model="qwen3:0.6b", embedding_model="qwen3-embedding:0.6b"
        )

    def approve(self, review):
        return self.service.approve(
            operation_id=review["operation_id"], plan_digest=review["plan_digest"], approve=True
        )

    def settled(self, state):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            result = self.service.status()
            if result["state"] == state:
                return result
            time.sleep(0.01)
        self.fail("setup did not settle: " + repr(result))

    def test_review_does_not_install_then_one_approval_reaches_ready(self):
        review = self.review()
        self.assertEqual(review["state"], "review")
        self.assertFalse(self.calls.exists())
        self.approve(review)
        result = self.settled("ready")
        self.assertEqual(result["operation_id"], review["operation_id"])
        self.approve(review)
        self.assertEqual(self.calls.read_text(), "dispatch\n")
        self.assertEqual(self.new_service().status()["state"], "ready")
        with self.storage.session(readonly=True) as session, session.read_snapshot():
            job = session.runtime.get_job(review["operation_id"])
        self.assertEqual(job.state, JobState.COMPLETED)
        self.assertEqual(job.job_type, JOB_TYPE)

    def test_stale_digest_denied_and_newest_review_survives_new_reader(self):
        first = self.review()
        time.sleep(0.005)
        second = self.review()
        self.assertNotEqual(first["operation_id"], second["operation_id"])
        self.assertEqual(self.new_service().status()["operation_id"], second["operation_id"])
        with self.assertRaises(RuntimeSetupUnavailable):
            self.approve(first)
        with self.assertRaises(RuntimeSetupUnavailable):
            self.service.approve(
                operation_id=second["operation_id"], plan_digest="sha256:" + "0" * 64, approve=True
            )
        self.assertFalse(self.calls.exists())

    def test_review_order_uses_durable_creation_order_when_job_timestamps_tie(self):
        ids = [
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "ffffffff-ffff-4fff-8fff-ffffffffffff",
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "11111111-1111-4111-8111-111111111111",
        ]
        with patch("branespace.data_layer.sqlite.extensions.runtime.store.new_id", side_effect=ids):
            first, second = self.review(), self.review()
        with self.storage.session() as session, session.transaction():
            # Deliberately coarsen only the projection's timestamps. Canonical
            # creation events retain the actual order across every backend.
            session.runtime._connection.execute(
                "UPDATE jobs SET created_at = '2026-10-25T00:00:00.000Z'"
            )
        self.assertEqual(self.new_service().status()["operation_id"], second["operation_id"])
        with self.assertRaises(RuntimeSetupUnavailable):
            self.approve(first)

    def test_provider_failure_is_uncertain_and_same_approval_never_repeats(self):
        self.failure.write_text("fail")
        review = self.review()
        self.approve(review)
        result = self.settled("outcome_unknown")
        self.assertNotIn("private diagnostic", json.dumps(result))
        self.approve(review)
        self.assertEqual(self.calls.read_text(), "dispatch\n")
        self.assertEqual(self.new_service().status()["state"], "outcome_unknown")
        recovery = self.review()
        self.assertTrue(recovery["interrupted_previous"])
        with self.assertRaises(RuntimeSetupUnavailable):
            self.approve(recovery)
        repeated_review = self.review()
        self.assertTrue(repeated_review["interrupted_previous"])

    def test_progress_cancel_and_refresh_do_not_repeat_effect(self):
        self.block.write_text("block")
        self.addCleanup(lambda: self.block.unlink(missing_ok=True))
        review = self.review()
        self.approve(review)
        deadline = time.monotonic() + 5
        while self.service.status()["progress"] is None and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(self.service.status()["progress"]["stage"], "downloading")
        self.service.cancel(operation_id=review["operation_id"])
        self.settled("outcome_unknown")
        self.assertEqual(self.calls.read_text(), "dispatch\n")
        self.assertEqual(self.new_service().status()["state"], "outcome_unknown")

    def test_thread_start_failure_retains_durable_nonreplayable_reservation(self):
        review = self.review()
        with (
            patch("threading.Thread.start", side_effect=RuntimeError("start lost")),
            self.assertRaises(RuntimeError),
        ):
            self.approve(review)
        self.assertEqual(self.new_service().status()["state"], "outcome_unknown")
        self.approve(review)
        self.assertFalse(self.calls.exists())

    def test_generic_capability_invocation_cannot_replace_setup_review(self):
        from branespace.app.services.governance.capabilities.invocation_preflights import (
            generic_capability_invocation_unsupported_reason,
        )

        for capability in ("ollama.runtime.inspect", "ollama.runtime.setup"):
            self.assertIsNotNone(generic_capability_invocation_unsupported_reason(capability))
        self.assertFalse(self.calls.exists())

    def test_http_authority_closed_requests_and_read_only_refresh(self):
        reader = AppOnboardingReader(
            app_home=self.home,
            plugin_source_roots=self.roots,
            storage_provider=self.storage,
            mounted_runtime=self.mounted,
        )
        app = create_asgi_app(
            services=HttpServices(
                status_service=SimpleNamespace(status=lambda: KernelStatus(checks=())),
                local_http_command_authority_verifier=SimpleNamespace(
                    verify=lambda **kwargs: SimpleNamespace(allowed=True, reason="allowed")
                ),
                onboarding_reader=reader,
            )
        )
        with TestClient(app) as client:
            route, headers = "/api/v1/onboarding/runtime-setup", {"Authorization": "Bearer fixture"}
            self.assertEqual(client.get(route).status_code, 401)
            response = client.get(route, headers=headers)
            self.assertEqual(response.json()["state"], "idle")
            self.assertEqual(response.headers["cache-control"], "no-store")
            bad = client.post(
                route + "/review",
                headers=headers,
                json={
                    "inference_model": "qwen3:0.6b",
                    "embedding_model": "qwen3-embedding:0.6b",
                    "install_path": "/arbitrary",
                },
            )
            self.assertEqual(bad.status_code, 422)
            response = client.post(
                route + "/review",
                headers=headers,
                json={"inference_model": "qwen3:0.6b", "embedding_model": "qwen3-embedding:0.6b"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            client.get(route, headers=headers)
            self.assertFalse(self.calls.exists())
