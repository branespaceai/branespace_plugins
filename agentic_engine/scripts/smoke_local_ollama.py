#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import signal
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import deque
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Isolated Python omits the script directory. Use the verifier's own source checks.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_sources as sources  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = PROJECT_ROOT / "acceptance" / "adr123-core-baseline.json"

CORE_CONTRACTS = ("core.models", "core.agent_runtime", "core.tools", "core.context_assembly")
COMPACTION_PLUGIN_ID = "ai.branespace.context.compaction"
OLLAMA_PLUGIN_ID = "ai.branespace.provider.ollama"
OLLAMA_PROVIDER_ID = "ai.branespace.provider.ollama.local"
OLLAMA_CONNECTION_TYPE_ID = "ai.branespace.provider.ollama.connection.runtime"
AGENTIC_PLUGIN_ID = "ai.branespace.core.agentic_engine"
AGENT_PROVIDER_ID = "ai.branespace.core.agentic_engine.agent_run"
AGENT_EXECUTION_PROFILE = "agent.run.single_move.model_only.v1"

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
COMMAND_TIMEOUT_SECONDS = 180
SERVER_START_TIMEOUT_SECONDS = 30
SERVER_STOP_TIMEOUT_SECONDS = 10
HTTP_TIMEOUT_SECONDS = 120
SERVER_LOG_LIMIT = 128
FAILED_AGENT_OUTPUT_LABELS = (
    "Branespace home",
    "Agent run",
    "reason",
    "command_name",
    "command_origin",
    "initiator_kind",
    "initiator_id",
    "caller_plugin_id",
    "requested_agent_provider_id",
    "requested_model_provider_id",
    "selected_model_id",
    "agent_run_invocation_id",
    "job_id",
    "run_id",
    "move_id",
    "child_model_invocation_id",
    "trace_event_id",
    "trace_event_sequence",
    "output_text",
)


class SmokeFailure(RuntimeError):
    """A bounded, content-free local smoke failure."""


@dataclass(frozen=True)
class SmokeConfig:
    core_repo: Path
    ollama_provider_repo: Path
    branespace_python: Path
    model_id: str
    ollama_base_url: str
    workspace: Path
    compaction_provider_repo: Path | None = None
    core_commit: str | None = None

    @property
    def catalog_root(self) -> Path:
        return self.workspace / "plugins"

    @property
    def home(self) -> Path:
        return self.workspace / "home"


@dataclass(frozen=True)
class SmokeMarkers:
    direct_model_goal: str
    direct_model_marker: str
    denied_agent_goal: str
    cli_agent_goal: str
    cli_agent_marker: str
    http_agent_goal: str
    http_agent_marker: str
    missing_model_goal: str
    missing_model_id: str
    unauthorized_idempotency_key: str
    agent_idempotency_key: str

    @classmethod
    def create(cls) -> SmokeMarkers:
        content_nonce = uuid.uuid4().hex
        metadata_nonce = uuid.uuid4().hex
        direct_model_marker = f"BRANESPACE_MODEL_{content_nonce}"
        cli_agent_marker = f"BRANESPACE_AGENT_CLI_{content_nonce}"
        http_agent_marker = f"BRANESPACE_AGENT_HTTP_{content_nonce}"
        return cls(
            direct_model_goal=_marker_goal(direct_model_marker),
            direct_model_marker=direct_model_marker,
            denied_agent_goal=(
                f"Transient denied agent content {content_nonce}; do not persist this text."
            ),
            cli_agent_goal=_marker_goal(cli_agent_marker),
            cli_agent_marker=cli_agent_marker,
            http_agent_goal=_marker_goal(http_agent_marker),
            http_agent_marker=http_agent_marker,
            missing_model_goal=(
                f"Transient missing-model content {content_nonce}; do not persist this text."
            ),
            missing_model_id=f"branespace-smoke-missing-{metadata_nonce}:latest",
            unauthorized_idempotency_key=(f"branespace-smoke-unauthorized-{metadata_nonce}"),
            agent_idempotency_key=f"branespace-smoke-agent-{metadata_nonce}",
        )


@dataclass(frozen=True)
class CliResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class HttpResult:
    status: int
    body: object


@dataclass(frozen=True)
class HttpSession:
    base_url: str
    authority_token: str = field(repr=False)
    handoff_code: str = field(repr=False)


@dataclass(frozen=True)
class RuntimeCounts:
    jobs: int
    runs: int
    moves: int
    idempotency_records: int


@dataclass(frozen=True)
class SmokeOutcome:
    cli_job_id: str
    http_job_id: str
    failed_job_id: str
    runtime_counts: RuntimeCounts


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


