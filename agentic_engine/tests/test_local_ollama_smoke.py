from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SMOKE_PATH = PROJECT_ROOT / "scripts" / "smoke_local_ollama.py"


def _load_smoke_module() -> ModuleType:
    module_name = "agentic_engine_local_ollama_smoke_test_module"
    spec = importlib.util.spec_from_file_location(module_name, SMOKE_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("local Ollama smoke script could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


smoke = _load_smoke_module()


class LocalOllamaSmokeScriptTests(unittest.TestCase):
    def test_stages_only_exact_production_source_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            expected: dict[str, bytes] = {}
            contracts = ("core.models", "core.agent_runtime", "core.tools", "core.context_assembly")
            for name in contracts:
                package = root / "core" / "plugins" / name
                package.mkdir(parents=True)
                manifest = json.dumps({"id": "ai.branespace." + name}).encode()
                (package / "plugin.json").write_bytes(manifest)
                (package / "catalog.json").write_text("unrelated")
                expected[f"{name}/plugin.json"] = manifest
            for name, plugin_id, artifacts in (
                ("provider.ollama", smoke.OLLAMA_PLUGIN_ID, ("provider.py", "transport/http.py")),
                ("context.compaction", smoke.COMPACTION_PLUGIN_ID, ("compaction/runtime.py",)),
            ):
                package = root / name
                package.mkdir()
                manifest = json.dumps({"id": plugin_id, "runtime_artifacts": artifacts}).encode()
                (package / "plugin.json").write_bytes(manifest)
                (package / "not-declared.py").write_text("unrelated")
                expected[f"{name}/plugin.json"] = manifest
                for relative in artifacts:
                    member = package / relative
                    member.parent.mkdir(parents=True, exist_ok=True)
                    member.write_bytes(relative.encode())
                    expected[f"{name}/{relative}"] = member.read_bytes()
            manifest = json.loads((PROJECT_ROOT / "plugin.json").read_bytes())
            for relative in ("plugin.json", *manifest["runtime_artifacts"]):
                expected[f"agentic_engine/{relative}"] = (PROJECT_ROOT / relative).read_bytes()
            config = smoke.SmokeConfig(
                core_repo=root / "core",
                ollama_provider_repo=root / "provider.ollama",
                compaction_provider_repo=root / "context.compaction",
                branespace_python=Path(sys.executable),
                model_id="fixture:model",
                ollama_base_url="http://127.0.0.1:11434",
                workspace=root / "workspace",
            )

            smoke._stage_catalog(config)

            actual = {
                path.relative_to(config.catalog_root).as_posix(): path.read_bytes()
                for path in config.catalog_root.rglob("*")
                if path.is_file()
            }
            self.assertEqual(actual, expected)
            declared = config.ollama_provider_repo / "transport" / "http.py"
            declared.unlink()
            declared.symlink_to(config.ollama_provider_repo / "provider.py")
            with self.assertRaisesRegex(smoke.SmokeFailure, "declared runtime"):
                smoke._stage_catalog(replace(config, workspace=root / "invalid"))

    def test_accepts_only_unambiguous_loopback_ollama_roots(self) -> None:
        accepted = {
            "http://127.0.0.1:11434": "http://127.0.0.1:11434",
            "http://localhost:11434/": "http://localhost:11434",
            "http://[::1]:11434": "http://[::1]:11434",
        }
        for value, expected in accepted.items():
            with self.subTest(value=value):
                self.assertEqual(smoke._require_loopback_ollama_root(value), expected)

        rejected = (
            "https://127.0.0.1:11434",
            "http://192.168.1.2:11434",
            "http://example.com:11434",
            "http://user@127.0.0.1:11434",
            "http://127.0.0.1:11434/api",
            "http://127.0.0.1:11434?next=remote",
            " http://127.0.0.1:11434",
        )
        for value in rejected:
            with self.subTest(value=value), self.assertRaises(smoke.SmokeFailure):
                smoke._require_loopback_ollama_root(value)

    def test_source_repository_requires_a_canonical_absolute_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repository = Path(tmpdir).resolve()
            self.assertEqual(
                smoke._required_source_repository(repository, label="fixture"),
                repository,
            )
            with self.assertRaises(smoke.SmokeFailure):
                smoke._required_source_repository(Path("relative"), label="fixture")
            compactor = repository / "context.compaction"
            compactor.mkdir()
            standalone = smoke.sources.ProjectSource(repository, repository)
            shared = smoke.sources.ProjectSource(repository / "agentic_engine", repository)
            with patch.dict(os.environ, {}, clear=True):
                with patch.object(smoke.sources, "project_source", return_value=standalone):
                    with self.assertRaisesRegex(smoke.SmokeFailure, "standalone"):
                        smoke._compaction_source(None)
                    self.assertEqual(smoke._compaction_source(compactor), compactor)
                with patch.object(smoke.sources, "project_source", return_value=shared):
                    self.assertEqual(smoke._compaction_source(None), compactor)

            pin = "a" * 40
            config = smoke.SmokeConfig(
                repository,
                compactor,
                Path(sys.executable),
                "model",
                "http://127.0.0.1",
                repository,
                core_commit=pin,
            )
            with patch.object(
                smoke,
                "_run_process",
                side_effect=(
                    smoke.CliResult(0, pin, ""),
                    smoke.CliResult(0, "", ""),
                    smoke.CliResult(0, "", ""),
                ),
            ):
                smoke._preflight_core(config)
            with self.assertRaisesRegex(smoke.SmokeFailure, "40-hex"):
                smoke._preflight_core(replace(config, core_commit="main"))
            with (
                patch.object(
                    smoke,
                    "_run_process",
                    side_effect=(
                        smoke.CliResult(0, "b" * 40, ""),
                        smoke.CliResult(0, "", ""),
                    ),
                ),
                self.assertRaisesRegex(smoke.SmokeFailure, "selected exact commit"),
            ):
                smoke._preflight_core(config)

    def test_subprocess_environment_excludes_credentials_and_routing(self) -> None:
        parent = {
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "OPENAI_API_KEY": "exported-secret",
            "GIT_DIR": "/redirected/repository",
            "GIT_WORK_TREE": "/redirected/worktree",
            "PYTHONPATH": "/injected/python",
            "PYTHONHOME": "/injected/home",
        }
        with patch.dict(os.environ, parent, clear=True):
            child = smoke._subprocess_env()

        self.assertEqual(child["PATH"], parent["PATH"])
        self.assertEqual(child["LANG"], parent["LANG"])
        self.assertEqual(child["PYTHONUNBUFFERED"], "1")
        self.assertEqual(child["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertEqual(child["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(child["GIT_CONFIG_GLOBAL"], os.devnull)
        for forbidden in (
            "OPENAI_API_KEY",
            "GIT_DIR",
            "GIT_WORK_TREE",
            "PYTHONPATH",
            "PYTHONHOME",
        ):
            self.assertNotIn(forbidden, child)

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve()
            executable = root / "interpreter"
            executable.write_text("test executable")
            executable.chmod(0o700)
            launcher = root / ".venv" / "bin" / "python"
            launcher.parent.mkdir(parents=True)
            launcher.symlink_to(executable)
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(smoke._default_branespace_python(root), launcher)
            for selected in (executable, launcher):
                with patch.dict(os.environ, BRANESPACE_PYTHON=str(selected)):
                    self.assertEqual(smoke._default_branespace_python(root), selected)
            non_executable = root / "plain-file"
            non_executable.touch(mode=0o600)
            for invalid in (
                "relative/python",
                str(non_executable),
                str(root),
                str(root / "missing"),
            ):
                with (
                    self.subTest(invalid=invalid),
                    patch.dict(os.environ, BRANESPACE_PYTHON=invalid),
                    self.assertRaises(smoke.SmokeFailure),
                ):
                    smoke._default_branespace_python(root)

    def test_server_capture_redacts_handoff_code(self) -> None:
        handoff_code = "one-time-secret-code"
        launch = (
            "Trusted Web Shell launch URL: "
            "http://127.0.0.1:8776/#branespace_handoff="
            f"{handoff_code}\n"
        )

        class FakeProcess:
            stdout = iter(("server starting\n", launch, "server ready\n"))

        capture = smoke._ServerCapture(FakeProcess())
        self.assertEqual(capture.wait_for_handoff(timeout=1), handoff_code)
        capture.join()
        public = "\n".join(capture.public_lines)
        self.assertIn("[handoff redacted]", public)
        self.assertNotIn(handoff_code, public)

    def test_cli_output_parsers_distinguish_content_and_none(self) -> None:
        completed = "job_id: job-1\noutput_text:\nunique output\n"
        failed = "job_id: job-2\noutput_text: none\n"

        self.assertEqual(smoke._output_value(completed, "job_id"), "job-1")
        self.assertEqual(smoke._output_text(completed), "unique output")
        self.assertIsNone(smoke._output_text(failed))
        with self.assertRaises(smoke.SmokeFailure):
            smoke._output_value("", "job_id")

    def test_missing_model_diagnostic_scan_does_not_reject_uuid_digits(self) -> None:
        job_id = "00000000-0000-4000-8404-000000000000"
        clean = smoke.CliResult(
            1,
            _agent_failure_stdout(job_id, home="/tmp/foo404/home"),
            "",
        )

        self.assertEqual(
            smoke._assert_cli_agent_failed(
                clean,
                home=Path("/tmp/foo404/home"),
                model_id="fixture:missing",
            ),
            job_id,
        )

        leaked_diagnostics = (
            "HTTPError: 404",
            "provider returned status code: 404",
            "model not found (404)",
            'provider={"status":404}',
            "404, message=Not Found",
        )
        for diagnostic in leaked_diagnostics:
            with (
                self.subTest(diagnostic=diagnostic),
                self.assertRaisesRegex(smoke.SmokeFailure, "provider diagnostics"),
            ):
                smoke._assert_cli_agent_failed(
                    smoke.CliResult(
                        1,
                        clean.stdout + f"\n{diagnostic}",
                        "",
                    ),
                    home=Path("/tmp/foo404/home"),
                    model_id="fixture:missing",
                )

        with self.assertRaisesRegex(smoke.SmokeFailure, "provider diagnostics"):
            smoke._assert_cli_agent_failed(
                smoke.CliResult(1, clean.stdout, "HTTPError: 404"),
                home=Path("/tmp/foo404/home"),
                model_id="fixture:missing",
            )

        leaked_value = clean.stdout.replace(
            "selected_model_id: fixture:missing",
            "selected_model_id: HTTPError: 404",
        )
        with self.assertRaisesRegex(smoke.SmokeFailure, "provider diagnostics"):
            smoke._assert_cli_agent_failed(
                smoke.CliResult(1, leaked_value, ""),
                home=Path("/tmp/foo404/home"),
                model_id="fixture:missing",
            )

    def test_job_inspection_requires_the_requested_identity(self) -> None:
        config = smoke.SmokeConfig(
            core_repo=Path("/unused/core"),
            ollama_provider_repo=Path("/unused/provider.ollama"),
            branespace_python=Path(sys.executable),
            model_id="fixture:model",
            ollama_base_url="http://127.0.0.1:11434",
            workspace=Path("/unused/workspace"),
        )
        result = smoke.CliResult(
            0,
            _inspection_stdout("completed", "different-job"),
            "",
        )
        with (
            patch.object(smoke, "_run_cli", return_value=result),
            self.assertRaisesRegex(smoke.SmokeFailure, "wrong Job identity"),
        ):
            smoke._inspect_agent_job(config, "requested-job", expected_state="completed")

    def test_http_success_requires_correlated_lifecycle_identities(self) -> None:
        body = _http_success_body("HTTP_AGENT_MARKER")
        response = body["response"]
        assert isinstance(response, dict)
        response["job_id"] = "different-job"

        with self.assertRaisesRegex(smoke.SmokeFailure, "lifecycle identity"):
            smoke._assert_http_agent_success(
                smoke.HttpResult(200, body),
                model_id="fixture:model",
                marker="HTTP_AGENT_MARKER",
            )

    def test_content_scan_checks_every_durable_file(self) -> None:
        marker = "transient-content-marker"
        with tempfile.TemporaryDirectory() as tmpdir:
            home = Path(tmpdir)
            nested = home / "data"
            nested.mkdir()
            durable = nested / "durable.bin"
            durable.write_bytes(b"metadata only")
            smoke._assert_content_absent(home, (marker,))

            durable.write_bytes(f"prefix {marker} suffix".encode())
            with self.assertRaises(smoke.SmokeFailure):
                smoke._assert_content_absent(home, (marker,))

            durable.write_bytes(b"metadata only")
            symlink = nested / "durable-link"
            symlink.symlink_to("durable.bin")
            with self.assertRaisesRegex(smoke.SmokeFailure, "unexpected symlink"):
                smoke._assert_content_absent(home, (marker,))

    def test_isolated_workspace_is_removed_unless_explicitly_kept(self) -> None:
        with smoke._isolated_workspace(keep=False) as workspace:
            removed = workspace
            (workspace / "sentinel").write_text("temporary", encoding="utf-8")
            read_only = workspace / "runtime_artifact"
            read_only.mkdir()
            (read_only / "runtime.py").write_text("temporary", encoding="utf-8")
            read_only.chmod(0o500)
        self.assertFalse(removed.exists())

        with (
            patch.object(smoke.shutil, "rmtree", side_effect=OSError),
            self.assertRaisesRegex(
                smoke.SmokeFailure,
                "temporary smoke workspace could not be removed",
            ),
            smoke._isolated_workspace(keep=False) as workspace,
        ):
            failed_cleanup = workspace
        shutil.rmtree(failed_cleanup)

        output = io.StringIO()
        with redirect_stdout(output), smoke._isolated_workspace(keep=True) as workspace:
            kept = workspace
            (workspace / "sentinel").write_text("temporary", encoding="utf-8")
        try:
            self.assertTrue(kept.is_dir())
            self.assertIn(str(kept), output.getvalue())
        finally:
            shutil.rmtree(kept)

    def test_controller_covers_the_complete_matrix_without_printing_secrets(
        self,
    ) -> None:
        markers = smoke.SmokeMarkers(
            direct_model_goal="direct model goal content",
            direct_model_marker="DIRECT_MODEL_MARKER",
            denied_agent_goal="denied agent goal content",
            cli_agent_goal="CLI agent goal content",
            cli_agent_marker="CLI_AGENT_MARKER",
            http_agent_goal="HTTP agent goal content",
            http_agent_marker="HTTP_AGENT_MARKER",
            missing_model_goal="missing model goal content",
            missing_model_id="missing:model",
            unauthorized_idempotency_key="unauthorized-metadata-key",
            agent_idempotency_key="agent-metadata-key",
        )
        authority_token = "memory-only-authority-token"
        handoff_code = "memory-only-handoff-code"
        counts = iter(
            (
                smoke.RuntimeCounts(0, 0, 0, 0),
                smoke.RuntimeCounts(0, 0, 0, 0),
                smoke.RuntimeCounts(1, 1, 1, 0),
                smoke.RuntimeCounts(1, 1, 1, 0),
                smoke.RuntimeCounts(2, 2, 2, 1),
                smoke.RuntimeCounts(3, 3, 3, 1),
            )
        )
        cli_calls: list[tuple[str, tuple[str, ...], tuple[int, ...]]] = []

        def fake_cli(
            config: object,
            label: str,
            args: list[str],
            *,
            expected_returncodes: tuple[int, ...] = (0,),
        ) -> object:
            del config
            cli_calls.append((label, tuple(args), expected_returncodes))
            if label == "pre-grant agent denial":
                return smoke.CliResult(
                    1,
                    _denied_agent_stdout(),
                    "",
                )
            if label == "direct model inference":
                return smoke.CliResult(
                    0,
                    _model_success_stdout(markers.direct_model_marker),
                    "",
                )
            if label == "CLI agent success":
                return smoke.CliResult(
                    0,
                    _agent_success_stdout("cli-job", markers.cli_agent_marker),
                    "",
                )
            if label == "missing-model agent failure":
                return smoke.CliResult(
                    1,
                    _agent_failure_stdout(
                        "20000000-0000-4000-8000-000000000002",
                        home=args[args.index("--home") + 1],
                        model_id=args[args.index("--model-id") + 1],
                    ),
                    "",
                )
            if label == "fresh inspection for completed agent Job":
                return smoke.CliResult(
                    0,
                    _inspection_stdout("completed", args[-1]),
                    "",
                )
            if label == "fresh inspection for failed agent Job":
                return smoke.CliResult(0, _inspection_stdout("failed", args[-1]), "")
            return smoke.CliResult(0, "", "")

        @contextmanager
        def fake_server(config: object):
            del config
            yield smoke.HttpSession(
                base_url="http://127.0.0.1:8776",
                authority_token=authority_token,
                handoff_code=handoff_code,
            )

        first_http_body = _http_success_body(markers.http_agent_marker)
        http_results = iter(
            (
                smoke.HttpResult(401, {"detail": "rejected"}),
                smoke.HttpResult(200, first_http_body),
                smoke.HttpResult(
                    200,
                    {
                        "result_state": "duplicate_completed",
                        "agent_run_invocation_id": "http-invocation",
                        "response": None,
                        "invocation_state": None,
                    },
                ),
            )
        )
        http_calls: list[dict[str, object]] = []

        def fake_http(
            method: str,
            url: str,
            *,
            body: dict[str, object] | None = None,
            headers: dict[str, str] | None = None,
            timeout: int,
        ) -> object:
            http_calls.append(
                {
                    "method": method,
                    "url": url,
                    "body": body,
                    "headers": headers,
                    "timeout": timeout,
                }
            )
            return next(http_results)

        content_scan: list[tuple[str, ...]] = []

        with tempfile.TemporaryDirectory() as tmpdir:
            config = smoke.SmokeConfig(
                core_repo=Path(tmpdir),
                ollama_provider_repo=Path(tmpdir) / "provider.ollama",
                branespace_python=Path(sys.executable),
                model_id="fixture:model",
                ollama_base_url="http://127.0.0.1:11434",
                workspace=Path(tmpdir) / "workspace",
            )
            transcript = io.StringIO()
            with (
                patch.object(smoke, "_preflight_core"),
                patch.object(
                    smoke,
                    "_ollama_models",
                    return_value=frozenset({config.model_id}),
                ),
                patch.object(smoke, "_stage_catalog"),
                patch.object(smoke.SmokeMarkers, "create", return_value=markers),
                patch.object(smoke, "_run_cli", side_effect=fake_cli),
                patch.object(smoke, "_runtime_counts", side_effect=lambda home: next(counts)),
                patch.object(smoke, "_running_http_server", fake_server),
                patch.object(smoke, "_http_json", side_effect=fake_http),
                patch.object(smoke, "_assert_sqlite_integrity"),
                patch.object(
                    smoke,
                    "_assert_content_absent",
                    side_effect=lambda home, values: content_scan.append(tuple(values)),
                ),
                redirect_stdout(transcript),
            ):
                outcome = smoke.run_smoke(config)

        self.assertEqual(outcome.cli_job_id, "cli-job")
        self.assertEqual(outcome.http_job_id, "http-job")
        self.assertEqual(
            outcome.failed_job_id,
            "20000000-0000-4000-8000-000000000002",
        )
        self.assertEqual(outcome.runtime_counts, smoke.RuntimeCounts(3, 3, 3, 1))
        self.assertEqual(len(content_scan), 1)
        self.assertIn(authority_token, content_scan[0])
        self.assertIn(handoff_code, content_scan[0])
        self.assertNotIn(authority_token, transcript.getvalue())
        self.assertNotIn(handoff_code, transcript.getvalue())
        flattened_args = "\n".join(value for _, args, _ in cli_calls for value in args)
        self.assertNotIn(authority_token, flattened_args)
        self.assertNotIn(handoff_code, flattened_args)
        labels = [label for label, _, _ in cli_calls]
        self.assertEqual(
            [args[2] for _, args, _ in cli_calls if args[:2] == ("plugins", "activate")],
            [smoke.OLLAMA_PLUGIN_ID, smoke.COMPACTION_PLUGIN_ID, smoke.AGENTIC_PLUGIN_ID],
        )
        self.assertIn("pre-grant agent denial", labels)
        self.assertIn("direct model inference", labels)
        self.assertIn("CLI agent success", labels)
        self.assertIn("missing-model agent failure", labels)
        self.assertEqual(labels.count("fresh inspection for completed agent Job"), 2)
        self.assertEqual(labels.count("fresh inspection for failed agent Job"), 1)

        returncodes = [(label, expected) for label, _, expected in cli_calls]
        self.assertIn(("pre-grant agent denial", (1,)), returncodes)
        self.assertIn(("CLI agent success", (0,)), returncodes)
        self.assertIn(("missing-model agent failure", (1,)), returncodes)

        def option(args: tuple[str, ...], name: str) -> str:
            return args[args.index(name) + 1]

        grant_args = [
            args
            for _, args, _ in cli_calls
            if args[:3] == ("model-inference", "authority", "grant")
        ]
        self.assertEqual(
            [
                (option(args, "--caller-plugin-id"), option(args, "--model-id"))
                for args in grant_args
            ],
            [
                (smoke.AGENTIC_PLUGIN_ID, config.model_id),
                (smoke.AGENTIC_PLUGIN_ID, markers.missing_model_id),
            ],
        )
        revoke_args = [
            args
            for _, args, _ in cli_calls
            if args[:3] == ("model-inference", "authority", "revoke")
        ]
        self.assertEqual(len(revoke_args), 1)
        self.assertEqual(
            (
                option(revoke_args[0], "--caller-plugin-id"),
                option(revoke_args[0], "--model-id"),
            ),
            (smoke.AGENTIC_PLUGIN_ID, markers.missing_model_id),
        )

        self.assertEqual(len(http_calls), 3)
        expected_url = "http://127.0.0.1:8776/api/v1/agent-runs"
        expected_body = smoke._http_agent_request(
            model_id=config.model_id,
            goal=markers.http_agent_goal,
        )
        for call in http_calls:
            self.assertEqual(call["method"], "POST")
            self.assertEqual(call["url"], expected_url)
            self.assertEqual(call["body"], expected_body)
            self.assertEqual(call["timeout"], smoke.HTTP_TIMEOUT_SECONDS)
        self.assertEqual(
            http_calls[0]["headers"],
            {"Idempotency-Key": markers.unauthorized_idempotency_key},
        )
        expected_headers = {
            "Authorization": f"Bearer {authority_token}",
            "Idempotency-Key": markers.agent_idempotency_key,
        }
        self.assertEqual(http_calls[1]["headers"], expected_headers)
        self.assertEqual(http_calls[2]["headers"], expected_headers)


def _denied_agent_stdout() -> str:
    return "\n".join(
        (
            "Agent run: admission_denied",
            "agent_run_invocation_id: none",
            "job_id: none",
            "run_id: none",
            "move_id: none",
            "child_model_invocation_id: none",
            "output_text: none",
        )
    )


def _model_success_stdout(marker: str) -> str:
    return "\n".join(
        (
            "Model inference: succeeded",
            f"selected_provider_id: {smoke.OLLAMA_PROVIDER_ID}",
            "selected_model_id: fixture:model",
            "output_text:",
            marker,
        )
    )


def _agent_success_stdout(job_id: str, marker: str) -> str:
    return "\n".join(
        (
            "Agent run: succeeded",
            "initiator_kind: local_operator",
            "initiator_id: local.node.operator",
            "selected_model_id: fixture:model",
            f"job_id: {job_id}",
            f"run_id: {job_id}-run",
            f"move_id: {job_id}-move",
            f"child_model_invocation_id: {job_id}-child",
            "output_text:",
            marker,
        )
    )


def _agent_failure_stdout(
    job_id: str,
    *,
    home: str = "/tmp/smoke",
    model_id: str = "fixture:missing",
) -> str:
    return "\n".join(
        (
            f"Branespace home: {home}",
            "Agent run: failed",
            "reason: bound_model_failed",
            "command_name: kernel.agent_runs.invoke",
            "command_origin: local.cli",
            "initiator_kind: local_operator",
            "initiator_id: local.node.operator",
            "caller_plugin_id: none",
            f"requested_agent_provider_id: {smoke.AGENT_PROVIDER_ID}",
            f"requested_model_provider_id: {smoke.OLLAMA_PROVIDER_ID}",
            f"selected_model_id: {model_id}",
            "agent_run_invocation_id: 10000000-0000-4000-8000-000000000001",
            f"job_id: {job_id}",
            "run_id: 30000000-0000-4000-8000-000000000003",
            "move_id: 40000000-0000-4000-8000-000000000004",
            "child_model_invocation_id: 50000000-0000-4000-8000-000000000005",
            "trace_event_id: 60000000-0000-4000-8000-000000000006",
            "trace_event_sequence: 1",
            "output_text: none",
        )
    )


def _http_success_body(marker: str) -> dict[str, object]:
    return {
        "result_state": "completed",
        "invocation_state": "succeeded",
        "command_origin": "local.http",
        "initiator_kind": "local_operator",
        "initiator_id": "local.node.operator",
        "requested_agent_provider_id": smoke.AGENT_PROVIDER_ID,
        "requested_model_provider_id": smoke.OLLAMA_PROVIDER_ID,
        "selected_model_id": "fixture:model",
        "agent_run_invocation_id": "http-invocation",
        "job_id": "http-job",
        "run_id": "http-run",
        "move_id": "http-move",
        "child_model_invocation_id": "http-child",
        "response": {
            "schema_version": 1,
            "job_id": "http-job",
            "run_id": "http-run",
            "move_id": "http-move",
            "output": [{"type": "text", "text": marker}],
        },
    }


def _inspection_stdout(state: str, job_id: str) -> str:
    return "\n".join(
        (
            f"Agent run inspection: {state}",
            f"job_id: {job_id}",
            f"job_state: {state}",
            f"run_state: {state}",
            f"move_state: {state}",
            "validation_error_count: 0",
        )
    )


if __name__ == "__main__":
    unittest.main()
