#!/usr/bin/env python3
"""Verify one clean OpenAI provider candidate against one explicit Core source."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
EXPECTED_TEST_COUNT = 58
PROVIDER_ROOT = Path(__file__).resolve().parents[1]
INSTALLED_CORE_ENV_FORBIDDEN = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "PYTHONHOME",
    "PYTHONPATH",
)


class VerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class RepositoryState:
    root: Path
    commit: str
    tracked_digest: str


TEST_RESULT_FENCE = r"""
failure_counts = {
    key: value for key, value in counts.items() if key not in ("core_modules", "tests_run")
}
if result.testsRun != expected_test_count or any(failure_counts.values()):
    raise SystemExit(1)
if not result.wasSuccessful():
    raise SystemExit(1)
"""


TEST_RUNNER = (
    r"""
import json
import pathlib
import sys
import unittest

if sys.version_info[:2] != (3, 14):
    raise AssertionError(f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}")

payload = json.loads(sys.argv[1])
expected_test_count = payload["expected_test_count"]
provider_root = pathlib.Path(payload["provider_root"]).resolve(strict=True)
tests_root = provider_root / "tests"
core_root_value = payload["core_root"]
sys.path.insert(0, str(provider_root))
sys.path.insert(0, str(tests_root))
if core_root_value is not None:
    core_root = pathlib.Path(core_root_value).resolve(strict=True)
    sys.path.insert(0, str(core_root))
else:
    core_root = None

import branespace
import branespace_openai_http_transport
import openai_provider

def require_under(path, root, label):
    resolved = pathlib.Path(path).resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssertionError(f"{label} resolved outside required root: {resolved}") from exc
    return resolved

core_origin = require_under(
    branespace.__file__,
    pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root,
    "branespace",
)
provider_origin = pathlib.Path(openai_provider.__file__).resolve(strict=True)
transport_origin = pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True)
if provider_origin != provider_root / "openai_provider.py":
    raise AssertionError(f"OpenAI provider import origin drifted: {provider_origin}")
if transport_origin != provider_root / "branespace_openai_http_transport.py":
    raise AssertionError(f"OpenAI transport import origin drifted: {transport_origin}")

suite = unittest.TestLoader().discover(
    start_dir=str(tests_root),
    pattern="test_*.py",
    top_level_dir=str(tests_root),
)
result = unittest.TextTestRunner(verbosity=2).run(suite)
core_module_count = 0
required_core_root = pathlib.Path(sys.prefix).resolve(strict=True) if core_root is None else core_root
for module_name, module in tuple(sys.modules.items()):
    if module_name != "branespace" and not module_name.startswith("branespace."):
        continue
    origin = getattr(module, "__file__", None)
    if not isinstance(origin, str):
        raise AssertionError(f"loaded Core module has no file origin: {module_name}")
    require_under(origin, required_core_root, module_name)
    core_module_count += 1
if core_module_count <= 0:
    raise AssertionError("no Core modules were loaded")
if pathlib.Path(openai_provider.__file__).resolve(strict=True) != provider_origin:
    raise AssertionError("OpenAI provider import origin changed during tests")
if pathlib.Path(branespace_openai_http_transport.__file__).resolve(strict=True) != transport_origin:
    raise AssertionError("OpenAI transport import origin changed during tests")