class _ServerCapture:
    def __init__(self, process: subprocess.Popen[str]) -> None:
        self._process = process
        self._handoff_codes: queue.Queue[str | None] = queue.Queue()
        self._public_lines: deque[str] = deque(maxlen=SERVER_LOG_LIMIT)
        self._thread = threading.Thread(target=self._drain, daemon=True)
        self._thread.start()

    @property
    def public_lines(self) -> tuple[str, ...]:
        return tuple(self._public_lines)

    def wait_for_handoff(self, *, timeout: int) -> str:
        try:
            value = self._handoff_codes.get(timeout=timeout)
        except queue.Empty as exc:
            raise SmokeFailure("HTTP server did not publish a handoff in time.") from exc
        if value is None:
            raise SmokeFailure("HTTP server exited before publishing a handoff.")
        return value

    def join(self) -> None:
        self._thread.join(timeout=1)

    def _drain(self) -> None:
        assert self._process.stdout is not None
        published = False
        for raw_line in self._process.stdout:
            line = raw_line.rstrip("\r\n")
            if line.startswith("Trusted Web Shell launch URL: "):
                try:
                    handoff_code = _handoff_code_from_launch_line(line)
                except SmokeFailure:
                    self._public_lines.append(
                        "Trusted Web Shell launch URL: [invalid handoff redacted]"
                    )
                else:
                    self._public_lines.append("Trusted Web Shell launch URL: [handoff redacted]")
                    self._handoff_codes.put(handoff_code)
                    published = True
                continue
            self._public_lines.append(line)
        if not published:
            self._handoff_codes.put(None)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _argument_parser()
    args = parser.parse_args(argv)
    try:
        core_repo = _default_core_repo()
        ollama_provider_repo = _required_source_repository(
            args.ollama_provider_repository,
            label="Ollama provider",
        )
        compaction_provider_repo = _compaction_source(args.compaction_provider_repository)
        branespace_python = _default_branespace_python(core_repo)
        ollama_base_url = _require_loopback_ollama_root(args.ollama_base_url)
        with _isolated_workspace(keep=args.keep_workspace) as workspace:
            config = SmokeConfig(
                core_repo=core_repo,
                ollama_provider_repo=ollama_provider_repo,
                branespace_python=branespace_python,
                model_id=_require_unpadded("model", args.model),
                ollama_base_url=ollama_base_url,
                workspace=workspace,
                compaction_provider_repo=compaction_provider_repo,
                core_commit=args.core_commit,
            )
            outcome = run_smoke(config)
        print("Local Ollama agent smoke: PASS")
        print(f"execution_profile: {AGENT_EXECUTION_PROFILE}")
        print(f"model_id: {config.model_id}")
        print(f"cli_job_id: {outcome.cli_job_id}")
        print(f"http_job_id: {outcome.http_job_id}")
        print(f"failed_job_id: {outcome.failed_job_id}")
        print(
            "durable_counts: "
            f"jobs={outcome.runtime_counts.jobs}, "
            f"runs={outcome.runtime_counts.runs}, "
            f"moves={outcome.runtime_counts.moves}"
        )
        print("durable_content_scan: pass")
        print("sqlite_integrity: pass")
        return 0
    except KeyboardInterrupt:
        print("Local Ollama agent smoke interrupted.", file=sys.stderr)
        return 130
    except SmokeFailure as exc:
        print(f"Local Ollama agent smoke failed: {exc}", file=sys.stderr)
        return 1


