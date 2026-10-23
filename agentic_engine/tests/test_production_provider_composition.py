from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import unittest
import urllib.error
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from scripts.engine_sources import provider_runtime_files
from tests.core_runtime_mode import core_contract_catalog
from tests.test_agentic_engine_plugin import (
    import_branespace_host,
    run_cli,
)
from tests.test_direct_agent_run_acceptance import (
    _output_value,
    _run_direct_restart_probe,
)
from tests.test_external_plugin_acceptance import (
    _run_cli_lifecycle,
    _stage_real_agentic_plugin,
)

AGENTIC_PLUGIN_ID = "ai.branespace.core.agentic_engine"
AGENT_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
MEMORY_AWARE_AGENT_PROVIDER_ID = f"{AGENT_PROVIDER_ID}.memory_aware"
COMPOSITE_PROVIDER_ID = "ai.branespace.core.agentic_engine.default"
CORE_MODELS_PLUGIN_ID = "ai.branespace.core.models"
CORE_AGENT_RUNTIME_PLUGIN_ID = "ai.branespace.core.agent_runtime"
MODEL_CALLER_PLUGIN_ID = "ai.branespace.test.agentic_engine.model_caller"
OPENAI_PLUGIN_ID = "ai.branespace.provider.openai"
OPENAI_PROVIDER_ID = "ai.branespace.provider.openai.default"
OPENAI_EMBEDDING_PROVIDER_ID = "ai.branespace.provider.openai.embedding"
OPENAI_CONNECTION_TYPE_ID = "ai.branespace.provider.openai.connection.account"
OPENAI_MODEL_ID = "gpt-5.5"
OLLAMA_PLUGIN_ID = "ai.branespace.provider.ollama"
OLLAMA_PROVIDER_ID = "ai.branespace.provider.ollama.local"
OLLAMA_EMBEDDING_PROVIDER_ID = "ai.branespace.provider.ollama.embedding"
OLLAMA_CONNECTION_TYPE_ID = "ai.branespace.provider.ollama.connection.runtime"
OLLAMA_MODEL_ID = "llama3.2:test"
OLLAMA_MODEL_DIGEST = "1" * 64
AGENT_RUN_PATH = "/api/v1/agent-runs"
OPENAI_SECRET = "cross-repository-openai-secret"
FAILURE_DETAIL = "sensitive production-provider failure marker"
OPENAI_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OPENAI_PROVIDER_REPOSITORY"
OLLAMA_PROVIDER_REPOSITORY_ENV = "BRANESPACE_OLLAMA_PROVIDER_REPOSITORY"
# Core retains seven handler snapshots per provider; every cloned transport
# global must be intercepted before the first invocation can be admitted.
EXPECTED_PATCHED_PROVIDER_TRANSPORTS = Counter(
    {
        "_run_openai_http_transport_process": 7,
        "_run_ollama_http_transport_process": 7,
    }
)


class ProductionProviderCompositionAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import_branespace_host()

    def test_real_agentic_openai_and_ollama_compose_without_fallback(self) -> None:
        from fastapi.testclient import TestClient

        from branespace.app.server.application.main import create_server_app
        from branespace.app.services.models.inference import (
            inspect_model_invocation_delegated_model_inference_links,
            invoke_model_inference_with_trace,
            read_model_invocation_terminal_event_after,
        )
        from branespace.data_layer.sqlite.database.manager import database_path

        cases = (
            ("openai", OPENAI_PROVIDER_ID, OPENAI_MODEL_ID),
            ("ollama", OLLAMA_PROVIDER_ID, OLLAMA_MODEL_ID),
        )
        router = ProductionProviderHTTPRouter()
        goals: list[str] = []
        expected_outputs: list[str] = []
        restart_cases: list[tuple[str, str, str]] = []
        openai_provider_repository = _required_external_provider_repository(
            OPENAI_PROVIDER_REPOSITORY_ENV,
            label="OpenAI provider",
        )
        ollama_provider_repository = _required_external_provider_repository(
            OLLAMA_PROVIDER_REPOSITORY_ENV,
            label="Ollama provider",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            with (
                patch.dict(os.environ, {"OPENAI_API_KEY": OPENAI_SECRET}),
                _patched_snapshot_provider_transports(router) as patched_transports,
            ):
                app_home, source_root, deployment = _prepare_production_deployment(
                    root,
                    openai_provider_repository=openai_provider_repository,
                    ollama_provider_repository=ollama_provider_repository,
                )
                storage = deployment["storage"]
                self.assertEqual(patched_transports, EXPECTED_PATCHED_PROVIDER_TRANSPORTS)
                for provider_name, provider_id, model_id in cases:
                    goal = f"transient production CLI goal for {provider_name}"
                    expected_output = _expected_output(provider_name, goal)
                    goals.append(goal)
                    expected_outputs.append(expected_output)
                    code, stdout, stderr = run_cli(
                        _agent_run_cli_args(
                            app_home,
                            source_root,
                            provider_id=provider_id,
                            model_id=model_id,
                            goal=goal,
                        )
                    )

                    self.assertEqual(code, 0, stdout + stderr)
                    self.assertEqual(stderr, "")
                    self.assertIn("Agent run: succeeded", stdout)
                    self.assertIn(expected_output, stdout)
                    restart_cases.append(
                        ("local.cli", provider_id, _output_value(stdout, "job_id"))
                    )

                with patch(
                    "branespace.app.server.application.main._generate_http_command_authority_secret",
                    return_value="production-composition-http-secret",
                ):
                    app = create_server_app(
                        app_home=app_home,
                        plugin_source_roots=(source_root,),
                    )

                with TestClient(app) as client:
                    for index, (provider_name, provider_id, model_id) in enumerate(cases):
                        goal = f"transient production HTTP goal for {provider_name}"
                        expected_output = _expected_output(provider_name, goal)
                        idempotency_key = f"production-composition-http-{index}"
                        goals.append(goal)
                        expected_outputs.append(expected_output)
                        request = _http_agent_run_body(
                            provider_id=provider_id,
                            model_id=model_id,
                            goal=goal,
                        )
                        headers = {
                            "Authorization": "Bearer production-composition-http-secret",
                            "Idempotency-Key": idempotency_key,
                        }
                        before = len(router.calls)
                        first = client.post(AGENT_RUN_PATH, headers=headers, json=request)
                        duplicate = client.post(AGENT_RUN_PATH, headers=headers, json=request)

                        self.assertEqual(first.status_code, 200, first.text)
                        self.assertEqual(first.json()["result_state"], "completed")
                        self.assertEqual(first.json()["invocation_state"], "succeeded")
                        self.assertEqual(
                            first.json()["response"]["output"][0]["text"],
                            expected_output,
                        )
                        self.assertEqual(duplicate.status_code, 200, duplicate.text)
                        self.assertEqual(
                            duplicate.json()["result_state"],
                            "duplicate_completed",
                        )
                        self.assertIsNone(duplicate.json()["response"])
                        expected_provider_calls = 4 if provider_id == OLLAMA_PROVIDER_ID else 1
                        self.assertEqual(
                            len(router.calls),
                            before + expected_provider_calls,
                        )
                        restart_cases.append(("local.http", provider_id, first.json()["job_id"]))

                for provider_name, provider_id, model_id in cases:
                    goal = f"transient composite model goal for {provider_name}"
                    expected_output = _expected_output(provider_name, goal)
                    goals.append(goal)
                    expected_outputs.append(expected_output)
                    traced = invoke_model_inference_with_trace(
                        storage_provider=storage,
                        home=app_home,
                        caller_plugin_id=MODEL_CALLER_PLUGIN_ID,
                        command_origin="local.cli",
                        payload=_model_request(model_id=model_id, goal=goal),
                        provider_id=COMPOSITE_PROVIDER_ID,
                        downstream_provider_id=provider_id,
                        plugin_source_roots=(source_root,),
                    )

                    self.assertEqual(
                        traced.invocation_result.invocation_state,
                        "succeeded",
                        (
                            traced.invocation_result.invocation_reason,
                            traced.invocation_result.provider_error_reason,
                            traced.trace_reason,
                        ),
                    )
                    response = traced.invocation_result.response_envelope
                    self.assertIsNotNone(response)
                    assert response is not None
                    self.assertEqual(response.data["output"][0]["text"], expected_output)
                    request = traced.invocation_result.request_envelope
                    self.assertIsNotNone(request)
                    assert request is not None
                    terminal = read_model_invocation_terminal_event_after(
                        storage_provider=storage,
                        invocation_id=request.invocation_id,
                        after_sequence=0,
                    )
                    self.assertIsNotNone(terminal)
                    assert terminal is not None
                    provenance = inspect_model_invocation_delegated_model_inference_links(
                        storage_provider=storage,
                        home=app_home,
                        model_invocation_event_id=terminal.event_id,
                    )
                    self.assertEqual(provenance.relation_count, 1)
                    relation = provenance.relations[0]
                    self.assertIsNone(relation.relation_error)
                    self.assertEqual(
                        relation.parent_model_invocation_event.selected_provider_id,
                        COMPOSITE_PROVIDER_ID,
                    )
                    self.assertEqual(
                        relation.child_trace_event.caller_plugin_id,
                        AGENTIC_PLUGIN_ID,
                    )
                    self.assertEqual(
                        relation.child_trace_event.selected_provider_id,
                        provider_id,
                    )
                    self.assertEqual(
                        relation.delegation_intent_event.downstream_provider_id,
                        provider_id,
                    )

                failure_goal = "transient exact OpenAI failure goal"
                goals.append(failure_goal)
                router.fail_provider_id = OPENAI_PROVIDER_ID
                before_failure = len(router.calls)
                code, stdout, stderr = run_cli(
                    _agent_run_cli_args(
                        app_home,
                        source_root,
                        provider_id=OPENAI_PROVIDER_ID,
                        model_id=OPENAI_MODEL_ID,
                        goal=failure_goal,
                    )
                )
                router.fail_provider_id = None

                self.assertEqual(code, 1, stdout + stderr)
                self.assertRegex(
                    stderr,
                    r"\Aprovider_invocation_failure invocation=[0-9a-f-]{36} "
                    r"phase=provider_result outcome=provider_failed code=transport_failed\n\Z",
                )
                self.assertNotIn(FAILURE_DETAIL, stderr)
                self.assertNotIn(OPENAI_SECRET, stderr)
                self.assertIn("Agent run: failed", stdout)
                self.assertIn("reason: bound_model_failed", stdout)
                self.assertNotIn(FAILURE_DETAIL, stdout)
                self.assertEqual(len(router.calls), before_failure + 1)
                self.assertEqual(router.calls[-1]["provider_id"], OPENAI_PROVIDER_ID)
                self.assertFalse(
                    any(
                        call["provider_id"] == OLLAMA_PROVIDER_ID
                        and call["input_text"] == failure_goal
                        for call in router.calls
                    )
                )

            restarted = [
                (
                    command_origin,
                    provider_id,
                    _run_direct_restart_probe(
                        app_home,
                        source_root,
                        job_id=job_id,
                    ),
                )
                for command_origin, provider_id, job_id in restart_cases
            ]
            durable_database = database_path(app_home).read_bytes()

        _assert_production_deployment(self, deployment)
        self.assertEqual(
            Counter(call["provider_id"] for call in router.calls),
            Counter({OPENAI_PROVIDER_ID: 4, OLLAMA_PROVIDER_ID: 12}),
        )
        self.assertTrue(router.responses)
        self.assertTrue(all(response.closed for response in router.responses))
        openai_calls = [call for call in router.calls if call["provider_id"] == OPENAI_PROVIDER_ID]
        ollama_calls = [call for call in router.calls if call["provider_id"] == OLLAMA_PROVIDER_ID]
        self.assertTrue(
            all(
                call["headers"]["authorization"] == f"Bearer {OPENAI_SECRET}"
                for call in openai_calls
            )
        )
        self.assertTrue(
            all(call["headers"]["openai-organization"] == "org_production" for call in openai_calls)
        )
        self.assertTrue(all("authorization" not in call["headers"] for call in ollama_calls))

        for command_origin, provider_id, facts in restarted:
            self.assertEqual(facts["inspection_state"], "completed")
            self.assertEqual(facts["inspection_errors"], [])
            self.assertEqual(facts["job_state"], "completed")
            self.assertEqual(facts["run_state"], "completed")
            self.assertEqual(facts["move_state"], "completed")
            self.assertEqual(facts["child_caller_plugin_id"], AGENTIC_PLUGIN_ID)
            self.assertEqual(facts["intent_model_provider_id"], provider_id)
            self.assertEqual(facts["child_provider_id"], provider_id)
            self.assertEqual(facts["child_command_origin"], command_origin)

        for forbidden in (*goals, *expected_outputs, OPENAI_SECRET, FAILURE_DETAIL):
            self.assertNotIn(forbidden.encode("utf-8"), durable_database)


def _prepare_production_deployment(
    root: Path,
    *,
    openai_provider_repository: Path,
    ollama_provider_repository: Path,
) -> tuple[Path, Path, dict[str, object]]:
    from branespace.app.runtime.plugins.sources import discover_source_plugins
    from branespace.app.runtime.storage.selection import (
        initialize_selected_core,
        select_core_storage,
    )
    from branespace.app.services.extensions.runtime.loading.runtime_loading import (
        load_plugin_runtime_providers,
    )
    from branespace.app.services.governance.connections import (
        create_connection,
        set_global_default_connection,
    )
    from branespace.app.services.models.inference import (
        grant_model_inference_authority,
    )
    from branespace.bootstrap.home.paths import ensure_home
    from branespace.kernel.domain.governance.commands import LOCAL_CLI_COMMAND_ORIGIN

    source_root = root / "plugins"
    _stage_real_agentic_plugin(source_root)
    tools_directory = source_root / "core.tools"
    tools_directory.mkdir()
    shutil.copy2(
        core_contract_catalog() / "core.tools/plugin.json", tools_directory / "plugin.json"
    )
    _stage_model_caller(source_root)
    _stage_external_provider(
        source_root,
        repository=openai_provider_repository,
        plugin_dirname="provider.openai",
        plugin_id=OPENAI_PLUGIN_ID,
    )
    _stage_external_provider(
        source_root,
        repository=ollama_provider_repository,
        plugin_dirname="provider.ollama",
        plugin_id=OLLAMA_PLUGIN_ID,
    )
    discovery = discover_source_plugins((source_root,))

    app_home = ensure_home(root / ".branespace")
    initialize_selected_core(app_home, engine="sqlite")
    storage = select_core_storage(app_home).conversation_storage()
    lifecycle_outputs = {
        plugin_id: _run_cli_lifecycle(app_home, source_root, plugin_id)
        for plugin_id in (
            OPENAI_PLUGIN_ID,
            OLLAMA_PLUGIN_ID,
            AGENTIC_PLUGIN_ID,
            MODEL_CALLER_PLUGIN_ID,
        )
    }
    openai_connection = create_connection(
        storage_provider=storage,
        home=app_home,
        plugin_source_roots=(source_root,),
        connection_type_id=OPENAI_CONNECTION_TYPE_ID,
        display_name="Production OpenAI fixture",
        settings={"organization_id": "org_production"},
        secret_refs={"api_key": "env:OPENAI_API_KEY"},
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    set_global_default_connection(
        storage_provider=storage,
        home=app_home,
        connection_type_id=OPENAI_CONNECTION_TYPE_ID,
        connection_id=openai_connection.connection_id,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    ollama_connection = create_connection(
        storage_provider=storage,
        home=app_home,
        plugin_source_roots=(source_root,),
        connection_type_id=OLLAMA_CONNECTION_TYPE_ID,
        display_name="Production Ollama fixture",
        settings={"base_url": "http://localhost:11434"},
        secret_refs={},
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )
    set_global_default_connection(
        storage_provider=storage,
        home=app_home,
        connection_type_id=OLLAMA_CONNECTION_TYPE_ID,
        connection_id=ollama_connection.connection_id,
        command_origin=LOCAL_CLI_COMMAND_ORIGIN,
    )

    runtime = load_plugin_runtime_providers(
        storage_provider=storage,
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    grants = []
    for provider_id, model_id in (
        (OPENAI_PROVIDER_ID, OPENAI_MODEL_ID),
        (OLLAMA_PROVIDER_ID, OLLAMA_MODEL_ID),
    ):
        grants.append(
            grant_model_inference_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=AGENTIC_PLUGIN_ID,
                provider_id=provider_id,
                model_id=model_id,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
        )
        grants.append(
            grant_model_inference_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=MODEL_CALLER_PLUGIN_ID,
                provider_id=COMPOSITE_PROVIDER_ID,
                model_id=model_id,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
        )
        grants.append(
            grant_model_inference_authority(
                storage_provider=storage,
                home=app_home,
                caller_plugin_id=MODEL_CALLER_PLUGIN_ID,
                provider_id=provider_id,
                model_id=model_id,
                command_origin=LOCAL_CLI_COMMAND_ORIGIN,
                plugin_source_roots=(source_root,),
            )
        )
    return (
        app_home,
        source_root,
        {
            "storage": storage,
            "discovery": discovery,
            "lifecycle_outputs": lifecycle_outputs,
            "runtime": runtime,
            "grants": grants,
        },
    )


def _required_external_provider_repository(environment_name: str, *, label: str) -> Path:
    configured = os.environ.get(environment_name)
    if configured is None or not configured or configured != configured.strip():
        raise AssertionError(f"{label} repository is not explicitly configured")
    candidate = Path(configured)
    if not candidate.is_absolute():
        raise AssertionError(f"{label} repository path is not absolute")
    try:
        status = candidate.lstat()
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise AssertionError(f"{label} repository is unavailable") from exc
    if candidate != resolved or not stat.S_ISDIR(status.st_mode):
        raise AssertionError(f"{label} repository path is not canonical")
    return resolved


def _stage_external_provider(
    source_root: Path,
    *,
    repository: Path,
    plugin_dirname: str,
    plugin_id: str,
) -> None:
    source_files = provider_runtime_files(repository, plugin_id=plugin_id)
    destination = source_root / plugin_dirname
    destination.mkdir()
    for relative in source_files:
        source = repository / relative
        try:
            status = source.lstat()
        except OSError as exc:
            raise AssertionError("required external provider source is unavailable") from exc
        if not stat.S_ISREG(status.st_mode) or status.st_nlink != 1:
            raise AssertionError("external provider source is not a regular single-link file")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)


def _stage_model_caller(source_root: Path) -> None:
    plugin_dir = source_root / "test.model_caller"
    plugin_dir.mkdir()
    manifest = {
        "id": MODEL_CALLER_PLUGIN_ID,
        "name": "Agentic Engine Model Caller Fixture",
        "version": "0.1.0",
        "type": "feature",
        "entrypoints": {},
        "capabilities": {
            "provides": [],
            "requires": ["model.infer"],
            "contract_requirements": [
                {
                    "name": "model.infer",
                    "accepts": [
                        {
                            "steward_plugin_id": "ai.branespace.core.models",
                            "contract_id": "model.infer.v1",
                            "contract_digest": (
                                "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391"
                            ),
                        }
                    ],
                }
            ],
        },
        "brane_types": [],
        "relation_types": [],
        "event_types": [],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {},
    }
    (plugin_dir / "plugin.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )


def _agent_run_cli_args(
    app_home: Path,
    source_root: Path,
    *,
    provider_id: str,
    model_id: str,
    goal: str,
) -> list[str]:
    return [
        "agent-runs",
        "invoke",
        "--home",
        str(app_home),
        "--plugin-source-root",
        str(source_root),
        "--agent-provider-id",
        AGENT_PROVIDER_ID,
        "--model-provider-id",
        provider_id,
        "--model-id",
        model_id,
        "--goal-text",
        goal,
    ]


def _http_agent_run_body(
    *,
    provider_id: str,
    model_id: str,
    goal: str,
) -> dict[str, object]:
    return {
        "agent_provider_id": AGENT_PROVIDER_ID,
        "model_provider_id": provider_id,
        "model_id": model_id,
        "request": {
            "schema_version": 1,
            "goal": [{"type": "text", "text": goal}],
            "metadata": {},
        },
    }


def _model_request(*, model_id: str, goal: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": goal}],
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def _expected_output(provider_name: str, input_text: str) -> str:
    return f"{provider_name} production adapter: {input_text}"


def _assert_production_deployment(
    testcase: unittest.TestCase,
    deployment: dict[str, object],
) -> None:
    discovery = deployment["discovery"]
    runtime = deployment["runtime"]
    lifecycle_outputs = deployment["lifecycle_outputs"]
    grants = deployment["grants"]
    expected_lifecycle_plugins = {
        AGENTIC_PLUGIN_ID,
        MODEL_CALLER_PLUGIN_ID,
        OPENAI_PLUGIN_ID,
        OLLAMA_PLUGIN_ID,
    }
    expected_discovered_plugins = {
        CORE_AGENT_RUNTIME_PLUGIN_ID,
        CORE_MODELS_PLUGIN_ID,
        "ai.branespace.core.tools",
        *expected_lifecycle_plugins,
    }

    testcase.assertEqual(discovery.errors, ())
    testcase.assertEqual(discovery.conflicts, ())
    testcase.assertEqual(
        {record.manifest.id for record in discovery.records},
        expected_discovered_plugins,
    )
    testcase.assertEqual(set(lifecycle_outputs), expected_lifecycle_plugins)
    testcase.assertEqual(
        {handler.provider_id for handler in runtime.provider_handlers},
        {
            AGENT_PROVIDER_ID,
            MEMORY_AWARE_AGENT_PROVIDER_ID,
            COMPOSITE_PROVIDER_ID,
            OPENAI_EMBEDDING_PROVIDER_ID,
            OPENAI_PROVIDER_ID,
            "ai.branespace.provider.openai.image_generation",
            "ai.branespace.provider.openai.web_search",
            OLLAMA_EMBEDDING_PROVIDER_ID,
            OLLAMA_PROVIDER_ID,
        },
    )
    testcase.assertTrue(all(handler.accepts_context for handler in runtime.provider_handlers))
    testcase.assertEqual(
        {(grant.caller_plugin_id, grant.provider_id, grant.model_id) for grant in grants},
        {
            (AGENTIC_PLUGIN_ID, OPENAI_PROVIDER_ID, OPENAI_MODEL_ID),
            (AGENTIC_PLUGIN_ID, OLLAMA_PROVIDER_ID, OLLAMA_MODEL_ID),
            (MODEL_CALLER_PLUGIN_ID, COMPOSITE_PROVIDER_ID, OPENAI_MODEL_ID),
            (MODEL_CALLER_PLUGIN_ID, COMPOSITE_PROVIDER_ID, OLLAMA_MODEL_ID),
            (MODEL_CALLER_PLUGIN_ID, OPENAI_PROVIDER_ID, OPENAI_MODEL_ID),
            (MODEL_CALLER_PLUGIN_ID, OLLAMA_PROVIDER_ID, OLLAMA_MODEL_ID),
        },
    )


class ProductionProviderHTTPRouter:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.responses: list[ProviderHTTPResponse] = []
        self.fail_provider_id: str | None = None

    def open(self, request, *, timeout: int):
        body = {} if request.data is None else json.loads(request.data.decode("utf-8"))
        headers = {key.lower(): value for key, value in request.header_items()}
        if request.full_url == "https://api.openai.com/v1/responses":
            provider_id = OPENAI_PROVIDER_ID
            provider_name = "openai"
            input_text = body["input"]
            response_payload = {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": _expected_output(provider_name, input_text),
                            }
                        ],
                    }
                ],
            }
        elif request.full_url == "http://localhost:11434/api/tags":
            if request.get_method() != "GET" or body:
                raise AssertionError("unexpected Ollama tags request")
            provider_id = OLLAMA_PROVIDER_ID
            input_text = None
            response_payload = {
                "models": [
                    {
                        "model": OLLAMA_MODEL_ID,
                        "name": OLLAMA_MODEL_ID,
                        "digest": OLLAMA_MODEL_DIGEST,
                    }
                ]
            }
        elif request.full_url == "http://localhost:11434/api/show":
            if request.get_method() != "POST" or body != {"model": OLLAMA_MODEL_ID}:
                raise AssertionError("unexpected Ollama show request")
            provider_id = OLLAMA_PROVIDER_ID
            input_text = None
            response_payload = {"capabilities": ["completion"]}
        elif request.full_url == "http://localhost:11434/api/generate":
            provider_id = OLLAMA_PROVIDER_ID
            provider_name = "ollama"
            input_text = body["prompt"]
            response_payload = {
                "model": OLLAMA_MODEL_ID,
                "response": _expected_output(provider_name, input_text),
                "done": True,
                "done_reason": "stop",
            }
        else:
            raise AssertionError(f"unexpected provider URL: {request.full_url}")

        self.calls.append(
            {
                "provider_id": provider_id,
                "input_text": input_text,
                "url": request.full_url,
                "timeout": timeout,
                "headers": headers,
                "body": body,
            }
        )
        if self.fail_provider_id == provider_id:
            raise urllib.error.URLError(FAILURE_DETAIL)
        response = ProviderHTTPResponse(response_payload)
        self.responses.append(response)
        return response


class ProviderHTTPResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        self.close()
        return False

    def close(self) -> None:
        self.closed = True

    def read(self, amount: int = -1) -> bytes:
        return self._body if amount < 0 else self._body[:amount]


@contextmanager
def _patched_snapshot_provider_transports(router: ProductionProviderHTTPRouter):
    """Replace only retained snapshot handlers' process transport boundary."""

    from branespace.app.services.extensions.runtime.loading import contribution_materialization

    original_retain = contribution_materialization.retained_handler_with_runtime_import_scope
    originals: list[tuple[dict[str, object], str, object, object]] = []
    patched_globals: set[tuple[int, str]] = set()
    patched_transports: Counter[str] = Counter()

    def retain(handler, *, module_name, manifest_path, runtime_artifact_snapshot):
        handler_globals = getattr(handler, "__globals__", None)
        if type(handler_globals) is dict:
            for transport_name, error_name in (
                (
                    "_run_openai_http_transport_process",
                    "OpenAIHttpTransportError",
                ),
                (
                    "_run_ollama_http_transport_process",
                    "OllamaHttpTransportError",
                ),
            ):
                identity = (id(handler_globals), transport_name)
                if identity in patched_globals or transport_name not in handler_globals:
                    continue
                error_type = handler_globals.get(error_name)
                if not isinstance(error_type, type) or not issubclass(error_type, RuntimeError):
                    raise AssertionError("provider transport error type is unavailable")

                def run(request, *, timeout, _error_type=error_type):
                    try:
                        with router.open(request, timeout=timeout) as response:
                            body = response.read()
                    except urllib.error.URLError:
                        raise _error_type("provider network failure") from None
                    if type(body) is not bytes:
                        raise _error_type("provider response body was invalid")
                    return body

                original = handler_globals[transport_name]
                handler_globals[transport_name] = run
                originals.append((handler_globals, transport_name, original, run))
                patched_globals.add(identity)
                patched_transports[transport_name] += 1
        return original_retain(
            handler,
            module_name=module_name,
            manifest_path=manifest_path,
            runtime_artifact_snapshot=runtime_artifact_snapshot,
        )

    try:
        with patch.object(
            contribution_materialization,
            "retained_handler_with_runtime_import_scope",
            retain,
        ):
            yield patched_transports
    finally:
        for handler_globals, transport_name, original, replacement in reversed(originals):
            if handler_globals.get(transport_name) is replacement:
                handler_globals[transport_name] = original


if __name__ == "__main__":
    unittest.main()