counts = {
    "core_modules": core_module_count,
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "failures": len(result.failures),
    "skipped": len(result.skipped),
    "tests_run": result.testsRun,
    "unexpected_successes": len(result.unexpectedSuccesses),
}
print(json.dumps({"core_origin": str(core_origin), **counts}, sort_keys=True))
"""
    + TEST_RESULT_FENCE
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run provider-owned unittest and Ruff gates against either an installed "
            "Core or one explicit clean Core source commit."
        )
    )
    parser.add_argument(
        "--installed-core",
        action="store_true",
        help="Require branespace to resolve under this Python's sys.prefix.",
    )
    parser.add_argument(
        "--core-root",
        type=Path,
        help="Absolute path to one clean Core checkout.",
    )
    parser.add_argument(
        "--core-commit",
        help="Exact lowercase 40-hex commit required at --core-root.",
    )
    args = parser.parse_args(argv)
    source_mode = args.core_root is not None or args.core_commit is not None
    if args.installed_core == source_mode:
        parser.error("choose exactly --installed-core or both --core-root and --core-commit")
    if source_mode and (args.core_root is None or args.core_commit is None):
        parser.error("--core-root and --core-commit must be supplied together")
    return args


def command_output(*command: str, cwd: Path | None = None) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "no output"
        raise VerificationError(f"command failed ({' '.join(command)}): {detail}")
    return completed.stdout


def resolve_repository_root(value: Path, *, label: str) -> Path:
    if not value.is_absolute():
        raise VerificationError(f"{label} must be an absolute path")
    root = value.resolve(strict=True)
    if not root.is_dir():
        raise VerificationError(f"{label} must name a directory")
    top_level = Path(
        command_output("git", "-C", str(root), "rev-parse", "--show-toplevel").strip()
    ).resolve(strict=True)
    if top_level != root:
        raise VerificationError(f"{label} is not the exact Git worktree root")
    return root


def repository_state(root: Path, *, expected_commit: str | None = None) -> RepositoryState:
    commit = command_output("git", "-C", str(root), "rev-parse", "HEAD").strip()
    if COMMIT_PATTERN.fullmatch(commit) is None:
        raise VerificationError(f"repository HEAD is not an exact lowercase 40-hex commit: {root}")
    if expected_commit is not None and commit != expected_commit:
        raise VerificationError(
            f"repository HEAD mismatch for {root}: expected {expected_commit}, got {commit}"
        )
    status = command_output(
        "git",
        "-C",
        str(root),
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    )
    if status:
        raise VerificationError(f"repository is not clean: {root}")
    tracked_output = subprocess.run(
        ("git", "-C", str(root), "ls-files", "-z"),
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
    )
    if tracked_output.returncode != 0:
        raise VerificationError(f"could not inventory tracked files: {root}")
    digest = hashlib.sha256()
    for raw_relative in tracked_output.stdout.split(b"\0"):
        if not raw_relative:
            continue
        relative = raw_relative.decode("utf-8")
        path = (root / relative).resolve(strict=True)
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise VerificationError(f"tracked path escaped repository: {relative}") from exc
        digest.update(len(raw_relative).to_bytes(8, "big"))
        digest.update(raw_relative)
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return RepositoryState(root=root, commit=commit, tracked_digest=digest.hexdigest())


def controlled_environment() -> dict[str, str]:
    environment: dict[str, str] = {
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
    }
    for name in ("LANG", "LC_ALL", "PATH", "TMPDIR"):
        value = os.environ.get(name)
        if value is not None:
            environment[name] = value
    return environment


def run_checked(command: tuple[str, ...], *, environment: dict[str, str]) -> None:
    completed = subprocess.run(
        command,
        cwd=PROVIDER_ROOT,
        env=environment,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    if completed.returncode != 0:
        raise VerificationError(
            f"verification command exited {completed.returncode}: {' '.join(command)}"
        )


def ruff_executable() -> Path:
    candidate = (Path(sys.executable).parent / "ruff").resolve(strict=True)
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise VerificationError(f"Ruff is unavailable beside the selected Python: {candidate}")
    try:
        candidate.resolve(strict=True).relative_to(Path(sys.prefix).resolve(strict=True))
    except ValueError as exc:
        raise VerificationError("Ruff resolved outside the selected Python prefix") from exc
    return candidate


def verify(args: argparse.Namespace) -> dict[str, str]:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError(
            f"Python 3.14 is required, got {sys.version_info.major}.{sys.version_info.minor}"
        )
    provider_root = resolve_repository_root(PROVIDER_ROOT, label="provider root")
    provider_before = repository_state(provider_root)
    core_root: Path | None = None
    core_before: RepositoryState | None = None
    if args.installed_core:
        configured = tuple(name for name in INSTALLED_CORE_ENV_FORBIDDEN if name in os.environ)
        if configured:
            raise VerificationError(
                "installed Core mode forbids source-path environment: " + ", ".join(configured)
            )
        core_mode = "installed"
        core_commit = "installed"
    else:
        if COMMIT_PATTERN.fullmatch(args.core_commit) is None:
            raise VerificationError("--core-commit must be exact lowercase 40-hex")
        core_root = resolve_repository_root(args.core_root, label="Core root")
        if core_root == provider_root:
            raise VerificationError("Core and provider roots must be distinct")
        if not (core_root / "branespace" / "plugin_api").is_dir():
            raise VerificationError("Core root does not expose branespace/plugin_api")
        core_before = repository_state(core_root, expected_commit=args.core_commit)
        core_mode = "source"
        core_commit = core_before.commit

    environment = controlled_environment()
    payload = json.dumps(
        {
            "core_root": None if core_root is None else str(core_root),
            "expected_test_count": EXPECTED_TEST_COUNT,
            "provider_root": str(provider_root),
        },
        sort_keys=True,
    )
    run_checked(
        (sys.executable, "-I", "-B", "-c", TEST_RUNNER, payload),
        environment=environment,
    )
    ruff = str(ruff_executable())
    run_checked((ruff, "check", "--no-cache", "."), environment=environment)
    run_checked(
        (ruff, "format", "--check", "--no-cache", "."),
        environment=environment,
    )

    provider_after = repository_state(provider_root, expected_commit=provider_before.commit)
    if provider_after != provider_before:
        raise VerificationError("provider checkout changed during verification")
    if core_before is not None:
        core_after = repository_state(core_root, expected_commit=core_before.commit)
        if core_after != core_before:
            raise VerificationError("Core checkout changed during verification")
    return {
        "core_commit": core_commit,
        "core_mode": core_mode,
        "provider_commit": provider_before.commit,
        "provider_tracked_digest": provider_before.tracked_digest,
        "result": "passed",
    }


def main(argv: list[str] | None = None) -> int:
    try:
        summary = verify(parse_args(sys.argv[1:] if argv is None else argv))
    except VerificationError as exc:
        print(f"verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
