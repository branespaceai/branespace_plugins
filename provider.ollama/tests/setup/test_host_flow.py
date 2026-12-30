"""Real activation, policy, durable Jobs, membrane and HTTP; synthetic OS effects."""

import contextlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from branespace.app.server.features.onboarding.composition import AppOnboardingReader
from branespace.app.services.models.runtime_setup.service import RuntimeSetupService
from branespace.app.services.models.runtime_setup.values import (
    JOB_TYPE,
    RuntimeSetupUnavailable,
)
from branespace.kernel.domain.extensions.runtime import JobState
from branespace.kernel.domain.substrate.status import KernelStatus
from branespace.surfaces.http.application.asgi import create_asgi_app
from branespace.surfaces.http.application.services import HttpServices
from tests.setup.installed import mount_provider


class HostFlowTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home = root / "home"
        patches = self.enterContext(contextlib.ExitStack())
        self.roots, self.storage, self.mounted, native = mount_provider(self, self.home, patches)
        inspection, platforms = native["inspection"], native["platforms"]
        target = root / "Applications" / "Ollama.app"
        self.dispatch = Mock(side_effect=contextlib.nullcontext)
        self.block = self.failure = False
        self.addCleanup(setattr, self, "block", False)
        running = False

        def start(plan, runtime, progress):
            nonlocal running
            while self.block:
                progress("starting")
                time.sleep(0.01)
            if self.failure:
                raise RuntimeError("private diagnostic never released")
            running = True

        def unexpected_download(*args):
            raise AssertionError("an installed runtime with both models needs no download")

        patches.enter_context(
            patch.dict(
                native,
                {
                    "exclusive_install": self.dispatch,
                    "download": unexpected_download,
                    "pull": unexpected_download,
                },
            )
        )
        patches.enter_context(patch.object(platforms, "host", return_value=("macos", "arm64")))
        patches.enter_context(patch.object(platforms, "destination", return_value=target))
        patches.enter_context(
            patch.object(
                platforms,
                "existing_runtime",
                return_value=str(target / "Contents" / "Resources" / "ollama"),
            )
        )
        self.start = patches.enter_context(patch.object(platforms, "start", side_effect=start))
        patches.enter_context(
            patch.object(
                inspection, "runtime_status", side_effect=lambda: "0.40.26" if running else ""
            )
        )
        patches.enter_context(patch.object(inspection, "model_size", return_value=-1))
        patches.enter_context(patch.object(inspection, "has_model", return_value=True))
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
        self.assertEqual(review["plan"]["runtime_state"], "installed")
        self.assertFalse(review["plan"]["asset_url"])
        self.dispatch.assert_not_called()
        self.start.assert_not_called()
        self.approve(review)
        result = self.settled("ready")
        self.assertEqual(result["operation_id"], review["operation_id"])
        self.approve(review)
        self.dispatch.assert_called_once_with()
        self.start.assert_called_once()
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
        self.dispatch.assert_not_called()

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
        self.failure = True
        review = self.review()
        self.approve(review)
        result = self.settled("outcome_unknown")
        self.assertNotIn("private diagnostic", json.dumps(result))
        self.approve(review)
        self.dispatch.assert_called_once_with()
        self.assertEqual(self.new_service().status()["state"], "outcome_unknown")
        recovery = self.review()
        self.assertTrue(recovery["interrupted_previous"])
        with self.assertRaises(RuntimeSetupUnavailable):
            self.approve(recovery)
        repeated_review = self.review()
        self.assertTrue(repeated_review["interrupted_previous"])

    def test_progress_cancel_and_refresh_do_not_repeat_effect(self):
        self.block = True
        review = self.review()
        self.approve(review)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if (self.service.status()["progress"] or {}).get("stage") == "starting":
                break
            time.sleep(0.01)
        self.assertEqual(self.service.status()["progress"]["stage"], "starting")
        self.service.cancel(operation_id=review["operation_id"])
        self.settled("outcome_unknown")
        self.dispatch.assert_called_once_with()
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
        self.dispatch.assert_not_called()

    def test_generic_capability_invocation_cannot_replace_setup_review(self):
        from branespace.app.services.governance.capabilities.invocation_preflights import (
            generic_capability_invocation_unsupported_reason,
        )

        for capability in ("ollama.runtime.inspect", "ollama.runtime.setup"):
            self.assertIsNotNone(generic_capability_invocation_unsupported_reason(capability))
        self.dispatch.assert_not_called()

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
            self.dispatch.assert_not_called()