def run_smoke(config: SmokeConfig) -> SmokeOutcome:
    print("[1/8] Checking exact Core baseline and local Ollama model...")
    _preflight_core(config)
    available_models = _ollama_models(config.ollama_base_url)
    if config.model_id not in available_models:
        raise SmokeFailure("The requested model is not present in local Ollama.")

    markers = SmokeMarkers.create()
    if markers.missing_model_id in available_models:
        raise SmokeFailure("The generated missing-model identity unexpectedly exists.")

    print("[2/8] Staging the exact production source catalog...")
    _stage_catalog(config)
    _run_cli(config, "home initialization", ["init", "--home", str(config.home)])
    _activate_plugins(config)
    _onboard_ollama_connection(config)

    print("[3/8] Proving authority denial before agent lifecycle creation...")
    before_denial = _runtime_counts(config.home)
    denied = _invoke_agent_cli(
        config,
        label="pre-grant agent denial",
        model_id=config.model_id,
        goal=markers.denied_agent_goal,
        expected_returncodes=(1,),
    )
    _assert_cli_agent_denied(denied)
    if _runtime_counts(config.home) != before_denial:
        raise SmokeFailure("Denied agent invocation changed durable runtime counts.")

    print("[4/8] Running direct model and CLI agent success paths...")
    _grant_model(config, AGENTIC_PLUGIN_ID, config.model_id)
    model_result = _invoke_model_cli(
        config,
        goal=markers.direct_model_goal,
    )
    direct_model_output = _assert_cli_model_success(
        model_result,
        model_id=config.model_id,
        marker=markers.direct_model_marker,
    )
    cli_result = _invoke_agent_cli(
        config,
        label="CLI agent success",
        model_id=config.model_id,
        goal=markers.cli_agent_goal,
        expected_returncodes=(0,),
    )
    cli_job_id, cli_output = _assert_cli_agent_success(
        cli_result,
        model_id=config.model_id,
        marker=markers.cli_agent_marker,
    )

    print("[5/8] Running authenticated and idempotent HTTP agent paths...")
    counts_before_http = _runtime_counts(config.home)
    with _running_http_server(config) as session:
        request_body = _http_agent_request(
            model_id=config.model_id,
            goal=markers.http_agent_goal,
        )
        unauthorized = _http_json(
            "POST",
            f"{session.base_url}/api/v1/agent-runs",
            body=request_body,
            headers={"Idempotency-Key": markers.unauthorized_idempotency_key},
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        if unauthorized.status != 401:
            raise SmokeFailure("HTTP agent route accepted a request without authority.")
        if _runtime_counts(config.home) != counts_before_http:
            raise SmokeFailure("Unauthorized HTTP agent invocation changed durable runtime counts.")

        headers = {
            "Authorization": f"Bearer {session.authority_token}",
            "Idempotency-Key": markers.agent_idempotency_key,
        }
        first = _http_json(
            "POST",
            f"{session.base_url}/api/v1/agent-runs",
            body=request_body,
            headers=headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        duplicate = _http_json(
            "POST",
            f"{session.base_url}/api/v1/agent-runs",
            body=request_body,
            headers=headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        http_job_id, http_output = _assert_http_agent_success(
            first,
            model_id=config.model_id,
            marker=markers.http_agent_marker,
        )
        _assert_http_duplicate(duplicate, first)
        handoff_code = session.handoff_code
        authority_token = session.authority_token

    counts_after_http = _runtime_counts(config.home)
    if (
        counts_after_http.jobs != counts_before_http.jobs + 1
        or counts_after_http.runs != counts_before_http.runs + 1
        or counts_after_http.moves != counts_before_http.moves + 1
    ):
        raise SmokeFailure("HTTP duplicate suppression changed lifecycle cardinality.")

    print("[6/8] Running the explicitly bound missing-model failure path...")
    _grant_model(config, AGENTIC_PLUGIN_ID, markers.missing_model_id)
    try:
        failed_result = _invoke_agent_cli(
            config,
            label="missing-model agent failure",
            model_id=markers.missing_model_id,
            goal=markers.missing_model_goal,
            expected_returncodes=(1,),
        )
        failed_job_id = _assert_cli_agent_failed(
            failed_result,
            home=config.home,
            model_id=markers.missing_model_id,
        )
    finally:
        _revoke_model(config, AGENTIC_PLUGIN_ID, markers.missing_model_id)

    print("[7/8] Inspecting successful and failed Jobs in fresh CLI processes...")
    _inspect_agent_job(config, cli_job_id, expected_state="completed")
    _inspect_agent_job(config, http_job_id, expected_state="completed")
    _inspect_agent_job(config, failed_job_id, expected_state="failed")

    print("[8/8] Checking cardinality, SQLite integrity, and content absence...")
    final_counts = _runtime_counts(config.home)
    if final_counts != RuntimeCounts(
        jobs=3,
        runs=3,
        moves=3,
        idempotency_records=1,
    ):
        raise SmokeFailure("Final durable runtime or idempotency counts are unexpected.")
    _assert_sqlite_integrity(config.home)
    _assert_content_absent(
        config.home,
        (
            markers.direct_model_goal,
            markers.denied_agent_goal,
            markers.cli_agent_goal,
            markers.http_agent_goal,
            markers.missing_model_goal,
            direct_model_output,
            cli_output,
            http_output,
            handoff_code,
            authority_token,
        ),
    )
    return SmokeOutcome(
        cli_job_id=cli_job_id,
        http_job_id=http_job_id,
        failed_job_id=failed_job_id,
        runtime_counts=final_counts,
    )


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the production single-Move Agentic Engine against a real local "
            "Ollama model through Branespace CLI and HTTP surfaces."
        )
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Exact model name already present in local Ollama.",
    )
    parser.add_argument(
        "--ollama-provider-repository",
        required=True,
        type=Path,
        help="Canonical absolute provider.ollama source repository path.",
    )
    parser.add_argument(
        "--ollama-base-url",
        default=DEFAULT_OLLAMA_BASE_URL,
        help="Loopback Ollama root. Defaults to http://127.0.0.1:11434.",
    )
    parser.add_argument(
        "--compaction-provider-repository",
        type=Path,
        help="Context Compaction source. Defaults to BRANESPACE_CONTEXT_COMPACTION_REPOSITORY "
        "or the context.compaction project in the same Plugins checkout.",
    )
    parser.add_argument(
        "--core-commit",
        help="Exact lowercase 40-hex Core commit. Defaults to the recorded acceptance baseline.",
    )
    parser.add_argument(
        "--keep-workspace",
        action="store_true",
        help="Preserve the isolated smoke workspace for manual inspection.",
    )
    return parser


def _default_core_repo() -> Path:
    configured = os.environ.get("BRANESPACE_REPO")
    candidate = (
        Path(configured) if configured else PROJECT_ROOT.parent.parent / "branespace"
    ).expanduser()
    resolved = candidate.resolve()
    if not (resolved / "branespace").is_dir():
        raise SmokeFailure("BRANESPACE_REPO does not identify a Core checkout.")
    return resolved


def _required_source_repository(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise SmokeFailure(f"{label} repository path is not canonical.")
    expanded = value.expanduser()
    absolute = expanded.absolute()
    try:
        resolved = expanded.resolve(strict=True)
        status = resolved.lstat()
    except OSError as exc:
        raise SmokeFailure(f"{label} repository is unavailable.") from exc
    if absolute != resolved or not stat.S_ISDIR(status.st_mode):
        raise SmokeFailure(f"{label} repository path is not canonical.")
    return resolved


def _default_branespace_python(core_repo: Path) -> Path:
    configured = os.environ.get("BRANESPACE_PYTHON")
    candidate = (
        Path(configured) if configured else core_repo / ".venv" / "bin" / "python"
    ).expanduser()
    if not candidate.is_absolute() or not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise SmokeFailure("BRANESPACE_PYTHON must identify an absolute executable file.")
    # The venv is selected by the path of its launcher, even when that file is a symlink.
    return candidate


def _compaction_source(explicit: Path | None) -> Path:
    if explicit is None and (
        configured := os.environ.get("BRANESPACE_CONTEXT_COMPACTION_REPOSITORY")
    ):
        explicit = Path(configured)
    if explicit is None:
        try:
            engine = sources.project_source(
                PROJECT_ROOT, project_name="agentic_engine", label="Agentic Engine"
            )
        except sources.VerificationError as exc:
            raise SmokeFailure("The Agentic Engine source layout is unavailable.") from exc
        if engine.repository_root == engine.project_root:
            raise SmokeFailure("Supply --compaction-provider-repository for a standalone Engine.")
        explicit = engine.repository_root / "context.compaction"
    return _required_source_repository(explicit, label="Context Compaction")


@contextmanager
def _isolated_workspace(*, keep: bool) -> Iterator[Path]:
    workspace = Path(tempfile.mkdtemp(prefix="branespace-agentic-ollama-smoke-")).resolve()
    try:
        yield workspace
    finally:
        if keep:
            print(f"workspace: {workspace}")
        else:
            _remove_workspace(workspace)


def _remove_workspace(workspace: Path) -> None:
    try:
        for directory, _, _ in os.walk(workspace):
            os.chmod(directory, 0o700)
        shutil.rmtree(workspace)
    except OSError as exc:
        raise SmokeFailure("The temporary smoke workspace could not be removed.") from exc


def _preflight_core(config: SmokeConfig) -> None:
    baseline = _read_json_object(BASELINE_PATH)
    expected_commit = (
        _required_string(baseline, "core_commit")
        if config.core_commit is None
        else config.core_commit
    )
    if sources.COMMIT_PATTERN.fullmatch(expected_commit) is None:
        raise SmokeFailure("The Core reference must be an exact lowercase 40-hex commit.")
    expected_status = _required_string(baseline, "core_status")
    if expected_status != "clean_including_untracked":
        raise SmokeFailure("The external acceptance baseline has an unsupported status.")

    commit = _run_process(
        ["git", "rev-parse", "HEAD"],
        cwd=config.core_repo,
        label="Core commit inspection",
    ).stdout.strip()
    status = _run_process(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=config.core_repo,
        label="Core status inspection",
    ).stdout.strip()
    if commit != expected_commit:
        raise SmokeFailure("Core checkout does not match the selected exact commit.")
    if status:
        raise SmokeFailure("Core checkout is not fully clean.")

    dependency_check = _run_process(
        [
            str(config.branespace_python),
            "-c",
            "import fastapi, uvicorn",
        ],
        cwd=config.core_repo,
        label="Branespace server dependency inspection",
        expected_returncodes=(0,),
    )
    if dependency_check.stderr:
        raise SmokeFailure("Branespace dependency inspection wrote to stderr.")


def _ollama_models(base_url: str) -> frozenset[str]:
    result = _http_json(
        "GET",
        f"{base_url}/api/tags",
        timeout=10,
    )
    if result.status != 200 or not isinstance(result.body, dict):
        raise SmokeFailure("Local Ollama model inventory is unavailable.")
    records = result.body.get("models")
    if not isinstance(records, list):
        raise SmokeFailure("Local Ollama returned an invalid model inventory.")
    names: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            raise SmokeFailure("Local Ollama returned an invalid model record.")
        name = record.get("name")
        if not isinstance(name, str) or not name or name != name.strip():
            raise SmokeFailure("Local Ollama returned an invalid model identity.")
        names.add(name)
    return frozenset(names)


def _stage_catalog(config: SmokeConfig) -> None:
    catalog = config.catalog_root
    catalog.mkdir(parents=True)
    files: dict[Path, Path] = {}
    try:
        for name in CORE_CONTRACTS:
            relative = Path(name) / "plugin.json"
            source = sources.require_regular_single_link(
                config.core_repo / "plugins", relative.as_posix(), label="Core contract"
            )
            sources.validate_manifest_identity(
                source, expected_plugin_id=f"ai.branespace.{name}", label="Core contract"
            )
            files[relative] = source
        for name, project, plugin_id in (
            ("agentic_engine", PROJECT_ROOT, AGENTIC_PLUGIN_ID),
            (
                "context.compaction",
                config.compaction_provider_repo or _compaction_source(None),
                COMPACTION_PLUGIN_ID,
            ),
            ("provider.ollama", config.ollama_provider_repo, OLLAMA_PLUGIN_ID),
        ):
            for relative in sources.provider_runtime_files(project, plugin_id=plugin_id):
                files[Path(name) / relative] = project / relative
        for relative, source in files.items():
            destination = catalog / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination, follow_symlinks=False)
    except (OSError, sources.VerificationError) as exc:
        raise SmokeFailure(
            "A required smoke manifest or declared runtime file could not be staged."
        ) from exc
    if {path.relative_to(catalog) for path in catalog.rglob("*") if path.is_file()} != files.keys():
        raise SmokeFailure("The isolated production source catalog is not exact.")


def _activate_plugins(config: SmokeConfig) -> None:
    for plugin_id in (
        OLLAMA_PLUGIN_ID,
        COMPACTION_PLUGIN_ID,
        AGENTIC_PLUGIN_ID,
    ):
        _run_cli(
            config,
            f"install {plugin_id}",
            [
                "plugins",
                "install",
                plugin_id,
                "--home",
                str(config.home),
                *_source_root_args(config),
            ],
        )
        _run_cli(
            config,
            f"enable {plugin_id}",
            ["plugins", "enable", plugin_id, "--home", str(config.home)],
        )
        _run_cli(
            config,
            f"activate {plugin_id}",
            [
                "plugins",
                "activate",
                plugin_id,
                "--home",
                str(config.home),
                *_source_root_args(config),
            ],
        )


def _onboard_ollama_connection(config: SmokeConfig) -> None:
    _run_cli(
        config,
        "Ollama connection onboarding",
        [
            "connections",
            "onboard",
            "--home",
            str(config.home),
            *_source_root_args(config),
            "--connection-type-id",
            OLLAMA_CONNECTION_TYPE_ID,
            "--display-name",
            "Local Ollama smoke",
            "--settings-json",
            json.dumps({"base_url": config.ollama_base_url}, separators=(",", ":")),
            "--secret-refs-json",
            "{}",
            "--set-default",
        ],
    )


def _grant_model(config: SmokeConfig, caller_plugin_id: str, model_id: str) -> None:
    _run_cli(
        config,
        f"model grant for {caller_plugin_id}",
        [
            "model-inference",
            "authority",
            "grant",
            "--home",
            str(config.home),
            *_source_root_args(config),
            "--caller-plugin-id",
            caller_plugin_id,
            "--provider-id",
            OLLAMA_PROVIDER_ID,
            "--model-id",
            model_id,
        ],
    )


def _revoke_model(config: SmokeConfig, caller_plugin_id: str, model_id: str) -> None:
    _run_cli(
        config,
        f"model revoke for {caller_plugin_id}",
        [
            "model-inference",
            "authority",
            "revoke",
            "--home",
            str(config.home),
            *_source_root_args(config),
            "--caller-plugin-id",
            caller_plugin_id,
            "--provider-id",
            OLLAMA_PROVIDER_ID,
            "--model-id",
            model_id,
        ],
    )


def _invoke_model_cli(config: SmokeConfig, *, goal: str) -> CliResult:
    return _run_cli(
        config,
        "direct model inference",
        [
            "model-inference",
            "invoke",
            "--home",
            str(config.home),
            *_source_root_args(config),
            "--caller-plugin-id",
            AGENTIC_PLUGIN_ID,
            "--provider-id",
            OLLAMA_PROVIDER_ID,
            "--model-id",
            config.model_id,
            "--input-text",
            goal,
        ],
    )


def _invoke_agent_cli(
    config: SmokeConfig,
    *,
    label: str,
    model_id: str,
    goal: str,
    expected_returncodes: tuple[int, ...],
) -> CliResult:
    return _run_cli(
        config,
        label,
        [
            "agent-runs",
            "invoke",
            "--home",
            str(config.home),
            *_source_root_args(config),
            "--agent-provider-id",
            AGENT_PROVIDER_ID,
            "--model-provider-id",
            OLLAMA_PROVIDER_ID,
            "--model-id",
            model_id,
            "--goal-text",
            goal,
        ],
        expected_returncodes=expected_returncodes,
    )


def _inspect_agent_job(
    config: SmokeConfig,
    job_id: str,
    *,
    expected_state: str,
) -> None:
    result = _run_cli(
        config,
        f"fresh inspection for {expected_state} agent Job",
        ["agent-runs", "inspect", "--home", str(config.home), job_id],
    )
    if f"Agent run inspection: {expected_state}" not in result.stdout:
        raise SmokeFailure("Fresh agent inspection returned the wrong state.")
    if _output_value(result.stdout, "job_id") != job_id:
        raise SmokeFailure("Fresh agent inspection returned the wrong Job identity.")
    for label in ("job_state", "run_state", "move_state"):
        if _output_value(result.stdout, label) != expected_state:
            raise SmokeFailure("Fresh agent inspection has inconsistent lifecycle state.")
    if _output_value(result.stdout, "validation_error_count") != "0":
        raise SmokeFailure("Fresh agent inspection reported validation errors.")


def _assert_cli_agent_denied(result: CliResult) -> None:
    if "Agent run: admission_denied" not in result.stdout:
        raise SmokeFailure("Pre-grant agent invocation was not denied.")
    for label in (
        "agent_run_invocation_id",
        "job_id",
        "run_id",
        "move_id",
        "child_model_invocation_id",
    ):
        if _output_value(result.stdout, label) != "none":
            raise SmokeFailure("Denied agent invocation created a durable identity.")


def _assert_cli_model_success(
    result: CliResult,
    *,
    model_id: str,
    marker: str,
) -> str:
    if "Model inference: succeeded" not in result.stdout:
        raise SmokeFailure("Direct model inference did not succeed.")
    if _output_value(result.stdout, "selected_provider_id") != OLLAMA_PROVIDER_ID:
        raise SmokeFailure("Direct model inference selected the wrong provider.")
    if _output_value(result.stdout, "selected_model_id") != model_id:
        raise SmokeFailure("Direct model inference selected the wrong model.")
    output = _output_text(result.stdout)
    if output is None or marker not in output:
        raise SmokeFailure("Direct model output did not contain the unique marker.")
    return output


def _assert_cli_agent_success(
    result: CliResult,
    *,
    model_id: str,
    marker: str,
) -> tuple[str, str]:
    if "Agent run: succeeded" not in result.stdout:
        raise SmokeFailure("CLI agent run did not succeed.")
    if _output_value(result.stdout, "initiator_kind") != "local_operator":
        raise SmokeFailure("CLI agent run has the wrong initiator kind.")
    if _output_value(result.stdout, "initiator_id") != "local.node.operator":
        raise SmokeFailure("CLI agent run has the wrong initiator identity.")
    if _output_value(result.stdout, "selected_model_id") != model_id:
        raise SmokeFailure("CLI agent run selected the wrong model.")
    job_id = _required_output_identity(result.stdout, "job_id")
    _required_output_identity(result.stdout, "run_id")
    _required_output_identity(result.stdout, "move_id")
    _required_output_identity(result.stdout, "child_model_invocation_id")
    output = _output_text(result.stdout)
    if output is None or marker not in output:
        raise SmokeFailure("CLI agent output did not contain the unique marker.")
    return job_id, output


def _assert_cli_agent_failed(
    result: CliResult,
    *,
    home: Path,
    model_id: str,
) -> str:
    labels: list[str] = []
    values: list[str] = []
    for line in result.stdout.splitlines():
        label, separator, raw_value = line.partition(":")
        if not separator:
            raise SmokeFailure("Missing-model failure exposed provider diagnostics.")
        labels.append(label)
        values.append(raw_value.removeprefix(" "))
    if result.stderr or tuple(labels) != FAILED_AGENT_OUTPUT_LABELS:
        raise SmokeFailure("Missing-model failure exposed provider diagnostics.")
    record = dict(zip(labels, values, strict=True))
    expected = {
        "Branespace home": str(home),
        "Agent run": "failed",
        "reason": "bound_model_failed",
        "command_name": "kernel.agent_runs.invoke",
        "command_origin": "local.cli",
        "initiator_kind": "local_operator",
        "initiator_id": "local.node.operator",
        "caller_plugin_id": "none",
        "requested_agent_provider_id": AGENT_PROVIDER_ID,
        "requested_model_provider_id": OLLAMA_PROVIDER_ID,
        "selected_model_id": model_id,
        "output_text": "none",
    }
    if any(record[label] != value for label, value in expected.items()):
        raise SmokeFailure("Missing-model failure exposed provider diagnostics.")
    identity_labels = (
        "agent_run_invocation_id",
        "job_id",
        "run_id",
        "move_id",
        "child_model_invocation_id",
        "trace_event_id",
    )
    identities = tuple(record[label] for label in identity_labels)
    if len(set(identities)) != len(identities) or not all(
        _is_canonical_uuid4(value) for value in identities
    ):
        raise SmokeFailure("Missing-model failure exposed provider diagnostics.")
    sequence = record["trace_event_sequence"]
    if (
        not sequence.isascii()
        or not sequence.isdecimal()
        or str(int(sequence)) != sequence
        or int(sequence) < 1
    ):
        raise SmokeFailure("Missing-model failure exposed provider diagnostics.")
    return record["job_id"]


def _is_canonical_uuid4(value: str) -> bool:
    try:
        parsed = uuid.UUID(value)
    except ValueError, AttributeError:
        return False
    return parsed.version == 4 and str(parsed) == value


def _assert_http_agent_success(
    result: HttpResult,
    *,
    model_id: str,
    marker: str,
) -> tuple[str, str]:
    body = _required_mapping(result.body, "HTTP agent response")
    if result.status != 200 or body.get("result_state") != "completed":
        raise SmokeFailure("HTTP agent run did not complete.")
    if body.get("invocation_state") != "succeeded":
        raise SmokeFailure("HTTP agent invocation did not succeed.")
    if body.get("command_origin") != "local.http":
        raise SmokeFailure("HTTP agent run has the wrong command origin.")
    if body.get("initiator_kind") != "local_operator":
        raise SmokeFailure("HTTP agent run has the wrong initiator kind.")
    if body.get("initiator_id") != "local.node.operator":
        raise SmokeFailure("HTTP agent run has the wrong initiator identity.")
    if body.get("requested_agent_provider_id") != AGENT_PROVIDER_ID:
        raise SmokeFailure("HTTP agent run requested the wrong agent provider.")
    if body.get("requested_model_provider_id") != OLLAMA_PROVIDER_ID:
        raise SmokeFailure("HTTP agent run requested the wrong model provider.")
    if body.get("selected_model_id") != model_id:
        raise SmokeFailure("HTTP agent run selected the wrong model.")
    lifecycle_ids = {
        label: _required_mapping_string(body, label) for label in ("job_id", "run_id", "move_id")
    }
    _required_mapping_string(body, "child_model_invocation_id")
    response = _required_mapping(body.get("response"), "HTTP agent payload")
    if response.get("schema_version") != 1:
        raise SmokeFailure("HTTP agent payload has the wrong schema version.")
    for label, identity in lifecycle_ids.items():
        if _required_mapping_string(response, label) != identity:
            raise SmokeFailure("HTTP agent payload changed a lifecycle identity.")
    output = _text_blocks(response.get("output"), label="HTTP agent output")
    if marker not in output:
        raise SmokeFailure("HTTP agent output did not contain the unique marker.")
    return lifecycle_ids["job_id"], output


def _assert_http_duplicate(duplicate: HttpResult, first: HttpResult) -> None:
    duplicate_body = _required_mapping(duplicate.body, "HTTP duplicate response")
    first_body = _required_mapping(first.body, "HTTP first response")
    if duplicate.status != 200 or duplicate_body.get("result_state") != ("duplicate_completed"):
        raise SmokeFailure("HTTP duplicate was not suppressed.")
    if duplicate_body.get("agent_run_invocation_id") != first_body.get("agent_run_invocation_id"):
        raise SmokeFailure("HTTP duplicate changed the invocation identity.")
    if duplicate_body.get("response") is not None:
        raise SmokeFailure("HTTP duplicate replayed transient response content.")
    if duplicate_body.get("invocation_state") is not None:
        raise SmokeFailure("HTTP duplicate claimed another invocation state.")


@contextmanager
def _running_http_server(config: SmokeConfig) -> Iterator[HttpSession]:
    port = _available_loopback_port()
    base_url = f"http://127.0.0.1:{port}"
    command = [
        str(config.branespace_python),
        "-m",
        "branespace",
        "serve",
        "--home",
        str(config.home),
        *_source_root_args(config),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--shell-url",
        f"{base_url}/",
    ]
    env = _subprocess_env()
    try:
        process = subprocess.Popen(
            command,
            cwd=config.core_repo,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=1,
        )
    except OSError as exc:
        raise SmokeFailure("Branespace HTTP server could not start.") from exc
    capture = _ServerCapture(process)
    try:
        handoff_code = capture.wait_for_handoff(timeout=SERVER_START_TIMEOUT_SECONDS)
        _wait_for_http_status(base_url, process=process)
        redeemed = _http_json(
            "POST",
            f"{base_url}/api/v1/shell/authority-handoff",
            body={"handoff_code": handoff_code},
            timeout=10,
        )
        body = _required_mapping(redeemed.body, "shell authority handoff")
        if redeemed.status != 200 or body.get("authorization_scheme") != "Bearer":
            raise SmokeFailure("Shell authority handoff was not redeemed.")
        authority_token = _required_mapping_string(body, "authority_token")
        yield HttpSession(
            base_url=base_url,
            authority_token=authority_token,
            handoff_code=handoff_code,
        )
    finally:
        _stop_server(process)
        capture.join()


def _wait_for_http_status(
    base_url: str,
    *,
    process: subprocess.Popen[str],
) -> None:
    deadline = time.monotonic() + SERVER_START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SmokeFailure("Branespace HTTP server exited during startup.")
        try:
            result = _http_json("GET", f"{base_url}/api/v1/status", timeout=1)
        except SmokeFailure:
            time.sleep(0.05)
            continue
        if result.status == 200:
            return
        time.sleep(0.05)
    raise SmokeFailure("Branespace HTTP status did not become ready.")


def _stop_server(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    process.send_signal(signal.SIGINT)
    try:
        process.wait(timeout=SERVER_STOP_TIMEOUT_SECONDS)
        return
    except subprocess.TimeoutExpired:
        process.terminate()
    try:
        process.wait(timeout=5)
        return
    except subprocess.TimeoutExpired:
        process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired as exc:
        raise SmokeFailure("Spawned Branespace HTTP server did not stop.") from exc


def _http_agent_request(*, model_id: str, goal: str) -> dict[str, object]:
    return {
        "agent_provider_id": AGENT_PROVIDER_ID,
        "model_provider_id": OLLAMA_PROVIDER_ID,
        "model_id": model_id,
        "request": {
            "schema_version": 1,
            "goal": [{"type": "text", "text": goal}],
            "metadata": {},
        },
    }


def _http_json(
    method: str,
    url: str,
    *,
    body: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int,
) -> HttpResult:
    request_headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body, separators=(",", ":")).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url,
        data=data,
        headers=request_headers,
        method=method,
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _RejectRedirects(),
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            payload = response.read()
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
        payload = exc.read()
    except (OSError, ValueError) as exc:
        raise SmokeFailure("A required local HTTP request failed.") from exc
    try:
        decoded = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SmokeFailure("A required local HTTP response was not valid JSON.") from exc
    return HttpResult(status=status, body=decoded)


def _run_cli(
    config: SmokeConfig,
    label: str,
    args: list[str],
    *,
    expected_returncodes: tuple[int, ...] = (0,),
) -> CliResult:
    completed = _run_process(
        [str(config.branespace_python), "-m", "branespace", *args],
        cwd=config.core_repo,
        label=label,
        expected_returncodes=expected_returncodes,
    )
    if completed.stderr:
        raise SmokeFailure(f"{label} wrote unexpected stderr.")
    return CliResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _run_process(
    command: list[str],
    *,
    cwd: Path,
    label: str,
    expected_returncodes: tuple[int, ...] = (0,),
) -> subprocess.CompletedProcess[str]:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=_subprocess_env(),
            text=True,
            capture_output=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SmokeFailure(f"{label} could not complete.") from exc
    if completed.returncode not in expected_returncodes:
        raise SmokeFailure(f"{label} returned an unexpected exit status.")
    return completed


def _subprocess_env() -> dict[str, str]:
    env = {
        name: value
        for name in ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR")
        if (value := os.environ.get(name))
    }
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    return env


def _source_root_args(config: SmokeConfig) -> list[str]:
    return ["--plugin-source-root", str(config.catalog_root)]


def _runtime_counts(home: Path) -> RuntimeCounts:
    database = home / "data" / "branespace.sqlite3"
    try:
        with sqlite3.connect(
            f"file:{database}?mode=ro",
            uri=True,
            timeout=5,
        ) as connection:
            return RuntimeCounts(
                jobs=_table_count(connection, "jobs"),
                runs=_table_count(connection, "runs"),
                moves=_table_count(connection, "moves"),
                idempotency_records=_table_count(
                    connection,
                    "command_idempotency",
                ),
            )
    except sqlite3.Error as exc:
        raise SmokeFailure("Durable runtime counts could not be inspected.") from exc


def _assert_sqlite_integrity(home: Path) -> None:
    database = home / "data" / "branespace.sqlite3"
    try:
        with sqlite3.connect(
            f"file:{database}?mode=ro",
            uri=True,
            timeout=5,
        ) as connection:
            rows = tuple(row[0] for row in connection.execute("PRAGMA integrity_check"))
    except sqlite3.Error as exc:
        raise SmokeFailure("SQLite integrity could not be inspected.") from exc
    if rows != ("ok",):
        raise SmokeFailure("SQLite integrity check did not return ok.")


def _table_count(connection: sqlite3.Connection, table: str) -> int:
    allowed = {"jobs", "runs", "moves", "command_idempotency"}
    if table not in allowed:
        raise SmokeFailure("Unsupported smoke inspection table.")
    row = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    if row is None or type(row[0]) is not int:
        raise SmokeFailure("Durable runtime count is invalid.")
    return row[0]


def _assert_content_absent(home: Path, values: Sequence[str]) -> None:
    encoded = tuple(value.encode("utf-8") for value in values if value)
    if not encoded:
        raise SmokeFailure("Content scan received no transient values.")
    for path in sorted(home.rglob("*")):
        if path.is_symlink():
            raise SmokeFailure("The durable home contains an unexpected symlink.")
        if not path.is_file():
            continue
        data = path.read_bytes()
        if any(value in data for value in encoded):
            raise SmokeFailure("Transient content was found in the durable home.")


def _available_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _handoff_code_from_launch_line(line: str) -> str:
    prefix = "Trusted Web Shell launch URL: "
    if not line.startswith(prefix):
        raise SmokeFailure("HTTP server handoff line is invalid.")
    split = urllib.parse.urlsplit(line.removeprefix(prefix))
    fragment = urllib.parse.parse_qs(
        split.fragment,
        keep_blank_values=True,
        strict_parsing=True,
    )
    values = fragment.get("branespace_handoff")
    if values is None or len(values) != 1:
        raise SmokeFailure("HTTP server handoff fragment is invalid.")
    return _require_unpadded("handoff code", values[0])


def _require_loopback_ollama_root(value: str) -> str:
    value = _require_unpadded("ollama base URL", value)
    split = urllib.parse.urlsplit(value)
    if (
        split.scheme != "http"
        or split.hostname not in {"127.0.0.1", "localhost", "::1"}
        or split.username is not None
        or split.password is not None
        or split.path not in {"", "/"}
        or split.query
        or split.fragment
    ):
        raise SmokeFailure("Ollama base URL must be an unambiguous loopback HTTP root.")
    try:
        port = split.port
    except ValueError as exc:
        raise SmokeFailure("Ollama base URL has an invalid port.") from exc
    if port is not None and not 1 <= port <= 65535:
        raise SmokeFailure("Ollama base URL has an invalid port.")
    return value.rstrip("/")


def _marker_goal(marker: str) -> str:
    return f"Reply with the exact marker {marker} and no other text."


def _output_value(stdout: str, label: str) -> str:
    prefix = f"{label}: "
    values = [line.removeprefix(prefix) for line in stdout.splitlines() if line.startswith(prefix)]
    if len(values) != 1 or not values[0]:
        raise SmokeFailure("CLI output is missing a required field.")
    return values[0]


def _output_text(stdout: str) -> str | None:
    if "output_text: none" in stdout.splitlines():
        return None
    marker = "output_text:\n"
    if marker not in stdout:
        raise SmokeFailure("CLI output is missing output_text.")
    value = stdout.split(marker, 1)[1].strip()
    if not value:
        raise SmokeFailure("CLI output_text is empty.")
    return value


def _required_output_identity(stdout: str, label: str) -> str:
    value = _output_value(stdout, label)
    if value == "none" or value != value.strip():
        raise SmokeFailure("CLI output has an invalid durable identity.")
    return value


def _text_blocks(value: object, *, label: str) -> str:
    if not isinstance(value, list) or not value:
        raise SmokeFailure(f"{label} is invalid.")
    texts: list[str] = []
    for block in value:
        record = _required_mapping(block, label)
        if record.get("type") != "text":
            raise SmokeFailure(f"{label} contains a non-text block.")
        texts.append(_required_mapping_string(record, "text"))
    return "\n".join(texts)


def _required_mapping(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise SmokeFailure(f"{label} is not a JSON object.")
    if not all(isinstance(key, str) for key in value):
        raise SmokeFailure(f"{label} has a non-string key.")
    return value


def _required_mapping_string(value: dict[str, object], key: str) -> str:
    candidate = value.get(key)
    if not isinstance(candidate, str) or not candidate or candidate != candidate.strip():
        raise SmokeFailure("A required HTTP response field is invalid.")
    return candidate


def _required_string(value: dict[str, object], key: str) -> str:
    candidate = value.get(key)
    if not isinstance(candidate, str) or not candidate:
        raise SmokeFailure("The external acceptance baseline is invalid.")
    return candidate


def _read_json_object(path: Path) -> dict[str, object]:
    try:
        decoded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SmokeFailure("A required JSON file could not be read.") from exc
    return _required_mapping(decoded, "required JSON file")


def _require_unpadded(label: str, value: str) -> str:
    if not value or value != value.strip() or any(character.isspace() for character in value):
        raise SmokeFailure(f"{label} must be non-empty, unpadded, and contain no whitespace.")
    return value


if __name__ == "__main__":
    raise SystemExit(main())
